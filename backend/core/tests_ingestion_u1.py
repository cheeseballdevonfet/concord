"""U-1 (unblocked omnibus sprint): foundation plumbing at ingestion.

(i) A1 output-contract column capture (s21: the client's Master Payout
format is an output contract - "we have to show all fields"): the od/tp/gst
money columns (GAP-S2g remaining scope) + the s21 columns with no typed
home (Customer Name [PII - OQ-9], Login Date, NCB, PT, Lead Status,
remark) + the vehicle-block provenance columns into product_attributes.
Capture-when-present; blank/NULL = not supplied -> exported blank, never
fabricated; all part of the duplicate-vs-conflict content sig.

(iii) GAP-S2d guard: a policy number that arrived as an Excel NUMBER with
>15 significant digits has ALREADY lost precision (IEEE double) - the row
is ERRORed with a fix-it message (re-export as TEXT), never de-duplicated
on a corrupted number.

Fixtures are SYNTHETIC in-memory workbooks - no client data.
"""
from decimal import Decimal

from django.test import TestCase

from core import ingestion, models, serializers
from core.tests_ingestion import (build_xlsx, make_template, seed_insurer,
                                  seed_partner)

U1_HEADERS = ['Policy No.', 'Segment', 'Plan Type', 'Company Name',
              'Partner Name', 'Net Premium Paid', 'Sum Assured',
              'Policy Issue Date', 'Vehicle Type', 'PPT',
              'OD', 'TP', 'GST', 'Customer Name', 'Login Date', 'NCB',
              'PT', 'Lead Status', 'Rational if changes in the policy/ remark',
              'Vehicle No', 'Vehicle Make/Model', 'Fuel Type']
U1_MAP = {
    'policy_no': 'Policy No.', 'product': 'Segment',
    'plan_type': 'Plan Type', 'insurer': 'Company Name',
    'partner': 'Partner Name', 'net_premium': 'Net Premium Paid',
    'sum_insured': 'Sum Assured', 'issue_date': 'Policy Issue Date',
    'vehicle_type': 'Vehicle Type', 'ppt': 'PPT',
    'od_amount': 'OD', 'tp_amount': 'TP', 'gst_amount': 'GST',
    'customer_name': 'Customer Name', 'login_date': 'Login Date',
    'ncb': 'NCB', 'pt': 'PT', 'lead_status': 'Lead Status',
    'remark': 'Rational if changes in the policy/ remark',
    'vehicle_no': 'Vehicle No', 'vehicle_make_model': 'Vehicle Make/Model',
    'fuel_type': 'Fuel Type',
}


def _full_row(policy_no='U-1', issue='2026-07-01', od=4200, tp=1300,
              gst=990, customer='Test Customer', login='2026-06-28',
              ncb='20%', pt=12, lead='Policy Issued', remark='ok',
              veh_no='MH12AB1234', veh_mm='Maruti Swift', fuel='Petrol'):
    return [policy_no, 'Motor', 'Fresh', 'Acme General Insurance Ltd',
            'Bright Referrals', 5500, 100000, issue, 'Pvt Car', '',
            od, tp, gst, customer, login, ncb, pt, lead, remark,
            veh_no, veh_mm, fuel]


def _batch(template):
    return models.IngestionBatch.objects.create(
        cycle_month='2026-07-01', source=models.PolicySource.UPLOAD,
        source_template=template)


