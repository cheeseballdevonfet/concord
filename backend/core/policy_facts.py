"""s107 follow-on 45: the FACTS finance settles on a policy, recorded ON the
policy - the way out of a run-site hold that has no rule to record.

THE SHAPE. A run-site guard holds a record until a fact is settled: the
zero-rate case has a RateRule to record, the multi-year case has
`concord:multi_year_base` (multi_year_guard, written by the s101 act). The
two guards added this sprint - a ZERO net premium and a DISPUTED premium
base - had no such home, which made each hold a dead end (the refuter
round, FM-13: a refusal must name a path that exists from the state the
record is in). This module is that home: one dict entry on
Policy.product_attributes under the platform prefix (`concord:`, which
ingestion.client_attributes excludes from every content signature, so a
re-upload of the book is not turned into a conflict by our own note), ONE
audited writer, and the readers the guards and the stage gate call.

WHO WRITES IT. Finance, through an ACT - never a free-typing screen, and
never a guard writing its own way out. Two acts reach the one writer:
  - the Finance dialog on the held record or row - ZERO_CONFIRMED and
    OD_BASE_CONFIRMED (core.hold_confirm, HOLD-CONFIRM-1), CARRY_DISTINCT
    (ingestion.confirm_distinct, RELIST-CONFIRM-1): the money tier, a
    required reason, the record re-checked at the act;
  - scripts/confirm_policy_fact.py (dry run by default, --apply, the actor
    named, the before/after on the audit row; --clear removes a wrong one,
    audited the same way) - for the facts with no dialog and for undoing.
The shape the multi-year guard's confirmation took (concord:multi_year_base,
written by the s101 act for its one policy), made standing and generic.

WHAT EACH FACT MEANS.
  ZERO_CONFIRMED: finance confirms this policy pays NOTHING this cycle - a
    nil by rule (D-24's shape: a multi-year renewal already paid; D-26's
    shape: a zero the client confirms). The value is the reference (who
    said so, when, where). The zero-premium guard and the stage gate read
    it; the approval-time zero belt still asks for its token on a
    zero-RATE record, which has its own rule route.
  CARRY_DISTINCT: finance confirms this policy and the one a LATER month's
    sheet lists again under the same number are two different policies. A
    policy released after its own payout closed carries to the partner's
    next payout; while a later sheet re-lists its number it is held back
    (paying both would pay one policy twice). The value is the reference.
  TWIN_PREMIUM_BASE: finance confirms THIS copy's net premium is the base
    for a policy that also arrived under another partner with a different
    premium. The value must equal this policy's stored net premium: a
    different figure would mean this copy is the WRONG one, and a wrong
    stored premium is corrected by a premium-correction act (PREM-FIX-1),
    not by confirming it away.
  OD_BASE_CONFIRMED: finance confirms this OD-basis motor policy pays on
    its stored OD amount although that exceeds its net premium (D-79: the
    three July policies whose sheet OD is the GST-inclusive figure). The
    value must equal the policy's stored od_amount, at recording and every
    time the engine's OD-above-net hold reads it.
"""
from decimal import Decimal, InvalidOperation

from django.db import transaction

from core import models

