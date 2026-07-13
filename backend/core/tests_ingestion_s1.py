"""S-1 (pre-bless groundwork sprint): grid-resolution fields at ingestion.

GAP-S2g. Pinned in writing (finance 2026-07-11, approved 2026-07-13):
1.3 - vehicle type keys the motor OD/TP basis matrix (Master Payout col N);
2.1 - PPT = premium-paying YEARS (col R; 0-4 bin to the "0" band via the
versioned BandScheme, never here); 2.4 - the HDFC variant discriminators
arrive as Lead Sheet columns (captured into product_attributes when
present). Unknown/missing values stay ''/NULL and HOLD downstream - never
guessed. Fixtures are SYNTHETIC in-memory workbooks - no client data.
"""
from decimal import Decimal

from django.test import TestCase

from core import ingestion, models
from core.tests_ingestion import (build_xlsx, make_template, seed_insurer,
                                  seed_partner)

S1_HEADERS = ['Policy No.', 'Segment', 'Plan Type', 'Company Name',
              'Partner Name', 'Net Premium Paid', 'Sum Assured',
              'Policy Issue Date', 'Vehicle Type', 'PPT', 'Type Of Policy',
              'Plan Sub Type', 'Plan Name']
S1_MAP = {
    'policy_no': 'Policy No.', 'product': 'Segment',
    'plan_type': 'Plan Type', 'insurer': 'Company Name',
    'partner': 'Partner Name', 'net_premium': 'Net Premium Paid',
    'sum_insured': 'Sum Assured', 'issue_date': 'Policy Issue Date',
    'vehicle_type': 'Vehicle Type', 'ppt': 'PPT',
    'type_of_policy': 'Type Of Policy', 'plan_sub_type': 'Plan Sub Type',
    'plan_name': 'Plan Name',
}


def _batch(template):
    return models.IngestionBatch.objects.create(
        cycle_month='2026-07-01', source=models.PolicySource.UPLOAD,
        source_template=template)


