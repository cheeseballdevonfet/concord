"""RECON-1 stage 1 - the ZERO-WRITE reconciliation dry run.

Parses real insurer statements through their DECLARED layouts
(recon_statement_maps), classifies every row and matches every in-scope
CommissionRecord using the PRODUCTION functions themselves
(recon._classify_mis_cell / recon._reconcile_one - reused, never
reimplemented), and returns a report. It persists NOTHING:

- staged rows are UNSAVED InsurerMisRow instances (same fields, no .save()),
  with amounts quantized to the 2dp the real columns store, so a comparison
  here can never differ from one made against DB-round-tripped values;
- the whole run executes inside one atomic block that is FORCE-ROLLED-BACK,
  so even a future accidental write cannot commit (this rollback - not the
  count belt - is the persistence guarantee, and the injection tests prove
  it for INSERTs and UPDATEs both);
- the write-bearing table counts are taken before and after and included in
  the report; net row-count drift raises LOUDLY instead of returning a
  report. Honestly scoped: counts are blind to in-place UPDATEs and
  count-neutral churn - those are PREVENTED by the rollback, not detected.

SCOPE OF THE PARITY CLAIM (refuter-corrected, s107): a single statement's
verdicts equal what production reconcile_workbook produces for that file
(pinned by ProductionParityTests). The COMBINED view equals one production
run staged with ALL statements concatenated - an entry point production
does NOT yet have: today production reconciles ONE uploaded file per run
against the FULL cycle scope, and each run supersedes the previous run's
holds, so uploading 15 per-insurer statements sequentially would leave the
LAST file's verdicts standing (mostly NOT_FOUND). That per-file-run vs
per-cycle-universe gap is the central stage-2 design item, recorded in the
ledger - the combined view is the shape stage 2 must build towards, not a
shape production already has.

Stage 2 (staging + reconciling + holds on real records) is seam (c) with its
own sign-off; nothing in this module moves a record, a hold, or a rupee.

WHY THE REPORT DISTINGUISHES "IN THE BOOK, NOT RECONCILABLE": most motor
statement rows have a book twin whose CommissionRecord is on calc HOLD (the
motor deferral), so a bare "no match" count would overstate unknowns and
understate what reconciliation will cover the day motor prices. An MIS row is
therefore classed against three sets: the cycle's reconcilable scope, the
whole policy book, or nothing.
"""
from collections import Counter
from decimal import ROUND_HALF_UP, Decimal

from django.db import transaction

from core import models, normalize, recon, recon_config, recon_statement_maps

# Tables a reconciliation could ever write to (plus the money-bearing ones a
# dry run must never touch). Counted before/after inside the rolled-back
# transaction; any drift is a loud failure of the dry run itself.
_WRITE_BEARING = (
    models.ReconciliationRun, models.InsurerMisRow,
    models.ReconciliationItem, models.MisColumnMapping, models.ReconConfig,
    models.AuditLog, models.Notification, models.CommissionRecord,
    models.Policy, models.Insurer, models.InsurerAlias, models.Partner,
    models.IngestionBatch, models.PartnerAlias,
)

# InsurerMisRow amount columns are DecimalField(decimal_places=2): production
# stores them 2dp ROUND_HALF_UP at staging since s107 follow-on 45
# (recon._classify_mis_cell through ingestion._store_money - before that the
# SQLite read converter rounded HALF_EVEN, the mechanism AUD-C7-001
# measured). The dry run must quantize the same way or a >2dp statement
# value (732 real rows carry one) could flip a verdict production would not
# flip.
_TWO_DP = Decimal('0.01')


def _db_2dp(value):
    if value is None:
        return None
    return value.quantize(_TWO_DP, rounding=ROUND_HALF_UP)


class DryRunWriteError(RuntimeError):
    """The dry run observed a row-count change - it is no longer a dry run."""


def _table_counts():
    return {m.__name__: m.objects.count() for m in _WRITE_BEARING}


def _simulate_staging(parsed_rows, default_insurer, policy_no_wrap=None,
                      match_rule=None):
    """stage_mis_run's classification loop with NO persistence: returns
    UNSAVED InsurerMisRow instances via the production classifier, amounts
    quantized to the 2dp the real columns would store."""
    seen = {}
    sim_rows = []
    for source_row_number, cell in parsed_rows:
        result = recon._classify_mis_cell(cell, seen,
                                          default_insurer=default_insurer,
                                          policy_no_wrap=policy_no_wrap,
                                          match_rule=match_rule)
        result['insurer_premium'] = _db_2dp(result['insurer_premium'])
        result['incoming_commission'] = _db_2dp(
            result['incoming_commission'])
        row = models.InsurerMisRow(source_row_number=source_row_number,
                                   **result)
        sim_rows.append(row)
        if row.status == models.InsurerMisRowStatus.UNMATCHED:
            seen[(row.match_key, row.insurer_premium,
                  row.incoming_commission)] = source_row_number
    return sim_rows


