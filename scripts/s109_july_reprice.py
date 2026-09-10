r"""s109 JULY RE-PRICE - the cycle run that realises the April grid (D-64)
and the pre-2026 config rows (D-68), with a PREDICTION BELT around it.

SEAM (a)+(c): calls the ONLY production run site (calc_runs.run_cycle)
over REAL July records - the same sweep `manage.py run_calc_cycle --cycle
2026-07-01 --apply` performs - wrapped so the act KNOWS what may change and
REFUSES (rolls back, exit non-zero) anything else. Writes NOTHING without
--apply: the dry run runs the real sweep inside one transaction and rolls
it back.

THE PREDICTION (rehearsed on a throwaway copy of local, s109; pinned
below): exactly TWO records change status - Param Investopedia's two
2026-04-23 TRAVEL policies, HOLD -> CALCULATED on the April TYPE_1 travel
cell (10% flat, NET basis) - at the rate and net in TARGETS; ONE record
changes its hold WORDING with no money: 7700057776 (2025-07-03, Rs 0.00
premium) moves from "No TDS % configured" to the next gate in order - the
SLAB-date hold (its partner holds no slab before 2026-07; D-43's pending
class) - now that TDS/GST rows exist before 2026; still Rs 0 (D-24); no other
record changes status, money or hold category; no record is created;
the cycle net moves by exactly the sum of the two targets.

--measure (dry run only) prints what the sweep did WITHOUT refusing on the
TARGETS' figures - used once, on the rehearsal copy, to pin them.

USAGE:
    .venv\Scripts\python scripts\s109_july_reprice.py                      # dry run
    .venv\Scripts\python scripts\s109_july_reprice.py --sandbox <copy> --measure
    .venv\Scripts\python scripts\s109_july_reprice.py --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s109_july_reprice.py -ActArgs '--actor','tanish.ahire'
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
    os.environ['CONCORD_SECRET_KEY'] = 's109-reprice-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import calc_runs, db_target, models              # noqa: E402

CYCLE = date(2026, 7, 1)
# policy_no -> (rate, net payable) - PINNED from the rehearsal (see the
# docstring); a different figure REFUSES.
TARGETS = {
    '7103081561': (Decimal('10.0000'), Decimal('577.64')),
    '7103081544': (Decimal('10.0000'), Decimal('577.64')),
}
# Records whose hold WORDING may change with no money and no status move.
REWORD_ALLOWED = {'7700057776'}
NOTE = ('s109 July re-price (2026-09-10): realises D-64 (the April grid) '
        'and D-68 (pre-2026 GST/TDS rows). Predicted and belted: two travel '
        'records price, one hold re-worded, nothing else.')
MONEY_FIELDS = tuple(f for f in calc_runs.MONEY_AUDIT_FIELDS
                     if f not in ('status', 'hold_reason'))
HOLD = models.CommissionStatus.HOLD
CALCULATED = models.CommissionStatus.CALCULATED


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
    out = {}
    for rec in (models.CommissionRecord.objects
                .filter(policy__ingestion_batch__cycle_month=CYCLE)
                .select_related('policy')):
        out[rec.pk] = {
            'policy_no': rec.policy.policy_no, 'status': rec.status,
            'category': rec.hold_category or '',
            'reason': rec.hold_reason or '',
            'money': {f: (None if getattr(rec, f) is None
                          else str(getattr(rec, f))) for f in MONEY_FIELDS},
            'net': rec.net_payable, 'rate': rec.rate_used,
        }
    return out


def payable_net(snap):
    return sum((r['net'] or Decimal('0')) for r in snap.values()
               if r['status'] == CALCULATED)


def check(before, after, measure):
    refusals = 0
    say('')
    say('[A] STATUS CHANGES (allowed: %s HOLD -> CALCULATED)'
        % ', '.join(sorted(TARGETS)))
    seen = {}
    for pk in sorted(set(before) & set(after)):
        b, a = before[pk], after[pk]
        if b['status'] != a['status']:
            say('    %-26s %s -> %s  rate=%s net=%s'
                % (a['policy_no'][:26], b['status'], a['status'],
                   a['rate'], money(a['net'])))
            if (a['policy_no'] in TARGETS and b['status'] == HOLD
                    and a['status'] == CALCULATED):
                seen[a['policy_no']] = a
            else:
                say('    *** REFUSED: not a predicted move.')
                refusals += 1
    for pn, (rate, net) in sorted(TARGETS.items()):
        got = seen.get(pn)
        if got is None:
            say('    *** REFUSED: %s did not move HOLD -> CALCULATED.' % pn)
            refusals += 1
        elif not measure and (got['rate'] != rate or got['net'] != net):
            say('    *** REFUSED: %s priced rate=%s net=%s, predicted %s / '
                '%s.' % (pn, got['rate'], money(got['net']), rate,
                         money(net)))
            refusals += 1
        elif got is not None:
            say('    %s rate %s / net %s: %s' % (
                pn, got['rate'], money(got['net']),
                'MEASURED' if measure else 'as predicted'))

    say('')
    say('[B] MONEY-FIELD CHANGES on any OTHER record (none allowed)')
    n = 0
    for pk in sorted(set(before) & set(after)):
        b, a = before[pk], after[pk]
        if a['policy_no'] in TARGETS:
            continue
        if b['money'] != a['money']:
            n += 1
            say('    *** %-26s %s -> %s' % (a['policy_no'][:26], b['money'],
                                            a['money']))
    if n:
        say('    *** REFUSED: %d record(s) changed a money field.' % n)
        refusals += 1
    else:
        say('    none')

    say('')
    say('[C] HOLD-CATEGORY / WORDING CHANGES (allowed: the targets going '
        'blank; %s re-worded with no money)' % ', '.join(sorted(
            REWORD_ALLOWED)))
    for pk in sorted(set(before) & set(after)):
        b, a = before[pk], after[pk]
        if b['category'] == a['category'] and b['reason'] == a['reason']:
            continue
        ok = ((a['policy_no'] in TARGETS and a['status'] == CALCULATED
               and a['category'] == '')
              or (a['policy_no'] in REWORD_ALLOWED and a['status'] == HOLD
                  and b['money'] == a['money']))
        say('    %-26s [%s] -> [%s]  %s' % (a['policy_no'][:26],
                                          b['category'] or '-',
                                          a['category'] or '-',
                                          'ok' if ok else '*** REFUSED'))
        if a['policy_no'] in REWORD_ALLOWED:
            say('        was: %s' % b['reason'][:120])
            say('        now: %s' % a['reason'][:120])
        if not ok:
            refusals += 1

    say('')
    say('[D] RECORD COUNT and CYCLE NET')
    created = set(after) - set(before)
    gone = set(before) - set(after)
    say('    records %d -> %d (created %d, gone %d)'
        % (len(before), len(after), len(created), len(gone)))
    if created or gone:
        say('    *** REFUSED: the record set changed.')
        refusals += 1
    nb, na = payable_net(before), payable_net(after)
    predicted = sum(net for _r, net in TARGETS.values())
    say('    payable net %s -> %s (delta %s, predicted +%s)'
        % (money(nb), money(na), money(na - nb), money(predicted)))
    if not measure and na - nb != predicted:
        say('    *** REFUSED: the cycle net did not move by the predicted '
            'amount.')
        refusals += 1
    return refusals


def main():
    ap = argparse.ArgumentParser(description='s109 July re-price.')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    ap.add_argument('--measure', action='store_true',
                    help='dry run only: print the figures without refusing '
                         'on them (to pin TARGETS from a rehearsal)')
    opts = ap.parse_args()
    if opts.measure and opts.apply:
        raise SystemExit('REFUSING: --measure is a dry-run tool.')

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply else
                      'DRY RUN (the sweep runs and is rolled back)'))
    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            say('REFUSING: no user %r.' % opts.actor)
            return 2
    if opts.apply and actor is None:
        say('REFUSING: --apply needs --actor.')
        return 2

    before = snapshot()
    say('July records before: %d (%d CALCULATED, %d HOLD), payable net %s'
        % (len(before),
           sum(1 for r in before.values() if r['status'] == CALCULATED),
           sum(1 for r in before.values() if r['status'] == HOLD),
           money(payable_net(before))))
    for pn in sorted(TARGETS):
        rows = [r for r in before.values() if r['policy_no'] == pn]
        if len(rows) != 1 or rows[0]['status'] != HOLD:
            say('REFUSING: %s is not exactly one HOLD record here (%s).'
                % (pn, [r['status'] for r in rows]))
            return 2

    rc = 0
    try:
        with transaction.atomic():
            summary = calc_runs.run_cycle(CYCLE, actor=actor,
                                          note=NOTE[:200])
            say('')
            say('RUN: cycle %s, %d policies in scope' % (summary.cycle,
                                                        summary.scope))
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
                say('  *** REFUSED: %d record(s) CREATED.' % summary.created)
                rc += 1
            rc += check(before, snapshot(), opts.measure)
            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - rolled back. Nothing above was '
                    'kept.')
            elif rc:
                transaction.set_rollback(True)
                say('')
                say('*** %d REFUSAL(S) - rolled back, nothing kept. ***'
                    % rc)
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
            'this act is not finished until scripts/db_backup.py runs.'
            % calc_runs.CALC_RUN_AUDIT_ACTION)
    return 1 if rc else 0


if __name__ == '__main__':
    raise SystemExit(main())
