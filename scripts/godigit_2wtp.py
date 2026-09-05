r"""GODIGIT-2WTP-1 - the six Go Digit two-wheeler TP policies, re-priced.

SEAM (a) + (c). Writes NOTHING without --apply; a dry run rolls the whole
transaction back and still shows you the full before/after.

WHAT CHANGED, AND WHY THIS ACT IS ONLY A RE-CALCULATION. No data is written
by this act beyond the recompute itself: the change is CODE, shipped in
`motor_vehicle_rows.vehicle_row_candidates` + `rate_resolver`. Go Digit's
book carries TWO two-wheeler TP-only rows and nothing on the policy picks
one, so the resolver used to refuse outright and every such policy HELD.
The set of rows is KNOWN and CLOSED, so it is now handed over as a CANDIDATE
SET and the s101 machinery prices it ONLY if every reading resolves to the
same rate and basis - holding, naming each reading, when they differ.
Reasoning and the measured adjacency table: `docs/FIX_DOSSIER.md`, entry
2026-09-05 (s107 follow-on 31).

WHY IT PAYS RATHER THAN HOLDS, STATED PLAINLY. On the 85% book both rows
read 27.0000 NET, so the choice nobody can make does not change the figure.
On the 70% book they read 22 and 23 - those DISAGREE and still hold. So does
the 85% book's CAT_B pair (2 against the MOTOR-ZERO-1 cached 0), which means
this change cannot turn that zero into an agreed payout.

PREDICTED - MEASURED 2026-09-05 on a throwaway copy of the local database,
and the act rolls back if reality differs: EXACTLY 6 records move, every one
HOLD -> CALCULATED at 27.0000, nothing moves to HOLD, and the cycle's
payable net rises by Rs 2,985.49. All six are XLNC, slab TYPE_2, Go Digit
CAT_A.

THIS ACT REQUIRES THE CODE TO BE DEPLOYED FIRST. It refuses on a build whose
resolver still treats the split as underivable, so it can never run ahead of
its own deploy.

USAGE:
    .venv\Scripts\python scripts\godigit_2wtp.py --actor admin          # dry run
    .venv\Scripts\python scripts\godigit_2wtp.py --actor admin --apply  # local
    .\scripts\hosted_apply.ps1 -Act godigit_2wtp.py                      # hosted
    .venv\Scripts\python scripts\godigit_2wtp.py --sandbox <copy.sqlite3> \
        --actor admin --apply

AFTER AN APPLY: the re-priced records stale their reconciliation verdicts,
so re-run reconciliation. On HOSTED the act is not finished until you also
run an export + scripts/db_backup.py (the 3-day recovery window rule).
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
    path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'godigit-2wtp-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import (approvals, calc_runs, db_target,          # noqa: E402
                  models, motor_vehicle_rows)

CYCLE = date(2026, 7, 1)
MOTOR = models.ProductLine.MOTOR
GO_DIGIT = motor_vehicle_rows.GO_DIGIT

# MEASURED, not predicted from the book: policy_no -> (rate, net payable).
# Every one is HOLD -> CALCULATED; nothing else in the cycle moves.
EXPECTED = {
    'D268661417': (Decimal('27.0000'), Decimal('269.14')),
    'D275671861': (Decimal('27.0000'), Decimal('994.28')),
    'D279330423': (Decimal('27.0000'), Decimal('269.14')),
    'D279822947': (Decimal('27.0000'), Decimal('189.51')),
    'D281820123': (Decimal('27.0000'), Decimal('994.28')),
    'D282386677': (Decimal('27.0000'), Decimal('269.14')),
}
EXPECTED_DELTA = Decimal('2985.49')
MOVED = {'n': None}


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
    rows = {}
    for pk, no, status, net, rate, hold, insurer in (
            models.CommissionRecord.objects
            .filter(policy__ingestion_batch__cycle_month=CYCLE)
            .values_list('policy_id', 'policy__policy_no', 'status',
                         'net_payable', 'rate_used', 'hold_reason',
                         'policy__insurer')):
        rows[pk] = {'no': no, 'status': status, 'net': net, 'rate': rate,
                    'hold': hold or '', 'insurer': insurer}
    return rows


def payable(rows):
    return sum((r['net'] or Decimal('0')) for r in rows.values()
               if r['status'] == models.CommissionStatus.CALCULATED)


def pending_migrations():
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def preconditions():
    say('[0] PRECONDITIONS')
    # THE BUILD GATE: this act cannot run ahead of its own deploy.
    if not hasattr(motor_vehicle_rows, 'vehicle_row_candidates'):
        raise SystemExit(
            'REFUSING: this build has no vehicle_row_candidates - it '
            'predates GODIGIT-2WTP-1. Deploy first.')
    sample = models.Policy.objects.filter(
        ingestion_batch__cycle_month=CYCLE, product=MOTOR,
        insurer=GO_DIGIT).first()
    if sample is None:
        raise SystemExit('REFUSING: this database has no July Go Digit '
                         'motor policies - it is not the cycle this act '
                         'is for.')
    say('    build carries vehicle_row_candidates: OK')
    rows = motor_vehicle_rows.GO_DIGIT_2W_TP_ROWS
    say('    the declared candidate set: %s' % ', '.join(rows))

    # THE ROWS THEMSELVES, read off whatever grid this database carries -
    # never assumed from local. If a version prices the two rows
    # differently the act still runs; those records simply HOLD, and the
    # prediction below is what refuses a surprise.
    say('    the two rows on each ACTIVE motor version:')
    for version in (models.RateGridVersion.objects
                    .filter(product=MOTOR,
                            status=models.GridVersionStatus.ACTIVE)
                    .select_related('partner_slab')
                    .order_by('partner_slab__code')):
        seen = {}
        for cell in version.cells.filter(is_archived=False):
            key = cell.key or {}
            if key.get('vehicle_row') in rows:
                seen[(key.get('category'), key.get('vehicle_row'))] = (
                    '%s %s' % (cell.rate, cell.basis))
        for (category, row), value in sorted(seen.items()):
            say('        %-8s %-9s %-28s %s'
                % (version.partner_slab.code, category, row, value))
        if not seen:
            say('        %-8s (neither row on this version)'
                % version.partner_slab.code)


def act_run_and_diff(actor, before):
    say('')
    say('[1] RECOMPUTE calc_runs.run_cycle(%s)' % CYCLE)
    summary = calc_runs.run_cycle(
        CYCLE, actor=actor,
        note='GODIGIT-2WTP-1: the two-wheeler TP split priced as a '
             'candidate set (agreeing readings only).').as_dict()
    for k in ('scope', 'computed', 'calculated', 'held', 'to_hold',
              'to_calculated', 'unchanged', 'recon_stale', 'skipped_total'):
        say('    %-16s %s' % (k, summary.get(k)))
    after = snapshot()

    say('')
    say('[2] WHAT MOVED')
    moved = []
    for pk in sorted(set(before) | set(after)):
        x, y = before.get(pk), after.get(pk)
        if x is None or y is None or (
                x['status'], x['net'], x['rate'], x['hold']) != (
                y['status'], y['net'], y['rate'], y['hold']):
            moved.append(pk)
    for pk in moved:
        x, y = before.get(pk, {}), after.get(pk, {})
        row = y or x
        say('    %-16s %-34s %s/%s/%s -> %s/%s/%s'
            % (row.get('no', '?')[:16], (row.get('insurer') or '')[:34],
               x.get('status'), x.get('rate'), money(x.get('net')),
               y.get('status'), y.get('rate'), money(y.get('net'))))
    if not moved:
        say('    (nothing)')
    MOVED['n'] = len(moved)

    say('')
    say('[3] AGAINST THE PREDICTION')
    rc = 0
    after_by_no = {r['no']: r for r in after.values()}
    before_by_no = {r['no']: r for r in before.values()}
    for no in sorted(EXPECTED):
        rate, net = EXPECTED[no]
        y = after_by_no.get(no)
        if y is None:
            say('    %-16s MISSING from the July cycle ***' % no)
            rc = 1
            continue
        was = before_by_no.get(no, {})
        ok = (y['status'] == models.CommissionStatus.CALCULATED
              and y['rate'] == rate and y['net'] == net
              and was.get('status') == models.CommissionStatus.HOLD)
        say('    %-16s %s %s/%s  expected HOLD -> CALCULATED %s/%s  %s'
            % (no, was.get('status'), y['rate'], money(y['net']), rate,
               money(net), 'OK' if ok else '*** DIFFERS ***'))
        if not ok:
            rc = 1
    moved_nos = {(after.get(pk) or before.get(pk))['no'] for pk in moved}
    unexpected = sorted(moved_nos - set(EXPECTED))
    if unexpected:
        say('    *** UNEXPECTED movers - this act may only release the '
            'two-wheeler TP split: %s ***' % unexpected)
        rc = 1
    to_hold = sorted(after[pk]['no'] for pk in moved
                     if pk in after
                     and after[pk]['status'] == models.CommissionStatus.HOLD)
    if to_hold:
        say('    *** MOVED TO HOLD - releasing a set must never hold '
            'something else: %s ***' % to_hold)
        rc = 1

    say('')
    delta = payable(after) - payable(before)
    say('    CALCULATED %d -> %d; HOLD %d -> %d'
        % (sum(1 for r in before.values()
               if r['status'] == models.CommissionStatus.CALCULATED),
           sum(1 for r in after.values()
               if r['status'] == models.CommissionStatus.CALCULATED),
           sum(1 for r in before.values()
               if r['status'] == models.CommissionStatus.HOLD),
           sum(1 for r in after.values()
               if r['status'] == models.CommissionStatus.HOLD)))
    say('    payable net: %s -> %s (delta %s, expected %s)  %s'
        % (money(payable(before)), money(payable(after)), money(delta),
           money(EXPECTED_DELTA),
           'OK' if delta == EXPECTED_DELTA else '*** DIFFERS ***'))
    if delta != EXPECTED_DELTA:
        rc = 1
    stale = summary.get('recon_stale') or 0
    if stale:
        say('')
        say('    NOTE: %d reconciliation verdict(s) are now STALE (their '
            'records were re-priced). Re-run reconciliation after this '
            'act.' % stale)
    return rc


def main():
    ap = argparse.ArgumentParser(description='GODIGIT-2WTP-1: the '
                                             'two-wheeler TP split.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit rows - MUST exist '
                         'in the target database.')
    ap.add_argument('--sandbox', default='',
                    help='Path to a THROWAWAY sqlite copy to rehearse on.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    if opts.sandbox:
        say('SANDBOX: %s' % opts.sandbox)
    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        say('REFUSING: no user %r in this database. Pass --actor with one '
            'of: %s' % (opts.actor, ', '.join(sorted(
                models.User.objects.values_list('username', flat=True)))))
        return 2
    if not approvals.can_act(getattr(actor, 'role', None),
                             models.APPROVAL_CHAIN[0]):
        say('REFUSING: %s has role %r, which may not write July data '
            '(ADMIN or OPERATIONS).' % (actor.username,
                                        getattr(actor, 'role', None)))
        return 2
    say('ACTOR: %s (%s)' % (actor.username, actor.role))
    pending = pending_migrations()
    if pending:
        say('REFUSING: pending migration(s) %s - migrate first.'
            % ', '.join(pending))
        return 2
    say('MIGRATIONS: none pending')

    before = snapshot()
    say('records in the July cycle: %d (payable %s)'
        % (len(before), money(payable(before))))
    say('')
    rc = 0
    try:
        with transaction.atomic():
            preconditions()
            rc = act_run_and_diff(actor, before)
            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept.')
            elif rc != 0:
                transaction.set_rollback(True)
                say('')
                say('*** THE RUN DID NOT MATCH THE PREDICTION - rolled '
                    'back, nothing kept. Investigate before applying. ***')
    except SystemExit:
        raise
    except Exception:                                      # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0 and MOVED['n'] == 0:
        say('')
        say('ALREADY IN PLACE - nothing moved (this re-run added one '
            'calc-run audit row and nothing else).')
    elif opts.apply and rc == 0:
        say('')
        say('APPLIED. Two things remain: re-run reconciliation, and on the '
            'HOSTED database an export + scripts/db_backup.py.')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
