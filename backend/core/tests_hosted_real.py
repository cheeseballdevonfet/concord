"""HOSTED-REAL sprint suite (docs/SPRINT_HOSTED_REAL_PLAN.md). Runs in the
preship gate.

S-0 PINS (honest GREEN-at-birth - each pins TODAY'S verified behavior, and
each is the reason a section-2 design decision exists):
  1. seed_dev_data UNCONDITIONALLY resets the six demo users' role + names +
     PASSWORD on every run - which is why the seed must leave the boot path
     before real accounts exist (a wake-from-idle would silently revert
     Pooja's real password to the public demo one).
  2. payouts scope is cycle_month-ONLY: synthetic and real rows on the same
     July 2026 cycle SUM TOGETHER on every payout surface - which is why
     retiring the synthetic scenario is MANDATORY before real July figures
     exist on the hosted DB, not cosmetic.
  3. grid_load_books skips any (product, slab, month) key holding a
     non-ARCHIVED version - which is why the hosted synthetic July versions
     BLOCK the real book load until an explicit audited archive act.

Later slices (S-1..S-3) add their RED->GREEN tests to this file: the seed's
real-data refusal, bootstrap_users, retire_dev_fixtures, and the hardening
settings. Everything here is SYNTHETIC fixture data (seam (c) untouched);
nothing computes money (engine.py never imported - seam (a)); nothing is
dispatched (seam (b))."""
import base64
import importlib.util
import io
import json
import os
import sys
from datetime import date
from unittest import mock

from django.conf import settings as live_settings
from django.core.cache import cache
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APITestCase

from core import models, payouts
from core.management.commands.bootstrap_users import (
    ENV_VAR, FORCE_ENV_VAR)
from core.management.commands.grid_load_books import blocking_version_for
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)

# A syntactically-real (but invented) 15-char GSTIN - the s63 real-partner
# marker shape. Never a real partner's number.
FAKE_GSTIN = '27AAAAA0000A1Z5'


def _bootstrap_env(payload):
    """Context manager: run bootstrap_users under a controlled env payload."""
    value = payload if isinstance(payload, str) else json.dumps(payload)
    return mock.patch.dict(os.environ, {ENV_VAR: value})


class SeedResetsDemoUsersPinTests(TestCase):
    """PIN 1: the seed resets demo-user credentials on EVERY run (by design -
    it is what makes the synthetic demo self-healing). Safe only while the
    seed runs on synthetic instances: on a boot path over real accounts it
    becomes a silent password/role revert. GREEN-at-birth."""

    def test_reseed_reverts_a_changed_password_and_role(self):
        call_command('seed_dev_data', verbosity=0)
        user = models.User.objects.get(username='finance')
        # A real operator changes the password + an admin reassigns the role
        # (the audited U-7 path writes exactly these fields).
        user.set_password('RealSecret-9x!')
        user.role = models.Role.VIEWER
        user.save()

        call_command('seed_dev_data', verbosity=0)

        user.refresh_from_db()
        self.assertTrue(user.check_password('Finance123!'),
                        'the seed reverted the password to the demo one')
        self.assertEqual(user.role, models.Role.FINANCE,
                         'the seed reverted the role')


class MixedCycleScopePinTests(TestCase):
    """PIN 2: payouts.scope_for_cycle filters by cycle_month ONLY - it cannot
    tell a synthetic July record from a real one, so both appear on the same
    Master Payout sheet and sum into the same totals. GREEN-at-birth."""

    def test_synthetic_and_real_rows_on_one_cycle_scope_together(self):
        ins = make_insurer()
        synth_batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            notes='seed_dev_data synthetic Master Payout scenario')
        real_batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            notes='')
        synth = make_calc_record(make_policy(
            make_partner('Synthetic Demo Partner'), ins,
            policy_no='SYN-1', batch=synth_batch))
        real = make_calc_record(make_policy(
            make_partner('Real Book Partner'), ins,
            policy_no='REAL-1', batch=real_batch))

        scoped = list(payouts.scope_for_cycle(JUL))

        self.assertIn(synth, scoped)
        self.assertIn(real, scoped)
        self.assertEqual(len(scoped), 2,
                         'one cycle_month = one sheet - no marker filters it')


class GridLoadSkipPinTests(TestCase):
    """PIN 3: the loader's existence check blocks on DRAFT/ACTIVE and frees
    only on ARCHIVED - so the hosted synthetic ACTIVE July versions block the
    real load until the explicit archive act. GREEN-at-birth."""

    def setUp(self):
        call_command('seed_partner_slabs', verbosity=0)
        self.slab = models.PartnerSlab.objects.get(code='TYPE_1')

    def _version(self, status):
        return models.RateGridVersion.objects.create(
            product='HEALTH', partner_slab=self.slab, effective_month=JUL,
            status=status, source_ref='seed_dev_data synthetic D2')

    def test_an_active_version_blocks_the_key(self):
        version = self._version(models.GridVersionStatus.ACTIVE)
        self.assertEqual(
            blocking_version_for('HEALTH', self.slab, JUL), version)

    def test_a_draft_version_blocks_the_key(self):
        version = self._version(models.GridVersionStatus.DRAFT)
        self.assertEqual(
            blocking_version_for('HEALTH', self.slab, JUL), version)

    def test_an_archived_version_frees_the_key(self):
        version = self._version(models.GridVersionStatus.ACTIVE)
        version.status = models.GridVersionStatus.ARCHIVED
        version.save(update_fields=['status'])
        self.assertIsNone(blocking_version_for('HEALTH', self.slab, JUL))


