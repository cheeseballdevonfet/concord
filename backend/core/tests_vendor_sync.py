"""DR-3 Vendor / Partner sync - behavior proofs.

What must hold (the roadmap's DoD, RED->GREEN):
  - a payload STAGES + classifies without touching the Partner master;
  - match is partner_code FIRST, canonical normalized_key / alias fallback;
  - a changed code / gst / type / tds is a CONFLICT and commit NEVER applies
    it (conflict-not-overwrite proven against the stored partner);
  - an unrecognised enum token is an ERROR row, never guessed into a member;
  - commit is Finance/Admin-gated, audited at every write, refuses a
    re-commit, and applies ONLY additive outcomes (create / NULL-code fill /
    alias add);
  - the permission matrix derives the new gate; vendor_sync never imports
    engine.py (seam (a) untouched).

Fixtures are SYNTHETIC (seam (c): no real vendor data exists in the repo -
the A-1 sample is still owed, so the payload key set is the PROVISIONAL
mapping in vendor_sync.PAYLOAD_KEYS).
"""
import json

from django.test import TestCase
from rest_framework.test import APITestCase

from core import models, users, vendor_sync
from core.ingestion import resolve_partner_detail


def _item(**over):
    """A fully-populated payload item shaped like the REAL /api/vendors/list
    record (s49 re-firm): identity keys short_code / organization_name /
    sales_manager / state + email, plus the commercial fields the API does
    NOT carry (type / gst_registered / tds_basis) supplied here so the
    create + conflict paths stay exercised. Friendly kwarg aliases (code /
    name / rm) map onto the real payload keys so the behaviour tests read
    cleanly; a value of None deletes the key."""
    base = {
        'short_code': 'VC-001',
        'organization_name': 'Fresh Vendor Services',
        'state': 'Maharashtra',
        'type': 'TYPE_1',
        'gst_registered': True,
        'tds_basis': 'ORGANISATION',
        'email': 'ops@freshvendor.example',
        'sales_manager': 'RM One',
    }
    alias = {'code': 'short_code', 'name': 'organization_name',
             'rm': 'sales_manager'}
    for k, v in over.items():
        k = alias.get(k, k)
        if v is None:
            base.pop(k, None)
        else:
            base[k] = v
    return base


def _stage(items, label='test-payload'):
    return vendor_sync.stage_payload(items, source_label=label)


def _row(batch, index=0):
    return batch.rows.get(source_index=index)


class VendorSyncBase(TestCase):
    def setUp(self):
        self.coded = models.Partner.objects.create(
            name='Coded Partner', partner_code='VC-100',
            partner_type=models.PartnerType.TYPE_1, gst_registered=True,
            tds_basis=models.TdsBasis.ORGANISATION)
        self.plain = models.Partner.objects.create(
            name='Plain Partner',
            partner_type=models.PartnerType.TYPE_2, gst_registered=False,
            tds_basis=models.TdsBasis.INDIVIDUAL)
        self.aliased = models.Partner.objects.create(
            name='Aliased Partner',
            partner_type=models.PartnerType.TYPE_1, gst_registered=False,
            tds_basis=models.TdsBasis.INDIVIDUAL)
        models.PartnerAlias.objects.create(
            partner=self.aliased, raw_name='AP Insurance Services')


# ---------------------------------------------------------------------------
# Staging + payload parsing
# ---------------------------------------------------------------------------