def _rule_for(rules, insurer):
    """`insurer`'s declared policy-number match rule among the run's
    layouts, or None (RECON-MATCH-1) - keyed on the name normalisation the
    match key itself uses."""
    return (rules or {}).get(normalize.normalize_name(insurer))


def _book_key(rules, insurer, policy_no):
    return recon.policy_key_under(_rule_for(rules, insurer), recon.BOOK,
                                  insurer, policy_no)


def _book_index(rules=None):
    """match_key -> [(cycle_month_or_None, record_status_or_'NO_RECORD')]
    over the ENTIRE policy book (every cycle, every status)."""
    book = {}
    policies = models.Policy.objects.select_related(
        'ingestion_batch', 'commission_record')
    for p in policies:
        key = _book_key(rules, p.insurer, p.policy_no)
        try:
            status = p.commission_record.status
        except models.CommissionRecord.DoesNotExist:
            status = 'NO_RECORD'
        cycle = (p.ingestion_batch.cycle_month
                 if p.ingestion_batch_id else None)
        book.setdefault(key, []).append((cycle, status))
    return book


def _mismatch_flags(kwargs, record, ambiguous_policy):
    """Coarse, countable WHY-flags for one record verdict, derived from the
    production kwargs (never re-deciding the verdict)."""
    if kwargs['match_result'] == models.MatchResult.NOT_FOUND:
        return ['no_mis_row_for_policy']
    if ambiguous_policy:
        return ['book_identity_shared_by_2_plus_records']
    if (kwargs['match_result'] == models.MatchResult.MISMATCH
            and kwargs['insurer_mis_row'] is None):
        return ['mis_rows_conflict_for_policy']
    flags = []
    if kwargs['premium_matched'] is not True:
        if kwargs['insurer_premium'] is None:
            flags.append('mis_premium_missing')
        elif record.policy.net_premium is None:
            flags.append('book_premium_missing')
        else:
            flags.append('premium_differs')
    if kwargs['incoming_exceeds_outgoing'] is None:
        if kwargs['incoming_commission'] is None:
            flags.append('mis_commission_missing')
        else:
            flags.append('outgoing_uncomputed')
    elif kwargs['incoming_exceeds_outgoing'] is False:
        flags.append('outgoing_at_or_above_incoming')
    return flags


def _reconcile_records(records, index, tolerance, rules=None):
    """Production-verdict pass over `records` against a match_key index of
    UNSAVED rows. Returns (verdict_counter, flag_counter, variance_stats)."""
    rec_key = {r.id: _book_key(rules, r.policy.insurer, r.policy.policy_no)
               for r in records}
    key_n = Counter(rec_key.values())
    verdicts = Counter()
    flags = Counter()
    variances = {'compared': 0, 'exact': 0, 'within_1_rupee': 0,
                 'max_abs': Decimal('0')}
    for record in records:
        key = rec_key[record.id]
        ambiguous_policy = key_n[key] > 1 and key in index
        kwargs, _mis, _amb = recon._reconcile_one(
            record, index, ambiguous_policy=ambiguous_policy,
            tolerance=tolerance,
            match_rule=_rule_for(rules, record.policy.insurer))
        verdicts[kwargs['match_result']] += 1
        for f in _mismatch_flags(kwargs, record, ambiguous_policy):
            flags[f] += 1
        v = kwargs['premium_variance']
        if v is not None:
            variances['compared'] += 1
            if v == 0:
                variances['exact'] += 1
            if abs(v) <= 1:
                variances['within_1_rupee'] += 1
            variances['max_abs'] = max(variances['max_abs'], abs(v))
    return verdicts, flags, variances


def dry_run(cycle_month, sources):
    """The stage-1 report. `sources` is a list of dicts:
        {'filename': str, 'data': bytes, 'layout': <declaration dict>}
    Returns the report dict; raises DryRunWriteError if any write-bearing
    table count moved (and rolls everything back regardless)."""
    with transaction.atomic():
        before = _table_counts()
        report = _dry_run_inner(cycle_month, sources, before)
        after = _table_counts()
        report['writes_check'] = {'before': before, 'after': after,
                                  'clean': after == before}
        # The belt AND the braces: roll back no matter what happened above.
        transaction.set_rollback(True)
    if not report['writes_check']['clean']:
        raise DryRunWriteError(
            'dry_run changed table counts (rolled back): %r -> %r'
            % (before, after))
    return report