# ---------------------------------------------------------------------------
# S-1: the seed refuses a real database + prints no credentials.
# ---------------------------------------------------------------------------
class SeedRealDataRefusalTests(TestCase):
    """S-1 RED->GREEN: seed_dev_data REFUSES when the DB shows real-data
    markers (defense in depth under the boot-path retirement - even a manual
    run over the real hosted DB must not silently reset passwords)."""

    def test_refuses_when_a_partner_carries_a_15_char_gstin(self):
        models.Partner.objects.create(
            name='Real Sub-broker Pvt Ltd',
            partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION,
            gstin=FAKE_GSTIN)

        with self.assertRaisesMessage(CommandError, 'GSTIN'):
            call_command('seed_dev_data', verbosity=0)

        # Nothing was applied - the refusal happens before any write.
        self.assertFalse(
            models.User.objects.filter(username='finance').exists())
        self.assertEqual(models.RateGrid.objects.count(), 0)

    def test_refuses_when_a_bless_loaded_grid_version_exists(self):
        call_command('seed_partner_slabs', verbosity=0)
        models.RateGridVersion.objects.create(
            product='HEALTH',
            partner_slab=models.PartnerSlab.objects.get(code='TYPE_1'),
            effective_month=JUL, status=models.GridVersionStatus.ACTIVE,
            source_ref='BLESS load 2026-08-03: july_book md5=abc')

        with self.assertRaisesMessage(CommandError, 'BLESS load'):
            call_command('seed_dev_data', verbosity=0)

        self.assertFalse(
            models.User.objects.filter(username='finance').exists())

    def test_force_synthetic_overrides_the_refusal(self):
        models.Partner.objects.create(
            name='Real Sub-broker Pvt Ltd',
            partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION,
            gstin=FAKE_GSTIN)

        call_command('seed_dev_data', '--force-synthetic', verbosity=0)

        self.assertTrue(
            models.User.objects.filter(username='finance').exists())

    def test_summary_no_longer_prints_a_working_login(self):
        out = io.StringIO()
        call_command('seed_dev_data', stdout=out)
        text = out.getvalue()
        self.assertNotIn('Finance123!', text)
        self.assertNotIn('Log in as', text)


