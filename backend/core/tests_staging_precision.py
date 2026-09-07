"""AUD-G1-002 + AUD-C7-001 (s107 follow-on 45): what the staging row STORES
for a money cell, and AUD-C3-002 branch (b): an 'identical' pair that
differs in a column no layout maps.

PRECISION. Django 5.2 does not quantize a DecimalField on write and SQLite
keeps the column as REAL, so the client's float tail (422281.355932203) was
stored as-is; the ORM's read converter showed 2dp (HALF_EVEN) and a raw
reader saw the tail. Now every money cell is quantized ONCE at the
staging-row build, ROUND_HALF_UP (D-06). Proven by reading the column RAW
through a cursor - the ORM read is exactly what hid the defect.

UNMAPPED DIFFERENCE. B6894857 arrived twice for two customers, identical in
every mapped field (customer_name is deliberately unmapped - OQ-9), and read
DUPLICATE. A same-key pair whose unmapped source cells differ is now HELD,
naming the column; identical cells stay DUPLICATE; a header only one side
carries is not a difference.

Fixtures SYNTHETIC in-memory workbooks.
"""
from datetime import date
from decimal import Decimal

from django.db import connection
from django.test import TestCase

from core import ingestion, models
from core.tests_ingestion import (STD_HEADERS, STD_MAP, build_xlsx,
                                  make_template, row, seed_insurer,
                                  seed_partner, stage)


def raw_money(table, pk, column):
    """The column as the DATABASE holds it, bypassing the ORM converter."""
    with connection.cursor() as cur:
        cur.execute('SELECT %s FROM %s WHERE id = %%s' % (column, table), [pk])
        value = cur.fetchone()[0]
    return None if value is None else Decimal(str(value))


class StoredMoneyPrecisionTests(TestCase):
    def setUp(self):
        seed_insurer()
        seed_partner()

    def test_the_float_tail_is_rounded_at_the_staging_row(self):
        batch = stage([row(policy_no='P-1', net='422281.355932203',
                           si='500000.004')])
        r = batch.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertEqual(r.net_premium, Decimal('422281.36'))
        self.assertEqual(raw_money('core_ingestionrow', r.pk, 'net_premium'),
                         Decimal('422281.36'))
        self.assertEqual(raw_money('core_ingestionrow', r.pk, 'sum_insured'),
                         Decimal('500000.00'))
        # The source cell keeps its own precision - provenance, untouched.
        self.assertIn('422281.355932203', str(r.raw))

    def test_the_rounding_mode_is_half_up_not_the_converters_half_even(self):
        # D-06: a half-paisa rounds UP. The read converter alone gave 100.00.
        batch = stage([row(policy_no='P-2', net='100.005')])
        r = batch.rows.get()
        self.assertEqual(raw_money('core_ingestionrow', r.pk, 'net_premium'),
                         Decimal('100.01'))
        self.assertEqual(r.net_premium, Decimal('100.01'))

    def test_absent_stays_absent(self):
        batch = stage([row(policy_no='P-3', si='')])
        r = batch.rows.get()
        self.assertIsNone(r.sum_insured)
        self.assertIsNone(raw_money('core_ingestionrow', r.pk, 'sum_insured'))

    def test_the_policy_inherits_the_stored_2dp(self):
        # A half-paisa on purpose (the refuter's funnel: 422281.3559 rounds
        # the same either way, so the ORM read alone passed this test).
        batch = stage([row(policy_no='P-4', net='100.005')])
        ingestion.consolidate_batch(batch)
        policy = models.Policy.objects.get(policy_no='P-4')
        self.assertEqual(raw_money('core_policy', policy.pk, 'net_premium'),
                         Decimal('100.01'))

    def test_an_exact_re_upload_of_a_half_paisa_cell_is_a_duplicate(self):
        # Semantics pin: the same cell twice is the same value. Carried by
        # _store_money (both sides are 2dp before any signature is built);
        # _sig_money's own mode is inert here - refuter round 2 proved it
        # by patching it back to HALF_EVEN with every test still green.
        first = stage([row(policy_no='P-6', net='100.005')])
        ingestion.consolidate_batch(first)
        again = stage([row(policy_no='P-6', net='100.005')])
        self.assertEqual(again.rows.get().status,
                         models.IngestionRowStatus.DUPLICATE)

    def test_a_sub_paise_re_upload_is_still_a_duplicate_and_a_paisa_is_not(self):
        # The s59 comparison semantics survive the write-time quantize.
        first = stage([row(policy_no='P-5', net='422281.355932203')])
        ingestion.consolidate_batch(first)
        again = stage([row(policy_no='P-5', net='422281.36')])
        self.assertEqual(again.rows.get().status,
                         models.IngestionRowStatus.DUPLICATE)
        moved = stage([row(policy_no='P-5', net='422281.37')])
        self.assertEqual(moved.rows.get().status,
                         models.IngestionRowStatus.HELD)


EXTRA_HEADERS = STD_HEADERS + ['Customer Name']


def wide_stage(data_rows, headers=EXTRA_HEADERS):
    """A batch staged from a workbook carrying an UNMAPPED column (the
    template maps STD_MAP only, so 'Customer Name' is read by nothing)."""
    template = make_template()
    batch = models.IngestionBatch.objects.create(
        cycle_month=date(2026, 5, 1), source=models.PolicySource.UPLOAD,
        source_template=template)
    ingestion.ingest_workbook(batch, build_xlsx(data_rows, headers=headers))
    return batch


