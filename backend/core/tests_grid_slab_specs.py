"""VOLUME-GRIDS-1: the commitment slab books read as DATA.

Two proofs:
  * SYNTHETIC, always run: a workbook in the slab sheet's shape goes through
    the UNCHANGED loader (parse -> lint -> DRAFT -> ACTIVE) and the resolver
    prices a policy at the cell of the slab its month earned, at the value
    the cell SHOWS (D-08).
  * THE REAL BOOKS, skipped where `client_data/` is absent: every slab cell
    of both partner-facing sheets parses, pinned by md5 and anchors, and the
    values read here are the ones read first-hand on 2026-12-14.
"""
import io
import os
from datetime import date
from decimal import Decimal

import openpyxl
from django.conf import settings
from django.test import SimpleTestCase, TestCase

from core import (grid_loader, grid_slab_specs, models, rate_resolver,
                  volume_slabs)
from core.tests_rate_resolver import seed_config
from core.tests_volume_slabs import (H, M, NOV, OCT, make_batch,
                                     make_partner, set_config, volume_slab)

Slab = models.CommitmentSlab
ROOT = os.path.dirname(str(settings.BASE_DIR))


def _book_path(spec):
    return os.path.join(ROOT, *spec['path_rel'].split('/'))


def _cells(block):
    return {c.source_cell.split('!')[1]: c for c in block.cells}


class SpecShapeTests(SimpleTestCase):
    def test_every_slab_column_carries_one_slab_token(self):
        for spec in grid_slab_specs.SLAB_BOOKS:
            block = spec['blocks'][0]
            for table in block['tables']:
                seen = [frag['commitment_slab']
                        for frag in table['columns'].values()]
                self.assertEqual(sorted(set(seen)), sorted(Slab.values))
            self.assertEqual(
                block['dimensions']['commitment_slab']['source_ref'],
                volume_slabs.DIMENSION)

    def test_the_volume_books_are_never_a_pinned_load_of_ours(self):
        """RECALIBRATED 2026-12-15 (was ..._are_not_loadable_shapes_yet):
        the Grid Loads screen now offers the volume shapes through
        grid_slab_specs.VOLUME_SHAPES - loading is the client's own staged,
        drafted and activated act. What stays true and is pinned here: no
        volume book is one of OUR pinned loads or standard shapes."""
        from core import grid_parse_specs
        listed = [base for _c, _l, base in grid_parse_specs.DECLARED_SHAPES]
        listed += list(grid_parse_specs.REAL_BOOKS)
        self.assertEqual(len(grid_slab_specs.VOLUME_BOOKS), 4)
        for spec in grid_slab_specs.VOLUME_BOOKS:
            self.assertNotIn(spec, listed)
            self.assertNotIn(spec['md5'], [b.get('md5') for b in listed])

    def test_health_rows_do_not_reuse_the_standard_row_table(self):
        block = grid_slab_specs.SLAB_BOOK_HEALTH['blocks'][0]
        self.assertNotIn('rate_row', block['dimensions'])
        self.assertEqual([m['name'] for m in block['memberships']],
                         ['health_volume_row'])

    def test_both_health_halves_read_a_policy_the_same_way(self):
        """One dimension set, so the join has nothing to reconcile."""
        fresh = grid_slab_specs.SLAB_BOOK_HEALTH['blocks'][0]
        other = grid_slab_specs.VOLUME_BOOK_HEALTH['blocks'][0]
        self.assertEqual(fresh['dimensions'], other['dimensions'])
        self.assertEqual(fresh['band_schemes'], other['band_schemes'])
        self.assertEqual(
            [(spec['label'], part) for spec, part
             in grid_slab_specs.VOLUME_HEALTH_PARTS],
            [(grid_slab_specs.SLAB_BOOK_HEALTH['label'], fresh['block_id']),
             (grid_slab_specs.VOLUME_BOOK_HEALTH['label'],
              other['block_id'])])

    def test_portability_and_renewal_cells_carry_no_slab(self):
        block = grid_slab_specs.VOLUME_BOOK_HEALTH['blocks'][0]
        for table in block['tables']:
            for frag in table['columns'].values():
                self.assertNotIn('commitment_slab', frag)
                self.assertNotEqual(frag.get('business_type'), 'FRESH')

    def test_the_volume_health_shape_names_no_cell_the_sheet_hides(self):
        block = grid_slab_specs.VOLUME_BOOK_HEALTH['blocks'][0]
        rows = {row for table in block['tables'] for row in table['rows']}
        cols = {col for table in block['tables'] for col in table['columns']}
        cols |= {coord[0] for m in block['memberships']
                 for coord in m['cells']}
        self.assertFalse(
            rows & set(grid_slab_specs.VOLUME_HEALTH_HIDDEN_ROWS))
        self.assertFalse(
            cols & set(grid_slab_specs.VOLUME_HEALTH_HIDDEN_COLUMNS))

    def test_below_10_lakh_leaves_the_psu_rows_out(self):
        table = grid_slab_specs.SLAB_BOOK_HEALTH['blocks'][0]['tables'][1]
        self.assertEqual(sorted(table['rows']),
                         [6, 7, 8, 9, 10, 11, 12, 13, 15, 16])
        self.assertEqual(
            {frag['sa_band'] for frag in table['columns'].values()},
            {'SA_LT_10L'})

    def test_motor_car_comprehensive_is_paid_on_od(self):
        """D-03: the vehicle matrix decides the basis, not a grid note."""
        rows = grid_slab_specs.SLAB_BOOK_MOTOR['blocks'][0]['tables'][0]['rows']
        self.assertEqual(rows[7]['_basis'], str(models.RateBasis.OD))
        self.assertEqual({r['_basis'] for n, r in rows.items() if n != 7},
                         {str(models.RateBasis.NET)})


