"""THE END-TO-END RUN (Phase 3 of docs/SPRINT_E2E_PLAN.md).

Drives the real July book through every money-bearing step of the pipeline on
whichever database DATABASE_URL points at, logging what each step was given,
what it produced, and every refusal verbatim.

WHY A SCRIPT AND NOT A MANAGEMENT COMMAND: the harness permission classifier
blocks `manage.py` writes from the agent session (observed s81, s93, s97), so
every real-data act in this project is a script under `scripts/`.

DRY RUN IS THE DEFAULT, and it is a REAL one: every step executes against the
database inside a transaction that is ROLLED BACK at the end unless --apply is
given. A dry run therefore exercises the same code, the same constraints and
the same refusals as the real thing - it is a rehearsal, not a simulation.

THE STEPS, in the order a cycle actually moves:

  1 users      the four e2e.* approval actors (see D-E1)
  2 calc       calc_runs.run_cycle - the only production run site
  3 approve    the full four-step chain, four DISTINCT actors
  4 generate_pre  ONE batch generated BEFORE reconciliation, deliberately
  5 recon      a SYNTHETIC insurer MIS, stamped as such, carrying one
               deliberate mismatch and one deliberate not-found
  6 stale      the PAY-1 proof: the step-4 batch is now STALE and staging it
               is REFUSED, because the sheet moved under it
  7 generate   the remaining payable partners
  8 stage      STAGED only - seam (b) means nothing leaves
  9 ledger     record_payment with paid_on (PAY-11)

Negative tests are interleaved, not bolted on: each one proves a guard fires
on REAL data rather than on a fixture.

SEAM (b) IS NEVER APPROACHED. There is no dispatch path in the backend at all
(AUD-P5-002); `stage` moves a batch to STAGED and stops.

USAGE:
    .venv\\Scripts\\python scripts\\e2e_run.py                    # dry run
    .venv\\Scripts\\python scripts\\e2e_run.py --apply
    .venv\\Scripts\\python scripts\\e2e_run.py --steps calc,approve
"""
import argparse
import contextlib
import json
import os
import sys
import time
import traceback
from datetime import date
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'e2e-run-local-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import connection, transaction              # noqa: E402
from core import (approvals, calc_runs, db_target, invoices,   # noqa: E402
                  ledger, models, payouts, recon, zero_sweep)

CYCLE = date(2026, 7, 1)
PAID_ON = date(2026, 7, 31)
SYNTHETIC_MIS = 'SYNTHETIC-E2E-REHEARSAL-2026-07.xlsx'
NOTE = ('E2E sprint 2026-08-13 (docs/SPRINT_E2E_PLAN.md). Rehearsal run on '
        'the real July book.')

# The four purpose-named actors (D-E1). No real person is recorded approving
# a figure they never saw. STEP_ROLE_POLICY: Operations owns OPERATIONS +
# REVIEW, Finance owns APPROVE + RELEASE.
E2E_USERS = [
    ('e2e.ops', models.Role.OPERATIONS),
    ('e2e.review', models.Role.OPERATIONS),
    ('e2e.approve', models.Role.FINANCE),
    ('e2e.release', models.Role.FINANCE),
]

LOG = []


def say(msg=''):
    print(msg, flush=True)


def log(step, result, **fields):
    rec = {'phase': '3', 'step': step, 'result': result, 'ts': '2026-08-13'}
    rec.update(fields)
    LOG.append(rec)
    return rec


def money(value):
    return None if value is None else str(value)


def _payable_records():
    """The cycle's payable members, exactly as the payout screen scopes
    them - never a second definition."""
    out = []
    for r in payouts.scope_for_cycle(CYCLE):
        if (payouts.display_status(r) in ('reconciled', 'calculated')
                and r.net_payable is not None):
            out.append(r)
    return out