class S1FieldCaptureTests(TestCase):

    def setUp(self):
        self.insurer = seed_insurer()
        self.partner = seed_partner()
        self.template = make_template(column_map=S1_MAP)

    def _ingest(self, rows):
        batch = _batch(self.template)
        buf = build_xlsx(rows, headers=S1_HEADERS)
        ingestion.ingest_workbook(batch, buf)
        ingestion.consolidate_batch(batch)
        return batch

    def test_motor_vehicle_type_captured_and_normalised(self):
        # Trivial-noise normalisation ONLY (case/whitespace): 'Pvt  Car '
        # -> 'PVT CAR'. Content is never rewritten to a guessed class.
        batch = self._ingest([
            ['M-1', 'Motor', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 5000, 100000, '2026-07-01',
             ' Pvt  Car ', '', 'Comprehensive', '', ''],
        ])
        policy = models.Policy.objects.get(policy_no='M-1')
        self.assertEqual(policy.vehicle_type, 'PVT CAR')
        self.assertIsNone(policy.ppt)
        self.assertEqual(policy.product_attributes,
                         {'type_of_policy': 'Comprehensive'})

    def test_life_ppt_captured_integral_only(self):
        # 2.1: PPT is whole years. A number-formatted 7.0 is 7; a
        # fractional 7.5 stays NULL (surfaced via raw, HOLDs at Life
        # resolution) - never rounded into a band; negative stays NULL.
        batch = self._ingest([
            ['L-1', 'Life', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 40000, None, '2026-07-02', '', 7.0,
             '', '', 'Smart Protect'],
            ['L-2', 'Life', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 40000, None, '2026-07-03', '', 7.5,
             '', '', ''],
            ['L-3', 'Life', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 40000, None, '2026-07-04', '', -2,
             '', '', ''],
            ['L-4', 'Life', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 40000, None, '2026-07-05', '', 0,
             '', '', ''],
        ])
        p1 = models.Policy.objects.get(policy_no='L-1')
        p2 = models.Policy.objects.get(policy_no='L-2')
        p3 = models.Policy.objects.get(policy_no='L-3')
        p4 = models.Policy.objects.get(policy_no='L-4')
        self.assertEqual(p1.ppt, 7)
        self.assertIsNone(p2.ppt)
        self.assertIsNone(p3.ppt)
        # PPT 0 is a REAL value (the "0" band exists) - 0 is not "missing".
        self.assertEqual(p4.ppt, 0)
        self.assertEqual(p1.product_attributes,
                         {'plan_name': 'Smart Protect'})
        # The fractional raw stays visible for the human (provenance).
        row2 = p2.ingestion_rows.get()
        self.assertEqual(row2.raw.get('PPT'), 7.5)

    def test_hdfc_discriminators_absent_stays_absent(self):
        # 2.4: capture-when-present. Blank discriminator cells write NO
        # attribute key (absent != '') so the D2 resolver's undecidable-
        # membership guard fires exactly when it should.
        self._ingest([
            ['H-1', 'Health', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 30000, 1000000, '2026-07-06', '', '',
             'Individual', 'Non-Preferred', 'Optima Secure'],
            ['H-2', 'Health', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 30000, 1000000, '2026-07-07', '', '',
             '', '', ''],
        ])
        p1 = models.Policy.objects.get(policy_no='H-1')
        p2 = models.Policy.objects.get(policy_no='H-2')
        self.assertEqual(p1.product_attributes, {
            'type_of_policy': 'Individual',
            'plan_sub_type': 'Non-Preferred',
            'plan_name': 'Optima Secure'})
        self.assertEqual(p2.product_attributes, {})
        self.assertEqual(p2.vehicle_type, '')

    def test_unmapped_template_stays_null(self):
        # A template that does not map the new columns keeps prior
        # behaviour bit-for-bit: '' / NULL / {} on the Policy.
        from core.tests_ingestion import STD_HEADERS, STD_MAP
        template = make_template(column_map=STD_MAP)
        batch = _batch(template)
        buf = build_xlsx([
            ['P-1', 'Health', 'HealthProd', 'Fresh',
             'Acme General Insurance Ltd', 'Bright Referrals', 1000,
             50000, '2026-07-01'],
        ], headers=STD_HEADERS)
        ingestion.ingest_workbook(batch, buf)
        ingestion.consolidate_batch(batch)
        policy = models.Policy.objects.get(policy_no='P-1')
        self.assertEqual(policy.vehicle_type, '')
        self.assertIsNone(policy.ppt)
        self.assertEqual(policy.product_attributes, {})

    def test_s1_field_difference_is_conflict_not_duplicate(self):
        # Same identity, different vehicle type -> HELD conflict
        # (surfaced), never a silent DUPLICATE swallow.
        self._ingest([
            ['M-9', 'Motor', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 5000, None, '2026-07-01', 'Pvt Car',
             '', '', '', ''],
        ])
        batch2 = _batch(self.template)
        buf = build_xlsx([
            ['M-9', 'Motor', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 5000, None, '2026-07-01', 'Two Wheeler',
             '', '', '', ''],
        ], headers=S1_HEADERS)
        ingestion.ingest_workbook(batch2, buf)
        row = batch2.rows.get()
        self.assertEqual(row.status, models.IngestionRowStatus.HELD)
        self.assertIn('conflict', row.reason.lower())

    def test_identical_reupload_still_duplicate(self):
        # The sig extension must not break benign duplicate detection.
        self._ingest([
            ['M-8', 'Motor', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 5000, None, '2026-07-01', 'Pvt Car',
             '', 'Comprehensive', '', ''],
        ])
        batch2 = _batch(self.template)
        buf = build_xlsx([
            ['M-8', 'Motor', 'Fresh', 'Acme General Insurance Ltd',
             'Bright Referrals', 5000, None, '2026-07-01', 'Pvt Car',
             '', 'Comprehensive', '', ''],
        ], headers=S1_HEADERS)
        ingestion.ingest_workbook(batch2, buf)
        row = batch2.rows.get()
        self.assertEqual(row.status, models.IngestionRowStatus.DUPLICATE)


class S1SeedTemplateTests(TestCase):

    def test_master_payout_template_seeded_with_n_and_r(self):
        from django.core.management import call_command
        call_command('seed_reference_data', verbosity=0)
        tmpl = models.SourceTemplate.objects.get(name='Master Payout Sheet')
        # The two pinned grid-resolution columns (verified first-hand
        # against the format workbook: N / R headers).
        self.assertEqual(tmpl.column_map['vehicle_type'], 'Vehicle Type')
        self.assertEqual(tmpl.column_map['ppt'], 'PPT')
        # Every mapped canonical key is a legal CANONICAL_FIELD.
        for key in tmpl.column_map:
            self.assertIn(key, ingestion.CANONICAL_FIELDS)
        # Idempotent + merge-not-clobber.
        tmpl.column_map.pop('ppt')
        tmpl.column_map['policy_no'] = 'Custom Label'
        tmpl.save(update_fields=['column_map'])
        call_command('seed_reference_data', verbosity=0)
        tmpl.refresh_from_db()
        self.assertEqual(tmpl.column_map['ppt'], 'PPT')          # restored
        self.assertEqual(tmpl.column_map['policy_no'], 'Custom Label')
