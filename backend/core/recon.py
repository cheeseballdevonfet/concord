"""M4 - Reconciliation engine (Sprint 3).

Match insurer MIS against the Master Payout, per PROPOSAL section 6:
  1. policy-number match   (is there an insurer MIS row for this policy?)
  2. premium-amount match  (does the insurer-reported premium equal ours?)
  3. incoming > outgoing   (does the commission we RECEIVE from the insurer
                            exceed what we PAY the partner? out >= in is a loss
                            / zero-margin flag)
Result per CommissionRecord: MATCHED / MISMATCH / NOT_FOUND. Any non-MATCHED
outcome routes to a PAYOUT HOLD that carries to the next cycle until a reviewer
releases it (the HOLD branch of the process flow).

SAFETY POSTURE (NO SILENT WRONG PAYOUT, applied to reconciliation): a check
that cannot be confirmed is never quietly passed. A missing MIS row, a missing
insurer premium, an uncomputed outgoing figure, or two conflicting MIS rows for
one policy all leave the relevant field NULL and route the record to a surfaced
HOLD - never coerced to a matching 0 / True.

This module does NOT touch the commission engine (sign-off seam (a)): it reads
the already-computed CommissionRecord figures and never recomputes a payout. It
DOES write the insurer-reported `incoming_commission` onto a matched
CommissionRecord (the field exists for exactly this out-vs-in check); it never
writes a blessed money field (gross/gst/tds/net).

The "outgoing" side of check 3 (OUTGOING_BASIS below) is CONFIRMED by
BeyondSure finance: net_payable - "the amount which we pay to the partner"
(2026-07-06 reply; WORKLOG section 2). It is a single named constant +
snapshotted per item (outgoing_basis) so a future change recomputes cleanly and
old items stay explainable. Reconciliation only FLAGS for human review; it
changes no payout number and recomputes no blessed figure.

Insurer MIS format is OQ-4 (not yet locked): the parser uses a best-effort
header-alias map by default, and (U-4(iii), the standing OQ-4 mitigation)
an operator-editable PER-INSURER column mapping (models.MisColumnMapping -
versioned+audited config DATA, never code) when the import names one.
DR-1c: the on-disk container is byte-sniffed (misfile.py) - real XLSX,
HDFC-style tab-separated-text-named-.xls, and ICICI-style CSV all import
through one shared header/row pipeline; any other container fails LOUD.
"""
import io
import re
from types import SimpleNamespace
from collections import Counter
from datetime import timedelta
from decimal import Decimal

import openpyxl
from django.db import transaction
from django.utils import timezone

from core import (ingestion, misbinary, misfile, models, normalize,
                  notifications, recon_config)

# WHICH CommissionRecord figure is the "outgoing" side of the incoming>outgoing
# loss check. CONFIRMED by BeyondSure finance (2026-07-06): net_payable - "the
# amount which we pay to the partner". Single source: change here + re-
# reconcile. Snapshotted per item as ReconciliationItem.outgoing_basis so an
# item stays explainable if the basis is ever changed.
OUTGOING_BASIS = 'net_payable'

ZERO = Decimal('0')

# PAY-6 / AUD-P4-001: the audited action for one reconciliation run. Single
# source - audit.py labels it and the tests assert on it; kept as the name the
# earlier reconcile_workbook row already used, so the existing trail stays
# continuous rather than splitting into two vocabularies.
RUN_AUDIT_ACTION = 'recon_run_reconciled'

# How many held record ids ride the audit row (bounded like calc_runs'
# ID_SAMPLE_CAP; the full set is always re-derivable from the items).
HOLD_ID_SAMPLE_CAP = 50
# Amounts are stored as DecimalField(max_digits=14, decimal_places=2): at most
# 12 integer digits. A larger figure must be SURFACED as an ERROR row at
# staging (never let it reach the DB and raise a numeric-overflow DataError on
# Postgres, which would abort the run mid-stage).
AMOUNT_MAX = Decimal('1E12')


# ---------------------------------------------------------------------------
# Matching key (canonical insurer | normalised policy number)
# ---------------------------------------------------------------------------

def policy_match_key(insurer, policy_no):
    """The identity an insurer MIS row and a Policy are matched on. Excludes
    issue_date (an insurer MIS rarely carries it), so a policy number reused
    across periods for one insurer yields a key shared by >1 policy - that is
    surfaced as AMBIGUOUS, never silently resolved to one."""
    return '%s|%s' % (normalize.normalize_name(insurer),
                      normalize.normalize_policy_no(policy_no))


BOOK = 'book'
STATEMENT = 'statement'
_NOT_ALNUM = re.compile(r'[^A-Z0-9]')


def validate_match_pattern(value, field):
    """'' or a regex with exactly ONE capturing group (RECON-MATCH-1).
    LOUD ValueError otherwise - a rule that cannot yield one core must fail
    at the mapping save, never at import."""
    value = (value or '').strip()
    if not value:
        return ''
    if len(value) > 100:
        raise ValueError('%s is at most 100 characters.' % field)
    try:
        compiled = re.compile(value)
    except re.error as exc:
        raise ValueError('%s is not a valid pattern: %s.' % (field, exc))
    if compiled.groups != 1:
        raise ValueError('%s must have exactly one capturing group (the '
                         'match core), got %d.' % (field, compiled.groups))
    return value


def policy_no_match_rule_of(mapping):
    """(book_regex or None, statement_regex or None), or None when the
    mapping declares no match rule - the ONE reader of the two fields."""
    if mapping is None:
        return None
    book = (getattr(mapping, 'policy_no_book_pattern', '') or '').strip()
    stmt = (getattr(mapping, 'policy_no_statement_pattern', '') or '').strip()
    if not (book or stmt):
        return None
    return (re.compile(book) if book else None,
            re.compile(stmt) if stmt else None)


def policy_key_under(rule, side, insurer, policy_no):
    """The match key under a declared rule (RECON-MATCH-1). No rule: exactly
    policy_match_key. A rule: the number's letters-and-digits form, or the
    pattern's captured core when the form FULLY matches this side's pattern.
    Both sides of one run go through here with the same rule."""
    if rule is None:
        return policy_match_key(insurer, policy_no)
    form = _NOT_ALNUM.sub('', normalize.normalize_policy_no(policy_no))
    pattern = rule[0] if side == BOOK else rule[1]
    if pattern is not None:
        found = pattern.fullmatch(form)
        if found:
            form = found.group(1)
    return '%s|%s' % (normalize.normalize_name(insurer), form)


# ---------------------------------------------------------------------------
# Parse an insurer-MIS workbook into canonical cells (header-alias driven)
# ---------------------------------------------------------------------------

MIS_COLUMNS = ('policy_no', 'insurer', 'premium', 'incoming_commission')
_MIS_HEADER_ALIASES = {
    'policy no': 'policy_no',
    'policy number': 'policy_no',
    'policy_no': 'policy_no',
    'policy': 'policy_no',
    'insurer': 'insurer',
    'insurer company': 'insurer',
    'insurer name': 'insurer',
    'company name': 'insurer',
    'company': 'insurer',
    'premium': 'premium',
    'net premium': 'premium',
    'premium amount': 'premium',
    'gross premium': 'premium',
    'incoming commission': 'incoming_commission',
    'incoming': 'incoming_commission',
    'commission': 'incoming_commission',
    'insurer commission': 'incoming_commission',
    'commission receivable': 'incoming_commission',
    'commission amount': 'incoming_commission',
}


