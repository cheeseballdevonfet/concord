"""AUD-B7-004 - the GST arm of AUD-B7-002. Runs in the preship gate.

`Partner.gst_registered` is editable in place (AUD-B7-001: the bare Django
admin, no role gate, no AuditLog) while the GST on a record is a SNAPSHOT
taken at calculation. Flip it after the fact and the payout advice printed
"The partner is not GST-registered, so no GST is charged on the referral
fee." beside a net that still contained the GST - and the pay point minted
the batch.

MEASURED on the real July cycle before the fix (probe:
docs/probes/s106/gst_registration_drift_probe.py): of 17 GST-registered
partners with payable rows, **10 published that contradiction and 10 minted
a batch**. The other 7 refused - but only because they happened to sit on
the renewal-hold path where `payout_holds._belt` already re-derives the
chain. A guard that covers a subset selected by an unrelated property of the
partner's book is a coincidence, not a guard. After the fix: 17 of 17 refuse
at the pay point, 0 contradictions.

THE RULE is the one the TDS arm established, applied to the other flag: a
document describes the money on its own page. Where a printed statement
explains how a stored figure was produced, it follows the figure, not a
master that can move independently - and the pay point refuses when the two
disagree rather than recomputing, because re-deriving a blessed figure
during a document build is what seam (a) forbids.

Fixtures are SYNTHETIC. Nothing here imports engine.py.
"""
from datetime import date
from decimal import Decimal

from unittest import mock

from django.test import TestCase

from core import invoices, models, payout_holds
from core.tests_recon import make_insurer, make_partner, make_policy

JUL = date(2026, 7, 1)


def payable(policy, gross='1000', gst='180', tds='20'):
    g, x, t = Decimal(gross), Decimal(gst), Decimal(tds)
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.CALCULATED,
        rate_used=Decimal('10'), gross_referral=g, gst_amount=x,
        final_referral=g + x, tds_pct=Decimal('2'), tds_amount=t,
        net_payable=g + x - t)


class Base(TestCase):
    def setUp(self):
        models.CalcConfig.objects.create(
            key=models.ConfigKey.GST_PCT, qualifier='',
            value=Decimal('18'), effective_month=date(2026, 1, 1))
        for basis, val in ((models.TdsBasis.ORGANISATION, '2'),
                           (models.TdsBasis.INDIVIDUAL, '1')):
            models.CalcConfig.objects.create(
                key=models.ConfigKey.TDS_PCT, qualifier=basis,
                value=Decimal(val), effective_month=date(2026, 1, 1))
        self.insurer = make_insurer()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.partner = make_partner(name='Registered Ltd', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        self.policy = make_policy(self.partner, self.insurer,
                                  policy_no='GST-1', issue_date=JUL,
                                  batch=self.batch)
        self.record = payable(self.policy)

    def unregister(self):
        models.Partner.objects.filter(pk=self.partner.pk).update(
            gst_registered=False)
        self.partner.refresh_from_db()


class DriftDetectionTests(Base):
    def test_flag_turned_off_under_stored_gst_is_drift(self):
        self.assertEqual(payout_holds.gst_registration_drift([self.record]),
                         [])
        self.unregister()
        msgs = payout_holds.gst_registration_drift([self.record])
        self.assertEqual(len(msgs), 1)
        self.assertIn('GST-1', msgs[0])
        self.assertIn('180', msgs[0])

    def test_the_other_direction_is_drift_too(self):
        """Registered on the master, but the money was computed without GST.
        Both directions are wrong; reporting only the loud one would leave
        the partner underpaid and silent."""
        record = payable(
            make_policy(self.partner, self.insurer, policy_no='GST-2',
                        issue_date=JUL, batch=self.batch),
            gross='1000', gst='0', tds='20')
        msgs = payout_holds.gst_registration_drift([record])
        self.assertEqual(len(msgs), 1)
        self.assertIn('carries no GST', msgs[0])

    def test_a_zero_gross_registered_partner_is_not_drift(self):
        """The CONTROL that stops a false refusal: a genuinely zero payout
        carries no GST and that is correct, not a flag edit."""
        record = payable(
            make_policy(self.partner, self.insurer, policy_no='GST-3',
                        issue_date=JUL, batch=self.batch),
            gross='0', gst='0', tds='0')
        self.assertEqual(payout_holds.gst_registration_drift([record]), [])

    def test_a_genuinely_unregistered_partner_is_not_drift(self):
        partner = make_partner(name='Unregistered LLP', gst=False,
                               tds_basis=models.TdsBasis.ORGANISATION)
        record = payable(
            make_policy(partner, self.insurer, policy_no='GST-4',
                        issue_date=JUL, batch=self.batch),
            gross='1000', gst='0', tds='20')
        self.assertEqual(payout_holds.gst_registration_drift([record]), [])


class GenerateRefusesTests(Base):
    def test_generate_refuses_after_the_flag_moves(self):
        self.unregister()
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.partner.pk)
        msg = str(ctx.exception)
        self.assertIn('AUD-B7-004', msg)
        self.assertIn('GST-1', msg)
        self.assertIn('RE-RUN THE CALCULATION', msg)

    def test_nothing_is_written_when_it_refuses(self):
        self.unregister()
        with self.assertRaises(ValueError):
            invoices.generate_batch(JUL, self.partner.pk)
        self.assertEqual(
            models.PayoutBatch.objects.filter(partner=self.partner).count(),
            0)

    def test_an_untouched_partner_still_generates(self):
        """The CONTROL - the guard must not block an ordinary run."""
        invoices.generate_batch(JUL, self.partner.pk)
        self.assertEqual(
            models.PayoutBatch.objects.filter(partner=self.partner).count(),
            1)


class AdviceDescribesItsOwnMoneyTests(Base):
    def test_the_note_never_sits_beside_gst_in_the_money(self):
        """The exact contradiction 10 real partners published."""
        self.unregister()
        advice = invoices.partner_payout_advice(JUL, self.partner.pk)
        self.assertGreater(Decimal(advice['gst']['total']), Decimal('0'))
        self.assertIsNone(advice['gst_not_applicable_note'])

    def test_applicability_follows_the_money_not_the_master(self):
        self.unregister()
        advice = invoices.partner_payout_advice(JUL, self.partner.pk)
        self.assertTrue(advice['gst']['applicable'])

    def test_a_truly_unregistered_partner_still_reads_as_before(self):
        """The CONTROL. This change must not take the note away from the
        partners it was written for."""
        partner = make_partner(name='Unregistered LLP', gst=False,
                               tds_basis=models.TdsBasis.ORGANISATION)
        payable(make_policy(partner, self.insurer, policy_no='GST-5',
                            issue_date=JUL, batch=self.batch),
                gross='1000', gst='0', tds='20')
        advice = invoices.partner_payout_advice(JUL, partner.pk)
        self.assertFalse(advice['gst']['applicable'])
        self.assertIsNotNone(advice['gst_not_applicable_note'])


# RECALIBRATED s107 follow-on 12 (RECONGATE-1): the reconcile-before-
# generate gate is ON by default now (REQUIRE_RECONCILED_TO_GENERATE
# flipped True the day the first real reconciliation ran, D-20-measured).
# This module predates the gate and tests the GST-registration drift belt,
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