# ---------------------------------------------------------------------------
# S-1: bootstrap_users - env-driven real-account provisioning.
# ---------------------------------------------------------------------------
class BootstrapUsersTests(TestCase):
    """S-1 RED->GREEN: the boot-path account provisioning command. The whole
    payload validates before ANY write; errors are LOUD and never echo a
    password; every applied user is audited (user_bootstrapped, actor NULL)."""

    TWO_USERS = [
        {'username': 'pooja.real', 'password': 'Umbrella-Kite-91',
         'role': 'OPERATIONS', 'first_name': 'Pooja'},
        {'username': 'tanish.admin', 'password': 'Granite-Lamp-27',
         'role': 'ADMIN'},
    ]

    def _run(self, payload, force=False):
        out = io.StringIO()
        args = ['--force'] if force else []
        with _bootstrap_env(payload):
            # The belt's own override must never be inherited from the
            # machine running the suite.
            with mock.patch.dict(os.environ, {FORCE_ENV_VAR: ''}):
                call_command('bootstrap_users', *args, stdout=out)
        return out.getvalue()

    def test_noop_when_the_var_is_absent(self):
        env = {k: v for k, v in os.environ.items() if k != ENV_VAR}
        out = io.StringIO()
        with mock.patch.dict(os.environ, env, clear=True):
            call_command('bootstrap_users', stdout=out)
        self.assertIn('no-op', out.getvalue())
        self.assertEqual(models.User.objects.count(), 0)

    def test_creates_exactly_the_listed_users_and_audits_each(self):
        out = self._run(self.TWO_USERS)

        self.assertEqual(models.User.objects.count(), 2)
        pooja = models.User.objects.get(username='pooja.real')
        self.assertEqual(pooja.role, models.Role.OPERATIONS)
        self.assertEqual(pooja.first_name, 'Pooja')
        self.assertTrue(pooja.is_active)
        self.assertTrue(pooja.check_password('Umbrella-Kite-91'))
        self.assertFalse(pooja.is_staff)
        self.assertFalse(pooja.is_superuser)
        self.assertIn('2 created, 0 updated', out)

        rows = models.AuditLog.objects.filter(action='user_bootstrapped')
        self.assertEqual(rows.count(), 2)
        for row in rows:
            self.assertIsNone(row.actor)
            self.assertEqual(row.entity_type, 'User')
            self.assertTrue(row.after_values['password_set'])

    def test_no_password_ever_lands_in_an_audit_row_or_the_summary(self):
        out = self._run(self.TWO_USERS)
        dumped = json.dumps(
            [(r.before_values, r.after_values) for r in
             models.AuditLog.objects.filter(action='user_bootstrapped')])
        for secret in ('Umbrella-Kite-91', 'Granite-Lamp-27'):
            self.assertNotIn(secret, dumped)
            self.assertNotIn(secret, out)

    def test_update_is_idempotent_and_reactivates(self):
        self._run(self.TWO_USERS)
        pooja = models.User.objects.get(username='pooja.real')
        pooja.is_active = False
        pooja.save(update_fields=['is_active'])

        changed = [dict(self.TWO_USERS[0], role='FINANCE'),
                   self.TWO_USERS[1]]
        # s107 follow-on 48 (AUD-F4-002): re-applying a payload over
        # accounts that already exist is now a FORCED act. The update
        # behaviour itself is unchanged - what changed is that it has to be
        # meant.
        out = self._run(changed, force=True)

        self.assertEqual(models.User.objects.count(), 2)  # no duplicates
        pooja.refresh_from_db()
        self.assertEqual(pooja.role, models.Role.FINANCE)
        self.assertTrue(pooja.is_active)
        self.assertIn('0 created, 2 updated', out)

    def test_a_second_run_refuses_to_reset_an_existing_real_account(self):
        """AUD-F4-002, s107 follow-on 48. THE INCIDENT: this command is on
        the BOOT PATH and re-applies CONCORD_BOOTSTRAP_USERS on every wake.
        On 2026-08-05 the variable was still set in the dashboard and all
        five real passwords were reset at once. Before this belt the second
        run below succeeded silently; the only guard was a runbook step
        that had already been missed."""
        self._run(self.TWO_USERS)
        pooja = models.User.objects.get(username='pooja.real')
        self.assertTrue(pooja.check_password('Umbrella-Kite-91'))

        rotated = [dict(self.TWO_USERS[0], password='Rotated-Value-55'),
                   self.TWO_USERS[1]]
        with _bootstrap_env(rotated):
            with mock.patch.dict(os.environ, {FORCE_ENV_VAR: ''}):
                with self.assertRaises(CommandError) as ctx:
                    call_command('bootstrap_users')
        text = str(ctx.exception)
        # It NAMES the accounts at risk, and a way out that exists (FM-13).
        self.assertIn('pooja.real', text)
        self.assertIn('tanish.admin', text)
        self.assertIn('--force', text)
        self.assertIn(FORCE_ENV_VAR, text)
        self.assertIn('DELETE %s' % ENV_VAR, text)
        # It never echoes the payload's passwords.
        self.assertNotIn('Rotated-Value-55', text)
        self.assertNotIn('Umbrella-Kite-91', text)
        # AND NOTHING WAS WRITTEN - the old password still works.
        pooja.refresh_from_db()
        self.assertTrue(pooja.check_password('Umbrella-Kite-91'))
        self.assertFalse(pooja.check_password('Rotated-Value-55'))

    def test_force_lets_the_reset_through_and_records_that_it_was_forced(
            self):
        self._run(self.TWO_USERS)
        rotated = [dict(self.TWO_USERS[0], password='Rotated-Value-55'),
                   self.TWO_USERS[1]]
        out = self._run(rotated, force=True)

        pooja = models.User.objects.get(username='pooja.real')
        self.assertTrue(pooja.check_password('Rotated-Value-55'))
        self.assertIn('FORCED', out)
        self.assertIn('pooja.real', out)
        forced_rows = models.AuditLog.objects.filter(
            action='user_bootstrapped',
            after_values__forced=True).values_list(
                'after_values', flat=True)
        self.assertEqual(
            sorted(r['username'] for r in forced_rows),
            ['pooja.real', 'tanish.admin'],
            'the audit trail must say the reset was forced past the belt')

    def test_the_env_override_also_forces_it(self):
        """The boot path cannot pass a flag, so the override is a SECOND
        variable - deliberately not the same one whose survival is the
        failure being guarded."""
        self._run(self.TWO_USERS)
        rotated = [dict(self.TWO_USERS[0], password='Rotated-Value-55'),
                   self.TWO_USERS[1]]
        out = io.StringIO()
        with _bootstrap_env(rotated):
            with mock.patch.dict(os.environ, {FORCE_ENV_VAR: '1'}):
                call_command('bootstrap_users', stdout=out)
        self.assertTrue(models.User.objects.get(
            username='pooja.real').check_password('Rotated-Value-55'))

    def test_creating_new_real_accounts_is_never_refused(self):
        """The belt guards RESETS, not provisioning: a first run creates,
        and so does adding a person later. A belt that refused those would
        make the legitimate act impossible while stopping nothing."""
        self._run(self.TWO_USERS)
        third = self.TWO_USERS + [
            {'username': 'deepak.real', 'password': 'Copper-Rope-14',
             'role': 'FINANCE'}]
        # The two existing ones are in this payload, so it IS refused...
        with _bootstrap_env(third):
            with mock.patch.dict(os.environ, {FORCE_ENV_VAR: ''}):
                with self.assertRaises(CommandError):
                    call_command('bootstrap_users')
        # ... but the same person added ALONE goes straight through.
        out = self._run([third[2]])
        self.assertIn('1 created, 0 updated', out)
        self.assertTrue(models.User.objects.get(
            username='deepak.real').check_password('Copper-Rope-14'))

    def test_a_demo_login_is_not_a_real_account_for_the_belt(self):
        """The demo logins are reset by seed_dev_data on every run BY
        DESIGN (SeedResetsDemoUsersPinTests above), so treating them as
        protected would refuse a local seed-then-bootstrap for no gain. The
        demo set is read from the seeder's own list, not copied."""
        from core.management.commands.seed_dev_data import DEMO_USERS
        name, password, role = (DEMO_USERS[0][0], DEMO_USERS[0][1],
                                DEMO_USERS[0][2])
        models.User.objects.create_user(name, password=password, role=role)
        out = self._run([{'username': name, 'password': 'Fresh-Demo-77',
                          'role': str(role)}])
        self.assertIn('0 created, 1 updated', out)
        self.assertTrue(models.User.objects.get(
            username=name).check_password('Fresh-Demo-77'))

    def _assert_refused(self, payload, fragment):
        with _bootstrap_env(payload):
            with self.assertRaisesMessage(CommandError, fragment):
                call_command('bootstrap_users')
        self.assertEqual(models.User.objects.count(), 0)
        self.assertFalse(models.AuditLog.objects.exists())

    def test_bad_json_is_loud_and_nothing_applied(self):
        self._assert_refused('not json at all', 'not valid JSON')

    def test_a_non_list_payload_is_loud(self):
        self._assert_refused({'username': 'x'}, 'JSON LIST')

    def test_an_unknown_key_is_loud_and_nothing_applied(self):
        good = dict(self.TWO_USERS[0])
        bad = dict(self.TWO_USERS[1])
        bad['rolle'] = 'ADMIN'   # the typo defense
        self._assert_refused([good, bad], 'rolle')

    def test_an_unknown_role_is_loud_without_echoing_the_value(self):
        # The bad value is NEVER echoed (a swapped field could put a
        # password in the role slot, and the error lands in a deploy log).
        payload = [dict(self.TWO_USERS[0], role='SUPERVISOR')]
        self._assert_refused(payload, 'unknown role')
        with _bootstrap_env(payload):
            try:
                call_command('bootstrap_users')
                self.fail('expected a CommandError')
            except CommandError as exc:
                self.assertNotIn('SUPERVISOR', str(exc))

    def test_a_missing_password_is_loud(self):
        entry = {'username': 'x.y', 'role': 'FINANCE'}
        self._assert_refused([entry], 'password')

    def test_a_duplicate_username_is_loud(self):
        self._assert_refused(
            [self.TWO_USERS[0], dict(self.TWO_USERS[0], role='ADMIN')],
            'more than once')

    def test_error_text_never_echoes_a_password(self):
        bad = dict(self.TWO_USERS[0])
        bad['rolle'] = 'X'
        with _bootstrap_env([bad]):
            try:
                call_command('bootstrap_users')
                self.fail('expected a CommandError')
            except CommandError as exc:
                self.assertNotIn('Umbrella-Kite-91', str(exc))


