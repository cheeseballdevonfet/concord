r"""RE-PRICE A CYCLE, BELTED BY FINANCE'S OWN SHEET.

WHY (s109 follow-on 10). Every re-price so far carried a hand-pinned
prediction per act. This is the general belt, and a stronger one: it runs
the ONLY production run site (calc_runs.run_cycle) over the cycle inside
one transaction, then compares what moved against the cycle's master
payout sheet (scripts/sheet_oracle.py) and REFUSES - rolls back, exits 1 -
when any of these happens:

  * a record that was priced stops being priced (priced -> HOLD);
  * a record that stays priced changes a money figure or its rate;
  * a record that starts being priced (HOLD -> priced, or a record the run
    creates for a newly loaded policy) DISAGREES with the sheet - a
    different rate, or a money figure more than 0.01 off (the sheet's own
    unrounded figure rounded ROUND_HALF_UP) - or the sheet carries no
    figure or rate for it at all;
  * a record that existed before the run is gone after it.

So nothing this act keeps can pay a figure finance's own sheet does not.
A hold that only changes its wording is reported, never refused.

Writes NOTHING without --apply (the dry run runs the real sweep and rolls
it back, so the counts you read are the counts the apply produces).

USAGE:
    .venv\Scripts\python scripts\reprice_against_sheet.py --cycle 2026-07
    .venv\Scripts\python scripts\reprice_against_sheet.py --cycle 2026-07 --sandbox <copy> --apply --actor admin
    .venv\Scripts\python scripts\reprice_against_sheet.py --cycle 2026-07 --apply --actor tanish.ahire
    .\scripts\hosted_apply.ps1 -Act reprice_against_sheet.py -ActArgs '--cycle','2026-07','--actor','tanish.ahire'
"""
import argparse
import os
import sys
import traceback
from datetime import date
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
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
    os.environ['CONCORD_SECRET_KEY'] = 'reprice-sheet-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import calc_runs, db_target, models              # noqa: E402
from core.normalize import normalize_policy_no             # noqa: E402

import sheet_oracle                                        # noqa: E402

PRICED = set(models.MONEY_REQUIRED_STATUSES)
MONEY = ('rate_used', 'gross_referral', 'gst_amount', 'final_referral',
         'tds_pct', 'tds_amount', 'net_payable')


class _Rollback(Exception):
    pass


def say(msg=''):
    print(msg, flush=True)


def snapshot(cycle):
    out = {}
    for rec in (models.CommissionRecord.objects
                .filter(policy__ingestion_batch__cycle_month=cycle)
                .select_related('policy')):
        out[rec.pk] = {
            'key': normalize_policy_no(rec.policy.policy_no),
            'policy_no': rec.policy.policy_no, 'status': rec.status,
            'category': rec.hold_category or '',
            'reason': (rec.hold_reason or '')[:120],
            'money': tuple(getattr(rec, f) for f in MONEY),
            'net': rec.net_payable,
        }
    return out


