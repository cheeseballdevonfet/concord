r"""THE KGM ROW - load `0239877316` into July with its confirmed issue date.

WHY (s109 follow-on 10). Finance's July sheet pays this policy (Mega
Financial Services, Tata AIG Group Personal Accident, KGM Corporation Group,
Rs 1,010.83 net), but the July book dates it with the word 'June', so the
front door refused the row (ERROR, "Unreadable issue date 'June'") and the
cycle has no record for it. Pooja confirmed the date on 2026-09-03, verbatim:
"Apologies, the policy start date for KGM is 10/06/2026" (DECISIONS open
asks, item 3 - CLOSED). It was never loaded. This act loads it - nothing
else.

WHAT IT WRITES (seam (c), July data; dry run rolls everything back):
  [0] the partner's TDS basis: 'Sandeep Indrakant Gandhi Huf' (Mega
      Financial Services) is INDIVIDUAL (1%) in the master, while finance's
      July sheet deducts 2% on both its rows - and Pooja's answer to the
      11-Aug mail item 8 (TDS blank in her data for twenty partners, this
      one named) was "yes take July Sheet data". Corrected to ORGANISATION
      (2%) through partners.update_partner_commercials (audited). Measured
      2026-09-15: it is the ONLY one of the sheet's 42 partners whose TDS or
      GST status differs from the master; its other July record holds, so no
      stored figure was computed under the old value.
  [1] a one-row COPY of the refused row, built from the cells the front door
      stored for it (IngestionRow.raw), with ONE cell changed: Policy Issue
      Date 'June' -> '10-06-2026'. Written outside the repo. Audited
      PRE_INGEST_CELL_CORRECTED with the authority, as D-34's was.
  [2] a new July IngestionBatch on the SAME source template, staged through
      ingestion.ingest_workbook - the production front door - and
      consolidated. REFUSES unless exactly one row stages VALID and every
      staged field equals the refused row's except the issue date.
  [3] nothing else: no commission record. The price is the belted re-price
      (scripts/reprice_against_sheet.py), which refuses unless the new
      record agrees with finance's sheet.

Runs once per database: refuses when the policy is already in the July
cycle, or the copy was already ingested.

USAGE:
    .venv\Scripts\python scripts\s109_kgm_june_row.py --actor admin                   # dry run
    .venv\Scripts\python scripts\s109_kgm_june_row.py --sandbox <copy> --actor admin --apply
    .venv\Scripts\python scripts\s109_kgm_june_row.py --actor tanish.ahire --apply
    .\scripts\hosted_apply.ps1 -Act s109_kgm_june_row.py -ActArgs '--actor','tanish.ahire'
"""
import argparse
import hashlib
import os
import sys
import traceback
from datetime import date, datetime

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument('--sandbox', default='')
_pre_opts, _ = _pre.parse_known_args()
if _pre_opts.sandbox:
    if os.environ.get('DATABASE_URL'):
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set.')
    _path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(_path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % _path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + _path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's109-kgm-row-throwaway'

import django                                              # noqa: E402
django.setup()

import openpyxl                                            # noqa: E402
from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import (approvals, db_target, ingestion, models,  # noqa: E402
                  partners)

sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import sheet_oracle                                        # noqa: E402

CYCLE = date(2026, 7, 1)
POLICY_NO = '0239877316'
DATE_LABEL = 'Policy Issue Date'
DATE_BEFORE = 'June'
DATE_AFTER = '10-06-2026'
ISSUE_DATE = date(2026, 6, 10)
AUTHORITY = ('Pooja 2026-09-03 item 5.4, verbatim "Apologies, the policy '
             'start date for KGM is 10/06/2026" (DECISIONS open asks item 3, '
             'CLOSED)')
COPY_BASENAME = 'Master payout July - 0239877316 dated 10-06-2026 (s109).xlsx'
PARTNER_RAW = 'Mega Financial Services'
PARTNER_NAME = 'Sandeep Indrakant Gandhi Huf'
# Cells the front door stored as ISO strings from real date cells.
DATE_CELLS = ('Login Date',)


class _Rollback(Exception):
    pass


def say(msg=''):
    print(msg, flush=True)


def md5_of(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def preconditions():
    executor = MigrationExecutor(connection)
    pending = executor.migration_plan(executor.loader.graph.leaf_nodes())
    if pending:
        raise SystemExit('REFUSING: pending migration(s) %s.'
                         % ', '.join(str(m) for m, _b in pending))
    have = models.Policy.objects.filter(
        policy_no=POLICY_NO, ingestion_batch__cycle_month=CYCLE)
    if have.exists():
        raise SystemExit('REFUSING: %s is already in the July cycle (policy '
                         '%s) - the act runs once.' % (
                             POLICY_NO, ', '.join(str(p.pk) for p in have)))
    prior = models.IngestionBatch.objects.filter(
        original_filename=COPY_BASENAME).first()
    if prior is not None:
        raise SystemExit('REFUSING: the copy was already ingested here as '
                         'batch %d.' % prior.pk)
    rows = list(models.IngestionRow.objects.select_related(
        'batch', 'batch__source_template').filter(
        policy_no=POLICY_NO, status=models.IngestionRowStatus.ERROR,
        batch__cycle_month=CYCLE,
        batch__status=models.IngestionBatchStatus.CONSOLIDATED).order_by(
        'batch_id', 'pk'))
    if not rows:
        raise SystemExit('REFUSING: no refused July row for %s.' % POLICY_NO)
    # Hosted re-ingested the July book twice (s101, then PARITY-1 s104), so
    # the same sheet row was refused twice. Only IDENTICAL copies of one row
    # are accepted; the newest batch's is the source.
    if any(r.raw != rows[-1].raw or r.source_row_number
           != rows[-1].source_row_number for r in rows):
        raise SystemExit('REFUSING: the %d refused July rows for %s differ '
                         '(batches %s) - not one row refused more than once.'
                         % (len(rows), POLICY_NO,
                            [r.batch_id for r in rows]))
    row = rows[-1]
    raw_date = (row.raw or {}).get(DATE_LABEL)
    if raw_date != DATE_BEFORE:
        raise SystemExit('REFUSING: the refused row dates it %r, expected %r '
                         '- not the row this act corrects.'
                         % (raw_date, DATE_BEFORE))
    if row.batch.source_template is None:
        raise SystemExit('REFUSING: batch %d has no source template.'
                         % row.batch.pk)
    return row


def correct_tds(actor, sheet_path):
    say('[0] THE PARTNER TDS BASIS - the sheet deducts 2%')
    partner = ingestion.resolve_partner(PARTNER_RAW)
    if partner is None or partner.name != PARTNER_NAME:
        raise SystemExit('REFUSING: %r resolves to %r, expected %r.'
                         % (PARTNER_RAW, partner, PARTNER_NAME))
    pcts = sorted({str(r['tds_pct']) for r in sheet_oracle.read_sheet(
        sheet_path) if r['partner'] == PARTNER_RAW})
    if pcts != ['0.02']:
        raise SystemExit('REFUSING: the sheet deducts %s for %s, expected '
                         "['0.02'] only." % (pcts, PARTNER_RAW))
    priced = models.CommissionRecord.objects.filter(
        policy__partner=partner,
        status__in=models.MONEY_REQUIRED_STATUSES).count()
    result = partners.update_partner_commercials(
        partner, {'tds_basis': models.TdsBasis.ORGANISATION}, actor=actor)
    say('    %s (id %d): %s; priced records under the old basis: %d; '
        'warning: %s' % (partner.name, partner.pk,
                         result['changed'] or 'already ORGANISATION - no-op',
                         priced, result['recompute_warning']))


def build_copy(row, out_dir):
    say('[1] THE DATE CORRECTION - a one-row copy, one cell')
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, COPY_BASENAME)
    headers = list(row.raw.keys())
    values = []
    for label in headers:
        value = row.raw[label]
        if label == DATE_LABEL:
            value = DATE_AFTER
        elif label in DATE_CELLS and isinstance(value, str) and value:
            value = datetime.fromisoformat(value)
        values.append(None if value == '' else value)
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = row.batch.source_template.sheet_name or 'Sheet1'
    ws.append(headers)
    ws.append(values)
    wb.save(path)
    # Proof: the copy parses back through the template to the stored cells,
    # except the one date.
    with open(path, 'rb') as fh:
        _h, parsed = ingestion.parse_workbook(fh, row.batch.source_template)
    if len(parsed) != 1:
        raise SystemExit('REFUSING: the copy parses to %d rows.' % len(parsed))
    back = ingestion._jsonable_raw(parsed[0][1])
    diffs = sorted(k for k in set(back) | set(row.raw)
                   if back.get(k) != row.raw.get(k))
    if diffs != [DATE_LABEL] or back[DATE_LABEL] != DATE_AFTER:
        raise SystemExit('REFUSING: the copy differs from the stored row in '
                         '%s, not in exactly %r.' % (diffs, DATE_LABEL))
    say('    %s (md5 %s): %r %r -> %r; every other cell equal to the refused '
        'row %d' % (path, md5_of(path), DATE_LABEL, DATE_BEFORE, DATE_AFTER,
                    row.pk))
    return path


def ingest(copy, source_row, actor):
    say('[2] INGEST + CONSOLIDATE through the front door')
    template = source_row.batch.source_template
    batch = models.IngestionBatch.objects.create(
        cycle_month=CYCLE, source=template.source, source_template=template,
        original_filename=COPY_BASENAME, uploaded_by=actor)
    with open(copy, 'rb') as fh:
        ingestion.ingest_workbook(batch, fh)
    staged = list(batch.rows.all())
    say('    batch %d staged: %s' % (batch.pk, batch.counts()))
    if len(staged) != 1 or staged[0].status != models.IngestionRowStatus.VALID:
        raise SystemExit('REFUSING: expected ONE VALID row, got %s.' % [
            (r.status, r.reason[:100]) for r in staged])
    new, old = ingestion._staged_fields(staged[0]), ingestion._staged_fields(
        source_row)
    moved = sorted(k for k in new if new[k] != old[k])
    if moved != ['issue_date'] or new['issue_date'] != ISSUE_DATE:
        raise SystemExit('REFUSING: the staged row differs from the refused '
                         'one in %s (issue date %r).'
                         % (moved, new['issue_date']))
    say('    staged VALID: %s / %s / %s / net %s / issue %s; every other '
        'staged field equal to row %d' % (
            new['policy_no'], staged[0].resolved_partner,
            staged[0].resolved_insurer, new['net_premium'],
            new['issue_date'], source_row.pk))
    n = ingestion.consolidate_batch(batch, actor=actor)
    if n != 1:
        raise SystemExit('REFUSING: consolidated %d policies, expected 1.' % n)
    models.AuditLog.objects.create(
        actor=actor, action='PRE_INGEST_CELL_CORRECTED',
        entity_type='IngestionRow', entity_id=str(source_row.pk),
        before_values={'batch': source_row.batch.pk,
                       'row': source_row.source_row_number,
                       'policy_no': POLICY_NO, 'column': DATE_LABEL,
                       'value': DATE_BEFORE},
        after_values={'file': COPY_BASENAME, 'md5': md5_of(copy),
                      'value': DATE_AFTER, 'batch': batch.pk,
                      'mapped_cells_changed': 1, 'authority': AUTHORITY})
    policy = models.Policy.objects.get(ingestion_batch=batch)
    say('    consolidated: policy %d in batch %d (audited '
        'PRE_INGEST_CELL_CORRECTED)' % (policy.pk, batch.pk))
    return batch


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='tanish.ahire')
    ap.add_argument('--sandbox', default='')
    ap.add_argument('--sheet', default=str(sheet_oracle.DEFAULT_SHEET))
    ap.add_argument('--out-dir',
                    default=os.path.join(os.environ.get('USERPROFILE', ROOT),
                                         'concord-backups'))
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        say('REFUSING: no user %r in this database.' % opts.actor)
        return 2
    if not approvals.can_act(getattr(actor, 'role', None),
                             models.APPROVAL_CHAIN[0]):
        say('REFUSING: %s has role %r, which may not write July data.'
            % (actor.username, getattr(actor, 'role', None)))
        return 2
    source_row = preconditions()
    say('refused row %d (batch %d, sheet row %d): %s / %s / %s'
        % (source_row.pk, source_row.batch.pk, source_row.source_row_number,
           POLICY_NO, source_row.partner_raw, source_row.reason[:60]))
    try:
        with transaction.atomic():
            correct_tds(actor, opts.sheet)
            copy = build_copy(source_row, opts.out_dir)
            ingest(copy, source_row, actor)
            say('July policies now: %d' % models.Policy.objects.filter(
                ingestion_batch__cycle_month=CYCLE).count())
            if not opts.apply:
                raise _Rollback()
    except _Rollback:
        say('')
        say('DRY RUN - rolled back. Nothing was written to the database.')
        return 0
    except SystemExit:
        raise
    except Exception:                                        # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        return 1
    say('')
    say('APPLIED. Next: scripts/reprice_against_sheet.py --cycle 2026-07.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