def parse_mis_workbook(fileobj, sheet_name='', header_row_index=0,
                       mapping=None):
    """Return a list of (source_row_number, cell) where cell is keyed by the
    canonical MIS_COLUMNS. Without `mapping`, header labels are matched via
    the generic _MIS_HEADER_ALIASES (case-insensitive best effort). With a
    MisColumnMapping (U-4(iii)), ONLY its column_map labels match (exact,
    normalised) and its sheet/header-row settings apply unless explicitly
    overridden - a named per-insurer layout must never silently fall back
    to a generic guess. A source header resolving to more than one
    canonical column keeps the FIRST (deterministic); missing canonical
    columns simply come back absent and are caught by validation.

    DR-1c: the on-disk container is byte-SNIFFED, never inferred from the
    filename - real XLSX opens via openpyxl; delimited TEXT (the real HDFC
    tab-separated-despite-.xls and ICICI CSV shapes) reads via misfile into
    the same sheet-like rows; any other container is a LOUD ValueError,
    never a guessed parse.

    XLS-XLSB-1: a genuine legacy .xls (OLE2) and an .xlsb are read by
    core.misbinary into the SAME sheet-like rows the .xlsx branch gives for
    that workbook, so everything below this point is one pipeline."""
    if mapping is not None:
        sheet_name = sheet_name or mapping.sheet_name
        if not header_row_index:
            header_row_index = mapping.header_row_index
    raw = misfile.read_bytes(fileobj)
    # RECON-1: a gzip wrapper is peeled BEFORE the container is classified,
    # so the inner file is judged on its own bytes. Two real HDFC statements
    # arrive this way (named .zip, actually gzip, tab-separated text
    # inside); before this they were refused as 'unrecognised binary'.
    raw = misfile.unwrap_compressed(raw)
    kind = misfile.sniff_kind(raw)
    if kind == misfile.KIND_OLE2:
        all_rows = misbinary.rows_from_xls(raw, sheet_name)
    elif kind == misfile.KIND_XLSB:
        all_rows = misbinary.rows_from_xlsb(raw, sheet_name)
    elif kind == misfile.KIND_TEXT:
        if sheet_name:
            raise ValueError(
                'sheet %r was requested but the file is delimited text '
                '(CSV / tab-separated), which has no sheets - check that '
                'the right insurer layout was picked for this file.'
                % sheet_name)
        all_rows = misfile.rows_from_delimited_text(raw)
    else:
        wb = openpyxl.load_workbook(io.BytesIO(raw), read_only=True,
                                    data_only=True)
        try:
            if sheet_name:
                if sheet_name not in wb.sheetnames:
                    raise ValueError('sheet %r not found (sheets: %s)' % (
                        sheet_name, ', '.join(wb.sheetnames)))
                ws = wb[sheet_name]
            else:
                ws = wb.worksheets[0]
            all_rows = list(ws.iter_rows(values_only=True))
        finally:
            wb.close()

    if header_row_index >= len(all_rows):
        raise ValueError('header_row_index %d past end of sheet (%d rows)' % (
            header_row_index, len(all_rows)))
    header = all_rows[header_row_index]
    if mapping is not None:
        label_for = {normalize.normalize_name(lbl): canonical
                     for canonical, lbl in mapping.column_map.items()
                     if lbl}
    # RECON-POSTINGS-1: the mapping's DECLARED posting column (never a
    # guessed one). Absent from the file -> no posting refs -> a policy's
    # differing rows HOLD as ambiguous, exactly as before.
    posting_label = normalize.normalize_name(
        getattr(mapping, 'posting_ref_column', '') or '') \
        if mapping is not None else ''
    posting_idx = None
    col_for = {}
    for i, raw_label in enumerate(header):
        label = normalize.normalize_name(raw_label)
        if posting_label and posting_idx is None and label == posting_label:
            posting_idx = i
        canonical = (label_for.get(label) if mapping is not None
                     else _MIS_HEADER_ALIASES.get(label))
        if canonical and canonical not in col_for:
            col_for[canonical] = i
    # STMT-COLS-1: a file with no policy-number column under the chosen
    # layout (or, with none, under any generic header) is the wrong file
    # or the wrong layout. It is refused whole, naming what was looked
    # for. Staging it gave one 'Missing policy_no.' ERROR per row and a
    # run that read as imported (hosted 2026-10-21: 14 files of 12
    # insurers under one layout - 679 rows, every one ERROR).
    if 'policy_no' not in col_for:
        raise ValueError(_no_policy_column_reason(header, mapping))

    rows = []
    for offset, r in enumerate(all_rows[header_row_index + 1:]):
        if all(c is None or str(c).strip() == '' for c in r):
            continue
        cell = {}
        for canonical, idx in col_for.items():
            cell[canonical] = r[idx] if idx < len(r) else None
        if posting_idx is not None:
            cell[POSTING_REF] = (r[posting_idx]
                                 if posting_idx < len(r) else None)
        source_row_number = header_row_index + 1 + offset + 1  # 1-based sheet
        rows.append((source_row_number, cell))
    return rows


def _no_policy_column_reason(header, mapping):
    """The refusal text for a statement with no policy-number column:
    what the layout looks for, and the columns the file does have."""
    have = [str(h).strip() for h in header
            if h is not None and str(h).strip()]
    shown = ', '.join(have[:8]) + (', ...' if len(have) > 8 else '')
    if mapping is not None:
        want = (mapping.column_map or {}).get('policy_no') or ''
        return ('no policy number column - layout %r reads it from column '
                '%r, which this file does not have (its columns: %s). Is '
                "this the right insurer's file, and the right layout?"
                % (mapping.name, want, shown or 'none'))
    return ('no policy number column found (its columns: %s) - pick the '
            "insurer's layout." % (shown or 'none'))


# ---------------------------------------------------------------------------
# Classify one MIS cell into staging-row fields (validity only; the
# MATCHED / UNMATCHED / AMBIGUOUS cross-reference happens at reconcile time)
# ---------------------------------------------------------------------------

def _mis_decimal(value):
    """(decimal_or_None, present, parse_error). A blank cell is optional
    (None, absent); a PRESENT but unparseable cell is an error to surface,
    never a guessed magnitude."""
    if value is None or str(value).strip() == '':
        return None, False, False
    v = ingestion.parse_decimal(value)
    if v is None:
        return None, True, True
    return v, True, False


# STMT-COLS-1: the reason a statement row with no policy number stages
# under. Every ERROR row of hosted's July statements (31 rows, 10 files)
# was one - a total, note or blank-key line - so the import line counts
# them apart from rows whose values could not be read.
NO_POLICY_REASON = 'Missing policy_no.'


def mis_error_split(run):
    """A run's ERROR rows split two ways: rows with no policy number
    (`no_policy_no` - a statement's total or note lines) and the rest
    (`other` - a value that could not be read, an unknown insurer)."""
    errors = run.mis_rows.filter(status=models.InsurerMisRowStatus.ERROR)
    no_policy = errors.filter(reason=NO_POLICY_REASON).count()
    return {'no_policy_no': no_policy,
            'other': errors.count() - no_policy}


def policy_no_wrap_of(mapping):
    """(prefix, suffix) from a MisColumnMapping, or None when it declares
    no wrap - the ONE reader of the two fields (s109 follow-on 5)."""
    if mapping is None:
        return None
    prefix = (getattr(mapping, 'policy_no_prefix', '') or '').strip()
    suffix = (getattr(mapping, 'policy_no_suffix', '') or '').strip()
    return (prefix, suffix) if (prefix or suffix) else None


def _classify_mis_cell(cell, seen, default_insurer=None, policy_no_wrap=None,
                      match_rule=None):
    """Return Ingestion-style field dict (status/reason + parsed + resolved) for
    one canonical MIS cell. `seen` maps (match_key, premium, incoming) already
    staged VALID in THIS run -> its source row number (exact-duplicate guard).
    `default_insurer` (from a per-insurer MisColumnMapping, U-4(iii)) is the
    file's insurer, used ONLY when a row itself carries no insurer column - the
    real single-insurer-statement case. Pure w.r.t. the DB except the read-only
    insurer-master lookup."""
    policy_no = ingestion._cell_str(cell.get('policy_no')).strip()
    # s109 follow-on 5: a DECLARED per-insurer wrap rebuilds the book's
    # spelling from the core the statement prints (Raheja: '010' + core +
    # '00000'). Applied only to a non-empty number, only when the mapping
    # declares it; the statement's own spelling stays in the row's raw JSON.
    if policy_no and policy_no_wrap:
        policy_no = '%s%s%s' % (policy_no_wrap[0], policy_no, policy_no_wrap[1])
    insurer_raw = ingestion._cell_str(cell.get('insurer')).strip()
    premium, _pp, perr = _mis_decimal(cell.get('premium'))
    incoming, _ip, ierr = _mis_decimal(cell.get('incoming_commission'))
    # s107 follow-on 45: stored 2dp ROUND_HALF_UP, as the policy side is
    # (ingestion._store_money) - the two premiums the check compares are
    # rounded in ONE mode, so a .xx5 that appears identically in the book
    # and the statement matches (the second refuter round's propagation).
    premium = ingestion._store_money(premium)
    incoming = ingestion._store_money(incoming)

    fields = dict(policy_no=policy_no, insurer_raw=insurer_raw,
                  insurer_premium=premium, incoming_commission=incoming,
                  resolved_insurer=None, match_key='')

    def out(status, reason='', **extra):
        d = dict(fields, status=status, reason=reason)
        d.update(extra)
        return d

    # 1. Structure: identifier + parseable amounts.
    if not policy_no:
        return out(models.InsurerMisRowStatus.ERROR, NO_POLICY_REASON)
    bad = []
    if perr:
        bad.append('premium %r' % cell.get('premium'))
    if ierr:
        bad.append('incoming_commission %r' % cell.get('incoming_commission'))
    if bad:
        return out(models.InsurerMisRowStatus.ERROR,
                   'Unparseable amount(s): %s.' % ', '.join(bad))
    oversized = [(name, amt, column) for name, amt, column in (
        ('premium', premium, 'insurer_premium'),
        ('incoming_commission', incoming, 'incoming_commission'))
        if amt is not None and not (-AMOUNT_MAX < amt < AMOUNT_MAX)]
    if oversized:
        # An amount that does not fit its column (14 digits, 2 after the
        # point) is not stored: storing it makes PostgreSQL and MySQL refuse
        # the whole upload, which SQLite never showed (MYSQL-COPY-1). EVERY
        # such amount is left out, not just the one the reason names; the
        # values stay in the reason and in the row's raw cells.
        name, amt, _ = oversized[0]
        return out(models.InsurerMisRowStatus.ERROR,
                   'Amount %s out of range (max 12 integer digits): %s.'
                   % (name, amt), **{c: None for _, _, c in oversized})

    # 2. Insurer must resolve to the master (else the match key is unreliable).
    #    A per-insurer mapping may pin the file's insurer, so a MIS that carries
    #    no per-row insurer column (the real single-insurer statement) still
    #    resolves - the mapping's insurer is used ONLY when the row names none.
    if insurer_raw:
        insurer = ingestion.resolve_insurer(insurer_raw)
    elif default_insurer is not None:
        insurer = default_insurer
        insurer_raw = default_insurer.canonical_name
        fields['insurer_raw'] = insurer_raw
    else:
        insurer = None
    if insurer is None:
        return out(models.InsurerMisRowStatus.ERROR,
                   'Unresolved insurer %r - add it to the insurer master or '
                   'an alias, then re-run.' % insurer_raw)
    key = policy_key_under(match_rule, STATEMENT, insurer.canonical_name,
                           policy_no)
    fields['resolved_insurer'] = insurer
    fields['match_key'] = key

    # 3. Exact duplicate within this run (same identity AND same amounts).
    sig = (key, premium, incoming)
    if sig in seen:
        return out(models.InsurerMisRowStatus.DUPLICATE,
                   'Duplicate of MIS row %d in this run (identical).'
                   % seen[sig],
                   resolved_insurer=insurer, match_key=key)

    # 4. Valid, pending cross-reference at reconcile -> UNMATCHED provisionally.
    return out(models.InsurerMisRowStatus.UNMATCHED, '',
               resolved_insurer=insurer, match_key=key)


