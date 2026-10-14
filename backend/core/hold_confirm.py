"""HOLD-CONFIRM-1 (2026-10-07): the holds finance clears by STATING A FACT
are cleared on the screen, by the money tier, with a reason.

THE GAP. Two holds end only when finance records a fact on the policy
(core.policy_facts): a ZERO net premium that is a nil by rule (D-24), and an
OD amount above the net premium that finance pays on as it stands (D-79).
The only writer was a developer command (scripts/confirm_policy_fact.py),
so each such policy waited for a developer, every month.

MY-FULL-1 (2026-10-12) adds the third: a MULTI-YEAR policy, which Concord
prices on its full net premium and holds because finance's rule divides the
premium by the term (D-40) and Concord does not divide. Finance confirms
that THIS policy pays on its full premium - what her sheet did for both
multi-year policies seen so far (D-25, D-87). Until then that hold, too,
waited for a developer command.

TWIN-PAYABLE-1 (2026-10-14) adds the fourth: the same policy number under
two partners in one month (core.twin_premium_guard). Finance confirms which
copy is the one paid ("Pay this copy"); every other copy stays held. Until
then that fact, too, needed a developer command.

CONFIRM-UNDO-1 (2026-10-14): a confirmation recorded in error is withdrawn
on the same screen, by the same tier, with a reason - while the next
calculation run would still recompute the record (not approved, not in the
approval chain, not in a payout, not confirmed by reconciliation). The
fact is cleared through policy_facts.clear (audited) and a CALCULATED
record goes back on HOLD at once, so it cannot be sent for approval on the
withdrawn fact. Before this the only undo was a developer command.

WHAT THIS IS. One read (`outlook`: what a held record can be confirmed as,
for this user) and one write (`confirm`). The write goes through
policy_facts.confirm - still the ONE writer of these attributes - with the
reason on the audit row. It prices NOTHING: the next calculation run is what
lifts a hold (calc_runs / engine read the fact), exactly as after the
command.

WHO. Finance and Admin. Not Operations: the tier that loads a file does not
also decide that a zero premium is a nil or that an inflated OD is the base.

WHAT IT REFUSES. A record that is not on that hold (any more); a missing or
token reason; any role outside the money tier. A zero premium that is a
file slip is NOT a nil - the dialog says so, and the way out of that one is
a corrected file.
"""
from decimal import Decimal

from django.db import transaction
from django.utils import timezone

from core import (calc_runs, models, multi_year_base, multi_year_guard,
                  policy_facts, twin_premium_guard)

CONFIRM_ROLES = (models.Role.FINANCE, models.Role.ADMIN)
NIL = 'nil'
OD_BASE = 'od_base'
MULTI_YEAR_FULL = 'multi_year_full'
MULTI_YEAR_DIVIDE = 'multi_year_divide'
TWIN_BASE = 'twin_base'
KINDS = (NIL, OD_BASE, MULTI_YEAR_FULL, MULTI_YEAR_DIVIDE, TWIN_BASE)
# CONFIRM-UNDO-1: what each confirmation records, and how it is named when
# it is withdrawn. A withdrawal's kind is 'withdraw_' + the confirmation's.
WITHDRAW_PREFIX = 'withdraw_'
WITHDRAWABLE = (
    (NIL, policy_facts.ZERO_CONFIRMED, 'Withdraw nil', 'Nil confirmation'),
    (OD_BASE, policy_facts.OD_BASE_CONFIRMED, 'Withdraw OD base',
     'OD base confirmation'),
    (MULTI_YEAR_FULL, policy_facts.MULTI_YEAR_BASE,
     'Withdraw multi-year base', 'Multi-year base confirmation'),
    (TWIN_BASE, policy_facts.TWIN_PREMIUM_BASE, 'Withdraw paid copy',
     'Paid copy confirmation'),
)
WITHDRAWN_HOLD_PREFIX = 'CONFIRMATION WITHDRAWN. '
WITHDRAWN_STEP = ('Withdrawn. The policy is back on hold; the next '
                  'calculation run checks it again.')
# The engine's OD-above-net hold sentence. The engine region is frozen, so
# the marker lives here and a test pins it against the engine's real hold.
OD_HOLD_MARKER = 'EXCEEDS its net premium'
MIN_REASON = 10
MAX_REASON = 300
ZERO = Decimal('0')
NEXT_STEP = ('Recorded. Run the calculation for the month again and this '
             'policy is priced.')


class ConfirmRefused(ValueError):
    """The act is not available for this record or this input - the message
    is shown to the user as written."""


def can_confirm(user):
    return (user is not None and getattr(user, 'is_active', False)
            and getattr(user, 'role', None) in CONFIRM_ROLES)


