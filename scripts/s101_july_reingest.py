r"""THE JULY RE-INGEST ACT (s101) - load the 25-Aug July book (D-28) safely.

SEAM (c) (+ (a) through the Star Health row mapping the rate act declares).
Writes NOTHING without --apply: every step runs inside ONE transaction that is
rolled back at the end of a dry run, so the counts you read are the counts
the real run will produce.

Tanish, 2026-08-25: "The re-ingest chain: 11 partner masters + Star Health +
the date correction + a template on Partner Name Cleaned -> sandbox dry run
-> your go. This is the big one, and U-09 (April-June pending rows) is a
design question inside it." Brief: docs/SPRINT_SETTLED_BUILD_PLAN.md.

THE STEPS, in order:
  [1] PARTNER MASTERS from the book's own Partner Type / GST Non GST Status /
      TDS %. columns (D-29): CREATE the ten unresolved partners the file
      types; ALIAS the spellings that belong to partners we already have
      (Kalparuksha -> Kalpavruksh, SERNET (SERNET) -> SERNET, XLNC -> XLNC
      E-COMMERCE, LEAZ9 / Leaz9 - Examinous -> Leaz9, Amar Goenka - Komal
      Goenka -> Amar Goenka). Each create gets a TYPE_1 slab assignment
      effective 2026-07-01 (every Regular partner reads the 70% book, D-29).
      NOT created: BIKI BANERJEE (C-05, contested) and Tirupati (in-house;
      partners.create_partner refuses it) - their rows HOLD.
  [2] INSURER: Star Health and Allied Insurance Co Ltd (the SERNET renewal
      row's spelling) - insurers.create_insurer, audited; the ROW_CLUSTER_9
      pair is declared in grid_name_maps and written by s101_rate_acts.py.
  [3] TEMPLATE: the tracked 'Client closure export (25-Aug 2026 July book)'
      layout (source_templates.AUG25_TEMPLATE) through ensure_source_template
      - partner <- 'Partner Name Cleaned', sheet 'Sheet1', customer_name
      UNMAPPED (U-08: mapping it would double July).
  [4] THE DATE CORRECTION (D-34): a corrected COPY of the book is written
      OUTSIDE client_data/ with ONE data cell changed - '15-072026' ->
      '15-07-2026' on 12-8453-0000012384-11 (Pooja 2026-08-25 item 7,
      verbatim "15-07-2026") - plus ONE header renamed: the book carries
      'GST' twice (col 24, the premium's GST the template maps and batch 8
      carried on 39 rows - 30 motor, 9 SME; col 35, her EMPTY template
      block) and the
      front door refuses a duplicate mapped header, so the empty duplicate
      is renamed. An AuditLog row records the source md5, the copy's md5,
      both cells and before/after. The batch names the copy. The copy is a
      FILE, so it is written even on a dry run; it lives in --out-dir
      (default %USERPROFILE%\concord-backups), never in the repo.
  [5] INGEST + CONSOLIDATE the copy as a new July batch and print the staging
      table by status and by reason.
  [6] calc_runs.run_cycle(2026-07) and a whole-cycle before/after diff, with
      the new policies listed by outcome. The April-June rows (U-09) HOLD on
      "no ACTIVE grid on-or-before <their own date>" - loud and correct
      until follow-up item 8 is answered.
  [7] --retire-june-tests: FIRST retire the local JUNE TEST batches (6 and 7,
      'concord testing data june.xlsx', 0 commission records - the
      retire_ingestion_batch belts refuse otherwise) so the ten pending
      rows that collide with them at de-dup can enter July. Hosted never
      loaded June, so this flag is a LOCAL question only (P-2 in the brief).

USAGE:
    .venv\Scripts\python scripts\s101_july_reingest.py --sandbox <copy> [--retire-june-tests]
    .venv\Scripts\python scripts\s101_july_reingest.py                # local dry run
    .venv\Scripts\python scripts\s101_july_reingest.py --apply        # local
    .\scripts\hosted_apply.ps1 -Act s101_july_reingest.py             # hosted
The rate act (s101_rate_acts.py) must have been applied first: this act
refuses if the HDFC candidate set is not in place, because the recompute
would otherwise hold the multi-year policy again.
"""
import argparse
import collections
import hashlib
import math
import os
import sys
import traceback
from datetime import date
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument('--sandbox', default='')
_pre_opts, _ = _pre.parse_known_args()
if _pre_opts.sandbox:
    if os.environ.get('DATABASE_URL'):
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set - '
                         'pick one target.')
    _path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(_path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % _path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + _path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's101-reingest-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

import openpyxl                                            # noqa: E402
from django.core.management import call_command            # noqa: E402
from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import (approvals, calc_runs, db_target, ingestion,  # noqa: E402
                  insurers, models, partner_slabs, partners,
                  source_templates)

CYCLE = date(2026, 7, 1)
BOOK = os.path.join(ROOT, 'client_data',
                    'Master payout July __to be shared for Tanish.xlsx')
BOOK_MD5 = '912e9f60b681cdf8aaeb9e887c2dacfd'
STAR = 'Star Health and Allied Insurance Co Ltd'
HDFC = 'HDFC ERGO General Insurance Company Limited'
DATE_FIX_POLICY = '12-8453-0000012384-11'
DATE_FIX_BEFORE = '15-072026'
DATE_FIX_AFTER = '15-07-2026'
# The book carries TWO 'GST' headers: col 24 (the premium's GST, which the
# template maps and batch 8 carried on 39 rows: 30 motor, 9 SME) and col 35
# (her EMPTY
# template block - 0 of 280 rows filled). ingestion.parse_workbook refuses a
# duplicate header the template maps to - correctly - so the copy renames
# the unmapped duplicate. Header only; no data cell changes.
DUP_HEADER = 'GST'
DUP_HEADER_RENAMED = 'GST (template block, unmapped)'
ORG = models.TdsBasis.ORGANISATION
T1 = models.PartnerType.TYPE_1

# From the book's own columns (D-29 / the 2026-08-25 answer log, ask 2):
# name = the 'Partner Name Cleaned' spelling; GST = 'GST Non GST Status';
# TDS %. = 0.02 on every one -> the ORGANISATION basis (the 2% row).
CREATE = (
    ('Leaz9 - Examinous', True),
    ('LKP', True),
    ('Vishal Jain', True),
    ('Law Accumen', True),
    ('Mona Aswin Jain', False),
    ('Vishal Arora', False),
    ('SOUTH POINT', False),
    ('Finoglobin Financial Services', False),
    ('Amar Goenka', False),
    ('Rajesh Thadani', False),
)
# raw spelling -> canonical name it belongs to (existing OR created above)
ALIASES = (
    ('Kalparuksha (GM Finance)', 'Kalpavruksh Financial Services (GM Finance)'),
    ('SERNET Financial Services Pvt. Ltd. (SERNET)',
     'SERNET Financial Services Pvt. Ltd.'),
    ('XLNC', 'XLNC E-COMMERCE PRIVATE LIMITED'),
    ('LEAZ9', 'Leaz9 - Examinous'),
    ('Amar Goenka - Komal Goenka', 'Amar Goenka'),
)
NOT_CREATED = {
    'BIKI BANERJEE': 'SETTLED 2026-08-26 (follow-up item 7, verbatim "Under '
                     'Tirupati. This partner has not given any payout, even '
                     'with 15% against it"): in-house like Tirupati, rows '
                     'HOLD unresolved at staging exactly as the Tirupati '
                     'rows do (D-04)',
    'Tirupati': 'in-house (D-04); partners.create_partner refuses it',
}
NOTE = ('s101 July re-ingest (docs/SPRINT_SETTLED_BUILD_PLAN.md act E); '
        'partner type / GST / TDS from the 25-Aug book columns (D-29).')
JUNE_TEST_BATCHES = (6, 7)


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def md5_of(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def snapshot():
    """Keyed on the policy PK (policy_no is not unique - models.py)."""
    rows = {}
    qs = (models.CommissionRecord.objects
          .filter(policy__ingestion_batch__cycle_month=CYCLE)
          .values_list('policy_id', 'policy__policy_no', 'status',
                       'net_payable', 'rate_used', 'hold_reason'))
    for pk, policy_no, status, net, rate, hold in qs:
        rows[pk] = {'policy_no': policy_no, 'status': status, 'net': net,
                    'rate': rate, 'hold': hold or ''}
    return rows


COPY_BASENAME = 'Master payout July - corrected-15-07-2026 (s101).xlsx'
JUNE_TEST_CYCLE = date(2026, 6, 1)
JUNE_TEST_BASENAME = 'concord testing data june.xlsx'


def pending_migrations():
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def preconditions():
    pending = pending_migrations()
    if pending:
        # s101 review: without this the first query below dies with a raw
        # OperationalError on a database still at 0030.
        raise SystemExit('REFUSING: pending migration(s) %s - run '
                         'manage.py migrate core first (hosted migrates at '
                         'deploy).' % ', '.join(pending))
    if not os.path.exists(BOOK):
        raise SystemExit('REFUSING: the book is not at %s' % BOOK)
    prior = models.IngestionBatch.objects.filter(
        original_filename__endswith=COPY_BASENAME).first()
    if prior is not None:
        # s101 review: a second --apply would stage the whole book again
        # (every row DUPLICATE, the held rows doubled, a second correction
        # audit row). The act runs once per database.
        raise SystemExit('REFUSING: this book was already ingested here as '
                         'batch %d (%s, %s). The act runs once per database.'
                         % (prior.pk, prior.status, prior.cycle_month))
    have = md5_of(BOOK)
    if have != BOOK_MD5:
        raise SystemExit('REFUSING: %s has md5 %s, expected %s (D-28) - not '
                         'the file this act was written for.'
                         % (BOOK, have, BOOK_MD5))
    table = (models.MembershipTable.objects
             .filter(product='HEALTH', name='health_rate_row',
                     is_archived=False, effective_month__lte=CYCLE)
             .order_by('-effective_month').first())
    ok = table is not None and table.entries.filter(
        source_key=HDFC, match_attrs={}).exclude(alternatives=[]).exists()
    if not ok:
        raise SystemExit('REFUSING: the HDFC candidate set is not in '
                         'health_rate_row - run s101_rate_acts.py first.')
    slab = models.PartnerSlab.objects.filter(code='TYPE_1',
                                             is_active=True).first()
    if slab is None:
        raise SystemExit('REFUSING: no active PartnerSlab TYPE_1.')
    return slab


def act_1_partners(actor, slab):
    say('[1] PARTNER MASTERS')
    created = aliased = skipped = 0
    for name, gst in CREATE:
        existing = ingestion.resolve_partner(name)
        if existing is not None:
            say('    present  %-40s -> %s (id %d)' % (name, existing.name,
                                                       existing.id))
            skipped += 1
            continue
        partner = partners.create_partner(
            {'name': name, 'partner_type': T1, 'gst_registered': gst,
             'tds_basis': ORG}, actor=actor)
        partner_slabs.assign_slab(partner, slab, CYCLE, actor=actor,
                                  note=NOTE[:200])
        say('    CREATED  %-40s id %d  %s  %s  TDS %s  slab %s@%s' % (
            name, partner.id, T1, 'GST' if gst else 'Non-GST', ORG,
            slab.code, CYCLE))
        created += 1
    for raw, canonical in ALIASES:
        if ingestion.resolve_partner(raw) is not None:
            say('    present  %-40s resolves already' % raw)
            skipped += 1
            continue
        target = ingestion.resolve_partner(canonical)
        if target is None:
            raise SystemExit('REFUSING: alias target %r does not resolve.'
                             % canonical)
        partners.add_alias(target, raw, actor=actor)
        say('    ALIAS    %-40s -> %s (id %d)' % (raw, target.name, target.id))
        aliased += 1
    for name, why in NOT_CREATED.items():
        say('    NOT created %-37s %s' % (name, why))
    say('    created %d, aliased %d, already present %d' % (
        created, aliased, skipped))


def act_2_insurer(actor):
    say('')
    say('[2] INSURER MASTER')
    if ingestion.resolve_insurer(STAR) is not None:
        say('    present  %s' % STAR)
        return
    row = insurers.create_insurer(STAR, actor=actor)
    say('    CREATED  %s (id %d, audited insurer_created)' % (
        row.canonical_name, row.id))


def act_3_template(actor_name):
    say('')
    say('[3] TEMPLATE %s' % source_templates.AUG25_TEMPLATE_NAME)
    kwargs = dict(template=source_templates.AUG25_TEMPLATE_NAME, apply=True,
                  note=NOTE[:200])
    if actor_name:
        kwargs['actor'] = actor_name
    call_command('ensure_source_template', **kwargs)
    return models.SourceTemplate.objects.get(
        name=source_templates.AUG25_TEMPLATE_NAME)


def act_4_corrected_copy(out_dir, actor):
    say('')
    say('[4] THE DATE CORRECTION (D-34) - a corrected COPY, one cell')
    os.makedirs(out_dir, exist_ok=True)
    copy = os.path.join(out_dir, COPY_BASENAME)
    wb = openpyxl.load_workbook(BOOK)
    ws = wb['Sheet1']
    headers = [c.value for c in ws[1]]
    col_policy = headers.index('Policy No.') + 1
    col_date = headers.index('Policy Issue Date') + 1
    hits = [r for r in range(2, ws.max_row + 1)
            if str(ws.cell(row=r, column=col_policy).value or '').strip()
            == DATE_FIX_POLICY]
    if len(hits) != 1:
        raise SystemExit('REFUSING: expected exactly one row for %s, found '
                         '%d.' % (DATE_FIX_POLICY, len(hits)))
    row = hits[0]
    before = ws.cell(row=row, column=col_date).value
    if before != DATE_FIX_BEFORE:
        raise SystemExit('REFUSING: %s row %d issue date is %r, expected %r '
                         '- the book is not the one this act corrects.'
                         % (DATE_FIX_POLICY, row, before, DATE_FIX_BEFORE))
    ws.cell(row=row, column=col_date).value = DATE_FIX_AFTER
    dup_cols = [i + 1 for i, h in enumerate(headers) if h == DUP_HEADER]
    if len(dup_cols) != 2:
        raise SystemExit('REFUSING: expected exactly two %r headers, found '
                         '%s.' % (DUP_HEADER, dup_cols))
    dup_col = dup_cols[1]
    filled = sum(1 for r in range(2, ws.max_row + 1)
                 if ws.cell(row=r, column=dup_col).value not in (None, ''))
    if filled:
        raise SystemExit('REFUSING: the second %r column (%d) carries %d '
                         'values - it is not the empty template block this '
                         'act renames.' % (DUP_HEADER, dup_col, filled))
    ws.cell(row=1, column=dup_col).value = DUP_HEADER_RENAMED
    wb.save(copy)
    copy_md5 = md5_of(copy)
    # Prove the copy differs from the source in exactly that one cell.
    src = openpyxl.load_workbook(BOOK, read_only=True, data_only=True)[
        'Sheet1']
    dst = openpyxl.load_workbook(copy, read_only=True, data_only=True)[
        'Sheet1']
    # Every MAPPED cell must be identical; the only other difference allowed
    # is float re-serialisation noise in her UNMAPPED computed columns
    # (openpyxl writes floats at repr precision - observed on cols 41-46).
    mapped_cols = set()
    for label in source_templates.AUG25_HEADERS.values():
        if label in headers:
            mapped_cols.add(headers.index(label) + 1)
    diffs, noise = [], 0
    for (r1, r2) in zip(src.iter_rows(values_only=True),
                        dst.iter_rows(values_only=True)):
        for i, (a, b) in enumerate(zip(r1, r2)):
            if a == b:
                continue
            col = i + 1
            numeric = (isinstance(a, (int, float)) and isinstance(b, (int, float))
                       and not isinstance(a, bool) and not isinstance(b, bool))
            if (col not in mapped_cols and numeric
                    and math.isclose(a, b, rel_tol=1e-12, abs_tol=1e-9)):
                noise += 1
                continue
            diffs.append((col, a, b))
    expected = sorted([(col_date, DATE_FIX_BEFORE, DATE_FIX_AFTER),
                       (dup_col, DUP_HEADER, DUP_HEADER_RENAMED)])
    if sorted(diffs) != expected:
        raise SystemExit('REFUSING: the copy differs from the source in %s, '
                         'not in exactly the date cell and the duplicate '
                         'header.' % diffs[:12])
    models.AuditLog.objects.create(
        actor=actor, action='PRE_INGEST_CELL_CORRECTED',
        entity_type='SourceFile', entity_id=BOOK_MD5,
        before_values={'file': os.path.basename(BOOK), 'md5': BOOK_MD5,
                       'row': row, 'column': 'Policy Issue Date',
                       'policy_no': DATE_FIX_POLICY,
                       'value': DATE_FIX_BEFORE},
        after_values={'file': os.path.basename(copy), 'path': copy,
                      'md5': copy_md5,
                      'value': DATE_FIX_AFTER,
                      'unmapped_float_cells_reserialised': noise,
                      'mapped_cells_changed': 1,
                      'header_disambiguated': {'column': dup_col,
                                               'before': DUP_HEADER,
                                               'after': DUP_HEADER_RENAMED,
                                               'values_in_column': 0},
                      'authority': 'D-34: Pooja 2026-08-25 item 7, '
                                   'verbatim "15-07-2026"'})
    say('    source %s (md5 %s)' % (os.path.basename(BOOK), BOOK_MD5))
    say('    copy   %s (md5 %s)' % (copy, copy_md5))
    say('    row %d %s: %r -> %r; header col %d %r -> %r (an EMPTY '
        'duplicate the template must not see); every MAPPED cell identical '
        'except the date; %d unmapped float cells re-serialised at float '
        'precision (audited PRE_INGEST_CELL_CORRECTED)'
        % (row, DATE_FIX_POLICY, DATE_FIX_BEFORE, DATE_FIX_AFTER, dup_col,
           DUP_HEADER, DUP_HEADER_RENAMED, noise))
    return copy


def act_5_ingest(copy, template, actor):
    say('')
    say('[5] INGEST + CONSOLIDATE')
    # The batch names the copy by BASENAME (the client's Closure screen and
    # the consolidate notification show original_filename verbatim - an
    # operator's local Windows path does not belong on the client venue;
    # the full path is on the PRE_INGEST_CELL_CORRECTED audit row).
    batch = models.IngestionBatch.objects.create(
        cycle_month=CYCLE, source=template.source, source_template=template,
        original_filename=os.path.basename(copy), uploaded_by=actor)
    with open(copy, 'rb') as fh:
        ingestion.ingest_workbook(batch, fh)
    counts = batch.counts()
    say('    batch %d staged: %s' % (batch.pk, counts))
    by_reason = collections.Counter()
    for status, reason in batch.rows.exclude(
            status=models.IngestionRowStatus.VALID).values_list(
                'status', 'reason'):
        key = reason
        for prefix in ('Unresolved partner', 'Unresolved insurer',
                       'Duplicate of existing policy',
                       'Duplicate of row', 'Identity conflict'):
            if reason.startswith(prefix):
                key = prefix
                break
        by_reason[(status, key[:70])] += 1
    for (status, key), n in sorted(by_reason.items(),
                                   key=lambda kv: (-kv[1], kv[0])):
        say('      %-9s %4d  %s' % (status, n, key))
    held_partners = collections.Counter(
        r.partner_raw for r in batch.rows.filter(
            status=models.IngestionRowStatus.HELD,
            reason__startswith='Unresolved partner'))
    if held_partners:
        say('    unresolved partner spellings: %s' % dict(held_partners))
    say('    every HELD row that is not an unresolved partner, and every '
        'ERROR row:')
    others = batch.rows.exclude(
        status__in=(models.IngestionRowStatus.VALID,
                    models.IngestionRowStatus.DUPLICATE)).exclude(
        reason__startswith='Unresolved partner').order_by('source_row_number')
    for r in others:
        say('      row %-4s %-9s %-28s %s' % (
            r.source_row_number, r.status, (r.policy_no or '(none)')[:28],
            r.reason[:110]))
    n = ingestion.consolidate_batch(batch, actor=actor)
    say('    consolidated %d policies; final %s' % (n, batch.counts()))
    return batch


def act_6_run(actor, before, batch, copy):
    say('')
    say('[6] RECOMPUTE calc_runs.run_cycle(%s)' % CYCLE)
    summary = calc_runs.run_cycle(
        CYCLE, actor=actor, note='s101 July re-ingest (batch %d).' % batch.pk)
    d = summary.as_dict()
    for k in ('scope', 'computed', 'calculated', 'held', 'created',
              'to_hold', 'to_calculated', 'unchanged', 'zero_held',
              'remark_held', 'multi_year_held', 'pa_row_held',
              'skipped_total'):
        say('    %-18s %s' % (k, d.get(k)))
    after = snapshot()
    say('')
    say('[7] WHAT MOVED among the records that existed before (status / '
        'rate / net / hold reason)')
    moved = []
    for pk in sorted(set(before)):
        x, y = before.get(pk), after.get(pk)
        if y is None or (x['status'], x['net'], x['rate'], x['hold']) != (
                y['status'], y['net'], y['rate'], y['hold']):
            moved.append(pk)
    if not moved:
        say('    nothing - every pre-existing record is byte-identical on '
            'status / rate / net / hold reason')
    for pk in moved:
        x, y = before.get(pk, {}), after.get(pk) or {}
        say('    %-26s %s/%s/%s  ->  %s/%s/%s%s' % (
            x.get('policy_no', '?')[:26], x.get('status'), x.get('rate'),
            money(x.get('net')), y.get('status'), y.get('rate'),
            money(y.get('net')),
            '  [hold reason changed]' if x.get('hold') != y.get('hold')
            else ''))
    say('')
    say('[8] THE NEW POLICIES (batch %d)' % batch.pk)
    new = list(models.Policy.objects.filter(ingestion_batch=batch)
               .select_related('partner', 'commission_record')
               .order_by('policy_no'))
    outcomes = collections.Counter()
    for p in new:
        rec = getattr(p, 'commission_record', None)
        if rec is None:
            key = ('(no record)', '')
        elif rec.status == 'CALCULATED':
            key = ('CALCULATED', '')
        else:
            reason = rec.hold_reason or ''
            head = reason.split(' - ')[0].split(':')[0][:60]
            key = ('HOLD', head)
        outcomes[key] += 1
    for (status, head), n in sorted(outcomes.items(),
                                    key=lambda kv: (-kv[1], kv[0])):
        say('    %-11s %3d  %s' % (status, n, head))
    say('')
    for p in new:
        rec = getattr(p, 'commission_record', None)
        if rec is None:
            outcome = '(no record)'
        elif rec.status == 'CALCULATED':
            outcome = '%s %s %s' % (rec.status, rec.rate_used,
                                    money(rec.net_payable))
        else:
            outcome = (rec.hold_reason or '')[:80]
        say('    %-28s %-8s %-34s %s %11s  %s' % (
            p.policy_no[:28], p.product, p.partner.name[:34],
            p.issue_date, money(p.net_premium), outcome))
    say('')
    say('[9] HER WORKING vs OURS on the new priced records (her "Referal '
        'rates." / "NET PAYABLE (INCL- OF GST)." columns)')
    hers = _her_figures(copy)
    agree = differ = uncomputed = 0
    for p in new:
        rec = getattr(p, 'commission_record', None)
        if rec is None or rec.status != 'CALCULATED':
            continue
        h = hers.get(p.policy_no)
        if h is None or h['rate'] is None:
            uncomputed += 1
            say('    %-28s ours %s / %s   hers: (not computed)' % (
                p.policy_no[:28], rec.rate_used, money(rec.net_payable)))
            continue
        her_rate = Decimal(str(h['rate'])) * 100
        rate_ok = her_rate.quantize(Decimal('0.0001')) == rec.rate_used
        net_ok = (h['net'] is not None and Decimal(str(h['net'])).quantize(
            Decimal('0.01')) == rec.net_payable)
        say('    %-28s ours %s / %s   hers %s / %s   %s' % (
            p.policy_no[:28], rec.rate_used, money(rec.net_payable),
            her_rate.quantize(Decimal('0.0001')),
            money(Decimal(str(h['net'])).quantize(Decimal('0.01')))
            if h['net'] is not None else '-',
            'rate OK, net OK' if rate_ok and net_ok else
            ('rate OK, net -' if rate_ok else '*** RATE DIFFERS ***')))
        if rate_ok:
            agree += 1
        else:
            differ += 1
    say('    rates agree %d, differ %d, she left uncomputed %d' % (
        agree, differ, uncomputed))
    calc_before = sum(1 for r in before.values() if r['status'] == 'CALCULATED')
    calc_after = sum(1 for r in after.values() if r['status'] == 'CALCULATED')
    net_before = sum((r['net'] or Decimal('0')) for r in before.values()
                     if r['status'] == 'CALCULATED')
    net_after = sum((r['net'] or Decimal('0')) for r in after.values()
                    if r['status'] == 'CALCULATED')
    partners_after = models.CommissionRecord.objects.filter(
        policy__ingestion_batch__cycle_month=CYCLE, status='CALCULATED'
    ).values('policy__partner').distinct().count()
    say('')
    say('    cycle: %d -> %d records; CALCULATED %d -> %d; payable net %s '
        '-> %s (delta %s); partners with a priced record: %d'
        % (len(before), len(after), calc_before, calc_after,
           money(net_before), money(net_after), money(net_after - net_before),
           partners_after))
    return 0 if not moved else 1


def _her_figures(copy):
    """policy_no -> {'rate': her rate (fraction) or None, 'net': her net or
    None}, read off the corrected copy's own computed columns."""
    ws = openpyxl.load_workbook(copy, read_only=True, data_only=True)[
        'Sheet1']
    rows = ws.iter_rows(min_row=1, values_only=True)
    headers = list(next(rows))
    i_pol = headers.index('Policy No.')
    i_rate = headers.index('Referal rates.')
    i_net = headers.index('NET PAYABLE (INCL- OF GST).')
    out = {}
    for r in rows:
        pol = r[i_pol]
        if pol in (None, ''):
            continue
        key = str(pol).strip().lstrip('`').strip()
        out[key] = {'rate': r[i_rate] if isinstance(r[i_rate], (int, float))
                    else None,
                    'net': r[i_net] if isinstance(r[i_net], (int, float))
                    else None}
    return out


def retire_june_tests(actor_name):
    say('')
    say('[0] RETIRE THE LOCAL JUNE TEST BATCHES %s' % (JUNE_TEST_BATCHES,))
    # s101 review: the retire command's own guard is the stored filename,
    # which this act reads back from the row - so the guard is re-made
    # HERE: the batch must be the June cycle, must name the June TEST file,
    # and the database must be a local sqlite file (hosted never loaded
    # June - P-2 in the brief - so on a remote target this flag is wrong).
    target = db_target.describe()
    if target['kind'] != db_target.LOCAL_SQLITE:
        raise SystemExit('REFUSING: --retire-june-tests is a LOCAL act; '
                         'this target is %s (%s).' % (target['kind'],
                                                      target['engine']))
    for pk in JUNE_TEST_BATCHES:
        batch = models.IngestionBatch.objects.filter(pk=pk).first()
        if batch is None:
            say('    batch %d: not in this database (nothing to retire)' % pk)
            continue
        if batch.cycle_month != JUNE_TEST_CYCLE:
            raise SystemExit('REFUSING: batch %d is cycle %s, not the June '
                             'test cycle.' % (pk, batch.cycle_month))
        if os.path.basename(batch.original_filename.replace('\\', '/')) \
                != JUNE_TEST_BASENAME:
            raise SystemExit('REFUSING: batch %d is %r, not the June test '
                             'file.' % (pk, batch.original_filename))
        if batch.policies.filter(commission_record__isnull=False).exists():
            raise SystemExit('REFUSING: batch %d carries commission records '
                             '- not a test batch this act may retire.' % pk)
        say('    batch %d: %s %s, %d policies' % (
            pk, batch.cycle_month, batch.original_filename,
            batch.policies.count()))
        kwargs = dict(apply=True, confirm_filename=batch.original_filename)
        if actor_name:
            kwargs['actor'] = actor_name
        call_command('retire_ingestion_batch', str(pk), **kwargs)


def main():
    ap = argparse.ArgumentParser(description='s101 July re-ingest.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit rows - MUST exist '
                         'in the target database (the act refuses '
                         'otherwise).')
    ap.add_argument('--sandbox', default='',
                    help='Path to a THROWAWAY sqlite copy to rehearse on.')
    ap.add_argument('--out-dir',
                    default=os.path.join(os.environ.get('USERPROFILE', ROOT),
                                         'concord-backups'),
                    help='Where the corrected COPY of the book is written '
                         '(outside the repo).')
    ap.add_argument('--retire-june-tests', action='store_true',
                    help='Retire the local June TEST batches 6 and 7 first '
                         '(P-2 in the brief; a LOCAL question only).')
    ap.add_argument('--keep-june-tests', action='store_true',
                    help='Run variant A ON PURPOSE (June tests kept): 9 of '
                         'her rows then collide at de-dup and the cycle '
                         'ends 10 policies short. Without either flag the '
                         'act REFUSES while the June test batches exist.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    if opts.sandbox:
        say('SANDBOX: %s' % opts.sandbox)
    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        # s101 review: a seam-(a)+(c) act taken under Tanish's recorded go
        # must carry a real actor on every audit row, never NULL ("system").
        say('REFUSING: no user %r in this database. Pass --actor with one '
            'of: %s' % (opts.actor, ', '.join(sorted(
                models.User.objects.values_list('username', flat=True)))))
        return 2
    # s102 follow-on 3 (the act-breaker, attack 4f): this act applied the
    # whole re-ingest under a VIEWER account - no role gate. A July-data
    # WRITE is gated like a first-step decision: ADMIN or OPERATIONS.
    if not approvals.can_act(getattr(actor, 'role', None),
                             models.APPROVAL_CHAIN[0]):
        say('REFUSING: %s has role %r, which may not write July data '
            '(ADMIN or OPERATIONS).' % (actor.username,
                                        getattr(actor, 'role', None)))
        return 2
    say('ACTOR: %s (%s)' % (actor.username, actor.role))
    actor_name = actor.username
    # s102 follow-on 3 (attack 7i): on a local-shaped database the June TEST
    # batches make 9 of her rows DUPLICATE at de-dup and the cycle ends 10
    # policies / 2 priced / Rs 579.67 short - and the act said APPLIED.
    # Tanish's recorded go (2026-08-26) is for --retire-june-tests; the
    # other variant now has to be asked for by name.
    if not opts.retire_june_tests and not opts.keep_june_tests:
        if db_target.describe()['kind'] == db_target.LOCAL_SQLITE:
            present = [pk for pk in JUNE_TEST_BATCHES
                       if models.IngestionBatch.objects.filter(
                           pk=pk, cycle_month=JUNE_TEST_CYCLE).exists()]
            if present:
                say('REFUSING: the local June TEST batches %s are still '
                    'here. Pass --retire-june-tests (the recorded go), or '
                    '--keep-june-tests to run variant A on purpose (the '
                    'cycle then ends 10 policies short).' % (present,))
                return 2
    slab = preconditions()
    before = snapshot()
    say('records in the July cycle before: %d' % len(before))
    say('')
    rc = 0
    try:
        with transaction.atomic():
            if opts.retire_june_tests:
                retire_june_tests(actor_name)
            act_1_partners(actor, slab)
            act_2_insurer(actor)
            template = act_3_template(actor_name)
            copy = act_4_corrected_copy(opts.out_dir, actor)
            batch = act_5_ingest(copy, template, actor)
            rc = act_6_run(actor, before, batch, copy)
            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept (the corrected copy of '
                    'the book stays on disk in %s).' % opts.out_dir)
            elif rc != 0:
                transaction.set_rollback(True)
                say('')
                say('*** A PRE-EXISTING RECORD MOVED - rolled back, nothing '
                    'kept. Investigate before applying. ***')
    except SystemExit:
        raise
    except Exception:                                      # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0:
        say('')
        say('APPLIED. On the HOSTED database this act is not finished until '
            'you also run an export + scripts/db_backup.py (the 3-day '
            'recovery window rule).')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