@transaction.atomic
def stage_mis_run(run, parsed_rows, default_insurer=None, policy_no_wrap=None,
                  match_rule=None):
    """Classify every parsed MIS cell into an InsurerMisRow. Idempotent per
    call: clears any prior rows first. Leaves the run UPLOADED (staged, not yet
    reconciled). `default_insurer` (a per-insurer mapping's pinned insurer) is
    applied to any row that carries no insurer column."""
    run.mis_rows.all().delete()
    seen = {}
    created = []
    for source_row_number, cell in parsed_rows:
        result = _classify_mis_cell(cell, seen, default_insurer=default_insurer,
                                    policy_no_wrap=policy_no_wrap,
                                    match_rule=match_rule)
        row = models.InsurerMisRow.objects.create(
            run=run, source_row_number=source_row_number,
            raw=ingestion._jsonable_raw(cell), **result)
        created.append(row)
        if row.status == models.InsurerMisRowStatus.UNMATCHED:
            seen[(row.match_key, row.insurer_premium,
                  row.incoming_commission)] = source_row_number
    run.status = models.ReconciliationRunStatus.UPLOADED
    run.save(update_fields=['status', 'updated_at'])
    return created


# ---------------------------------------------------------------------------
# Reconcile: match staged MIS rows against the Master Payout records
# ---------------------------------------------------------------------------

# RECON-POSTINGS-1 (D-76): the staged row's raw JSON key carrying the value
# of the mapping's DECLARED posting column.
POSTING_REF = 'posting_ref'


def policy_key_label(record):
    """The policy number as the audit row names it."""
    return record.policy.policy_no


def _summed_postings(cands):
    """(premium, total incoming) when `cands` are SEPARATE POSTINGS of one
    policy's commission, else None.

    Postings, all four or nothing: more than one distinct amount among the
    rows; every row carries a non-blank posting reference (the mapping's
    declared column); the references are all DIFFERENT; and every row states
    the SAME premium with a commission present. A repeated reference is a
    duplicate row, a differing premium is a different receivable, a missing
    reference is an undeclared layout - each stays the ambiguous HOLD. If
    this is wrong it understates what came in, which HOLDS; it can never
    invent a receivable the statement does not print."""
    if len({(r.insurer_premium, r.incoming_commission) for r in cands}) < 2:
        return None
    refs = [str((r.raw or {}).get(POSTING_REF) or '').strip() for r in cands]
    if not all(refs) or len(set(refs)) != len(refs):
        return None
    premiums = {r.insurer_premium for r in cands}
    if len(premiums) != 1 or None in premiums:
        return None
    if any(r.incoming_commission is None for r in cands):
        return None
    return (cands[0].insurer_premium,
            sum((r.incoming_commission for r in cands), ZERO))


# ---------------------------------------------------------------------------
# CARRY-VERDICT-1 (2026-10-06): what a LATER month's run may say about a hold
# carried in from an earlier month
# ---------------------------------------------------------------------------
# A run changes a carried record's verdict only when it has NEW EVIDENCE
# about that policy - a row of its own statement. Until this rule, a run
# that had nothing about a carried policy wrote a fresh NOT_FOUND over what
# the earlier statement had shown, and recording "no statement received"
# for a later month did it to EVERY carried hold of that insurer: on the
# real July book 31 holds made on an insurer's own figures (19 "we pay as
# much or more than the insurer paid", 11 "premium differs", 1 both) became
# "No statement received ... for August 2026" with the figures gone - the
# wording finance releases on trust (D-74). So the new item RESTATES the
# earlier verdict; only the cycle and the carry count move.

# Everything a verdict SAYS. The lifecycle fields (hold_state,
# first_held_cycle, first_held_at, sla_escalated_at, cycles_carried) are
# deliberately not here: reconcile_run derives those for every held item.
RESTATED_FIELDS = (
    'match_result', 'insurer_mis_row', 'insurer_premium', 'premium_variance',
    'premium_matched', 'incoming_commission', 'outgoing_commission',
    'outgoing_basis', 'commission_margin', 'incoming_exceeds_outgoing',
    'payout_hold', 'hold_reason')


def _is_carried_hold(prior, cycle_month):
    """True when `prior` is an OPEN hold made in a cycle BEFORE
    `cycle_month`. A same-cycle re-run is a correction of that cycle and is
    not a carry."""
    return (prior is not None and prior.payout_hold
            and prior.hold_state == models.HoldState.OPEN
            and prior.cycle_month is not None
            and prior.cycle_month < cycle_month)


def _restated_verdict(prior):
    return {f: getattr(prior, f) for f in RESTATED_FIELDS}


def belongs_to_cycle(record, cycle_month):
    """True when the record's policy was ingested FOR `cycle_month` - as
    opposed to a hold carried into that cycle's scope from an earlier one."""
    batch = record.policy.ingestion_batch
    return batch is not None and batch.cycle_month == cycle_month


