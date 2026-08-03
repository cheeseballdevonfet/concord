"""grid_dryrun_lint - READ-ONLY dry-run of the S-3 grid loader + lint over
the REAL client grid books (GAP-S2i preview).

parse -> lint -> report artifact. NO DB WRITE of any kind: "NO grid
loaded" stays true until OQ-15 closes in writing (the loader's persist
path is deliberately not reachable from here). Client files are opened
read-only (seam (c): sanctioned openpyxl probe).

Run: .venv\\Scripts\\python backend\\manage.py grid_dryrun_lint
     [--out docs/GRID_DRYRUN_LINT_YYYY-MM-DD.md]
"""
from datetime import date
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core import grid_loader, grid_parse_specs

SEVERITY_ORDER = (grid_loader.SEV_BLOCKING, grid_loader.SEV_WARN,
                  grid_loader.SEV_INFO)


def _render_findings(lines, findings):
    for severity in SEVERITY_ORDER:
        for f in findings:
            if f.severity == severity:
                lines.append('- **%s** `%s` at `%s`: %s'
                             % (f.severity, f.code, f.where, f.message))


def render_report(books, generated_on):
    lines = [
        '# Grid workbook DRY-RUN lint report (S-3, GAP-S2i preview)',
        '',
        'Generated %s by `manage.py grid_dryrun_lint` (pre-bless '
        'groundwork sprint).' % generated_on,
        '',
        '**Seam statement:** parse -> lint -> report ONLY. This command '
        'loaded NO grid and persisted NO row; the real books were opened '
        'READ-ONLY (md5-pinned). Loading/activation are the SEPARATE '
        'audited acts (`grid_load_books` / `grid_activate`), run only '
        'under an explicit seam-(c) session sign-off.',
        '',
        'Only the primary partner-grid blocks are parsed; every other '
        'block is ENUMERATED with its reason - WHICH secondary block is '
        'in force was never answered by finance, never guessed here.',
        '',
    ]
    total = {s: 0 for s in SEVERITY_ORDER}
    for book in books:
        lines.append('## %s' % book.label)
        lines.append('')
        lines.append('Sheets: %s (hidden: %s)'
                     % (', '.join('`%s`' % s for s in book.sheets),
                        ', '.join('`%s`' % s for s in book.hidden_sheets)
                        or 'none'))
        lines.append('')
        if book.findings:
            _render_findings(lines, book.findings)
            lines.append('')
        for f in book.findings:
            total[f.severity] += 1
        for block in book.blocks:
            for f in block.findings:
                total[f.severity] += 1
            if block.parsed:
                stats = block.stats
                lines.append(
                    '### `%s` (%s) - PARSED' % (block.block_id,
                                                block.product))
                lines.append('')
                lines.append(
                    '- cells: %(cells)d (absent: %(absent_cells)d, '
                    'unparseable: %(error_cells)d, text-rate: '
                    '%(text_rate_cells)d); membership entries: '
                    '%(membership_entries)d' % stats)
                if 'rate_min_pct' in stats:
                    lines.append('- rate span: %s%% .. %s%%'
                                 % (stats['rate_min_pct'],
                                    stats['rate_max_pct']))
            else:
                lines.append('### `%s` (%s) - %s'
                             % (block.block_id, block.product,
                                'ENUMERATED (not parsed)'
                                if block.skip_reason else 'NOT PARSED'))
            if block.findings:
                lines.append('')
                _render_findings(lines, block.findings)
            lines.append('')
    lines += [
        '## Summary',
        '',
        '- findings: %d BLOCKING, %d WARN, %d INFO'
        % (total[grid_loader.SEV_BLOCKING], total[grid_loader.SEV_WARN],
           total[grid_loader.SEV_INFO]),
        '',
        '## Standing notes (ride every report)',
        '',
        '- %s' % grid_loader.GROSS_PROXY_NOTE,
        '- RATE PRECISION / OQ-15(d) (CLOSED -> DISPLAYED, 2026-07-28/29): '
        '`rate_exceeds_4dp` warnings mark cells whose exact-fraction rate '
        'does not fit the D2 4dp percent column - INFORMATIONAL under the '
        'blessed DISPLAYED representation (each cell persists its own '
        'format rendering, audited per cell); they would block only an '
        'EXACT-representation load.',
        '- DB-dependent lints (GAP-S2i (c) delta-priority, (d) rule-'
        'basis, (e) dimension-audit, (f) grid-write-audit) are exercised '
        'by the synthetic-fixture test suite; they have nothing to check '
        'in a dry-run because NO rules/dimensions/rows were persisted.',
        '- The motor basis cross-check ran against the finance-1.3 '
        'matrix (S-2, `motor_basis.MATRIX_1_3`) purely in memory.',
        '',
    ]
    text = '\n'.join(lines) + '\n'
    return text.encode('ascii', 'backslashreplace').decode('ascii')


class Command(BaseCommand):
    help = ('READ-ONLY parse+lint of the real grid books -> a report '
            'artifact. Never writes the DB.')

    def add_arguments(self, parser):
        parser.add_argument('--out', default='', help=(
            'Report path relative to the repo root (default '
            'docs/GRID_DRYRUN_LINT_<today>.md).'))

    def handle(self, *args, **options):
        root = Path(settings.BASE_DIR).parent
        out_rel = options['out'] or (
            'docs/GRID_DRYRUN_LINT_%s.md' % date.today().isoformat())
        books = []
        for spec in grid_parse_specs.REAL_BOOKS:
            path = root / spec['path_rel']
            if not path.exists():
                raise CommandError('book not found: %s' % path)
            book = grid_loader.parse_book(str(path), spec)
            by_id = {b['block_id']: b for b in spec['blocks']}
            for block in book.blocks:
                grid_loader.lint_parsed_block(block, by_id[block.block_id])
            books.append(book)
        report = render_report(books, date.today().isoformat())
        out_path = root / out_rel
        out_path.write_text(report, encoding='ascii')
        blocking = sum(
            1 for book in books
            for f in (book.findings
                      + [f for b in book.blocks for f in b.findings])
            if f.severity == grid_loader.SEV_BLOCKING)
        parsed_cells = sum(b.stats.get('cells', 0)
                           for book in books for b in book.blocks)
        self.stdout.write(self.style.SUCCESS(
            'dry-run complete: %d books, %d cells parsed, %d BLOCKING '
            'findings; report -> %s (NO rows persisted)'
            % (len(books), parsed_cells, blocking, out_rel)))
