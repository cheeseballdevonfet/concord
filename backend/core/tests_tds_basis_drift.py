"""AUD-B7-002 - a partner's TDS basis may not be edited out from under the
money that was computed from it. Runs in the preship gate.

THE DEFECT, as reproduced on real data by
docs/probes/s106/tds_basis_drift_probe.py before any of this existed:
`Partner.tds_basis` is editable in place (AUD-B7-001 - the bare Django admin,
no app-role gate, no AuditLog) while `CommissionRecord.tds_pct` is a SNAPSHOT
taken at calculation. Nothing compared the two. So an edit AFTER calculation
left every document printing the NEW basis label beside money deducted at the
OLD rate, and the pay point minted the batch without a murmur. The two rates
configured on the real database differ by a full percentage point, so the
failure mode PAYS a plausible number rather than HOLDING - which is the one
shape the working rules call unshippable.

THE RULE, stated without naming the bug: a document may not attribute a
figure to an input the figure was not computed from. A printed label that
describes how a stored number was produced is derived from the same snapshot
as the number, never re-read from a master that can move independently - and
the pay point refuses outright when the two disagree, because correcting the
money is the engine's job under sign-off, not a document build's.

Fixtures are SYNTHETIC. Nothing here imports engine.py (seam (a) untouched)
and no blessed figure is recomputed.
"""
from datetime import date
from decimal import Decimal

from unittest import mock

from django.test import TestCase

from core import invoices, models
from core.tests_recon import make_insurer, make_partner, make_policy

JUL = date(2026, 7, 1)
ORG = models.TdsBasis.ORGANISATION
IND = models.TdsBasis.INDIVIDUAL


def seed_tds(org='2', ind='1', effective=date(2026, 1, 1)):
    """TDS_PCT as versioned config DATA, qualified BY BASIS - the shape
    engine.resolve_config reads."""
    for basis, value in ((ORG, org), (IND, ind)):
        if value is not None:
            models.CalcConfig.objects.create(
                key=models.ConfigKey.TDS_PCT, qualifier=basis,
                value=Decimal(value), effective_month=effective)


def seed_gst(pct='18'):
    models.CalcConfig.objects.create(
        key=models.ConfigKey.GST_PCT, qualifier='', value=Decimal(pct),
        effective_month=date(2026, 1, 1))


def payable_record(policy, tds_pct='2', gross='1000', gst='180'):
    """A CALCULATED record whose net foots gross + GST - TDS exactly."""
    g, x = Decimal(gross), Decimal(gst)
    pct = Decimal(tds_pct)
    tds = (g * pct / Decimal('100')).quantize(Decimal('0.01'))
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.CALCULATED,
        rate_used=Decimal('10'), gross_referral=g, gst_amount=x,
        final_referral=g + x, tds_pct=pct, tds_amount=tds,
        net_payable=g + x - tds)


class Base(TestCase):
    def setUp(self):
        seed_gst()
        seed_tds()
        self.insurer = make_insurer()
        # scope_for_cycle keys the sheet off the INGESTION BATCH's
        # cycle_month, not the policy's issue date - a policy with no batch
        # is on no cycle's sheet at all.
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.partner = make_partner(name='Drifty Ltd', gst=True,
                                    tds_basis=ORG)
        self.policy = make_policy(self.partner, self.insurer,
                                  policy_no='DRIFT-1', issue_date=JUL,
                                  batch=self.batch)
        self.record = payable_record(self.policy, tds_pct='2')
        self.actor = models.User.objects.create_user(
            username='approver-tds', password='x')

    def flip(self, to=IND):
        models.Partner.objects.filter(pk=self.partner.pk).update(
            tds_basis=to)
        self.partner.refresh_from_db()


class LabelComesFromTheSnapshotTests(Base):
    """The label a partner reads must describe the money on the same page."""

    def test_advice_label_does_not_follow_a_basis_edit(self):
        before = invoices.partner_payout_advice(JUL, self.partner.pk)
        self.assertEqual(before['tds']['basis_label'], 'Organisation')
        self.flip()
        after = invoices.partner_payout_advice(JUL, self.partner.pk)
        # The money did not move, so the label must not either.
        self.assertEqual(after['tds']['pct'], before['tds']['pct'])
        self.assertEqual(after['tds']['amount'], before['tds']['amount'])
        self.assertEqual(after['tds']['basis_label'], 'Organisation')

    def test_mis_label_does_not_follow_a_basis_edit(self):
        self.flip()
        mis = invoices.partner_mis_document(JUL, self.partner.pk)
        self.assertEqual(mis['partner']['tds_basis_label'], 'Organisation')

    def test_label_tracks_the_basis_when_nothing_has_drifted(self):
        """The CONTROL. An INDIVIDUAL partner whose money was computed at
        the individual rate reads 'Individual' - the label is derived, not
        pinned to one value."""
        partner = make_partner(name='Clean Individual', gst=True,
                               tds_basis=IND)
        policy = make_policy(partner, self.insurer, policy_no='CLEAN-1',
                             issue_date=JUL, batch=self.batch)
        payable_record(policy, tds_pct='1')
        advice = invoices.partner_payout_advice(JUL, partner.pk)
        self.assertEqual(advice['tds']['basis_label'], 'Individual')