def _reconcile_one(record, index, ambiguous_policy=False, tolerance=ZERO,
                   match_rule=None):
    """Compute the ReconciliationItem field dict for one CommissionRecord
    against the MIS index (match_key -> [InsurerMisRow]). Returns
    (item_kwargs, matched_row_or_None, ambiguous_rows). No DB writes; the hold
    lifecycle + carry-forward + row side-effects are applied by reconcile_run.
    `ambiguous_policy` is set by the caller when >1 scoped record shares this
    policy's match_key and a MIS row exists for it. `tolerance` (RECON-TOL) is
    the absolute premium-match tolerance; 0 = exact (byte-identical)."""
    policy = record.policy
    key = policy_key_under(match_rule, BOOK, policy.insurer, policy.policy_no)
    cands = index.get(key, [])
    base = dict(cycle_month=None, outgoing_basis=OUTGOING_BASIS,
                insurer_mis_row=None, insurer_premium=None,
                premium_variance=None, premium_matched=None,
                incoming_commission=None, outgoing_commission=None,
                commission_margin=None, incoming_exceeds_outgoing=None)

    # Policy-side identity ambiguity: >1 scoped record shares this identity
    # (a renewal reuses insurer+policy_no; match_key excludes issue_date) AND a
    # MIS row exists for it. A single insurer receivable cannot be attributed
    # to one of them, so HOLD every such record (never silently double-count
    # one receivable onto two payouts) and surface the MIS rows as AMBIGUOUS.
    if ambiguous_policy:
        return dict(base, match_result=models.MatchResult.MISMATCH,
                    payout_hold=True,
                    hold_reason='Policy identity %s / %s is shared by more '
                    'than one record this cycle (e.g. a renewal reusing the '
                    'number); a single insurer MIS row cannot be attributed - '
                    'resolve before reconciling.'
                    % (policy.policy_no, policy.insurer)), None, cands

    # Check 1: no MIS row for this policy -> NOT_FOUND (hold, carry).
    if not cands:
        return dict(base, match_result=models.MatchResult.NOT_FOUND,
                    payout_hold=True,
                    hold_reason='No insurer MIS row found for policy %s (%s).'
                    % (policy.policy_no, policy.insurer)), None, []

    # >1 MIS row with DIFFERING amounts for one identity -> ambiguous (hold).
    distinct = {}
    for r in cands:
        distinct.setdefault((r.insurer_premium, r.incoming_commission),
                            []).append(r)
    # RECON-POSTINGS-1 (D-76): rows the layout DECLARES as separate
    # postings (same premium, distinct posting references) are one
    # receivable paid in parts - summed, never held as ambiguous.
    postings = _summed_postings(cands) if len(distinct) > 1 else None
    if len(distinct) > 1 and postings is None:
        return dict(base, match_result=models.MatchResult.MISMATCH,
                    payout_hold=True,
                    hold_reason='%d insurer MIS rows match policy %s with '
                    'differing premium/commission - ambiguous; resolve before '
                    'reconciling.' % (len(cands), policy.policy_no)), \
            None, cands

    mis = cands[0]
    insurer_premium = mis.insurer_premium
    incoming = mis.incoming_commission
    if postings is not None:
        insurer_premium, incoming = postings
    outgoing = getattr(record, OUTGOING_BASIS)   # net_payable; None on calc HOLD

    # Check 2: premium match within the configured tolerance (RECON-TOL). The
    # variance is ALWAYS recorded + surfaced; tolerance 0 = exact equality, so
    # the default is byte-identical to pre-DR-1.
    if insurer_premium is not None and policy.net_premium is not None:
        premium_variance = insurer_premium - policy.net_premium
        premium_matched = (abs(premium_variance) <= tolerance)
    else:
        premium_variance = None
        premium_matched = False

    # Check 3: incoming strictly > outgoing (out >= in is a loss/zero-margin).
    if incoming is not None and outgoing is not None:
        commission_margin = incoming - outgoing
        incoming_exceeds_outgoing = incoming > outgoing
    else:
        commission_margin = None
        incoming_exceeds_outgoing = None

    reasons = []
    if premium_matched is not True:
        if insurer_premium is None:
            reasons.append('insurer premium missing in MIS')
        elif policy.net_premium is None:
            reasons.append('policy net premium missing')
        else:
            reasons.append('premium differs by %s (MIS %s vs payout %s)'
                           % (premium_variance, insurer_premium,
                              policy.net_premium))
    if incoming_exceeds_outgoing is None:
        if incoming is None:
            reasons.append('incoming commission missing in MIS')
        else:
            reasons.append('outgoing payout not computed (record is on calc '
                           'HOLD)')
    elif incoming_exceeds_outgoing is False:
        reasons.append('outgoing %s >= incoming %s (out>=in / zero-margin)'
                       % (outgoing, incoming))

    matched_ok = (premium_matched is True
                  and incoming_exceeds_outgoing is True)
    if matched_ok:
        result = dict(base, match_result=models.MatchResult.MATCHED,
                      insurer_mis_row=mis, insurer_premium=insurer_premium,
                      premium_variance=premium_variance, premium_matched=True,
                      incoming_commission=incoming,
                      outgoing_commission=outgoing,
                      commission_margin=commission_margin,
                      incoming_exceeds_outgoing=True,
                      payout_hold=False, hold_reason='')
    else:
        result = dict(base, match_result=models.MatchResult.MISMATCH,
                      insurer_mis_row=mis, insurer_premium=insurer_premium,
                      premium_variance=premium_variance,
                      premium_matched=premium_matched,
                      incoming_commission=incoming,
                      outgoing_commission=outgoing,
                      commission_margin=commission_margin,
                      incoming_exceeds_outgoing=incoming_exceeds_outgoing,
                      payout_hold=True,
                      hold_reason='Reconciliation mismatch: %s.'
                      % '; '.join(reasons))
    return result, mis, []