def priced_net(snap):
    return sum((r['net'] or Decimal('0')) for r in snap.values()
               if r['status'] in PRICED and r['net'] is not None)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument('--cycle', required=True, help='YYYY-MM')
    ap.add_argument('--sheet', default=str(sheet_oracle.DEFAULT_SHEET))
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    ap.add_argument('--note', default='')
    opts = ap.parse_args()

    year, month = (int(p) for p in opts.cycle.split('-'))
    cycle = date(year, month, 1)
    db_target.print_banner(say)
    say('RE-PRICE %s BELTED BY %s: %s' % (
        opts.cycle, os.path.basename(opts.sheet),
        'APPLY - this WRITES' if opts.apply else 'DRY RUN - nothing is kept'))
    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            raise SystemExit('No user %r on this instance.' % opts.actor)
    if opts.apply and actor is None:
        raise SystemExit('REFUSED: --apply needs --actor.')
    sheet = {r['key']: r for r in sheet_oracle.read_sheet(opts.sheet)}
    say('sheet rows: %d' % len(sheet))

    before = snapshot(cycle)
    rc = 0
    try:
        with transaction.atomic():
            summary = calc_runs.run_cycle(
                cycle, actor=actor,
                note=opts.note or 'belted re-price (reprice_against_sheet)')
            say('run: %s' % {k: v for k, v in summary.as_dict().items()
                             if isinstance(v, int)})
            after = snapshot(cycle)
            newly, lost, moved, reworded = [], [], [], []
            gone = [b for pk, b in before.items() if pk not in after]
            # A record the run CREATED (a policy loaded since the last run)
            # is judged like HOLD -> priced when it prices: the sheet must
            # agree. One that holds is reported, never refused.
            born_holding = []
            for pk, a in after.items():
                if pk in before:
                    continue
                b = dict(a, status='(new)', category='', reason='')
                if a['status'] in PRICED:
                    newly.append((b, a))
                else:
                    born_holding.append(a)
            for pk, b in before.items():
                a = after.get(pk)
                if a is None:
                    continue
                if b['status'] in PRICED and a['status'] not in PRICED:
                    lost.append((b, a))
                elif b['status'] not in PRICED and a['status'] in PRICED:
                    newly.append((b, a))
                elif b['status'] in PRICED and b['money'] != a['money']:
                    moved.append((b, a))
                elif (b['status'] not in PRICED
                      and (b['category'], b['reason'])
                      != (a['category'], a['reason'])):
                    reworded.append((b, a))
            if gone:
                say('*** REFUSED: %d record(s) disappeared: %s' % (
                    len(gone), [b['policy_no'] for b in gone][:10]))
                rc = 1
            born = [pk for pk in after if pk not in before]
            if born:
                say('records %d -> %d: %d new (%d priced - judged in [C]; '
                    '%d holding)' % (len(before), len(after), len(born),
                                     len(born) - len(born_holding),
                                     len(born_holding)))
            for a in born_holding:
                say('    new, HOLD (reported, not refused) %s: [%s] %s' % (
                    a['policy_no'], a['category'], a['reason']))

            say('')
            say('[A] PRICED -> HOLD: %d' % len(lost))
            for b, a in lost:
                say('    *** REFUSED %s: %s [%s] %s' % (
                    a['policy_no'], a['status'], a['category'], a['reason']))
                rc = 1
            say('[B] PRICED, MONEY OR RATE CHANGED: %d' % len(moved))
            for b, a in moved:
                say('    *** REFUSED %s: %s -> %s' % (a['policy_no'],
                                                     b['money'], a['money']))
                rc = 1
            say('[C] HOLD -> PRICED: %d (each must agree with the sheet)'
                % len(newly))
            for b, a in newly:
                rec = models.CommissionRecord.objects.get(
                    policy__policy_no=a['policy_no'],
                    policy__ingestion_batch__cycle_month=cycle)
                row = sheet.get(a['key'])
                verdict, deltas = sheet_oracle.classify(row, rec)
                ok = verdict in (sheet_oracle.MATCH,
                                 sheet_oracle.RATE_ONLY_MATCH)
                say('    %-8s %-30s rate %s net %s  sheet: %s %s' % (
                    'ok' if ok else '*** REFUSED', a['policy_no'][:30],
                    rec.rate_used, rec.net_payable, verdict,
                    '; '.join('%s %s vs %s' % (k, x, y)
                              for k, (x, y) in deltas.items())))
                if not ok:
                    rc = 1
            say('[D] HOLD WORDING CHANGED (reported, not refused): %d'
                % len(reworded))
            for b, a in reworded:
                say('    %s: [%s] -> [%s] %s' % (a['policy_no'], b['category'],
                                                  a['category'], a['reason']))
            counts_b = {}
            counts_a = {}
            for r in before.values():
                counts_b[r['status']] = counts_b.get(r['status'], 0) + 1
            for r in after.values():
                counts_a[r['status']] = counts_a.get(r['status'], 0) + 1
            say('')
            say('status counts %s -> %s' % (counts_b, counts_a))
            say('priced net %s -> %s (moved %s)' % (
                priced_net(before), priced_net(after),
                priced_net(after) - priced_net(before)))

            if rc:
                transaction.set_rollback(True)
                say('')
                say('*** REFUSAL(S) - rolled back, nothing kept. ***')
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
    if opts.apply:
        say('')
        say('APPLIED.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
