"""M2 referral-grid behavior tests (Sprint 2). Runs in the preship gate.

Proves: rate-cell upload with archive-and-supersede versioning; strict
validation (unresolved insurer / negative rate / unknown product|type
rejected, never stored); insurer canonicalisation ties the grid to policies;
and that the resolution PREVIEW delegates to the blessed engine (so it can
never diverge from the real calc). The engine is not modified (seam (a)).
"""
import io
from datetime import date
from decimal import Decimal

import openpyxl
from django.test import TestCase

from core import grids, models
from core.tests_ingestion import seed_insurer, seed_partner


def cell(product='Health', segment='Retail',
         insurer='Acme General Insurance Ltd', partner_type='Type 1',
         band='', rate='15'):
    return dict(product=product, segment=segment, insurer=insurer,
                partner_type=partner_type, sum_insured_band=band, rate=rate)


def make_policy(insurer_name, partner, product=models.ProductLine.HEALTH,
                segment='Retail', issue=date(2026, 5, 15), policy_no='GP1'):
    return models.Policy.objects.create(
        policy_no=policy_no, partner=partner, product=product,
        segment=segment, insurer=insurer_name,
        net_premium=Decimal('10000.00'), issue_date=issue,
        source=models.PolicySource.UPLOAD)


MONTH = date(2026, 5, 1)


class GridUploadTests(TestCase):
    def setUp(self):
        self.insurer = seed_insurer()

    def test_insert_new_cell(self):
        rep = grids.upload_grid([cell(rate='15')], MONTH)
        self.assertEqual(rep['inserted'], 1)
        self.assertEqual(models.RateGrid.objects.filter(
            is_archived=False).count(), 1)

    def test_supersede_archives_old_inserts_new(self):
        grids.upload_grid([cell(rate='15')], MONTH)
        rep = grids.upload_grid([cell(rate='18')], MONTH)
        self.assertEqual(rep['superseded'], 1)
        self.assertEqual(rep['inserted'], 1)
        self.assertEqual(models.RateGrid.objects.count(), 2)
        active = models.RateGrid.objects.filter(is_archived=False)
        self.assertEqual(active.count(), 1)
        self.assertEqual(active.get().rate, Decimal('18.0000'))

    def test_same_rate_is_unchanged_noop(self):
        grids.upload_grid([cell(rate='15')], MONTH)
        rep = grids.upload_grid([cell(rate='15')], MONTH)
        self.assertEqual(rep['unchanged'], 1)
        self.assertEqual(rep['inserted'], 0)
        self.assertEqual(models.RateGrid.objects.count(), 1)

    def test_new_effective_month_is_a_new_version(self):
        grids.upload_grid([cell(rate='15')], date(2026, 5, 1))
        grids.upload_grid([cell(rate='16')], date(2026, 6, 1))
        # Both active - different version keys, no supersede.
        self.assertEqual(models.RateGrid.objects.filter(
            is_archived=False).count(), 2)

    def test_unresolved_insurer_rejected_not_stored(self):
        rep = grids.upload_grid([cell(insurer='Unknown Ins')], MONTH)
        self.assertEqual(rep['inserted'], 0)
        self.assertEqual(len(rep['rejected']), 1)
        self.assertIn('insurer', rep['rejected'][0][1].lower())
        self.assertEqual(models.RateGrid.objects.count(), 0)

    def test_negative_rate_rejected(self):
        rep = grids.upload_grid([cell(rate='-5')], MONTH)
        self.assertEqual(rep['inserted'], 0)
        self.assertIn('negative', rep['rejected'][0][1].lower())
        self.assertEqual(models.RateGrid.objects.count(), 0)

    def test_unknown_product_and_type_rejected(self):
        rep = grids.upload_grid(
            [cell(product='Crop'), cell(partner_type='Type 9')], MONTH)
        self.assertEqual(rep['inserted'], 0)
        self.assertEqual(len(rep['rejected']), 2)

    def test_duplicate_version_key_in_one_upload_rejected(self):
        rep = grids.upload_grid([cell(rate='15'), cell(rate='16')], MONTH)
        self.assertEqual(rep['inserted'], 1)
        self.assertEqual(len(rep['rejected']), 1)
        self.assertIn('duplicate version key',
                      rep['rejected'][0][1].lower())

    def test_malformed_cell_rejected_not_crash(self):
        rep = grids.upload_grid(['not-a-dict', 123], MONTH)
        self.assertEqual(rep['inserted'], 0)
        self.assertEqual(len(rep['rejected']), 2)
        self.assertEqual(models.RateGrid.objects.count(), 0)

    def test_alias_insurer_stored_as_canonical(self):
        models.InsurerAlias.objects.create(
            insurer=self.insurer, raw_name='Acme Genl')
        grids.upload_grid([cell(insurer='Acme Genl', rate='15')], MONTH)
        stored = models.RateGrid.objects.get()
        self.assertEqual(stored.insurer, 'Acme General Insurance Ltd')


