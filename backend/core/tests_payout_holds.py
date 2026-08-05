"""E7 50/50 HEALTH renewal hold - behavior tests (docs/SPRINT_E7_5050_PLAN.md).

S-0 PINS (session 66, 2026-08-05): TODAY'S TRUTH at the payout layer,
pinned GREEN-AT-BIRTH and said so - these are not regression proofs of a
fix, they are the honest "before" photograph the S-2 withhold slice flips
RED -> GREEN:

  * a HEALTH renewal record for a renewal-only-health partner computes and
    is PAID ITS FULL FIGURES by generate_batch (the platform would pay July
    health renewals at 100% today - the roadmap expectation note);
  * a seeded RENEWAL_HOLD_PCT changes NOTHING (resolved by the engine's
    ResolvedConfig since S1, consumed NOWHERE);
  * Partner.renewal_hold_flag defaults False (the engine's flag-gate,
    engine.py step 3, is DORMANT: no production writer exists - the flag
    is set only by test fixtures; behavior of the gate itself is covered
    in tests_engine).

Fixtures are SYNTHETIC; no client data. CommissionRecords are built
directly with full, internally-consistent money sets (GAP-S1c holds);
nothing here imports or invokes engine.py (seam (a) untouched).
"""
from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from core import invoices, models
from core.tests_recon import make_insurer, make_partner, make_policy

JUL = date(2026, 7, 1)


def _renewal_policy(partner, insurer, no, batch, product=None):
    """A HEALTH (default) policy whose plan_type carries the canonical
    'Renewal' spelling (normalize.TRANSACTION_RENEWAL downstream)."""
    policy = make_policy(partner, insurer, policy_no=no,
                         net_premium='100000.00', product=product,
                         batch=batch)
    policy.plan_type = 'Renewal'
    policy.save(update_fields=['plan_type'])
    return policy


def _chain_record(policy, gross, gst_pct='18', tds_pct='2',
                  gst_registered=True):
    """A CALCULATED record whose stored figures are the EXACT engine chain
    over `gross` (round-at-END from a clean 2dp gross): gst = gross x gst%,
    tds = gross x tds%, net = gross + gst - tds. The E7 split re-derives
    this chain as its consistency belt, so E7 fixtures are chain-exact."""
    g = Decimal(gross)
    gst = (g * Decimal(gst_pct) / 100).quantize(Decimal('0.01')) \
        if gst_registered else Decimal('0.00')
    tds = (g * Decimal(tds_pct) / 100).quantize(Decimal('0.01'))
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.CALCULATED,
        rate_used=Decimal('18'), gross_referral=g, gst_amount=gst,
        final_referral=g + gst, tds_pct=Decimal(tds_pct), tds_amount=tds,
        net_payable=g + gst - tds)


def _seed_config(gst='18', hold_pct='50', hold_from=JUL):
    """Seed GST_PCT + RENEWAL_HOLD_PCT as versioned config DATA (synthetic
    test rows; effective dating mirrors the Q4 'from July' answer)."""
    models.CalcConfig.objects.create(
        key=models.ConfigKey.GST_PCT, qualifier='', value=Decimal(gst),
        effective_month=date(2026, 1, 1))
    if hold_pct is not None:
        models.CalcConfig.objects.create(
            key=models.ConfigKey.RENEWAL_HOLD_PCT, qualifier='',
            value=Decimal(hold_pct), effective_month=hold_from)


class RenewalOnlyPartnerBase(TestCase):
    """A JUL cycle with a GST-registered org partner whose HEALTH business is
    ONLY renewals (two renewal policies, chain-exact figures) - the exact
    shape the Q1 composition test selects."""

    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.partner = make_partner('Renewal Only Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        self.r1 = _chain_record(
            _renewal_policy(self.partner, self.ins, 'REN1', self.batch),
            gross='10000.00')
        self.r2 = _chain_record(
            _renewal_policy(self.partner, self.ins, 'REN2', self.batch),
            gross='5000.00')
        # Full-chain totals: gross 15000.00, gst 2700.00, tds 300.00,
        # net 17400.00.