# ---------------------------------------------------------------------------
# S-2: retire_dev_fixtures - the synthetic cleanup + explicit archive act.
# ---------------------------------------------------------------------------
class RetireDevFixturesTests(TestCase):
    """S-2 RED->GREEN against a freshly-seeded scratch DB: dry-run default
    writes nothing; --apply deletes the demo scenario in FK-safe order and
    ARCHIVES (never deletes) the synthetic grid versions; real-marker rows
    survive by construction; every belt aborts the WHOLE act."""

    @classmethod
    def setUpTestData(cls):
        call_command('seed_dev_data', verbosity=0)

    SCENARIO_NAMES = ['Sundar Associates', 'Patel and Co',
                      'GreenLeaf Advisors', 'Anand Insure',
                      'Meridian Risk Advisors', 'GreenCabs Mobility',
                      'Nirvaan Health Services']

    def _run(self, *args):
        out = io.StringIO()
        call_command('retire_dev_fixtures', *args, stdout=out)
        return out.getvalue()

    def test_dry_run_by_default_writes_nothing(self):
        partners = models.Partner.objects.count()
        records = models.CommissionRecord.objects.count()
        active_versions = models.RateGridVersion.objects.filter(
            status=models.GridVersionStatus.ACTIVE).count()
        audits = models.AuditLog.objects.count()

        out = self._run()

        self.assertIn('DRY-RUN: nothing written', out)
        self.assertEqual(models.Partner.objects.count(), partners)
        self.assertEqual(models.CommissionRecord.objects.count(), records)
        self.assertEqual(models.RateGridVersion.objects.filter(
            status=models.GridVersionStatus.ACTIVE).count(),
            active_versions)
        self.assertEqual(models.AuditLog.objects.count(), audits)

    def test_apply_deletes_the_scenario_and_archives_the_grids(self):
        audits_before = models.AuditLog.objects.count()

        out = self._run('--apply')

        # The scenario is GONE...
        self.assertEqual(models.Partner.objects.filter(
            name__in=self.SCENARIO_NAMES).count(), 0)
        self.assertEqual(models.Policy.objects.count(), 0)
        self.assertEqual(models.CommissionRecord.objects.count(), 0)
        self.assertEqual(models.PayoutBatch.objects.count(), 0)
        self.assertEqual(models.PaymentLedgerEntry.objects.count(), 0)
        self.assertEqual(models.ReconciliationRun.objects.count(), 0)
        self.assertEqual(models.IngestionBatch.objects.count(), 0)
        self.assertEqual(models.Notification.objects.count(), 0)
        self.assertEqual(models.Document.objects.count(), 0)
        self.assertEqual(models.Approval.objects.count(), 0)
        self.assertEqual(models.CommissionHold.objects.count(), 0)
        self.assertEqual(models.SourceTemplate.objects.filter(
            name__startswith='(demo)').count(), 0)
        # ...the grids are ARCHIVED, never deleted...
        d2 = models.RateGridVersion.objects.filter(
            source_ref='seed_dev_data synthetic D2')
        self.assertEqual(d2.count(), 5)
        self.assertEqual(d2.exclude(
            status=models.GridVersionStatus.ARCHIVED).count(), 0)
        self.assertEqual(models.RateGrid.objects.filter(
            is_archived=False).count(), 0)
        self.assertEqual(models.RateGrid.objects.count(), 19)
        # ...the seed's unaudited resolver dimensions are gone (orphaned by
        # the archive), so the real load recreates the catalog per spec...
        self.assertEqual(models.RateDimension.objects.filter(
            name__in=('segment', 'insurer')).count(), 0)
        # ...structural/real substrate stays...
        self.assertTrue(models.User.objects.filter(
            username='finance').exists())
        self.assertTrue(models.Insurer.objects.exists())
        self.assertTrue(models.CalcConfig.objects.exists())
        self.assertTrue(models.SourceTemplate.objects.exists())
        # ...and the append-only log GREW (per-version archive rows + the
        # summary row), never shrank.
        self.assertGreater(models.AuditLog.objects.count(), audits_before)
        summary = models.AuditLog.objects.filter(
            action='dev_fixtures_retired')
        self.assertEqual(summary.count(), 1)
        self.assertIsNone(summary.get().actor)
        self.assertEqual(models.AuditLog.objects.filter(
            action='RATE_GRID_VERSION_ARCHIVED').count(), 5)
        # The key-collision evidence renders: no non-archived key remains.
        self.assertIn('every key is free for the real load', out)
        # The act-5 pointer: the DEV-FIXTURE home state is called out.
        self.assertIn('DEV FIXTURE', out)

    def test_apply_is_idempotent(self):
        self._run('--apply')
        out = self._run('--apply')
        self.assertIn('APPLIED: 0 rows deleted', out)

    def test_real_marker_rows_survive_by_construction(self):
        real_partner = models.Partner.objects.create(
            name='Real Sub-broker Pvt Ltd',
            partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION,
            gstin=FAKE_GSTIN)
        real_batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            notes='real closure upload')
        ins = models.Insurer.objects.first()
        policy = models.Policy.objects.create(
            policy_no='REAL-1', partner=real_partner,
            insurer=ins.canonical_name, insurer_ref=ins,
            ingestion_batch=real_batch, product='HEALTH', segment='',
            net_premium=100000, issue_date=JUL,
            source=models.PolicySource.UPLOAD)
        slab = models.PartnerSlab.objects.get(code='TYPE_1')
        bless = models.RateGridVersion.objects.create(
            product='MOTOR', partner_slab=slab, effective_month=JUL,
            status=models.GridVersionStatus.DRAFT,
            source_ref='BLESS load 2026-08-03: real book md5=abc')

        self._run('--apply')

        real_partner.refresh_from_db()
        policy.refresh_from_db()
        bless.refresh_from_db()
        self.assertEqual(bless.status, models.GridVersionStatus.DRAFT)
        self.assertTrue(models.IngestionBatch.objects.filter(
            pk=real_batch.pk).exists())
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_a_scenario_name_with_a_real_gstin_aborts_whole(self):
        models.Partner.objects.filter(name='Sundar Associates').update(
            gstin=FAKE_GSTIN)
        with self.assertRaisesMessage(CommandError, 'GSTIN'):
            call_command('retire_dev_fixtures', '--apply')
        # NOTHING was deleted - the abort is whole.
        self.assertEqual(models.Partner.objects.filter(
            name__in=self.SCENARIO_NAMES).count(), 7)
        self.assertGreater(models.CommissionRecord.objects.count(), 0)

    def test_a_real_policy_on_a_scenario_partner_aborts_whole(self):
        partner = models.Partner.objects.get(name='Patel and Co')
        real_batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            notes='real closure upload')
        ins = models.Insurer.objects.first()
        models.Policy.objects.create(
            policy_no='REAL-ON-SYN-1', partner=partner,
            insurer=ins.canonical_name, insurer_ref=ins,
            ingestion_batch=real_batch, product='HEALTH', segment='',
            net_premium=50000, issue_date=JUL,
            source=models.PolicySource.UPLOAD)

        with self.assertRaisesMessage(CommandError, 'OUTSIDE the scenario'):
            call_command('retire_dev_fixtures', '--apply')
        self.assertEqual(models.Partner.objects.filter(
            name__in=self.SCENARIO_NAMES).count(), 7)

    def test_a_real_upload_riding_the_demo_template_aborts_whole(self):
        """The 2026-07-30 incident shape: a client upload picked the
        '(demo)' template. Such a batch is REAL staged data - the retire
        must refuse the whole act, never sweep it by template provenance."""
        demo_template = models.SourceTemplate.objects.get(
            name='(demo) unreadable upload')
        ops = models.User.objects.get(username='ops')
        models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            source_template=demo_template, uploaded_by=ops,
            original_filename='REAL_JULY_CLOSURE.xlsx')

        with self.assertRaisesMessage(CommandError, '(demo) template'):
            call_command('retire_dev_fixtures', '--apply')
        self.assertEqual(models.Partner.objects.filter(
            name__in=self.SCENARIO_NAMES).count(), 7)
        self.assertTrue(models.IngestionBatch.objects.filter(
            original_filename='REAL_JULY_CLOSURE.xlsx').exists())

    def test_a_real_mis_run_over_the_demo_cycle_aborts_whole(self):
        """A REAL insurer MIS reconciled against the demo cycle's records
        must REFUSE the retire (never be absorbed into the delete set by
        the records its items touch)."""
        record = models.CommissionRecord.objects.filter(
            status=models.CommissionStatus.CALCULATED).first()
        real_run = models.ReconciliationRun.objects.create(
            cycle_month=JUL,
            original_filename='REAL_INSURER_MIS_JULY.xlsx')
        models.ReconciliationItem.objects.create(
            commission_record=record, run=real_run, cycle_month=JUL,
            match_result=models.MatchResult.MATCHED,
            outgoing_basis='net_payable',
            outgoing_commission=record.net_payable,
            incoming_commission=record.net_payable)

        with self.assertRaisesMessage(CommandError, 'NON-seed run'):
            call_command('retire_dev_fixtures', '--apply')
        self.assertTrue(models.ReconciliationRun.objects.filter(
            pk=real_run.pk).exists())
        self.assertEqual(models.Partner.objects.filter(
            name__in=self.SCENARIO_NAMES).count(), 7)

    def test_kept_dims_warn_when_a_real_version_occupies_the_product(self):
        """A product already holding a NON-seed version keeps its dims (the
        catalog is in use) and the operator gets the reconcile-by-hand
        warning instead of a silent delete."""
        slab = models.PartnerSlab.objects.get(code='TYPE_1')
        models.RateGridVersion.objects.create(
            product='HEALTH', partner_slab=slab,
            effective_month=date(2026, 8, 1),
            status=models.GridVersionStatus.DRAFT,
            source_ref='BLESS load 2026-08-15: august book md5=xyz')

        out = self._run('--apply')

        self.assertIn('KEPT: seed dimension HEALTH/', out)
        self.assertEqual(models.RateDimension.objects.filter(
            product='HEALTH', name__in=('segment', 'insurer')).count(), 2)
        # The other seed products' dims are orphaned and gone.
        self.assertEqual(models.RateDimension.objects.filter(
            product__in=('LIFE', 'SME', 'TRAVEL'),
            name__in=('segment', 'insurer')).count(), 0)


