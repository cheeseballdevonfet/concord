"""Master-data onboarding behavior suite (the resolve-and-recheck loop).

Sprint brief: docs/SPRINT_MASTER_ONBOARDING_PLAN.md. Covers the three routes
that make the s57 held-row instruction ("add it to the insurer master or an
alias, then re-ingest") reachable from the product:

  1.  POST /api/insurers/<pk>/aliases/  - map a raw spelling to an EXISTING
      insurer (insurers.add_alias; audited; a collision is a LOUD 400).
  1b. POST /api/insurers/               - create a canonical insurer
      (insurers.create_insurer; audited). Fail-safe by construction: a new
      insurer has no grid rows, so its policies HOLD at rate resolution -
      creating one can never mint a rate. Picker AUTO-creation stays banned
      (views.py InsurerListView note); this is a human, audited decision.
  2.  POST /api/partners/               - create a partner. THE REFUSAL IS
      THE POINT: the three vendor_sync.REQUIRED_FOR_CREATE money fields
      (partner_type / gst_registered / tds_basis) are MANDATORY with no
      default and no inference - partner_type SELECTS the rate grid, so a
      guess is a wrong payout for every policy the partner ever writes.
  3.  POST /api/ingestion/batches/<pk>/revalidate/ - re-run name RESOLUTION
      over the STORED staged rows (never a re-parse, never re-derived
      values); idempotent; refuses a CONSOLIDATED batch; ERROR rows stay
      ERROR (re-validation resolves names, it does not repair source data).

Role gates are tested the s57 way: anon + VIEWER refused WITH NOTHING
WRITTEN (the old ingestion fixture staged as a VIEWER and PASSED - that WAS
the hole). All fixtures synthetic (seam (c)); nothing here computes money or
imports engine.py (seam (a)); nothing is sent (seam (b)).
"""
from django.test import TestCase
from rest_framework.test import APITestCase

from core import ingestion, insurers, models, partners, users, vendor_sync
from core.tests_ingestion import row, seed_insurer, seed_partner, stage


from core.tests_seam_imports import assert_no_engine_import


def _audit_count(action=None):
    qs = models.AuditLog.objects.all()
    if action:
        qs = qs.filter(action=action)
    return qs.count()


# ---------------------------------------------------------------------------
# Task 1 - insurer alias service
# ---------------------------------------------------------------------------

class InsurerAliasServiceTests(TestCase):
    def setUp(self):
        self.ins = seed_insurer('Acme General Insurance Ltd')

    def test_add_alias_resolves_spelling_and_audits(self):
        insurers.add_alias(self.ins, 'Acme Gen')
        self.assertEqual(ingestion.resolve_insurer('Acme Gen'), self.ins)
        entry = models.AuditLog.objects.latest('id')
        self.assertEqual(entry.action, 'insurer_alias_added')
        self.assertEqual(entry.entity_type, 'InsurerAlias')
        self.assertEqual(entry.after_values['insurer'],
                         self.ins.canonical_name)
        self.assertEqual(entry.after_values['raw_name'], 'Acme Gen')

    def test_empty_spelling_is_loud(self):
        for bad in ('', '   ', None):
            with self.assertRaises(ValueError):
                insurers.add_alias(self.ins, bad)
        self.assertEqual(models.InsurerAlias.objects.count(), 0)

    def test_collision_with_canonical_name_is_loud(self):
        # The canonical key matches FIRST at resolve, so this alias would be
        # dead or ambiguous - GAP-S2f, the partners.add_alias precedent.
        with self.assertRaises(ValueError):
            insurers.add_alias(self.ins, ' acme  general INSURANCE ltd ')
        self.assertEqual(models.InsurerAlias.objects.count(), 0)

    def test_collision_with_inactive_canonical_is_loud(self):
        # An inactive insurer's canonical spelling must not be silently
        # re-routed to a different insurer via an alias.
        models.Insurer.objects.create(canonical_name='Old Shield General',
                                      is_active=False)
        with self.assertRaises(ValueError):
            insurers.add_alias(self.ins, 'old shield  general')
        self.assertEqual(models.InsurerAlias.objects.count(), 0)

    def test_collision_with_existing_alias_is_loud(self):
        other = seed_insurer('Zenith General Insurance')
        insurers.add_alias(other, 'ZG')
        with self.assertRaises(ValueError) as ctx:
            insurers.add_alias(self.ins, ' zg ')
        self.assertIn('Zenith General Insurance', str(ctx.exception))
        self.assertEqual(models.InsurerAlias.objects.count(), 1)

    def test_alias_to_inactive_insurer_is_loud(self):
        # resolve_insurer refuses an alias whose target insurer is inactive,
        # so such an alias would be DEAD - a spelling that silently never
        # matches. LOUD at entry instead.
        dead = models.Insurer.objects.create(
            canonical_name='Gone Insurance Co', is_active=False)
        with self.assertRaises(ValueError):
            insurers.add_alias(dead, 'Gone Ins')
        self.assertEqual(models.InsurerAlias.objects.count(), 0)