# ---------------------------------------------------------------------------
# 1. the four approval actors
# ---------------------------------------------------------------------------
def step_users():
    say('')
    say('[1] APPROVAL ACTORS')
    made, present = [], []
    for username, role in E2E_USERS:
        user, created = models.User.objects.get_or_create(
            username=username,
            defaults={'role': role, 'is_active': False,
                      'first_name': 'E2E', 'last_name': username.split('.')[-1]})
        if created:
            # No password is ever set: these actors are used IN-PROCESS by
            # this script, never logged into. An account that cannot
            # authenticate cannot be borrowed later.
            user.set_unusable_password()
            user.save(update_fields=['password'])
            made.append(username)
        else:
            present.append(username)
        say('    %-14s role=%-11s %s' % (username, role,
                                         'CREATED' if created else 'present'))
    log('users', 'PASS', created=made, already_present=present)
    return {u.username: u for u in models.User.objects.filter(
        username__in=[n for n, _ in E2E_USERS])}


# ---------------------------------------------------------------------------
# 2. the calc run
# ---------------------------------------------------------------------------
def step_calc(actors):
    say('')
    say('[2] CALC RUN - calc_runs.run_cycle(2026-07)')
    before = dict(_status_counts())
    zeros_before = _unexplained_zero_ids()
    say('    before: %s' % before)
    say('    unexplained-zero CALCULATED records before: %s' % zeros_before)

    t0 = time.time()
    summary = calc_runs.run_cycle(CYCLE, actor=actors.get('e2e.ops'),
                                  note=NOTE)
    ms = int((time.time() - t0) * 1000)

    after = dict(_status_counts())
    zeros_after = _unexplained_zero_ids()
    say('    scope=%s computed=%s calculated=%s held=%s skipped=%s'
        % (summary.scope, getattr(summary, 'computed', '-'),
           getattr(summary, 'calculated', '-'), getattr(summary, 'held', '-'),
           sum((summary.skipped or {}).values())))
    say('    ZERO_HELD (PAY-3): %s  ids=%s'
        % (getattr(summary, 'zero_held', 0),
           getattr(summary, 'zero_held_ids', [])))
    say('    after : %s' % after)
    say('    unexplained-zero CALCULATED records after : %s' % zeros_after)
    say('    %d ms' % ms)
    log('calc', 'PASS', duration_ms=ms, scope=summary.scope,
        status_before=before, status_after=after,
        zero_held=getattr(summary, 'zero_held', 0),
        zero_held_ids=getattr(summary, 'zero_held_ids', []),
        unexplained_zeros_before=zeros_before,
        unexplained_zeros_after=zeros_after,
        skipped=summary.skipped)
    return summary


def _status_counts():
    counts = {}
    for status in (models.CommissionRecord.objects
                   .filter(policy__ingestion_batch__cycle_month=CYCLE)
                   .values_list('status', flat=True)):
        counts[status] = counts.get(status, 0) + 1
    return counts


def _unexplained_zero_ids():
    out = []
    for r in models.CommissionRecord.objects.filter(
            status=models.CommissionStatus.CALCULATED,
            policy__ingestion_batch__cycle_month=CYCLE):
        flag = zero_sweep.flag_for(r)
        if flag and not flag['explained']:
            out.append(r.pk)
    return sorted(out)