@transaction.atomic
def reconcile_run(run, records, match_rule=None, not_found_reason=''):
    """Reconcile each CommissionRecord in `records` against the run's staged
    MIS rows, producing one ReconciliationItem per record for this cycle.
    Idempotent per run: clears this run's prior items and resets MIS-row
    cross-reference state first. Applies the payout-hold lifecycle + carry-
    forward (GAP-S3c) and writes the insurer `incoming_commission` onto each
    record whose MIS row was found. Sets the run RECONCILED. Returns a report
    dict. `not_found_reason` (RECON-NOSTMT-1) replaces the NOT_FOUND hold
    wording when the run stands for a statement that never arrived."""
    records = list(records)
    run.items.all().delete()
    # Reset cross-reference state so a re-run is well-defined (ERROR/DUPLICATE
    # are intrinsic to the row and preserved).
    run.mis_rows.exclude(status__in=[
        models.InsurerMisRowStatus.ERROR,
        models.InsurerMisRowStatus.DUPLICATE]).update(
        status=models.InsurerMisRowStatus.UNMATCHED, matched_policy=None)

    index = {}
    for row in run.mis_rows.filter(
            status=models.InsurerMisRowStatus.UNMATCHED):
        index.setdefault(row.match_key, []).append(row)

    # Policy-side identity ambiguity guard: a match_key shared by >1 scoped
    # record (a renewal reuses insurer+policy_no; match_key excludes issue_date)
    # cannot be attributed to a single insurer MIS row - all such records HOLD.
    rec_key = {rec.id: policy_key_under(match_rule, BOOK, rec.policy.insurer,
                                        rec.policy.policy_no)
               for rec in records}
    key_n = Counter(rec_key.values())

    # RECON-TOL: the premium-match tolerance effective for this cycle (CONFIG,
    # not code; default 0 = exact match -> byte-identical). Read once per run.
    tolerance = recon_config.premium_tolerance(run.cycle_month)

    report = dict(matched=0, mismatch=0, not_found=0, on_hold=0, total=0)
    holds_opened = []          # PAY-6: which records this run put on hold
    postings_summed = {}       # RECON-POSTINGS-1: policy_no -> rows summed
    for record in records:
        key = rec_key[record.id]
        ambiguous_policy = key_n[key] > 1 and key in index
        kwargs, matched_row, ambiguous_rows = _reconcile_one(
            record, index, ambiguous_policy=ambiguous_policy,
            tolerance=tolerance, match_rule=match_rule)
        kwargs['cycle_month'] = run.cycle_month
        if (not_found_reason
                and kwargs['match_result'] == models.MatchResult.NOT_FOUND):
            kwargs['hold_reason'] = not_found_reason[:500]

        # Payout-hold lifecycle + carry-forward (GAP-S3c). `prior` is the
        # record's latest surviving item (this run's items are cleared above),
        # i.e. its current hold if any.
        prior = record.reconciliations.order_by('-created_at', '-id').first()
        # CARRY-VERDICT-1: this run has no row for a policy carried in from
        # an earlier cycle - it has nothing new to say, so it restates what
        # the earlier run found instead of replacing it with "not found".
        if (kwargs['match_result'] == models.MatchResult.NOT_FOUND
                and _is_carried_hold(prior, run.cycle_month)):
            kwargs.update(_restated_verdict(prior))
        if kwargs['payout_hold']:
            kwargs['hold_state'] = models.HoldState.OPEN
            if (prior and prior.payout_hold
                    and prior.hold_state == models.HoldState.OPEN
                    and prior.first_held_cycle):
                kwargs['first_held_cycle'] = prior.first_held_cycle
                # DR-1 (RECON-SLA): carry the day-granularity anchor + the
                # escalation guard forward UNCHANGED, so hold-aging + the
                # first-escalation guarantee survive carry-forward. Fall back to
                # the prior item's created_at for pre-DR-1 holds with no anchor.
                kwargs['first_held_at'] = prior.first_held_at or prior.created_at
                kwargs['sla_escalated_at'] = prior.sla_escalated_at
                # Age only on a genuinely NEW cycle. A same-cycle re-run (a
                # corrected MIS re-upload) must NOT inflate cycles_carried.
                if prior.cycle_month != run.cycle_month:
                    kwargs['cycles_carried'] = prior.cycles_carried + 1
                else:
                    kwargs['cycles_carried'] = prior.cycles_carried
            else:
                kwargs['first_held_cycle'] = run.cycle_month
                kwargs['first_held_at'] = timezone.now()
                kwargs['sla_escalated_at'] = None
                kwargs['cycles_carried'] = 0
        else:
            kwargs['hold_state'] = ''
            kwargs['first_held_cycle'] = None
            kwargs['first_held_at'] = None
            kwargs['sla_escalated_at'] = None
            kwargs['cycles_carried'] = 0

        models.ReconciliationItem.objects.create(
            commission_record=record, run=run, **kwargs)

        # Supersede the record's prior OPEN hold: this run's evaluation
        # replaces it, so AT MOST ONE OPEN item exists per record (the current
        # hold). A superseded item can neither be released nor re-carried.
        if prior is not None and prior.hold_state == models.HoldState.OPEN:
            prior.hold_state = models.HoldState.SUPERSEDED
            prior.save(update_fields=['hold_state'])

        if matched_row is not None:
            matched_row.status = models.InsurerMisRowStatus.MATCHED
            matched_row.matched_policy = record.policy
            matched_row.save(update_fields=['status', 'matched_policy'])
            # Mirror the insurer-reported incoming onto the record (the field
            # exists for this out-vs-in check; the MIS row WAS found so the
            # value is genuinely known even on a premium/out>in MISMATCH).
            # Never a blessed money field.
            if record.incoming_commission != kwargs['incoming_commission']:
                record.incoming_commission = kwargs['incoming_commission']
                record.save(update_fields=['incoming_commission',
                                           'updated_at'])
            # RECON-POSTINGS-1: the OTHER postings that were summed into
            # this receivable are matched to the policy too - so the trail
            # shows every row that makes up the incoming figure.
            if _summed_postings(index.get(key, [])) is not None:
                for extra in index.get(key, []):
                    if extra.pk != matched_row.pk:
                        extra.status = models.InsurerMisRowStatus.MATCHED
                        extra.matched_policy = record.policy
                        extra.save(update_fields=['status',
                                                  'matched_policy'])
                postings_summed[policy_key_label(record)] = len(
                    index.get(key, []))
        for r in ambiguous_rows:
            if r.status != models.InsurerMisRowStatus.AMBIGUOUS:
                r.status = models.InsurerMisRowStatus.AMBIGUOUS
                r.save(update_fields=['status'])

        report['total'] += 1
        if kwargs['match_result'] == models.MatchResult.MATCHED:
            report['matched'] += 1
        elif kwargs['match_result'] == models.MatchResult.NOT_FOUND:
            report['not_found'] += 1
        else:
            report['mismatch'] += 1
        if kwargs['payout_hold']:
            report['on_hold'] += 1
            holds_opened.append(record.id)

    run.status = models.ReconciliationRunStatus.RECONCILED
    run.save(update_fields=['status', 'updated_at'])

    # PAY-6 / AUD-P4-001: ONE audit row per reconciliation RUN, written HERE -
    # at the single point every path passes through - rather than only in
    # reconcile_workbook. A run that put 23 real records on payout hold left
    # NO trail at all: the vocabulary had `recon_hold_released` but nothing
    # for the run or the holds it OPENS, so opening a hold was silent while
    # releasing one was audited. Same shape as calc_run_executed: who, which
    # file, and what it did.
    models.AuditLog.objects.create(
        actor=run.uploaded_by, action=RUN_AUDIT_ACTION,
        entity_type='ReconciliationRun', entity_id=str(run.pk),
        before_values=None,
        after_values={
            'cycle_month': str(run.cycle_month),
            'original_filename': run.original_filename,
            'notes': run.notes,
            'report': dict(report),
            # The holds this run OPENED, named - the half that was missing.
            'holds_opened': len(holds_opened),
            'holds_opened_record_ids': holds_opened[:HOLD_ID_SAMPLE_CAP],
            'mis_rows': run.mis_counts()['total'],
            # RECON-POSTINGS-1: which policies' incoming is a SUM of
            # several postings, and of how many rows (capped like the ids).
            'postings_summed': dict(
                sorted(postings_summed.items())[:HOLD_ID_SAMPLE_CAP]),
        })

    # Refuter s107: a run that evaluated ZERO records must be LOUD, never a
    # quiet RECONCILED. Legitimate (an insurer whose July records are all on
    # calc HOLD - IFFCO today) and pathological (an emptied scope) look the
    # same from here, so the sentence states both readings and a human
    # decides. STAGED only - no dispatch (seam (b)).
    if report['total'] == 0:
        notifications.emit(
            models.NotificationKind.RECON_MISMATCH,
            'Reconciliation evaluated ZERO records for %s' % run.cycle_month,
            body='Insurer MIS "%s" was staged and the run completed, but no '
                 'commission record was in its scope. Either every record of '
                 'this insurer is held upstream (calc HOLD), or the scope is '
                 'wrong - confirm which before treating this statement as '
                 'reconciled.' % (run.original_filename or 'import'),
            severity=models.NotificationSeverity.WARNING,
            entity_type='ReconciliationRun', entity_id=run.pk,
            recipient_hint='Finance', actor=run.uploaded_by)

    # M8 (U-8): STAGE ONE run-level notification when the reconcile flagged
    # anything for review (mismatch / not-found / a fresh payout hold). A fully
    # matched run is silent (no noise). STAGED only - no dispatch (seam (b)).
    flagged = report['mismatch'] + report['not_found']
    if flagged or report['on_hold']:
        notifications.emit(
            models.NotificationKind.RECON_MISMATCH,
            'Reconciliation flagged %d of %d for %s'
            % (flagged, report['total'], run.cycle_month),
            body='Insurer MIS "%s": %d matched, %d mismatch, %d not found, '
                 '%d on payout hold. Held items carry forward until Finance '
                 'releases them.'
                 % (run.original_filename or 'import', report['matched'],
                    report['mismatch'], report['not_found'], report['on_hold']),
            severity=(models.NotificationSeverity.CRITICAL if report['on_hold']
                      else models.NotificationSeverity.WARNING),
            entity_type='ReconciliationRun', entity_id=run.pk,
            recipient_hint='Finance', actor=run.uploaded_by)
    return report


# GENERIC-SCOPE-1 (2026-10-26): a statement read WITHOUT an insurer layout
# ("Generic") used to be checked against the WHOLE month. One insurer's file
# then marked every other insurer's record "not in the statement", held it,
# and replaced its earlier verdict - found while writing the user guide, and
# the one way a routine upload could quietly re-hold the month. Now a Generic
# statement checks only the records of the insurers it actually names (the
# insurers its rows resolved to). A file whose rows name no known insurer
# checks nothing. A pinned layout is unchanged (scope_for_run already slices).
def _insurers_in_statement(run, records):
    """`records` narrowed to the insurers the run's staged statement rows
    resolved to - the same rename-proof slice scope_for_run uses."""
    insurers = list(models.Insurer.objects.filter(
        pk__in=run.mis_rows.exclude(resolved_insurer=None)
        .values_list('resolved_insurer_id', flat=True).distinct()))
    ids = {i.pk for i in insurers}
    names = {normalize.normalize_name(i.canonical_name) for i in insurers}
    return [r for r in records
            if (r.policy.insurer_ref_id in ids
                if r.policy.insurer_ref_id is not None
                else normalize.normalize_name(r.policy.insurer) in names)]


def reconcile_workbook(run, fileobj, records, sheet_name='',
                       header_row_index=0, mapping=None):
    """Convenience: parse a MIS workbook into `run`, stage it, and reconcile it
    against `records`. On ANY failure (parse, stage, or reconcile) the run is
    marked FAILED and the error re-raised for the caller to surface - so a
    run is never left mislabeled UPLOADED after a mid-pipeline error.
    `mapping` (U-4(iii)) is an optional MisColumnMapping - the per-insurer
    layout to parse with."""
    try:
        parsed = parse_mis_workbook(fileobj, sheet_name=sheet_name,
                                    header_row_index=header_row_index,
                                    mapping=mapping)
        rule = policy_no_match_rule_of(mapping)
        stage_mis_run(run, parsed,
                      default_insurer=(mapping.insurer if mapping else None),
                      policy_no_wrap=policy_no_wrap_of(mapping),
                      match_rule=rule)
        if mapping is None or not mapping.insurer_id:
            records = _insurers_in_statement(run, records)
        report = reconcile_run(run, records, match_rule=rule)
    except Exception as exc:
        run.status = models.ReconciliationRunStatus.FAILED
        run.notes = ('Failed: %s' % exc)[:500]
        run.save(update_fields=['status', 'notes', 'updated_at'])
        _audit_run_failed(run)
        raise
    # PAY-6: the run's audit row is written by reconcile_run (the single
    # point EVERY path reaches, including the direct-call one that used to
    # leave no trace at all). It is deliberately NOT written a second time
    # here - two rows per import would make the trail count runs wrong.
    return report