class RealSlabBookTests(SimpleTestCase):
    """Against the client's two books. Skipped on a checkout without them."""

    def _parse(self, spec, clean=True):
        path = _book_path(spec)
        if not os.path.exists(path):
            self.skipTest('client_data book not present: %s'
                          % spec['path_rel'])
        book = grid_loader.parse_book(path, spec)
        blocking = [f for f in book.findings
                    if f.severity == grid_loader.SEV_BLOCKING]
        self.assertEqual(blocking, [])
        block = book.blocks[0]
        if clean:
            self.assertEqual(block.blocking, [], block.blocking)
            self.assertTrue(block.parsed)
        return book, block

    def test_health_fresh_below_10_lakh_reads_as_shown(self):
        """D-102: 'go as per the grid shows. 23.2'."""
        _book, block = self._parse(grid_slab_specs.SLAB_BOOK_HEALTH)
        below = [c for c in block.cells if c.key['sa_band'] == 'SA_LT_10L']
        self.assertEqual(len(below), 10 * 4)
        cells = _cells(block)
        for coord, slab, shown in (('I6', Slab.NONE, '23.2'),
                                   ('J6', Slab.L2, '26.7'),
                                   ('K6', Slab.L5, '30.2'),
                                   ('L6', Slab.L10, '33.6'),
                                   ('I11', Slab.NONE, '14.4'),
                                   ('L13', Slab.L10, '13.9'),
                                   ('I16', Slab.NONE, '10.4')):
            cell = cells[coord]
            self.assertEqual(cell.key['commitment_slab'], str(slab))
            self.assertEqual(cell.key['business_type'], 'FRESH')
            self.assertEqual(cell.key['sa_band'], 'SA_LT_10L')
            self.assertEqual(grid_loader.displayed_rate(cell),
                             Decimal(shown), coord)
        for row in grid_slab_specs.HEALTH_PSU_ROWS:
            for col in 'IJKL':
                self.assertNotIn('%s%d' % (col, row), cells)

    def test_volume_health_port_and_renewal_read_as_shown(self):
        """D-100 / D-102: Tata AIG renewal 12, Niva Bupa 13 (10 below
        10 lakh) - each sits in ONE shown row."""
        book, block = self._parse(grid_slab_specs.VOLUME_BOOK_HEALTH)
        self.assertEqual(sorted(book.hidden_sheets),
                         ['Life_Regular', 'Pocket Insurance'])
        self.assertEqual(len(block.cells), 48)
        cells = _cells(block)
        for coord, row, kind, band, shown in (
                ('E7', 'VROW_PREFERRED', 'RENEWAL', 'SA_GTE_10L', '12'),
                ('I7', 'VROW_PREFERRED', 'RENEWAL', 'SA_LT_10L', '12'),
                ('E22', 'VROW_CLUSTER', 'RENEWAL', 'SA_GTE_10L', '13'),
                ('I22', 'VROW_CLUSTER', 'RENEWAL', 'SA_LT_10L', '10'),
                ('E11', 'VROW_ICICI', 'RENEWAL', 'SA_GTE_10L', '7'),
                ('I14', 'VROW_BAJAJ_ALLIANZ', 'RENEWAL', 'SA_LT_10L', '10'),
                ('D7', 'VROW_PREFERRED', 'PORTABILITY', 'SA_GTE_10L', '0'),
                ('H22', 'VROW_CLUSTER', 'PORTABILITY', 'SA_LT_10L', '0'),
                ('E30', 'VROW_SBI_NI_UNITED', 'RENEWAL', None, '7'),
                ('I30', 'VROW_SBI_NI_UNITED', 'RENEWAL', None, '3'),
                ('E33', 'VROW_SBI_NI_UNITED', 'RENEWAL', None, '6'),
                ('D36', 'VROW_PA', 'RENEWAL', None, '12')):
            cell = cells[coord]
            self.assertEqual(cell.key['volume_rate_row'], row, coord)
            self.assertEqual(cell.key['business_type'], kind, coord)
            self.assertEqual(cell.key.get('sa_band'), band, coord)
            self.assertNotIn('commitment_slab', cell.key)
            self.assertEqual(
                grid_loader.displayed_rate(cell).normalize(),
                Decimal(shown).normalize(), coord)
        deduct = cells['B18']
        self.assertTrue(deduct.from_text)
        self.assertEqual(deduct.rate_pct, Decimal('15'))
        self.assertEqual(deduct.key,
                         {'volume_rate_row': grid_slab_specs.VROW_DEDUCT})
        self.assertFalse([c for c in block.cells
                          if c.key.get('business_type') == 'FRESH'])
        rows = {}
        for token, member_value, _where in block.memberships[0].entries:
            rows.setdefault(token, set()).add(member_value)
        self.assertEqual(rows['Tata AIG'], {'VROW_PREFERRED'})
        self.assertEqual(rows['NivaBupa'], {'VROW_CLUSTER'})
        self.assertEqual(rows['IndusInd'], {'VROW_CLUSTER'})

    def test_the_psu_lines_key_on_the_age_band_as_the_standard_grid(self):
        """SBI / New India / United: one row, three joint age and sum
        insured bands (core.health_age_band's own tokens)."""
        _book, block = self._parse(grid_slab_specs.VOLUME_BOOK_HEALTH)
        cells = _cells(block)
        for coord, band in (('D30', 'AGE_LT45_SA_GTE_10L'),
                            ('E30', 'AGE_LT45_SA_GTE_10L'),
                            ('H30', 'AGE_GT60_OR_SA_LT_10L'),
                            ('I30', 'AGE_GT60_OR_SA_LT_10L'),
                            ('D33', 'AGE_45_59_SA_GTE_10L'),
                            ('E33', 'AGE_45_59_SA_GTE_10L')):
            self.assertEqual(cells[coord].key['age_sa_band'], band, coord)
            self.assertNotIn('sa_band', cells[coord].key)
        _book, slab_block = self._parse(grid_slab_specs.SLAB_BOOK_HEALTH)
        slab_cells = _cells(slab_block)
        for row, band, shown in ((17, 'AGE_LT45_SA_GTE_10L', '15'),
                                 (18, 'AGE_45_59_SA_GTE_10L', '9'),
                                 (19, 'AGE_GT60_OR_SA_LT_10L', '3')):
            for col in 'DEFG':
                cell = slab_cells['%s%d' % (col, row)]
                self.assertEqual(cell.key['volume_rate_row'],
                                 'VROW_SBI_NI_UNITED')
                self.assertEqual(cell.key['age_sa_band'], band)
                # Row 19 below 10 lakh has two figures on the sheet: the
                # band stays on the cell, so that reading holds.
                self.assertEqual(cell.key['sa_band'], 'SA_GTE_10L')
                self.assertEqual(
                    grid_loader.displayed_rate(cell).normalize(),
                    Decimal(shown).normalize())
        other = [c for c in block.cells + slab_block.cells
                 if c.key['volume_rate_row'] != 'VROW_SBI_NI_UNITED']
        self.assertTrue(other)
        for cell in other:
            self.assertNotIn('age_sa_band', cell.key)

    def test_the_motor_sheet_lists_its_own_two_categories(self):
        _book, block = self._parse(grid_slab_specs.SLAB_BOOK_MOTOR)
        self.assertEqual([m.name for m in block.memberships],
                         ['motor_volume_category'])
        by_cat = {}
        for token, value, _where in block.memberships[0].entries:
            by_cat.setdefault(value, []).append(token)
        self.assertEqual(by_cat['CAT_A'], [
            'Go Digit', 'Tata', 'Kotak', 'Reliance', 'HDFC', 'ICICI',
            'Royal', 'Shriram', 'Bajaj', 'IndusInd', 'Zuno',
            'Universal Sompo'])
        self.assertEqual(by_cat['CAT_B'], [
            'Iffco Tokio', 'New India', 'United', 'Chola', 'Magma',
            'Future Generali', 'National'])
        for tokens in by_cat.values():
            for token in tokens:
                self.assertNotIn('CAT', token)

    def test_the_hidden_rows_and_columns_are_the_ones_pinned(self):
        spec = grid_slab_specs.VOLUME_BOOK_HEALTH
        path = _book_path(spec)
        if not os.path.exists(path):
            self.skipTest('client_data book not present')
        ws = openpyxl.load_workbook(path, data_only=True)['Health_Regular']
        state = grid_loader.sheet_shown_state(ws)
        hidden_rows = [r for r in range(1, 49)
                       if grid_loader.not_shown_reason(state, 'B%d' % r)]
        self.assertEqual(tuple(hidden_rows),
                         grid_slab_specs.VOLUME_HEALTH_HIDDEN_ROWS)
        hidden_cols = [c for c in 'BCDEFGHI'
                       if grid_loader.not_shown_reason(state, '%s7' % c)]
        self.assertEqual(tuple(hidden_cols),
                         grid_slab_specs.VOLUME_HEALTH_HIDDEN_COLUMNS)

    def test_naming_a_hidden_row_or_fresh_column_is_refused(self):
        """The shape can only name what the sheet shows: the hidden Tata
        AIG row (13% renewal) and the hidden Fresh column never load."""
        spec = dict(grid_slab_specs.VOLUME_BOOK_HEALTH)
        block = dict(spec['blocks'][0])
        block['tables'] = list(block['tables']) + [
            {'kind': 'row_matrix',
             'rows': {10: {'volume_rate_row': 'VROW_PREFERRED'}},
             'columns': {'E': {'business_type': 'RENEWAL',
                               'sa_band': 'SA_GTE_10L',
                               'commitment_slab': str(Slab.L2)}}},
            {'kind': 'row_matrix',
             'rows': {7: {'volume_rate_row': 'VROW_PREFERRED'}},
             'columns': {'C': {'business_type': 'FRESH',
                               'sa_band': 'SA_GTE_10L'},
                         'G': {'business_type': 'FRESH',
                               'sa_band': 'SA_LT_10L'}}}]
        spec['blocks'] = [block]
        _book, parsed = self._parse(spec, clean=False)
        refused = sorted(f.where for f in parsed.blocking
                         if f.code == 'cell_not_shown')
        self.assertEqual(refused, ['Health_Regular!C7', 'Health_Regular!E10',
                                   'Health_Regular!G7'])

    def test_volume_life_is_the_standard_85_life_block(self):
        """The all-lines volume book shows ONE sheet, Life_Grids, and it
        reads cell for cell as the pinned July 85% book."""
        from core import grid_parse_specs
        book, block = self._parse(grid_slab_specs.VOLUME_BOOK_LINES)
        self.assertEqual(
            tuple(s for s in book.sheets if s not in book.hidden_sheets),
            grid_slab_specs.VOLUME_LINES_SHOWN_SHEETS)
        self.assertEqual(block.sheet, 'Life_Grids')
        july_path = _book_path(grid_parse_specs.BOOK_85)
        if not os.path.exists(july_path):
            self.skipTest('client_data July book not present')
        july = grid_loader.parse_book(july_path, grid_parse_specs.BOOK_85)
        standard = next(b for b in july.blocks
                        if b.block_id == block.block_id)

        def shape(parsed):
            return sorted((c.source_cell, str(c.rate_pct),
                           c.display_decimals, sorted(c.key.items()))
                          for c in parsed.cells)
        self.assertEqual(len(block.cells), 216)
        self.assertEqual(shape(block), shape(standard))

    def test_health_fresh_cells_read_as_shown(self):
        book, block = self._parse(grid_slab_specs.SLAB_BOOK_HEALTH)
        self.assertEqual(
            len([c for c in block.cells
                 if c.key['sa_band'] == 'SA_GTE_10L']), 13 * 4)
        self.assertEqual(sorted(book.hidden_sheets),
                         sorted(s for s in book.sheets
                                if s != 'Partner Slab Grid'))
        cells = _cells(block)
        for coord, slab, shown in (('D6', Slab.NONE, '29.0'),
                                   ('E6', Slab.L2, '33.4'),
                                   ('F6', Slab.L5, '37.7'),
                                   ('G6', Slab.L10, '42.0'),
                                   ('E11', Slab.L2, '20.7'),
                                   ('G12', Slab.L10, '17.4')):
            cell = cells[coord]
            self.assertEqual(cell.key['commitment_slab'], str(slab))
            self.assertEqual(cell.key['business_type'], 'FRESH')
            self.assertEqual(cell.key['sa_band'], 'SA_GTE_10L')
            self.assertEqual(cell.display_decimals, 1)
            self.assertEqual(grid_loader.displayed_rate(cell),
                             Decimal(shown), coord)
        self.assertEqual(cells['E6'].rate_pct, Decimal('33.354'))

    def test_health_static_rows_carry_one_rate_at_every_slab(self):
        _book, block = self._parse(grid_slab_specs.SLAB_BOOK_HEALTH)
        cells = _cells(block)
        for row in grid_slab_specs.HEALTH_STATIC_ROWS:
            rates = {cells['%s%d' % (col, row)].rate_pct for col in 'DEFG'}
            self.assertEqual(len(rates), 1, row)
        rising = [cells['%s6' % col].rate_pct for col in 'DEFG']
        self.assertEqual(rising, sorted(rising))
        self.assertEqual(len(set(rising)), 4)

    def test_health_plain_rows_list_their_insurers(self):
        _book, block = self._parse(grid_slab_specs.SLAB_BOOK_HEALTH)
        entries = {(tok, val) for m in block.memberships
                   for tok, val, _w in m.entries}
        for insurer in ('Manipal Cigna', 'Iffco Tokio', 'Tata AIG', 'Raheja'):
            self.assertIn((insurer, 'VROW_PREFERRED'), entries)
        self.assertIn(('Niva Bupa', 'VROW_CLUSTER'), entries)
        self.assertIn(('IndusInd', 'VROW_CLUSTER'), entries)
        tokens = [tok for tok, _v in entries]
        self.assertEqual(len(tokens), len(set(tokens)),
                         'an insurer sits in one row only')

    def test_motor_cells_read_as_shown(self):
        _book, block = self._parse(grid_slab_specs.SLAB_BOOK_MOTOR)
        cells = _cells(block)
        cat_a = [c for c in block.cells
                 if c.key['volume_category'] == 'CAT_A']
        cat_b = [c for c in block.cells
                 if c.key['volume_category'] == 'CAT_B']
        self.assertEqual(len(cat_a), 18 * 4)
        self.assertEqual(len(cat_b), 12 * 4)     # six rows show a dash
        for coord, slab, shown in (('C7', Slab.NONE, '18.0'),
                                   ('D7', Slab.L2, '20.7'),
                                   ('F8', Slab.L10, '52.2'),
                                   ('K28', Slab.L10, '7.3'),
                                   ('H19', Slab.NONE, '0')):
            cell = cells[coord]
            self.assertEqual(cell.key['commitment_slab'], str(slab))
            self.assertEqual(
                grid_loader.displayed_rate(cell).normalize(),
                Decimal(shown).normalize(), coord)
        self.assertEqual(cells['C7'].basis, str(models.RateBasis.OD))
        self.assertEqual(cells['C8'].basis, str(models.RateBasis.NET))
        for row in (17, 18, 23, 24, 25, 26):
            self.assertNotIn('H%d' % row, cells)

    def test_motor_static_rows_carry_one_rate_at_every_slab(self):
        _book, block = self._parse(grid_slab_specs.SLAB_BOOK_MOTOR)
        cells = _cells(block)
        for row in grid_slab_specs.MOTOR_STATIC_ROWS:
            for cols in ('CDEF', 'HIJK'):
                rates = {cells['%s%d' % (c, row)].rate_pct for c in cols}
                self.assertEqual(len(rates), 1, (row, cols))

    def test_a_different_file_under_the_same_name_is_refused(self):
        spec = dict(grid_slab_specs.SLAB_BOOK_MOTOR)
        if not os.path.exists(_book_path(spec)):
            self.skipTest('client_data book not present')
        spec['md5'] = '0' * 32
        book = grid_loader.parse_book(_book_path(spec), spec)
        self.assertEqual([f.code for f in book.findings],
                         ['book_md5_mismatch'])
        self.assertEqual(book.blocks, [])