# ---------------------------------------------------------------------------
# S-1 (review fix): the boot-path retirement is PINNED, not just YAML text.
# ---------------------------------------------------------------------------
class BootPathPinTests(TestCase):
    """render.yaml's startCommand is the ONLY thing keeping the seed off the
    hosted boot path - pin it so a well-meaning revert trips a RED test."""

    def _start_command(self):
        path = live_settings.BASE_DIR.parent / 'render.yaml'
        for line in path.read_text(encoding='utf-8').splitlines():
            if 'startCommand:' in line:
                return line
        self.fail('render.yaml has no startCommand line')

    def test_the_boot_path_never_seeds(self):
        line = self._start_command()
        self.assertNotIn('seed_dev_data', line)

    def test_the_boot_path_migrates_then_bootstraps(self):
        line = self._start_command()
        self.assertIn('migrate', line)
        self.assertIn('bootstrap_users', line)
        self.assertLess(line.index('migrate'), line.index('bootstrap_users'))


# ---------------------------------------------------------------------------
# S-3: hosted hardening - session age, SSL redirect, login throttle.
# ---------------------------------------------------------------------------
def _load_settings_fresh(env):
    """Execute concord/settings.py as a THROWAWAY module under a controlled
    environment - the only honest way to prove its env-keyed branches (the
    live settings object was evaluated once at process start)."""
    import concord.settings as live_module
    spec = importlib.util.spec_from_file_location(
        'concord_settings_probe', live_module.__file__)
    mod = importlib.util.module_from_spec(spec)
    with mock.patch.dict(os.environ, env, clear=True):
        spec.loader.exec_module(mod)
    return mod


