"""U-5 (omnibus): Partners READ API tests.

The partner master directory + alias mappings + effective-dated slab
provenance (spec screen 10). Read-only: no money, no rating, engine untouched.
Behind the IsAuthenticated default. SYNTHETIC fixtures only.
"""
from datetime import date

from rest_framework.test import APITestCase

from core import models, partner_slabs


def _partner(name, **kw):
    defaults = dict(partner_type=models.PartnerType.TYPE_1,
                    gst_registered=True,
                    tds_basis=models.TdsBasis.ORGANISATION)
    defaults.update(kw)
    return models.Partner.objects.create(name=name, **defaults)


class PartnerReadApiTests(APITestCase):

    def setUp(self):
        self.user = models.User.objects.create_user('ops', password='x')
        self.client.force_authenticate(self.user)
        self.slab = models.PartnerSlab.objects.create(
            code='TYPE_1', label='Type 1 (current)', is_active=True)

        self.mmpl = _partner('MMPL', partner_code='P0001',
                             gst_registered=True,
                             tds_basis=models.TdsBasis.ORGANISATION)
        models.PartnerAlias.objects.create(
            partner=self.mmpl, raw_name='MMPL - Naman Pansari')
        models.PartnerAlias.objects.create(
            partner=self.mmpl, raw_name='M M P L')
        partner_slabs.assign_slab(self.mmpl, self.slab, date(2026, 7, 1),
                                  actor=self.user, note='synthetic')

        # A second partner with NO slab (no assignment, no legacy FK) - its
        # resolution must surface the exact reason, never a borrowed slab.
        self.bright = _partner('Bright Referrals', partner_code=None,
                               gst_registered=False,
                               tds_basis=models.TdsBasis.INDIVIDUAL)

    def test_list_shape_and_counts(self):
        resp = self.client.get('/api/partners/')
        self.assertEqual(resp.status_code, 200)
        by_name = {p['name']: p for p in resp.data}
        self.assertIn('MMPL', by_name)
        mmpl = by_name['MMPL']
        self.assertEqual(mmpl['partner_code'], 'P0001')
        self.assertEqual(mmpl['alias_count'], 2)
        self.assertEqual(mmpl['current_slab'], 'TYPE_1')
        self.assertEqual(mmpl['tds_basis_label'], 'Organisation')
        # The unassigned partner shows no current slab (honest null, not a guess)
        self.assertIsNone(by_name['Bright Referrals']['current_slab'])

    def test_search_by_name_code_and_alias(self):
        # by name
        r = self.client.get('/api/partners/?q=bright')
        self.assertEqual([p['name'] for p in r.data], ['Bright Referrals'])
        # by partner_code
        r = self.client.get('/api/partners/?q=P0001')
        self.assertEqual([p['name'] for p in r.data], ['MMPL'])
        # by alias raw spelling -> resolves to the canonical owner, no dupes
        r = self.client.get('/api/partners/?q=Naman')
        self.assertEqual([p['name'] for p in r.data], ['MMPL'])

    def test_detail_carries_aliases_and_slab_provenance(self):
        resp = self.client.get('/api/partners/%d/' % self.mmpl.id)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(
            sorted(a['raw_name'] for a in resp.data['aliases']),
            ['M M P L', 'MMPL - Naman Pansari'])
        self.assertEqual(len(resp.data['slab_assignments']), 1)
        res = resp.data['slab_resolution']
        self.assertEqual(res['slab_code'], 'TYPE_1')
        self.assertEqual(res['source'], partner_slabs.SOURCE_ASSIGNMENT)
        self.assertEqual(res['reason'], '')

    def test_detail_unresolved_slab_surfaces_reason(self):
        resp = self.client.get('/api/partners/%d/' % self.bright.id)
        res = resp.data['slab_resolution']
        self.assertIsNone(res['slab_code'])
        self.assertTrue(res['reason'])  # exact why, never a borrowed slab

    def test_detail_404_for_missing(self):
        resp = self.client.get('/api/partners/999999/')
        self.assertEqual(resp.status_code, 404)

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get('/api/partners/').status_code, (401, 403))


def _user(username, role):
    u = models.User.objects.create_user(username, password='x')
    u.role = role
    u.save(update_fields=['role'])
    return u


