"""AUD-H2-002 / AUD-C3-001 (s107 follow-on 45): the same policy number,
under two partners, with two premiums.

THE SHAPE. The client's June book re-listed a block of policies with a
different partner attribution, a shifted issue date and - on 4 of the 7
pairs - a DIFFERENT premium (largest gap Rs 313.56: 12,760 vs 12,446.44).
Both copies consolidated as two policies. The partner half is settled
(D-04: the in-house copy is non-payable, so a pair can no longer pay twice)
and the payable copy prices on whatever premium ITS row carries. Nobody
decided which copy's premium is the base; Pooja settled the partner, not
the premium (2026-08-11, indexed PARTIAL), and the question was never
re-asked. Until it is, a payable record whose twin carries a different
premium HOLDs for review - the sketch's 'hold both pending the client's
answer', applied at the only production run site.

THE WAY OUT (FM-13 - a hold must name a path that exists). Finance
confirms THIS copy's premium as the base on the policy itself
(core.policy_facts.TWIN_PREMIUM_BASE, written by the confirmation act
scripts/confirm_policy_fact.py); the next run prices it. If the OTHER copy
is right, this copy's stored premium is wrong - and a consolidated policy's
premium has no in-product correction route today (a corrected re-upload of
the same identity is HELD as a conflict by design): that is PREM-FIX-1, a
premium-correction act, not something a confirmation should paper over.

WHAT COUNTS AS A TWIN. Another Policy in the SAME CYCLE (the ingestion
batch's cycle month) with the same insurer and the same policy NUMBER -
compared as the identity key compares it, normalize_policy_no (case and
spacing do not make two numbers) - under a DIFFERENT partner. A renewal
(same partner, a later date) is a distinct identity by design (GAP-S2a)
and not this guard's concern; a same-partner identical re-list is the
front door's DUPLICATE. A twin with the SAME premium is not a finding: the
base is unambiguous, and the partner half is closed by D-04. Only a
premium that disagrees between copies moves money.

WHAT THIS MODULE IS. The pa_guard shape: a read-only predicate over records
the engine has ALREADY computed. It recomputes nothing, imports no engine,
decides no rate (seam (a) untouched). The run site turns a finding into a
HOLD (calc_runs._hold_twin_premium) and the approval belt refuses an APPROVE
on a record computed before this guard existed (approvals.RUN_SITE_GUARDS).
The front door's companion is ingestion's same-number NOTE on a VALID row
(suggest-only, never a merge, the same cycle scope): it tells the operator
at staging what this guard will hold at the run.
"""
from core import models, normalize, policy_facts


def twins_for(policy):
    """The other policies in `policy`'s cycle carrying its insurer + number
    (normalized as the identity key normalizes it) under a different
    partner. Empty for a policy outside any cycle (a fixture / manual
    policy has no batch) - it can have no cycle twin."""
    batch = policy.ingestion_batch
    if batch is None or policy.insurer_ref_id is None:
        return []
    number = normalize.normalize_policy_no(policy.policy_no)
    candidates = (models.Policy.objects
                  .filter(insurer_ref_id=policy.insurer_ref_id,
                          ingestion_batch__cycle_month=batch.cycle_month)
                  .exclude(pk=policy.pk)
                  .exclude(partner_id=policy.partner_id)
                  .select_related('partner')
                  .order_by('pk'))
    return [t for t in candidates
            if normalize.normalize_policy_no(t.policy_no) == number]


def _payable(policy):
    return bool(policy.partner_id and policy.partner.is_payable)


def flag_for(record):
    """None when the record is not a finding, else the verdict.

    A FINDING is a record that (a) asserts a payable figure (a HOLD is
    already loud), (b) belongs to a policy with at least one cycle twin
    whose stored net premium DIFFERS from this policy's - or (TWIN-PAYABLE-1,
    2026-10-14) whose partner is PAYABLE as well as this one's, whatever
    the premium - and (c) carries no confirmation that this copy is the
    one paid.

    TWIN-PAYABLE-1: "a twin with the SAME premium is not a finding" held
    only while one copy of every pair was in-house and non-payable (D-04).
    Two PAYABLE partners on one number in one month, same premium, priced
    both - one policy paid to two partners. Measured before the change: no
    such pair in the July or the August book."""
    if record.status not in models.MONEY_REQUIRED_STATUSES:
        return None
    policy = record.policy
    if policy_facts.twin_base_confirmed(policy):
        return None
    twins = twins_for(policy)
    differing = [t for t in twins if t.net_premium != policy.net_premium]
    paid_twice = ([t for t in twins
                   if t.net_premium == policy.net_premium and _payable(t)]
                  if _payable(policy) else [])
    if not differing and not paid_twice:
        return None
    if not differing:
        return {
            'twins': [t.pk for t in paid_twice],
            'note': (
                'Policy %s also arrived in this cycle under %s, with the same '
                'net premium %s, and both partners are payable. One policy is '
                'paid to one partner. Finance settles it on this record: Pay '
                'this copy if %s is the partner paid; otherwise leave it '
                'held. Confirm both copies only when they are two different '
                'policies.'
                % (policy.policy_no,
                   ' / '.join(t.partner.name for t in paid_twice),
                   policy.net_premium,
                   policy.partner.name if policy.partner else
                   '(no partner)')),
        }
    return {
        'twins': [t.pk for t in differing],
        # Authored HERE so the hold reason, the approval refusal and any
        # report word the same fact once. Kept short: the hold reason
        # column is 500 wide and carries the prefix + names + figures.
        'note': (
            'Policy %s also arrived in this cycle under %s with net premium '
            '%s (this row: %s under %s). Which copy\'s premium is the base is '
            'not decided (AUD-H2-002). Finance settles it: if THIS copy is '
            'right, record it by the confirmation act (%s) and re-run; if '
            'the other copy is right, this copy needs a premium correction '
            '(PREM-FIX-1).'
            % (policy.policy_no,
               ' / '.join(t.partner.name if t.partner else '(no partner)'
                          for t in differing),
               ' / '.join(str(t.net_premium) for t in differing),
               policy.net_premium,
               policy.partner.name if policy.partner else '(no partner)',
               policy_facts.TWIN_PREMIUM_BASE)),
    }