class HardeningSettingsTests(TestCase):
    """S-3 RED->GREEN: the three hardening gaps the brief pinned (no session
    age / no SSL redirect / no login throttle) are closed in settings."""

    def test_a_session_lasts_ten_hours_not_two_weeks(self):
        self.assertEqual(live_settings.SESSION_COOKIE_AGE, 10 * 60 * 60)

    def test_ssl_redirect_turns_on_with_the_render_host(self):
        mod = _load_settings_fresh(
            {'RENDER_EXTERNAL_HOSTNAME': 'concord.onrender.com'})
        self.assertTrue(mod.SECURE_SSL_REDIRECT)
        self.assertIn('concord.onrender.com', mod.ALLOWED_HOSTS)

    def test_ssl_redirect_stays_off_locally(self):
        mod = _load_settings_fresh({})
        self.assertFalse(getattr(mod, 'SECURE_SSL_REDIRECT', False))

    def test_the_login_throttle_rate_is_declared(self):
        rates = live_settings.REST_FRAMEWORK['DEFAULT_THROTTLE_RATES']
        self.assertEqual(rates['login'], '10/min')

    def test_one_trusted_proxy_hop_is_declared(self):
        # Without NUM_PROXIES, DRF keys the anonymous throttle on the WHOLE
        # client-controllable X-Forwarded-For header - varying it per
        # request would mint fresh keys and void the login limit.
        self.assertEqual(live_settings.REST_FRAMEWORK['NUM_PROXIES'], 1)


class LoginThrottleTests(APITestCase):
    """S-3 RED->GREEN: the N+1th login attempt inside the window is a LOUD
    429 (the brief's exact pin). Cache cleared both sides so the throttle
    counters never leak into the rest of the suite."""

    def setUp(self):
        cache.clear()

    def tearDown(self):
        cache.clear()

    def _attempt(self, password='wrong'):
        return self.client.post(
            '/api/auth/login/',
            {'username': 'nobody', 'password': password}, format='json')

    def test_the_eleventh_attempt_in_the_window_is_a_429(self):
        for _ in range(10):
            self.assertEqual(self._attempt().status_code, 400)
        self.assertEqual(self._attempt().status_code, 429)

    def test_a_spoofed_xff_prefix_cannot_mint_fresh_throttle_keys(self):
        """Behind Render's single proxy hop the rightmost XFF entry is the
        address the PROXY appended - a client varying its own XFF junk per
        request must still burn one shared budget (NUM_PROXIES=1)."""
        for i in range(10):
            resp = self.client.post(
                '/api/auth/login/',
                {'username': 'nobody', 'password': 'wrong'}, format='json',
                HTTP_X_FORWARDED_FOR='fake-%d, 203.0.113.9' % i)
            self.assertEqual(resp.status_code, 400)
        resp = self.client.post(
            '/api/auth/login/',
            {'username': 'nobody', 'password': 'wrong'}, format='json',
            HTTP_X_FORWARDED_FOR='fake-final, 203.0.113.9')
        self.assertEqual(resp.status_code, 429)

    def test_a_valid_login_inside_the_budget_still_works(self):
        models.User.objects.create_user(
            'finance', password='pw', role=models.Role.FINANCE)
        resp = self.client.post(
            '/api/auth/login/',
            {'username': 'finance', 'password': 'pw'}, format='json')
        self.assertEqual(resp.status_code, 200)


# ---------------------------------------------------------------------------
# S-0 PIN (launch-blockers sprint, slice A): MAKE FAILURE VISIBLE.
# Before this sprint settings.py declared no LOGGING and no ADMINS, so an
# unhandled 500 during the July run printed NOWHERE (the free plan has no
# shell); DEBUG was env-only, so one wrong dashboard value would have served
# tracebacks to the world; a hosted boot with no CONCORD_SECRET_KEY fell back
# to the PUBLISHED dev key; and gunicorn ran with no --timeout, so the 30s
# default governed the closure upload, the consolidate and the whole calc run.
# ---------------------------------------------------------------------------

class VisibilitySettingsTests(TestCase):
    """RED on HEAD: settings.LOGGING does not exist."""

    def test_logging_sends_request_errors_to_stderr(self):
        logging_conf = getattr(live_settings, 'LOGGING', None)
        self.assertIsNotNone(
            logging_conf, 'settings.LOGGING is absent - an unhandled 500 on '
                          'the hosted instance prints nowhere.')
        handlers = logging_conf['handlers']
        self.assertEqual(handlers['console']['class'],
                         'logging.StreamHandler')
        # Render captures the process STDERR; a stdout handler would be
        # interleaved with gunicorn's access log and is harder to read.
        self.assertIs(handlers['console']['stream'], sys.stderr)
        req = logging_conf['loggers']['django.request']
        self.assertIn('console', req['handlers'])
        self.assertEqual(req['level'], 'ERROR')
        # Our own package must be able to log too (INFO and above).
        core_logger = logging_conf['loggers']['core']
        self.assertIn('console', core_logger['handlers'])

    def test_an_unhandled_view_error_reaches_the_configured_handler(self):
        # s107 follow-on 48 (AUD-A2-005 site 4): this used to attach its OWN
        # StreamHandler and log through it, so it proved that Python's
        # logging works - settings.LOGGING was never exercised and the test
        # would have stayed green with the whole dict deleted. Now the
        # handler, formatter and level all come FROM settings.LOGGING; the
        # only thing changed is where the stream points.
        import logging
        import logging.config

        from django.conf import settings

        stream = io.StringIO()
        conf = dict(settings.LOGGING)
        conf['handlers'] = {
            'console': dict(settings.LOGGING['handlers']['console'],
                            stream=stream)}
        logger = logging.getLogger('django.request')
        try:
            logging.config.dictConfig(conf)
            logger.info('quiet: below the configured level')
            logger.error('boom: synthetic unhandled error',
                         exc_info=(ValueError, ValueError('boom'), None))
            emitted = stream.getvalue()
        finally:
            logging.config.dictConfig(settings.LOGGING)

        self.assertIn('boom: synthetic unhandled error', emitted)
        self.assertIn('ValueError', emitted)
        # The CONFIGURED formatter ran - a bare handler prints the message
        # alone, with no level and no logger name.
        self.assertIn('ERROR django.request:', emitted)
        # The CONFIGURED level gates it: django.request is ERROR, so the
        # INFO line above must NOT be here.
        self.assertNotIn('quiet: below the configured level', emitted)