class PinsTodayTests(RenewalOnlyPartnerBase):
    """S-0: today's payout-layer truth (GREEN-at-birth pins - the S-2
    withhold slice REWRITES these two generate expectations RED->GREEN)."""

    def test_health_renewal_pays_full_today(self):
        # TODAY the platform pays a renewal-only-health partner IN FULL -
        # the honesty note the roadmap carries until the E7 gated act.
        _seed_config(hold_pct=None)   # no hold % configured
        invoices.generate_batch(JUL, self.partner.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.partner)
        self.assertEqual(batch.total_gross_referral, Decimal('15000.00'))
        self.assertEqual(batch.total_gst, Decimal('2700.00'))
        self.assertEqual(batch.total_tds, Decimal('300.00'))
        self.assertEqual(batch.total_net_payable, Decimal('17400.00'))

    def test_seeded_hold_pct_changes_nothing_today(self):
        # RENEWAL_HOLD_PCT is resolved into ResolvedConfig (engine.py) but
        # consumed NOWHERE - a seeded 50 must alter no figure today.
        _seed_config(hold_pct='50', hold_from=JUL)
        invoices.generate_batch(JUL, self.partner.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.partner)
        self.assertEqual(batch.total_net_payable, Decimal('17400.00'))

    def test_renewal_hold_flag_is_dormant_by_default(self):
        # The engine flag-gate (engine.py step 3) has NO production writer;
        # the field default keeps it dormant. Gate behavior with the flag
        # SET is covered in tests_engine - not re-proven here.
        field = models.Partner._meta.get_field('renewal_hold_flag')
        self.assertIs(field.default, False)
        self.assertFalse(
            models.Partner.objects.filter(renewal_hold_flag=True).exists())


# ---------------------------------------------------------------------------
# S-1: CommissionHold model constraints (RED -> GREEN)
# ---------------------------------------------------------------------------

class CommissionHoldConstraintTests(RenewalOnlyPartnerBase):
    """The five DB constraints bite (RED) while valid shapes pass (GREEN).
    Follows the tests_ledger CheckConstraint convention (transaction.atomic
    around the failing create so the test connection survives)."""

    def setUp(self):
        super().setUp()
        self.payout_batch = models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner)   # DRAFT: totals-exempt

    def _hold(self, **kw):
        base = dict(record=self.r1, kind=models.HoldKind.RENEWAL_5050,
                    status=models.HoldStatus.HELD,
                    held_amount=Decimal('5000.00'),
                    hold_pct=Decimal('50.00'), batch=self.payout_batch)
        base.update(kw)
        return models.CommissionHold.objects.create(**base)

    def test_valid_held_shape_is_storable(self):
        hold = self._hold()
        self.assertEqual(hold.status, models.HoldStatus.HELD)
        self.assertIsNone(hold.released_batch)

    def test_held_amount_must_be_positive(self):
        for bad in (Decimal('0.00'), Decimal('-1.00')):
            with transaction.atomic(), self.assertRaises(IntegrityError):
                self._hold(held_amount=bad)

    def test_hold_pct_must_be_a_real_percentage(self):
        for bad in (Decimal('0.00'), Decimal('100.01')):
            with transaction.atomic(), self.assertRaises(IntegrityError):
                self._hold(hold_pct=bad)

    def test_kind_and_status_must_be_members(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._hold(kind='')
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._hold(status='PENDING')

    def test_held_shape_forbids_release_evidence(self):
        # HELD with ANY release field set is an invalid third shape.
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._hold(released_at=timezone.now())
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._hold(released_batch=self.payout_batch)

    def test_released_requires_full_evidence(self):
        # RELEASED without its run-2 batch + trigger + timestamp is
        # unstorable (no partial release evidence - mirrors GAP-S1c).
        trigger = self.r1.policy
        run2 = models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner, run_no=2)
        complete = dict(status=models.HoldStatus.RELEASED,
                        released_batch=run2, released_trigger=trigger,
                        released_at=timezone.now())
        for missing in ('released_batch', 'released_trigger', 'released_at'):
            partial = dict(complete)
            partial[missing] = None
            with transaction.atomic(), self.assertRaises(IntegrityError):
                self._hold(**partial)
        released = self._hold(**complete)   # GREEN: the full shape stores
        self.assertEqual(released.status, models.HoldStatus.RELEASED)

    def test_one_active_hold_per_record(self):
        self._hold()
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._hold()   # second HELD hold on the same record
        # A RELEASED hold coexists with a HELD one (history, not stacking).
        run2 = models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner, run_no=2)
        self._hold(record=self.r2, status=models.HoldStatus.RELEASED,
                   released_batch=run2, released_trigger=self.r2.policy,
                   released_at=timezone.now())
        self._hold(record=self.r2)   # a NEW active hold after a release