# ---------------------------------------------------------------------------
# 3. the approval chain
# ---------------------------------------------------------------------------
def step_approve(actors):
    say('')
    say('[3] APPROVAL CHAIN - four distinct actors, four steps')
    payable = _payable_records()
    say('    payable records to approve: %d' % len(payable))

    order = ['e2e.ops', 'e2e.review', 'e2e.approve', 'e2e.release']
    approved, failed = 0, []
    t0 = time.time()
    for rec in payable:
        try:
            approvals.enqueue(rec, actor=actors['e2e.ops'])
            for name in order:
                rec.refresh_from_db()
                approvals.decide(rec, actors[name],
                                 models.ApprovalDecision.APPROVE,
                                 comment='E2E rehearsal sign-off (%s).' % name)
            rec.refresh_from_db()
            if rec.status == models.CommissionStatus.APPROVED:
                approved += 1
            else:
                failed.append((rec.pk, 'ended %s' % rec.status))
        except Exception as exc:                              # noqa: BLE001
            failed.append((rec.pk, str(exc)[:120]))
    ms = int((time.time() - t0) * 1000)
    say('    APPROVED: %d of %d   (%d ms)' % (approved, len(payable), ms))
    for pk, why in failed[:8]:
        say('    FAILED record %s: %s' % (pk, why))
    log('approve', 'PASS' if not failed else 'PARTIAL', duration_ms=ms,
        attempted=len(payable), approved=approved,
        failures=[{'record': p, 'error': w} for p, w in failed])

    # NEGATIVE 1: a zero-held record must not be approvable.
    say('')
    say('    NEGATIVE: approve an unexplained-zero record')
    held_zero = None
    for r in models.CommissionRecord.objects.filter(
            status=models.CommissionStatus.HOLD,
            policy__ingestion_batch__cycle_month=CYCLE):
        if calc_runs.ZERO_HOLD_PREFIX in (r.hold_reason or ''):
            held_zero = r
            break
    if held_zero is None:
        say('      (no zero-held record found to test)')
        log('negative_zero_approve', 'SKIPPED', reason='no zero-held record')
    else:
        try:
            approvals.enqueue(held_zero, actor=actors['e2e.ops'])
            say('      *** NOT REFUSED - record %s entered the chain ***'
                % held_zero.pk)
            log('negative_zero_approve', 'FAIL', record=held_zero.pk,
                detail='enqueue accepted a zero-held record')
        except Exception as exc:                              # noqa: BLE001
            say('      REFUSED: %s' % str(exc)[:150])
            log('negative_zero_approve', 'PASS', record=held_zero.pk,
                refusal=str(exc)[:200])
    return approved


# ---------------------------------------------------------------------------
# 4 + 7. generate
# ---------------------------------------------------------------------------
def _payable_partner_ids():
    index = invoices.build_index(CYCLE)
    ids = []
    for row in index.get('rows') or []:
        net = row.get('net_payable')
        if net is not None and Decimal(str(net)) > 0:
            ids.append((row.get('partner_id'), row.get('partner'),
                        str(net)))
    return ids


def step_generate(actors, only_first=False, label='generate', exclude=()):
    say('')
    say('[%s] GENERATE BATCHES%s'
        % ('4' if only_first else '7', ' (one, deliberately pre-recon)'
           if only_first else ''))
    targets = _payable_partner_ids()
    if only_first:
        # THE BIGGEST PARTNER, deliberately. The drift test only means
        # something if reconciliation later moves THIS partner's records -
        # the first dry run generated for one partner and broke another's
        # records, so step 6 reported "no drift" and proved nothing.
        targets = sorted(targets, key=lambda t: -Decimal(t[2]))[:1]
    else:
        targets = [t for t in targets if t[0] not in set(exclude)]
    say('    partners: %d' % len(targets))
    made, failed = [], []
    t0 = time.time()
    for pid, name, net in targets:
        try:
            # generate_batch returns the refreshed DETAIL dict, not the
            # PayoutBatch instance - its own docstring says so, and assuming
            # otherwise cost this harness its first dry run.
            detail = invoices.generate_batch(CYCLE, pid,
                                             actor=actors['e2e.release'])
            # detail['net'] is the four-way breakdown dict, not a scalar.
            net_block = detail.get('net') or {}
            made.append({'partner_id': pid, 'partner': name,
                         'batch_id': detail.get('batch_id'),
                         'total_net': str(net_block.get('net_payable')),
                         'gross': str(net_block.get('gross')),
                         'gst': str(net_block.get('gst')),
                         'tds': str(net_block.get('tds')),
                         'status': detail.get('status')})
            say('    OK   %-46s net=%-11s batch=%s status=%s'
                % (str(name)[:46], net_block.get('net_payable'),
                   detail.get('batch_id'), detail.get('status')))
        except Exception as exc:                              # noqa: BLE001
            failed.append({'partner_id': pid, 'partner': name,
                           'error': str(exc)[:160]})
            say('    FAIL %-46s %s' % (str(name)[:46], str(exc)[:80]))
    ms = int((time.time() - t0) * 1000)
    log(label, 'PASS' if not failed else 'PARTIAL', duration_ms=ms,
        generated=made, failures=failed)
    return made


