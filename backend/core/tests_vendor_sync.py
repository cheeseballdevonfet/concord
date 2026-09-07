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

Fixtures are SYNTHETIC (seam (c): no real vendor data exists in the repo).
The payload key set follows vendor_sync.PAYLOAD_KEYS: identity re-firmed to
the real API s49; the three commercial fields re-firmed s68 to the real
wire keys (RealApiCommercialKeyTests at the bottom - the legacy provisional
spellings stay accepted, pinned by test_legacy_provisional_keys_still_parse).
"""
import io
import json
import os
import tempfile

import openpyxl
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APITestCase

from core import models, users, vendor_sync
from core.ingestion import resolve_partner_detail


from core.tests_seam_imports import assert_no_engine_import


def _item(**over):
    """A fully-populated payload item shaped like the REAL /api/vendors/list
    record (s49 re-firm): identity keys short_code / organization_name /
    sales_manager / state + email, plus the LEGACY provisional commercial
    spellings (type / gst_registered / tds_basis - accepted as fallbacks
    since the s68 re-firm; the real wire keys live in _real_item) so the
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
        # Unknown payload keys survive in raw (payload-key-mapping safety).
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
        """A record missing the three REQUIRED_FOR_CREATE fields (the
        pre-2026-08-07 wire shape; since the s68 re-firm the live API does
        carry them) stages as NEW but the commit is BLOCKED - identity +
        state load, money fields never guessed (NO SILENT WRONG PAYOUT)."""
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

