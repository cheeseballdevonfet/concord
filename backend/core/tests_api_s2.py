"""M1/M2 HTTP surface tests (Sprint 2). Runs in the preship behavior gate.

Proves the DRF endpoints marshal to the services correctly and stay behind
the IsAuthenticated default. Uploads a SYNTHETIC in-memory workbook; no
client data.
"""
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from rest_framework.test import APITestCase

from core import ingestion, models
from core.tests_ingestion import (STD_MAP, build_xlsx, row, seed_insurer,
                                   seed_partner)

XLSX_CT = ('application/vnd.openxmlformats-officedocument.'
           'spreadsheetml.sheet')


class IngestionApiTests(APITestCase):
    def setUp(self):
        # OPERATIONS, not the User default of VIEWER: staging + consolidating a
        # closure batch is a write on the commission dataset and is gated on
        # ingestion.CLOSURE_ROLES. (Until 2026-07-30 this fixture ran as a
        # VIEWER and passed - that WAS the hole; test_viewer_* below pin it.)
        self.user = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.client.force_authenticate(self.user)
        seed_insurer()
        seed_partner()
        self.template = models.SourceTemplate.objects.create(
            name='API T', source=models.PolicySource.UPLOAD,
            header_row_index=0, column_map=STD_MAP)

    def _upload(self, data_rows):
        buf = build_xlsx(data_rows)
        f = SimpleUploadedFile('u.xlsx', buf.getvalue(), content_type=XLSX_CT)
        return self.client.post('/api/ingestion/upload/', {
            'file': f, 'template': self.template.name,
            'cycle_month': '2026-05'}, format='multipart')

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.post('/api/ingestion/upload/', {}, format='multipart')
        self.assertIn(resp.status_code, (401, 403))

    def test_upload_stages_and_reports_counts(self):
        resp = self._upload([row(policy_no='A'),
                             row(policy_no='', partner='Bright Referrals')])
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['counts']['VALID'], 1)
        self.assertEqual(resp.data['counts']['ERROR'], 1)
        self.assertEqual(resp.data['status'],
                         models.IngestionBatchStatus.VALIDATED)

    def test_missing_file_is_400(self):
        resp = self.client.post('/api/ingestion/upload/', {
            'template': self.template.name, 'cycle_month': '2026-05'},
            format='multipart')
        self.assertEqual(resp.status_code, 400)

    def test_detail_then_consolidate(self):
        up = self._upload([row(policy_no='A')])
        bid = up.data['id']
        detail = self.client.get('/api/ingestion/batches/%d/' % bid)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(len(detail.data['rows']), 1)
        cons = self.client.post(
            '/api/ingestion/batches/%d/consolidate/' % bid)
        self.assertEqual(cons.status_code, 200)
        self.assertEqual(cons.data['consolidated'], 1)
        self.assertEqual(models.Policy.objects.count(), 1)

    # -- CLOSURE_ROLES gate (2026-07-30) ---------------------------------

    def test_viewer_cannot_upload(self):
        """A VIEWER is read-only: staging a closure batch is a 403 BEFORE any
        batch row is written (deny-before-write)."""
        self.client.force_authenticate(
            models.User.objects.create_user('v1', password='x',
                                            role=models.Role.VIEWER))
        resp = self._upload([row(policy_no='A')])
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.IngestionBatch.objects.count(), 0)

    def test_viewer_cannot_consolidate(self):
        """The promote step is gated too - not just the upload."""
        bid = self._upload([row(policy_no='A')]).data['id']
        self.client.force_authenticate(
            models.User.objects.create_user('v2', password='x',
                                            role=models.Role.VIEWER))
        resp = self.client.post(
            '/api/ingestion/batches/%d/consolidate/' % bid)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.Policy.objects.count(), 0)
        self.assertEqual(models.IngestionBatch.objects.get(pk=bid).status,
                         models.IngestionBatchStatus.VALIDATED)

    def test_finance_and_admin_may_close(self):
        # s107 follow-on 48 (AUD-A2-005 site 7): this asserted the STAGING
        # 201 only and never called consolidate, so 'may close' - the act
        # the sibling test proves Operations is refused - went unchecked.
        for name, role in (('f1', models.Role.FINANCE),
                           ('a1', models.Role.ADMIN)):
            self.client.force_authenticate(
                models.User.objects.create_user(name, password='x', role=role))
            staged = self._upload([row(policy_no='P-%s' % name)])
            self.assertEqual(
                staged.status_code, 201,
                '%s should be allowed to stage a closure batch' % role)
            bid = staged.data['id']
            before = models.Policy.objects.count()
            closed = self.client.post(
                '/api/ingestion/batches/%d/consolidate/' % bid)
            self.assertEqual(closed.status_code, 200,
                             '%s must be allowed to CLOSE, not just stage - '
                             'that is what this test is named for' % role)
            self.assertEqual(
                models.IngestionBatch.objects.get(pk=bid).status,
                models.IngestionBatchStatus.CONSOLIDATED)
            self.assertEqual(models.Policy.objects.count(), before + 1,
                             'the closure must actually promote the row')

    # -- consolidate refuses a batch with nothing VALID (2026-07-30) ------

    def test_consolidate_with_no_valid_rows_is_400(self):
        """An all-held batch used to flip to CONSOLIDATED with 0 policies and
        emit INGEST_CONSOLIDATED - a closure reading DONE while nothing
        closed. The UI disabled the button; the server now refuses too."""
        bid = self._upload(
            [row(policy_no='A', partner='Nobody At All')]).data['id']
        batch = models.IngestionBatch.objects.get(pk=bid)
        self.assertEqual(batch.counts()['VALID'], 0)
        self.assertEqual(batch.counts()['HELD'], 1)

        before = models.AuditLog.objects.count()
        resp = self.client.post(
            '/api/ingestion/batches/%d/consolidate/' % bid)

        self.assertEqual(resp.status_code, 400)
        self.assertIn('Nothing valid to consolidate', resp.data['detail'])
        batch.refresh_from_db()
        self.assertEqual(batch.status, models.IngestionBatchStatus.VALIDATED)
        self.assertEqual(models.Policy.objects.count(), 0)
        self.assertEqual(models.AuditLog.objects.count(), before)

    # -- unresolved-master rollup (2026-07-30) ----------------------------

    def test_detail_carries_the_unresolved_master_rollup(self):
        """The two onboarding lists are classified SERVER-side and ride the
        batch detail, so the screen never rederives which master a held row
        is waiting on."""
        bid = self._upload([
            row(policy_no='A', partner='Unknown Partner Co'),
            row(policy_no='B', partner='Unknown Partner Co'),
            row(policy_no='C', insurer='Unknown Insurer Ltd'),
        ]).data['id']

        u = self.client.get(
            '/api/ingestion/batches/%d/' % bid).data['unresolved']

        self.assertEqual(u['partners'], [{'name': 'Unknown Partner Co',
                                          'rows': 2}])
        self.assertEqual(u['insurers'], [{'name': 'Unknown Insurer Ltd',
                                          'rows': 1}])

    def test_rollup_row_counts_account_for_every_held_row(self):
        """The two lists must partition the HELD rows exactly - an
        unaccounted row would understate the onboarding work."""
        bid = self._upload([
            row(policy_no='A', partner='Ghost One'),
            row(policy_no='B', insurer='Ghost Insurer'),
            row(policy_no='C', partner='Ghost Two'),
        ]).data['id']
        batch = models.IngestionBatch.objects.get(pk=bid)
        u = ingestion.unresolved_masters(batch)

        counted = (sum(e['rows'] for e in u['insurers'])
                   + sum(e['rows'] for e in u['partners']))
        # s107 follow-on 48 (AUD-A2-004 site 4): `counted == HELD` is
        # trivially true at 0 == 0, so a rollup that returned nothing for a
        # batch that held nothing passed as a partition. The fixture holds
        # exactly three rows and both lists must be populated.
        self.assertEqual(batch.counts()['HELD'], 3)
        self.assertEqual(len(u['insurers']), 1)
        self.assertEqual(len(u['partners']), 2)
        self.assertEqual(counted, batch.counts()['HELD'])

    def test_an_unresolved_insurer_is_not_double_counted_as_a_partner(self):
        """The insurer branch fires FIRST, so a row whose insurer AND partner
        are both unknown is held on the INSURER only. Attributing it to both
        would inflate the partner list."""
        bid = self._upload([row(policy_no='A', insurer='Ghost Insurer',
                                partner='Ghost Partner')]).data['id']
        u = ingestion.unresolved_masters(
            models.IngestionBatch.objects.get(pk=bid))

        self.assertEqual([e['name'] for e in u['insurers']],
                         ['Ghost Insurer'])
        self.assertEqual(u['partners'], [])

    # -- the product error names the offending value (2026-07-30) ---------

    def test_unrecognised_product_names_the_value(self):
        """'unknown/blank product line' left the operator with a dash in the
        table and no way to discover WHICH label failed. (The original
        example token 'Health-Travel' became a RECOGNISED variant in S-0 of
        the partner-load sprint - finance 2026-08-03 ask 3 - so a still-
        unlisted token stands in; the intent is unchanged.)"""
        bid = self._upload([row(policy_no='A', product='Health-Marine')]).data['id']
        reason = models.IngestionRow.objects.get(batch_id=bid).reason

        self.assertIn("'Health-Marine'", reason)
        self.assertIn('unrecognised product line', reason)

    def test_blank_product_reads_differently_from_an_unrecognised_one(self):
        bid = self._upload([row(policy_no='A', product='')]).data['id']
        reason = models.IngestionRow.objects.get(batch_id=bid).reason

        self.assertIn('no product line in the source column', reason)
        self.assertNotIn('unrecognised', reason)


