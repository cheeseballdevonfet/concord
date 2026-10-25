"""U-4 (unblocked omnibus sprint): backend slices of the built-screen
deferred work.

(iii) MisColumnMapping - the per-insurer MIS column mapping as
versioned+audited config DATA (the standing OQ-4 mitigation): a named
mapping's labels match EXACTLY (no silent fallback to the generic header
guesser), writes are role-gated (Operations/Finance/Admin) + audited,
unknown canonical keys are rejected at entry.

(v) Audit CSV export: same Admin/Finance deny-by-default gate + filter
semantics as the list view; capped LOUDLY, never silently truncated.

Fixtures are SYNTHETIC.
"""
from datetime import date

from rest_framework.test import APITestCase

from core import models, recon
from core.tests_recon import build_mis_xlsx


class MisMappingParseTests(APITestCase):

    def _mapping(self, **kw):
        defaults = dict(
            name='Acme MIS', column_map={
                'policy_no': 'Certificate No',
                'insurer': 'Underwriter',
                'premium': 'Prem Recd',
                'incoming_commission': 'Comm Recd',
            })
        defaults.update(kw)
        return models.MisColumnMapping.objects.create(**defaults)

    def test_mapping_labels_match_exactly(self):
        mapping = self._mapping()
        buf = build_mis_xlsx(
            [['POL-1', 'Acme Ins', '1000', '250']],
            headers=('Certificate No', 'Underwriter', 'Prem Recd',
                     'Comm Recd'))
        rows = recon.parse_mis_workbook(buf, mapping=mapping)
        self.assertEqual(len(rows), 1)
        cell = rows[0][1]
        self.assertEqual(cell['policy_no'], 'POL-1')
        self.assertEqual(cell['incoming_commission'], '250')

    def test_mapping_never_falls_back_to_generic_aliases(self):
        # Headers that the GENERIC alias table would match ('Policy Number',
        # 'Premium'...) must NOT match when a mapping is named - a
        # per-insurer layout is authoritative, not advisory.
        # RECALIBRATED (STMT-COLS-1, 2026-10-26): with no policy column
        # under the layout the file is now refused whole instead of
        # staging rows with no policy number - still no generic fallback,
        # and louder.
        mapping = self._mapping()
        buf = build_mis_xlsx(
            [['POL-2', 'Acme Ins', '1000', '250']],
            headers=('Policy Number', 'Insurer Company', 'Premium',
                     'Incoming Commission'))
        with self.assertRaises(ValueError) as cm:
            recon.parse_mis_workbook(buf, mapping=mapping)
        self.assertIn("'Certificate No'", str(cm.exception))
        self.assertNotIn('POL-2', str(cm.exception))

    def test_mapping_sheet_and_header_row_apply(self):
        mapping = self._mapping(header_row_index=2)
        buf = build_mis_xlsx(
            [['POL-3', 'Acme Ins', '1000', '250']],
            headers=('Certificate No', 'Underwriter', 'Prem Recd',
                     'Comm Recd'),
            header_row_index=2)
        rows = recon.parse_mis_workbook(buf, mapping=mapping)
        self.assertEqual(rows[0][1]['policy_no'], 'POL-3')

    def test_save_mapping_rejects_unknown_canonical_key(self):
        user = models.User.objects.create_user('ops', password='x')
        with self.assertRaises(ValueError):
            recon.save_mapping(user, dict(
                name='Bad', column_map={'policy_number': 'X'}))

    def test_save_mapping_audits_create_and_change(self):
        user = models.User.objects.create_user(
            'ops2', password='x', role=models.Role.OPERATIONS)
        obj = recon.save_mapping(user, dict(
            name='Audited', column_map={'policy_no': 'P'}))
        created = models.AuditLog.objects.get(
            action='mis_mapping_created', entity_id=str(obj.pk))
        self.assertIsNone(created.before_values)
        self.assertEqual(created.after_values['name'], 'Audited')
        recon.save_mapping(user, dict(sheet_name='MIS'), instance=obj)
        changed = models.AuditLog.objects.get(
            action='mis_mapping_changed', entity_id=str(obj.pk))
        self.assertEqual(changed.before_values['sheet_name'], '')
        self.assertEqual(changed.after_values['sheet_name'], 'MIS')


