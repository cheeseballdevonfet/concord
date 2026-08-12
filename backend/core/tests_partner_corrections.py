"""SPRINT_PAYOUT_GUARDS slice 4 - the audited partner-correction route.

THE GAP THIS CLOSES was self-inflicted. An audit finding said "the only route
to edit a partner's commercial fields is the bare Django admin, ungated and
unaudited"; s87 read that as *lock the admin* when it meant *there is one route
and it is the wrong one*. The back door closed and no front door opened, so
there was NO sanctioned way to correct gst_registered / tds_basis /
partner_type / state_code / gstin at all - verified: no update endpoint, no
update service, vendor_sync additive-only BY DESIGN (a changed value is a
CONFLICT it deliberately never applies), no management command.

It matters now because the client is answering exactly these questions: items 6
and 7 of the 31-item mail ask finance to adjudicate GST status for six partners
and TDS rate for six more, and one correction (MMPL -> Non-GST) is already
confirmed and waiting.

What the route is: partners.update_partner_commercials + PATCH
/api/partners/<pk>/, PARTNER_EDIT_ROLES-gated, validated at ENTRY with the SAME
validators create_partner uses (never a second copy that can drift), and ONE
AuditLog row per correction carrying before -> after. The audit row is the whole
point: the admin route it replaces wrote none.

Fixtures are SYNTHETIC (seam (c)); nothing here computes money or imports
engine.py (seam (a)); nothing is sent (seam (b)). Applying a REAL partner's
correction is a separate, individually signed-off act.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APITestCase

from core import ingestion, models, partners, users


def _partner(**kw):
    fields = dict(name='Correctable Partner',
                  partner_type=models.PartnerType.TYPE_1,
                  gst_registered=True,
                  tds_basis=models.TdsBasis.ORGANISATION,
                  state_code='19', gstin='19AAAAA0000A1Z5')
    fields.update(kw)
    return models.Partner.objects.create(**fields)


def _audit(action='partner_commercials_updated'):
    return models.AuditLog.objects.filter(action=action)


class UpdateServiceTests(TestCase):
    def setUp(self):
        self.partner = _partner()
        self.actor = models.User.objects.create_user(
            'pcfin', password='x', role=models.Role.FINANCE)

    def _update(self, **changes):
        return partners.update_partner_commercials(
            self.partner, changes, actor=self.actor)

    # --- each field, corrected and audited --------------------------------

    def test_gst_registered_corrected_and_audited(self):
        result = self._update(gst_registered=False)
        self.partner.refresh_from_db()
        self.assertFalse(self.partner.gst_registered)
        self.assertEqual(result['changed']['gst_registered'],
                         {'from': True, 'to': False})
        row = _audit().get()
        self.assertEqual(row.entity_type, 'Partner')
        self.assertEqual(row.entity_id, str(self.partner.pk))
        self.assertEqual(row.actor_id, self.actor.pk)
        self.assertEqual(row.before_values['gst_registered'], True)
        self.assertEqual(row.after_values['gst_registered'], False)

    def test_tds_basis_corrected_and_audited(self):
        self._update(tds_basis=models.TdsBasis.INDIVIDUAL)
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.tds_basis, models.TdsBasis.INDIVIDUAL)
        row = _audit().get()
        self.assertEqual(row.before_values['tds_basis'],
                         models.TdsBasis.ORGANISATION)

    def test_partner_type_corrected_and_audited(self):
        self._update(partner_type=models.PartnerType.TYPE_2)
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.partner_type, models.PartnerType.TYPE_2)
        self.assertEqual(_audit().count(), 1)

    def test_state_code_corrected_and_audited(self):
        self._update(state_code='27')
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.state_code, '27')
        self.assertEqual(_audit().count(), 1)

    def test_gstin_corrected_and_audited(self):
        self._update(gstin='27BBBBB1111B1Z5')
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.gstin, '27BBBBB1111B1Z5')
        self.assertEqual(_audit().count(), 1)

    def test_several_fields_are_ONE_audited_correction(self):
        self._update(gst_registered=False,
                     tds_basis=models.TdsBasis.INDIVIDUAL)
        row = _audit().get()
        self.assertEqual(set(row.before_values), {'gst_registered',
                                                  'tds_basis'})
        self.assertEqual(set(row.after_values), {'gst_registered',
                                                 'tds_basis'})

    # --- LOUD refusals, nothing written -----------------------------------

    def _refused(self, **changes):
        with self.assertRaises(ValueError) as ctx:
            self._update(**changes)
        self.partner.refresh_from_db()
        self.assertEqual(_audit().count(), 0)
        return str(ctx.exception)

    def test_unknown_field_refused_naming_the_allowed_set(self):
        msg = self._refused(name='Renamed Partner')
        self.assertIn('name', msg)
        for field in partners.COMMERCIAL_FIELDS:
            self.assertIn(field, msg)

    def test_partner_code_is_not_correctable_here(self):
        # Identity, not commerce - vendor_sync fills an EMPTY code additively
        # and a changed one is a CONFLICT by design.
        self.assertIn('partner_code', self._refused(partner_code='XYZ1'))

    def test_empty_change_set_refused(self):
        self._refused()

    def test_unknown_partner_type_refused_naming_the_members(self):
        msg = self._refused(partner_type='TYPE_9')
        for value in models.PartnerType.values:
            self.assertIn(value, msg)

    def test_unknown_tds_basis_refused_naming_the_members(self):
        msg = self._refused(tds_basis='SOMETHING')
        for value in models.TdsBasis.values:
            self.assertIn(value, msg)

    def test_non_boolean_gst_token_refused_never_coerced(self):
        # 'yes' / 1 are never guessed into a boolean: GST steers whether the
        # payout re-adds GST. The create_partner discipline, reused.
        for token in ('yes', 'true', 1, 'False'):
            self._refused(gst_registered=token)
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.gst_registered)

    def test_bad_state_code_refused(self):
        self.assertIn('state_code', self._refused(state_code='99'))

    def test_over_long_gstin_refused_never_truncated(self):
        msg = self._refused(gstin='27BBBBB1111B1Z5EXTRA')
        self.assertIn('15', msg)

    # --- no-op discipline --------------------------------------------------

    def test_setting_the_same_value_writes_no_audit_row(self):
        result = self._update(gst_registered=True)
        self.assertEqual(result['changed'], {})
        self.assertEqual(_audit().count(), 0)

    def test_a_mixed_call_records_only_what_actually_changed(self):
        self._update(gst_registered=True,          # unchanged
                     tds_basis=models.TdsBasis.INDIVIDUAL)
        row = _audit().get()
        self.assertEqual(set(row.after_values), {'tds_basis'})

    # --- the money-snapshot warning ---------------------------------------

    def _calculated_record(self):
        from core.tests_recon import make_insurer, make_policy
        batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source=models.PolicySource.UPLOAD)
        policy = make_policy(self.partner, make_insurer(),
                             policy_no='PC1', net_premium='100000.00',
                             batch=batch)
        return models.CommissionRecord.objects.create(
            policy=policy, status=models.CommissionStatus.CALCULATED,
            rate_used=Decimal('18'), gross_referral=Decimal('1000.00'),
            gst_amount=Decimal('180.00'), final_referral=Decimal('1180.00'),
            tds_pct=Decimal('2'), tds_amount=Decimal('20.00'),
            net_payable=Decimal('1160.00'))

    def test_a_money_field_change_warns_that_computed_records_are_stale(self):
        self._calculated_record()
        result = self._update(tds_basis=models.TdsBasis.INDIVIDUAL)
        warning = result['recompute_warning']
        self.assertIsNotNone(warning)
        self.assertIn('2026-07', warning)
        self.assertIn('1', warning)

    def test_no_warning_when_nothing_is_computed_yet(self):
        result = self._update(tds_basis=models.TdsBasis.INDIVIDUAL)
        self.assertIsNone(result['recompute_warning'])

    def test_a_presentation_field_change_does_not_warn(self):
        # state_code / gstin steer what a DOCUMENT prints, not what the engine
        # computed - there is nothing to recompute, so no false alarm.
        self._calculated_record()
        result = self._update(state_code='27')
        self.assertIsNone(result['recompute_warning'])


class UpdateApiTests(APITestCase):
    def setUp(self):
        self.partner = _partner()
        self.fin = models.User.objects.create_user(
            'pcapi', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.fin)

    def _url(self):
        return '/api/partners/%d/' % self.partner.pk

    def test_patch_applies_and_returns_the_correction(self):
        resp = self.client.patch(self._url(), {'gst_registered': False},
                                 format='json')
        self.assertEqual(resp.status_code, 200)
        self.partner.refresh_from_db()
        self.assertFalse(self.partner.gst_registered)
        self.assertEqual(resp.data['id'], self.partner.pk)
        self.assertIn('gst_registered', resp.data['correction']['changed'])

    def test_a_bad_value_is_a_loud_400_with_nothing_written(self):
        resp = self.client.patch(self._url(), {'gst_registered': 'yes'},
                                 format='json')
        self.assertEqual(resp.status_code, 400)
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.gst_registered)
        self.assertEqual(_audit().count(), 0)

    def test_unknown_partner_is_404(self):
        resp = self.client.patch('/api/partners/999999/',
                                 {'gst_registered': False}, format='json')
        self.assertEqual(resp.status_code, 404)

    def test_viewer_refused_403_nothing_written(self):
        viewer = models.User.objects.create_user(
            'pcview', password='x', role=models.Role.VIEWER)
        self.client.force_authenticate(viewer)
        resp = self.client.patch(self._url(), {'gst_registered': False},
                                 format='json')
        self.assertEqual(resp.status_code, 403)
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.gst_registered)
        self.assertEqual(_audit().count(), 0)

    def test_anonymous_refused_nothing_written(self):
        self.client.force_authenticate(None)
        resp = self.client.patch(self._url(), {'gst_registered': False},
                                 format='json')
        self.assertIn(resp.status_code, (401, 403))
        self.partner.refresh_from_db()
        self.assertTrue(self.partner.gst_registered)
        self.assertEqual(_audit().count(), 0)

    def test_the_read_side_is_untouched(self):
        self.assertEqual(self.client.get(self._url()).status_code, 200)


class WiringTests(TestCase):
    def test_permission_matrix_carries_the_correction_capability(self):
        matrix = users.permission_matrix()
        rows = [c for g in matrix['groups'] for c in g['capabilities']]
        row = next(c for c in rows if c['key'] == 'partner_commercials_edit')
        for role in models.Role.values:
            self.assertEqual(row['allow'][role],
                             role in partners.PARTNER_EDIT_ROLES)

    def test_the_audit_action_is_labelled_for_the_audit_screen(self):
        # The frontend auditActionMeta map is asserted by its own vitest; this
        # pins the SERVER half - the action name the screen must know about.
        self.assertEqual(partners.CORRECTION_AUDIT_ACTION,
                         'partner_commercials_updated')

    def test_service_does_not_import_engine(self):
        self.assertNotIn('engine', dir(partners))


# ---------------------------------------------------------------------------
# s97 - the CANONICAL RENAME (the answered Kalpavruksh spelling)
# ---------------------------------------------------------------------------
# Pooja, 2026-08-12: "Yes all are same. we will go with 'Kalpavruksh
# Financial Services (GM Finance)'". The platform had no route to apply a
# settled canonical name - update_partner_commercials refuses a name change
# by design, correctly, and nothing else offered one.

class RenamePartnerTests(TestCase):
    def setUp(self):
        self.actor = models.User.objects.create_user(
            'renamer', password='x', role=models.Role.ADMIN)
        self.partner = models.Partner.objects.create(
            name='Kalpavruksh Financial Services',
            partner_type=models.PartnerType.TYPE_1, gst_registered=False,
            tds_basis=models.TdsBasis.INDIVIDUAL)

    def test_rename_keeps_the_old_spelling_resolvable(self):
        out = partners.rename_partner(
            self.partner, 'Kalpavruksh Financial Services (GM Finance)',
            actor=self.actor, note='Pooja 2026-08-12')
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.name,
                         'Kalpavruksh Financial Services (GM Finance)')
        self.assertEqual(out['from'], 'Kalpavruksh Financial Services')
        # THE POINT: every row that ever carried the old name still resolves.
        self.assertEqual(
            ingestion.resolve_partner('Kalpavruksh Financial Services'),
            self.partner)
        self.assertEqual(
            ingestion.resolve_partner(
                'Kalpavruksh Financial Services (GM Finance)'),
            self.partner)
        self.assertTrue(models.AuditLog.objects.filter(
            action=partners.RENAME_AUDIT_ACTION,
            entity_id=str(self.partner.pk)).exists())

    def test_rename_onto_another_partner_is_refused_as_a_merge(self):
        other = models.Partner.objects.create(
            name='Other Partner', partner_type=models.PartnerType.TYPE_1,
            gst_registered=False, tds_basis=models.TdsBasis.INDIVIDUAL)
        with self.assertRaises(ValueError) as ctx:
            partners.rename_partner(self.partner, 'other partner')
        self.assertIn('MERGE', str(ctx.exception))
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.name, 'Kalpavruksh Financial Services')
        self.assertEqual(other.name, 'Other Partner')

    def test_rename_onto_another_partners_alias_is_refused(self):
        other = models.Partner.objects.create(
            name='Third Partner', partner_type=models.PartnerType.TYPE_1,
            gst_registered=False, tds_basis=models.TdsBasis.INDIVIDUAL)
        partners.add_alias(other, 'Third Co')
        with self.assertRaises(ValueError) as ctx:
            partners.rename_partner(self.partner, 'Third Co')
        self.assertIn('already an alias', str(ctx.exception))

    def test_rename_into_an_in_house_name_is_refused(self):
        with self.assertRaises(ValueError) as ctx:
            partners.rename_partner(self.partner,
                                    'BeyondSure Private Limited')
        self.assertIn('in-house', str(ctx.exception))
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.name, 'Kalpavruksh Financial Services')

    def test_an_empty_name_is_refused(self):
        for bad in ('', '   ', None):
            with self.assertRaises(ValueError):
                partners.rename_partner(self.partner, bad)

    def test_renaming_to_the_same_name_writes_nothing(self):
        before = models.AuditLog.objects.count()
        out = partners.rename_partner(self.partner,
                                      'Kalpavruksh Financial Services')
        self.assertIsNone(out['alias'])
        self.assertEqual(models.AuditLog.objects.count(), before)