def _on_zero_hold(record):
    policy = record.policy
    return ((record.hold_reason or '').startswith(
                calc_runs.ZERO_PREMIUM_HOLD_PREFIX)
            and policy.net_premium is not None
            and policy.net_premium == ZERO)


def _on_od_hold(record):
    policy = record.policy
    return (OD_HOLD_MARKER in (record.hold_reason or '')
            and policy.od_amount is not None
            and policy.net_premium is not None
            and policy.od_amount > policy.net_premium)


def _multi_year_settled(policy):
    return (policy_facts.multi_year_full_confirmed(policy)
            or multi_year_base.confirmed_term(policy) is not None)


def _on_multi_year_hold(record):
    return ((record.hold_reason or '').startswith(
                calc_runs.MULTI_YEAR_HOLD_PREFIX)
            and multi_year_guard.is_multi_year_policy(record.policy)
            and record.policy.net_premium is not None
            and record.policy.net_premium > ZERO)


def _multi_year_option(policy):
    return {
        'kind': MULTI_YEAR_FULL,
        'button': 'Pay on the full premium',
        'title': 'Confirm the full premium as the base',
        'facts': [{'label': 'Net premium',
                   'amount': str(policy.net_premium)}],
        'consequence': (
            'Concord prices this multi-year policy as a new (Fresh) policy '
            'on its full net premium. The next calculation run prices it '
            'and it goes to approvals like any other policy.'),
        'warning': (
            'Finance\'s rule divides a multi-year premium by its term - '
            'use Pay on premium / term for that. Confirm the full premium '
            'only when finance pays this policy on it.'),
    }


def _multi_year_divide_option(policy):
    lo, hi = policy_facts.MULTI_YEAR_TERM_RANGE
    return {
        'kind': MULTI_YEAR_DIVIDE,
        'button': 'Pay on premium / term',
        'title': 'Divide the premium by the policy term',
        'facts': [{'label': 'Net premium',
                   'amount': str(policy.net_premium)}],
        'term': {'label': 'Policy term (years)', 'min': lo, 'max': hi,
                 'value': multi_year_base.file_term(policy)},
        'consequence': (
            'Concord prices this multi-year policy as a new (Fresh) policy '
            'on its premium divided by the term you enter, rounded to the '
            'paisa. The next calculation run prices it and it goes to '
            'approvals like any other policy.'),
        'warning': (
            'This is finance\'s rule for multi-year policies (divide by the '
            'term). The term is filled in from the PT column of the file '
            'when the file has one, and must match it.'),
    }


def _on_twin_hold(record):
    return ((record.hold_reason or '').startswith(
                calc_runs.TWIN_PREMIUM_HOLD_PREFIX)
            and record.policy.net_premium is not None)


def _twin_option(policy):
    mine = policy.partner.name if policy.partner_id else '(no partner)'
    facts = [{'label': 'Net premium, this copy (%s)' % mine[:40],
              'amount': str(policy.net_premium)}]
    for twin in twin_premium_guard.twins_for(policy)[:3]:
        facts.append({
            'label': 'Net premium, %s' % (
                twin.partner.name if twin.partner_id
                else '(no partner)')[:40],
            'amount': str(twin.net_premium)})
    return {
        'kind': TWIN_BASE,
        'button': 'Pay this copy',
        'title': 'Confirm this copy is the one paid',
        'facts': facts,
        'consequence': (
            'Concord pays this copy, on its own net premium, on the next '
            'calculation run. Any other copy of the policy stays on hold '
            'unless it is confirmed too.'),
        'warning': (
            'The same policy number is under another partner this month. '
            'Confirm only the copy finance pays; confirm both only when they '
            'are two different policies. If the premium on the other copy '
            'is the right one, leave this copy on hold: its premium needs '
            'correcting.'),
    }


def _nil_option(policy):
    return {
        'kind': NIL,
        'button': 'Confirm nil',
        'title': 'Confirm that this policy pays nothing',
        'facts': [{'label': 'Net premium', 'amount': str(policy.net_premium)}],
        'consequence': (
            'Concord records that nothing is due on this policy this month. '
            'On the next calculation run it is priced at nil and goes to '
            'approvals like any other policy.'),
        'warning': (
            'Confirm only when nothing is due by rule - for example a '
            'multi-year renewal already paid in an earlier year. If the '
            'premium is missing from the file, correct the file and upload '
            'it again instead.'),
    }


def _od_option(policy):
    return {
        'kind': OD_BASE,
        'button': 'Pay on this OD',
        'title': 'Confirm the OD amount as the base',
        'facts': [{'label': 'OD amount', 'amount': str(policy.od_amount)},
                  {'label': 'Net premium',
                   'amount': str(policy.net_premium)}],
        'consequence': (
            'Concord pays the referral on the OD amount as it stands, '
            'although it is more than the net premium. The next calculation '
            'run prices it.'),
        'warning': (
            'An OD amount above the net premium usually includes GST. '
            'Confirm only when finance pays on this figure. If the OD in '
            'the file is wrong, correct the file instead.'),
    }


