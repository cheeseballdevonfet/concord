r"""THE D-E3 CALL, CARRIED OUT - retire the 2026-08-14 e2e rehearsal state that
sits on hosted's REAL July records, so the real cycle can be computed and
signed by real people.

SEAM (c). Writes NOTHING without --apply: every step runs inside ONE
transaction that is rolled back at the end of a dry run, so the counts you
read are the counts the real run will produce.

WHAT THIS IS ABOUT. On 2026-08-14 the end-to-end sprint drove the whole payout
half on the HOSTED instance against the REAL July book. D-E3 chose to KEEP the
artefacts rather than delete them, so the 2026-08-11-era demo would show real
generated documents instead of empty screens. That reason is spent, and the
kept state is now LIVE STATE on the launch venue:

  - 39 real July records are terminally APPROVED under four DEACTIVATED test
    accounts (e2e.ops / e2e.review / e2e.approve / e2e.release);
  - 14 payout batches (1 GENERATED, 13 STAGED) carry them, with frozen
    documents, RAISED invoices, a ledger row and 50/50 renewal holds;
  - a SYNTHETIC reconciliation run marks 30 of them MATCHED.

Each of those three layers INDEPENDENTLY stops calc_runs from ever recomputing
those records (calc_runs.classify: SKIP_APPROVED, SKIP_BATCHED,
SKIP_RECON_VERIFIED), and the batch layer also stops approvals.decide from
correcting one (approvals.batch_lock_reason - a STAGED batch has "left the
building"). That is why the s102 sheet-overrides act REFUSES on hosted: both
of the records Pooja named are inside it.

WHAT IT DOES (--scope all, the default):
  [1] WITHDRAWS each rehearsal record to the calculation run - status back to
      CALCULATED, current_step cleared, payout_batch cleared. Exactly the
      posture the s102 first-step SEND_BACK produces (D-10 amendment 3): the
      record leaves the chain, keeps its figures, and the next run recomputes
      it. NO MONEY FIELD IS TOUCHED - the act asserts every rate and every
      rupee is byte-identical before and after, and rolls back if not.
  [2] RETIRES the rehearsal batches and everything hanging off them - payout
      holds, invoices, the ledger row, the frozen documents, then the batch -
      each with a FULL before-snapshot on an AuditLog row, because after the
      delete that row is the only remaining record they were ever here (the
      retire_ingestion_batch precedent, W-6).
  [3] RETIRES the SYNTHETIC reconciliation run and its items, so a real
      insurer MIS is never layered on top of 30 records a file built from our
      own figures already marked human-verified.

WHAT IT NEVER TOUCHES: the Approval rows (they are the HISTORY - e2e.ops did
approve on 2026-08-14, and deleting that would be the audit-trail damage this
platform exists to prevent), the append-only AuditLog, any money field, any
policy, any grid, any partner, and any record that is not part of the
rehearsal.

--scope blocking is the SMALLER call: only the batches that carry the two
s102 override policies (batches 7 and 24 as measured 2026-08-15), leaving the
rest of the rehearsal standing. It unblocks the overrides act and nothing
else.

SAFETY BELTS - any hit is a LOUD refusal with NOTHING written:
  - an APPROVED July record carrying even ONE approval by a non-e2e account
    (a real signature - this act is not written for that);
  - an e2e approval on a record outside the identified set;
  - a batch in SENT or PAID state, or one whose members are not all in the
    set;
  - a ledger row that records an actual payment (status not PENDING, or an
    amount / date present);
  - a RELEASED payout hold;
  - a July reconciliation run that is NOT the synthetic rehearsal one;
  - any measured count that differs from what this act was written against
    (below) - the numbers are re-measured on the live database and compared;
  - a pending migration; an actor who is not an ADMIN.

USAGE:
    .venv\Scripts\python scripts\s103_rehearsal_reset.py --sandbox <copy>
    .venv\Scripts\python scripts\s103_rehearsal_reset.py                 # dry run
    .venv\Scripts\python scripts\s103_rehearsal_reset.py --apply
    .\scripts\hosted_apply.ps1 -Act s103_rehearsal_reset.py              # hosted

ORDER ON HOSTED: this act comes BEFORE s102_july_sheet_overrides.py and
before the whole-cycle recompute the re-ingest act runs.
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
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set - '
                         'pick one target.')
    _path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(_path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % _path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + _path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's103-reset-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import db_target, models                         # noqa: E402

CYCLE = date(2026, 7, 1)

# The four rehearsal accounts, by their own identity (SPRINT_E2E_PLAN D-E1).
# Membership of this tuple is what makes a signature a REHEARSAL signature -
# never the record's status, never what a row happens to touch.
E2E_USERNAMES = ('e2e.ops', 'e2e.review', 'e2e.approve', 'e2e.release')

# The synthetic MIS the rehearsal reconciled against (D-E2). A run whose
# filename does not start with this marker is a REAL reconciliation and this
# act refuses rather than touch it.
SYNTHETIC_MARKER = 'SYNTHETIC-E2E-REHEARSAL'

# The two records Pooja named in her 2026-08-26 answers, which
# s102_july_sheet_overrides.py cannot correct while their batches stand.
BLOCKING_POLICIES = ('0239921479', '4011/E/448187453/00/000')

AUDIT_WITHDRAW = 'rehearsal_record_withdrawn'
AUDIT_BATCH = 'rehearsal_batch_retired'
AUDIT_RECON = 'rehearsal_recon_run_retired'

REASON = ('D-E3 revisited 2026-08-27 (s103): the 2026-08-14 e2e rehearsal '
          'state is retired from hosted so the real July cycle can be '
          'recomputed and signed by real people. The Approval rows and the '
          'AuditLog are kept - this removes the LIVE state, not the history.')

# What this act was written against - the hosted database as dumped
# 2026-08-15 16:24 (concord-hosted-2026-08-15-1609-post-s98_remark_map_apply
# .json, re-measured 2026-08-27). Every one of these is re-counted on the
# live database and a difference REFUSES: hosted having moved since is
# exactly the case where a silent proceed would be wrong.
EXPECTED = {
    'all': {
        'records': 39,
        'net_payable': Decimal('140869.52'),
        'batches': 14,
        'documents': 28,
        'invoices': 14,
        'ledger': 1,
        'holds': 7,
        'held_amount': Decimal('9617.01'),
        'recon_runs': 1,
        'recon_items': 32,
    },
    'blocking': {
        'records': 3,
        'net_payable': Decimal('15462.59'),
        'batches': 2,
        'documents': 4,
        'invoices': 2,
        'ledger': 0,
        'holds': 1,
        'held_amount': Decimal('1671.93'),
        'recon_runs': 0,
        'recon_items': 0,
    },
}

MOVED = {'n': None}


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def pending_migrations():
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def july_records():
    return (models.CommissionRecord.objects
            .filter(policy__ingestion_batch__cycle_month=CYCLE)
            .select_related('policy'))


def money_fingerprint(records):
    """Every money field + provenance of every record, keyed by pk. The act
    compares this before and after and rolls back on ANY difference: a
    withdrawal that moves a figure is not a withdrawal."""
    out = {}
    for r in records:
        out[r.pk] = (r.rate_used, r.gross_referral, r.gst_amount,
                     r.final_referral, r.tds_pct, r.tds_amount,
                     r.net_payable, r.incoming_commission, r.hold_reason)
    return out


def identify(scope):
    """The rehearsal set, by its own identity, with every belt applied. Any
    surprise raises SystemExit and NOTHING is written."""
    say('[1] IDENTIFY THE REHEARSAL SET')

    users = {u.username: u for u in models.User.objects.filter(
        username__in=E2E_USERNAMES)}
    missing = [u for u in E2E_USERNAMES if u not in users]
    if missing:
        raise SystemExit(
            'REFUSING: this database has no %s account(s) - it is not the '
            'instance the 2026-08-14 rehearsal ran on.' % ', '.join(missing))
    e2e_ids = {u.pk for u in users.values()}
    active = sorted(u.username for u in users.values() if u.is_active)
    say('    e2e accounts present: %s (active: %s)'
        % (', '.join(E2E_USERNAMES), ', '.join(active) or 'none'))

    records = {r.pk: r for r in july_records()}
    approvals_by_record = {}
    for row in models.Approval.objects.filter(
            policy__ingestion_batch__cycle_month=CYCLE).select_related(
                'actor'):
        for pk, rec in records.items():
            if rec.policy_id == row.policy_id:
                approvals_by_record.setdefault(pk, []).append(row)
                break

    approved = {pk: r for pk, r in records.items()
                if r.status == models.CommissionStatus.APPROVED}
    say('    July records: %d (APPROVED %d, approval rows %d)'
        % (len(records), len(approved),
           sum(len(v) for v in approvals_by_record.values())))

    # BELT: a real signature anywhere in the approved set stops everything.
    real_signed = []
    for pk in approved:
        for row in approvals_by_record.get(pk, ()):
            if row.actor_id not in e2e_ids:
                real_signed.append((records[pk].policy.policy_no,
                                    row.actor.username, row.step,
                                    row.decision))
    if real_signed:
        for policy_no, who, step, what in real_signed[:10]:
            say('      %s: %s %s by %s' % (policy_no, what, step, who))
        raise SystemExit(
            'REFUSING: %d approval row(s) on APPROVED July records were '
            'written by a REAL account, not the rehearsal accounts. This act '
            'retires the REHEARSAL only - a real sign-off is not its to '
            'undo.' % len(real_signed))

    # BELT: an e2e signature outside the approved set means the rehearsal
    # touched something this act does not know about.
    stray = [row for pk, rows in approvals_by_record.items() for row in rows
             if row.actor_id in e2e_ids and pk not in approved]
    if stray:
        raise SystemExit(
            'REFUSING: %d rehearsal approval row(s) sit on records that are '
            'NOT APPROVED (first: policy id %s, %s %s). The rehearsal state '
            'is not the shape this act was written for.'
            % (len(stray), stray[0].policy_id, stray[0].decision,
               stray[0].step))

    rehearsal = {pk: r for pk, r in approved.items()
                 if approvals_by_record.get(pk)}
    unsigned = sorted(records[pk].policy.policy_no
                      for pk in approved if pk not in rehearsal)
    if unsigned:
        raise SystemExit(
            'REFUSING: %d APPROVED July record(s) carry NO approval row at '
            'all (%s) - unexplained state, not the rehearsal.'
            % (len(unsigned), ', '.join(unsigned[:5])))

    # Batches. A July batch is in scope only when EVERY member is in the set.
    batches = list(models.PayoutBatch.objects.filter(month=CYCLE)
                   .order_by('pk'))
    in_scope_batches = []
    for batch in batches:
        members = list(batch.commission_records.all())
        if not members:
            raise SystemExit(
                'REFUSING: payout batch %s has no member records - '
                'unexplained state.' % batch.pk)
        outside = [m for m in members if m.pk not in rehearsal]
        if outside:
            raise SystemExit(
                'REFUSING: payout batch %s carries %d record(s) that are not '
                'part of the rehearsal (first policy id %s). Retiring it '
                'would move something real.'
                % (batch.pk, len(outside), outside[0].policy_id))
        if batch.status in (models.PayoutBatchStatus.SENT,
                            models.PayoutBatchStatus.PAID):
            raise SystemExit(
                'REFUSING: payout batch %s is %s - money has left the '
                'building. Nothing here may touch it.'
                % (batch.pk, batch.status))
        in_scope_batches.append(batch)

    if scope == 'blocking':
        wanted = set()
        for batch in in_scope_batches:
            for member in batch.commission_records.all():
                if member.policy.policy_no in BLOCKING_POLICIES:
                    wanted.add(batch.pk)
        if len(wanted) != len(BLOCKING_POLICIES):
            raise SystemExit(
                'REFUSING: expected the %d blocking policies to sit in %d '
                'distinct batches, found %d (%s).'
                % (len(BLOCKING_POLICIES), len(BLOCKING_POLICIES),
                   len(wanted), sorted(wanted)))
        in_scope_batches = [b for b in in_scope_batches if b.pk in wanted]
        keep = set()
        for batch in in_scope_batches:
            keep.update(m.pk for m in batch.commission_records.all())
        rehearsal = {pk: r for pk, r in rehearsal.items() if pk in keep}

    batch_ids = [b.pk for b in in_scope_batches]
    documents = list(models.Document.objects.filter(
        payout_batch_id__in=batch_ids).order_by('pk'))
    invoices = list(models.Invoice.objects.filter(
        payout_batch_id__in=batch_ids).order_by('pk'))
    holds = list(models.CommissionHold.objects.filter(
        batch_id__in=batch_ids).order_by('pk'))
    released = [h for h in holds
                if h.released_at is not None or h.released_batch_id]
    if released:
        raise SystemExit(
            'REFUSING: payout hold %s has been RELEASED - a released hold is '
            'a settlement fact, not a rehearsal artefact.' % released[0].pk)
    ledger = list(models.PaymentLedgerEntry.objects.filter(
        batch_id__in=batch_ids).order_by('pk'))
    for entry in ledger:
        if (entry.payment_status != models.LedgerPaymentStatus.PENDING
                or entry.amount_paid is not None
                or entry.paid_on is not None):
            raise SystemExit(
                'REFUSING: ledger entry %s on batch %s records a payment '
                '(%s / %s / %s). A payment fact is never a rehearsal '
                'artefact.' % (entry.pk, entry.batch_id,
                               entry.payment_status, entry.amount_paid,
                               entry.paid_on))

    recon_runs, recon_items = [], []
    if scope == 'all':
        for run in models.ReconciliationRun.objects.filter(
                cycle_month=CYCLE).order_by('pk'):
            if not (run.original_filename or '').startswith(
                    SYNTHETIC_MARKER):
                raise SystemExit(
                    'REFUSING: reconciliation run %s (%r) is not the '
                    'synthetic rehearsal run - a real MIS reconciliation is '
                    'not this act\'s to retire.'
                    % (run.pk, run.original_filename))
            recon_runs.append(run)
        recon_items = list(models.ReconciliationItem.objects.filter(
            run_id__in=[r.pk for r in recon_runs]).order_by('pk'))
        outside = [i for i in recon_items
                   if i.commission_record_id not in rehearsal]
        if outside:
            raise SystemExit(
                'REFUSING: %d synthetic reconciliation item(s) point at '
                'records outside the rehearsal set (first: record %s).'
                % (len(outside), outside[0].commission_record_id))

    found = {
        'records': len(rehearsal),
        'net_payable': sum((r.net_payable or Decimal('0'))
                           for r in rehearsal.values()),
        'batches': len(in_scope_batches),
        'documents': len(documents),
        'invoices': len(invoices),
        'ledger': len(ledger),
        'holds': len(holds),
        'held_amount': sum((h.held_amount or Decimal('0')) for h in holds),
        'recon_runs': len(recon_runs),
        'recon_items': len(recon_items),
    }
    want = EXPECTED[scope]
    say('')
    say('    %-14s %14s %14s' % ('', 'expected', 'found'))
    drift = []
    for key in ('records', 'net_payable', 'batches', 'documents', 'invoices',
                'ledger', 'holds', 'held_amount', 'recon_runs',
                'recon_items'):
        mark = '' if found[key] == want[key] else '   <-- DIFFERS'
        fmt = money if key in ('net_payable', 'held_amount') else str
        say('    %-14s %14s %14s%s' % (key, fmt(want[key]), fmt(found[key]),
                                       mark))
        if found[key] != want[key]:
            drift.append(key)
    if drift:
        raise SystemExit(
            '\nREFUSING: %s differ(s) from what this act was written '
            'against (the hosted state of 2026-08-15, re-measured '
            '2026-08-27). The database has moved. Send this output back '
            'before anything is written - a silent proceed here would act on '
            'a state nobody has looked at.' % ', '.join(drift))
    say('')
    say('    the set matches what this act was written against.')
    return rehearsal, in_scope_batches, documents, invoices, holds, ledger, \
        recon_runs, recon_items


def show(rehearsal, batches, holds):
    say('')
    say('[2] WHAT IS IN THE SET')
    say('    batches:')
    for batch in batches:
        members = list(batch.commission_records.all())
        partner = batch.partner.name if batch.partner_id else '(none)'
        say('      %2d  %-10s %-34s %2d record(s)  batch total %12s'
            % (batch.pk, batch.status, partner[:34], len(members),
               money(batch.total_net_payable)))
    say('    records carrying a figure (top 10 by net):')
    ranked = sorted(rehearsal.values(),
                    key=lambda r: -(r.net_payable or Decimal('0')))
    for rec in ranked[:10]:
        say('      %-26s %-30s rate %-8s net %12s'
            % (rec.policy.policy_no[:26],
               (rec.policy.partner.name if rec.policy.partner_id
                else '(none)')[:30],
               rec.rate_used, money(rec.net_payable)))
    if len(ranked) > 10:
        say('      ... and %d more' % (len(ranked) - 10))
    if holds:
        say('    50/50 renewal holds withheld by those batches: %d, %s'
            % (len(holds), money(sum((h.held_amount or Decimal('0'))
                                     for h in holds))))
    for rec in rehearsal.values():
        if rec.policy.policy_no in BLOCKING_POLICIES:
            say('    ** %s is one of the two records Pooja named on '
                '2026-08-26 - this act is what lets the overrides act reach '
                'it. **' % rec.policy.policy_no)


def execute(actor, rehearsal, batches, documents, invoices, holds, ledger,
            recon_runs, recon_items):
    say('')
    say('[3] WRITING')

    # [a] the records: out of the chain, out of the batch, back to the run.
    for rec in rehearsal.values():
        before = {'status': rec.status, 'current_step': rec.current_step,
                  'payout_batch': rec.payout_batch_id}
        rec.status = models.CommissionStatus.CALCULATED
        rec.current_step = ''
        rec.payout_batch = None
        rec.save(update_fields=['status', 'current_step', 'payout_batch',
                                'updated_at'])
        models.AuditLog.objects.create(
            actor=actor, action=AUDIT_WITHDRAW,
            entity_type='CommissionRecord', entity_id=str(rec.pk),
            before_values=dict(before, policy_no=rec.policy.policy_no,
                               reason=REASON),
            after_values={'status': rec.status, 'current_step': '',
                          'payout_batch': None})
    say('    withdrawn to the calculation run: %d record(s)' % len(rehearsal))

    # [b] the batches, with the FULL before-snapshot on the audit row: after
    #     the delete that row is the only remaining record of them.
    docs_by_batch, inv_by_batch = {}, {}
    holds_by_batch, ledger_by_batch = {}, {}
    for d in documents:
        docs_by_batch.setdefault(d.payout_batch_id, []).append(d)
    for i in invoices:
        inv_by_batch.setdefault(i.payout_batch_id, []).append(i)
    for h in holds:
        holds_by_batch.setdefault(h.batch_id, []).append(h)
    for entry in ledger:
        ledger_by_batch.setdefault(entry.batch_id, []).append(entry)

    for batch in batches:
        snapshot = {
            'batch_id': batch.pk,
            'month': str(batch.month),
            'status': batch.status,
            'run_no': batch.run_no,
            'partner': (batch.partner.name if batch.partner_id else None),
            'total_gross_referral': str(batch.total_gross_referral),
            'total_gst': str(batch.total_gst),
            'total_tds': str(batch.total_tds),
            'total_net_payable': str(batch.total_net_payable),
            'mis_file_ref': batch.mis_file_ref,
            'documents': [{'id': d.pk, 'kind': d.kind,
                           'filename': d.original_filename,
                           'sha256': d.sha256, 'bytes': d.byte_size}
                          for d in docs_by_batch.get(batch.pk, ())],
            'invoices': [{'id': i.pk, 'party': i.party,
                          'amount': str(i.amount), 'status': i.status}
                         for i in inv_by_batch.get(batch.pk, ())],
            'holds': [{'id': h.pk, 'kind': h.kind, 'status': h.status,
                       'held_amount': str(h.held_amount),
                       'record': h.record_id}
                      for h in holds_by_batch.get(batch.pk, ())],
            'ledger': [{'id': e.pk, 'payment_status': e.payment_status,
                        'tds_deposit_status': e.tds_deposit_status,
                        'notes': e.notes}
                       for e in ledger_by_batch.get(batch.pk, ())],
            'reason': REASON,
        }
        for entry in ledger_by_batch.get(batch.pk, ()):
            entry.delete()
        for hold in holds_by_batch.get(batch.pk, ()):
            hold.delete()
        for invoice in inv_by_batch.get(batch.pk, ()):
            invoice.delete()
        for document in docs_by_batch.get(batch.pk, ()):
            document.delete()
        batch.delete()
        models.AuditLog.objects.create(
            actor=actor, action=AUDIT_BATCH, entity_type='PayoutBatch',
            entity_id=str(snapshot['batch_id']), before_values=snapshot,
            after_values=None)
    say('    retired: %d batch(es), %d document(s), %d invoice(s), %d '
        'hold(s), %d ledger row(s)'
        % (len(batches), len(documents), len(invoices), len(holds),
           len(ledger)))

    # [c] the synthetic reconciliation.
    for run in recon_runs:
        items = [i for i in recon_items if i.run_id == run.pk]
        snapshot = {
            'run_id': run.pk,
            'cycle_month': str(run.cycle_month),
            'original_filename': run.original_filename,
            'status': run.status,
            'notes': run.notes,
            'items': [{'id': i.pk, 'record': i.commission_record_id,
                       'match_result': i.match_result}
                      for i in items],
            'reason': REASON,
        }
        for item in items:
            item.delete()
        run.delete()
        models.AuditLog.objects.create(
            actor=actor, action=AUDIT_RECON,
            entity_type='ReconciliationRun', entity_id=str(snapshot['run_id']),
            before_values=snapshot, after_values=None)
    if recon_runs:
        say('    retired: %d synthetic reconciliation run(s), %d item(s)'
            % (len(recon_runs), len(recon_items)))
    MOVED['n'] = len(rehearsal)


def verify(scope, before_money, expected_batches_left):
    say('')
    say('[4] AFTER')
    records = list(july_records())
    after_money = money_fingerprint(records)
    rc = 0
    if after_money != before_money:
        changed = [pk for pk in before_money
                   if before_money[pk] != after_money.get(pk)]
        say('    *** MONEY MOVED on %d record(s): %s ***'
            % (len(changed), changed[:10]))
        rc = 1
    else:
        say('    every rate and every rupee on all %d July records is '
            'byte-identical to before: OK' % len(records))

    counts = {}
    for rec in records:
        counts[rec.status] = counts.get(rec.status, 0) + 1
    say('    July records by status: %s'
        % ', '.join('%s %d' % kv for kv in sorted(counts.items())))
    still_batched = [r.pk for r in records if r.payout_batch_id is not None]
    in_chain = [r.pk for r in records if r.current_step]
    say('    still attached to a batch: %d; still in the chain: %d'
        % (len(still_batched), len(in_chain)))
    batches_left = models.PayoutBatch.objects.filter(month=CYCLE).count()
    say('    July payout batches left: %d (expected %d)'
        % (batches_left, expected_batches_left))
    if batches_left != expected_batches_left:
        say('    *** batch count is not what was predicted ***')
        rc = 1
    if scope == 'all':
        approved_left = counts.get(models.CommissionStatus.APPROVED, 0)
        if approved_left:
            say('    *** %d record(s) are still APPROVED ***' % approved_left)
            rc = 1
        runs_left = models.ReconciliationRun.objects.filter(
            cycle_month=CYCLE).count()
        say('    July reconciliation runs left: %d' % runs_left)
        if runs_left:
            rc = 1
    say('')
    say('    NOTE: nothing here recomputes anything. The withdrawn records '
        'keep the figures they had; the next calc run is what re-prices '
        'them.')
    return rc


def main():
    ap = argparse.ArgumentParser(
        description='s103 - retire the 2026-08-14 e2e rehearsal state.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit rows - MUST exist '
                         'in the target database.')
    ap.add_argument('--scope', default='all', choices=('all', 'blocking'),
                    help="'all' retires the whole rehearsal; 'blocking' "
                         'retires only the batches carrying the two records '
                         'Pooja named on 2026-08-26.')
    ap.add_argument('--sandbox', default='',
                    help='Path to a THROWAWAY sqlite copy to rehearse on.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    say('SCOPE: %s' % opts.scope)
    if opts.sandbox:
        say('SANDBOX: %s' % opts.sandbox)
    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        say('REFUSING: no user %r in this database. Pass --actor with one '
            'of: %s' % (opts.actor, ', '.join(sorted(
                models.User.objects.values_list('username', flat=True)))))
        return 2
    # Deliberately NARROWER than the other s101/s102 acts, which gate on
    # "may act at the first approval step" (ADMIN or OPERATIONS): this one
    # DELETES staged batches and frozen documents. That is an administrative
    # act, not a first-step decision.
    if actor.role != models.Role.ADMIN:
        say('REFUSING: %s has role %r - retiring staged batches and frozen '
            'documents is an ADMIN act.' % (actor.username, actor.role))
        return 2
    say('ACTOR: %s (%s)' % (actor.username, actor.role))
    pending = pending_migrations()
    if pending:
        say('REFUSING: pending migration(s) %s - migrate first.'
            % ', '.join(pending))
        return 2
    say('MIGRATIONS: none pending')
    say('')

    rc = 0
    try:
        with transaction.atomic():
            before_money = money_fingerprint(july_records())
            total_batches = models.PayoutBatch.objects.filter(
                month=CYCLE).count()
            found = identify(opts.scope)
            (rehearsal, batches, documents, invoices, holds, ledger,
             recon_runs, recon_items) = found
            show(rehearsal, batches, holds)
            execute(actor, rehearsal, batches, documents, invoices, holds,
                    ledger, recon_runs, recon_items)
            rc = verify(opts.scope, before_money,
                        total_batches - len(batches))
            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept.')
            elif rc != 0:
                transaction.set_rollback(True)
                say('')
                say('*** THE RUN DID NOT MATCH THE PREDICTION - rolled back, '
                    'nothing kept. Investigate before applying. ***')
    except SystemExit as exc:
        say('')
        say(str(exc))
        return 2
    except Exception:                                      # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0:
        say('')
        say('APPLIED. The rehearsal state is gone; its history is not. On '
            'the HOSTED database this act is not finished until you also run '
            'an export + scripts/db_backup.py (the 3-day recovery window '
            'rule).')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
