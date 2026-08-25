r"""THE PAYMENT-TERMS ACT (D-30) - set the last unset document-config key.

Writes NOTHING without --apply.

THE ANSWER BEING APPLIED. Our 2026-08-19 mail, ask 12: "What should the
payout advice state - for example 'payable within 30 days of receipt'?".
Pooja, 2026-08-25, item 12, verbatim: "yes payable within the 30 days." Her
yes is to our example wording, so that wording is what is stored - not a
paraphrase of it.

WHAT IT TOUCHES. One versioned, audited DocumentConfig row
(DocumentConfigKey.PAYMENT_TERMS, effective 2026-07-01 - the same month the
HSN/SAC and entity-name rows carry, so every July document resolves it),
written through document_config.append_config, which is the ONLY write path
for these values and audits each one (document_config_created). It decides
what a document PRINTS; it never enters the money path (seam (a) untouched)
and nothing is dispatched (seam (b) untouched).

WHAT IT REFUSES.
  - ALREADY APPLIED: the value in force for 2026-07-01 already equals the
    target -> nothing written, exit 1 (hosted_apply then stops before the
    typed APPLY, which is the right outcome for a no-op).
  - A DIFFERENT value already in force -> REFUSED. A change to a partner-
    facing line is a human decision with its own sign-off, never something
    this script decides by writing a newer row on top.

USAGE:
    .venv\Scripts\python scripts\s101_payment_terms.py            # dry run
    .venv\Scripts\python scripts\s101_payment_terms.py --apply    # local
    .\scripts\hosted_apply.ps1 -Act s101_payment_terms.py         # hosted
"""
import argparse
import os
import sys
import traceback
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'payment-terms-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, document_config, models        # noqa: E402

KEY = models.DocumentConfigKey.PAYMENT_TERMS
VALUE = 'Payable within 30 days of receipt'
EFFECTIVE = date(2026, 7, 1)
NOTE = ('D-30: Pooja 2026-08-25 item 12, verbatim "yes payable within the '
        '30 days." - her yes to our 2026-08-19 ask-12 example wording. '
        'Answers U-01; set as DATA, never a hardcoded default.')


def say(msg=''):
    print(msg, flush=True)


def show_rows():
    rows = list(models.DocumentConfig.objects.filter(key=KEY)
                .order_by('effective_month', 'id'))
    if not rows:
        say('  (no %s rows in this database)' % KEY)
    for r in rows:
        say('  id=%-4s %-10s %-9s %r' % (
            r.pk, r.effective_month, 'ARCHIVED' if r.is_archived
            else 'active', r.value))
    return rows


def main():
    ap = argparse.ArgumentParser(description='Apply D-30 (PAYMENT_TERMS).')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit row.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    actor = models.User.objects.filter(username=opts.actor).first()
    say('ACTOR: %s' % (actor.username if actor else
                       '(none - %r not found in this database)' % opts.actor))
    say('')
    say('KEY       : %s' % KEY)
    say('VALUE     : %r' % VALUE)
    say('EFFECTIVE : %s' % EFFECTIVE)
    say('')
    say('%s ROWS BEFORE' % KEY)
    show_rows()
    before = document_config.payment_terms(EFFECTIVE)
    say('  resolves for %s -> %r' % (EFFECTIVE, before))

    if before == VALUE:
        say('')
        say('ALREADY APPLIED - the value in force for %s is already %r. '
            'Nothing to do; nothing written.' % (EFFECTIVE, VALUE))
        return 1
    if before is not None:
        say('')
        say('REFUSING: a DIFFERENT payment-terms line is already in force '
            'for %s: %r. Changing a partner-facing line is a human decision '
            'with its own sign-off - not something this script writes over.'
            % (EFFECTIVE, before))
        return 2

    rc = 0
    try:
        with transaction.atomic():
            row = document_config.append_config(
                KEY, VALUE, EFFECTIVE, actor=actor, note=NOTE)
            say('')
            say('[1] APPENDED DocumentConfig id=%s (audited: %s)'
                % (row.pk, document_config.AUDIT_ACTION))
            say('')
            say('%s ROWS AFTER' % KEY)
            show_rows()
            after = document_config.payment_terms(EFFECTIVE)
            say('  resolves for %s -> %r' % (EFFECTIVE, after))
            if after != VALUE:
                say('  *** UNEXPECTED: the resolver does not return the '
                    'value just written. Investigate before applying. ***')
                rc = 1
            # The other three keys must be untouched by construction; say so
            # from the database rather than from the code.
            for other in (models.DocumentConfigKey.HOME_STATE_CODE,
                          models.DocumentConfigKey.HSN_SAC_CODE,
                          models.DocumentConfigKey.ENTITY_NAME):
                say('  %-16s -> %r (unchanged)'
                    % (other, document_config._resolve(other, EFFECTIVE)))
            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept.')
    except Exception:                                      # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0:
        say('')
        say('APPLIED. On the HOSTED database this act is not finished until '
            'you also run an export + scripts/db_backup.py (the 3-day '
            'recovery window rule).')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
