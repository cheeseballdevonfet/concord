"""PAYOUT-UNLINK-SCREEN (2026-10-14) - a record taken out of a generated
payout on the record drawer, by the tier that generates payouts.

The act itself is `invoices.unlink_member` (PAYOUT-UNLINK-1, built with its
refusals in s107 follow-on 60). It had no route: a record whose figure was
wrong and already footed into a generated payout could not be corrected
(the run skips a batched record, so `premium_corrections` refuses it) and
taking it out was a developer act. This module is the screen's half only -
who may, why not right now, and the act resolved from the record - so the
drawer never offers a button the server would refuse.

One refusal is added here, not in `unlink_member`: an APPROVED member.
Approvals are final (D-10) and the next generate puts an approved record
straight back with the same figures, so taking it out leads nowhere. The
screen says that instead of offering the button.
"""
from core import invoices, models

UNLINK_ROLES = invoices.INVOICE_GENERATE_ROLES

APPROVED_REFUSAL = (
    'This record is approved. Approvals are final (D-10), so taken out of '
    'the payout it would go straight back in on the next generate, with the '
    'same figures. Money paid on a wrong figure is recovered as a Recovery '
    '(D-61).')


def can_unlink(user):
    """True when `user` may take a record out of a payout on the screen -
    the same tier that generates one."""
    return bool(user is not None and getattr(user, 'is_active', False)
                and getattr(user, 'role', None) in UNLINK_ROLES)


def blocked_reason(record):
    """Why `record` may not be taken out of its payout right now, or None
    when it may. Only meaningful for a record that is in a payout."""
    if record.status == models.CommissionStatus.APPROVED:
        return APPROVED_REFUSAL
    return invoices.unlink_block(record.payout_batch)


def outlook(record, user):
    """The drawer's payload. `in_payout` says whether the act applies at
    all; the rest is role-locked (absent outside the generate tier)."""
    batch = record.payout_batch
    if batch is None:
        return {'in_payout': False, 'can_unlink': False, 'blocked': None,
                'batch_id': None, 'batch_status': None}
    if not can_unlink(user):
        return {'in_payout': True, 'can_unlink': False, 'blocked': None,
                'batch_id': None, 'batch_status': None}
    return {'in_payout': True, 'can_unlink': True,
            'blocked': blocked_reason(record),
            'batch_id': batch.pk,
            'batch_status': models.PayoutBatchStatus(batch.status).label}


def unlink(record_id, reason, actor):
    """Take record `record_id` out of the payout it is in. Raises ValueError
    in the server's words on every refusal; writes nothing then. Returns
    the batch id it left."""
    record = (models.CommissionRecord.objects
              .select_for_update()
              .select_related('payout_batch')
              .filter(pk=record_id).first())
    if record is None:
        raise LookupError('No such commission record.')
    batch = record.payout_batch
    if batch is None:
        raise ValueError('This record is not in a payout, so there is '
                         'nothing to take it out of.')
    if record.status == models.CommissionStatus.APPROVED:
        raise ValueError(APPROVED_REFUSAL)
    invoices.unlink_member(batch.month, batch.partner_id, record.pk,
                           reason, actor=actor)
    return batch.pk