# ---------------------------------------------------------------------------
# Synthetic: a slab sheet through the unchanged loader, then priced
# ---------------------------------------------------------------------------

def _synthetic_sheet():
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = 'Partner Slab Grid'
    ws['B2'] = 'Partner Health Grid'
    ws['B5'] = 'Insurer / Group'
    for col, label in zip('DEFG', ('No', '2L', '5L', '10L')):
        ws['%s5' % col] = label
    ws['B6'] = 'Acme Health, Beta Health'
    ws['B7'] = 'Gamma Health'
    for row, values in ((6, (0.29, 0.33354, 0.376975, 0.420495)),
                        (7, (0.18, 0.206975, 0.234005, 0.261035))):
        for col, value in zip('DEFG', values):
            ws['%s%d' % (col, row)] = value
            ws['%s%d' % (col, row)].number_format = '0.0%'
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    return openpyxl.load_workbook(out, data_only=True)['Partner Slab Grid']


_SYNTHETIC_BLOCK = {
    'block_id': 'synthetic_health_slab', 'sheet': 'Partner Slab Grid',
    'product': H, 'title_cell': 'B2', 'expect_title': 'Partner Health Grid',
    'anchor_checks': [('B5', 'Insurer / Group'), ('D5', 'No'), ('G5', '10L')],
    'dimensions': {
        'volume_rate_row': {
            'match_kind': models.DimensionMatchKind.MEMBERSHIP,
            'source_ref': 'health_volume_row', 'weight': 4,
            'vocab': ['VROW_ONE', 'VROW_TWO']},
        'business_type': {'weight': 1, 'source_ref': 'business_type',
                          'vocab': ['FRESH', 'PORTABILITY', 'RENEWAL'],
                          'required': True},
        'commitment_slab': grid_slab_specs.COMMITMENT_SLAB_DIMENSION,
    },
    'tables': [{
        'kind': 'row_matrix',
        'rows': {6: {'volume_rate_row': 'VROW_ONE'},
                 7: {'volume_rate_row': 'VROW_TWO'}},
        'columns': grid_slab_specs._slab_columns(
            'DEFG', {'business_type': 'FRESH'}),
    }],
    'memberships': [{'name': 'health_volume_row', 'source_field': 'insurer',
                     'cells': {'B6': 'VROW_ONE', 'B7': 'VROW_TWO'}}],
}


