"""VOLUME-GRIDS-1: one grid version joined from blocks in two books.

  * SYNTHETIC, always run: a fresh-by-slab sheet and a renewal sheet are
    joined, go through the UNCHANGED lint / draft / activate steps as ONE
    version, and the resolver prices fresh at the month's slab and renewal
    at its own cell whatever the slab is. Every refusal is exercised.
  * THE REAL BOOKS, skipped where `client_data/` is absent: the volume
    health grid joins from its two files with nothing refused.
"""
import io
import os
from datetime import date
from decimal import Decimal

import openpyxl
from django.conf import settings
from django.test import SimpleTestCase, TestCase

from core import (grid_join, grid_loader, grid_slab_specs, models,
                  rate_resolver)
from core.tests_rate_resolver import seed_config
from core.tests_volume_slabs import (H, M, NOV, OCT, make_batch,
                                     make_partner, set_config, volume_slab)

Slab = models.CommitmentSlab
ROOT = os.path.dirname(str(settings.BASE_DIR))

_DIMENSIONS = {
    'volume_rate_row': {
        'match_kind': models.DimensionMatchKind.MEMBERSHIP,
        'source_ref': 'health_volume_row', 'weight': 4,
        'vocab': ['VROW_ONE', 'VROW_TWO']},
    'business_type': {'weight': 1, 'source_ref': 'business_type',
                      'vocab': ['FRESH', 'PORTABILITY', 'RENEWAL'],
                      'required': True},
    'commitment_slab': grid_slab_specs.COMMITMENT_SLAB_DIMENSION,
}

