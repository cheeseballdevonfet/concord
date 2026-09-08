r"""s108 JULY RE-PRICE - the cycle run that realises MMPL-1, with a
PREDICTION BELT around it.

SEAM (a)+(c): this calls the ONLY production run site
(`calc_runs.run_cycle`) over REAL July records. It is the same sweep
`manage.py run_calc_cycle --cycle 2026-07-01 --apply` performs - same
service, same guards, same audit row - wrapped so that the act KNOWS what
may change and REFUSES (rolls back) anything else. Writes NOTHING without
--apply: the dry run performs the real sweep inside one transaction and
rolls it back, so the counts you read are the counts the apply produces.

THE PREDICTION, and where it comes from. Rehearsed 2026-09-07 (s107
follow-on 55) on a throwaway copy of local after MMPL-1: 160 computed, 159
unchanged, EXACTLY ONE record moves - D260866247 HOLD -> CALCULATED at
rate 15.0000 on the OD basis, net payable Rs 749.95; cycle net payable
292,205.37 -> 292,955.32. Nine records change hold CATEGORY and every one
is explained: eight go VERSION -> SLAB (migration 0040's slab-miss
category, first re-run since it landed - each reads "partner N has
effective-dated slab assignments but NONE effective on-or-before <date>",
the D-43 pending class), and the ninth is D260866247 going VERSION ->
blank because it stops being a hold at all.

WHAT THE BELT REFUSES: any status change other than the target's; any
money-field change (calc_runs.MONEY_AUDIT_FIELDS minus status and the
hold-reason sentence) on any record other than the target; the target landing on any rate or net other than the predicted
pair; any hold-category move other than VERSION -> SLAB on a record that
stays HOLD; a created record; a cycle-net delta other than +749.95. On a
refusal the transaction is rolled back and the exit code is non-zero, so
hosted_apply.ps1 stops before its APPLY step.

WHAT IT REPORTS BUT DOES NOT REFUSE: a hold-REASON wording change on a
record whose status, money and category did not move (the sentence, not
the figure). They are printed in full so nothing moves unseen.

AFTER THE APPLY: if the run reports recomputed records that carried
UNMATCHED reconciliation items, reconciliation must be re-run
(`scripts/recon_cycle_run.py --rerun --apply --actor <you>`); the act says
so in its own output, exactly as run_calc_cycle does.

USAGE:
    .venv\Scripts\python scripts\s108_july_reprice.py                       # dry run
    .venv\Scripts\python scripts\s108_july_reprice.py --apply --actor admin
    .venv\Scripts\python scripts\s108_july_reprice.py --sandbox <copy.sqlite3> --actor admin --apply
    .\scripts\hosted_apply.ps1 -Act s108_july_reprice.py -ActArgs '--actor','tanish.ahire'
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
    os.environ['CONCORD_SECRET_KEY'] = 's108-reprice-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import calc_runs, db_target, models              # noqa: E402

CYCLE = date(2026, 7, 1)
TARGET_POLICY = 'D260866247'
TARGET_RATE = Decimal('15.0000')
TARGET_NET = Decimal('749.95')
EXPECTED_DELTA = Decimal('749.95')
ALLOWED_CATEGORY_MOVES = {('VERSION', 'SLAB')}
NOTE = ('s108 July re-price (2026-09-08): realises MMPL-1 (D-29 / R-8) - '
        'the slab assigned 2026-09-07 lets D260866247 price. Predicted and '
        'belted: one record moves, +Rs 749.95.')

# The audited money set MINUS the two non-money members (status and the
# hold-reason sentence), which checks [A], [C] and [D] judge on their own
# terms - a re-worded hold is not a moved rupee.
MONEY_FIELDS = tuple(f for f in calc_runs.MONEY_AUDIT_FIELDS
                     if f not in ('status', 'hold_reason'))

HOLD = models.CommissionStatus.HOLD
CALCULATED = models.CommissionStatus.CALCULATED


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
    """Every July record: status, category, reason and the audited money
    set - keyed by record pk."""
    out = {}
    qs = (models.CommissionRecord.objects
          .filter(policy__ingestion_batch__cycle_month=CYCLE)
          .select_related('policy'))
    for rec in qs:
        out[rec.pk] = {
            'policy_no': rec.policy.policy_no,
            'status': rec.status,
            'category': rec.hold_category or '',
            'reason': rec.hold_reason or '',
            'money': {f: (None if getattr(rec, f) is None
                          else str(getattr(rec, f))) for f in MONEY_FIELDS},
            'net': rec.net_payable,
            'rate': rec.rate_used,
        }
    return out


def payable_net(snap):
    return sum((r['net'] or Decimal('0')) for r in snap.values()
               if r['status'] == CALCULATED)


def check(before, after):
    """Returns the number of refusals. Prints everything that moved."""
    refusals = 0
    say('')
    say('[A] STATUS CHANGES (exactly one allowed: %s HOLD -> CALCULATED)'
        % TARGET_POLICY)
    status_moves = []
    for pk in sorted(set(before) & set(after)):
        b, a = before[pk], after[pk]
        if b['status'] != a['status']:
            status_moves.append((pk, b, a))
            say('    %-26s %s -> %s  rate=%s net=%s'
                % (a['policy_no'][:26], b['status'], a['status'],
                   a['rate'], money(a['net'])))
    target_moves = [m for m in status_moves
                    if m[2]['policy_no'] == TARGET_POLICY
                    and m[1]['status'] == HOLD
                    and m[2]['status'] == CALCULATED]
    others = [m for m in status_moves if m not in target_moves]
    if len(target_moves) != 1:
        say('    *** REFUSED: the target did not move HOLD -> CALCULATED '
            '(found %d such move(s)).' % len(target_moves))
        refusals += 1
    if others:
        say('    *** REFUSED: %d other record(s) changed status.'
            % len(others))
        refusals += 1
    if target_moves:
        t = target_moves[0][2]
        if t['rate'] != TARGET_RATE or t['net'] != TARGET_NET:
            say('    *** REFUSED: target priced at rate=%s net=%s, '
                'predicted rate=%s net=%s.'
                % (t['rate'], money(t['net']), TARGET_RATE,
                   money(TARGET_NET)))
            refusals += 1
        else:
            say('    target rate %s / net %s: as predicted'
                % (t['rate'], money(t['net'])))

    say('')
    say('[B] MONEY-FIELD CHANGES on any OTHER record (none allowed)')
    money_moves = 0
    for pk in sorted(set(before) & set(after)):
        b, a = before[pk], after[pk]
        if a['policy_no'] == TARGET_POLICY:
            continue
        if b['money'] != a['money']:
            money_moves += 1
            if money_moves <= 20:
                say('    *** %-26s %s -> %s' % (a['policy_no'][:26],
                                                b['money'], a['money']))
    if money_moves:
        say('    *** REFUSED: %d record(s) changed a money field.'
            % money_moves)
        refusals += 1
    else:
        say('    none')

    say('')
    say('[C] HOLD-CATEGORY CHANGES (allowed: VERSION -> SLAB on a record '
        'that stays HOLD; the target VERSION -> blank)')
    for pk in sorted(set(before) & set(after)):
        b, a = before[pk], after[pk]
        if b['category'] == a['category']:
            continue
        ok = ((b['category'], a['category']) in ALLOWED_CATEGORY_MOVES
              and a['status'] == HOLD) or (
            a['policy_no'] == TARGET_POLICY and a['category'] == ''
            and a['status'] == CALCULATED)
        say('    %-26s %-10s -> %-10s %s  %s'
            % (a['policy_no'][:26], b['category'] or '(blank)',
               a['category'] or '(blank)', 'ok' if ok else '*** REFUSED',
               a['reason'][:70]))
        if not ok:
            refusals += 1

    say('')
    say('[D] HOLD-REASON wording changes on records whose status, money and '
        'category did NOT move (reported, not refused)')
    n = 0
    for pk in sorted(set(before) & set(after)):
        b, a = before[pk], after[pk]
        if (b['status'], b['money'], b['category']) != (
                a['status'], a['money'], a['category']):
            continue
        if b['reason'] != a['reason']:
            n += 1
            say('    %-26s' % a['policy_no'][:26])
            say('        was: %s' % b['reason'][:150])
            say('        now: %s' % a['reason'][:150])
    if not n:
        say('    none')

    say('')
    say('[E] RECORD COUNT and CYCLE NET')
    created = sorted(set(after) - set(before))
    gone = sorted(set(before) - set(after))
    say('    records %d -> %d (created %d, gone %d)'
        % (len(before), len(after), len(created), len(gone)))
    if created or gone:
        say('    *** REFUSED: the record set changed.')
        refusals += 1
    nb, na = payable_net(before), payable_net(after)
    say('    payable net %s -> %s (delta %s, predicted +%s)'
        % (money(nb), money(na), money(na - nb), money(EXPECTED_DELTA)))
    if na - nb != EXPECTED_DELTA:
        say('    *** REFUSED: the cycle net did not move by the predicted '
            'amount.')
        refusals += 1
    return refusals


def main():
    ap = argparse.ArgumentParser(description='s108 July re-price.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it the sweep runs and rolls back.')
    ap.add_argument('--actor', default='',
                    help='Username on the run audit row (required with '
                         '--apply).')
    ap.add_argument('--sandbox', default='',
                    help='Path to a THROWAWAY sqlite copy to rehearse on.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (the sweep runs and is rolled back)'))
    if opts.sandbox:
        say('SANDBOX: %s' % opts.sandbox)
    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            say('REFUSING: no user %r in this database. Users: %s'
                % (opts.actor, ', '.join(sorted(
                    models.User.objects.values_list('username',
                                                    flat=True)))))
            return 2
    if opts.apply and actor is None:
        say('REFUSING: --apply needs --actor. A cycle run with no named '
            'actor is not an audit trail.')
        return 2
    say('ACTOR: %s' % (actor.username if actor else '(none - dry run)'))

    before = snapshot()
    say('July records before: %d (%d CALCULATED, %d HOLD), payable net %s'
        % (len(before),
           sum(1 for r in before.values() if r['status'] == CALCULATED),
           sum(1 for r in before.values() if r['status'] == HOLD),
           money(payable_net(before))))
    target = [r for r in before.values() if r['policy_no'] == TARGET_POLICY]
    if len(target) != 1 or target[0]['status'] != HOLD:
        say('REFUSING: %s is not exactly one HOLD record on this database '
            '(found %s). The prediction was made against that state.'
            % (TARGET_POLICY, [t['status'] for t in target]))
        return 2

    rc = 0
    try:
        with transaction.atomic():
            summary = calc_runs.run_cycle(CYCLE, actor=actor,
                                          note=NOTE[:200])
            say('')
            say('RUN: cycle %s, %d policies in scope'
                % (summary.cycle, summary.scope))
            say('  computed %d (%d calculated, %d on hold)'
                % (summary.computed, summary.calculated, summary.held))
            say('  new %d, newly held %d, newly calculated %d, unchanged %d'
                % (summary.created, summary.to_hold, summary.to_calculated,
                   summary.unchanged))
            for reason in calc_runs.SKIP_REASONS:
                count = summary.skipped.get(reason, 0)
                if count:
                    say('  PROTECTED  %-15s %d' % (reason, count))
            if summary.recon_stale:
                say('  %d recomputed record(s) had UNMATCHED reconciliation '
                    'items - RE-RUN RECONCILIATION for this cycle.'
                    % summary.recon_stale)
            if summary.created:
                say('  *** REFUSED: %d record(s) CREATED - this act '
                    're-prices, it never adds.' % summary.created)
                rc += 1
            rc += check(before, snapshot())
            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept.')
            elif rc:
                transaction.set_rollback(True)
                say('')
                say('*** %d REFUSAL(S) - rolled back, nothing kept. '
                    'Investigate before applying. ***' % rc)
    except SystemExit:
        raise
    except Exception:                                        # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0:
        say('')
        say('APPLIED. Run recorded (audited as %s). On the HOSTED database '
            'this act is not finished until you also run scripts/db_backup.py '
            '(the 3-day recovery window rule).' % calc_runs.CALC_RUN_AUDIT_ACTION)
    return 1 if rc else 0


if __name__ == '__main__':
    raise SystemExit(main())