class ListPrefixTests(SimpleTestCase):
    """A list cell that names its group first: the declared words come
    off, or the cell is refused."""

    def _block(self, text, prefix='CAT A -'):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'S'
        ws['B2'] = 'T'
        ws['C4'] = text
        ws['C7'] = 0.18
        ws['C7'].number_format = '0.0%'
        spec = {
            'block_id': 'b', 'sheet': 'S', 'product': M,
            'title_cell': 'B2', 'expect_title': 'T', 'anchor_checks': [],
            'dimensions': {'volume_category': {
                'match_kind': models.DimensionMatchKind.SCOPE,
                'source_ref': 'motor_volume_category', 'weight': 3,
                'group_weight': 1, 'vocab': ['CAT_A', 'CAT_B']}},
            'tables': [{'kind': 'row_matrix', 'rows': {7: {}},
                        'columns': {'C': {'volume_category': 'CAT_A'}}}],
            'memberships': [{'name': 'motor_volume_category',
                             'source_field': 'insurer',
                             'cells': {'C4': 'CAT_A'},
                             'strip_prefix': {'C4': prefix}}],
        }
        return grid_loader.parse_block(ws, spec)

    def test_the_declared_words_come_off_whatever_the_spacing(self):
        for text in ('CAT A - Go Digit, Tata', 'CAT A  -  Go Digit, Tata',
                     ' CAT A -Go Digit,Tata'):
            block = self._block(text)
            self.assertEqual(block.blocking, [], text)
            self.assertEqual([t for t, _v, _w in block.memberships[0].entries],
                             ['Go Digit', 'Tata'], text)

    def test_a_cell_without_the_declared_words_is_refused(self):
        for text in ('CAT B - Go Digit, Tata', 'Go Digit, Tata', None,
                     'CATA - Go Digit'):
            block = self._block(text)
            self.assertEqual([f.code for f in block.blocking],
                             ['membership_prefix_missing'], text)
            self.assertEqual(block.memberships[0].entries, [], text)

    def test_the_list_itself_is_never_rewritten(self):
        raw, found = grid_loader.strip_list_prefix(
            'CAT A  -  Royal  Sundaram, X', 'CAT A -')
        self.assertTrue(found)
        self.assertEqual(raw, 'Royal  Sundaram, X')
        self.assertEqual(grid_loader.strip_list_prefix('x', ''),
                         ('x', False))

    def test_a_cell_with_no_declared_prefix_reads_as_before(self):
        block = self._block('CAT A - Go Digit, Tata', prefix=None)
        self.assertEqual([t for t, _v, _w in block.memberships[0].entries],
                         ['CAT A - Go Digit', 'Tata'])


