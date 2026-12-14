"""The grid loader never loads a value the sheet does not show.

A client book can keep superseded rows and columns HIDDEN beside the live
ones (the 85% volume health sheet does: three insurer rows and both fresh
columns). openpyxl reads them like any other cell, so the loader has to
look: a rate or an insurer list on a hidden row, a hidden column, or a
row / column collapsed to nothing is a BLOCKING finding and is not parsed.
"""
import io
import os

import openpyxl
from django.conf import settings
from django.test import SimpleTestCase, TestCase

from core import grid_loader, grid_parse_specs, grid_slab_specs, models

ROOT = os.path.dirname(str(settings.BASE_DIR))
H = models.ProductLine.HEALTH

BLOCK = {
    'block_id': 'hidden_cells', 'sheet': 'Grid', 'product': H,
    'title_cell': 'B2', 'expect_title': 'Partner Health Grid',
    'anchor_checks': [('B5', 'Insurer'), ('D5', 'Fresh'), ('E5', 'Renewal')],
    'dimensions': {
        'rate_row': {'match_kind': models.DimensionMatchKind.MEMBERSHIP,
                     'source_ref': 'health_rate_row', 'weight': 4,
                     'vocab': ['ROW_ONE', 'ROW_TWO']},
        'business_type': {'weight': 1, 'source_ref': 'business_type',
                          'vocab': ['FRESH', 'RENEWAL'], 'required': True},
    },
    'tables': [{
        'kind': 'row_matrix',
        'rows': {6: {'rate_row': 'ROW_ONE'}, 7: {'rate_row': 'ROW_TWO'}},
        'columns': {'D': {'business_type': 'FRESH'},
                    'E': {'business_type': 'RENEWAL'}},
    }],
    'memberships': [{'name': 'health_rate_row', 'source_field': 'insurer',
                     'cells': {'B6': 'ROW_ONE', 'B7': 'ROW_TWO'}}],
}


def sheet(change=None):
    """The synthetic grid, saved and read back the way a real book is."""
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Grid'
    ws['B2'] = 'Partner Health Grid'
    ws['B5'], ws['D5'], ws['E5'] = 'Insurer', 'Fresh', 'Renewal'
    ws['B6'], ws['B7'] = 'Acme Health, Beta Health', 'Gamma Health'
    for coord, value in (('D6', 0.29), ('E6', 0.12),
                         ('D7', 0.26), ('E7', 0.13)):
        ws[coord] = value
        ws[coord].number_format = '0%'
    if change is not None:
        change(ws)
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return openpyxl.load_workbook(out, data_only=True)['Grid']


def not_shown(block):
    return {f.where.split('!')[1]: f for f in block.findings
            if f.code == 'cell_not_shown'}


def parsed_coords(block):
    return sorted(c.source_cell.split('!')[1] for c in block.cells)


class NotShownTests(SimpleTestCase):
    def test_a_sheet_that_shows_everything_parses_as_before(self):
        block = grid_loader.parse_block(sheet(), BLOCK)
        self.assertEqual(block.blocking, [])
        self.assertEqual(parsed_coords(block), ['D6', 'D7', 'E6', 'E7'])
        self.assertEqual(block.stats['not_shown_cells'], 0)
        self.assertEqual(len(block.memberships[0].entries), 3)

    def test_a_rate_on_a_hidden_row_is_refused(self):
        def change(ws):
            ws.row_dimensions[7].hidden = True
        block = grid_loader.parse_block(sheet(change), BLOCK)
        found = not_shown(block)
        self.assertEqual(sorted(found), ['B7', 'D7', 'E7'])
        self.assertEqual(found['D7'].severity, grid_loader.SEV_BLOCKING)
        self.assertIn('a hidden row', found['D7'].message)
        self.assertEqual(parsed_coords(block), ['D6', 'E6'])
        self.assertEqual(block.stats['not_shown_cells'], 3)
        # the hidden row's insurer is not mapped either
        self.assertEqual([e[0] for e in block.memberships[0].entries],
                         ['Acme Health', 'Beta Health'])

    def test_a_rate_in_a_hidden_column_is_refused(self):
        def change(ws):
            ws.column_dimensions['E'].hidden = True
        block = grid_loader.parse_block(sheet(change), BLOCK)
        self.assertEqual(sorted(not_shown(block)), ['E6', 'E7'])
        self.assertIn('a hidden column', not_shown(block)['E6'].message)
        self.assertEqual(parsed_coords(block), ['D6', 'D7'])

    def test_a_column_collapsed_to_nothing_is_refused(self):
        """The real sheet hides its second fresh column this way: no
        hidden flag, width 0.09."""
        def change(ws):
            ws.column_dimensions['D'].width = 0.08984375
        block = grid_loader.parse_block(sheet(change), BLOCK)
        self.assertEqual(sorted(not_shown(block)), ['D6', 'D7'])
        self.assertIn('collapsed to width', not_shown(block)['D6'].message)
        self.assertEqual(parsed_coords(block), ['E6', 'E7'])

    def test_a_hidden_span_of_columns_covers_every_column_in_it(self):
        def change(ws):
            ws.column_dimensions.group('D', 'F', hidden=True)
        block = grid_loader.parse_block(sheet(change), BLOCK)
        self.assertEqual(sorted(not_shown(block)),
                         ['D6', 'D7', 'E6', 'E7'])
        self.assertEqual(block.cells, [])

    def test_a_row_collapsed_to_nothing_is_refused(self):
        def change(ws):
            ws.row_dimensions[6].height = 0.5
        block = grid_loader.parse_block(sheet(change), BLOCK)
        self.assertEqual(sorted(not_shown(block)), ['B6', 'D6', 'E6'])

    def test_a_hidden_row_and_column_are_both_named(self):
        def change(ws):
            ws.row_dimensions[7].hidden = True
            ws.column_dimensions['E'].hidden = True
        block = grid_loader.parse_block(sheet(change), BLOCK)
        message = not_shown(block)['E7'].message
        self.assertIn('a hidden column and a hidden row', message)

    def test_an_empty_hidden_cell_is_nothing_to_refuse(self):
        def change(ws):
            ws.row_dimensions[7].hidden = True
            ws['B7'], ws['D7'], ws['E7'] = None, None, '-'
        block = grid_loader.parse_block(sheet(change), BLOCK)
        self.assertEqual(not_shown(block), {})
        self.assertEqual(block.blocking, [])
        self.assertEqual(parsed_coords(block), ['D6', 'E6'])

    def test_a_narrow_column_that_still_shows_is_read(self):
        def change(ws):
            ws.column_dimensions['D'].width = 4
            ws.row_dimensions[6].height = 12
        block = grid_loader.parse_block(sheet(change), BLOCK)
        self.assertEqual(not_shown(block), {})
        self.assertEqual(len(block.cells), 4)

    def test_hidden_rows_outside_the_shape_do_not_matter(self):
        def change(ws):
            ws.row_dimensions[9].hidden = True
            ws.column_dimensions['H'].hidden = True
            ws['H9'] = 0.5
        block = grid_loader.parse_block(sheet(change), BLOCK)
        self.assertEqual(block.blocking, [])
        self.assertEqual(len(block.cells), 4)