_FRESH_SPEC = {
    'block_id': 'fresh_half', 'sheet': 'Slab', 'product': H,
    'title_cell': 'B2', 'expect_title': 'Partner Health Grid',
    'dimensions': _DIMENSIONS,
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

_RENEWAL_SPEC = {
    'block_id': 'renewal_half', 'sheet': 'Renewal', 'product': H,
    'title_cell': 'B2', 'expect_title': 'Partner Health Grid',
    'dimensions': _DIMENSIONS,
    'tables': [{
        'kind': 'row_matrix',
        'rows': {7: {'volume_rate_row': 'VROW_ONE'},
                 8: {'volume_rate_row': 'VROW_TWO'}},
        'columns': {'D': {'business_type': 'PORTABILITY'},
                    'E': {'business_type': 'RENEWAL'}},
    }],
    'memberships': [{'name': 'health_volume_row', 'source_field': 'insurer',
                     'cells': {'B7': 'VROW_ONE', 'B8': 'VROW_TWO'}}],
}


def _sheets(renewal_row_8='Gamma Health'):
    wb = openpyxl.Workbook()
    slab = wb.active
    slab.title = 'Slab'
    slab['B2'] = 'Partner Health Grid'
    slab['B6'] = 'Acme Health, Beta Health'
    slab['B7'] = 'Gamma Health'
    for row, values in ((6, (0.29, 0.33354, 0.376975, 0.420495)),
                        (7, (0.18, 0.206975, 0.234005, 0.261035))):
        for col, value in zip('DEFG', values):
            slab['%s%d' % (col, row)] = value
            slab['%s%d' % (col, row)].number_format = '0.0%'
    renewal = wb.create_sheet('Renewal')
    renewal['B2'] = 'Partner Health Grid'
    renewal['B7'] = 'Acme Health,Beta Health'
    renewal['B8'] = renewal_row_8
    for row, (port, ren) in ((7, (0, 0.1214285)), (8, (0, 0.1275))):
        renewal['D%d' % row] = port
        renewal['E%d' % row] = ren
        for col in 'DE':
            renewal['%s%d' % (col, row)].number_format = '0%'
    out = io.BytesIO()
    wb.save(out)
    out.seek(0)
    book = openpyxl.load_workbook(out, data_only=True)
    return book['Slab'], book['Renewal']


def _halves(renewal_spec=_RENEWAL_SPEC, **sheet_args):
    slab_ws, renewal_ws = _sheets(**sheet_args)
    return [(grid_loader.parse_block(slab_ws, _FRESH_SPEC), _FRESH_SPEC),
            (grid_loader.parse_block(renewal_ws, renewal_spec),
             renewal_spec)]


def _codes(block):
    return sorted({f.code for f in block.blocking})


class JoinRefusalTests(SimpleTestCase):
    def test_two_clean_halves_make_one_block(self):
        block, spec = grid_join.join_parsed_blocks('joined', _halves())
        self.assertTrue(block.parsed)
        self.assertEqual(block.blocking, [])
        self.assertEqual(len(block.cells), 8 + 4)
        self.assertEqual(block.sheet, 'Slab + Renewal')
        self.assertEqual(sorted(spec['dimensions']), sorted(_DIMENSIONS))
        self.assertEqual(len(block.memberships), 1)
        tokens = [t for t, _v, _w in block.memberships[0].entries]
        self.assertEqual(sorted(tokens),
                         ['Acme Health', 'Beta Health', 'Gamma Health'])
        self.assertEqual(
            [f for f in grid_loader.lint_parsed_block(block, spec)
             if f.severity == grid_loader.SEV_BLOCKING], [])

    def test_a_rate_key_in_both_halves_is_refused(self):
        twice = dict(_RENEWAL_SPEC, tables=[{
            'kind': 'row_matrix',
            'rows': {7: {'volume_rate_row': 'VROW_ONE'}},
            'columns': {'E': {'business_type': 'FRESH',
                              'commitment_slab': str(Slab.NONE)}},
        }])
        block, _spec = grid_join.join_parsed_blocks(
            'joined', _halves(renewal_spec=twice))
        self.assertFalse(block.parsed)
        self.assertEqual(_codes(block), ['join_duplicate_key'])
        self.assertIn('Slab!D6', block.blocking[0].message)
        self.assertIn('Renewal!E7', block.blocking[0].message)

    def test_an_insurer_in_two_rows_across_the_books_is_refused(self):
        block, _spec = grid_join.join_parsed_blocks(
            'joined', _halves(renewal_row_8='Gamma Health, Beta Health'))
        self.assertFalse(block.parsed)
        self.assertEqual(_codes(block), ['join_membership_conflict'])
        self.assertIn('Beta Health', block.blocking[0].message)

    def test_a_half_that_was_refused_refuses_the_join(self):
        moved = dict(_RENEWAL_SPEC, expect_title='Some Other Grid')
        block, spec = grid_join.join_parsed_blocks(
            'joined', _halves(renewal_spec=moved))
        self.assertFalse(block.parsed)
        self.assertIn('join_part_not_clean', _codes(block))
        self.assertIn('title_mismatch', _codes(block))

    def test_halves_of_two_products_are_refused(self):
        motor = dict(_RENEWAL_SPEC, product=M)
        block, _spec = grid_join.join_parsed_blocks(
            'joined', _halves(renewal_spec=motor))
        self.assertFalse(block.parsed)
        self.assertEqual(_codes(block), ['join_product_mismatch'])

    def test_a_dimension_declared_two_ways_is_refused(self):
        other = dict(_DIMENSIONS)
        other['business_type'] = dict(_DIMENSIONS['business_type'],
                                      required=False)
        block, _spec = grid_join.join_parsed_blocks(
            'joined', _halves(renewal_spec=dict(_RENEWAL_SPEC,
                                                dimensions=other)))
        self.assertFalse(block.parsed)
        self.assertEqual(_codes(block), ['join_dimension_conflict'])

    def test_one_block_is_not_a_join(self):
        with self.assertRaises(ValueError):
            grid_join.join_parsed_blocks('joined', _halves()[:1])


class JoinedGridThroughTheLoaderTests(TestCase):
    """The joined block is ONE version: fresh by slab, renewal slab-free."""

    def setUp(self):
        seed_config(month=OCT)
        self.slab = volume_slab()
        self.partner = make_partner('Volume partner', self.slab)
        self.batch = make_batch()
        block, spec = grid_join.join_parsed_blocks('joined', _halves())
        version = grid_loader.persist_draft(
            block, spec, self.slab, NOV,
            rate_repr=grid_loader.RATE_REPR_DISPLAYED)
        self.version = grid_loader.activate_version(version)
        self.seq = 0

    def add(self, net, insurer='Acme Health', product=H, plan_type='Fresh'):
        self.seq += 1
        return models.Policy.objects.create(
            policy_no='JOIN-%04d' % self.seq, partner=self.partner,
            product=product, insurer=insurer, net_premium=Decimal(net),
            plan_type=plan_type, issue_date=date(2026, 11, 10),
            ingestion_batch=self.batch, source=models.PolicySource.UPLOAD)

    def test_both_halves_sit_in_one_active_version(self):
        versions = models.RateGridVersion.objects.filter(
            product=H, partner_slab=self.slab, effective_month=NOV)
        self.assertEqual([v.status for v in versions],
                         [models.GridVersionStatus.ACTIVE])
        cells = models.RateGridCell.objects.filter(version=self.version)
        self.assertEqual(cells.count(), 12)
        with_slab = [c for c in cells if 'commitment_slab' in c.key]
        self.assertEqual(len(with_slab), 8)
        self.assertEqual(
            {c.key['business_type'] for c in cells
             if 'commitment_slab' not in c.key},
            {'PORTABILITY', 'RENEWAL'})

    def test_fresh_reads_the_slab_and_renewal_does_not(self):
        set_config()
        self.add('300000', insurer='Road Motor', product=M)
        fresh = self.add('250000')
        renewal = self.add('100000', plan_type='Renewal')
        gamma_renewal = self.add('100000', insurer='Gamma Health',
                                 plan_type='Renewal')
        result = rate_resolver.resolve_rate(fresh)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('33.4'))
        result = rate_resolver.resolve_rate(renewal)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('12'))
        # 12.75 shows as 13 at the sheet's own 0% format (D-08).
        self.assertEqual(rate_resolver.resolve_rate(gamma_renewal).rate,
                         Decimal('13'))

    def test_renewal_prices_while_the_slab_is_not_known(self):
        """No volume settings: fresh holds, renewal still has its cell."""
        fresh = self.add('250000')
        renewal = self.add('100000', plan_type='Renewal')
        self.assertTrue(rate_resolver.resolve_rate(fresh).is_hold)
        result = rate_resolver.resolve_rate(renewal)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('12'))

    def test_a_refused_join_never_becomes_a_draft(self):
        block, spec = grid_join.join_parsed_blocks(
            'joined', _halves(renewal_row_8='Gamma Health, Beta Health'))
        with self.assertRaises(ValueError):
            grid_loader.persist_draft(
                block, spec, self.slab, date(2026, 12, 1),
                rate_repr=grid_loader.RATE_REPR_DISPLAYED)
        self.assertFalse(models.RateGridVersion.objects.filter(
            effective_month=date(2026, 12, 1)).exists())