def options(record):
    """What this record can be confirmed as, right now. Empty unless it is
    HELD on one of the two holds and the fact is not already recorded."""
    if record.status != models.CommissionStatus.HOLD:
        return []
    policy = record.policy
    out = []
    if _on_zero_hold(record) and not policy_facts.zero_confirmed(policy):
        out.append(_nil_option(policy))
    if _on_od_hold(record) and not policy_facts.od_base_confirmed(policy):
        out.append(_od_option(policy))
    if _on_multi_year_hold(record) and not _multi_year_settled(policy):
        out.append(_multi_year_divide_option(policy))
        out.append(_multi_year_option(policy))
    if _on_twin_hold(record) and not policy_facts.twin_base_confirmed(policy):
        out.append(_twin_option(policy))
    return out


def withdrawals(record):
    """The confirmations on this record's policy that can be withdrawn now,
    shaped as options (the same dialog renders them). Empty unless the
    record is HOLD or CALCULATED and the next run would recompute it."""
    if record.status not in (models.CommissionStatus.HOLD,
                             models.CommissionStatus.CALCULATED):
        return []
    policy = record.policy
    if calc_runs.classify(policy)[0] is not None:
        return []
    attrs = policy.product_attributes or {}
    out = []
    for kind, fact, button, name in WITHDRAWABLE:
        if not attrs.get(fact):
            continue
        out.append({
            'kind': WITHDRAW_PREFIX + kind,
            'button': button,
            'title': 'Withdraw the %s' % name.lower(),
            'facts': [{'label': 'Net premium',
                       'amount': str(policy.net_premium)}],
            'consequence': (
                'Concord removes the confirmation and puts this policy back '
                'on hold now. The next calculation run checks it again from '
                'the start.'),
            'warning': (
                'Withdraw only a confirmation that was wrong. The removal is '
                'kept in the audit log with your name and the reason.'),
        })
    return out


def recorded(record):
    """The confirmations already on the policy that the record has not been
    re-priced on yet - said on the screen so a confirmed hold does not look
    like one nobody touched."""
    if record.status != models.CommissionStatus.HOLD:
        return []
    policy = record.policy
    out = []
    if _on_zero_hold(record) and policy_facts.zero_confirmed(policy):
        out.append('Nil confirmed - it is priced on the next calculation '
                   'run.')
    if _on_od_hold(record) and policy_facts.od_base_confirmed(policy):
        out.append('OD base confirmed - it is priced on the next '
                   'calculation run.')
    if (_on_multi_year_hold(record)
            and policy_facts.multi_year_full_confirmed(policy)):
        out.append('Full premium confirmed - it is priced on the next '
                   'calculation run.')
    term = multi_year_base.confirmed_term(policy)
    if _on_multi_year_hold(record) and term is not None:
        out.append('Premium / %d years confirmed - it is priced on the next '
                   'calculation run.' % term)
    if _on_twin_hold(record) and policy_facts.twin_base_confirmed(policy):
        out.append('This copy is confirmed as the one paid - it is priced '
                   'on the next calculation run.')
    return out


def outlook(record, user):
    """The drawer's payload. Role-locked controls are ABSENT, never
    disabled: a user outside the money tier gets no options."""
    allowed = can_confirm(user)
    return {'can_confirm': allowed,
            'options': (options(record) + withdrawals(record)) if allowed
            else [],
            'recorded': recorded(record),
            'min_reason': MIN_REASON, 'max_reason': MAX_REASON}


def clean_reason(reason):
    text = ' '.join(str(reason or '').split())
    if len(text) < MIN_REASON:
        raise ConfirmRefused(
            'Give the reason - who decided it and where it is written (at '
            'least %d characters). Nothing was recorded.' % MIN_REASON)
    if len(text) > MAX_REASON:
        raise ConfirmRefused(
            'The reason is %d characters; keep it to %d. Nothing was '
            'recorded.' % (len(text), MAX_REASON))
    return text