# ---------------------------------------------------------------------------
# Task 1b - insurer create service
# ---------------------------------------------------------------------------

class InsurerCreateServiceTests(TestCase):
    def test_create_resolves_and_audits(self):
        ins = insurers.create_insurer('  New Shield General  ')
        self.assertEqual(ins.canonical_name, 'New Shield General')
        self.assertTrue(ins.is_active)
        self.assertEqual(ingestion.resolve_insurer('new shield  GENERAL'),
                         ins)
        entry = models.AuditLog.objects.latest('id')
        self.assertEqual(entry.action, 'insurer_created')
        self.assertEqual(entry.entity_type, 'Insurer')

    def test_empty_name_is_loud(self):
        for bad in ('', '   ', None):
            with self.assertRaises(ValueError):
                insurers.create_insurer(bad)
        self.assertEqual(models.Insurer.objects.count(), 0)

    def test_duplicate_canonical_is_loud(self):
        seed_insurer('Acme General Insurance Ltd')
        with self.assertRaises(ValueError):
            insurers.create_insurer(' ACME general insurance ltd ')
        self.assertEqual(models.Insurer.objects.count(), 1)

    def test_duplicate_of_inactive_insurer_names_it(self):
        models.Insurer.objects.create(canonical_name='Old Shield General',
                                      is_active=False)
        with self.assertRaises(ValueError) as ctx:
            insurers.create_insurer('old shield general')
        self.assertIn('inactive', str(ctx.exception))
        self.assertEqual(models.Insurer.objects.count(), 1)

    def test_name_already_an_alias_is_loud(self):
        ins = seed_insurer('Acme General Insurance Ltd')
        insurers.add_alias(ins, 'Acme Gen')
        with self.assertRaises(ValueError) as ctx:
            insurers.create_insurer('acme gen')
        self.assertIn('Acme General Insurance Ltd', str(ctx.exception))
        self.assertEqual(models.Insurer.objects.count(), 1)


# ---------------------------------------------------------------------------
# Tasks 1 + 1b - the HTTP surface + the s57 role-gate discipline
# ---------------------------------------------------------------------------