class BootSafetySettingsTests(TestCase):
    """RED on HEAD: DEBUG is env-only and a missing secret key is silent."""

    def test_the_render_host_forces_debug_off_whatever_the_env_says(self):
        mod = _load_settings_fresh({
            'RENDER_EXTERNAL_HOSTNAME': 'concord.onrender.com',
            'CONCORD_DEBUG': '1',            # a wrong dashboard value
            'CONCORD_SECRET_KEY': 'x' * 50,
        })
        self.assertFalse(mod.DEBUG)
        self.assertTrue(mod.SESSION_COOKIE_SECURE)
        self.assertTrue(mod.CSRF_COOKIE_SECURE)

    def test_local_dev_debug_default_is_untouched(self):
        # The local default must NOT be flipped - breaking dev mid-week is
        # worse than the risk the hosted branch above already closes.
        self.assertTrue(_load_settings_fresh({}).DEBUG)
        self.assertFalse(_load_settings_fresh({'CONCORD_DEBUG': '0'}).DEBUG)

    def test_a_hosted_boot_without_a_secret_key_refuses_at_import(self):
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured):
            _load_settings_fresh({
                'DATABASE_URL': 'postgres://u:p@localhost:5432/db'})

    def test_a_local_boot_without_a_secret_key_still_works(self):
        mod = _load_settings_fresh({})
        self.assertTrue(mod.SECRET_KEY.startswith('django-insecure-'))

    def test_a_local_act_against_a_remote_db_works_with_any_key(self):
        # docs/HOSTED_REAL_RUNBOOK.md's DB-act pattern: a LOCAL manage.py
        # command pointed at the hosted database. It signs nothing, so any
        # throwaway value must satisfy the guard - otherwise the guard breaks
        # every hosted act on run night, which is worse than what it prevents.
        mod = _load_settings_fresh({
            'DATABASE_URL': 'postgres://u:p@localhost:5432/db',
            'CONCORD_SECRET_KEY': 'local-act-throwaway'})
        self.assertEqual(mod.SECRET_KEY, 'local-act-throwaway')
        self.assertEqual(mod.DATABASES['default']['ENGINE'],
                         'django.db.backends.postgresql')

    def test_the_refusal_tells_the_operator_how_to_fix_it(self):
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured) as ctx:
            _load_settings_fresh({
                'DATABASE_URL': 'postgres://u:p@localhost:5432/db'})
        message = str(ctx.exception)
        self.assertIn('CONCORD_SECRET_KEY', message)
        self.assertIn('LOCAL command', message)


class DatabaseUrlValueTests(TestCase):
    """PAY-8 / AUD-P6-002 and its s97 follow-on. The guard that refuses a
    present-but-USELESS DATABASE_URL had no test at all - the s95 near-miss
    it exists to prevent (a command meant for hosted silently rewriting the
    local book) was pinned only by prose. Both shapes are here now."""

    def test_a_present_but_empty_url_refuses_at_import(self):
        # os.environ.get() is FALSY for this, so every downstream guard used
        # to fall through to the LOCAL sqlite file - the exact inversion.
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured) as ctx:
            _load_settings_fresh({'DATABASE_URL': '   ',
                                  'CONCORD_SECRET_KEY': 'x' * 50})
        self.assertIn('EMPTY', str(ctx.exception))

    def test_an_unfilled_placeholder_refuses_at_import(self):
        # OBSERVED 2026-08-13: a runbook line pasted verbatim left
        # `<external connection string>` in the variable. Not empty, so the
        # guard above passed it, and it died 140 lines later inside
        # dj_database_url as "Scheme '://' is unknown" - a message about URL
        # schemes for a mistake that has nothing to do with schemes.
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured) as ctx:
            _load_settings_fresh({
                'DATABASE_URL': '<external connection string>',
                'CONCORD_SECRET_KEY': 'x' * 50})
        message = str(ctx.exception)
        self.assertIn('PLACEHOLDER', message)
        self.assertIn('Render dashboard', message)

    def test_the_placeholder_refusal_never_prints_a_real_password(self):
        # The refusal echoes the offending value. That is safe ONLY because
        # it fires before a real URL can reach it - a real one has no angle
        # brackets. Pin the trigger so nobody widens it into a substring
        # match that would splash a live credential across the console.
        mod = _load_settings_fresh({
            'DATABASE_URL': 'postgres://user:s3cret@host:5432/db',
            'CONCORD_SECRET_KEY': 'local-act-throwaway'})
        self.assertEqual(mod.DATABASES['default']['PASSWORD'], 's3cret')

    def test_a_placeholder_without_angle_brackets_is_refused_too(self):
        # OBSERVED the same sitting, right after the angle-bracket guard
        # shipped: `postgresql://...paste yours here...`. No angle brackets,
        # so that guard passed it; it parsed into ENGINE=postgresql with an
        # EMPTY NAME and died inside dumpdata as "settings.DATABASES is
        # improperly configured". The lesson is that spotting placeholder
        # SPELLINGS is a losing game - the completeness of the parsed result
        # is the thing that actually distinguishes them.
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured) as ctx:
            _load_settings_fresh({
                'DATABASE_URL': 'postgresql://...paste yours here...',
                'CONCORD_SECRET_KEY': 'x' * 50})
        message = str(ctx.exception)
        self.assertIn('INCOMPLETE', message)
        self.assertIn('NAME', message)

    def test_the_incomplete_refusal_masks_the_password(self):
        # Unlike the placeholder case, a HALF-pasted URL can carry a real
        # credential - and this message echoes the value back. Mask it, or
        # the guard becomes the thing that leaks the database password into
        # a console log.
        from django.core.exceptions import ImproperlyConfigured
        with self.assertRaises(ImproperlyConfigured) as ctx:
            _load_settings_fresh({
                'DATABASE_URL': 'postgresql://user:s3cretpw@host:5432/',
                'CONCORD_SECRET_KEY': 'x' * 50})
        message = str(ctx.exception)
        self.assertNotIn('s3cretpw', message)
        self.assertIn('****', message)

    def test_a_complete_remote_url_is_accepted_unchanged(self):
        # The completeness guard must not refuse the real thing. This is the
        # shape Render hands out.
        mod = _load_settings_fresh({
            'DATABASE_URL': 'postgresql://concord:pw@dpg-abc123-a.oregon-'
                            'postgres.render.com:5432/concord_db',
            'CONCORD_SECRET_KEY': 'local-act-throwaway'})
        self.assertEqual(mod.DATABASES['default']['NAME'], 'concord_db')
        self.assertEqual(mod.DATABASES['default']['ENGINE'],
                         'django.db.backends.postgresql')

    def test_no_variable_at_all_still_uses_the_local_sqlite_file(self):
        # The guards must refuse a BROKEN value without touching the
        # ordinary local-dev path, which sets nothing.
        mod = _load_settings_fresh({})
        self.assertEqual(mod.DATABASES['default']['ENGINE'],
                         'django.db.backends.sqlite3')