class StageTests(VendorSyncBase):
    def test_stage_classifies_and_never_touches_partner_master(self):
        before = models.Partner.objects.count()
        batch = _stage([_item(extra_unknown_key='kept verbatim')])
        self.assertEqual(batch.status, models.VendorSyncBatchStatus.STAGED)
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertEqual(row.commit_blocked_reason, '')
        # Unknown payload keys survive in raw (PROVISIONAL-mapping safety).
        self.assertEqual(row.raw['extra_unknown_key'], 'kept verbatim')
        self.assertEqual(models.Partner.objects.count(), before)

    def test_stage_accepts_envelope_dict_and_audits(self):
        batch = _stage({'vendors': [_item()]}, label='file:sample.json')
        self.assertEqual(batch.rows.count(), 1)
        log = models.AuditLog.objects.filter(
            action='vendor_batch_staged', entity_id=str(batch.pk)).first()
        self.assertIsNotNone(log)
        self.assertEqual(log.after_values['source_label'], 'file:sample.json')

    def test_unparseable_payload_fails_loud(self):
        batch = _stage('not a payload')
        self.assertEqual(batch.status, models.VendorSyncBatchStatus.FAILED)
        self.assertNotEqual(batch.notes, '')
        self.assertEqual(batch.rows.count(), 0)

    def test_non_dict_item_is_error_row(self):
        batch = _stage(['just a string'])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)
        self.assertNotEqual(row.reason, '')

    def test_response_envelope_and_real_api_keys(self):
        """The REAL /api/vendors/list shape (s49): the list rides under
        `response`; identity comes from short_code / organization_name /
        sales_manager / state. Literal keys (NOT the helper) prove the
        re-firmed mapping - and that the record's human `name` is a CONTACT,
        never mistaken for the org."""
        payload = {
            'status': True,
            'message': 'Vendor list fetched successfully',
            'response': [{
                'short_code': 'VC-501',
                'organization_name': 'Real Shape Traders',
                'name': 'A Human Contact',          # contact, NOT the org
                'sales_manager': 'Manager Bee',
                'state': 'Karnataka',
                'email': 'ops@realshape.example',
                'mobile': '0000000000',
                'business_category': 'Gold',
            }],
            'pagination': {'current_page': 1, 'per_page': 15,
                           'total': 72, 'last_page': 5},
        }
        batch = vendor_sync.stage_payload(payload, source_label='api:list')
        self.assertEqual(batch.status, models.VendorSyncBatchStatus.STAGED)
        row = _row(batch)
        self.assertEqual(row.vendor_code, 'VC-501')
        self.assertEqual(row.name, 'Real Shape Traders')   # org, not contact
        self.assertEqual(row.rm, 'Manager Bee')
        self.assertEqual(row.state, 'Karnataka')
        self.assertEqual(row.email, 'ops@realshape.example')
        # The contact name + CRM tier survive verbatim as raw provenance.
        self.assertEqual(row.raw['name'], 'A Human Contact')
        self.assertEqual(row.raw['business_category'], 'Gold')

    def test_real_api_row_is_new_but_commit_blocked_on_the_gap(self):
        """The real API carries NO partner_type / gst / tds (the three
        REQUIRED_FOR_CREATE fields), so a NEW partner from it stages but the
        commit is BLOCKED - identity + state load, money fields never
        guessed (NO SILENT WRONG PAYOUT)."""
        row = _row(_stage([{
            'short_code': 'VC-777', 'organization_name': 'Gap Co',
            'state': 'Delhi', 'email': 'x@gap.example',
            'sales_manager': 'RM Gap',
        }]))
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        for needed in ('partner_type', 'gst_registered', 'tds_basis'):
            self.assertIn(needed, row.commit_blocked_reason)
        self.assertEqual(row.state, 'Delhi')


# ---------------------------------------------------------------------------
# Classification vs the Partner master
# ---------------------------------------------------------------------------

