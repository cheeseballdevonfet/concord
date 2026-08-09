"""unresolved_export - what a staged batch is really blocked on, and the
workbook the client fills in (W-1/W-2, BUILDABLE-NOW sprint).

READ-ONLY. It resolves names against the master AS IT IS NOW (so a freshly
added alias drops out without a re-validate), reports BOTH layers - including
the partner names MASKED behind a company-name hold, which no screen in the
product shows - and prints the row count AND THE RUPEE VALUE the names are
blocking.

Without --out it PRINTS the analysis and writes nothing. With --out it also
writes the .xlsx.

IT REFUSES TO WRITE INSIDE THE REPOSITORY. The workbook carries real partner
and insurer identities and real premium figures; scripts/db_backup.py sets
the precedent (a real dump is not a repo artifact) and 2026-08-09 showed why
- a credential file arrived one `git add .` away from the remote.

Sending the file to the client is a SEPARATE HUMAN ACT. Writing it is not a
dispatch (seam (b) uncrossed); nothing here computes money (engine.py is
never imported, seam (a)); nothing is written to the database.

Run:
  .venv\\Scripts\\python backend\\manage.py unresolved_export 6
  .venv\\Scripts\\python backend\\manage.py unresolved_export 6 \\
      --out C:\\Users\\tanix\\concord-out\\names-2026-08-10.xlsx
"""
from pathlib import Path

from django.core.management.base import BaseCommand, CommandError

from core import models, unresolved_export, unresolved_names

# <repo>/backend/core/management/commands/<this file>
REPO_ROOT = Path(__file__).resolve().parents[4]


class Command(BaseCommand):
    help = ('Report the unresolved company / partner names in a staged '
            'ingestion batch (including the masked ones) and optionally '
            'write the client workbook. Read-only.')

    def add_arguments(self, parser):
        parser.add_argument('batch', help='IngestionBatch primary key.')
        parser.add_argument(
            '--out', default=None,
            help='Where to write the .xlsx (OUTSIDE the repository). '
                 'Omitted = print only, write nothing.')

    def handle(self, *args, **opts):
        try:
            batch = models.IngestionBatch.objects.get(pk=opts['batch'])
        except (models.IngestionBatch.DoesNotExist, ValueError,
                TypeError) as exc:
            raise CommandError('No ingestion batch %r. Run with --help, or '
                               'list batches on the Business Closure screen.'
                               % opts['batch']) from exc

        # Resolve the destination BEFORE the analysis, so a refusal costs
        # nothing and cannot be mistaken for a partial write.
        out = None
        if opts['out']:
            out = Path(opts['out']).resolve()
            if REPO_ROOT == out or REPO_ROOT in out.parents:
                raise CommandError(
                    'REFUSED: %s is inside the repository. This workbook '
                    'carries real partner and insurer identities and real '
                    'premium figures - write it outside the working tree '
                    '(e.g. C:\\Users\\<you>\\concord-out\\).' % out)

        analysis = unresolved_names.analyse(batch)
        self._print(analysis)

        if out is None:
            self.stdout.write('')
            self.stdout.write('Printed only - no file written. Pass --out '
                              '<path outside the repo> to write the '
                              'workbook.')
            return

        out.parent.mkdir(parents=True, exist_ok=True)
        unresolved_export.build_workbook(analysis).save(out)
        self.stdout.write('')
        self.stdout.write(self.style.SUCCESS('Wrote %s' % out))
        self.stdout.write('Sending it to the client is a separate act - '
                          'nothing has been dispatched.')

    def _print(self, analysis):
        batch = analysis['batch']
        self.stdout.write('UNRESOLVED NAMES - batch %s (%s), cycle %s'
                          % (batch['id'], batch['status'],
                             batch['cycle_month']))
        self.stdout.write('file: %s' % (batch['original_filename']
                                        or '(not recorded)'))
        self.stdout.write('-' * 78)
        self.stdout.write(unresolved_names.headline_line(analysis))

        for title, entries, mark in (
                ('COMPANY NAMES', analysis['insurers'], False),
                ('PARTNER NAMES', analysis['partners'], True)):
            self.stdout.write('')
            self.stdout.write('%s (%d)' % (title, len(entries)))
            if not entries:
                self.stdout.write('  (none)')
            for e in entries:
                flag = ' [HIDDEN behind a company hold]' if (
                    mark and e['masked']) else ''
                self.stdout.write('  %-40s %4d rows  Rs %14s%s'
                                  % (e['name'][:40], e['rows'],
                                     e['net_premium'], flag))

        if analysis['defects']:
            self.stdout.write('')
            self.stdout.write('FILE DEFECTS (%d rows - not a naming problem)'
                              % len(analysis['defects']))
            for d in analysis['defects'][:20]:
                self.stdout.write('  row %-6s %s'
                                  % (d['source_row_number'], d['reason'][:90]))
            if len(analysis['defects']) > 20:
                self.stdout.write('  ... and %d more (all of them are in the '
                                  'workbook)' % (len(analysis['defects']) - 20))