# ---------------------------------------------------------------------------
# Scope + carry-forward + release
# ---------------------------------------------------------------------------

def _open_hold_items():
    """The current OPEN payout holds. Re-reconciling supersedes a record's
    prior OPEN item, so there is AT MOST ONE OPEN item per record - this is the
    Pending-Payout queue (one row per held record, not one per historical cycle
    it was held)."""
    return models.ReconciliationItem.objects.filter(
        payout_hold=True, hold_state=models.HoldState.OPEN)


def open_hold_record_ids():
    """CommissionRecord ids currently on an OPEN payout hold (carried to the
    next cycle until a reviewer releases them)."""
    return list(_open_hold_items().values_list(
        'commission_record_id', flat=True))


def open_hold_item_ids():
    """ReconciliationItem ids currently on an OPEN payout hold."""
    return list(_open_hold_items().values_list('id', flat=True))


def escalate_aged_holds(as_of=None):
    """RECON-SLA sweep: STAGE one RECON_HOLD_AGED notification per OPEN payout
    hold that has been open longer than the configured SLA (recon_config.
    hold_sla_days, default 7) and has not yet been escalated, stamping
    sla_escalated_at so a later sweep does not re-emit for the same hold
    (first-escalation semantics; a reminder cadence is a documented follow-up).

    A REJECTED record is skipped (never a payable, so never a pending payout).
    Returns the number of escalations staged. STAGED only - no dispatch path
    exists (seam (b)); no money is touched (seam (a)). `as_of` (a tz-aware
    datetime) is injectable so tests can age a hold deterministically; the
    escalate_aged_holds management command / a future scheduler pass nothing."""
    now = as_of or timezone.now()
    sla_days = recon_config.hold_sla_days(now.date())
    threshold = now - timedelta(days=sla_days)
    items = (models.ReconciliationItem.objects
             .filter(payout_hold=True, hold_state=models.HoldState.OPEN,
                     sla_escalated_at__isnull=True)
             .exclude(commission_record__status=models.CommissionStatus.REJECTED)
             .select_related('commission_record', 'commission_record__policy'))
    staged = 0
    for item in items:
        held_at = item.first_held_at or item.created_at
        if held_at is None or held_at > threshold:
            continue
        age_days = (now - held_at).days
        policy_no = getattr(getattr(item.commission_record, 'policy', None),
                            'policy_no', '') or ('record %s'
                                                 % item.commission_record_id)
        notifications.emit(
            models.NotificationKind.RECON_HOLD_AGED,
            'Aged payout hold: %s (%d days)' % (policy_no, age_days),
            body='A reconciliation payout hold on %s has been open %d days, '
                 'past the %d-day SLA, and is escalated for review. It carries '
                 'forward until Finance releases or resolves it.'
                 % (policy_no, age_days, sla_days),
            severity=models.NotificationSeverity.CRITICAL,
            commission_record=item.commission_record,
            entity_type='ReconciliationItem', entity_id=item.pk,
            recipient_hint='Finance')
        item.sla_escalated_at = now
        item.save(update_fields=['sla_escalated_at'])
        # AUD-E2-003: the escalation CHANGES the row (it is what stops the
        # item being escalated again), so it is a mutation like any other
        # and belongs on the timeline - the notification is a feed item,
        # not a record.
        models.AuditLog.objects.create(
            actor=None, action='reconciliation_item_escalated',
            entity_type='ReconciliationItem', entity_id=str(item.pk),
            before_values={'sla_escalated_at': None},
            after_values={'sla_escalated_at': str(now),
                          'match_result': item.match_result,
                          'cycle_month': str(item.cycle_month),
                          'commission_record_id': item.commission_record_id})
        staged += 1
    return staged


def _audit_run_failed(run):
    """AUD-E2-003 (s107 follow-on 48): a reconciliation import that FAILS
    writes one row before it re-raises.

    reconcile_run is the single point every SUCCESSFUL path reaches and it
    writes the run's audit row there - but a run that dies in parsing or
    staging never gets that far, so a failed statement import left nothing
    on the timeline at all. One row, same entity, distinct action, so the
    trail's run count still only counts runs that ran."""
    models.AuditLog.objects.create(
        actor=run.uploaded_by, action='reconciliation_run_failed',
        entity_type='ReconciliationRun', entity_id=str(run.pk),
        before_values=None,
        after_values={'status': run.status,
                      'cycle_month': str(run.cycle_month),
                      'original_filename': run.original_filename,
                      'reason': run.notes})


def default_scope_for_cycle(cycle_month):
    """CommissionRecords a cycle's run should reconcile: the CALCULATED /
    APPROVED records ingested FOR this cycle, plus every record still carried
    on an OPEN payout hold from a prior cycle. Records on calc HOLD are
    excluded (they have no computed outgoing figure yet - they are held
    upstream, not a reconciliation matter). A REJECTED record (S4 kill,
    GAP-S4a) is excluded too: the `fresh` set already drops it (not in
    MONEY_REQUIRED_STATUSES), and the final exclude() also drops one that was
    carried on an OPEN recon hold and then rejected in the approval chain - a
    killed record is never a payable, so it never reconciles."""
    fresh = set(models.CommissionRecord.objects.filter(
        status__in=models.MONEY_REQUIRED_STATUSES,
        policy__ingestion_batch__cycle_month=cycle_month
    ).values_list('id', flat=True))
    carried = set(open_hold_record_ids())
    return (models.CommissionRecord.objects
            .filter(id__in=(fresh | carried))
            .exclude(status=models.CommissionStatus.REJECTED)
            .select_related('policy', 'policy__ingestion_batch'))


def scope_for_run(cycle_month, mapping=None):
    """The CommissionRecords ONE reconciliation run should evaluate.

    RECON-1 stage 2 (s107): real insurer statements arrive ONE INSURER PER
    FILE (15 real files, 11 insurers, measured stage 1), and reconcile_run
    SUPERSEDES a record's prior OPEN hold whenever it re-evaluates the
    record. A run that evaluated the FULL cycle scope against one
    insurer's statement would therefore mark every OTHER insurer's record
    NOT_FOUND and hold it, and the next statement's run would supersede
    all of that again - fifteen sequential uploads would end with only the
    LAST file's verdicts standing (the stage-1 finding that shaped this).

    So: a run whose mapping PINS an insurer evaluates ONLY that insurer's
    slice - the cycle's fresh records for that insurer plus that insurer's
    carried OPEN holds. A record of another insurer is not touched, not
    NOT_FOUND, not superseded: its reconciliation state belongs to its own
    insurer's runs. A run with NO mapping, or a mapping pinning no
    insurer, keeps the full-cycle scope - byte-identical to the
    pre-stage-2 behaviour for every existing caller and test.

    The slice is keyed on the RENAME-PROOF foreign key
    (policy.insurer_ref == mapping.insurer), never on the insurer STRING
    snapshot: a canonical rename after ingestion would silently empty a
    string-keyed scope and complete the run RECONCILED over zero records
    (refuter s107, REAL_DEFECT - the AUD-F1-004 local/hosted Royal
    Sundaram divergence makes exactly such a rename plausible). A policy
    with no FK (defensive; ingestion always sets it) falls back to the
    match key's own normalisation.

    An insurer that sent no statement simply has no run, and its records
    carry NO ReconciliationItem for the cycle. That state is caught at the
    PAY point: invoices.unreconciled_note is per-record (refuter s107 -
    the first cut of this docstring claimed the cycle-level RECONGATE-1
    check would catch it, which was FALSE: one RECONCILED run satisfied
    it for the whole cycle). cycles_carried note: a carried hold ages only
    when its own insurer's run re-evaluates it, so the counter understates
    carry for an insurer that skips a cycle - hold AGING and escalation
    use first_held_at/first_held_cycle and are unaffected."""
    records = default_scope_for_cycle(cycle_month)
    if mapping is None or not mapping.insurer_id:
        return records
    want = normalize.normalize_name(mapping.insurer.canonical_name)
    return [r for r in records
            if (r.policy.insurer_ref_id == mapping.insurer_id
                if r.policy.insurer_ref_id is not None
                else normalize.normalize_name(r.policy.insurer) == want)]