class ClassifyTests(VendorSyncBase):
    def test_match_by_code_first(self):
        row = _row(_stage([_item(code='VC-100', name='Coded Partner',
                                 gst_registered=True)]))
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertEqual(row.match_basis, 'code')
        self.assertEqual(row.matched_partner, self.coded)

    def test_match_by_canonical_name_trivial_noise(self):
        row = _row(_stage([_item(code=None, name='  plain   PARTNER ',
                                 type='TYPE_2', gst_registered=False,
                                 tds_basis='INDIVIDUAL')]))
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertEqual(row.match_basis, 'name')
        self.assertEqual(row.matched_partner, self.plain)

    def test_match_via_alias(self):
        row = _row(_stage([_item(code=None, name='AP Insurance Services',
                                 type='TYPE_1', gst_registered=False,
                                 tds_basis='INDIVIDUAL')]))
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertEqual(row.match_basis, 'alias')
        self.assertEqual(row.matched_partner, self.aliased)

    def test_code_and_name_pointing_at_different_partners_is_conflict(self):
        row = _row(_stage([_item(code='VC-100', name='Plain Partner')]))
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertIn('identity', row.diff)

    def test_changed_gst_is_conflict_with_diff(self):
        row = _row(_stage([_item(code=None, name='Plain Partner',
                                 type='TYPE_2', gst_registered=True,
                                 tds_basis='INDIVIDUAL')]))
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertEqual(row.diff['gst_registered'],
                         {'current': False, 'vendor': True})

    def test_changed_type_is_conflict(self):
        row = _row(_stage([_item(code='VC-100', name='Coded Partner',
                                 type='TYPE_2')]))
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertIn('partner_type', row.diff)

    def test_changed_code_is_conflict(self):
        row = _row(_stage([_item(code='VC-999', name='Coded Partner')]))
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertEqual(row.diff['partner_code'],
                         {'current': 'VC-100', 'vendor': 'VC-999'})

    def test_changed_tds_basis_is_conflict(self):
        row = _row(_stage([_item(code='VC-100', name='Coded Partner',
                                 tds_basis='INDIVIDUAL')]))
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertIn('tds_basis', row.diff)

    def test_null_code_fill_is_a_proposal_not_a_conflict(self):
        row = _row(_stage([_item(code='VC-200', name='Plain Partner',
                                 type='TYPE_2', gst_registered=False,
                                 tds_basis='INDIVIDUAL')]))
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertEqual(row.diff['proposals']['code_fill'], 'VC-200')

    def test_new_spelling_on_code_match_is_alias_proposal(self):
        row = _row(_stage([_item(code='VC-100',
                                 name='Coded Partner Pvt Ltd')]))
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertEqual(row.diff['proposals']['alias_add'],
                         'Coded Partner Pvt Ltd')

    def test_absent_fields_are_never_compared(self):
        # Only the name arrives: absence is not a change - clean MATCHED.
        row = _row(_stage([{'organization_name': 'Plain Partner'}]))
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertEqual(row.diff.get('proposals', {}), {})

    def test_unrecognised_type_token_is_error_never_guessed(self):
        row = _row(_stage([_item(type='PLATINUM')]))
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)
        self.assertIn('PLATINUM', row.reason)

    def test_non_bool_gst_is_error(self):
        row = _row(_stage([_item(gst_registered='yes')]))
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)

    def test_missing_name_is_error(self):
        row = _row(_stage([_item(name=None)]))
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)

    def test_new_missing_required_fields_is_commit_blocked(self):
        row = _row(_stage([{'organization_name': 'Brand New Vendor'}]))
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        for needed in ('partner_type', 'gst_registered', 'tds_basis'):
            self.assertIn(needed, row.commit_blocked_reason)

    def test_in_batch_duplicate_code_and_name_are_errors(self):
        batch = _stage([
            _item(),
            _item(name='Other Name Same Code'),
            _item(code='VC-777', name='Fresh Vendor Services'),
        ])
        self.assertEqual(_row(batch, 0).status, models.VendorRowStatus.NEW)
        self.assertEqual(_row(batch, 1).status, models.VendorRowStatus.ERROR)
        self.assertIn('duplicate', _row(batch, 1).reason.lower())
        self.assertEqual(_row(batch, 2).status, models.VendorRowStatus.ERROR)