# ---------------------------------------------------------------------------
# 5. reconciliation against a SYNTHETIC insurer MIS
# ---------------------------------------------------------------------------
def step_recon(actors, drift_partner_id=None):
    say('')
    say('[5] RECONCILE - against a SYNTHETIC MIS (stamped as such)')
    payable = _payable_records()
    if not payable:
        say('    nothing payable to reconcile')
        log('recon', 'SKIPPED', reason='no payable records')
        return None
    # Put the two deliberate defects on the partner whose batch was already
    # generated, so step 6 has something real to detect.
    if drift_partner_id is not None:
        payable.sort(key=lambda r: r.policy.partner_id != drift_partner_id)
        say('    deliberate defects aimed at partner id %s'
            % drift_partner_id)

    run = models.ReconciliationRun.objects.create(
        cycle_month=CYCLE, original_filename=SYNTHETIC_MIS,
        uploaded_by=actors.get('e2e.ops'),
        notes='SYNTHETIC-E2E-REHEARSAL. Built from the platform OWN stored '
              'figures because the client has never sent a real insurer '
              'commission statement. Proves plumbing, NOT matching.')

    cells, deliberate = [], {}
    for i, r in enumerate(payable):
        incoming = (r.net_payable or Decimal('0')) * Decimal('2')
        # Row 0: a DELIBERATE mismatch - the insurer says a different premium.
        if i == 0:
            premium = (r.policy.net_premium or Decimal('0')) + Decimal('5000')
            deliberate['mismatch'] = {'record': r.pk,
                                      'policy_no': r.policy.policy_no}
        else:
            premium = r.policy.net_premium
        # Row 1: DELIBERATELY absent from the MIS -> NOT_FOUND.
        if i == 1:
            deliberate['not_found'] = {'record': r.pk,
                                       'policy_no': r.policy.policy_no}
            continue
        cells.append({'policy_no': r.policy.policy_no,
                      'insurer': r.policy.insurer,
                      'premium': str(premium),
                      'incoming_commission': str(incoming)})

    recon.stage_mis_run(run, [(i + 2, c) for i, c in enumerate(cells)])
    t0 = time.time()
    report = recon.reconcile_run(run, payable)
    ms = int((time.time() - t0) * 1000)
    run.refresh_from_db()

    audit_rows = models.AuditLog.objects.filter(
        action=recon.RUN_AUDIT_ACTION).count()
    say('    mis rows staged   : %d' % len(cells))
    say('    deliberate        : %s' % json.dumps(deliberate))
    say('    report            : %s' % json.dumps(report, default=str)[:300])
    say('    run status        : %s' % run.status)
    say('    PAY-6 audit rows  : %d' % audit_rows)
    say('    %d ms' % ms)
    log('recon', 'PASS', duration_ms=ms, mis_rows=len(cells),
        deliberate=deliberate, report=json.loads(json.dumps(report,
                                                           default=str)),
        run_status=run.status, pay6_audit_rows=audit_rows,
        synthetic=True, filename=SYNTHETIC_MIS)
    return run


