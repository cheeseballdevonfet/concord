r"""FROZEN-COPY AUDIT - which built payout batches have lost their frozen
documents, and what each one's way out is.

READ-ONLY BY CONSTRUCTION. It opens no transaction, calls no service that
writes, and has no --apply. Run it through scripts/hosted_read.ps1 for the
hosted instance; run it bare for local.

WHY IT EXISTS. E2's promise is that once a batch is generated, a re-download
serves the BYTES RENDERED AT GENERATE TIME, so a figure can never drift
between the sheet a partner was sent and the sheet we hand them again. Until
s107 follow-on 48, a built batch whose stored Document had gone missing took
the same branch as a batch that was never generated: the export endpoint
quietly served a LIVE re-derivation off today's records, with nothing on the
file or the response saying which one the downloader got (AUD-D1-006).

That endpoint now REFUSES with a 409 instead. Which is right, and which
means any such batch that exists today stops downloading - so the honest
next question is how many there are, and on which instance. The audit found
four on local, all pre-E2 seed rows. Hosted has never been counted.

WHAT IT REPORTS, per batch missing either document:
  - the partner, cycle, status and run number;
  - which of the two documents is missing (partner MIS, payout advice, or
    both);
  - THE WAY OUT THAT EXISTS FROM THAT STATE (FM-13), taken from
    invoices.regenerate_block itself rather than restated - so this can
    never name an act the server would refuse.

Run:
    .venv\Scripts\python scripts\frozen_copy_audit.py          # local
    .\scripts\hosted_read.ps1 -Act frozen_copy_audit.py        # hosted
"""
import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

import django                                            # noqa: E402

django.setup()

from django.conf import settings                         # noqa: E402

from core import db_target, documents, invoices, models   # noqa: E402


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--quiet', action='store_true',
                        help='counts only, no per-batch detail')
    opts = parser.parse_args(argv)

    db_target.print_banner(print)
    print('READ-ONLY: this act writes nothing and has no --apply.')
    print('')

    built = (models.PayoutBatch.objects
             .filter(status__in=invoices._DOCS_BUILT_STATUSES)
             .select_related('partner')
             .order_by('month', 'partner__name', 'run_no'))
    kinds = ((models.DocumentKind.PARTNER_MIS, 'partner MIS'),
             (models.DocumentKind.PAYOUT_ADVICE, 'payout advice'))

    total, broken = 0, []
    for batch in built:
        total += 1
        missing = [label for kind, label in kinds
                   if documents.latest_for_batch(batch, kind) is None]
        if missing:
            broken.append((batch, missing))

    print('payout batches in a BUILT status (%s): %d'
          % ('/'.join(str(s) for s in invoices._DOCS_BUILT_STATUSES), total))
    print('of those, MISSING at least one frozen copy: %d' % len(broken))
    print('')

    if not broken:
        print('Every built batch has both frozen documents. The export')
        print('endpoint will serve stored bytes for all of them; nothing')
        print('would hit the 409.')
        return 0

    print('THESE STOP DOWNLOADING until their copy is restored or re-made.')
    print('The way out is read from invoices.regenerate_block, so it can')
    print('never name an act the server would itself refuse.')
    print('')
    for batch, missing in broken:
        blocked = invoices.regenerate_block(batch)
        if batch.status == models.PayoutBatchStatus.STAGED:
            way = ('withdraw it back to GENERATED (a status act - no total '
                   'moves, nothing is unlinked), then re-generate')
        elif blocked is None:
            way = 're-generate the batch (nothing has been acted on)'
        else:
            way = ('NO platform route - it has left the building, so the '
                   'stored document must be RESTORED from a backup. '
                   'regenerate_block says: %s' % blocked.split('.')[0])
        if opts.quiet:
            continue
        print('  batch %-6s %-34s %-10s run %s'
              % (batch.pk, (batch.partner.name if batch.partner else '?')[:34],
                 models.PayoutBatchStatus(batch.status).label, batch.run_no))
        print('      cycle %s | missing: %s'
              % (batch.month, ' and '.join(missing)))
        print('      way out: %s' % way)
    print('')
    print('Nothing was written. To act on any of these, use the ordinary')
    print('routes above - this script has no --apply on purpose.')
    return 0


if __name__ == '__main__':
    name = str(settings.DATABASES['default']['NAME'])
    sys.exit(main(sys.argv[1:]))