class DemoTemplateNotInPickerTests(APITestCase):
    """2026-07-30 incident: seed_dev_data creates a '(demo) unreadable upload'
    SourceTemplate to exercise the INGEST_FAILED path. It was ACTIVE, and
    SourceTemplateListView lists active templates order_by('name') - so it sat
    FIRST in the client-facing picker, above the two real layouts. Picking it
    maps only policy_no, so every row ERRORs and the file looks broken.
    See docs/UPLOAD_DIAGNOSIS_2026-07-30.md.
    """

    def setUp(self):
        self.client.force_authenticate(
            models.User.objects.create_user('t', password='x',
                                            role=models.Role.OPERATIONS))

    def _picker_names(self):
        resp = self.client.get('/api/ingestion/templates/')
        self.assertEqual(resp.status_code, 200)
        return [t['name'] for t in resp.data]

    def test_seeded_demo_template_is_not_offered(self):
        call_command('seed_dev_data', verbosity=0)
        names = self._picker_names()

        self.assertTrue(names, 'the picker should still offer the real layouts')
        self.assertNotIn('(demo) unreadable upload', names)
        for n in names:
            self.assertFalse(n.startswith('(demo)'), n)
        # the row still EXISTS - the INGEST_FAILED demo needs it
        self.assertTrue(models.SourceTemplate.objects.filter(
            name='(demo) unreadable upload').exists())

    def test_reseed_retires_a_demo_template_left_active(self):
        """An instance seeded BEFORE the fix carries an active demo template,
        and the scenario seed is marker-guarded so it will not re-run. The
        repair is unconditional, so the next boot self-heals."""
        call_command('seed_dev_data', verbosity=0)
        models.SourceTemplate.objects.filter(
            name__startswith='(demo)').update(is_active=True)
        self.assertIn('(demo) unreadable upload', self._picker_names())

        call_command('seed_dev_data', verbosity=0)

        self.assertNotIn('(demo) unreadable upload', self._picker_names())

    def test_seed_scenario_calculates_under_the_d2_engine(self):
        """Anti-silent-regression guard (BLESS step 6(ii)): the demo
        scenario must genuinely CALCULATE under the D2-wired engine - the
        downstream seed steps all skip HOLDs defensively, so an all-HOLD
        seed would 'succeed' while every demo screen went empty."""
        call_command('seed_dev_data', verbosity=0)
        recs = models.CommissionRecord.objects.filter(
            policy__ingestion_batch__notes__startswith='seed_dev_data')
        calculated = recs.exclude(
            status=models.CommissionStatus.HOLD).count()
        held = recs.filter(status=models.CommissionStatus.HOLD).count()
        # 10 payable (D2-resolved; 8 fresh + the 2 E7 renewal-only-health
        # policies, s66) + 3 deliberate HOLDs (2 motor - since the s107
        # release they hold on the seed's own gaps, no vehicle_type /
        # no basis matrix on the seed DB, not the retired platform hold -
        # + 1 no-matching-cell). Recalibrated in the SAME commit that
        # added the E7 renewal demo partner (the harness never protects
        # the bug).
        self.assertEqual(calculated, 10)
        self.assertEqual(held, 3)
        # D2 provenance rides the calculated records.
        sample = recs.exclude(
            status=models.CommissionStatus.HOLD).first()
        self.assertIsNotNone(sample.rate_cell_id)
        self.assertTrue(sample.applied_rules)