class PartnerAliasWriteTests(APITestCase):
    """U-5 increment 3: alias add/remove - GAP-S2f collision guard + role gate
    + audit. resolve_partner matches the canonical key FIRST, so a colliding
    alias must be rejected at entry (never a dead / ambiguous alias)."""

    def setUp(self):
        self.ops = _user('ops', models.Role.OPERATIONS)
        self.viewer = _user('viewer', models.Role.VIEWER)
        self.mmpl = _partner('MMPL')
        self.other = _partner('Bright Referrals')
        self.client.force_authenticate(self.ops)

    def test_add_alias_ok_and_audited(self):
        resp = self.client.post('/api/partners/%d/aliases/' % self.mmpl.id,
                                {'raw_name': 'MMPL - Naman Pansari'})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            [a['raw_name'] for a in resp.data['aliases']],
            ['MMPL - Naman Pansari'])
        self.assertTrue(models.AuditLog.objects.filter(
            action='partner_alias_added', entity_type='PartnerAlias').exists())

    def test_gap_s2f_reject_alias_colliding_with_canonical_name(self):
        # 'Bright Referrals' is a canonical partner - it must not become an
        # alias of MMPL (resolve would match the canonical Bright first).
        resp = self.client.post('/api/partners/%d/aliases/' % self.mmpl.id,
                                {'raw_name': 'bright  referrals'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('canonical partner', resp.data['detail'])
        self.assertEqual(self.mmpl.aliases.count(), 0)

    def test_gap_s2f_reject_alias_colliding_with_existing_alias(self):
        self.client.post('/api/partners/%d/aliases/' % self.mmpl.id,
                         {'raw_name': 'MMPL Kolkata'})
        resp = self.client.post('/api/partners/%d/aliases/' % self.other.id,
                                {'raw_name': 'mmpl   kolkata'})
        self.assertEqual(resp.status_code, 400)
        self.assertIn('already an alias', resp.data['detail'])

    def test_empty_alias_is_loud_400(self):
        resp = self.client.post('/api/partners/%d/aliases/' % self.mmpl.id,
                                {'raw_name': '   '})
        self.assertEqual(resp.status_code, 400)

    def test_remove_alias_ok_and_audited(self):
        alias = models.PartnerAlias.objects.create(
            partner=self.mmpl, raw_name='M M P L')
        resp = self.client.delete('/api/partners/%d/aliases/%d/'
                                  % (self.mmpl.id, alias.id))
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(models.PartnerAlias.objects.filter(pk=alias.id).exists())
        self.assertTrue(models.AuditLog.objects.filter(
            action='partner_alias_removed').exists())

    def test_alias_write_role_gated(self):
        self.client.force_authenticate(self.viewer)
        resp = self.client.post('/api/partners/%d/aliases/' % self.mmpl.id,
                                {'raw_name': 'X Spelling'})
        self.assertEqual(resp.status_code, 403)


class PartnerSlabAssignTests(APITestCase):
    """U-5 increment 3: slab assignment - Finance/Admin gate + first-of-month +
    audit. Reuses partner_slabs.assign_slab (already audited)."""

    def setUp(self):
        self.fin = _user('fin', models.Role.FINANCE)
        self.ops = _user('ops', models.Role.OPERATIONS)
        self.partner = _partner('MMPL')
        self.slab = models.PartnerSlab.objects.create(
            code='TYPE_1', label='Type 1', is_active=True)
        self.retired = models.PartnerSlab.objects.create(
            code='OLD', label='Retired', is_active=False)
        self.client.force_authenticate(self.fin)

    def test_assign_ok_updates_resolution_and_audits(self):
        resp = self.client.post('/api/partners/%d/slab/' % self.partner.id,
                                {'slab_code': 'TYPE_1',
                                 'effective_month': '2026-07-01',
                                 'note': 'test'})
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['slab_resolution']['slab_code'], 'TYPE_1')
        self.assertEqual(resp.data['slab_resolution']['source'],
                         partner_slabs.SOURCE_ASSIGNMENT)
        self.assertTrue(models.AuditLog.objects.filter(
            action='PARTNER_SLAB_ASSIGNED').exists())

    def test_non_first_of_month_is_loud_400(self):
        resp = self.client.post('/api/partners/%d/slab/' % self.partner.id,
                                {'slab_code': 'TYPE_1',
                                 'effective_month': '2026-07-15'})
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(self.partner.slab_assignments.count(), 0)

    def test_retired_slab_is_loud_400(self):
        resp = self.client.post('/api/partners/%d/slab/' % self.partner.id,
                                {'slab_code': 'OLD',
                                 'effective_month': '2026-07-01'})
        self.assertEqual(resp.status_code, 400)

    def test_slab_assign_role_gated_to_finance_admin(self):
        self.client.force_authenticate(self.ops)   # Ops may edit aliases, NOT slabs
        resp = self.client.post('/api/partners/%d/slab/' % self.partner.id,
                                {'slab_code': 'TYPE_1',
                                 'effective_month': '2026-07-01'})
        self.assertEqual(resp.status_code, 403)

    def test_slabs_list_shows_active_only(self):
        resp = self.client.get('/api/partners/slabs/')
        self.assertEqual(resp.status_code, 200)
        codes = [s['code'] for s in resp.data]
        self.assertIn('TYPE_1', codes)
        self.assertNotIn('OLD', codes)   # retired slab is not assignable
