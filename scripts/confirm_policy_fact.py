r"""confirm_policy_fact - record a fact finance settled ON a policy (s107
follow-on 45), or clear one. The way out of two run-site holds that have
no rule to record, and of the unconfirmed-zero stage refusal on a record
the approval chain can no longer touch.

SEAM (c). Writes NOTHING without --apply; a dry run shows the policy, the
fact and the value it would write, and rolls back. One audited write
(AuditLog POLICY_ATTRIBUTE_CONFIRMED, the actor named, before/after) through
core.policy_facts.confirm / clear - the only writers of these attributes.

FACTS
  zero_confirmed      finance confirms the policy pays nothing this cycle
                      (D-24 / D-26 shape). VALUE = the reference: who said
                      so, when, where ("Pooja 2026-09-10 mail item 3").
  twin_premium_base   finance confirms THIS copy's net premium is the base
                      for a policy that also arrived under another partner.
                      VALUE = that premium; it must equal the policy's
                      stored net premium (a different figure means this
                      copy is the wrong one - PREM-FIX-1, not this act).
  carry_distinct      finance confirms this policy is NOT the one a later
                      month's sheet lists again under its number - they are
                      two policies and both are payable (LATE-RELEASE-1: a
                      policy released after its own payout closed is held
                      back from the next one while its number is re-listed).
                      VALUE = the reference: who said so, when, where.
  od_base_confirmed   finance confirms this OD-basis motor policy pays on
                      its stored OD amount although that exceeds the net
                      premium (D-79) - the one way out of the engine's
                      OD-above-net hold. VALUE = that OD amount; it must
                      equal the policy's stored od_amount.

USAGE
    .venv\Scripts\python scripts\confirm_policy_fact.py --policy-id 123 \
        --fact zero_confirmed --value "Pooja 2026-09-10 mail item 3" \
        --actor admin                      # dry run
    ... --apply                            # local
    ... --policy-no B6894857 ...           # by NUMBER, only when unique
    ... --fact zero_confirmed --clear --actor admin --apply   # undo
    .\scripts\hosted_apply.ps1 -Act confirm_policy_fact.py \
        -ActArgs '--policy-id','123','--fact','twin_premium_base',\
                 '--value','12760.00','--actor','tanish.ahire'   # hosted

--policy-id is the database id. --policy-no is accepted only when it names
exactly ONE policy, compared as the platform compares numbers
(normalize_policy_no: case and spacing folded) - the June twins share a
number, so for them it refuses and prints the ids.

AFTER AN APPLY: a HELD record is lifted by the next calculation run for
the cycle (the run is what applies and lifts a run-site hold); a record
already APPROVED or in a payout batch is not touched by the run - the
stage gate reads the fact live, so re-generate or stage the package.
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

from core import db_target, models, normalize, policy_facts  # noqa: E402

FACT_BY_NAME = {
    'zero_confirmed': policy_facts.ZERO_CONFIRMED,
    'twin_premium_base': policy_facts.TWIN_PREMIUM_BASE,
    'carry_distinct': policy_facts.CARRY_DISTINCT,
    'od_base_confirmed': policy_facts.OD_BASE_CONFIRMED,
}


def say(text):
    print(text, flush=True)


def find_policy(policy_id, policy_no):
    if policy_id is not None:
        policy = models.Policy.objects.filter(pk=policy_id).first()
        if policy is None:
            raise SystemExit('REFUSING: no policy with id %s.' % policy_id)
        return policy
    wanted = normalize.normalize_policy_no(policy_no)
    matches = [p for p in models.Policy.objects.select_related('partner')
               .order_by('pk')
               if normalize.normalize_policy_no(p.policy_no) == wanted]
    if len(matches) != 1:
        raise SystemExit(
            'REFUSING: policy number %r names %d policies%s - pass --policy-id.'
            % (policy_no, len(matches),
               (': ' + ', '.join('%d (%s, premium %s)' % (
                   p.pk, p.partner.name if p.partner else '?', p.net_premium)
                   for p in matches)) if matches else ''))
    return matches[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__.split('\n')[0])
    which = ap.add_mutually_exclusive_group(required=True)
    which.add_argument('--policy-id', type=int, help='the policy\'s database id')
    which.add_argument('--policy-no', help='the policy number, only when unique')
    ap.add_argument('--fact', required=True, choices=sorted(FACT_BY_NAME))
    how = ap.add_mutually_exclusive_group(required=True)
    how.add_argument('--value', help='the reference, or the confirmed premium')
    how.add_argument('--clear', action='store_true', help='remove the fact')
    ap.add_argument('--actor', required=True, help='username on the audit row')
    ap.add_argument('--apply', action='store_true', help='write; default is a dry run')
    args = ap.parse_args()

    db_target.print_banner(say)
    actor = models.User.objects.filter(username=args.actor).first()
    if actor is None:
        raise SystemExit('REFUSING: no user %r in this database. Pass --actor '
                         'with one that exists there.' % args.actor)
    fact = FACT_BY_NAME[args.fact]
    policy = find_policy(args.policy_id, args.policy_no)
    say('policy %d: %s | %s | partner %s | issued %s | net premium %s'
        % (policy.pk, policy.policy_no, policy.insurer,
           policy.partner.name if policy.partner else '?',
           policy.issue_date, policy.net_premium))
    say('current %s = %r' % (fact, policy_facts.value(policy, fact)))
    if args.clear:
        say('CLEAR   %s' % fact)
    else:
        say('fact    %s = %r  (%s)'
            % (fact, args.value, policy_facts.FACTS[fact]))
    record = getattr(policy, 'commission_record', None)
    if record is not None:
        say('record %d: %s%s' % (record.pk, record.status,
                                 (' - ' + record.hold_reason[:160])
                                 if record.hold_reason else ''))
    with transaction.atomic():
        try:
            if args.clear:
                attrs = policy_facts.clear(policy, fact, actor=actor)
            else:
                attrs = policy_facts.confirm(policy, fact, args.value,
                                             actor=actor)
        except ValueError as exc:
            raise SystemExit('REFUSING: %s' % exc)
        say('after   product_attributes = %r' % attrs)
        if not args.apply:
            transaction.set_rollback(True)
            say('DRY RUN - nothing written. Re-run with --apply.')
            return
    say('APPLIED and audited (%s by %s).'
        % (policy_facts.AUDIT_ACTION, actor.username))
    if record is not None and (
            record.status == models.CommissionStatus.APPROVED
            or record.payout_batch_id is not None):
        say('This record is %s%s - the calculation run does not touch it; '
            'the stage gate reads the fact live, so re-generate or stage the '
            'package.' % (record.status,
                          ' and in a payout batch'
                          if record.payout_batch_id is not None else ''))
    else:
        say('Now re-run the calculation for the cycle: the run is what '
            'applies and lifts a run-site hold.')


if __name__ == '__main__':
    main()