class GridApiTests(APITestCase):
    def setUp(self):
        # Grid upload is a money-steering config write (grids.GRID_UPLOAD_ROLES);
        # the uploader must be Finance/Admin. The list/resolve reads are ungated.
        self.user = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.user)
        self.insurer = seed_insurer()
        self.partner = seed_partner()

    def test_grid_upload_and_list(self):
        resp = self.client.post('/api/grids/upload/', {
            'effective_month': '2026-05',
            'cells': [dict(product='Health', segment='Retail',
                           insurer='Acme General Insurance Ltd',
                           partner_type='Type 1', sum_insured_band='',
                           rate='15')]}, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['inserted'], 1)
        lst = self.client.get('/api/grids/')
        self.assertEqual(lst.status_code, 200)
        self.assertEqual(len(lst.data), 1)

    def test_grid_upload_rejects_unknown_insurer(self):
        resp = self.client.post('/api/grids/upload/', {
            'effective_month': '2026-05',
            'cells': [dict(product='Health', segment='Retail',
                           insurer='Nope Ins', partner_type='Type 1',
                           rate='15')]}, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['inserted'], 0)
        self.assertEqual(len(resp.data['rejected']), 1)

    def test_resolve_preview_endpoint(self):
        models.RateGrid.objects.create(
            product=models.ProductLine.HEALTH, segment='Retail',
            insurer=self.insurer.canonical_name,
            partner_type=models.PartnerType.TYPE_1, rate=Decimal('15.0000'),
            effective_month=date(2026, 5, 1))
        policy = models.Policy.objects.create(
            policy_no='RP1', partner=self.partner,
            product=models.ProductLine.HEALTH, segment='Retail',
            insurer=self.insurer.canonical_name,
            net_premium=Decimal('10000.00'), issue_date=date(2026, 5, 15),
            source=models.PolicySource.UPLOAD)
        resp = self.client.get('/api/grids/resolve/?policy=%d' % policy.id)
        self.assertEqual(resp.status_code, 200)
        # PAY-9 / AUD-P6-003: the top-level verdict is the ENGINE's resolver
        # (which holds here - no D2 version, no slab), and it says why. The
        # legacy flat-table read rides alongside it, NAMED. This assertion
        # used to read the legacy answer as if it were the engine's.
        self.assertEqual(resp.data['status'], 'HOLD')
        self.assertTrue(resp.data['hold_category'])
        self.assertIn('resolver', resp.data['source'])
        self.assertEqual(resp.data['legacy']['status'], 'RESOLVED')
        self.assertIn('NOT the money path', resp.data['legacy']['source'])