PREFIX = 'concord:'          # == ingestion.PLATFORM_ATTR_PREFIX (pinned)
ZERO_CONFIRMED = PREFIX + 'zero_confirmed'
TWIN_PREMIUM_BASE = PREFIX + 'twin_premium_base'
# PREM-FIX-1 (s107 follow-on 46): not a confirmation but a RECORD - the
# pricing base of this policy was corrected, by whom and why. Written only
# by core.premium_corrections.correct_premium, beside its own audit row, so
# a reader of the policy sees the correction without going to the log.
PREMIUM_CORRECTED = PREFIX + 'premium_corrected'
# LATE-RELEASE-1 (s113): the way out of the carry's re-list belt
# (payout_carry.relisted_on). A policy released after its own payout closed
# is HELD BACK from the next payout while a later sheet lists its number
# again; this records that the two are different policies, so it carries.
CARRY_DISTINCT = PREFIX + 'carry_distinct'
# D-79 (finance, 2026-10-06): the way out of the engine's OD-above-net
# hold. An OD-basis motor policy whose stored OD exceeds its net premium is
# held (the OD looks GST-inclusive); this records that finance pays it on
# that OD figure as it stands. The value is the OD amount and must equal
# the policy's stored od_amount - the reader re-checks it, so a
# confirmation on a since-corrected figure confirms nothing.
OD_BASE_CONFIRMED = PREFIX + 'od_base_confirmed'
# MY-FULL-1 (2026-10-12): the way out of the multi-year hold
# (core.multi_year_guard). A multi-year policy is priced on its full net
# premium and held, because finance's rule divides the premium by the term
# (D-40) and Concord does not divide. This records that finance pays THIS
# policy on its full premium - what her own sheet did for both multi-year
# policies seen so far (D-25, D-87). The key and the value are the guard's
# own (multi_year_guard.CONFIRMED_BASE_ATTR / FULL_PREMIUM, pinned by a
# test - this module cannot import the guard without a cycle); the reason
# is on the audit row. Dividing by the term stays unbuilt (MY-1).
MULTI_YEAR_BASE = PREFIX + 'multi_year_base'
MULTI_YEAR_FULL_PREMIUM = 'FULL_PREMIUM'
# MY-1 (2026-10-14): the other base finance can confirm - the premium divided
# by the term, recorded as 'DIVIDE_BY_TERM:<years>' (core.multi_year_base).
MULTI_YEAR_DIVIDE = 'DIVIDE_BY_TERM'
MULTI_YEAR_TERM_RANGE = (2, 10)
FACTS = {
    MULTI_YEAR_BASE: 'finance confirms this multi-year policy pays on its '
                     'FULL net premium, not divided by its term; the value '
                     'is always FULL_PREMIUM and the reason is on the audit '
                     'row',
    ZERO_CONFIRMED: 'finance confirms the policy pays nothing this cycle '
                    '(a nil by rule); the value is the reference - who, '
                    'when, where',
    TWIN_PREMIUM_BASE: "finance confirms THIS copy's net premium is the "
                       'base for a policy that also arrived under another '
                       'partner; the value is that premium and must equal '
                       "the policy's stored net premium",
    PREMIUM_CORRECTED: 'the pricing base was corrected on this policy '
                       '(premium_corrections.correct_premium); the value is '
                       'the change and its reason',
    CARRY_DISTINCT: 'finance confirms this policy is NOT the one a later '
                    "month's sheet lists again under its number - they are "
                    'two policies and both are payable; the value is the '
                    'reference - who, when, where',
    OD_BASE_CONFIRMED: 'finance confirms this OD-basis motor policy pays '
                       'on its stored OD amount although that exceeds the '
                       'net premium (D-79); the value is that OD amount '
                       "and must equal the policy's stored od_amount",
}
# The s101 act's action name, reused: one audit vocabulary for "a platform
# attribute was confirmed on a policy".
AUDIT_ACTION = 'POLICY_ATTRIBUTE_CONFIRMED'


def value(policy, fact):
    return (policy.product_attributes or {}).get(fact)


def zero_confirmed(policy):
    """True when finance recorded the nil on the policy."""
    return bool(value(policy, ZERO_CONFIRMED))


def carry_distinct(policy):
    """True when finance recorded that this policy is a different policy
    from the one a later sheet lists under the same number."""
    return bool(value(policy, CARRY_DISTINCT))


def twin_base_confirmed(policy):
    """True when finance recorded this copy's premium as the base AND the
    recorded figure is the policy's stored net premium (a stale
    confirmation on a since-changed premium confirms nothing)."""
    raw = value(policy, TWIN_PREMIUM_BASE)
    if raw in (None, ''):
        return False
    try:
        return Decimal(str(raw)) == policy.net_premium
    except (InvalidOperation, ValueError):
        return False


def od_base_confirmed(policy):
    """True when finance recorded that this policy pays on its stored OD
    amount AND the recorded figure is the policy's stored od_amount (a
    stale confirmation on a since-changed OD confirms nothing). The engine's
    OD-above-net hold reads this - its one way out (D-79)."""
    raw = value(policy, OD_BASE_CONFIRMED)
    if raw in (None, '') or policy.od_amount is None:
        return False
    try:
        return Decimal(str(raw)) == policy.od_amount
    except (InvalidOperation, ValueError):
        return False


def multi_year_full_confirmed(policy):
    """True when finance recorded that this multi-year policy pays on its
    full premium. The multi-year guard reads the same attribute."""
    return value(policy, MULTI_YEAR_BASE) == MULTI_YEAR_FULL_PREMIUM


def _check(policy, fact, actor):
    if fact not in FACTS:
        raise ValueError('unknown policy fact %r - one of %s'
                         % (fact, ', '.join(sorted(FACTS))))
    if actor is None:
        raise ValueError('a confirmation names its actor - the audit row '
                         'carries who said so; nothing written.')