class GstinCarryTests(VendorSyncBase):
    """s63 partner-load S-1: the GSTIN rides the staging chain end to end -
    parsed + stored at stage, surfaced at review (fill proposal / material
    conflict / state_note), applied ONLY additively at commit (create +
    blank-fill; a differing value is a CONFLICT, never applied). With no
    state name, Partner.state_code DECODES from the GSTIN's statutory
    two-digit prefix - deterministic, never an inference; an out-of-range
    prefix leaves state unset + NOTES the row."""

    GSTIN_MH = '27ABCDE1234F1Z5'    # Maharashtra prefix (27)
    GSTIN_KA = '29ABCDE1234F1Z5'    # Karnataka prefix (29)
    GSTIN_BAD = '99ABCDE1234F1Z5'   # out-of-range prefix (99)

    def setUp(self):
        super().setUp()
        self.finance = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)

    def test_gstin_staged_on_the_row(self):
        row = _row(_stage([_item(gstin=self.GSTIN_MH)]))
        self.assertEqual(row.gstin, self.GSTIN_MH)

    def test_wrong_length_gstin_never_stored_row_noted(self):
        """A GSTIN is EXACTLY 15 chars. The real sheet carries a literal
        'Yes' flag-echo on 6 rows (s63 find) - a wrong-length token is
        never stored (blank = "not on record", fixable additively later;
        a stored garbage value would be unfixable - no partner-edit route
        exists). The row stages NEW with a LOUD note, and commit creates
        the partner WITHOUT a gstin and WITHOUT a decoded state."""
        for bad in ('Yes', 'yes', self.GSTIN_MH + 'X'):
            with self.subTest(bad=bad):
                batch = _stage([_item(gstin=bad, state=None)])
                row = _row(batch)
                self.assertEqual(row.status, models.VendorRowStatus.NEW)
                self.assertEqual(row.gstin, '')
                self.assertIn('not a 15-character GSTIN',
                              row.diff['gstin_note'])
                self.assertIn(repr(bad), row.diff['gstin_note'])
                self.assertEqual(row.raw['gstin'], bad)  # provenance kept
                batch.delete()
        batch = _stage([_item(gstin='Yes', state=None)])
        vendor_sync.commit_batch(batch, actor=self.finance)
        p = models.Partner.objects.get(name='Fresh Vendor Services')
        self.assertEqual(p.gstin, '')        # not on record, never 'Yes'
        self.assertEqual(p.state_code, '')   # nothing to decode

    def test_create_carries_gstin_and_decodes_state_from_prefix(self):
        batch = _stage([_item(gstin=self.GSTIN_MH, state=None)])
        vendor_sync.commit_batch(batch, actor=self.finance)
        p = models.Partner.objects.get(name='Fresh Vendor Services')
        self.assertEqual(p.gstin, self.GSTIN_MH)
        self.assertEqual(p.state_code, '27')
        log = models.AuditLog.objects.get(action='vendor_partner_created')
        self.assertEqual(log.after_values['gstin'], self.GSTIN_MH)
        self.assertEqual(log.after_values['state_code'], '27')

    def test_state_name_wins_over_gstin_prefix(self):
        # An explicit statement beats a decode: Karnataka name + MH prefix.
        batch = _stage([_item(gstin=self.GSTIN_MH, state='Karnataka')])
        vendor_sync.commit_batch(batch, actor=self.finance)
        p = models.Partner.objects.get(name='Fresh Vendor Services')
        self.assertEqual(p.state_code, '29')

    def test_out_of_range_prefix_notes_the_row_and_leaves_state_unset(self):
        batch = _stage([_item(gstin=self.GSTIN_BAD, state=None)])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertIn('99', row.diff['state_note'])
        self.assertIn('never guessed', row.diff['state_note'])
        vendor_sync.commit_batch(batch, actor=self.finance)
        p = models.Partner.objects.get(name='Fresh Vendor Services')
        self.assertEqual(p.state_code, '')          # unset, never guessed
        self.assertEqual(p.gstin, self.GSTIN_BAD)   # carried verbatim

    def test_matched_blank_gstin_is_a_fill_proposal_applied_and_audited(self):
        # self.coded has no gstin on record -> additive fill.
        batch = _stage([_item(code='VC-100', name='Coded Partner',
                              gstin=self.GSTIN_MH, state=None)])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertEqual(row.diff['proposals']['gstin_fill'], self.GSTIN_MH)
        # No state on record either: the prefix decode proposes the state.
        self.assertEqual(row.diff['proposals']['state_fill'], '27')
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        self.assertEqual(summary['gstin_filled'], 1)
        self.assertEqual(summary['state_filled'], 1)
        self.coded.refresh_from_db()
        self.assertEqual(self.coded.gstin, self.GSTIN_MH)
        self.assertEqual(self.coded.state_code, '27')
        log = models.AuditLog.objects.get(action='vendor_gstin_assigned')
        self.assertEqual(log.before_values['gstin'], '')
        self.assertEqual(log.after_values['gstin'], self.GSTIN_MH)
        self.assertEqual(log.after_values['partner'], 'Coded Partner')

    def test_matched_same_gstin_proposes_nothing(self):
        self.coded.gstin = self.GSTIN_MH
        self.coded.save()
        row = _row(_stage([_item(code='VC-100', name='Coded Partner',
                                 gstin=self.GSTIN_MH)]))
        self.assertEqual(row.status, models.VendorRowStatus.MATCHED)
        self.assertNotIn('gstin_fill', row.diff.get('proposals', {}))

    def test_differing_gstin_is_a_conflict_never_applied(self):
        self.coded.gstin = self.GSTIN_MH
        self.coded.save()
        batch = _stage([_item(code='VC-100', name='Coded Partner',
                              gstin=self.GSTIN_KA)])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertEqual(row.diff['gstin'],
                         {'current': self.GSTIN_MH, 'vendor': self.GSTIN_KA})
        vendor_sync.commit_batch(batch, actor=self.finance)
        self.coded.refresh_from_db()
        self.assertEqual(self.coded.gstin, self.GSTIN_MH)  # NOT overwritten

    def test_gstin_gained_since_staging_flips_to_conflict(self):
        batch = _stage([_item(code='VC-100', name='Coded Partner',
                              gstin=self.GSTIN_KA, state=None)])
        # Ground truth moves between staging and commit (code_fill mirror).
        self.coded.gstin = self.GSTIN_MH
        self.coded.save()
        summary = vendor_sync.commit_batch(batch, actor=self.finance)
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertIn('gained gstin', row.reason)
        self.assertEqual(summary['gstin_filled'], 0)
        self.coded.refresh_from_db()
        self.assertEqual(self.coded.gstin, self.GSTIN_MH)  # stale not applied

    def test_serializer_carries_gstin(self):
        from core.serializers import VendorRowSerializer
        row = _row(_stage([_item(gstin=self.GSTIN_MH)]))
        self.assertEqual(VendorRowSerializer(row).data['gstin'],
                         self.GSTIN_MH)


