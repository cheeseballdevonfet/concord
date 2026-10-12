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

from core import calc_runs, models, multi_year_guard, policy_facts

CONFIRM_ROLES = (models.Role.FINANCE, models.Role.ADMIN)
NIL = 'nil'
OD_BASE = 'od_base'
MULTI_YEAR_FULL = 'multi_year_full'
KINDS = (NIL, OD_BASE, MULTI_YEAR_FULL)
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
            'Finance\'s rule divides a multi-year premium by its term. '
            'Concord cannot divide yet. Confirm only when finance pays '
            'this policy on its full premium; otherwise leave it on hold.'),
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
    if (_on_multi_year_hold(record)
            and not policy_facts.multi_year_full_confirmed(policy)):
        out.append(_multi_year_option(policy))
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
    return out


def outlook(record, user):
    """The drawer's payload. Role-locked controls are ABSENT, never
    disabled: a user outside the money tier gets no options."""
    allowed = can_confirm(user)
    return {'can_confirm': allowed,
            'options': options(record) if allowed else [],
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
def confirm(record_id, kind, actor, reason):
    """Record the fact behind `kind` on the record's policy. Returns the
    payload the screen shows. ConfirmRefused / PermissionError when the act
    is not available - nothing is written in either case."""
    if not can_confirm(actor):
        raise PermissionError('Only Finance and Admin may confirm a hold.')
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
    if kind == NIL:
        policy_facts.confirm(policy, policy_facts.ZERO_CONFIRMED, note,
                             actor, note=text)
    elif kind == OD_BASE:
        policy_facts.confirm(policy, policy_facts.OD_BASE_CONFIRMED,
                             str(policy.od_amount), actor, note=note)
    else:
        policy_facts.confirm(policy, policy_facts.MULTI_YEAR_BASE,
                             policy_facts.MULTI_YEAR_FULL_PREMIUM, actor,
                             note=note)
    return {'record_id': record.pk, 'policy_no': policy.policy_no,
            'kind': kind, 'message': NEXT_STEP}
