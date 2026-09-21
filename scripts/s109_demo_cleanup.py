r"""s109 DEMO CLEANUP - retire the 16/17-Sep demo walkthrough state from
hosted, on Tanish's instruction of 2026-09-21 ("remove/flush all demo data
n stuff.. we can rerun that").

WHAT THE WALKTHROUGH LEFT (measured 2026-09-21 on a proven copy of hosted,
concord-hosted-2026-09-21-pre-demo-cleanup.json):
  - THREE July records walked through the approval chain: Kalpavruksh
    110722623110083577 (APPROVED, in batch 25), XLNC 00000001000336399
    (APPROVED), Bluegrid 4011/E/448187453/00/000 (APPROVED - this one was
    REALLY in the chain at the Operations step since the s102 sheet
    override; only its four demo signatures of 17-Sep are walkthrough);
  - payout batch 25 (Kalpavruksh, STAGED, Rs 932.70) and batch 26 (Ashika,
    GENERATED, Rs 838.59, member record still CALCULATED - the approval
    gate flag is off), each with 2 frozen documents and 1 RAISED invoice,
    NO payment recorded on either;
  - closure batches 21 and 22 - the demo file uploaded twice, VALIDATED,
    0 policies consolidated;
  - reconciliation runs 120 and 121 - re-uploads of the Niva Bupa and Tata
    statements under demo filenames, verdict-identical to the runs they
    superseded (measured item by item).

WHAT IT DOES (dry run rolls everything back; s103_rehearsal_reset is the
precedent and the audit vocabulary is reused from it):
  [1] the three records leave the walkthrough: Kalpavruksh and XLNC back to
      CALCULATED and OUT of the chain; Bluegrid back to CALCULATED AT the
      Operations step (its pre-demo posture - the s102 EDIT figures are
      real and stay byte-identical); Ashika's member leaves batch 26.
  [2] payout batches 25 + 26 retired with their documents and invoices,
      each with the FULL before-snapshot on the audit row.
  [3] closure batches 21 + 22 retired (0 policies each - nothing else
      references them), snapshot on the audit row (W-6 vocabulary).
  [4] recon runs 120 + 121 retired: each deleted OPEN item's prior item
      (verdict-identical, SUPERSEDED by the demo run) is re-opened, so the
      standing verdicts and the hold queue are byte-identical after.

WHAT IT NEVER TOUCHES: the Approval rows (history - the walkthrough clicks
happened and stay on the record), the append-only AuditLog, any money
field (fingerprint-compared before/after; a difference rolls everything
back), any grid, partner, policy, or record outside the named set.

USAGE:
    .venv\Scripts\python scripts\s109_demo_cleanup.py --sandbox <copy> --apply --actor admin
    .venv\Scripts\python scripts\s109_demo_cleanup.py                    # dry run
    .\scripts\hosted_apply.ps1 -Act s109_demo_cleanup.py -ActArgs '--actor','tanish.ahire'
"""
import argparse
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
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set.')
    _path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(_path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % _path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + _path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's109-demo-cleanup-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import db_target, models, recon                  # noqa: E402

CYCLE = date(2026, 7, 1)

REASON = ('Tanish, 2026-09-21: "remove/flush all demo data n stuff.. we '
          'can rerun that" - the 16/17-Sep demo walkthrough state is '
          'retired. The Approval rows and the AuditLog are KEPT: this '
          'removes live state, not history.')

# s103's vocabulary, reused - same meaning, no new audit action.
AUDIT_WITHDRAW = 'rehearsal_record_withdrawn'
AUDIT_BATCH = 'rehearsal_batch_retired'
AUDIT_RECON = 'rehearsal_recon_run_retired'
AUDIT_INGEST = 'ingestion_batch_retired'   # W-6 vocabulary

# The set, by identity. policy_no -> the chain posture to RESTORE.
WITHDRAW = {
    '110722623110083577': '',            # Kalpavruksh: out of the chain
    '00000001000336399': '',             # XLNC: out of the chain
    '4011/E/448187453/00/000': 'OPERATIONS',   # Bluegrid: back to step 1
}
UNBATCH = ('2302 2086 8800 9200 000',)   # Ashika: leaves batch 26 only
PAYOUT_BATCHES = {
    25: ('Kalpavruksh Financial Services (GM Finance)', 'STAGED',
         Decimal('932.70'), '110722623110083577'),
    26: ('Ashika Stock Services Limited', 'GENERATED',
         Decimal('838.59'), '2302 2086 8800 9200 000'),
}
CLOSURE_FILENAME = '1 - July closure file (Pooja, header fixed).xlsx'
CLOSURE_BATCHES = (21, 22)
RECON_RUNS = {
    120: '2 - Niva Bupa July statement.xlsx',
    121: '3 - Tata AIG July statement.xlsx',
}
# Measured on the 2026-09-21 copy; re-measured live, drift REFUSES.
EXPECTED = {
    'approved': 3, 'approval_rows': 170, 'standing':
        {'MATCHED': 67, 'MISMATCH': 68, 'NOT_FOUND': 25,
         'total': 160, 'on_hold': 93},
    'closure_rows_each': 280,
}


def say(msg=''):
    print(msg, flush=True)


def july_records():
    return (models.CommissionRecord.objects
            .filter(policy__ingestion_batch__cycle_month=CYCLE)
            .select_related('policy'))


def money_fingerprint():
    return {r.pk: (r.rate_used, r.gross_referral, r.gst_amount,
                   r.final_referral, r.tds_pct, r.tds_amount, r.net_payable,
                   r.incoming_commission, r.hold_reason)
            for r in july_records()}


def standing_counts():
    _items, counts = recon.standing_items(CYCLE)
    return counts


def identify():
    say('[1] IDENTIFY THE WALKTHROUGH SET (drift refuses)')
    by_no = {r.policy.policy_no: r for r in july_records()}

    approved = [r for r in by_no.values()
                if r.status == models.CommissionStatus.APPROVED]
    if sorted(r.policy.policy_no for r in approved) != sorted(WITHDRAW):
        raise SystemExit(
            'REFUSING: APPROVED July records are %s, this act was written '
            'for exactly %s.' % (sorted(r.policy.policy_no
                                        for r in approved),
                                 sorted(WITHDRAW)))
    if models.Approval.objects.count() != EXPECTED['approval_rows']:
        raise SystemExit('REFUSING: %d approval rows, measured %d - the '
                         'database has moved.'
                         % (models.Approval.objects.count(),
                            EXPECTED['approval_rows']))
    for no in UNBATCH:
        rec = by_no.get(no)
        if rec is None or rec.status != models.CommissionStatus.CALCULATED \
                or rec.payout_batch_id != 26:
            raise SystemExit('REFUSING: %s is not CALCULATED in batch 26 '
                             '(%s, batch %s).' % (no, rec and rec.status,
                                                  rec and rec.payout_batch_id))

    batches = []
    for pk, (partner, status, net, member_no) in PAYOUT_BATCHES.items():
        batch = models.PayoutBatch.objects.filter(pk=pk).first()
        if batch is None or batch.partner.name != partner \
                or batch.status != status \
                or batch.total_net_payable != net:
            raise SystemExit('REFUSING: payout batch %s is not the measured '
                             '(%s, %s, %s).' % (pk, partner, status, net))
        members = list(batch.commission_records.all())
        if [m.policy.policy_no for m in members] != [member_no]:
            raise SystemExit('REFUSING: batch %s members %s, expected [%s].'
                             % (pk, [m.policy.policy_no for m in members],
                                member_no))
        if models.PaymentLedgerEntry.objects.filter(batch=batch).exists():
            raise SystemExit('REFUSING: batch %s carries a ledger row - a '
                             'payment fact is never a walkthrough artefact.'
                             % pk)
        if models.CommissionHold.objects.filter(batch=batch).exists():
            raise SystemExit('REFUSING: batch %s carries holds.' % pk)
        batches.append(batch)
    extra = models.PayoutBatch.objects.filter(month=CYCLE).exclude(
        pk__in=PAYOUT_BATCHES).count()
    if extra:
        raise SystemExit('REFUSING: %d July payout batch(es) beyond the '
                         'measured two.' % extra)

    closures = []
    for pk in CLOSURE_BATCHES:
        batch = models.IngestionBatch.objects.filter(pk=pk).first()
        if batch is None or batch.original_filename != CLOSURE_FILENAME \
                or batch.status != models.IngestionBatchStatus.VALIDATED:
            raise SystemExit('REFUSING: ingestion batch %s is not the '
                             'measured demo upload (%s, %s).'
                             % (pk, batch and batch.status,
                                batch and batch.original_filename))
        if models.Policy.objects.filter(ingestion_batch=batch).exists():
            raise SystemExit('REFUSING: ingestion batch %s created '
                             'policies.' % pk)
        if batch.rows.count() != EXPECTED['closure_rows_each']:
            raise SystemExit('REFUSING: ingestion batch %s has %d rows, '
                             'measured %d.' % (pk, batch.rows.count(),
                                               EXPECTED['closure_rows_each']))
        closures.append(batch)

    newest = list(models.ReconciliationRun.objects.filter(cycle_month=CYCLE)
                  .order_by('-pk')[:2])
    if sorted(r.pk for r in newest) != sorted(RECON_RUNS):
        raise SystemExit('REFUSING: the two newest July runs are %s, this '
                         'act retires exactly %s - a later run exists.'
                         % (sorted(r.pk for r in newest),
                            sorted(RECON_RUNS)))
    runs, restores = [], []
    for pk, filename in RECON_RUNS.items():
        run = models.ReconciliationRun.objects.get(pk=pk)
        if run.original_filename != filename:
            raise SystemExit('REFUSING: run %s is %r, expected %r.'
                             % (pk, run.original_filename, filename))
        for item in models.ReconciliationItem.objects.filter(run=run):
            prior = (models.ReconciliationItem.objects
                     .filter(commission_record_id=item.commission_record_id,
                             cycle_month=CYCLE)
                     .exclude(pk=item.pk)
                     .order_by('-created_at', '-id').first())
            same = (prior is not None
                    and prior.match_result == item.match_result
                    and prior.insurer_premium == item.insurer_premium
                    and prior.incoming_commission == item.incoming_commission
                    and prior.premium_variance == item.premium_variance)
            if not same:
                raise SystemExit(
                    'REFUSING: run %s item for record %s has NO verdict-'
                    'identical prior - deleting it would change the '
                    'standing reconciliation.'
                    % (pk, item.commission_record_id))
            if item.hold_state == models.HoldState.OPEN:
                if prior.hold_state != models.HoldState.SUPERSEDED:
                    raise SystemExit(
                        'REFUSING: run %s OPEN item (record %s) has a prior '
                        'in state %r, not SUPERSEDED - un-supersession '
                        'would be a guess.'
                        % (pk, item.commission_record_id, prior.hold_state))
                restores.append((item, prior))
        runs.append(run)

    counts = standing_counts()
    if counts != EXPECTED['standing']:
        raise SystemExit('REFUSING: standing reconciliation is %s, measured '
                         '%s.' % (counts, EXPECTED['standing']))
    say('    the set matches what this act was written against: 3 approved '
        'records, 1 batched record, payout batches 25+26 (4 documents, 2 '
        'invoices), closure batches 21+22, recon runs 120+121 (%d items, '
        '%d holds to re-open)'
        % (models.ReconciliationItem.objects.filter(
               run_id__in=RECON_RUNS).count(), len(restores)))
    return by_no, batches, closures, runs, restores


def execute(actor, by_no, batches, closures, runs, restores):
    say('')
    say('[2] WRITING')
    for no, step in WITHDRAW.items():
        rec = by_no[no]
        before = {'status': rec.status, 'current_step': rec.current_step,
                  'payout_batch': rec.payout_batch_id}
        rec.status = models.CommissionStatus.CALCULATED
        rec.current_step = step
        rec.payout_batch = None
        rec.save(update_fields=['status', 'current_step', 'payout_batch',
                                'updated_at'])
        models.AuditLog.objects.create(
            actor=actor, action=AUDIT_WITHDRAW,
            entity_type='CommissionRecord', entity_id=str(rec.pk),
            before_values=dict(before, policy_no=no, reason=REASON),
            after_values={'status': rec.status, 'current_step': step,
                          'payout_batch': None})
        say('    %-28s APPROVED -> CALCULATED%s' % (
            no, ' (back at the Operations step)' if step else
            ', out of the chain'))
    for no in UNBATCH:
        rec = by_no[no]
        before = {'payout_batch': rec.payout_batch_id, 'status': rec.status}
        rec.payout_batch = None
        rec.save(update_fields=['payout_batch', 'updated_at'])
        models.AuditLog.objects.create(
            actor=actor, action=AUDIT_WITHDRAW,
            entity_type='CommissionRecord', entity_id=str(rec.pk),
            before_values=dict(before, policy_no=no, reason=REASON),
            after_values={'payout_batch': None, 'status': rec.status})
        say('    %-28s left batch 26 (status untouched)' % no)

    for batch in batches:
        documents = list(models.Document.objects.filter(payout_batch=batch))
        invoices = list(models.Invoice.objects.filter(payout_batch=batch))
        snapshot = {
            'batch_id': batch.pk, 'month': str(batch.month),
            'status': batch.status, 'run_no': batch.run_no,
            'partner': batch.partner.name,
            'total_gross_referral': str(batch.total_gross_referral),
            'total_gst': str(batch.total_gst),
            'total_tds': str(batch.total_tds),
            'total_net_payable': str(batch.total_net_payable),
            'documents': [{'id': d.pk, 'kind': d.kind,
                           'filename': d.original_filename,
                           'sha256': d.sha256, 'bytes': d.byte_size}
                          for d in documents],
            'invoices': [{'id': i.pk, 'party': i.party,
                          'amount': str(i.amount), 'status': i.status}
                         for i in invoices],
            'reason': REASON,
        }
        for invoice in invoices:
            invoice.delete()
        for document in documents:
            document.delete()
        batch.delete()
        models.AuditLog.objects.create(
            actor=actor, action=AUDIT_BATCH, entity_type='PayoutBatch',
            entity_id=str(snapshot['batch_id']), before_values=snapshot,
            after_values=None)
        say('    payout batch %s (%s) retired with %d document(s), %d '
            'invoice(s)' % (snapshot['batch_id'], snapshot['partner'],
                            len(documents), len(invoices)))

    for batch in closures:
        counts = batch.counts()
        snapshot = {
            'batch_id': batch.pk, 'cycle_month': str(batch.cycle_month),
            'status': batch.status,
            'original_filename': batch.original_filename,
            'template': (batch.source_template.name
                         if batch.source_template_id else None),
            'counts': counts, 'policies_created': 0, 'reason': REASON,
        }
        batch.rows.all().delete()
        batch.delete()
        models.AuditLog.objects.create(
            actor=actor, action=AUDIT_INGEST, entity_type='IngestionBatch',
            entity_id=str(snapshot['batch_id']), before_values=snapshot,
            after_values=None)
        say('    closure batch %s retired (%d staged rows, 0 policies)'
            % (snapshot['batch_id'], counts['total']))

    reopened = 0
    for item, prior in restores:
        prior.hold_state = models.HoldState.OPEN
        prior.save(update_fields=['hold_state'])
        reopened += 1
    for run in runs:
        items = list(models.ReconciliationItem.objects.filter(run=run))
        snapshot = {
            'run_id': run.pk, 'cycle_month': str(run.cycle_month),
            'original_filename': run.original_filename, 'status': run.status,
            'items': [{'id': i.pk, 'record': i.commission_record_id,
                       'match_result': i.match_result,
                       'hold_state': i.hold_state} for i in items],
            'priors_reopened': [p.pk for i, p in restores
                                if i.run_id == run.pk],
            'reason': REASON,
        }
        for item in items:
            item.delete()
        run.delete()
        models.AuditLog.objects.create(
            actor=actor, action=AUDIT_RECON,
            entity_type='ReconciliationRun',
            entity_id=str(snapshot['run_id']), before_values=snapshot,
            after_values=None)
        say('    recon run %s (%s) retired, %d item(s) removed'
            % (snapshot['run_id'], snapshot['original_filename'],
               len(items)))
    say('    prior holds re-opened: %d' % reopened)


def verify(before_money, before_standing):
    say('')
    say('[3] AFTER')
    rc = 0
    if money_fingerprint() != before_money:
        say('    *** MONEY MOVED - rolling back ***')
        rc = 1
    else:
        say('    every rate and rupee on all %d July records byte-identical'
            % len(before_money))
    counts = standing_counts()
    say('    standing reconciliation: %s' % counts)
    if counts != before_standing:
        say('    *** the standing reconciliation MOVED - rolling back ***')
        rc = 1
    status = {}
    in_chain = []
    for rec in july_records():
        status[rec.status] = status.get(rec.status, 0) + 1
        if rec.current_step:
            in_chain.append((rec.policy.policy_no, rec.current_step))
    say('    July records: %s; in the chain: %s'
        % (', '.join('%s %d' % kv for kv in sorted(status.items())),
           sorted(in_chain)))
    if status.get(models.CommissionStatus.APPROVED, 0) != 0:
        say('    *** APPROVED records remain ***')
        rc = 1
    want_chain = sorted([('0239921479', 'OPERATIONS'),
                         ('4011/E/448187453/00/000', 'OPERATIONS')])
    if sorted(in_chain) != want_chain:
        say('    *** the chain is not the pre-demo posture %s ***'
            % want_chain)
        rc = 1
    left = models.PayoutBatch.objects.filter(month=CYCLE).count()
    say('    July payout batches left: %d; documents: %d; invoices: %d'
        % (left, models.Document.objects.count(),
           models.Invoice.objects.count()))
    if left:
        rc = 1
    if models.Approval.objects.count() != EXPECTED['approval_rows']:
        say('    *** approval rows moved - history must not change ***')
        rc = 1
    return rc


class _Rollback(Exception):
    pass


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='tanish.ahire')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back)'))
    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        say('REFUSING: no user %r on this database.' % opts.actor)
        return 2
    if actor.role != models.Role.ADMIN:
        say('REFUSING: %s has role %r - retiring staged batches and frozen '
            'documents is an ADMIN act.' % (actor.username, actor.role))
        return 2
    executor = MigrationExecutor(connection)
    if executor.migration_plan(executor.loader.graph.leaf_nodes()):
        say('REFUSING: pending migrations - migrate first.')
        return 2
    say('ACTOR: %s (%s)' % (actor.username, actor.role))
    say('')
    rc = 0
    try:
        with transaction.atomic():
            before_money = money_fingerprint()
            before_standing = standing_counts()
            by_no, batches, closures, runs, restores = identify()
            execute(actor, by_no, batches, closures, runs, restores)
            rc = verify(before_money, before_standing)
            if rc:
                transaction.set_rollback(True)
                say('')
                say('*** VERIFY FAILED - rolled back, nothing kept. ***')
            elif not opts.apply:
                raise _Rollback()
    except _Rollback:
        say('')
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    except SystemExit:
        raise
    except Exception:                                        # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        return 1
    if rc:
        return 1
    say('')
    say('APPLIED.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