class SubBrokerExcelStageTests(VendorSyncBase):
    """s63 S-1: the sub-broker Excel on-ramp. The sheet vocabulary maps
    IN-PLATFORM (Regular->TYPE_1, SAAS->TYPE_2, GST Registered->true,
    Non-GST->false; TDS passes through into TdsBasis); headers match
    STRIPPED (the real 'Status for TDS  ' carries trailing spaces); an
    unrecognised token stages that row ERROR naming the value; sensitive
    columns (PAN / bank / contact name) NEVER enter the staging payload."""

    # The REAL sheet's header layout (probe 2026-08-03), incl. the
    # trailing-spaces TDS header and the sensitive columns the command
    # must NOT read.
    HEADERS = ['Sr. No', 'Business Category', 'Name', 'First Name',
               'Last Name', 'Email ID of Partner', 'Mobile', 'Address',
               'Organization Name', 'Short Code', 'Company PAN', 'GSTIN',
               'CIN', 'Agreement Date', 'Label', 'Domain Name',
               'Credential Mail Status', 'Bank Name', 'Bank Account Number',
               'Bank IFSC Code', 'Sales Manager', 'Created On', 'Status',
               'GST Registered', 'Status for TDS  ', 'Partner Type']

    def _sheet(self, rows, headers=None):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Sub-Broker List'
        ws.append(headers if headers is not None else self.HEADERS)
        for r in rows:
            ws.append(r)
        fd, path = tempfile.mkstemp(suffix='.xlsx')
        os.close(fd)
        wb.save(path)
        self.addCleanup(os.remove, path)
        return path

    def _values(self, org, code, email, gstin, gst, tds, ptype):
        # Column order matches HEADERS; sensitive cells carry sentinel
        # values the staged payload must never contain.
        return [1, 'Gold', 'A Human Contact', 'A', 'Human', email,
                '9999999999', 'An address', org, code, 'SENTINELPAN', gstin,
                'CIN123', '2026-01-01', 'lbl', 'dom', 'sent', 'A Bank',
                'SENTINELBANKACCT', 'IFSC0001', 'RM Person', '2026-01-01',
                'Active', gst, tds, ptype]

    def _stage_file(self, rows, headers=None):
        path = self._sheet(rows, headers=headers)
        out = io.StringIO()
        call_command('stage_subbroker_excel', '--file', path, stdout=out)
        return models.VendorSyncBatch.objects.latest('id'), out.getvalue()

    def test_regular_gst_org_row_maps_and_stages_clean(self):
        batch, out = self._stage_file([self._values(
            'Excel Partner One', 'SB-001', 'p1@x.example',
            '27ABCDE1234F1Z5', 'GST Registered', 'Organisation', 'Regular')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertEqual(row.commit_blocked_reason, '')
        self.assertEqual(row.name, 'Excel Partner One')
        self.assertEqual(row.vendor_code, 'SB-001')
        self.assertEqual(row.partner_type, models.PartnerType.TYPE_1)
        self.assertIs(row.gst_registered, True)
        self.assertEqual(row.tds_basis, models.TdsBasis.ORGANISATION)
        self.assertEqual(row.gstin, '27ABCDE1234F1Z5')
        self.assertEqual(row.email, 'p1@x.example')
        self.assertEqual(row.rm, 'RM Person')
        self.assertIn('Partner master untouched', out)

    def test_saas_non_gst_individual_row_maps(self):
        batch, _ = self._stage_file([self._values(
            'Excel Partner Two', 'SB-002', 'p2@x.example', '',
            'Non-GST', 'Individual', 'SAAS')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertEqual(row.partner_type, models.PartnerType.TYPE_2)
        self.assertIs(row.gst_registered, False)
        self.assertEqual(row.tds_basis, models.TdsBasis.INDIVIDUAL)
        self.assertEqual(row.gstin, '')

    def test_sensitive_columns_never_enter_the_payload(self):
        batch, _ = self._stage_file([self._values(
            'Excel Partner Three', 'SB-003', 'p3@x.example',
            '27ABCDE1234F1Z5', 'GST Registered', 'Organisation', 'Regular')])
        raw_json = json.dumps(_row(batch).raw)
        self.assertNotIn('SENTINELPAN', raw_json)
        self.assertNotIn('SENTINELBANKACCT', raw_json)
        self.assertNotIn('A Human Contact', raw_json)
        self.assertNotIn('An address', raw_json)
        self.assertNotIn('9999999999', raw_json)

    def test_unrecognised_tokens_stage_error_naming_the_value(self):
        batch, _ = self._stage_file([
            self._values('Bad Type Co', 'SB-004', '', '', 'GST Registered',
                         'Organisation', 'Weird-Type'),
            self._values('Bad Gst Co', 'SB-005', '', '', 'Maybe',
                         'Organisation', 'Regular'),
            self._values('Bad Tds Co', 'SB-006', '', '', 'Non-GST',
                         'Trust', 'Regular'),
        ])
        rows = list(batch.rows.order_by('source_index'))
        self.assertEqual([r.status for r in rows],
                         [models.VendorRowStatus.ERROR] * 3)
        self.assertIn("'Weird-Type'", rows[0].reason)
        self.assertIn("'Maybe'", rows[1].reason)
        self.assertIn("'Trust'", rows[2].reason)

    def test_gstin_flag_echo_yes_left_off_record_and_noted(self):
        """The real sheet's GSTIN column carries a literal 'Yes' on 6
        GST-registered rows (s63 find): staged with gstin '' + a LOUD
        gstin_note - never stored as a tax identifier."""
        batch, _ = self._stage_file([self._values(
            'Flag Echo Co', 'SB-008', '', 'Yes', 'GST Registered',
            'Organisation', 'Regular')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertEqual(row.gstin, '')
        self.assertIn('not a 15-character GSTIN', row.diff['gstin_note'])
        self.assertEqual(row.raw['gstin'], 'Yes')   # provenance kept

    def test_blank_gst_cell_is_not_supplied_never_false(self):
        batch, _ = self._stage_file([self._values(
            'Blank Gst Co', 'SB-007', '', '', '', 'Organisation', 'Regular')])
        row = _row(batch)
        self.assertIsNone(row.gst_registered)          # tri-state, no guess
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertIn('gst_registered', row.commit_blocked_reason)

    def test_missing_required_header_is_a_loud_refusal(self):
        headers = [h for h in self.HEADERS if h != 'Partner Type']
        path = self._sheet([], headers=headers)
        with self.assertRaises(CommandError) as ctx:
            call_command('stage_subbroker_excel', '--file', path,
                         stdout=io.StringIO())
        self.assertIn('Partner Type', str(ctx.exception))
        self.assertEqual(models.VendorSyncBatch.objects.count(), 0)

    def test_stage_never_touches_the_partner_master(self):
        before = models.Partner.objects.count()
        self._stage_file([self._values(
            'Excel Partner Nine', 'SB-009', '', '27ABCDE1234F1Z5',
            'GST Registered', 'Organisation', 'Regular')])
        self.assertEqual(models.Partner.objects.count(), before)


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
        self.assertEqual(models.VendorSyncBatch.objects.count(), 0)

    def test_import_role_gate(self):
        # AUD-E3-002 (s87): staging is a WRITE surface - a VIEWER is
        # refused BEFORE anything is staged; Operations (the data-flow
        # operator, peer to recon.MIS_UPLOAD_ROLES) still stages.
        self.client.force_authenticate(self.viewer)
        resp = self.client.post('/api/vendors/sync/import/', [_item()],
                                format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.VendorSyncBatch.objects.count(), 0)
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/vendors/sync/import/', [_item()],
                                format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(models.VendorSyncBatch.objects.count(), 1)

    def test_list_reports_can_import(self):
        # The UI mirror rides the list payload (the can_commit pattern);
        # the import view stays the enforcement point.
        for user, expected in ((self.viewer, False), (self.ops, True),
                               (self.finance, True)):
            self.client.force_authenticate(user)
            listing = self.client.get('/api/vendors/sync/')
            self.assertEqual(listing.status_code, 200)
            self.assertEqual(listing.data['can_import'], expected,
                             user.role)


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

    def test_permission_matrix_has_vendor_import_capability(self):
        matrix = users.permission_matrix()
        cap = None
        for group in matrix['groups']:
            for c in group['capabilities']:
                if c['key'] == 'vendor_import':
                    cap = c
        self.assertIsNotNone(cap)
        self.assertTrue(cap['allow']['OPERATIONS'])
        self.assertTrue(cap['allow']['FINANCE'])
        self.assertTrue(cap['allow']['ADMIN'])
        self.assertFalse(cap['allow']['VIEWER'])

    def test_service_does_not_import_engine(self):
        # The vendor sync administers partner IDENTITY; it computes no money
        # and never imports engine.py (seam (a) untouched).
        # RECALIBRATED s107 follow-on 48 (AUD-A2-003 / AUD-A2-006).
        # This body used to be `assertNotIn('engine', vars(...))`, which
        # by Python import semantics catches ONLY the `from core import
        # engine` spelling - `from core.engine import X`, `import
        # core.engine`, an `as` alias and any function-local import all
        # load engine.py and left it green. NO ASSERTION WAS DROPPED: the
        # count fell because both moved into assert_no_engine_import,
        # which makes the SAME name-binding assertion AND an AST walk over
        # every import statement at any depth. The helper's own behaviour
        # - that it catches all five spellings, flags calc_runs (which
        # imports the engine by design), and does not fire on innocent
        # imports - is pinned in tests_seam_imports.
        assert_no_engine_import(self, vendor_sync)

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


# ---------------------------------------------------------------------------
# s68 re-firm: the three commercial fields LIVE on the wire (2026-08-07 pull)
# ---------------------------------------------------------------------------

def _real_item(**over):
    """A payload item shaped like the REAL 2026-08-07 /api/vendors/list
    record: the three commercial fields now ride the wire under their real
    keys - partner_type ('Regular'/'SAAS'), GST_registered ('GST Registered'
    /'Non-GST'), tds_percentage_rate ('0'/'1'/'2'). A value of None deletes
    the key."""
    base = {
        'short_code': 'VC-201',
        'organization_name': 'Wire Vendor Services',
        'state': 'Maharashtra',
        'partner_type': 'Regular',
        'GST_registered': 'GST Registered',
        'tds_percentage_rate': '2',
        'email': 'wire@vendor.example',
        'sales_manager': 'RM Wire',
    }
    alias = {'code': 'short_code', 'name': 'organization_name'}
    for k, v in over.items():
        k = alias.get(k, k)
        if v is None:
            base.pop(k, None)
        else:
            base[k] = v
    return base


class RealApiCommercialKeyTests(VendorSyncBase):
    """Pins for the 2026-08-07 re-firm (docs/PARTNER_DETAILS_API.md): the
    exact wire vocabularies, the finance-2.10 rate->basis derivation
    (2% = organisation / 1% = individual - the basis DECIDES the rate, so
    reading the rate back is the client's own approved rule), and LOUD
    refusal of everything outside them. The real wire today carries a
    partner_type '0' record and 21 rate-0 records - neither may ever be
    guessed into a member."""

    def test_real_record_creates_with_all_three_fields(self):
        batch = _stage([_real_item()])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertEqual(row.partner_type, models.PartnerType.TYPE_1)
        self.assertIs(row.gst_registered, True)
        self.assertEqual(row.tds_basis, models.TdsBasis.ORGANISATION)
        self.assertEqual(row.commit_blocked_reason, '')
        self.assertIn('tds_note', row.diff)
        self.assertIn('finance 2.10', row.diff['tds_note'])

    def test_saas_nongst_rate1_map(self):
        batch = _stage([_real_item(partner_type='SAAS',
                                   GST_registered='Non-GST',
                                   tds_percentage_rate='1')])
        row = _row(batch)
        self.assertEqual(row.partner_type, models.PartnerType.TYPE_2)
        self.assertIs(row.gst_registered, False)
        self.assertEqual(row.tds_basis, models.TdsBasis.INDIVIDUAL)

    def test_partner_type_zero_is_error_never_guessed(self):
        batch = _stage([_real_item(partner_type='0')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)
        self.assertIn('partner type', row.reason)

    def test_gst_string_outside_vocab_is_error(self):
        batch = _stage([_real_item(GST_registered='Registered')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)
        self.assertIn('GST_registered', row.reason)

    def test_rate_zero_leaves_basis_unset_and_blocks_create(self):
        batch = _stage([_real_item(tds_percentage_rate='0')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertEqual(row.tds_basis, '')
        self.assertIn('tds_basis', row.commit_blocked_reason)
        self.assertIn('tds_note', row.diff)
        self.assertIn('never guessed', row.diff['tds_note'])

    def test_rate_outside_vocab_is_error(self):
        batch = _stage([_real_item(tds_percentage_rate='5')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)
        self.assertIn('tds_percentage_rate', row.reason)

    def test_rate_contradicting_explicit_basis_is_error(self):
        batch = _stage([_real_item(tds_basis='INDIVIDUAL',
                                   tds_percentage_rate='2')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)
        self.assertIn('contradicts', row.reason)

    def test_dual_type_keys_disagreeing_is_error(self):
        batch = _stage([_real_item(type='TYPE_2')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)
        self.assertIn('disagrees', row.reason)

    def test_integral_numeric_rate_parses_like_the_string(self):
        batch = _stage([_real_item(tds_percentage_rate=2)])
        row = _row(batch)
        self.assertEqual(row.tds_basis, models.TdsBasis.ORGANISATION)

    def test_real_gst_flip_on_matched_partner_is_conflict(self):
        # The 2026-08-07 cross-check found 6 real partners whose API
        # GST_registered contradicts the loaded master - that shape must
        # surface as CONFLICT and never touch the stored value.
        batch = _stage([_real_item(code='VC-100', name='Coded Partner',
                                   GST_registered='Non-GST')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.CONFLICT)
        self.assertIn('gst_registered', row.diff)
        self.coded.refresh_from_db()
        self.assertIs(self.coded.gst_registered, True)

    def test_legacy_provisional_keys_still_parse(self):
        batch = _stage([_item(code='VC-202', name='Legacy Keyed Vendor')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertEqual(row.partner_type, models.PartnerType.TYPE_1)
        self.assertIs(row.gst_registered, True)
        self.assertEqual(row.tds_basis, models.TdsBasis.ORGANISATION)
        self.assertEqual(row.commit_blocked_reason, '')

    def test_rate_zero_beside_explicit_basis_is_error(self):
        # 0% contradicts EVERY basis under finance 2.10 - the two-sources
        # disagreement rule applies, never a silent keep with a false
        # 'left unset' note (review s68).
        batch = _stage([_real_item(tds_basis='ORGANISATION',
                                   tds_percentage_rate='0')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)
        self.assertIn('confirm with finance', row.reason)

    def test_float_rate_parses_like_the_string(self):
        batch = _stage([_real_item(tds_percentage_rate=2.0)])
        row = _row(batch)
        self.assertEqual(row.tds_basis, models.TdsBasis.ORGANISATION)

    def test_real_partner_type_key_is_strict_wire_vocab(self):
        # The enum spellings ride the LEGACY 'type' key only; the real key
        # accepts exactly the wire vocabulary its error message states.
        batch = _stage([_real_item(partner_type='TYPE_1')])
        row = _row(batch)
        self.assertEqual(row.status, models.VendorRowStatus.ERROR)
        self.assertIn('Regular / SAAS', row.reason)

    def test_wire_tds_map_is_the_finance_210_inversion(self):
        # Tripwire (review s68): the rate->basis map is finance 2.10 read
        # backwards (organisation 2% / individual 1%; models.TdsBasis
        # docstring). A finance TDS % change breaks the inversion - this
        # pin makes any casual edit of the map trip loudly; re-signing it
        # is a deliberate act with written basis.
        self.assertEqual(vendor_sync._WIRE_TDS_RATES,
                         {'2': models.TdsBasis.ORGANISATION,
                          '1': models.TdsBasis.INDIVIDUAL,
                          '0': None})