class GridParseTests(TestCase):
    def _grid_xlsx(self, rows):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.append(['Product', 'Segment', 'Insurer', 'Partner Type',
                   'Sum Insured Band', 'Rate'])
        for r in rows:
            ws.append(r)
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return buf

    def test_parse_maps_canonical_columns(self):
        buf = self._grid_xlsx([
            ['Health', 'Retail', 'Acme', 'Type 1', '>10L', 15],
            ['Life', 'Retail', 'Acme', 'Type 2', '', 20]])
        cells = grids.parse_grid_workbook(buf)
        self.assertEqual(len(cells), 2)
        self.assertEqual(cells[0]['product'], 'Health')
        self.assertEqual(cells[0]['rate'], 15)
        self.assertEqual(cells[0]['sum_insured_band'], '>10L')


class ResolvePreviewTests(TestCase):
    """PAY-9 / AUD-P6-003. These tests used to assert the LEGACY flat-table
    answer as THE answer - which is exactly how the screen came to report HOLD
    for all 35 policies the engine prices. The top-level verdict is now the
    real resolver's; the legacy read is asserted where it belongs, under
    `legacy`, because the M2 upload screen still manages that table."""

    def setUp(self):
        self.insurer = seed_insurer()
        self.partner = seed_partner()

    def _grid(self, rate='15', month=MONTH, band=''):
        return models.RateGrid.objects.create(
            product=models.ProductLine.HEALTH, segment='Retail',
            insurer=self.insurer.canonical_name,
            partner_type=models.PartnerType.TYPE_1,
            sum_insured_band=band, rate=Decimal(rate), effective_month=month)

    def test_the_top_level_answer_is_the_engines_resolver(self):
        self._grid('15')
        policy = make_policy(self.insurer.canonical_name, self.partner)
        out = grids.resolve_rate_preview(policy)
        self.assertIn('resolver', out['source'])
        # No D2 grid version + no slab here, so the ENGINE holds - and says
        # WHY in its own words, with a category. The legacy table's cheerful
        # 'RESOLVED 15%' is no longer allowed to stand in for that.
        self.assertEqual(out['status'], 'HOLD')
        self.assertTrue(out['hold_category'])
        self.assertIn('slab', out['reason'].lower())

    def test_the_legacy_table_is_still_readable_but_named(self):
        self._grid('15')
        policy = make_policy(self.insurer.canonical_name, self.partner)
        out = grids.resolve_rate_preview(policy)['legacy']
        self.assertEqual(out['status'], 'RESOLVED')
        self.assertEqual(out['rate'], Decimal('15.0000'))
        self.assertIn('NOT the money path', out['source'])

    def test_legacy_hold_when_no_grid(self):
        policy = make_policy(self.insurer.canonical_name, self.partner)
        out = grids.resolve_rate_preview(policy)['legacy']
        self.assertEqual(out['status'], 'HOLD')
        self.assertIn('no active referral', out['reason'].lower())

    def test_legacy_hold_when_ambiguous(self):
        self._grid('15', band='<10L')
        self._grid('17', band='>10L')
        policy = make_policy(self.insurer.canonical_name, self.partner)
        out = grids.resolve_rate_preview(policy)['legacy']
        self.assertEqual(out['status'], 'HOLD')
        self.assertIn('ambiguous', out['reason'].lower())

    def test_hold_when_no_date(self):
        policy = make_policy(self.insurer.canonical_name, self.partner,
                             issue=None)
        out = grids.resolve_rate_preview(policy)
        self.assertEqual(out['status'], 'HOLD')
        self.assertIn('date', out['reason'].lower())
        self.assertIn('date', out['legacy']['reason'].lower())

    def test_alias_grid_and_canonical_policy_resolve_on_the_legacy_table(self):
        # Grid uploaded under an alias spelling, policy carries canonical -
        # both canonicalise to the same string, so resolution succeeds.
        models.InsurerAlias.objects.create(
            insurer=self.insurer, raw_name='Acme Genl')
        grids.upload_grid([cell(insurer='Acme Genl', rate='15')], MONTH)
        policy = make_policy(self.insurer.canonical_name, self.partner)
        out = grids.resolve_rate_preview(policy)
        self.assertEqual(out['legacy']['status'], 'RESOLVED')