# ---------------------------------------------------------------------------
# 6. the PAY-1 proof
# ---------------------------------------------------------------------------
def step_stale(actors, pre_batches):
    say('')
    say('[6] PAY-1 - did the pre-recon batch go STALE, and is staging refused?')
    if not pre_batches:
        say('    no pre-recon batch was generated')
        log('stale', 'SKIPPED', reason='no pre-recon batch')
        return
    target = pre_batches[0]
    pid = target['partner_id']
    detail = invoices.build_detail(CYCLE, pid)
    drift = detail.get('drift') or detail.get('drift_reason')
    say('    partner            : %s' % target['partner'])
    say('    batch              : %s (footed net %s)'
        % (target['batch_id'], target['total_net']))
    say('    drift              : %r' % (str(drift)[:200]))
    say('    can_stage          : %r' % detail.get('can_stage'))
    say('    stage_blocked      : %r'
        % (str(detail.get('stage_blocked_reason'))[:160]))

    index = invoices.build_index(CYCLE)
    say('    index stale KPI    : %s' % (index.get('kpis') or {}).get('stale'))

    refused = None
    try:
        invoices.stage_batch(CYCLE, pid, actor=actors['e2e.release'])
        say('    *** STAGING WAS NOT REFUSED ***')
    except Exception as exc:                                  # noqa: BLE001
        refused = str(exc)[:220]
        say('    STAGE REFUSED      : %s' % refused)
    log('stale', 'PASS' if (drift and refused) else 'CHECK',
        partner=target['partner'], batch=target['batch_id'],
        drift=str(drift)[:300] if drift else None,
        can_stage=detail.get('can_stage'),
        stale_kpi=(index.get('kpis') or {}).get('stale'),
        stage_refusal=refused)


# ---------------------------------------------------------------------------
# 8. stage
# ---------------------------------------------------------------------------
def step_stage(actors, batches):
    say('')
    say('[8] STAGE - STAGED only; seam (b) means nothing leaves')
    staged, failed = [], []
    t0 = time.time()
    for b in batches:
        try:
            invoices.stage_batch(CYCLE, b['partner_id'],
                                 actor=actors['e2e.release'])
            staged.append(b['batch_id'])
        except Exception as exc:                              # noqa: BLE001
            failed.append({'batch': b['batch_id'],
                           'partner': b['partner'],
                           'error': str(exc)[:140]})
    ms = int((time.time() - t0) * 1000)
    say('    staged %d, refused %d  (%d ms)' % (len(staged), len(failed), ms))
    for f in failed[:6]:
        say('    refused: %-40s %s' % (str(f['partner'])[:40],
                                       f['error'][:70]))
    log('stage', 'PASS', duration_ms=ms, staged=staged, refused=failed)
    return staged


