"""S-2 (pre-bless groundwork): the motor OD/TP basis matrix service.

CONFIG NOT CODE: the matrix itself lives as versioned, AuditLog-audited
MotorBasisRule DATA rows; this module only loads the finance-written cells
and resolves lookups against them. Pinned in writing: finance reply
2026-07-11 item 1.3, approved 2026-07-13 -

    Vehicle Type            Bundle  OD      Package/Compr.  TP
    Private Car (PVT CAR)   OD      OD      OD              Net
    Two Wheeler             Net     Net     Net             Net
    Commercial Vehicle      Net     Net     Net             Net
    MISD / PCV              Net     Net     Net             Net

WIRED INTO THE MONEY PATH s107 (the motor release, recorded go): the
engine's step-8 basis gate reads resolve_motor_basis on every motor
calculation and cross-checks the grid cell's own stored basis against it
- a disagreement HOLDs naming both sides. This module still computes NO
money; it answers WHICH premium component the rate multiplies. An unknown
vehicle/policy type or a missing cell resolves to (None, reason) and the
CALLER HOLDs - never a guessed basis: a wrong basis is a wrong payout.
"""
from django.db import transaction

from core import models

# The 1.3 matrix VERBATIM (16 cells). Single-source enums from models.py -
# never redeclared here.
_VT = models.MotorVehicleType
_PT = models.MotorPolicyType
_B = models.RateBasis

MATRIX_1_3 = tuple(
    (vt, pt, basis)
    for vt, row in (
        (_VT.PVT_CAR, (_B.OD, _B.OD, _B.OD, _B.NET)),
        (_VT.TWO_WHEELER, (_B.NET, _B.NET, _B.NET, _B.NET)),
        (_VT.COMMERCIAL_VEHICLE, (_B.NET, _B.NET, _B.NET, _B.NET)),
        (_VT.MISD_PCV, (_B.NET, _B.NET, _B.NET, _B.NET)),
    )
    for pt, basis in zip(
        (_PT.BUNDLE, _PT.OD, _PT.PACKAGE_COMPREHENSIVE, _PT.TP), row)
)

SOURCE_REF_1_3 = ('finance reply 2026-07-11 item 1.3 (Pooja Shedge), '
                  'approved 2026-07-13 (Tanish, after Rashi review)')


@transaction.atomic
def load_motor_basis_matrix(effective_month, actor=None,
                            source_ref=SOURCE_REF_1_3):
    """Insert the 1.3 matrix as active rows for `effective_month`,
    idempotently (an existing active cell for the same key+month is left
    untouched, never edited in place - supersede is archive+insert).
    Every created row lands in AuditLog (grid-config write coverage,
    GAP-S2i(f) spirit). Returns (created, skipped)."""
    created = skipped = 0
    for vt, pt, basis in MATRIX_1_3:
        exists = models.MotorBasisRule.objects.filter(
            vehicle_type=vt, policy_type=pt,
            effective_month=effective_month, is_archived=False).exists()
        if exists:
            skipped += 1
            continue
        rule = models.MotorBasisRule.objects.create(
            vehicle_type=vt, policy_type=pt, basis=basis,
            effective_month=effective_month, source_ref=source_ref)
        models.AuditLog.objects.create(
            actor=actor, action='MOTOR_BASIS_RULE_LOADED',
            entity_type='MotorBasisRule', entity_id=str(rule.pk),
            before_values=None,
            after_values={
                'vehicle_type': str(vt), 'policy_type': str(pt),
                'basis': str(basis),
                'effective_month': str(effective_month),
                'source_ref': source_ref})
        created += 1
    return created, skipped


def resolve_motor_basis(vehicle_type, policy_type, as_of):
    """(basis, reason). basis is a models.RateBasis value or None; when
    None the reason says exactly why and the caller HOLDs (BASIS
    category). Tokens must be the canonical MotorVehicleType /
    MotorPolicyType members - mapping RAW source tokens to these is grid
    vocabulary DATA (bless sprint), deliberately not done here."""
    if vehicle_type not in models.MotorVehicleType.values:
        return None, ('unknown vehicle type %r - not a MotorVehicleType '
                      'member; never defaulted to a basis' % (vehicle_type,))
    if policy_type not in models.MotorPolicyType.values:
        return None, ('unknown policy type %r - not a MotorPolicyType '
                      'member; never defaulted to a basis' % (policy_type,))
    if as_of is None:
        return None, ('no as_of date - cannot pick the matrix version to '
                      'apply')
    rule = (models.MotorBasisRule.objects
            .filter(vehicle_type=vehicle_type, policy_type=policy_type,
                    is_archived=False, effective_month__lte=as_of)
            .order_by('-effective_month').first())
    if rule is None:
        return None, ('no active motor basis cell for (%s, %s) on-or-'
                      'before %s - the matrix is versioned config; load '
                      'it before motor activates'
                      % (vehicle_type, policy_type, as_of))
    return rule.basis, ''