# ---------------------------------------------------------------------------
# Commit: additive-only, audited, conflict-never-applied
# ---------------------------------------------------------------------------

class CommitTests(VendorSyncBase):
    def setUp(self):
        super().setUp()
        self.finance = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)

    def test_commit_creates_new_partner_and_audits(self):
        batch = _stage([_item()])
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['created'], 1)
        p = models.Partner.objects.get(name='Fresh Vendor Services')
        self.assertEqual(p.partner_code, 'VC-001')
        self.assertEqual(p.partner_type, models.PartnerType.TYPE_1)
        self.assertTrue(p.gst_registered)
        self.assertEqual(p.tds_basis, models.TdsBasis.ORGANISATION)
        self.assertEqual(p.emails, ['ops@freshvendor.example'])
        self.assertEqual(p.rm, 'RM One')
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.COMMITTED)
        self.assertEqual(row.matched_partner, p)
        self.assertTrue(models.AuditLog.objects.filter(
            action='vendor_partner_created', entity_id=str(p.pk)).exists())
        batch.refresh_from_db()
        self.assertEqual(batch.status,
                         models.VendorSyncBatchStatus.COMMITTED)
        self.assertEqual(batch.committed_by, self.finance)
        self.assertTrue(models.AuditLog.objects.filter(
            action='vendor_batch_committed',
            entity_id=str(batch.pk)).exists())

    def test_commit_fills_null_code_and_audits(self):
        batch = _stage([_item(code='VC-200', name='Plain Partner',
                              type='TYPE_2', gst_registered=False,
                              tds_basis='INDIVIDUAL')])
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['code_filled'], 1)
        self.plain.refresh_from_db()
        self.assertEqual(self.plain.partner_code, 'VC-200')
        log = models.AuditLog.objects.get(action='vendor_code_assigned')
        self.assertEqual(log.before_values['partner_code'], None)
        self.assertEqual(log.after_values['partner_code'], 'VC-200')

    def test_commit_adds_alias_via_partner_service(self):
        batch = _stage([_item(code='VC-100', name='Coded Partner Pvt Ltd')])
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['aliases_added'], 1)
        partner, basis = resolve_partner_detail('Coded Partner Pvt Ltd')
        self.assertEqual(partner, self.coded)
        self.assertEqual(basis, 'alias')
        self.assertTrue(models.AuditLog.objects.filter(
            action='partner_alias_added').exists())

    def test_conflict_row_is_never_applied(self):
        batch = _stage([_item(code=None, name='Plain Partner', type='TYPE_2',
                              gst_registered=True, tds_basis='INDIVIDUAL')])
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.plain.refresh_from_db()
        self.assertFalse(self.plain.gst_registered)     # NOT overwritten
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertEqual(len(summary['skipped']), 1)
        self.assertEqual(summary['skipped'][0]['source_index'], 0)

    def test_blocked_new_row_is_skipped_loudly(self):
        batch = _stage([{'organization_name': 'Brand New Vendor'}])
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['created'], 0)
        self.assertEqual(len(summary['skipped']), 1)
        self.assertIn('partner_type', summary['skipped'][0]['reason'])
        self.assertFalse(models.Partner.objects.filter(
            name='Brand New Vendor').exists())

    def test_recommit_refused(self):
        batch = _stage([_item()])
        vendor_sync.commit_batch(batch, actor=self.finance)
        with self.assertRaises(ValueError):
            vendor_sync.commit_batch(batch, actor=self.finance)

    def test_stale_staging_new_flips_to_conflict(self):
        batch = _stage([_item()])
        # The partner master moved between staging and commit: the same
        # vendor appeared canonically. The stale NEW must NOT double-create.
        models.Partner.objects.create(
            name='Fresh Vendor Services',
            partner_type=models.PartnerType.TYPE_1, gst_registered=True,
            tds_basis=models.TdsBasis.ORGANISATION)
        vendor_sync.commit_batch(batch, actor=self.finance)
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertIn('since staging', row.reason)
        self.assertEqual(models.Partner.objects.filter(
            name='Fresh Vendor Services').count(), 1)

    def test_clean_matched_row_commits_as_accepted_noop(self):
        batch = _stage([{'organization_name': 'Plain Partner'}])
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['accepted'], 1)
        self.assertEqual(_row(batch).status,
                         models.VendorRowStatus.COMMITTED)

    def test_commit_creates_partner_with_mapped_state_code(self):
        batch = _stage([_item(state='Karnataka')])
        vendor_sync.commit_batch(batch, actor=self.finance)
        p = models.Partner.objects.get(name='Fresh Vendor Services')
        self.assertEqual(p.state_code, models.IndianState.KA)   # 29

    def test_commit_creates_partner_unknown_state_left_blank(self):
        batch = _stage([_item(state='Atlantis')])
        vendor_sync.commit_batch(batch, actor=self.finance)
        p = models.Partner.objects.get(name='Fresh Vendor Services')
        self.assertEqual(p.state_code, '')          # never guessed

    def test_commit_fills_blank_state_on_matched_partner_and_audits(self):
        self.assertEqual(self.plain.state_code, '')
        batch = _stage([_item(code=None, name='Plain Partner', type='TYPE_2',
                              gst_registered=False, tds_basis='INDIVIDUAL',
                              state='Punjab')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertEqual(row.diff['proposals']['state_fill'],
                         models.IndianState.PB)     # 03
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['state_filled'], 1)
        self.plain.refresh_from_db()
        self.assertEqual(self.plain.state_code, models.IndianState.PB)
        log = models.AuditLog.objects.get(
            action='vendor_state_assigned', entity_id=str(self.plain.pk))
        self.assertEqual(log.before_values['state_code'], '')
        self.assertEqual(log.after_values['state_code'],
                         models.IndianState.PB)

    def test_matched_partner_with_existing_state_is_not_refilled(self):
        self.plain.state_code = models.IndianState.MH
        self.plain.save()
        batch = _stage([_item(code=None, name='Plain Partner', type='TYPE_2',
                              gst_registered=False, tds_basis='INDIVIDUAL',
                              state='Punjab')])
        row = _row(batch)
        self.assertNotIn('state_fill', row.diff.get('proposals', {}))
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['state_filled'], 0)
        self.plain.refresh_from_db()
        self.assertEqual(self.plain.state_code, models.IndianState.MH)

    def test_matched_unrecognised_state_notes_and_never_fills(self):
        batch = _stage([_item(code=None, name='Plain Partner', type='TYPE_2',
                              gst_registered=False, tds_basis='INDIVIDUAL',
                              state='Atlantis')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertNotIn('state_fill', row.diff.get('proposals', {}))
        self.assertIn('Atlantis', row.diff.get('state_note', ''))
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['state_filled'], 0)
        self.plain.refresh_from_db()
        self.assertEqual(self.plain.state_code, '')     # never guessed


# ---------------------------------------------------------------------------
# API surface + role gate
# ---------------------------------------------------------------------------

class ApiTests(APITestCase):
    def setUp(self):
        self.finance = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)

    def _import(self, payload):
        self.client.force_authenticate(self.finance)
        return self.client.post('/api/vendors/sync/import/', payload,
                                format='json')

    def test_import_list_detail_roundtrip(self):
        resp = self._import([_item()])
        self.assertEqual(resp.status_code, 201)
        batch_id = resp.data['id']
        listing = self.client.get('/api/vendors/sync/')
        self.assertEqual(listing.status_code, 200)
        self.assertTrue(any(b['id'] == batch_id for b in
                            listing.data['batches']))
        detail = self.client.get('/api/vendors/sync/%d/' % batch_id)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.data['rows'][0]['status'], 'NEW')

    def test_import_refuses_unparseable_payload(self):
        resp = self._import({'unexpected': 'shape'})
        self.assertEqual(resp.status_code, 400)

    def test_commit_role_gate(self):
        batch_id = self._import([_item()]).data['id']
        url = '/api/vendors/sync/%d/commit/' % batch_id
        for user in (self.viewer, self.ops):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.post(url).status_code, 403)
        self.assertFalse(models.Partner.objects.filter(
            name='Fresh Vendor Services').exists())
        self.client.force_authenticate(self.finance)
        resp = self.client.post(url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['summary']['created'], 1)
        self.assertTrue(models.Partner.objects.filter(
            name='Fresh Vendor Services').exists())

    def test_recommit_is_a_loud_400(self):
        batch_id = self._import([_item()]).data['id']
        url = '/api/vendors/sync/%d/commit/' % batch_id
        self.client.force_authenticate(self.finance)
        self.assertEqual(self.client.post(url).status_code, 200)
        self.assertEqual(self.client.post(url).status_code, 400)

    def test_commit_unknown_batch_404(self):
        self.client.force_authenticate(self.finance)
        self.assertEqual(
            self.client.post('/api/vendors/sync/99999/commit/').status_code,
            404)

    def test_import_requires_auth(self):
        resp = self.client.post('/api/vendors/sync/import/', [_item()],
                                format='json')
        self.assertIn(resp.status_code, (401, 403))