@transaction.atomic
def clear(policy, fact, actor, note=''):
    """Remove `fact` from the policy, audited (a wrong confirmation must be
    undoable - refuter round 2). Idempotent: nothing to clear writes
    nothing. `note` (CONFIRM-UNDO-1) is the reason given on the screen,
    kept on the audit row."""
    _check(policy, fact, actor)
    attrs = dict(policy.product_attributes or {})
    if fact not in attrs:
        return attrs
    before = dict(attrs)
    del attrs[fact]
    policy.product_attributes = attrs
    policy.save(update_fields=['product_attributes'])
    models.AuditLog.objects.create(
        actor=actor, action=AUDIT_ACTION,
        entity_type='Policy', entity_id=str(policy.pk),
        before_values={'product_attributes': before},
        after_values=dict(
            {'product_attributes': attrs, 'attribute': fact,
             'value': None, 'cleared': True,
             'policy_no': policy.policy_no},
            **({'note': str(note)[:500]} if note else {})))
    return attrs


@transaction.atomic
def confirm(policy, fact, confirmed_value, actor, note=''):
    """Record `fact` = `confirmed_value` on the policy, audited. LOUD
    ValueError on an unknown fact, a missing actor, a blank value, or a twin
    base that is not this policy's stored premium. Idempotent: re-recording
    the same value writes nothing and returns the attributes unchanged.
    `note` (HOLD-CONFIRM-1) is the reason given where the value itself is a
    figure - kept on the audit row, never on the policy."""
    _check(policy, fact, actor)
    text = str(confirmed_value or '').strip()
    if not text:
        raise ValueError('a confirmation needs a value (the reference, or '
                         'the confirmed premium) - a blank confirms nothing.')
    if fact == TWIN_PREMIUM_BASE:
        try:
            base = Decimal(text)
        except InvalidOperation:
            raise ValueError('twin premium base %r is not a number.' % text)
        if base != policy.net_premium:
            raise ValueError(
                'the confirmed base %s is not this policy\'s stored net '
                'premium %s. A confirmation says THIS copy is right; if the '
                'other copy is right, this copy needs a premium correction '
                'act (PREM-FIX-1), not a confirmation. Nothing written.'
                % (base, policy.net_premium))
        text = str(policy.net_premium)
    if fact == OD_BASE_CONFIRMED:
        try:
            od = Decimal(text)
        except InvalidOperation:
            raise ValueError('OD base %r is not a number.' % text)
        if policy.od_amount is None or od != policy.od_amount:
            raise ValueError(
                'the confirmed OD %s is not this policy\'s stored OD amount '
                '%s. A confirmation says the STORED figure is the base; a '
                'wrong stored OD is corrected by a premium-correction act '
                '(PREM-FIX-1), not confirmed away. Nothing written.'
                % (od, policy.od_amount))
        if policy.net_premium is None or od <= policy.net_premium:
            raise ValueError(
                'this policy\'s OD %s does not exceed its net premium %s - '
                'nothing holds it, so there is nothing to confirm. Nothing '
                'written.' % (od, policy.net_premium))
        text = str(policy.od_amount)
    if fact == MULTI_YEAR_BASE and text != MULTI_YEAR_FULL_PREMIUM:
        term = text[len(MULTI_YEAR_DIVIDE) + 1:]
        lo, hi = MULTI_YEAR_TERM_RANGE
        if (not text.startswith(MULTI_YEAR_DIVIDE + ':')
                or not term.isdigit() or not lo <= int(term) <= hi):
            raise ValueError(
                'a multi-year base is %s (the full net premium) or %s:<years> '
                '(divided by a term of %d to %d years); got %r. Nothing '
                'written.' % (MULTI_YEAR_FULL_PREMIUM, MULTI_YEAR_DIVIDE,
                              lo, hi, text))
        if policy.pt is not None and policy.pt != int(term):
            raise ValueError(
                'the term %s is not the policy term in the file (PT %s). '
                'Nothing written.' % (term, policy.pt))
        text = '%s:%d' % (MULTI_YEAR_DIVIDE, int(term))
    attrs = dict(policy.product_attributes or {})
    if attrs.get(fact) == text:
        return attrs
    before = dict(attrs)
    attrs[fact] = text
    policy.product_attributes = attrs
    policy.save(update_fields=['product_attributes'])
    models.AuditLog.objects.create(
        actor=actor, action=AUDIT_ACTION,
        entity_type='Policy', entity_id=str(policy.pk),
        before_values={'product_attributes': before},
        after_values=dict(
            {'product_attributes': attrs, 'attribute': fact,
             'value': text, 'policy_no': policy.policy_no},
            **({'note': str(note)[:500]} if note else {})))
    return attrs
