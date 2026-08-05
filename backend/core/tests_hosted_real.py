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
from datetime import date

from django.core.management import call_command
from django.test import TestCase

from core import models, payouts
from core.management.commands.grid_load_books import blocking_version_for
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)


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