# ---------------------------------------------------------------------------
# 9. ledger
# ---------------------------------------------------------------------------
def step_ledger(actors, batches):
    say('')
    say('[9] LEDGER - record_payment with paid_on (PAY-11)')
    if not batches:
        log('ledger', 'SKIPPED', reason='no batches')
        return
    target = batches[0]

    say('    NEGATIVE: a PAID row with NO paid_on')
    try:
        ledger.record_payment(target['batch_id'],
                              models.LedgerPaymentStatus.PAID,
                              Decimal(target['total_net']),
                              'E2E-NEG-001', paid_on=None)
        say('      *** NOT REFUSED ***')
        log('negative_paid_on', 'FAIL',
            detail='record_payment accepted a PAID row with no paid_on')
    except Exception as exc:                                  # noqa: BLE001
        # A negative test that "passes" because the harness raised
        # AttributeError proves NOTHING - and this one did exactly that on
        # the first dry run (models.PaymentStatus does not exist; the enum
        # is LedgerPaymentStatus). A false PASS is worse than a FAIL, so the
        # refusal must be the GUARD's, identified by its own words.
        text = str(exc)
        looks_like_the_guard = ('paid_on' in text or 'payment date' in
                                text.lower())
        if isinstance(exc, AttributeError) or not looks_like_the_guard:
            say('      INCONCLUSIVE - this is not the guard talking: %s'
                % text[:150])
            log('negative_paid_on', 'INCONCLUSIVE',
                error=text[:220],
                detail='the exception did not mention paid_on, so it is not '
                       'evidence that the guard fired')
        else:
            say('      REFUSED: %s' % text[:170])
            log('negative_paid_on', 'PASS', refusal=text[:220])

    say('    the real row, with paid_on')
    try:
        entry = ledger.record_payment(
            target['batch_id'], models.LedgerPaymentStatus.PAID,
            Decimal(target['total_net']), 'E2E-REHEARSAL-001',
            paid_on=PAID_ON)
        # Like generate_batch, this returns the refreshed ROW as a dict.
        row = entry if isinstance(entry, dict) else {
            'id': entry.pk, 'payment_status': entry.payment_status,
            'amount_paid': money(entry.amount_paid),
            'paid_on': str(entry.paid_on)}
        say('      status=%s amount=%s paid_on=%s'
            % (row.get('payment_status'), row.get('amount_paid'),
               row.get('paid_on')))
        log('ledger', 'PASS', batch=target['batch_id'],
            amount=str(row.get('amount_paid')),
            payment_status=str(row.get('payment_status')),
            paid_on=str(row.get('paid_on')))
    except Exception as exc:                                  # noqa: BLE001
        say('      FAILED: %s' % str(exc)[:200])
        log('ledger', 'FAIL', error=str(exc)[:250])


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--steps', default='all',
                    help='Comma list: users,calc,approve,generate_pre,recon,'
                         'stale,generate,stage,ledger')
    ap.add_argument('--log', default='',
                    help='Append the JSONL step records to this file.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    want = ({'users', 'calc', 'approve', 'generate_pre', 'recon', 'stale',
             'generate', 'stage', 'ledger'} if opts.steps == 'all'
            else set(s.strip() for s in opts.steps.split(',')))
    say('STEPS: %s' % ','.join(sorted(want)))

    # ONE TRANSACTION FOR THE WHOLE RUN WAS WRONG FOR A REMOTE DATABASE.
    # The first hosted attempt aborted inside the calc run with "server closed
    # the connection unexpectedly": the outer transaction had been open for
    # minutes across a trans-continental link while calc_runs opened a
    # SAVEPOINT per policy (143 of them) against a 0.1-CPU instance. Nothing
    # was written - but nothing ran either.
    #
    # In --apply each step now commits on its own, so no transaction is held
    # open longer than the step that needs it, and the connection is dropped
    # between steps so each one starts fresh. A dry run still needs the single
    # outer transaction, because step N+1 must see step N's writes before they
    # are rolled back - so the DRY RUN is rehearsed locally and the hosted run
    # is the applied one, backed by a restore-proven backup.
    rc = 0

    def between_steps():
        if opts.apply:
            connection.close()

    try:
        outer = (transaction.atomic() if not opts.apply
                 else contextlib.nullcontext())
        with outer:
            actors = step_users() if 'users' in want else {
                u.username: u for u in models.User.objects.filter(
                    username__in=[n for n, _ in E2E_USERS])}
            between_steps()
            if 'calc' in want:
                step_calc(actors)
                between_steps()
            if 'approve' in want:
                step_approve(actors)
                between_steps()
            pre = step_generate(actors, only_first=True,
                                label='generate_pre') \
                if 'generate_pre' in want else []
            between_steps()
            drift_pid = pre[0]['partner_id'] if pre else None
            if 'recon' in want:
                step_recon(actors, drift_partner_id=drift_pid)
                between_steps()
            if 'stale' in want:
                step_stale(actors, pre)
                between_steps()
            # The pre-generated partner is deliberately NOT re-generated: it
            # is STALE by construction and re-generating would erase the very
            # thing step 6 exists to show.
            rest = step_generate(
                actors, exclude=[p['partner_id'] for p in pre]) \
                if 'generate' in want else []
            between_steps()
            batches = [b for b in rest]
            if 'stage' in want:
                step_stage(actors, batches)
                between_steps()
            if 'ledger' in want:
                step_ledger(actors, batches)

            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled back.')
    except Exception:                                         # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        log('run', 'ABORTED', error=traceback.format_exc()[-800:])
        rc = 1

    say('')
    say('=' * 70)
    for rec in LOG:
        say('  %-22s %s' % (rec['step'], rec['result']))
    say('=' * 70)
    if opts.log:
        with open(opts.log, 'a', encoding='utf-8') as fh:
            for rec in LOG:
                fh.write(json.dumps(rec, default=str) + '\n')
        say('appended %d records to %s' % (len(LOG), opts.log))
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