class RealVolumeHealthJoinTests(SimpleTestCase):
    """The client's two health files. Skipped on a checkout without them."""

    def _path(self, spec):
        return os.path.join(ROOT, *spec['path_rel'].split('/'))

    def test_the_volume_health_grid_joins_from_its_two_files(self):
        for spec, _part in grid_slab_specs.VOLUME_HEALTH_PARTS:
            if not os.path.exists(self._path(spec)):
                self.skipTest('client_data book not present: %s'
                              % spec['path_rel'])
        block, spec, books = grid_join.parse_and_join(
            grid_slab_specs.VOLUME_HEALTH_BLOCK_ID,
            grid_slab_specs.VOLUME_HEALTH_PARTS, self._path)
        for book in books:
            self.assertEqual([f for f in book.findings
                              if f.severity == grid_loader.SEV_BLOCKING], [])
        self.assertEqual(block.blocking, [], block.blocking)
        self.assertTrue(block.parsed)
        self.assertEqual(len(block.cells), 92 + 48)
        self.assertEqual(
            [f for f in grid_loader.lint_parsed_block(block, spec)
             if f.severity == grid_loader.SEV_BLOCKING], [])
        rows = {}
        for token, member_value, _where in block.memberships[0].entries:
            rows.setdefault(member_value, set()).add(token)
        # The two books spell two insurers differently; same row each.
        self.assertLessEqual({'Niva Bupa', 'NivaBupa'}, rows['VROW_CLUSTER'])
        self.assertLessEqual({'Bajaj Allianz', 'Bajaj Allianze'},
                             rows['VROW_BAJAJ_ALLIANZ'])
        self.assertIn('Tata AIG', rows['VROW_PREFERRED'])

    def test_a_book_that_fails_its_pin_refuses_the_join(self):
        slab_book, part = grid_slab_specs.VOLUME_HEALTH_PARTS[0]
        if not os.path.exists(self._path(slab_book)):
            self.skipTest('client_data book not present')
        wrong = dict(slab_book, md5='0' * 32)
        parts = ((wrong, part),) + grid_slab_specs.VOLUME_HEALTH_PARTS[1:]
        if not os.path.exists(self._path(parts[1][0])):
            self.skipTest('client_data book not present')
        block, _spec, _books = grid_join.parse_and_join(
            'joined', parts, self._path)
        self.assertFalse(block.parsed)
        codes = {f.code for f in block.blocking}
        self.assertIn('book_md5_mismatch', codes)
        self.assertIn('join_part_not_clean', codes)
