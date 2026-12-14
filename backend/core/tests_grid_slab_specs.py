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
            seen = [frag['commitment_slab']
                    for frag in block['tables'][0]['columns'].values()]
            self.assertEqual(sorted(set(seen)), sorted(Slab.values))
            self.assertEqual(
                block['dimensions']['commitment_slab']['source_ref'],
                volume_slabs.DIMENSION)

    def test_the_slab_books_are_not_loadable_shapes_yet(self):
        """G6 / G8 / G9 are open: nothing may reach the Grid Loads screen."""
        from core import grid_parse_specs
        listed = [base for _c, _l, base in grid_parse_specs.DECLARED_SHAPES]
        listed += list(grid_parse_specs.REAL_BOOKS)
        for spec in grid_slab_specs.SLAB_BOOKS:
            self.assertNotIn(spec, listed)
            self.assertNotIn(spec['md5'], [b.get('md5') for b in listed])

    def test_health_rows_do_not_reuse_the_standard_row_table(self):
        block = grid_slab_specs.SLAB_BOOK_HEALTH['blocks'][0]
        self.assertNotIn('rate_row', block['dimensions'])
        self.assertEqual([m['name'] for m in block['memberships']],
                         ['health_volume_row'])

    def test_motor_car_comprehensive_is_paid_on_od(self):
        """D-03: the vehicle matrix decides the basis, not a grid note."""
        rows = grid_slab_specs.SLAB_BOOK_MOTOR['blocks'][0]['tables'][0]['rows']
        self.assertEqual(rows[7]['_basis'], str(models.RateBasis.OD))
        self.assertEqual({r['_basis'] for n, r in rows.items() if n != 7},
                         {str(models.RateBasis.NET)})


class RealSlabBookTests(SimpleTestCase):
    """Against the client's two books. Skipped on a checkout without them."""

    def _parse(self, spec):
        path = _book_path(spec)
        if not os.path.exists(path):
            self.skipTest('client_data book not present: %s'
                          % spec['path_rel'])
        book = grid_loader.parse_book(path, spec)
        blocking = [f for f in book.findings
                    if f.severity == grid_loader.SEV_BLOCKING]
        self.assertEqual(blocking, [])
        block = book.blocks[0]
        self.assertEqual(block.blocking, [], block.blocking)
        self.assertTrue(block.parsed)
        return book, block

    def test_health_fresh_cells_read_as_shown(self):
        book, block = self._parse(grid_slab_specs.SLAB_BOOK_HEALTH)
        self.assertEqual(len(block.cells), 13 * 4)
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