class U1CaptureTests(TestCase):

    def setUp(self):
        self.insurer = seed_insurer()
        self.partner = seed_partner()
        self.template = make_template(column_map=U1_MAP)

    def _ingest(self, rows, consolidate=True):
        batch = _batch(self.template)
        buf = build_xlsx(rows, headers=U1_HEADERS)
        ingestion.ingest_workbook(batch, buf)
        if consolidate:
            ingestion.consolidate_batch(batch)
        return batch

    def test_a1_columns_captured_end_to_end(self):
        self._ingest([_full_row()])
        p = models.Policy.objects.get(policy_no='U-1')
        self.assertEqual(p.od_amount, Decimal('4200'))
        self.assertEqual(p.tp_amount, Decimal('1300'))
        self.assertEqual(p.gst_amount, Decimal('990'))
        self.assertEqual(p.customer_name, 'Test Customer')
        self.assertEqual(str(p.login_date), '2026-06-28')
        self.assertEqual(p.ncb, '20%')
        self.assertEqual(p.pt, 12)
        self.assertEqual(p.lead_status, 'Policy Issued')
        self.assertEqual(p.remark, 'ok')
        # Vehicle-block provenance -> product_attributes (no typed home;
        # keys nothing today).
        self.assertEqual(p.product_attributes['vehicle_no'], 'MH12AB1234')
        self.assertEqual(p.product_attributes['vehicle_make_model'],
                         'Maruti Swift')
        self.assertEqual(p.product_attributes['fuel_type'], 'Petrol')

    def test_absent_a1_cells_stay_null_never_fabricated(self):
        self._ingest([_full_row(policy_no='U-2', od='', tp='', gst='',
                                customer='', login='', ncb='', pt='',
                                lead='', remark='', veh_no='', veh_mm='',
                                fuel='')])
        p = models.Policy.objects.get(policy_no='U-2')
        self.assertIsNone(p.od_amount)
        self.assertIsNone(p.tp_amount)
        self.assertIsNone(p.gst_amount)
        self.assertEqual(p.customer_name, '')
        self.assertIsNone(p.login_date)
        self.assertEqual(p.ncb, '')
        self.assertIsNone(p.pt)
        self.assertEqual(p.lead_status, '')
        self.assertEqual(p.remark, '')
        self.assertNotIn('vehicle_no', p.product_attributes)

    def test_pt_integral_only_like_ppt(self):
        self._ingest([_full_row(policy_no='U-3', pt=12.0, issue='2026-07-02'),
                      _full_row(policy_no='U-4', pt=12.5, issue='2026-07-03')])
        self.assertEqual(models.Policy.objects.get(policy_no='U-3').pt, 12)
        self.assertIsNone(models.Policy.objects.get(policy_no='U-4').pt)

    def test_a1_difference_is_conflict_not_duplicate(self):
        # Same identity, different OD amount -> HELD conflict (the sig
        # covers the new columns), never a silent first-wins.
        self._ingest([_full_row(policy_no='U-5')])
        batch2 = _batch(self.template)
        buf = build_xlsx([_full_row(policy_no='U-5', od=9999)],
                         headers=U1_HEADERS)
        ingestion.ingest_workbook(batch2, buf)
        row = batch2.rows.get()
        self.assertEqual(row.status, models.IngestionRowStatus.HELD)
        self.assertIn('conflict', row.reason.lower())

    def test_identical_reupload_still_duplicate(self):
        self._ingest([_full_row(policy_no='U-6')])
        batch2 = _batch(self.template)
        buf = build_xlsx([_full_row(policy_no='U-6')], headers=U1_HEADERS)
        ingestion.ingest_workbook(batch2, buf)
        self.assertEqual(batch2.rows.get().status,
                         models.IngestionRowStatus.DUPLICATE)

    def test_ingestion_row_serializer_surfaces_u1_fields(self):
        # U-1(ii): the staging panel renders everything a row captured.
        batch = self._ingest([_full_row(policy_no='U-7')],
                             consolidate=False)
        data = serializers.IngestionRowSerializer(batch.rows.get()).data
        for key in ('vehicle_type', 'ppt', 'od_amount', 'tp_amount',
                    'gst_amount', 'customer_name', 'login_date', 'ncb',
                    'pt', 'lead_status', 'remark', 'product_attributes'):
            self.assertIn(key, data)
        self.assertEqual(data['customer_name'], 'Test Customer')
        self.assertEqual(data['od_amount'], '4200.00')

    def test_payout_detail_serializer_surfaces_policy_provenance(self):
        # U-1(ii): the drawer serves the s25 keys + A1 provenance;
        # source_gst_amount is the POLICY's source-reported GST, distinct
        # from the record's computed gst_amount.
        self._ingest([_full_row(policy_no='U-8')])
        policy = models.Policy.objects.get(policy_no='U-8')
        record = models.CommissionRecord.objects.create(
            policy=policy, status=models.CommissionStatus.HOLD,
            hold_reason='Motor basis awaiting sign-off.')
        data = serializers.PayoutDetailSerializer(record).data
        self.assertEqual(data['vehicle_type'], 'PVT CAR')
        self.assertEqual(data['source_gst_amount'], '990.00')
        self.assertIsNone(data['gst_amount'])   # computed GST: held -> null
        self.assertEqual(data['customer_name'], 'Test Customer')
        self.assertEqual(data['pt'], 12)
        self.assertEqual(data['ncb'], '20%')