class VolumeShapeTests(SimpleTestCase):
    def test_three_shapes_one_slab(self):
        codes = [code for code, _label, _base in grid_slab_specs.VOLUME_SHAPES]
        self.assertEqual(codes,
                         ['VOLUME_HEALTH', 'VOLUME_MOTOR', 'VOLUME_LIFE'])
        for _code, _label, base in grid_slab_specs.VOLUME_SHAPES:
            self.assertEqual(base['slab_code'], 'VOL_85')
        self.assertTrue(grid_slab_specs.VOLUME_SLAB['is_volume'])

    def test_the_health_shape_is_the_two_halves_of_the_join(self):
        base = grid_slab_specs.VOLUME_SHAPE_HEALTH
        self.assertEqual(
            [(p['book'], p['block_id']) for p in base['parts']],
            list(grid_slab_specs.VOLUME_HEALTH_PARTS))
        self.assertEqual(base['join_block_id'],
                         grid_slab_specs.VOLUME_HEALTH_BLOCK_ID)
        self.assertEqual(len({p['key'] for p in base['parts']}), 2)

    def test_no_volume_layout_may_change_what_the_standard_grids_read(self):
        """Every volume layout is marked: grid_month_load refuses its draft
        when a list or band it brings differs from the month before."""
        for code, _label, base in grid_slab_specs.VOLUME_SHAPES:
            self.assertIs(base.get('keeps_shared_tables'), True, code)

    def test_the_volume_grid_type_lists_after_the_standard_ones(self):
        from core.management.commands import seed_partner_slabs
        standard = [spec['ordering'] for spec in seed_partner_slabs.SLABS]
        self.assertGreater(grid_slab_specs.VOLUME_SLAB['ordering'],
                           max(standard))