class GridUploadGateTests(APITestCase):
    """A grid upload writes the RateGrid rows the engine resolves on the money
    path, so it is Finance/Admin only and DENY-BEFORE-WRITE - a wrong role is a
    LOUD 403 and NO RateGrid row is written. Mirrors the calc-config gate."""

    def setUp(self):
        seed_insurer()
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.admin = models.User.objects.create_user(
            'admin', password='x', role=models.Role.ADMIN)

    def _post(self, rate='15'):
        return self.client.post('/api/grids/upload/', {
            'effective_month': '2026-05',
            'cells': [dict(product='Health', segment='Retail',
                           insurer='Acme General Insurance Ltd',
                           partner_type='Type 1', sum_insured_band='',
                           rate=rate)]}, format='json')

    def test_anonymous_denied_no_write(self):
        resp = self._post()
        self.assertIn(resp.status_code, (401, 403))
        self.assertEqual(models.RateGrid.objects.count(), 0)

    def test_viewer_and_operations_denied_before_write(self):
        for user in (self.viewer, self.ops):
            self.client.force_authenticate(user)
            resp = self._post()
            self.assertEqual(resp.status_code, 403, user.role)
        # Deny BEFORE write: not a single RateGrid row was created.
        self.assertEqual(models.RateGrid.objects.count(), 0)

    def test_finance_and_admin_allowed(self):
        self.client.force_authenticate(self.fin)
        self.assertEqual(self._post(rate='15').status_code, 201)
        self.client.force_authenticate(self.admin)
        self.assertEqual(self._post(rate='16').status_code, 201)
        self.assertTrue(models.RateGrid.objects.filter(is_archived=False).exists())