class Dr4DedupCustomerNameTests(TestCase):
    """DR-4 (2026-07-15 domain-review amendment): customer name joins the
    de-dup identity. Same insurer/number/date under a DIFFERENT customer =
    two DISTINCT policies (real policy numbers collide across customers) -
    previously a HELD conflict. Same identity INCLUDING customer with any
    content difference stays a HELD conflict (the amendment must never
    weaken the conflict net). The deferred 'extra 0' policy-number
    normaliser is an ops discussion, NOT built here."""

    def setUp(self):
        self.insurer = seed_insurer()
        self.partner = seed_partner()
        self.template = make_template(column_map=U1_MAP)

    def _stage(self, rows):
        batch = _batch(self.template)
        buf = build_xlsx(rows, headers=U1_HEADERS)
        ingestion.ingest_workbook(batch, buf)
        return batch

    def test_in_batch_same_number_date_different_customer_both_valid(self):
        # RECALIBRATED 2026-10-14 (RELIST-GUARD-3). This pinned BOTH rows
        # VALID - two customers, two policies (the DR-4 amendment). The one
        # real case of that shape, B6894857, was a mistyped number (D-27),
        # and a customer respelt between two listings reads the same way and
        # paid one policy twice. Now the second row is HELD; two real
        # policies are freed by finance's recorded word.
        batch = self._stage([_full_row(policy_no='DR4-A',
                                       customer='Asha Verma'),
                             _full_row(policy_no='DR4-A',
                                       customer='Vikram Rao')])
        statuses = sorted(batch.rows.values_list('status', flat=True))
        self.assertEqual(statuses, [models.IngestionRowStatus.HELD,
                                    models.IngestionRowStatus.VALID])
        held = batch.rows.get(status=models.IngestionRowStatus.HELD)
        self.assertTrue(held.reason.startswith('LISTED-TWICE'))
        self.assertNotIn('conflict', held.reason.lower())
        ingestion.consolidate_batch(batch)
        self.assertEqual(models.Policy.objects.filter(
            policy_no='DR4-A').count(), 1)

    def test_existing_policy_different_customer_is_distinct_not_conflict(self):
        b1 = self._stage([_full_row(policy_no='DR4-B',
                                    customer='Asha Verma')])
        ingestion.consolidate_batch(b1)
        b2 = self._stage([_full_row(policy_no='DR4-B',
                                    customer='Vikram Rao')])
        # RECALIBRATED 2026-10-14 (RELIST-GUARD-3): this pinned VALID. It
        # is still not an identity CONFLICT - it is HELD as a re-list, and
        # finance's word that the two are different policies frees it.
        row = b2.rows.get()
        self.assertEqual(row.status, models.IngestionRowStatus.HELD)
        self.assertTrue(row.reason.startswith('RELIST-GUARD-1'))
        self.assertNotIn('conflict', row.reason.lower())
        fin = models.User.objects.create_user(
            'fin-dr4', password='x', role=models.Role.FINANCE)
        ingestion.confirm_distinct(row, fin, 'Two customers, two policies')
        self.assertEqual(b2.rows.get().status,
                         models.IngestionRowStatus.VALID)
        ingestion.consolidate_batch(b2)
        self.assertEqual(models.Policy.objects.filter(
            policy_no='DR4-B').count(), 2)

    def test_cross_batch_different_customer_consolidates_both(self):
        # Two batches STAGED before either consolidates (neither sees the
        # other): the IntegrityError guard at consolidation must NOT fire -
        # the keys differ by customer, so both insert cleanly.
        b1 = self._stage([_full_row(policy_no='DR4-C',
                                    customer='Asha Verma')])
        b2 = self._stage([_full_row(policy_no='DR4-C',
                                    customer='Vikram Rao')])
        ingestion.consolidate_batch(b1)
        ingestion.consolidate_batch(b2)
        # RECALIBRATED 2026-10-14 (RELIST-GUARD-3): this pinned b2's row
        # CONSOLIDATED - two policies. Neither batch saw the other at
        # staging, so the re-list check now runs again at Consolidate: b2's
        # row is HELD against the policy b1 loaded. No crash, as before.
        row = b2.rows.get()
        self.assertEqual(row.status, models.IngestionRowStatus.HELD)
        self.assertTrue(row.reason.startswith('RELIST-GUARD-1'))
        self.assertEqual(models.Policy.objects.filter(
            policy_no='DR4-C').count(), 1)

    def test_same_customer_different_money_still_conflict(self):
        # Regression: the amendment must never WEAKEN the conflict net.
        b1 = self._stage([_full_row(policy_no='DR4-D',
                                    customer='Asha Verma')])
        ingestion.consolidate_batch(b1)
        b2 = self._stage([_full_row(policy_no='DR4-D',
                                    customer='Asha Verma', od=9999)])
        r = b2.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertIn('conflict', r.reason.lower())
        self.assertEqual(models.Policy.objects.filter(
            policy_no='DR4-D').count(), 1)

    def test_customer_case_respelling_still_surfaced_as_conflict(self):
        # 'ASHA  VERMA' vs 'Asha Verma': the NORMALISED name is one
        # identity (same key), but the stored PII casing differs -> the
        # content sig catches it as a HELD conflict (a human picks the
        # casing; never a silent first-wins, never a twin policy).
        b1 = self._stage([_full_row(policy_no='DR4-E',
                                    customer='Asha Verma')])
        ingestion.consolidate_batch(b1)
        b2 = self._stage([_full_row(policy_no='DR4-E',
                                    customer='ASHA  VERMA')])
        r = b2.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertIn('conflict', r.reason.lower())
        self.assertEqual(models.Policy.objects.filter(
            policy_no='DR4-E').count(), 1)