def _dry_run_inner(cycle_month, sources, before_counts):
    records = list(recon.default_scope_for_cycle(cycle_month))
    tolerance = recon_config.premium_tolerance(cycle_month)
    # RECON-MATCH-1: each insurer's declared policy-number rule, read from
    # the run's own layouts, so both sides of every join key go through it.
    rules = {}
    for src in sources:
        declared, _ins = recon_statement_maps.build_mapping_from_decl(
            src['layout'])
        rule = recon.policy_no_match_rule_of(declared)
        if rule is not None:
            rules[normalize.normalize_name(src['layout']['insurer'])] = rule
    book = _book_index(rules)
    scope_keys = {_book_key(rules, r.policy.insurer, r.policy.policy_no)
                  for r in records}
    scope_by_insurer = Counter(r.policy.insurer for r in records)

    report = {
        'cycle_month': str(cycle_month),
        'premium_tolerance': str(tolerance),
        'scope_records': len(records),
        'scope_by_insurer': dict(scope_by_insurer),
        'files': [],
    }
    all_valid_rows = []
    statement_insurers = set()

    for src in sources:
        entry = {'filename': src['filename'], 'parse': 'ok'}
        report['files'].append(entry)
        decl = src['layout']
        mapping, insurer = recon_statement_maps.build_mapping_from_decl(decl)
        entry['declared_insurer'] = decl['insurer']
        entry['insurer_in_master'] = insurer is not None
        try:
            parsed = recon.parse_mis_workbook(src['data'], mapping=mapping)
        except ValueError as exc:
            entry['parse'] = 'refused'
            entry['refusal'] = str(exc)
            continue
        # Only AFTER a successful parse: a file that refuses to parse has
        # NOT supplied a statement, and its insurer must still appear in
        # the no-statement breakdown (refuter finding, s107 - the add sat
        # above the try and would have undercounted).
        if insurer is not None:
            statement_insurers.add(insurer.canonical_name)
        entry['rows_parsed'] = len(parsed)
        entry['column_presence'] = {
            c: sum(1 for _n, cell in parsed
                   if cell.get(c) is not None
                   and str(cell.get(c)).strip() != '')
            for c in recon.MIS_COLUMNS}

        sim_rows = _simulate_staging(parsed, insurer,
                                     recon.policy_no_wrap_of(mapping),
                                     recon.policy_no_match_rule_of(mapping))
        entry['row_status'] = dict(Counter(r.status for r in sim_rows))
        entry['error_reasons'] = dict(Counter(
            r.reason[:60] for r in sim_rows
            if r.status == models.InsurerMisRowStatus.ERROR))

        valid = [r for r in sim_rows
                 if r.status == models.InsurerMisRowStatus.UNMATCHED]
        all_valid_rows.extend(valid)
        side = Counter()
        not_reconcilable = Counter()
        for r in valid:
            if r.match_key in scope_keys:
                side['matches_reconcilable_record'] += 1
            elif r.match_key in book:
                side['in_book_not_reconcilable'] += 1
                for cycle, status in book[r.match_key]:
                    not_reconcilable['%s %s' % (cycle, status)] += 1
            else:
                side['unknown_to_book'] += 1
        entry['mis_row_fate'] = dict(side)
        entry['in_book_not_reconcilable_detail'] = dict(not_reconcilable)

        # Record-side production verdicts for THIS insurer's slice of the
        # scope against THIS file alone (the per-statement view).
        if insurer is not None:
            # Same normalisation the match key itself uses, so a scoped
            # record whose stored insurer spelling differs only trivially
            # from the canonical cannot fall out of the per-file view.
            want = normalize.normalize_name(insurer.canonical_name)
            subset = [r for r in records
                      if normalize.normalize_name(r.policy.insurer) == want]
            index = {}
            for r in valid:
                index.setdefault(r.match_key, []).append(r)
            verdicts, flags, variances = _reconcile_records(
                subset, index, tolerance, rules)
            entry['insurer_scope_records'] = len(subset)
            entry['record_verdicts'] = {k: v for k, v in verdicts.items()}
            entry['verdict_flags'] = dict(flags)
            entry['premium_variance'] = {
                k: str(v) for k, v in variances.items()}

    # The combined view: every parsed statement as ONE MIS universe against
    # the FULL cycle scope - the closest shape to a production cycle run.
    index_all = {}
    for r in all_valid_rows:
        index_all.setdefault(r.match_key, []).append(r)
    verdicts, flags, variances = _reconcile_records(
        records, index_all, tolerance, rules)
    no_statement = Counter()
    for r in records:
        if r.policy.insurer not in statement_insurers:
            no_statement[r.policy.insurer] += 1
    report['combined'] = {
        'record_verdicts': {k: v for k, v in verdicts.items()},
        'verdict_flags': dict(flags),
        'premium_variance': {k: str(v) for k, v in variances.items()},
        'scope_records_with_no_statement_for_their_insurer':
            dict(no_statement),
    }
    return report