def reconcile_statement_sources(run, sources, records):
    """RECON-1 stage 2: ONE run from ALL of one insurer's statement files
    for the cycle. Three real insurers ship more than one file per cycle
    (ICICI 2, HDFC 2, Royal Sundaram 3 weekly - measured stage 1), and a
    per-FILE run over the insurer slice would NOT_FOUND-hold every policy
    absent from THAT file, destroying the earlier files' MATCHED verdicts
    (refuter s107, REAL_DEFECT - the rehearsal measured 9 such
    supersessions). Merged, the files form a single MIS universe: NOT_FOUND
    truthfully means 'no row in ANY of the insurer's files'.

    `sources` is [(filename, fileobj_or_bytes, mapping)]; every mapping
    must pin the SAME insurer - a mixed or unpinned set is refused LOUDLY
    (a merged run of two insurers' files would re-create the very
    cross-holding this exists to end). Each staged row's raw provenance
    carries its source file under '_source_file'. Failure contract is
    reconcile_workbook's: any error marks the run FAILED and re-raises.

    The single-file upload view deliberately keeps SINGLE-file semantics:
    one file = the insurer's complete corrected statement for the cycle
    (the re-upload-as-correction model reconcile_run documents). Partial
    weekly files must come through here together."""
    pins = {m.insurer_id for _f, _d, m in sources}
    if not sources or len(pins) != 1 or None in pins:
        raise ValueError(
            'reconcile_statement_sources needs 1+ files all pinning the '
            'SAME insurer (got pins: %r) - a mixed run would cross-hold '
            'the insurers against each other.' % (sorted(
                str(p) for p in pins) if sources else '[]'))
    try:
        parsed_all = []
        # STMT-COLS-1: every file is read before anything is staged, and
        # each one the layout cannot read is named in ONE refusal - a
        # mixed upload used to stop at the first misfit with a reason
        # that named no file.
        misfits = []
        for fname, data, mapping in sources:
            try:
                parsed = parse_mis_workbook(data, mapping=mapping)
            except ValueError as exc:
                misfits.append('%s: %s' % (fname, exc))
                continue
            for n, cell in parsed:
                cell = dict(cell)
                cell['_source_file'] = fname
                parsed_all.append((n, cell))
        if misfits:
            raise ValueError(
                '%d of %d file(s) do not fit layout %r - upload one '
                "insurer at a time, under that insurer's layout. %s"
                % (len(misfits), len(sources), sources[0][2].name,
                   ' | '.join(misfits)))
        rule = policy_no_match_rule_of(sources[0][2])
        stage_mis_run(run, parsed_all,
                      default_insurer=sources[0][2].insurer,
                      policy_no_wrap=policy_no_wrap_of(sources[0][2]),
                      match_rule=rule)
        report = reconcile_run(run, records, match_rule=rule)
    except Exception as exc:
        run.status = models.ReconciliationRunStatus.FAILED
        run.notes = ('Failed: %s' % exc)[:500]
        run.save(update_fields=['status', 'notes', 'updated_at'])
        _audit_run_failed(run)
        raise
    return report


# WHO may release a held item for payout - Finance and Admin only (confirmed
# with the user, session 17). A payout-hold release moves real money PAST a
# reconciliation discrepancy, so it is a finance-authority action (it mirrors
# the Finance-owned RELEASE step in the approval chain) and enforces
# segregation of duties from the Operations role that imports the MIS.
# Operations + Viewer are denied server-side; the UI mirrors this gate but the
# SERVER is the enforcement point. Single source of the gate: the view imports
# this, and it is the server parallel to the HoldQueue UI gate
# (frontend/src/screens/reconcile/HoldQueue.tsx) - keep the two in step.
RELEASE_ROLES = (models.Role.FINANCE, models.Role.ADMIN)


def can_release(user):
    """True if `user` may release a payout hold (Finance / Admin). An
    unauthenticated user can never release."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in RELEASE_ROLES)


# WHO may create/edit the per-insurer MIS column mappings (U-4(iii)). A
# mapping steers which numbers an import reads, so Viewer is excluded;
# Operations (who run imports) + Finance + Admin may maintain them. Single
# source: the mapping write views import this; the Reconciliation screen's
# editor gate mirrors it (the SERVER is the enforcement point).
MAPPING_EDIT_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                      models.Role.ADMIN)


def can_edit_mappings(user):
    """True if `user` may create/edit MIS column mappings."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in MAPPING_EDIT_ROLES)


# WHO may IMPORT an insurer MIS (s71 LAUNCH-BLOCKERS - the last ungated write
# surface, and the ledger's s57 claim that there were none left was wrong).
# Staging an MIS cannot mint a figure, but it CAN put real records on HOLD and
# stop a payout - so it is a write, and a Viewer must not be able to do it.
# The set mirrors MAPPING_EDIT_ROLES deliberately: Operations run the imports,
# Finance and Admin may too. Note this is NOT RELEASE_ROLES - whoever imports
# the MIS must not also be able to release the holds it created (the s17
# segregation of duties), so Operations is IN here and OUT there.
# Single source: the upload view imports this, the permission matrix CALLS it,
# and the Reconciliation import panel mirrors the server-sent can_upload flag.
MIS_UPLOAD_ROLES = (models.Role.OPERATIONS, models.Role.FINANCE,
                    models.Role.ADMIN)


def standing_items(cycle_month):
    """RECON-VIEW-1 (s109 follow-on 12): every record's LATEST reconciliation
    item for the cycle, across ALL runs - the cycle's standing verdicts.
    Per-insurer runs (D-50) made 'the latest run' one insurer's slice: the
    screen that showed it showed Magma's empty run for the whole of July.
    Returns (items, counts) with counts shaped like run.item_counts()."""
    latest = {}
    for item in (models.ReconciliationItem.objects
                 .filter(cycle_month=cycle_month)
                 .select_related('commission_record__policy__partner',
                                 'released_by')
                 .order_by('commission_record_id', '-created_at', '-id')):
        latest.setdefault(item.commission_record_id, item)
    items = sorted(latest.values(),
                   key=lambda i: (i.commission_record.policy.insurer,
                                  i.commission_record.policy.policy_no))
    counts = {s: 0 for s in models.MatchResult.values}
    on_hold = 0
    for item in items:
        counts[item.match_result] += 1
        on_hold += bool(item.payout_hold
                        and item.hold_state == models.HoldState.OPEN)
    counts['total'] = len(items)
    counts['on_hold'] = on_hold
    return items, counts


# ---------------------------------------------------------------------------
# RECON-NOSTMT-1 (s109 follow-on 12): an insurer that sends NO statement
# ---------------------------------------------------------------------------
# A record whose insurer sent no statement has no ReconciliationItem for the
# cycle, and the pay point refuses its partner's WHOLE payout until every
# member was evaluated (invoices.unreconciled_note / RECONGATE-1). Nothing
# could ever clear that: a hold can be released, but there was no hold. On
# the real July cycle 17 records sat there, and they blocked every rupee of
# five partners - XLNC's 90 records on 14 of them. The way out is the
# existing one, made explicit: Operations RECORDS that the statement did not
# come (who, when, what was done to get it) as a run with no statement rows,
# so every such record is NOT_FOUND and HELD, worded as what it is; Finance
# then releases each hold (recon.release_hold, audited) or leaves it held
# until the statement arrives and a real run supersedes it. Nothing is paid
# by recording - a person releases every record.

NO_STATEMENT_FILENAME = 'NO STATEMENT RECEIVED - %s'
NO_STATEMENT_NOTE_MAX = 300


def _covered_record_ids(cycle_month):
    return set(models.ReconciliationItem.objects.filter(
        cycle_month=cycle_month).values_list('commission_record_id',
                                             flat=True))


def statement_run_for(cycle_month, insurer):
    """The latest RECONCILED run for the cycle that staged at least one
    statement row for `insurer`, or None - the insurer DID send one."""
    return (models.ReconciliationRun.objects
            .filter(cycle_month=cycle_month,
                    status=models.ReconciliationRunStatus.RECONCILED,
                    mis_rows__resolved_insurer=insurer)
            .distinct().order_by('-id').first())


def uncovered_by_insurer(cycle_month):
    """The cycle's reconcilable records NO run has evaluated, grouped by
    insurer: [{insurer_id, insurer, records, net_payable, has_statement}],
    most records first. `has_statement` is True when the insurer sent a
    statement this cycle (its uncovered records need a re-run, not a
    no-statement record)."""
    covered = _covered_record_ids(cycle_month)
    groups = {}
    for record in default_scope_for_cycle(cycle_month):
        # CARRY-VERDICT-1: a hold carried in from an earlier cycle was
        # checked - in its own cycle - and is not this month's to record.
        if record.id in covered or not belongs_to_cycle(record, cycle_month):
            continue
        policy = record.policy
        insurer = policy.insurer_ref
        key = insurer.pk if insurer is not None else policy.insurer
        group = groups.setdefault(key, {
            'insurer_id': insurer.pk if insurer is not None else None,
            'insurer': (insurer.canonical_name if insurer is not None
                        else policy.insurer),
            'records': 0, 'net_payable': Decimal('0.00'),
            'has_statement': False, '_insurer': insurer})
        group['records'] += 1
        group['net_payable'] += record.net_payable or Decimal('0.00')
    out = []
    for group in groups.values():
        insurer = group.pop('_insurer')
        group['has_statement'] = (insurer is not None and statement_run_for(
            cycle_month, insurer) is not None)
        out.append(group)
    return sorted(out, key=lambda g: (-g['records'], g['insurer']))


