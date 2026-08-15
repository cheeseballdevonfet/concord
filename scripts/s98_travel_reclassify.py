"""THE TRAVEL RECLASSIFICATION ACT - apply D-17 to the one policy it names.

SEAM (a) + (c). This script writes NOTHING without --apply; without it the
whole transaction rolls back and you still see the full before/after.

WHAT THIS IS. `scripts/sme_subline_apply.py` (2026-08-14) deliberately left
`B6366274` alone, in its own words: "D-17 says it is TRAVEL, not SME. Moving a
policy between product lines is a different act." This is that act.

THE ANSWER BEING APPLIED. Pooja, 2026-08-14 09:58, asked whether `B6366274`
(Care Health, `Type Of Policy` = 'Asia') is SME or travel, answered verbatim:
"It's Travel". Recorded as D-17 in docs/DECISIONS.md.

WHY THE POLICY ROW NEEDS TOUCHING AT ALL. The front door now carries the rule
(ingestion.TYPE_OF_POLICY_PRODUCT_OVERRIDES, s98) so the NEXT book classifies
this row correctly without anyone editing anything. That table cannot reach a
policy that was ingested before it existed, and re-ingesting the July book to
pick it up would rewrite 383 rows to fix one. So the rule lands at the front
door for the future, and this act corrects the single row already in the
database - each in its proper place.

WHAT IT DOES NOT DO. It maps no rate, blesses no formula and edits no grid.
The engine remains the only thing that computes a figure: after the
reclassification the sanctioned `calc_runs.run_cycle` recomputes, under every
existing guard (an APPROVED / batched / recon-verified record is skipped, as
always). Measured before writing this: the policy resolves 12.0000% on the
TRAVEL grid - the same cell its five June siblings priced on - and every other
July record is expected to come out byte-identical. The script PROVES that
rather than asserting it: it diffs every record in the cycle and fails if
anything but this one policy moves.

USAGE:
    .venv\\Scripts\\python scripts\\s98_travel_reclassify.py            # dry run
    .venv\\Scripts\\python scripts\\s98_travel_reclassify.py --apply

To target the hosted database, set DATABASE_URL first; the banner prints which
database it is about to touch, every time, before it does anything.
"""
import argparse
import os
import sys
import traceback
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'travel-reclassify-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import calc_runs, db_target, models              # noqa: E402

CYCLE = date(2026, 7, 1)
POLICY_NO = 'B6366274'
FROM_PRODUCT = models.ProductLine.SME
TO_PRODUCT = models.ProductLine.TRAVEL
EXPECT_TYPE = 'Asia'
NOTE = ('D-17: Pooja 2026-08-14 09:58, verbatim "It\'s Travel", answering '
        'whether B6366274 (Care Health, Type Of Policy "Asia") is SME or '
        'travel. The client book segments it "Sme"; the same insurer\'s same '
        'plan family arrived as TRAVEL in the June book.')


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
    """(status, net_payable, hold_reason) for every record in the cycle -
    the whole cycle, not just the policy being touched, so 'nothing else
    moved' is proven rather than hoped."""
    rows = {}
    qs = (models.CommissionRecord.objects
          .filter(policy__ingestion_batch__cycle_month=CYCLE)
          .values_list('policy__policy_no', 'status', 'net_payable',
                       'rate_used', 'hold_reason'))
    for policy_no, status, net, rate, hold in qs:
        rows[policy_no] = {'status': status, 'net': net, 'rate': rate,
                           'hold': (hold or '')[:90]}
    return rows