# ---------------------------------------------------------------------------
# FULL-CHAIN: permission matrix + no-engine invariant
# ---------------------------------------------------------------------------

class WiringTests(TestCase):
    def test_permission_matrix_has_vendor_commit_capability(self):
        matrix = users.permission_matrix()
        cap = None
        for group in matrix['groups']:
            for c in group['capabilities']:
                if c['key'] == 'vendor_commit':
                    cap = c
        self.assertIsNotNone(cap)
        self.assertTrue(cap['allow']['FINANCE'])
        self.assertTrue(cap['allow']['ADMIN'])
        self.assertFalse(cap['allow']['OPERATIONS'])
        self.assertFalse(cap['allow']['VIEWER'])

    def test_service_does_not_import_engine(self):
        # The vendor sync administers partner IDENTITY; it computes no money
        # and never imports engine.py (seam (a) untouched).
        self.assertNotIn('engine', vars(vendor_sync))

    def test_sample_payload_file_stages_clean(self):
        # The shipped synthetic sample must stage without ERROR rows (it is
        # the sync_vendors command's demo payload; the REAL /api/vendors/list
        # shape as of s49 - list under `response`, real identity keys).
        import os
        path = os.path.join(os.path.dirname(vendor_sync.__file__),
                            'testdata', 'vendor_payload_sample.json')
        with open(path, 'r', encoding='ascii') as f:
            payload = json.load(f)
        batch = vendor_sync.stage_payload(payload,
                                          source_label='test:sample')
        counts = batch.counts()
        self.assertEqual(counts['ERROR'], 0)
        self.assertGreater(counts['total'], 0)


# ---------------------------------------------------------------------------
# State NAME -> statutory GST code (the s49 place-of-supply wire-through)
# ---------------------------------------------------------------------------

class StateNameToCodeTests(TestCase):
    def test_maps_statutory_names_case_and_space_insensitively(self):
        self.assertEqual(models.state_code_for_name('Maharashtra'),
                         models.IndianState.MH)     # 27
        self.assertEqual(models.state_code_for_name('  west   BENGAL '),
                         models.IndianState.WB)     # 19
        self.assertEqual(models.state_code_for_name('Delhi'),
                         models.IndianState.DL)     # 07

    def test_unknown_name_is_empty_never_guessed(self):
        self.assertEqual(models.state_code_for_name('Atlantis'), '')
        self.assertEqual(models.state_code_for_name(''), '')
        self.assertEqual(models.state_code_for_name(None), '')