class InsurerApiTests(APITestCase):
    def setUp(self):
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.ins = seed_insurer('Acme General Insurance Ltd')

    def _as(self, role, name):
        user = models.User.objects.create_user(
            name, password='x', role=role)
        self.client.force_authenticate(user)
        return user

    # -- alias route ------------------------------------------------------

    def test_alias_add_creates_and_returns_201(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/insurers/%d/aliases/' % self.ins.pk,
                                {'raw_name': 'Acme Gen'}, format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(ingestion.resolve_insurer('Acme Gen'), self.ins)

    def test_alias_add_anon_refused_nothing_written(self):
        resp = self.client.post('/api/insurers/%d/aliases/' % self.ins.pk,
                                {'raw_name': 'Acme Gen'}, format='json')
        self.assertIn(resp.status_code, (401, 403))
        self.assertEqual(models.InsurerAlias.objects.count(), 0)
        self.assertEqual(_audit_count('insurer_alias_added'), 0)

    def test_alias_add_viewer_refused_nothing_written(self):
        self._as(models.Role.VIEWER, 'v1')
        resp = self.client.post('/api/insurers/%d/aliases/' % self.ins.pk,
                                {'raw_name': 'Acme Gen'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.InsurerAlias.objects.count(), 0)
        self.assertEqual(_audit_count('insurer_alias_added'), 0)

    def test_alias_add_all_permitted_roles_succeed(self):
        for i, role in enumerate(insurers.INSURER_EDIT_ROLES):
            self._as(role, 'alias-u%d' % i)
            resp = self.client.post(
                '/api/insurers/%d/aliases/' % self.ins.pk,
                {'raw_name': 'Spelling %d' % i}, format='json')
            self.assertEqual(resp.status_code, 201, role)

    def test_alias_add_collision_is_400(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/insurers/%d/aliases/' % self.ins.pk,
                                {'raw_name': 'acme general insurance ltd'},
                                format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.InsurerAlias.objects.count(), 0)

    def test_alias_add_unknown_insurer_is_404(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/insurers/999999/aliases/',
                                {'raw_name': 'Acme Gen'}, format='json')
        self.assertEqual(resp.status_code, 404)

    # -- create route -----------------------------------------------------

    def test_create_insurer_201(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/insurers/',
                                {'canonical_name': 'New Shield General'},
                                format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertTrue(models.Insurer.objects.filter(
            canonical_name='New Shield General').exists())

    def test_create_insurer_anon_refused_nothing_written(self):
        before = models.Insurer.objects.count()
        resp = self.client.post('/api/insurers/',
                                {'canonical_name': 'New Shield General'},
                                format='json')
        self.assertIn(resp.status_code, (401, 403))
        self.assertEqual(models.Insurer.objects.count(), before)
        self.assertEqual(_audit_count('insurer_created'), 0)

    def test_create_insurer_viewer_refused_nothing_written(self):
        self._as(models.Role.VIEWER, 'v2')
        before = models.Insurer.objects.count()
        resp = self.client.post('/api/insurers/',
                                {'canonical_name': 'New Shield General'},
                                format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.Insurer.objects.count(), before)
        self.assertEqual(_audit_count('insurer_created'), 0)

    def test_create_insurer_duplicate_is_400(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post(
            '/api/insurers/',
            {'canonical_name': 'acme GENERAL insurance ltd'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.Insurer.objects.count(), 1)

    def test_insurer_list_read_stays_open_to_viewer(self):
        # The DR-1b read (the mapping editor's picker) is unchanged: any
        # authenticated role may still LIST insurers.
        self._as(models.Role.VIEWER, 'v3')
        resp = self.client.get('/api/insurers/')
        self.assertEqual(resp.status_code, 200)


# ---------------------------------------------------------------------------
# Task 2 - partner create: THE REFUSAL IS THE POINT
# ---------------------------------------------------------------------------

def _full_partner_payload(**overrides):
    payload = {
        'name': 'Nova Referrals',
        'partner_type': models.PartnerType.TYPE_1,
        'gst_registered': True,
        'tds_basis': models.TdsBasis.ORGANISATION,
    }
    payload.update(overrides)
    return payload


class PartnerCreateApiTests(APITestCase):
    def setUp(self):
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.client.force_authenticate(self.ops)

    def _as(self, role, name):
        user = models.User.objects.create_user(
            name, password='x', role=role)
        self.client.force_authenticate(user)
        return user

    def test_create_full_payload_201_and_audited(self):
        resp = self.client.post('/api/partners/', _full_partner_payload(),
                                format='json')
        self.assertEqual(resp.status_code, 201)
        p = models.Partner.objects.get(name='Nova Referrals')
        self.assertEqual(p.partner_type, models.PartnerType.TYPE_1)
        self.assertTrue(p.gst_registered)
        self.assertEqual(p.tds_basis, models.TdsBasis.ORGANISATION)
        self.assertEqual(resp.data['id'], p.pk)
        entry = models.AuditLog.objects.latest('id')
        self.assertEqual(entry.action, 'partner_created')
        self.assertEqual(entry.entity_type, 'Partner')
        # The row is immediately resolvable by the ingestion masters.
        self.assertEqual(ingestion.resolve_partner('  nova  REFERRALS '), p)

    def test_each_required_field_missing_is_loud_400_nothing_written(self):
        # Loops over the vendor_sync SINGLE SOURCE - the same tuple that
        # commit-blocks a NEW vendor partner blocks a manual create.
        for field in vendor_sync.REQUIRED_FOR_CREATE:
            payload = _full_partner_payload()
            del payload[field]
            resp = self.client.post('/api/partners/', payload, format='json')
            self.assertEqual(resp.status_code, 400, field)
            self.assertIn(field, resp.data['detail'])
            self.assertEqual(models.Partner.objects.count(), 0, field)
        self.assertEqual(_audit_count('partner_created'), 0)

    def test_gst_registered_false_is_a_value_not_a_gap(self):
        # False is a legitimate answer (a non-GST partner), never "missing".
        resp = self.client.post('/api/partners/',
                                _full_partner_payload(gst_registered=False),
                                format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertFalse(
            models.Partner.objects.get(name='Nova Referrals').gst_registered)

    def test_gst_registered_non_boolean_is_400(self):
        # 'yes'/1 is never guessed into a boolean (the vendor_sync
        # discipline): GST steers the payout re-add.
        for bad in ('yes', 1, 'true'):
            resp = self.client.post(
                '/api/partners/',
                _full_partner_payload(gst_registered=bad), format='json')
            self.assertEqual(resp.status_code, 400, repr(bad))
        self.assertEqual(models.Partner.objects.count(), 0)

    def test_unknown_partner_type_is_400_naming_members(self):
        resp = self.client.post(
            '/api/partners/',
            _full_partner_payload(partner_type='PLATINUM'), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('partner_type', resp.data['detail'])
        self.assertEqual(models.Partner.objects.count(), 0)

    def test_unknown_tds_basis_is_400(self):
        resp = self.client.post(
            '/api/partners/',
            _full_partner_payload(tds_basis='SOMETIMES'), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('tds_basis', resp.data['detail'])
        self.assertEqual(models.Partner.objects.count(), 0)

    def test_missing_name_is_400(self):
        payload = _full_partner_payload()
        del payload['name']
        resp = self.client.post('/api/partners/', payload, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.Partner.objects.count(), 0)

    def test_name_collision_with_canonical_is_400(self):
        seed_partner('Nova Referrals')
        resp = self.client.post(
            '/api/partners/',
            _full_partner_payload(name=' nova  referrals '), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.Partner.objects.count(), 1)

    def test_name_collision_with_alias_is_400(self):
        seed_partner('Bright Referrals', aliases=('Nova Referrals',))
        resp = self.client.post('/api/partners/', _full_partner_payload(),
                                format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Bright Referrals', resp.data['detail'])
        self.assertEqual(models.Partner.objects.count(), 1)

    def test_partner_code_collision_is_400(self):
        seed_partner('Bright Referrals', partner_code='NV-01')
        resp = self.client.post(
            '/api/partners/',
            _full_partner_payload(partner_code='NV-01'), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.Partner.objects.count(), 1)

    def test_gstin_over_15_chars_is_400_not_truncated(self):
        # A GSTIN is exactly 15 characters; truncating a tax identifier
        # would store a DIFFERENT identifier - LOUD refusal instead.
        resp = self.client.post(
            '/api/partners/',
            _full_partner_payload(gstin='27ABCDE1234F1Z56'), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('gstin', resp.data['detail'])
        self.assertEqual(models.Partner.objects.count(), 0)

    def test_valid_gstin_is_stored_verbatim(self):
        resp = self.client.post(
            '/api/partners/',
            _full_partner_payload(gstin='27ABCDE1234F1Z5'), format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            models.Partner.objects.get(name='Nova Referrals').gstin,
            '27ABCDE1234F1Z5')

    def test_bad_state_code_is_400_valid_state_accepted(self):
        resp = self.client.post(
            '/api/partners/',
            _full_partner_payload(state_code='XX'), format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertEqual(models.Partner.objects.count(), 0)
        resp = self.client.post(
            '/api/partners/',
            _full_partner_payload(state_code=models.IndianState.MH),
            format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(
            models.Partner.objects.get(name='Nova Referrals').state_code,
            models.IndianState.MH)

    def test_anon_refused_nothing_written(self):
        self.client.force_authenticate(None)
        resp = self.client.post('/api/partners/', _full_partner_payload(),
                                format='json')
        self.assertIn(resp.status_code, (401, 403))
        self.assertEqual(models.Partner.objects.count(), 0)
        self.assertEqual(_audit_count('partner_created'), 0)

    def test_viewer_refused_nothing_written(self):
        self._as(models.Role.VIEWER, 'v1')
        resp = self.client.post('/api/partners/', _full_partner_payload(),
                                format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.Partner.objects.count(), 0)
        self.assertEqual(_audit_count('partner_created'), 0)

    def test_all_permitted_roles_succeed(self):
        for i, role in enumerate(partners.PARTNER_EDIT_ROLES):
            self._as(role, 'pc-u%d' % i)
            resp = self.client.post(
                '/api/partners/',
                _full_partner_payload(name='Partner %d' % i), format='json')
            self.assertEqual(resp.status_code, 201, role)


# ---------------------------------------------------------------------------
# Task 3 - staged-batch re-validate (service)
# ---------------------------------------------------------------------------

class RevalidateServiceTests(TestCase):
    def test_insurer_alias_then_revalidate_frees_held_rows(self):
        seed_partner()
        batch = stage([row(insurer='Acme Gen'),
                       row(policy_no='POL-2', insurer='Acme Gen')])
        held = models.IngestionRowStatus.HELD
        self.assertEqual(batch.counts()[held], 2)

        ins = seed_insurer('Acme General Insurance Ltd')
        insurers.add_alias(ins, 'Acme Gen')
        result = ingestion.revalidate_batch(batch)

        self.assertEqual(result['changed'], 2)
        self.assertEqual(result['transitions'], {'HELD->VALID': 2})
        counts = batch.counts()
        self.assertEqual(counts['VALID'], 2)
        self.assertEqual(counts[held], 0)
        # RECALIBRATED (IN-HOUSE-TAG-1, 2026-10-26): the rollup gained an
        # 'in_house' list; empty here, so nothing else changes.
        self.assertEqual(ingestion.unresolved_masters(batch),
                         {'insurers': [], 'partners': [],
                          'in_house': []})
        for r in batch.rows.all():
            self.assertEqual(r.resolved_insurer, ins)
            self.assertEqual(r.reason, '')
            self.assertTrue(r.dedup_key)

    def test_partner_alias_route_frees_held_rows_too(self):
        seed_insurer('Acme General Insurance Ltd')
        p = seed_partner('MMPL')
        batch = stage([row(partner='MMPL - Naman Pansari')])
        self.assertEqual(
            batch.counts()[models.IngestionRowStatus.HELD], 1)

        partners.add_alias(p, 'MMPL - Naman Pansari')
        result = ingestion.revalidate_batch(batch)

        self.assertEqual(result['transitions'], {'HELD->VALID': 1})
        staged = batch.rows.get()
        self.assertEqual(staged.resolved_partner, p)
        self.assertEqual(staged.status, models.IngestionRowStatus.VALID)

    def test_idempotent_second_run_is_a_state_noop(self):
        seed_partner()
        batch = stage([row(insurer='Acme Gen')])
        ins = seed_insurer('Acme General Insurance Ltd')
        insurers.add_alias(ins, 'Acme Gen')
        ingestion.revalidate_batch(batch)
        before = list(batch.rows.values(
            'status', 'reason', 'resolved_insurer_id',
            'resolved_partner_id', 'dedup_key'))

        result = ingestion.revalidate_batch(batch)

        self.assertEqual(result['changed'], 0)
        self.assertEqual(result['transitions'], {})
        after = list(batch.rows.values(
            'status', 'reason', 'resolved_insurer_id',
            'resolved_partner_id', 'dedup_key'))
        self.assertEqual(before, after)
        # Each RUN is audited even when it changes nothing (the re-check is
        # itself a compliance act) - the second row records changed=0.
        runs = models.AuditLog.objects.filter(
            action='ingestion_batch_revalidated').order_by('id')
        self.assertEqual(runs.count(), 2)
        self.assertEqual(runs.last().after_values['changed'], 0)

    def test_sub_paise_artifact_is_not_a_conflict_and_stays_idempotent(self):
        # Money sigs compare at the PAISE resolution the 2dp columns store
        # (_sig_money): a sub-paise parse artifact (float noise, a 3-decimal
        # converted amount) is unstorable, so a re-upload differing only
        # there is a DUPLICATE at staging - and a no-change revalidate must
        # NOT flip any verdict (the review-confirmed s59 finding: before the
        # fix, such a row staged HELD then self-retired to DUPLICATE on the
        # first re-run).
        seed_insurer('Acme General Insurance Ltd')
        seed_partner()
        first = stage([row(net='1234.567')])
        ingestion.consolidate_batch(first)

        second = stage([row(net='1234.567')])
        staged = second.rows.get()
        self.assertEqual(staged.status, models.IngestionRowStatus.DUPLICATE)

        result = ingestion.revalidate_batch(second)
        self.assertEqual(result['changed'], 0)
        self.assertEqual(result['transitions'], {})

    def test_one_paise_difference_is_still_a_conflict(self):
        # The normalisation must not swallow a REAL storable difference: one
        # paise off is a genuine identity conflict, surfaced for a human.
        seed_insurer('Acme General Insurance Ltd')
        seed_partner()
        first = stage([row(net='1234.57')])
        ingestion.consolidate_batch(first)

        second = stage([row(net='1234.58')])
        staged = second.rows.get()
        self.assertEqual(staged.status, models.IngestionRowStatus.HELD)
        self.assertIn('Identity conflict', staged.reason)

    def test_refuses_a_failed_batch(self):
        # A FAILED batch never staged rows (the parse died) - there is
        # nothing to re-check, and the refusal must say so, not no-op.
        batch = models.IngestionBatch.objects.create(
            cycle_month='2026-05-01',
            source=models.PolicySource.UPLOAD,
            status=models.IngestionBatchStatus.FAILED)
        with self.assertRaises(ValueError) as ctx:
            ingestion.revalidate_batch(batch)
        # RECALIBRATED (RECHECK-AFTER-1): the refusal now names a staged or
        # consolidated batch as the ones with rows to re-check.
        self.assertIn('FAILED', str(ctx.exception))

    def test_error_rows_stay_error(self):
        # Re-validation resolves NAMES; a broken source row (blank policy
        # number) is not repaired by an onboarded master.
        seed_insurer('Acme General Insurance Ltd')
        seed_partner()
        batch = stage([row(policy_no='')])
        err = models.IngestionRowStatus.ERROR
        self.assertEqual(batch.counts()[err], 1)
        reason = batch.rows.get().reason

        result = ingestion.revalidate_batch(batch)

        self.assertEqual(result['changed'], 0)
        staged = batch.rows.get()
        self.assertEqual(staged.status, err)
        self.assertEqual(staged.reason, reason)

    def test_newly_resolved_duplicate_is_duplicate_not_valid(self):
        # Two identical rows both HELD on the insurer: once the alias lands,
        # the FIRST goes VALID and the SECOND must classify DUPLICATE - the
        # in-batch dedup runs at re-validate exactly as it does at staging.
        seed_partner()
        batch = stage([row(insurer='Acme Gen'), row(insurer='Acme Gen')])
        ins = seed_insurer('Acme General Insurance Ltd')
        insurers.add_alias(ins, 'Acme Gen')

        ingestion.revalidate_batch(batch)

        statuses = [r.status for r in batch.rows.order_by('source_row_number')]
        self.assertEqual(statuses, [models.IngestionRowStatus.VALID,
                                    models.IngestionRowStatus.DUPLICATE])

    def test_conflict_with_existing_policy_surfaces_not_valid(self):
        # The re-resolved identity collides with an already-consolidated
        # Policy carrying DIFFERENT values -> HELD conflict, never VALID
        # (NO SILENT WRONG PAYOUT).
        seed_insurer('Acme General Insurance Ltd')
        seed_partner()
        first = stage([row()])
        ingestion.consolidate_batch(first)

        second = stage([row(insurer='Acme Gen', net='99999')])
        self.assertEqual(
            second.counts()[models.IngestionRowStatus.HELD], 1)
        ins = models.Insurer.objects.get(
            canonical_name='Acme General Insurance Ltd')
        insurers.add_alias(ins, 'Acme Gen')

        ingestion.revalidate_batch(second)

        staged = second.rows.get()
        self.assertEqual(staged.status, models.IngestionRowStatus.HELD)
        self.assertIn('Identity conflict', staged.reason)

    def test_a_consolidated_batch_keeps_its_policies(self):
        # RECALIBRATED (RECHECK-AFTER-1, 2026-10-26): re-checking a
        # consolidated batch is allowed now, and it must leave every
        # consolidated row exactly as it was - those rows are policies.
        seed_insurer('Acme General Insurance Ltd')
        seed_partner()
        batch = stage([row()])
        ingestion.consolidate_batch(batch)
        before = list(batch.rows.values('status', 'reason'))

        summary = ingestion.revalidate_batch(batch)

        self.assertEqual(summary['changed'], 0)
        self.assertEqual(list(batch.rows.values('status', 'reason')), before)

    def test_run_is_audited_with_before_after_counts(self):
        seed_partner()
        batch = stage([row(insurer='Acme Gen')])
        ins = seed_insurer('Acme General Insurance Ltd')
        insurers.add_alias(ins, 'Acme Gen')

        ingestion.revalidate_batch(batch)

        entry = models.AuditLog.objects.filter(
            action='ingestion_batch_revalidated').latest('id')
        self.assertEqual(entry.entity_type, 'IngestionBatch')
        self.assertEqual(entry.entity_id, str(batch.pk))
        self.assertEqual(entry.before_values['counts']['HELD'], 1)
        self.assertEqual(entry.after_values['counts']['VALID'], 1)


# ---------------------------------------------------------------------------
# Task 3 - staged-batch re-validate (HTTP surface + role gate)
# ---------------------------------------------------------------------------

class RevalidateApiTests(APITestCase):
    def setUp(self):
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.client.force_authenticate(self.ops)

    def _held_batch(self):
        seed_partner()
        return stage([row(insurer='Acme Gen')])

    def _resolve_master(self):
        ins = seed_insurer('Acme General Insurance Ltd')
        insurers.add_alias(ins, 'Acme Gen')
        return ins

    def test_revalidate_resolves_and_reports(self):
        batch = self._held_batch()
        self._resolve_master()
        resp = self.client.post(
            '/api/ingestion/batches/%d/revalidate/' % batch.pk)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['counts']['VALID'], 1)
        self.assertEqual(resp.data['counts']['HELD'], 0)
        self.assertEqual(resp.data['revalidated']['changed'], 1)
        self.assertEqual(resp.data['revalidated']['transitions'],
                         {'HELD->VALID': 1})
        # RECALIBRATED (IN-HOUSE-TAG-1, 2026-10-26): the rollup gained an
        # 'in_house' list; empty here, so nothing else changes.
        self.assertEqual(resp.data['unresolved'],
                         {'insurers': [], 'partners': [],
                          'in_house': []})

    def test_anon_refused_nothing_changed(self):
        batch = self._held_batch()
        self._resolve_master()
        self.client.force_authenticate(None)
        resp = self.client.post(
            '/api/ingestion/batches/%d/revalidate/' % batch.pk)
        self.assertIn(resp.status_code, (401, 403))
        self.assertEqual(
            batch.counts()[models.IngestionRowStatus.HELD], 1)

    def test_viewer_refused_nothing_changed(self):
        batch = self._held_batch()
        self._resolve_master()
        self.client.force_authenticate(models.User.objects.create_user(
            'v1', password='x', role=models.Role.VIEWER))
        resp = self.client.post(
            '/api/ingestion/batches/%d/revalidate/' % batch.pk)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(
            batch.counts()[models.IngestionRowStatus.HELD], 1)
        self.assertEqual(_audit_count('ingestion_batch_revalidated'), 0)

    def test_all_closure_roles_succeed(self):
        for i, role in enumerate(ingestion.CLOSURE_ROLES):
            batch = stage([row(policy_no='POL-%d' % i,
                               insurer='Acme Gen')])
            self.client.force_authenticate(models.User.objects.create_user(
                'rv-u%d' % i, password='x', role=role))
            resp = self.client.post(
                '/api/ingestion/batches/%d/revalidate/' % batch.pk)
            self.assertEqual(resp.status_code, 200, role)

    def test_consolidated_batch_rechecks_and_a_failed_one_is_400(self):
        # RECALIBRATED (RECHECK-AFTER-1, 2026-10-26): a consolidated batch
        # re-checks its rows that never became policies (here none, so
        # nothing changes); a batch with no staged rows is still a 400.
        seed_insurer('Acme General Insurance Ltd')
        seed_partner()
        batch = stage([row()])
        ingestion.consolidate_batch(batch)
        resp = self.client.post(
            '/api/ingestion/batches/%d/revalidate/' % batch.pk)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['revalidated']['changed'], 0)
        failed = models.IngestionBatch.objects.create(
            cycle_month='2026-05-01', source=models.PolicySource.UPLOAD,
            status=models.IngestionBatchStatus.FAILED)
        resp = self.client.post(
            '/api/ingestion/batches/%d/revalidate/' % failed.pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('FAILED', resp.data['detail'])

    def test_unknown_batch_is_404(self):
        resp = self.client.post('/api/ingestion/batches/999999/revalidate/')
        self.assertEqual(resp.status_code, 404)


# ---------------------------------------------------------------------------
# Resolve-UI slice (docs/SPRINT_CLOSURE_RESOLVE_UI_PLAN.md task 1) -
# capability flags on the batch detail
# ---------------------------------------------------------------------------

class BatchDetailCapabilityFlagTests(APITestCase):
    """The batch detail carries can_revalidate / can_edit_insurers /
    can_edit_partners, derived PER REQUEST by calling the imported
    single-source gates (the ledger `can_edit` precedent). The Closure
    screen hides/disables on these flags; the server views stay the
    enforcement point (the s59 anon/VIEWER refusal tests above)."""

    FLAGS = ('can_revalidate', 'can_edit_insurers', 'can_edit_partners')

    def setUp(self):
        seed_partner()
        self.batch = stage([row(insurer='Acme Gen')])

    def _detail_as(self, role, name):
        self.client.force_authenticate(models.User.objects.create_user(
            name, password='x', role=role))
        resp = self.client.get('/api/ingestion/batches/%d/' % self.batch.pk)
        self.assertEqual(resp.status_code, 200)
        return resp.data

    def test_payload_shape_carries_all_three_flags(self):
        data = self._detail_as(models.Role.OPERATIONS, 'flag-ops')
        for flag in self.FLAGS:
            self.assertIn(flag, data)
            self.assertIsInstance(data[flag], bool)

    def test_viewer_all_false(self):
        data = self._detail_as(models.Role.VIEWER, 'flag-viewer')
        for flag in self.FLAGS:
            self.assertIs(data[flag], False, flag)

    def test_operations_all_true(self):
        data = self._detail_as(models.Role.OPERATIONS, 'flag-ops2')
        for flag in self.FLAGS:
            self.assertIs(data[flag], True, flag)

    def test_flags_follow_the_imported_gates_for_every_role(self):
        # Derived, never redeclared: each flag must equal membership of the
        # single-source role tuple its gate reads - for EVERY role, so a
        # future divergence between the three gates propagates by itself.
        expected_source = {
            'can_revalidate': ingestion.CLOSURE_ROLES,
            'can_edit_insurers': insurers.INSURER_EDIT_ROLES,
            'can_edit_partners': partners.PARTNER_EDIT_ROLES,
        }
        for i, (role, _label) in enumerate(models.Role.choices):
            if role in (models.Role.PARTNER, models.Role.MEMBER):
                # PARTNER-PORTAL-1 / HIER-1: a portal or member login is
                # refused on this whole surface by the project default
                # (swept in tests_portal and tests_hier_api).
                continue
            data = self._detail_as(role, 'flag-u%d' % i)
            for flag, roles in expected_source.items():
                self.assertIs(data[flag], role in roles,
                              '%s / %s' % (flag, role))

    def test_revalidate_response_carries_the_flags(self):
        # The revalidate view serializes the SAME detail shape - it must
        # pass the request context so the refreshed payload the screen
        # swaps in still knows what this user may do.
        ins = seed_insurer('Acme General Insurance Ltd')
        insurers.add_alias(ins, 'Acme Gen')
        self.client.force_authenticate(models.User.objects.create_user(
            'flag-rv', password='x', role=models.Role.OPERATIONS))
        resp = self.client.post(
            '/api/ingestion/batches/%d/revalidate/' % self.batch.pk)
        self.assertEqual(resp.status_code, 200)
        for flag in self.FLAGS:
            self.assertIs(resp.data[flag], True, flag)


# ---------------------------------------------------------------------------
# Task 4 - full-chain wiring (seam (a) + the derived permission matrix)
# ---------------------------------------------------------------------------

class WiringTests(TestCase):
    def test_new_and_changed_modules_do_not_import_engine(self):
        # Seam (a): onboarding masters computes no money - engine.py is
        # deliberately not imported by any module this sprint touched.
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
        assert_no_engine_import(
            self, insurers, partners, ingestion, users)

    def test_partners_does_not_redeclare_required_for_create(self):
        # The refusal tuple stays vendor_sync's - partners imports it at the
        # call site (a module-level import would cycle: vendor_sync imports
        # partners), and must never carry a drifting copy.
        self.assertNotIn('REQUIRED_FOR_CREATE', vars(partners))

    def test_insurer_gate_matches_partner_gate(self):
        # Brief: alias mapping is the same class of act as partner alias
        # editing - the two operational-write gates stay in step.
        self.assertEqual(set(insurers.INSURER_EDIT_ROLES),
                         set(partners.PARTNER_EDIT_ROLES))

    def test_permission_matrix_derives_the_new_capabilities(self):
        matrix = users.permission_matrix()
        caps = {c['key']: c for g in matrix['groups']
                for c in g['capabilities']}
        for key, gate in (('insurer_edit', insurers.INSURER_EDIT_ROLES),
                          ('partner_create', partners.PARTNER_EDIT_ROLES)):
            self.assertIn(key, caps)
            for role, _label in models.Role.choices:
                self.assertEqual(caps[key]['allow'][role], role in gate,
                                 '%s / %s' % (key, role))


# ---------------------------------------------------------------------------
# W-4 (BUILDABLE-NOW sprint) - INSURER ALIAS REMOVAL, parity with partners
#
# THE HOLE: partners.py has add_alias AND remove_alias; insurers.py had
# add_alias only. A WRONG INSURER ALIAS COULD NOT BE UNDONE ANYWHERE IN THE
# PRODUCT - not by API, not by screen, not by admin (bootstrap_users never
# grants is_staff). With ~25 insurer spellings to map under time pressure
# this week, a wrong one is a live possibility and would silently route
# policies to the wrong insurer's rates.
#
# The AuditLog before-snapshot IS the history, so removal is honest and
# reversible by re-adding, with no orphan row blocking a future re-add.
# ---------------------------------------------------------------------------

class InsurerAliasRemovalTests(TestCase):

    def setUp(self):
        self.insurer = seed_insurer('Acme General Insurance Ltd')
        self.other = seed_insurer('Zenith General Insurance Ltd')

    def test_remove_alias_deletes_and_audits(self):
        """THE PIN. insurers.remove_alias does not exist on HEAD."""
        alias = insurers.add_alias(self.insurer, 'Acme Gen')
        pk = alias.pk

        insurers.remove_alias(alias)

        self.assertFalse(models.InsurerAlias.objects.filter(pk=pk).exists())
        entry = models.AuditLog.objects.get(action='insurer_alias_removed')
        self.assertEqual(entry.entity_type, 'InsurerAlias')
        self.assertEqual(entry.entity_id, str(pk))
        self.assertEqual(entry.before_values['insurer'],
                         'Acme General Insurance Ltd')
        self.assertEqual(entry.before_values['raw_name'], 'Acme Gen')
        self.assertIsNone(entry.after_values)

    def test_removal_frees_the_spelling_for_the_right_insurer(self):
        """The reason this exists: a spelling mapped to the WRONG insurer
        must be re-mappable to the right one."""
        alias = insurers.add_alias(self.insurer, 'Zenith Gen')
        insurers.remove_alias(alias)
        insurers.add_alias(self.other, 'Zenith Gen')
        self.assertEqual(
            ingestion.resolve_insurer('Zenith Gen').canonical_name,
            'Zenith General Insurance Ltd')

    def test_removal_mirrors_the_partner_signature(self):
        alias = insurers.add_alias(self.insurer, 'Acme Gen')
        pk = alias.pk   # Django clears the instance pk on delete()
        self.assertEqual(insurers.remove_alias(alias), pk)


class InsurerAliasRemovalApiTests(APITestCase):

    def setUp(self):
        self.insurer = seed_insurer('Acme General Insurance Ltd')
        self.alias = insurers.add_alias(self.insurer, 'Acme Gen')
        self.url = ('/api/insurers/%d/aliases/%d/'
                    % (self.insurer.pk, self.alias.pk))

    def _login(self, role):
        user = models.User.objects.create_user('u-%s' % role, password='x',
                                               role=role)
        self.client.force_authenticate(user)
        return user

    def test_permitted_role_removes_it(self):
        self._login(models.Role.OPERATIONS)
        resp = self.client.delete(self.url)
        self.assertEqual(resp.status_code, 204)
        self.assertFalse(models.InsurerAlias.objects.exists())

    def test_viewer_is_refused_with_nothing_written(self):
        self._login(models.Role.VIEWER)
        resp = self.client.delete(self.url)
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(models.InsurerAlias.objects.exists())

    def test_anonymous_is_refused_with_nothing_written(self):
        resp = self.client.delete(self.url)
        self.assertIn(resp.status_code, (401, 403))
        self.assertTrue(models.InsurerAlias.objects.exists())

    def test_alias_of_another_insurer_is_a_404(self):
        other = seed_insurer('Zenith General Insurance Ltd')
        self._login(models.Role.ADMIN)
        resp = self.client.delete('/api/insurers/%d/aliases/%d/'
                                  % (other.pk, self.alias.pk))
        self.assertEqual(resp.status_code, 404)
        self.assertTrue(models.InsurerAlias.objects.exists())