class UnmappedDifferenceTests(TestCase):
    def setUp(self):
        seed_insurer()
        seed_partner()

    def test_two_customers_on_one_number_are_held_not_called_identical(self):
        batch = wide_stage([
            row(policy_no='B6894857', net='762') + ['SAROJ GUPTA'],
            row(policy_no='B6894857', net='762') + ['Balmukund Agarwal '],
        ])
        got = {r.source_row_number: r for r in batch.rows.all()}
        self.assertEqual(got[2].status, models.IngestionRowStatus.VALID)
        self.assertEqual(got[3].status, models.IngestionRowStatus.HELD)
        self.assertIn('Customer Name', got[3].reason)
        self.assertIn('row 2 in this batch', got[3].reason)
        self.assertIn('AUD-C3-002', got[3].reason)

    def test_identical_cells_stay_a_duplicate(self):
        batch = wide_stage([
            row(policy_no='DUP-1') + ['ASHWINI SURVE'],
            row(policy_no='DUP-1') + ['  ashwini   surve'],   # spacing/case
        ])
        statuses = sorted(r.status for r in batch.rows.all())
        self.assertEqual(statuses, [models.IngestionRowStatus.DUPLICATE,
                                    models.IngestionRowStatus.VALID])

    def test_against_an_existing_policy_the_difference_is_held_too(self):
        first = wide_stage([row(policy_no='EX-1') + ['SAROJ GUPTA']])
        ingestion.consolidate_batch(first)
        second = wide_stage([row(policy_no='EX-1') + ['Balmukund Agarwal']])
        r = second.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertIn('existing policy EX-1', r.reason)
        self.assertIn('Customer Name', r.reason)

    def test_a_header_only_one_side_carries_is_not_a_difference(self):
        first = wide_stage([row(policy_no='EX-2')], headers=STD_HEADERS)
        ingestion.consolidate_batch(first)
        second = wide_stage([row(policy_no='EX-2') + ['SAROJ GUPTA']])
        self.assertEqual(second.rows.get().status,
                         models.IngestionRowStatus.DUPLICATE)

    def test_a_column_one_layout_maps_is_not_unmapped_on_either_side(self):
        # The refuter's trap: the 25-Aug layout reads the partner from
        # 'Partner Name Cleaned' and leaves 'Partner Name' (the raw spelling)
        # unread, while the July layout read 'Partner Name'. Comparing a
        # July-loaded policy against a 25-Aug row must not call that column
        # an unmapped difference - only columns NEITHER layout maps count.
        july = stage([row(policy_no='XL-1', partner='Bright Referrals')])
        ingestion.consolidate_batch(july)
        aug_map = dict(STD_MAP)
        aug_map['partner'] = 'Partner Cleaned'
        template = make_template(column_map=aug_map)
        batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 5, 1), source=models.PolicySource.UPLOAD,
            source_template=template)
        data = row(policy_no='XL-1', partner='bright refs')      # raw spelling
        ingestion.ingest_workbook(
            batch, build_xlsx([data + ['Bright Referrals']],
                              headers=STD_HEADERS + ['Partner Cleaned']))
        r = batch.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.DUPLICATE,
                         r.reason)

    def test_a_column_some_tracked_layout_maps_is_never_unmapped(self):
        # Refuter round 2: under the 25-Aug layout the raw partner spelling
        # ('Partner Name', which the JULY layout reads) is left unread; two
        # listings of one policy differing only in that cell must not read
        # as an unmapped difference - the column IS a mapped value.
        batch = wide_stage([
            row(policy_no='TL-1') + ['XLNC'],
            row(policy_no='TL-1') + ['XLNC PVT LTD'],
        ], headers=STD_HEADERS + ['Partner Name'])
        statuses = sorted(r.status for r in batch.rows.all())
        self.assertEqual(statuses, [models.IngestionRowStatus.DUPLICATE,
                                    models.IngestionRowStatus.VALID])

    def test_revalidation_refuses_a_batch_whose_layout_was_edited(self):
        # Refuter round 2's trap: capture the differing column in the layout
        # and press re-validate - the staged fields were parsed under the
        # OLD layout, so the HELD pair would re-read as DUPLICATE. Refused;
        # the file is uploaded again under the new layout.
        batch = wide_stage([
            row(policy_no='B6894857', net='762') + ['SAROJ GUPTA'],
            row(policy_no='B6894857', net='762') + ['Balmukund Agarwal'],
        ])
        held = batch.rows.get(status=models.IngestionRowStatus.HELD)
        self.assertIn('Customer Name', held.reason)
        self.assertEqual(batch.layout_snapshot, STD_MAP)
        template = batch.source_template
        template.column_map = dict(STD_MAP, customer_name='Customer Name')
        template.save(update_fields=['column_map'])
        with self.assertRaises(ValueError) as ctx:
            ingestion.revalidate_batch(batch)
        self.assertIn('Upload the file again', str(ctx.exception))
        held.refresh_from_db()
        self.assertEqual(held.status, models.IngestionRowStatus.HELD)

    def test_a_blank_against_a_filled_cell_is_not_a_difference_yet(self):
        # Stated residual (dossier Q5): a blank cell is dropped from the
        # comparison, so this pair still reads DUPLICATE - the pre-45 verdict.
        batch = wide_stage([
            row(policy_no='BL-1') + [''],
            row(policy_no='BL-1') + ['SAROJ GUPTA'],
        ])
        statuses = sorted(r.status for r in batch.rows.all())
        self.assertEqual(statuses, [models.IngestionRowStatus.DUPLICATE,
                                    models.IngestionRowStatus.VALID])

    def test_a_number_compares_by_value(self):
        batch = wide_stage([
            row(policy_no='NUM-1') + [12446.44],
            row(policy_no='NUM-1') + ['12446.440'],
        ])
        statuses = sorted(r.status for r in batch.rows.all())
        self.assertEqual(statuses, [models.IngestionRowStatus.DUPLICATE,
                                    models.IngestionRowStatus.VALID])
