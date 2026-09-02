"""S-2 (pre-bless groundwork): motor OD/TP basis matrix tests.

Proves BOTH WAYS per rule (the red-green pair): the 1.3 matrix resolves
VERBATIM for every pinned cell (green), and every unknown/missing/undated
lookup refuses with a reason (red) - a wrong basis is a wrong payout, so
there is no default branch. Also proves the config discipline: versioned
supersede-by-archive, first-of-month enforcement, partial-unique active
key, AuditLog coverage of every load, and idempotent seeding.
"""
from datetime import date

from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase

from core import models, motor_basis

JULY = date(2026, 7, 1)
AUG = date(2026, 8, 1)


class MatrixLoadTests(TestCase):

    def test_load_creates_16_audited_cells_idempotently(self):
        created, skipped = motor_basis.load_motor_basis_matrix(JULY)
        self.assertEqual((created, skipped), (16, 0))
        self.assertEqual(models.MotorBasisRule.objects.count(), 16)
        # GAP-S2i(f) spirit: every grid-config write lands in AuditLog.
        self.assertEqual(
            models.AuditLog.objects.filter(
                action='MOTOR_BASIS_RULE_LOADED',
                entity_type='MotorBasisRule').count(), 16)
        created2, skipped2 = motor_basis.load_motor_basis_matrix(JULY)
        self.assertEqual((created2, skipped2), (0, 16))
        self.assertEqual(models.MotorBasisRule.objects.count(), 16)

    def test_seed_command(self):
        call_command('seed_motor_basis', month='2026-07-01', verbosity=0)
        self.assertEqual(models.MotorBasisRule.objects.filter(
            effective_month=JULY, is_archived=False).count(), 16)

    def test_mid_month_refused(self):
        with self.assertRaises(ValueError):
            motor_basis.load_motor_basis_matrix(date(2026, 7, 15))

    def test_duplicate_active_cell_refused_by_db(self):
        motor_basis.load_motor_basis_matrix(JULY)
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                models.MotorBasisRule.objects.create(
                    vehicle_type=models.MotorVehicleType.PVT_CAR,
                    policy_type=models.MotorPolicyType.TP,
                    basis=models.RateBasis.OD,
                    effective_month=JULY)


class MatrixResolveTests(TestCase):

    def setUp(self):
        motor_basis.load_motor_basis_matrix(JULY)

    def test_pinned_matrix_verbatim(self):
        # GREEN: all 16 cells resolve exactly as finance wrote them.
        VT, PT, B = (models.MotorVehicleType, models.MotorPolicyType,
                     models.RateBasis)
        od_cells = {(VT.PVT_CAR, PT.BUNDLE), (VT.PVT_CAR, PT.OD),
                    (VT.PVT_CAR, PT.PACKAGE_COMPREHENSIVE)}
        for vt in VT.values:
            for pt in PT.values:
                basis, reason = motor_basis.resolve_motor_basis(
                    vt, pt, JULY)
                want = B.OD if (vt, pt) in od_cells else B.NET
                self.assertEqual(basis, want, '(%s, %s)' % (vt, pt))
                self.assertEqual(reason, '')
                self.assertIn(basis, B.values)

    def test_unknown_tokens_refuse(self):
        # RED: unrecognised tokens never default (1.3 keys are canonical
        # members; raw-token mapping is bless-sprint DATA).
        basis, reason = motor_basis.resolve_motor_basis(
            'PVT CAR', models.MotorPolicyType.TP, JULY)
        self.assertIsNone(basis)
        self.assertIn('vehicle type', reason)
        basis, reason = motor_basis.resolve_motor_basis(
            models.MotorVehicleType.PVT_CAR, 'Comprehensive', JULY)
        self.assertIsNone(basis)
        self.assertIn('policy type', reason)

    def test_no_active_cell_refuses(self):
        # RED: before the effective month there is NO matrix - HOLD, not
        # a guessed Net.
        basis, reason = motor_basis.resolve_motor_basis(
            models.MotorVehicleType.PVT_CAR, models.MotorPolicyType.OD,
            date(2026, 6, 30))
        self.assertIsNone(basis)
        self.assertIn('no active motor basis cell', reason)
        basis, reason = motor_basis.resolve_motor_basis(
            models.MotorVehicleType.PVT_CAR, models.MotorPolicyType.OD,
            None)
        self.assertIsNone(basis)
        self.assertIn('as_of', reason)

    def test_supersede_by_archive_and_reinsert(self):
        # Versioned config discipline: August flips a cell; July resolves
        # unchanged (history retained), August resolves the new value.
        rule = models.MotorBasisRule.objects.get(
            vehicle_type=models.MotorVehicleType.PVT_CAR,
            policy_type=models.MotorPolicyType.BUNDLE,
            effective_month=JULY, is_archived=False)
        models.MotorBasisRule.objects.create(
            vehicle_type=rule.vehicle_type, policy_type=rule.policy_type,
            basis=models.RateBasis.NET, effective_month=AUG,
            note='synthetic supersede (test fixture only)')
        july_basis, _ = motor_basis.resolve_motor_basis(
            rule.vehicle_type, rule.policy_type, date(2026, 7, 31))
        aug_basis, _ = motor_basis.resolve_motor_basis(
            rule.vehicle_type, rule.policy_type, date(2026, 8, 2))
        self.assertEqual(july_basis, models.RateBasis.OD)
        self.assertEqual(aug_basis, models.RateBasis.NET)
        # Archiving the August row falls back to the July history.
        models.MotorBasisRule.objects.filter(
            effective_month=AUG).update(is_archived=True)
        aug_basis2, _ = motor_basis.resolve_motor_basis(
            rule.vehicle_type, rule.policy_type, date(2026, 8, 2))
        self.assertEqual(aug_basis2, models.RateBasis.OD)

    def test_engine_consumes_the_matrix_since_the_release(self):
        # RECALIBRATED s107: this pin used to be INVERTED ("the engine
        # must NOT consume the matrix this sprint") - the wiring WAS the
        # bless-sprint work, and the release is that sprint. The engine
        # now must read the matrix (motor_basis) AND the derivation
        # (motor_vehicle_rows), and losing either import would silently
        # un-gate the OD/TP basis.
        import core.engine as engine_mod
        source = open(engine_mod.__file__, encoding='ascii').read()
        self.assertIn('motor_basis', source)
        self.assertIn('motor_vehicle_rows', source)