class GunicornTimeoutPinTests(TestCase):
    """RED on HEAD: no --timeout, so gunicorn's 30s default governs the calc
    run, the closure upload and the consolidate."""

    def _start_command(self):
        path = live_settings.BASE_DIR.parent / 'render.yaml'
        for line in path.read_text(encoding='utf-8').splitlines():
            if 'startCommand:' in line:
                return line
        self.fail('render.yaml has no startCommand line')

    def test_the_worker_timeout_is_declared_and_generous(self):
        line = self._start_command()
        self.assertIn('--timeout', line)
        value = int(line.split('--timeout')[1].split()[0])
        self.assertGreaterEqual(value, 120)

    def test_the_access_log_goes_to_stdout(self):
        # "did the request even arrive" must be answerable from the log tail.
        self.assertIn('--access-logfile -', self._start_command())


class BasicAuthClosedTests(APITestCase):
    """SEC-1 (s107 follow-on 39): HTTP Basic is NOT an authentication path.

    DRF's default authentication classes enabled Basic beside sessions. The
    SPA never used it, and it was unthrottled - a password guess against
    ANY authenticated route had the password CHECKED ("Invalid
    username/password.") with no 429, sidestepping the login view's 10/min
    throttle. With Basic gone the login view is the only place a password
    is checked. RED before the settings change: a correct Basic header
    authenticated (200) and a wrong one was told it was wrong."""

    def setUp(self):
        self.user = models.User.objects.create_user(
            username='basic-probe', password='pw-correct',
            role=models.Role.ADMIN)

    def _basic(self, password):
        token = base64.b64encode(
            ('basic-probe:%s' % password).encode()).decode()
        return {'HTTP_AUTHORIZATION': 'Basic ' + token}

    def test_a_correct_basic_header_does_not_authenticate(self):
        resp = self.client.get('/api/partners/', **self._basic('pw-correct'))
        self.assertEqual(resp.status_code, 403)

    def test_a_wrong_basic_header_is_never_checked(self):
        # Under Basic a wrong password was answered 403 "Invalid
        # username/password." - the password HAD been checked, an oracle
        # outside the throttle. Now the header is ignored and the answer is
        # the ordinary anonymous one. (The status is 403 either way, so the
        # DETAIL is the assertion - a status-only pin would be green before
        # the fix, a funnel.)
        resp = self.client.get('/api/partners/', **self._basic('nope'))
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(resp.json()['detail'],
                         'Authentication credentials were not provided.')
        self.assertNotIn('WWW-Authenticate', resp)

    def test_the_session_path_is_untouched(self):
        self.assertTrue(self.client.login(username='basic-probe',
                                          password='pw-correct'))
        self.assertEqual(self.client.get('/api/partners/').status_code, 200)

    def test_session_is_the_only_declared_authentication_class(self):
        self.assertEqual(
            live_settings.REST_FRAMEWORK['DEFAULT_AUTHENTICATION_CLASSES'],
            ['rest_framework.authentication.SessionAuthentication'])


# ---------------------------------------------------------------------------
# HOSTED-KEEPALIVE-1 (s109 follow-on 3): a Postgres connection carries libpq
# keepalives, so a long hosted act is not dropped by a path that sees an
# idle socket; a local sqlite boot carries none of it.
# ---------------------------------------------------------------------------
class KeepaliveSettingsTests(TestCase):
    """RED without the settings change: the OPTIONS block carried only
    connect_timeout, so a long-running transaction's socket had nothing
    keeping it open through the path (five drops on record)."""

    _REMOTE = {'DATABASE_URL': 'postgres://u:p@localhost:5432/db',
               'CONCORD_SECRET_KEY': 'local-act-throwaway'}

    def test_a_postgres_boot_sets_the_four_libpq_keepalive_options(self):
        opts = _load_settings_fresh(self._REMOTE).DATABASES['default']['OPTIONS']
        self.assertEqual(opts['keepalives'], 1)
        self.assertEqual(opts['keepalives_idle'], 30)
        self.assertEqual(opts['keepalives_interval'], 10)
        self.assertEqual(opts['keepalives_count'], 5)
        # the s99 deadline stays beside them, unchanged
        self.assertEqual(opts['connect_timeout'], 10)

    def test_the_probes_give_up_well_inside_the_platform_patience(self):
        # idle + interval x count: how long a DEAD path takes to surface as
        # an OperationalError. It must be far below Render's 15-minute
        # port-scan kill (the s99 incident) or a dead path is silent again.
        opts = _load_settings_fresh(self._REMOTE).DATABASES['default']['OPTIONS']
        worst = (opts['keepalives_idle']
                 + opts['keepalives_interval'] * opts['keepalives_count'])
        self.assertLessEqual(worst, 120)

    def test_a_local_sqlite_boot_carries_no_keepalive_option(self):
        db = _load_settings_fresh({}).DATABASES['default']
        self.assertIn('sqlite', db['ENGINE'])
        for key in ('keepalives', 'keepalives_idle', 'keepalives_interval',
                    'keepalives_count', 'connect_timeout'):
            self.assertNotIn(key, db.get('OPTIONS', {}))