@transaction.atomic
def record_no_statement(cycle_month, insurer, actor, note):
    """Record that `insurer` sent no statement for `cycle_month`: ONE run
    with no statement rows over the insurer's records no run has evaluated,
    each NOT_FOUND and HELD with that wording. LOUD ValueError when the
    note is blank or long, the insurer DID send a statement this cycle
    (re-run reconciliation instead), or nothing of it is waiting.
    Returns (run, report)."""
    if not can_upload_mis(actor):
        raise PermissionError(
            'Only the roles that import insurer statements may record that '
            'one did not arrive.')
    note = (note or '').strip()
    if not note:
        raise ValueError(
            'Say what was done to get the statement (for example "chased '
            'the insurer on 12 Aug, no reply") - the note stays on the '
            'record for whoever releases it.')
    if len(note) > NO_STATEMENT_NOTE_MAX:
        raise ValueError('The note is at most %d characters.'
                         % NO_STATEMENT_NOTE_MAX)
    existing = statement_run_for(cycle_month, insurer)
    if existing is not None:
        raise ValueError(
            '%s did send a statement for %s (run %d). Its records that no '
            'run evaluated need the reconciliation re-run, not a '
            'no-statement record.' % (insurer.canonical_name,
                                      cycle_month.strftime('%B %Y'),
                                      existing.pk))
    covered = _covered_record_ids(cycle_month)
    pin = SimpleNamespace(insurer_id=insurer.pk, insurer=insurer)
    # CARRY-VERDICT-1: this month's OWN records only. A hold carried in
    # from an earlier cycle keeps the verdict its own cycle gave it.
    records = [r for r in scope_for_run(cycle_month, pin)
               if r.id not in covered and belongs_to_cycle(r, cycle_month)]
    if not records:
        raise ValueError(
            'Nothing of %s is waiting on a statement for %s - every record '
            'was already evaluated by a reconciliation run. (A hold '
            'carried in from an earlier month keeps the verdict its own '
            'month gave it.)'
            % (insurer.canonical_name, cycle_month.strftime('%B %Y')))
    who = (getattr(actor, 'get_full_name', lambda: '')() or
           getattr(actor, 'username', '') or 'unknown')
    run = models.ReconciliationRun.objects.create(
        cycle_month=cycle_month,
        original_filename=(NO_STATEMENT_FILENAME
                           % insurer.canonical_name)[:500],
        uploaded_by=actor, notes=note[:500])
    reason = ('No statement received from %s for %s - recorded by %s: "%s". '
              'Release it to pay without the insurer\'s figures, or keep it '
              'held until the statement arrives.'
              % (insurer.canonical_name, cycle_month.strftime('%B %Y'), who,
                 note.rstrip('.')))
    report = reconcile_run(run, records, not_found_reason=reason)
    return run, report


def can_upload_mis(user):
    """True if `user` may import/stage an insurer MIS. An unauthenticated user
    never can."""
    return bool(getattr(user, 'is_authenticated', False)
                and getattr(user, 'role', None) in MIS_UPLOAD_ROLES)


def _mapping_snapshot(mapping):
    """The audited shape of one MisColumnMapping row."""
    return {
        'name': mapping.name,
        'insurer': (mapping.insurer.canonical_name
                    if mapping.insurer else None),
        'column_map': mapping.column_map,
        'sheet_name': mapping.sheet_name,
        'header_row_index': mapping.header_row_index,
        'policy_no_prefix': mapping.policy_no_prefix,
        'policy_no_suffix': mapping.policy_no_suffix,
        'policy_no_book_pattern': mapping.policy_no_book_pattern,
        'policy_no_statement_pattern': mapping.policy_no_statement_pattern,
        'posting_ref_column': mapping.posting_ref_column,
        'is_active': mapping.is_active,
    }


def save_mapping(actor, data, instance=None):
    """Create or update a MisColumnMapping from validated `data`, writing
    the AuditLog row that IS its version history (U-2 pattern). Unknown
    canonical keys in column_map are rejected at entry (the single source
    is MIS_COLUMNS) - a typo'd key must fail loudly here, not silently
    never match at import."""
    bad = [k for k in (data.get('column_map') or {}) if k not in MIS_COLUMNS]
    if bad:
        raise ValueError(
            'Unknown canonical column(s) %s - the canonical keys are: %s.'
            % (', '.join(sorted(bad)), ', '.join(MIS_COLUMNS)))
    for field in ('policy_no_prefix', 'policy_no_suffix'):
        value = data.get(field, '')
        if value is None:
            value = ''
        if not isinstance(value, str) or len(value.strip()) > 20 or ' ' in value.strip():
            raise ValueError(
                '%s must be a short string with no spaces (at most 20 '
                'characters), got %r.' % (field, value))
        if field in data:
            data = dict(data, **{field: value.strip()})
    for field in ('policy_no_book_pattern', 'policy_no_statement_pattern'):
        if field in data:
            data = dict(data, **{field: validate_match_pattern(
                data.get(field), field)})
    if 'posting_ref_column' in data:
        value = data.get('posting_ref_column') or ''
        if not isinstance(value, str) or len(value.strip()) > 120:
            raise ValueError(
                'posting_ref_column must be a statement header of at most '
                '120 characters, got %r.' % (value,))
        data = dict(data, posting_ref_column=value.strip())
    before = _mapping_snapshot(instance) if instance is not None else None
    obj = instance or models.MisColumnMapping()
    for field in ('name', 'insurer', 'column_map', 'sheet_name',
                  'header_row_index', 'policy_no_prefix', 'policy_no_suffix',
                  'policy_no_book_pattern', 'policy_no_statement_pattern',
                  'posting_ref_column', 'is_active'):
        if field in data:
            setattr(obj, field, data[field])
    # ONE transaction (refuter s107): the audit row IS the mapping's version
    # history, so a crash between save and audit must not leave an
    # unaudited row.
    with transaction.atomic():
        obj.save()
        models.AuditLog.objects.create(
            actor=actor,
            action=('mis_mapping_changed' if instance is not None
                    else 'mis_mapping_created'),
            entity_type='MisColumnMapping', entity_id=str(obj.pk),
            before_values=before, after_values=_mapping_snapshot(obj))
    return obj


def release_hold(item, user, note=''):
    """Release a held reconciliation item for payout (a reviewer's manual
    approval, per PROPOSAL section 6). Records WHO released it and WHEN
    (GAP-S3c accountability). A released item no longer carries to the next
    cycle (its hold_state is no longer OPEN). RBAC (who may release) is enforced
    at the HTTP layer via can_release; this service records the accountable
    action once authorised."""
    if item.hold_state != models.HoldState.OPEN:
        raise ValueError('release_hold: item %s is not OPEN (state=%r).'
                         % (item.pk, item.hold_state))
    item.hold_state = models.HoldState.RELEASED
    item.released_by = user
    item.released_at = timezone.now()
    item.release_note = (note or '')[:500]
    item.save(update_fields=['hold_state', 'released_by', 'released_at',
                             'release_note'])
    # U-2 audit coverage: releasing a payout hold moves money PAST a
    # reconciliation discrepancy - it belongs on the compliance timeline,
    # not only in the item's typed released_by/at/note fields (the s18
    # follow-up closed here).
    models.AuditLog.objects.create(
        actor=user, action='recon_hold_released',
        entity_type='ReconciliationItem', entity_id=str(item.pk),
        before_values={'hold_state': models.HoldState.OPEN,
                       'hold_reason': item.hold_reason},
        after_values={
            'hold_state': models.HoldState.RELEASED,
            'commission_record': item.commission_record_id,
            'first_held_cycle': str(item.first_held_cycle or ''),
            'cycles_carried': item.cycles_carried,
            'release_note': item.release_note,
        })
    # M8 (U-8): STAGE a notification that a held payout was released. STAGED only
    # - releasing frees a payout for processing, but nothing is dispatched from
    # here (seam (b)). Deep-links the feed row to the record's payout drawer.
    policy_no = getattr(getattr(item.commission_record, 'policy', None),
                        'policy_no', '') or ('record %s'
                                             % item.commission_record_id)
    notifications.emit(
        models.NotificationKind.RECON_HOLD_RELEASED,
        'Payout hold released: %s' % policy_no,
        body='A reconciliation payout hold on %s was released by %s and is '
             'cleared for payout processing.'
             % (policy_no, getattr(user, 'username', 'a reviewer')),
        commission_record=item.commission_record,
        entity_type='ReconciliationItem', entity_id=item.pk,
        recipient_hint='Operations', actor=user)
    return item