def find_policy():
    """The ONE policy D-17 names, or a refusal. Never a fuzzy match."""
    qs = list(models.Policy.objects.filter(
        ingestion_batch__cycle_month=CYCLE, policy_no=POLICY_NO))
    if len(qs) != 1:
        raise SystemExit(
            'REFUSING: expected exactly 1 policy %s in cycle %s, found %d.'
            % (POLICY_NO, CYCLE, len(qs)))
    policy = qs[0]
    attrs = policy.product_attributes or {}
    top = attrs.get('type_of_policy')
    if policy.product == TO_PRODUCT:
        raise SystemExit(
            'ALREADY APPLIED: %s is already %s. Nothing to do.'
            % (POLICY_NO, TO_PRODUCT))
    if policy.product != FROM_PRODUCT:
        raise SystemExit(
            'REFUSING: %s is product=%r, expected %r. The database is not in '
            'the state this act was written for.'
            % (POLICY_NO, policy.product, FROM_PRODUCT.value))
    if str(top).strip().lower() != EXPECT_TYPE.lower():
        raise SystemExit(
            'REFUSING: %s has Type Of Policy %r, expected %r. D-17 answers a '
            'question about the %r row.'
            % (POLICY_NO, top, EXPECT_TYPE, EXPECT_TYPE))
    return policy


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit rows.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))

    actor = models.User.objects.filter(username=opts.actor).first()
    say('ACTOR: %s' % (actor.username if actor else
                       '(none - %r not found)' % opts.actor))
    say('')

    policy = find_policy()
    say('THE POLICY D-17 NAMES')
    say('  policy_no      : %s' % policy.policy_no)
    say('  insurer        : %s' % policy.insurer)
    say('  partner        : %s' % getattr(policy.partner, 'name', None))
    say('  type_of_policy : %r' % (policy.product_attributes or {}).get(
        'type_of_policy'))
    say('  net_premium    : %s' % money(policy.net_premium))
    say('  product        : %s  ->  %s' % (policy.product, TO_PRODUCT.value))

    before = snapshot()
    b = before.get(POLICY_NO, {})
    say('')
    say('  record BEFORE  : status=%s rate=%s net=%s'
        % (b.get('status'), b.get('rate'), money(b.get('net'))))
    say('  hold BEFORE    : %s' % b.get('hold'))
    say('  records in cycle: %d' % len(before))

    rc = 0
    try:
        with transaction.atomic():
            say('')
            say('[1] RECLASSIFY THE POLICY')
            old = policy.product
            policy.product = TO_PRODUCT
            policy.save(update_fields=['product'])
            models.AuditLog.objects.create(
                actor=actor, action='POLICY_PRODUCT_RECLASSIFIED',
                entity_type='Policy', entity_id=str(policy.pk),
                before_values={'product': old},
                after_values={'product': policy.product, 'note': NOTE[:400]})
            say('    %s: %s -> %s  (audited)'
                % (policy.policy_no, old, policy.product))

            say('')
            say('[2] RECOMPUTE  calc_runs.run_cycle(%s)' % CYCLE)
            summary = calc_runs.run_cycle(
                CYCLE, actor=actor,
                note='D-17 travel reclassification of %s.' % POLICY_NO)
            d = summary.as_dict() if hasattr(summary, 'as_dict') else {}
            for k in sorted(d):
                if isinstance(d[k], (int, str)) and d[k]:
                    say('    %-24s %s' % (k, d[k]))

            after = snapshot()
            a = after.get(POLICY_NO, {})
            say('')
            say('  record AFTER   : status=%s rate=%s net=%s'
                % (a.get('status'), a.get('rate'), money(a.get('net'))))
            say('  hold AFTER     : %s' % (a.get('hold') or '(none)'))

            say('')
            say('[3] DID ANYTHING ELSE MOVE?')
            moved = []
            for pn in sorted(set(before) | set(after)):
                x, y = before.get(pn), after.get(pn)
                if x is None or y is None or (
                        x['status'], x['net'], x['rate']) != (
                        y['status'], y['net'], y['rate']):
                    moved.append(pn)
            for pn in moved:
                x, y = before.get(pn, {}), after.get(pn, {})
                say('    %-22s %s/%s  ->  %s/%s'
                    % (pn[:22], x.get('status'), money(x.get('net')),
                       y.get('status'), money(y.get('net'))))
            if moved == [POLICY_NO]:
                say('    exactly ONE record moved, and it is the one D-17 '
                    'names. Nothing else in the cycle changed.')
            elif not moved:
                say('    *** NOTHING MOVED - the reclassification did not '
                    'reach the engine. Investigate before applying. ***')
                rc = 1
            else:
                say('    *** UNEXPECTED: %d records moved. This act is '
                    'supposed to touch exactly one. ***' % len(moved))
                rc = 1

            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept.')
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
