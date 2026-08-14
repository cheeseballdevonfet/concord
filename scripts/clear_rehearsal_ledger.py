"""Take the REHEARSAL payment claim back off the ledger.

WHY. The 2026-08-14 end-to-end run recorded a real ledger row on the live
instance: batch 6, `PAID`, Rs 3,964.18, `paid_on` 2026-07-31. No partner was
paid. It was stamped `payment_reference='E2E-REHEARSAL-001'` so it could
always be found again - this is that. Tanish's call, verbatim: "yes fix
that... they werent paid obv".

WHY RESET AND NOT DELETE. `LedgerPaymentStatus` has no VOID or REVERSED member
(PENDING / PAID / PARTIAL only) and `ledger.py` has no reversal function, so
there is no "payment reversed" state to move to - and inventing one would
imply a payment happened. Batch 6 is legitimately STAGED and legitimately
awaiting payment, so PENDING with `amount_paid=NULL` and `paid_on=NULL` is not
a workaround: it is exactly the state the model documents for money not yet
paid ("NULL until a payment is recorded - never a fake 0"). The row keeps its
place in the batch's lifecycle; only the false claim goes.

SAFETY. This can only ever touch rows whose `payment_reference` carries the
rehearsal stamp. A row without it is never considered, and the script prints
what it skipped. The correction is audited, and the reason is written into
`notes` so the row explains itself to whoever reads it next.

USAGE:
    .venv\\Scripts\\python scripts\\clear_rehearsal_ledger.py            # dry run
    .venv\\Scripts\\python scripts\\clear_rehearsal_ledger.py --apply
"""
import argparse
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'rehearsal-ledger-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, models                         # noqa: E402

STAMP = 'E2E-REHEARSAL'
NOTE = ('Rehearsal artefact corrected 2026-08-14: the e2e sprint recorded a '
        'PAID claim of Rs 3,964.18 dated 2026-07-31 that never happened. No '
        'partner was paid. Reset to PENDING; the original values are in the '
        'AuditLog row for this entry.')


def say(m=''):
    print(m, flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    actor = models.User.objects.filter(username=opts.actor).first()

    everything = list(models.PaymentLedgerEntry.objects.all())
    targets = [e for e in everything if STAMP in (e.payment_reference or '')]
    skipped = [e for e in everything if e not in targets]

    say('')
    say('LEDGER ENTRIES: %d total | %d carry the %r stamp | %d left alone'
        % (len(everything), len(targets), STAMP, len(skipped)))
    for e in skipped:
        say('    SKIPPED id=%-4s batch=%-4s status=%-8s amount=%-11s ref=%r'
            % (e.id, e.batch_id, e.payment_status, e.amount_paid,
               e.payment_reference))
    if not targets:
        say('')
        say('Nothing stamped as a rehearsal - nothing to do.')
        return 0

    say('')
    say('TO CORRECT:')
    for e in targets:
        say('    id=%-4s batch=%-4s status=%-8s amount=%-11s paid_on=%-12s '
            'ref=%r' % (e.id, e.batch_id, e.payment_status, e.amount_paid,
                        e.paid_on, e.payment_reference))

    with transaction.atomic():
        for e in targets:
            before = {'payment_status': e.payment_status,
                      'amount_paid': str(e.amount_paid),
                      'paid_on': str(e.paid_on),
                      'payment_reference': e.payment_reference}
            e.payment_status = models.LedgerPaymentStatus.PENDING
            e.amount_paid = None
            e.paid_on = None
            e.payment_reference = ''
            e.notes = NOTE[:500]
            e.save(update_fields=['payment_status', 'amount_paid', 'paid_on',
                                  'payment_reference', 'notes'])
            models.AuditLog.objects.create(
                actor=actor, action='LEDGER_REHEARSAL_CORRECTED',
                entity_type='PaymentLedgerEntry', entity_id=str(e.pk),
                before_values=before,
                after_values={'payment_status': str(e.payment_status),
                              'amount_paid': None, 'paid_on': None,
                              'payment_reference': '', 'note': NOTE[:300]})

        say('')
        say('AFTER:')
        for e in models.PaymentLedgerEntry.objects.filter(
                pk__in=[t.pk for t in targets]):
            say('    id=%-4s batch=%-4s status=%-8s amount=%-11s paid_on=%s'
                % (e.id, e.batch_id, e.payment_status, e.amount_paid,
                   e.paid_on))
        paid_left = models.PaymentLedgerEntry.objects.filter(
            payment_status=models.LedgerPaymentStatus.PAID).count()
        say('')
        say('    ledger rows still claiming PAID anywhere: %d' % paid_left)

        if not opts.apply:
            transaction.set_rollback(True)
            say('')
            say('DRY RUN COMPLETE - rolled back. Nothing above was kept.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