@transaction.atomic
def confirm(record_id, kind, actor, reason, term=None):
    """Record the fact behind `kind` on the record's policy. Returns the
    payload the screen shows. ConfirmRefused / PermissionError when the act
    is not available - nothing is written in either case."""
    if not can_confirm(actor):
        raise PermissionError('Only Finance and Admin may confirm a hold.')
    if str(kind or '').startswith(WITHDRAW_PREFIX):
        return withdraw(record_id, kind, actor, reason)
    if kind not in KINDS:
        raise ConfirmRefused('Unknown confirmation %r. Nothing was recorded.'
                             % (kind,))
    text = clean_reason(reason)
    record = (models.CommissionRecord.objects.select_for_update()
              .select_related('policy').filter(pk=record_id).first())
    if record is None:
        raise KeyError(record_id)
    if kind not in {o['kind'] for o in options(record)}:
        raise ConfirmRefused(
            'This policy is not waiting for that confirmation - it is %s%s. '
            'Nothing was recorded.'
            % (record.get_status_display(),
               '' if record.status != models.CommissionStatus.HOLD
               else ' for another reason, or the confirmation is already '
                    'recorded'))
    policy = record.policy
    note = '%s (confirmed on the screen by %s, %s; record %d)' % (
        text, actor.username, timezone.localdate().isoformat(), record.pk)
    if kind == MULTI_YEAR_DIVIDE:
        years = multi_year_base.usable_term(term)
        lo, hi = policy_facts.MULTI_YEAR_TERM_RANGE
        if years is None:
            raise ConfirmRefused(
                'Give the policy term in whole years, %d to %d. Nothing was '
                'recorded.' % (lo, hi))
        if policy.pt is not None and policy.pt != years:
            raise ConfirmRefused(
                'The file gives this policy a term of %d years (PT); %d was '
                'entered. Nothing was recorded.' % (policy.pt, years))
        policy_facts.confirm(policy, policy_facts.MULTI_YEAR_BASE,
                             '%s:%d' % (policy_facts.MULTI_YEAR_DIVIDE, years),
                             actor, note=note)
        return {'record_id': record.pk, 'policy_no': policy.policy_no,
                'kind': kind, 'message': NEXT_STEP}
    if kind == NIL:
        policy_facts.confirm(policy, policy_facts.ZERO_CONFIRMED, note,
                             actor, note=text)
    elif kind == OD_BASE:
        policy_facts.confirm(policy, policy_facts.OD_BASE_CONFIRMED,
                             str(policy.od_amount), actor, note=note)
    elif kind == MULTI_YEAR_FULL:
        policy_facts.confirm(policy, policy_facts.MULTI_YEAR_BASE,
                             policy_facts.MULTI_YEAR_FULL_PREMIUM, actor,
                             note=note)
    else:
        policy_facts.confirm(policy, policy_facts.TWIN_PREMIUM_BASE,
                             str(policy.net_premium), actor, note=note)
    return {'record_id': record.pk, 'policy_no': policy.policy_no,
            'kind': kind, 'message': NEXT_STEP}


@transaction.atomic
def withdraw(record_id, kind, actor, reason):
    """CONFIRM-UNDO-1: clear the confirmation named by `kind`
    ('withdraw_<confirmation>') from the record's policy and put a
    CALCULATED record back on HOLD. ConfirmRefused / PermissionError when it
    is not available - nothing is written in either case."""
    if not can_confirm(actor):
        raise PermissionError('Only Finance and Admin may withdraw a '
                              'confirmation.')
    text = clean_reason(reason)
    record = (models.CommissionRecord.objects.select_for_update()
              .select_related('policy').filter(pk=record_id).first())
    if record is None:
        raise KeyError(record_id)
    if kind not in {o['kind'] for o in withdrawals(record)}:
        raise ConfirmRefused(
            'That confirmation cannot be withdrawn here - it is not on this '
            'policy, or the record is approved, in the approval chain, in a '
            'payout or confirmed by reconciliation. Nothing was changed.')
    base_kind = kind[len(WITHDRAW_PREFIX):]
    fact, name = [(f, n) for k, f, _b, n in WITHDRAWABLE if k == base_kind][0]
    policy = record.policy
    note = '%s (withdrawn on the screen by %s, %s; record %d)' % (
        text, actor.username, timezone.localdate().isoformat(), record.pk)
    policy_facts.clear(policy, fact, actor, note=note)
    if record.status == models.CommissionStatus.CALCULATED:
        record.status = models.CommissionStatus.HOLD
        record.hold_reason = (WITHDRAWN_HOLD_PREFIX + (
            'The %s on this policy was withdrawn by %s on %s: %s. The next '
            'calculation run checks it again.' % (
                name.lower(), actor.username,
                timezone.localdate().isoformat(), text)))[:500]
        for field in ('rate_used', 'gross_referral', 'gst_amount',
                      'final_referral', 'tds_pct', 'tds_amount',
                      'net_payable'):
            setattr(record, field, None)
        record.save(update_fields=[
            'status', 'hold_reason', 'rate_used', 'gross_referral',
            'gst_amount', 'final_referral', 'tds_pct', 'tds_amount',
            'net_payable', 'updated_at'])
    return {'record_id': record.pk, 'policy_no': policy.policy_no,
            'kind': kind, 'message': WITHDRAWN_STEP}
