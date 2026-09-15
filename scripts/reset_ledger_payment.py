"""Reset ONE payout's recorded payment to pending, audited, with the reason.

WHY (LEDGER-UX-1, s109 follow-on 9). A recorded payment is only ever ADDED
TO: each recording is one bank transfer added to the payout's total, and a
payout recorded as paid in full takes no further recording. That removed the
silent overwrite that used to "correct" a part payment - and lowered totals
with it. This is the audited way out of a WRONG payment record instead: a
typo, a transfer recorded out of order, a bounced transfer, or a part payment
that a second recording REPLACED before 2026-09-15 (the ledger refuses to add
to one of those).

WHAT IT DOES. `core.ledger.reset_payment`: the payment facts go back to
PENDING with no amount, date or reference - the state the model documents for
money not yet paid; the TDS and GST facts are untouched; the audit row keeps
everything that was recorded in its BEFORE values, and the reason in its
AFTER values, and the drawer's trail shows it. Then finance records each
transfer again on the Ledger screen.

USAGE:
    .venv\\Scripts\\python scripts\\reset_ledger_payment.py --batch 12 --reason "..."
    .venv\\Scripts\\python scripts\\reset_ledger_payment.py --batch 12 --reason "..." --apply --actor <username>

Dry run by default: everything rolls back. --apply refuses without --actor -
a correction to a payment record with no named person is not an audit trail.
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'reset-ledger-payment-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, ledger, models                 # noqa: E402


class _Rollback(Exception):
    """Raised inside the atomic block to discard a dry run."""


def say(m=''):
    print(m, flush=True)


def _show(label, entry):
    say('%s status=%-8s amount=%-11s paid_on=%-12s ref=%r'
        % (label, entry.payment_status, entry.amount_paid, entry.paid_on,
           entry.payment_reference))


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--batch', type=int, required=True,
                    help='The PayoutBatch id whose payment record is reset.')
    ap.add_argument('--reason', required=True,
                    help='Why - kept on the audit row and shown in the trail.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='',
                    help='The username doing this (required with --apply).')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            say('REFUSED: no user named %r.' % opts.actor)
            return 2
    if opts.apply and actor is None:
        say('REFUSED: --apply needs --actor <username>.')
        return 2

    batch = (models.PayoutBatch.objects.select_related('partner')
             .filter(pk=opts.batch).first())
    if batch is None:
        say('REFUSED: no payout batch %d.' % opts.batch)
        return 2
    entry = models.PaymentLedgerEntry.objects.filter(batch=batch).first()
    say('')
    say('PAYOUT: batch %d, %s, %s, amount payable %s'
        % (batch.pk, batch.partner.name, batch.month.strftime('%B %Y'),
           batch.amount_payable))
    if entry is None:
        say('REFUSED: no ledger entry on this payout - nothing to reset.')
        return 2
    _show('BEFORE:', entry)

    try:
        with transaction.atomic():
            row = ledger.reset_payment(batch.pk, opts.reason, actor=actor)
            entry.refresh_from_db()
            _show('AFTER: ', entry)
            say('TRAIL:  %s - %s' % (row['history'][-1]['what'],
                                     row['history'][-1]['detail']))
            if not opts.apply:
                raise _Rollback()
    except _Rollback:
        say('')
        say('DRY RUN COMPLETE - rolled back. Nothing above was kept.')
        return 0
    except ValueError as exc:
        say('REFUSED: %s' % exc)
        return 2
    say('')
    say('APPLIED. Record each transfer again on the Ledger screen.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
