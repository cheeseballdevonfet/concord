"""AUD-E1-002 (s107 follow-on 45): a policy whose NET PREMIUM is zero.

THE SHAPE. engine.py holds a MISSING or NEGATIVE premium ('Net premium
missing or negative - cannot compute a referral base'); a premium of
exactly 0.00 walks through that gate, and every figure the frozen formula
produces from a zero base is 0.00 - gross, GST, TDS, net. The record lands
CALCULATED with a complete money set and an empty hold reason: a finished-
looking nil, the same silhouette as the zero-RATE record the zero sweep
holds (PAY-3), and the sweep deliberately does not count it (a zero
premium is 'nothing to pay on', not a zero rate).

WHY IT HOLDS RATHER THAN PAYS OR REFUSES. One zero premium on the books IS
legitimate: D-24, a multi-year RENEWAL whose payout was taken in an earlier
year, so nothing is due this year. That is a nil BY RULE, and the rule
belongs on the record - not a silent 0.00 that no reader can tell from a
data error (a blank net premium column read as 0, a wrong row, a truncated
cell). So the record HOLDs for review, exactly as D-26 disposes of the
zero-rate portability case, until finance settles it one of two ways:
  - the nil is CONFIRMED on the policy (core.policy_facts.ZERO_CONFIRMED,
    written by the confirmation act scripts/confirm_policy_fact.py), or a
    rule that yields NOTHING is on the record (the transaction gate's
    FORCE_NIL, a terminal FORCE_NIL rule, a FORCE_RATE rule at 0) - then
    the zero is EXPLAINED and this guard is silent;
  - or the source is corrected and the next run prices it.
A rule that forces a NON-ZERO rate explains the rate, not paying nothing:
on a zero base it is still a finding (the refuter round's PAYS).

WHAT THIS MODULE IS. The pa_guard shape: a read-only predicate over records
the engine has ALREADY computed. It recomputes nothing, imports no engine,
decides no rate (seam (a) untouched). The run site turns a finding into a
HOLD (calc_runs._hold_zero_premium) and the approval belt refuses an APPROVE
on a record computed before this guard existed (approvals.RUN_SITE_GUARDS).

EXPLAINED means what zero_sweep means by it - ONE reading, read off the
stored provenance through zero_sweep.explained_for, never a second copy.
"""
from decimal import Decimal

from core import models, policy_facts, zero_sweep

ZERO = Decimal('0')


def flag_for(record):
    """None when the record is not a finding, else the verdict.

    A FINDING is a record that (a) asserts a payable figure (the same
    MONEY_REQUIRED_STATUSES single source the zero sweep and the DB money
    constraint use - a HOLD is already loud), (b) belongs to a policy whose
    stored net premium is exactly zero (NULL and negative are the engine's
    own hold), and (c) carries no recorded reason for paying nothing - no
    nil-yielding rule on the record and no confirmation on the policy."""
    if record.status not in models.MONEY_REQUIRED_STATUSES:
        return None
    policy = record.policy
    premium = policy.net_premium
    if premium is None or premium != ZERO:
        return None
    if policy_facts.zero_confirmed(policy):
        return None
    explained, provenance = zero_sweep.explained_for(record)
    if explained:
        return None
    return {
        'premium': premium,
        # Authored HERE so the hold reason, the approval refusal and any
        # report word the same fact once. Kept short: the hold reason
        # column is 500 wide and carries the prefix + a policy number.
        'note': (
            'Net premium is 0.00 on policy %s - no base for a referral, and '
            'a stored 0.00 payout would look finished. Finance settles it: a '
            'nil by rule (D-24) is recorded on the policy by the confirmation '
            'act (scripts/confirm_policy_fact.py, %s) or as a FORCE_NIL rule; '
            'a source error is corrected and re-run.'
            % (policy.policy_no, policy_facts.ZERO_CONFIRMED)),
    }