class GapS2dGuardTests(TestCase):
    """A >15-digit NUMERIC policy-no cell is corrupted-at-source (IEEE
    double). ERROR + fix-it; never a dedup identity."""

    def setUp(self):
        seed_insurer()
        seed_partner()
        self.template = make_template(column_map=U1_MAP)

    def _stage_one(self, policy_cell):
        batch = _batch(self.template)
        buf = build_xlsx([_full_row(policy_no=policy_cell)],
                         headers=U1_HEADERS)
        ingestion.ingest_workbook(batch, buf)
        return batch.rows.get()

    def test_float_over_15_digits_is_error_with_fixit(self):
        # What openpyxl returns for a number-formatted 19-digit policy no.
        row = self._stage_one(1.2345678901234568e+18)
        self.assertEqual(row.status, models.IngestionRowStatus.ERROR)
        # RECALIBRATED (LONG-POLICY-WORDS-1, 2026-10-29): the fix-it now
        # says "Text" in plain words; the same two facts are checked.
        self.assertIn('text', row.reason.lower())
        self.assertIn('15', row.reason)
        self.assertEqual(row.dedup_key, '')   # never de-duped on garbage

    def test_the_message_says_what_happened_and_what_to_do(self):
        # LONG-POLICY-WORDS-1: plain words - Excel cut it, it is not the
        # real number, long numbers are fine as text, upload the row again.
        row = self._stage_one(1.2345678901234568e+18)
        for words in ('stored in Excel as a number', 'turned the rest into zeros',
                      'not the real policy number', 'longer than 15 digits are fine',
                      'upload this row again'):
            self.assertIn(words, row.reason)
        self.assertNotIn('floating-point', row.reason)

    def test_int_over_15_digits_is_error(self):
        row = self._stage_one(12345678901234567890)
        self.assertEqual(row.status, models.IngestionRowStatus.ERROR)
        # RECALIBRATED (LONG-POLICY-WORDS-1): "Text" in plain words.
        self.assertIn('text', row.reason.lower())

    def test_15_digit_number_is_allowed(self):
        # Boundary: exactly 15 significant digits is still exact in a
        # double - not our guard's business.
        row = self._stage_one(999999999999999)
        self.assertEqual(row.status, models.IngestionRowStatus.VALID)
        self.assertEqual(row.policy_no, '999999999999999')

    def test_long_number_as_text_is_allowed(self):
        # The fix-it path: TEXT preserves every digit - must pass.
        row = self._stage_one('12345678901234567890')
        self.assertEqual(row.status, models.IngestionRowStatus.VALID)
        self.assertEqual(row.policy_no, '12345678901234567890')

    def test_unit_predicate(self):
        f = ingestion.numeric_id_precision_lost
        self.assertTrue(f(1.2345678901234568e+18))
        self.assertTrue(f(12345678901234567890))
        self.assertFalse(f(999999999999999))      # 15 digits: fine
        self.assertFalse(f('12345678901234567890'))  # text: fine
        self.assertFalse(f(None))
        self.assertFalse(f(True))                 # bool is not an id
        self.assertFalse(f(78701689.0))           # the s7 integral float
        self.assertFalse(f(123.45))               # non-integral float


class U1SeedTemplateTests(TestCase):

    def test_master_payout_template_maps_a1_columns(self):
        from django.core.management import call_command
        call_command('seed_reference_data', verbosity=0)
        tmpl = models.SourceTemplate.objects.get(name='Master Payout Sheet')
        expect = {
            'od_amount': 'OD', 'tp_amount': 'TP', 'gst_amount': 'GST',
            'customer_name': 'Customer Name', 'login_date': 'Login Date',
            'ncb': 'NCB', 'pt': 'PT', 'lead_status': 'Lead Status',
            'remark': 'Rational if changes in the policy/ remark',
            'vehicle_no': 'Vehicle No',
            'vehicle_make_model': 'Vehicle Make/Model',
            'fuel_type': 'Fuel Type',
        }
        for key, label in expect.items():
            self.assertEqual(tmpl.column_map.get(key), label)
        # Every mapped canonical key is a legal CANONICAL_FIELD (the
        # single source - the template may never invent a key).
        for key in tmpl.column_map:
            self.assertIn(key, ingestion.CANONICAL_FIELDS)