class MisMappingApiTests(APITestCase):

    def setUp(self):
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.viewer = models.User.objects.create_user(
            'view', password='x', role=models.Role.VIEWER)

    def test_viewer_may_read_but_not_write(self):
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.get('/api/recon/mappings/').status_code,
                         200)
        resp = self.client.post('/api/recon/mappings/', {
            'name': 'X', 'column_map': {'policy_no': 'P'}}, format='json')
        self.assertEqual(resp.status_code, 403)

    def test_create_list_update_roundtrip(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/recon/mappings/', {
            'name': 'HDFC MIS', 'column_map': {'policy_no': 'Policy'},
            'header_row_index': 3}, format='json')
        self.assertEqual(resp.status_code, 201)
        mid = resp.data['id']
        lst = self.client.get('/api/recon/mappings/')
        self.assertEqual([m['name'] for m in lst.data], ['HDFC MIS'])
        upd = self.client.patch('/api/recon/mappings/%d/' % mid,
                                {'is_active': False}, format='json')
        self.assertEqual(upd.status_code, 200)
        self.assertFalse(upd.data['is_active'])

    def test_unknown_canonical_key_is_400(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/recon/mappings/', {
            'name': 'Bad', 'column_map': {'certificate': 'C'}},
            format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('canonical', resp.data['detail'])

    def test_upload_with_unknown_mapping_is_400(self):
        self.client.force_authenticate(self.ops)
        from django.core.files.uploadedfile import SimpleUploadedFile
        buf = build_mis_xlsx([])
        f = SimpleUploadedFile('m.xlsx', buf.getvalue())
        resp = self.client.post('/api/recon/upload/', {
            'file': f, 'cycle_month': '2026-07', 'mapping': 'nope'},
            format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('mapping', resp.data['detail'].lower())


class AuditExportTests(APITestCase):

    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        models.AuditLog.objects.create(
            actor=self.fin, action='approval_approve',
            entity_type='CommissionRecord', entity_id='1',
            after_values={'status': 'APPROVED'})
        models.AuditLog.objects.create(
            actor=None, action='ingestion_batch_staged',
            entity_type='IngestionBatch', entity_id='2')

    def test_role_gate(self):
        self.client.force_authenticate(self.ops)
        self.assertEqual(
            self.client.get('/api/audit/export/').status_code, 403)

    def test_csv_export_with_filters(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.get('/api/audit/export/?action=approval_approve')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'text/csv')
        body = resp.content.decode()
        lines = [l for l in body.strip().splitlines() if l]
        self.assertEqual(len(lines), 2)          # header + 1 filtered row
        self.assertIn('approval_approve', lines[1])
        self.assertIn('fin', lines[1])
        # The system-actor row exports as 'system' when unfiltered.
        full = self.client.get('/api/audit/export/').content.decode()
        self.assertIn('system', full)

    def test_bad_date_filter_is_400(self):
        self.client.force_authenticate(self.fin)
        resp = self.client.get('/api/audit/export/?since=garbage')
        self.assertEqual(resp.status_code, 400)


class InsurerListApiTests(APITestCase):
    """DR-1b: GET /api/insurers/ - the insurer master read that sources the
    MIS-mapping editor's pinned-insurer picker. Active-only, name-ordered,
    minimal shape; auth-required. The original "NO write route" pin was
    SUPERSEDED by the master-onboarding sprint (task 1b): a role-gated,
    audited human create now exists - but the rule it protected survives
    sharpened: a VIEWER (the picker's floor) still cannot create, and a
    refusal writes NOTHING (tests_master_onboarding carries the full write
    contract)."""

    def setUp(self):
        self.viewer = models.User.objects.create_user(
            'view2', password='x', role=models.Role.VIEWER)
        models.Insurer.objects.create(canonical_name='Zeta General Ins')
        models.Insurer.objects.create(canonical_name='Acme Health Ins')
        models.Insurer.objects.create(
            canonical_name='Gone Insurance Co', is_active=False)

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/insurers/')
        self.assertIn(resp.status_code, (401, 403))

    def test_active_only_name_ordered_minimal_shape(self):
        self.client.force_authenticate(self.viewer)
        resp = self.client.get('/api/insurers/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual([r['canonical_name'] for r in resp.data],
                         ['Acme Health Ins', 'Zeta General Ins'])
        self.assertEqual(sorted(resp.data[0].keys()),
                         ['canonical_name', 'id'])

    def test_viewer_cannot_create_and_nothing_is_written(self):
        # Was test_no_write_route (405) until the master-onboarding sprint
        # added the gated create. The invariant that mattered - an unknown
        # insurer is HELD, never minted from a picker/viewer - now reads as
        # a LOUD 403 with no row and no audit entry.
        self.client.force_authenticate(self.viewer)
        before = models.Insurer.objects.count()
        resp = self.client.post(
            '/api/insurers/', {'canonical_name': 'New Co'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.Insurer.objects.count(), before)
        self.assertFalse(models.AuditLog.objects.filter(
            action='insurer_created').exists())
