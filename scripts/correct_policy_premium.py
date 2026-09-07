r"""PREM-FIX-1 (s107 follow-on 46) - correct the PRICING BASE of one
consolidated policy: the premium the engine computes on, and the motor OD
amount. The route the platform did not have, named by the twin-premium
hold when the OTHER copy of a pair is the right one.

SEAM (c), and it touches a MONEY input. Writes NOTHING without --apply; a
dry run shows the policy, the record's state, the before and after, and
rolls back. The trail is two audited rows inside one transaction -
`policy_premium_corrected` (the change and its reason) and
`POLICY_ATTRIBUTE_CONFIRMED` (the stamp on the policy) - through
core.premium_corrections.correct_premium, the only writer of this change.

IT REFUSES, before writing anything: a negative or unchanged figure, an
unknown field, a blank reason - and any record the calculation run would
SKIP, because a corrected base would never reach its stored figures. That
refusal is the RUN's own predicate (calc_runs.classify), so it cannot
drift from it, and each state is told the truth: APPROVED and REJECTED are
terminal (no route exists - correct before sign-off); in the chain, SEND
BACK until it leaves at the first step (D-10); in a payout batch, nothing
unlinks a member today (backlog PAYOUT-UNLINK-1); a verified
reconciliation protects those figures for good.

WHAT IT DOES TO THE RECORD. A correction makes any computed figure on that
policy stale, so the record is put on HOLD naming the change - NULL money,
nothing payable - and the next calculation run for the cycle recomputes
it. The act never computes anything itself.

USAGE
    .venv\Scripts\python scripts\correct_policy_premium.py --policy-id 123 \
        --net-premium 12760.00 --reason "her 25-Aug file, row 812: the SIBL \
        copy carried the wrong premium" --actor admin           # dry run
    ... --apply                                                  # local
    ... --policy-no B4002618 --od-amount 8500.00 ...             # by number
    .\scripts\hosted_apply.ps1 -Act correct_policy_premium.py \
        -ActArgs '--policy-id','123','--net-premium','12760.00',\
                 '--reason','...','--actor','tanish.ahire'       # hosted

--policy-no is accepted only when it names exactly ONE policy, compared as
the platform compares numbers (case and spacing folded) - the June twins
share a number, so for them it refuses and prints the ids.

AFTER AN APPLY: re-run the calculation for the cycle. The record is HELD
on the corrected base until it does - it pays nothing meanwhile.
"""
import argparse
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

import django  # noqa: E402

django.setup()

from django.db import transaction  # noqa: E402

from core import (db_target, models, normalize,  # noqa: E402
                  premium_corrections, twin_premium_guard)


def say(text):
    print(text, flush=True)


def find_policy(policy_id, policy_no):
    if policy_id is not None:
        policy = models.Policy.objects.filter(pk=policy_id).first()
        if policy is None:
            raise SystemExit('REFUSING: no policy with id %s.' % policy_id)
        return policy
    wanted = normalize.normalize_policy_no(policy_no)
    # Pre-filtered on the stripped number so a real book is not loaded into
    # Python; the normalised compare then settles case and spacing.
    stripped = normalize.strip_text_marker(policy_no)
    matches = [p for p in models.Policy.objects.select_related('partner')
               .filter(policy_no__icontains=stripped).order_by('pk')
               if normalize.normalize_policy_no(p.policy_no) == wanted]
    if not matches:
        raise SystemExit(
            'REFUSING: no policy carries the number %r on this database '
            '(compared as the platform compares numbers: case and spacing '
            'folded, an Excel text marker stripped). Check the number, or '
            'pass --policy-id.' % policy_no)
    if len(matches) > 1:
        raise SystemExit(
            'REFUSING: policy number %r names %d policies - pass --policy-id: '
            '%s' % (policy_no, len(matches),
                    ', '.join('%d (%s, premium %s)' % (
                        p.pk, p.partner.name if p.partner else '?',
                        p.net_premium) for p in matches)))
    return matches[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument('--policy-id', type=int)
    which.add_argument('--policy-no')
    ap.add_argument('--net-premium')
    ap.add_argument('--od-amount')
    ap.add_argument('--reason', required=True,
                    help='what the client sent, what is right, who said so')
    ap.add_argument('--actor', required=True, help='username on the audit row')
    ap.add_argument('--apply', action='store_true',
                    help='write; default is a dry run')
    args = ap.parse_args()

    changes = {}
    if args.net_premium is not None:
        changes['net_premium'] = args.net_premium
    if args.od_amount is not None:
        changes['od_amount'] = args.od_amount
    if not changes:
        raise SystemExit('REFUSING: give --net-premium and/or --od-amount.')

    db_target.print_banner(say)
    actor = models.User.objects.filter(username=args.actor).first()
    if actor is None:
        raise SystemExit('REFUSING: no user %r in this database. Pass --actor '
                         'with one that exists there.' % args.actor)
    policy = find_policy(args.policy_id, args.policy_no)
    say('policy %d: %s | %s | partner %s | issued %s'
        % (policy.pk, policy.policy_no, policy.insurer,
           policy.partner.name if policy.partner else '?', policy.issue_date))
    say('  net_premium %s | od_amount %s' % (policy.net_premium,
                                             policy.od_amount))
    record = getattr(policy, 'commission_record', None)
    if record is not None:
        say('  record %d: %s%s' % (record.pk, record.status,
                                   (' - ' + record.hold_reason[:140])
                                   if record.hold_reason else ''))
    else:
        say('  no commission record yet')
    blocked = premium_corrections.blocked_reason(policy)
    if blocked:
        raise SystemExit('REFUSING: %s' % blocked)
    for other in twin_premium_guard.twins_for(policy):
        say('  cycle twin: policy %d (%s) net_premium %s'
            % (other.pk, other.partner.name if other.partner else '?',
               other.net_premium))

    with transaction.atomic():
        try:
            result = premium_corrections.correct_premium(
                policy, changes, args.reason, actor=actor)
        except ValueError as exc:
            raise SystemExit('REFUSING: %s' % exc)
        for field, change in sorted(result['changed'].items()):
            say('  %s: %s -> %s' % (field, change['from'], change['to']))
        if result['record_note']:
            say('  ' + result['record_note'])
        if not args.apply:
            transaction.set_rollback(True)
            say('DRY RUN - nothing written. Re-run with --apply.')
            return
    say('APPLIED and audited (%s by %s).'
        % (premium_corrections.AUDIT_ACTION, actor.username))
    if result['record_held']:
        say('Now re-run the calculation for the cycle: the record is HELD on '
            'the corrected base and pays nothing until the run recomputes it.')
    else:
        say('No commission record exists for this policy yet; the next run '
            'computes it on the corrected base.')


if __name__ == '__main__':
    main()