class GenerateRefusesTests(Base):
    """The pay point. An honest label is not enough - the money is wrong."""

    def test_generate_refuses_after_a_basis_edit(self):
        self.flip()
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.partner.pk)
        msg = str(ctx.exception)
        self.assertIn('AUD-B7-002', msg)
        self.assertIn('DRIFT-1', msg)          # names the policy
        self.assertIn('2.00', msg)             # what was stored
        self.assertIn('1.0000', msg)           # what the new basis resolves to
        self.assertIn('RE-RUN THE CALCULATION', msg)

    def test_generate_writes_nothing_when_it_refuses(self):
        self.flip()
        with self.assertRaises(ValueError):
            invoices.generate_batch(JUL, self.partner.pk)
        self.assertEqual(
            models.PayoutBatch.objects.filter(partner=self.partner).count(),
            0)

    def test_generate_still_works_when_the_basis_never_moved(self):
        """The CONTROL - the guard must not block an ordinary run."""
        detail = invoices.generate_batch(JUL, self.partner.pk)
        self.assertIsNotNone(detail)
        self.assertEqual(
            models.PayoutBatch.objects.filter(partner=self.partner).count(),
            1)


class DriftCheckScopeTests(Base):
    """What the check may and may not claim. Each of these was a real
    over-reach in the first cut of the fix."""

    def test_a_versioned_rate_change_is_not_drift(self):
        """ADJACENT INPUT. A TDS change landing mid-cycle legitimately gives
        two rows on one document two different rates, each correct at its
        OWN date. Comparing either against a single cycle-level rate would
        manufacture a disagreement that is not there."""
        models.CalcConfig.objects.create(
            key=models.ConfigKey.TDS_PCT, qualifier=ORG,
            value=Decimal('5'), effective_month=date(2026, 7, 15))
        late = make_policy(self.partner, self.insurer, policy_no='DRIFT-2',
                           issue_date=date(2026, 7, 20), batch=self.batch)
        payable_record(late, tds_pct='5')      # correct at ITS date
        self.assertIsNone(invoices.tds_basis_drift(
            self.partner, list(models.CommissionRecord.objects.all())))
        invoices.generate_batch(JUL, self.partner.pk)   # must not raise

    def test_missing_config_is_not_reported_as_drift(self):
        """THE NARROWING, pinned so it cannot silently widen again. With no
        TDS rate configured at all the question cannot be asked, and the
        engine's own config hold owns that case. The first cut refused here
        and fired on 63 unrelated cases in this suite."""
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.TDS_PCT).delete()
        self.flip()
        self.assertIsNone(invoices.tds_basis_drift(
            self.partner, [self.record]))

    def test_an_audited_override_is_not_refused_twice(self):
        """A human who deliberately overrode tds_pct through the approval
        edit path has ALREADY made the decision this refusal exists to
        force."""
        self.flip()
        models.Approval.objects.create(
            policy=self.policy, step=models.ApprovalStep.OPERATIONS,
            actor=self.actor, decision=models.ApprovalDecision.EDIT,
            before_values={'tds_pct': '1.00'},
            after_values={'tds_pct': '2.00'})
        self.assertIsNone(invoices.tds_basis_drift(
            self.partner, [self.record]))

    def test_an_unrelated_edit_does_not_exempt_the_record(self):
        """The exemption is keyed on tds_pct being in after_values, not on
        an approval merely existing - otherwise any edit would switch the
        guard off."""
        self.flip()
        models.Approval.objects.create(
            policy=self.policy, step=models.ApprovalStep.OPERATIONS,
            actor=self.actor, decision=models.ApprovalDecision.EDIT,
            before_values={'net_payable': '1.00'},
            after_values={'net_payable': '2.00'})
        self.assertIsNotNone(invoices.tds_basis_drift(
            self.partner, [self.record]))


class DrawerSurfacesItTests(Base):
    """The detail drawer is diagnostic: it must SHOW the problem, not refuse
    (a human needs the screen to render in order to see what generate will
    refuse and why)."""

    def test_detail_reports_both_bases_and_the_drift(self):
        self.flip()
        detail = invoices.build_detail(JUL, self.partner.pk)
        block = detail['partner']
        self.assertEqual(block['tds_basis_label'], 'Organisation')
        self.assertEqual(block['tds_basis_current'], 'Individual')
        self.assertIn('AUD-B7-002', block['tds_basis_drift'])

    def test_detail_is_quiet_when_nothing_drifted(self):
        detail = invoices.build_detail(JUL, self.partner.pk)
        self.assertIsNone(detail['partner']['tds_basis_drift'])


# RECALIBRATED s107 follow-on 12 (RECONGATE-1): the reconcile-before-
# generate gate is ON by default now (REQUIRE_RECONCILED_TO_GENERATE
# flipped True the day the first real reconciliation ran, D-20-measured).
# This module predates the gate and tests the TDS-basis drift belt,
# not the gate; its fixtures never reconcile, so the module keeps the
# pre-flip default. The gate itself is tested UNMOCKED in
# tests_recon_scope (default-on pin, uncovered-refusal and
# covered-generate paths) - this patch narrows nothing there.
_RECON_GATE_OFF = mock.patch.object(
    invoices, 'REQUIRE_RECONCILED_TO_GENERATE', False)


def setUpModule():
    _RECON_GATE_OFF.start()


def tearDownModule():
    _RECON_GATE_OFF.stop()