class NotShownIsNeverLoadedTests(TestCase):
    def test_a_block_with_a_hidden_rate_cannot_become_a_draft(self):
        def change(ws):
            ws.row_dimensions[7].hidden = True
        block = grid_loader.parse_block(sheet(change), BLOCK)
        slab = models.PartnerSlab.objects.create(code='T_HID', label='T')
        from datetime import date
        with self.assertRaises(ValueError) as caught:
            grid_loader.persist_draft(block, BLOCK, slab, date(2026, 11, 1))
        self.assertIn('cell_not_shown', str(caught.exception))
        self.assertEqual(models.RateGridVersion.objects.count(), 0)
        self.assertEqual(models.RateGridCell.objects.count(), 0)


# ---------------------------------------------------------------------------
# The client's books. Skipped on a checkout without client_data/.
# ---------------------------------------------------------------------------

VOLUME_HEALTH_BOOK = {
    'label': '85% volume health book, port and renewal (OND, md5-pinned)',
    'path_rel': ('client_data/grids_OND_2026-12-10/OND/Tanish OND grids/'
                 '85 % Referral Grids for for volumne partner Health port '
                 'renewal 2026.xlsx'),
    'md5': '142604729c0967d735ec70b1b3a26508',
    'blocks': [{
        'block_id': 'volume_health_probe', 'sheet': 'Health_Regular',
        'product': H, 'title_cell': 'B2',
        'expect_title': 'Partner Health Grid',
        'anchor_checks': [
            ('B7', 'Manipal Cigna,Iffco Tokio,Tata AIG,Raheja'),
            ('B10', 'Tata AIG'), ('B13', 'Nivabupa'),
            ('E6', 'Renewal'), ('G6', 'Fresh')],
        'dimensions': {},
        'tables': [{
            'kind': 'row_matrix',
            'rows': {7: {'rate_row': 'GROUP'}, 10: {'rate_row': 'TATA'},
                     13: {'rate_row': 'NIVA'}},
            'columns': {'E': {'business_type': 'RENEWAL'},
                        'G': {'business_type': 'FRESH'}},
        }],
        'memberships': [],
    }],
}


def _path(spec):
    return os.path.join(ROOT, *spec['path_rel'].split('/'))


class RealBookTests(SimpleTestCase):
    def test_the_volume_health_sheet_is_read_as_it_shows(self):
        """Rows 10 (Tata AIG) and 13 (Nivabupa) are hidden and the fresh
        column G is collapsed: only the group row's renewal is a rate."""
        if not os.path.exists(_path(VOLUME_HEALTH_BOOK)):
            self.skipTest('client_data book not present')
        book = grid_loader.parse_book(_path(VOLUME_HEALTH_BOOK),
                                      VOLUME_HEALTH_BOOK)
        self.assertEqual(
            [f for f in book.findings
             if f.severity == grid_loader.SEV_BLOCKING], [])
        block = book.blocks[0]
        self.assertEqual(parsed_coords(block), ['E7'])
        self.assertEqual(grid_loader.displayed_rate(block.cells[0]), 12)
        found = not_shown(block)
        self.assertEqual(sorted(found), ['E10', 'E13', 'G10', 'G13', 'G7'])
        self.assertIn('a hidden row', found['E10'].message)
        self.assertIn('collapsed to width', found['G7'].message)

    def test_no_declared_book_reads_a_cell_its_sheet_does_not_show(self):
        specs = (list(grid_parse_specs.REAL_BOOKS)
                 + list(grid_parse_specs.MAYJUN_MOTOR_BOOKS)
                 + list(grid_slab_specs.SLAB_BOOKS))
        present = [s for s in specs if os.path.exists(_path(s))]
        if not present:
            self.skipTest('no client_data book present')
        for spec in present:
            book = grid_loader.parse_book(_path(spec), spec)
            for block in book.blocks:
                with self.subTest(book=spec['label'], block=block.block_id):
                    self.assertEqual(not_shown(block), {})
                    if block.parsed:
                        self.assertEqual(block.stats['not_shown_cells'], 0)