class SlabSheetThroughTheLoaderTests(TestCase):
    def setUp(self):
        seed_config(month=OCT)
        set_config()
        self.slab = volume_slab()
        self.partner = make_partner('Volume partner', self.slab)
        self.batch = make_batch()
        block = grid_loader.parse_block(_synthetic_sheet(), _SYNTHETIC_BLOCK)
        self.assertEqual(block.blocking, [])
        self.assertEqual(
            [f for f in grid_loader.lint_parsed_block(block, _SYNTHETIC_BLOCK)
             if f.severity == grid_loader.SEV_BLOCKING], [])
        version = grid_loader.persist_draft(
            block, _SYNTHETIC_BLOCK, self.slab, NOV,
            rate_repr=grid_loader.RATE_REPR_DISPLAYED)
        self.version = grid_loader.activate_version(version)
        self.seq = 0

    def add(self, net, insurer='Acme Health', product=H, plan_type='Fresh'):
        self.seq += 1
        return models.Policy.objects.create(
            policy_no='SLB-%04d' % self.seq, partner=self.partner,
            product=product, insurer=insurer, net_premium=Decimal(net),
            plan_type=plan_type, issue_date=date(2026, 11, 10),
            ingestion_batch=self.batch, source=models.PolicySource.UPLOAD)

    def test_the_loader_stores_the_slab_axis_and_the_shown_rate(self):
        cells = models.RateGridCell.objects.filter(version=self.version)
        self.assertEqual(cells.count(), 8)
        by_key = {(c.key['volume_rate_row'], c.key['commitment_slab']): c.rate
                  for c in cells}
        self.assertEqual(by_key[('VROW_ONE', 'SLAB_2L')], Decimal('33.4'))
        self.assertEqual(by_key[('VROW_TWO', 'SLAB_2L')], Decimal('20.7'))
        dim = models.RateDimension.objects.get(
            product=H, name='commitment_slab')
        self.assertEqual(dim.source_ref, volume_slabs.DIMENSION)
        self.assertEqual(dim.token_vocabulary, sorted(Slab.values))
        self.assertFalse(dim.is_required)

    def test_a_policy_prices_at_its_row_and_its_months_slab(self):
        self.add('300000', insurer='Road Motor', product=M)
        acme = self.add('250000', insurer='Acme Health')
        gamma = self.add('90000', insurer='Gamma Health')
        result = rate_resolver.resolve_rate(acme)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('33.4'))
        result = rate_resolver.resolve_rate(gamma)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('18.0'))
        # Beta shares Acme's ROW but is its own insurer: its own slab.
        beta = self.add('50000', insurer='Beta Health')
        self.assertEqual(rate_resolver.resolve_rate(beta).rate,
                         Decimal('29.0'))
        self.assertEqual(rate_resolver.resolve_rate(acme).rate,
                         Decimal('33.4'))

    def test_no_renewal_cell_was_loaded_so_a_renewal_holds(self):
        self.add('300000', insurer='Road Motor', product=M)
        self.add('250000')
        renewal = self.add('100000', plan_type='Renewal')
        self.assertTrue(rate_resolver.resolve_rate(renewal).is_hold)
