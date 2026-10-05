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
from unittest import mock

from django.test import TestCase
from django.utils import timezone

from core import invoices, models, payout_holds
from core.tests_recon import make_insurer, make_partner, make_policy

JUL = date(2026, 7, 1)


from core.tests_seam_imports import assert_no_engine_import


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
    """The S-0 GREEN-at-birth pins ("pays full / pct unconsumed", commit
    0cd84c8) were REWRITTEN here by S-2 into the new truth - that flip IS
    the RED->GREEN evidence for the withhold slice."""

    def test_health_renewal_without_config_refuses_loudly(self):
        # S-2 FLIP of "pays full today": the rule now FIRES for this partner,
        # so an unconfigured RENEWAL_HOLD_PCT is a LOUD refusal - never a
        # silent 100% pay while the rule is in force (NO SILENT WRONG
        # PAYOUT). Nothing is written.
        _seed_config(hold_pct=None)   # no hold % configured
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.partner.id)
        self.assertIn('RENEWAL_HOLD_PCT', str(ctx.exception))
        self.assertFalse(models.PayoutBatch.objects.exists())
        self.assertFalse(models.CommissionHold.objects.exists())

    def test_seeded_hold_pct_now_withholds_half_the_gross(self):
        # S-2 FLIP of "changes nothing": 50% of each health-renewal GROSS is
        # withheld; GST/TDS are computed on the paid half (Q3, Pooja
        # 2026-08-05). 10000 -> paid 5000 (+900 GST -100 TDS = 5800);
        # 5000 -> paid 2500 (+450 -50 = 2900). Batch = 7500/1350/150/8700.
        _seed_config(hold_pct='50', hold_from=JUL)
        invoices.generate_batch(JUL, self.partner.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.partner)
        self.assertEqual(batch.total_gross_referral, Decimal('7500.00'))
        self.assertEqual(batch.total_gst, Decimal('1350.00'))
        self.assertEqual(batch.total_tds, Decimal('150.00'))
        self.assertEqual(batch.total_net_payable, Decimal('8700.00'))
        holds = {h.record_id: h for h in models.CommissionHold.objects.all()}
        self.assertEqual(set(holds), {self.r1.id, self.r2.id})
        self.assertEqual(holds[self.r1.id].held_amount, Decimal('5000.00'))
        self.assertEqual(holds[self.r2.id].held_amount, Decimal('2500.00'))
        for h in holds.values():
            self.assertEqual(h.status, models.HoldStatus.HELD)
            self.assertEqual(h.kind, models.HoldKind.RENEWAL_5050)
            self.assertEqual(h.hold_pct, Decimal('50'))
            self.assertEqual(h.batch_id, batch.id)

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


# ---------------------------------------------------------------------------
# S-2: the composition predicate (Q1) + the split arithmetic (Q3)
# ---------------------------------------------------------------------------

class CompositionPredicateTests(RenewalOnlyPartnerBase):
    """Q1: only a canonical FRESH health policy defeats the hold; the rule
    is health-scoped; portability / code-change / blank never defeat it
    (conservative - an over-hold is recoverable, an over-pay is not)."""

    def setUp(self):
        super().setUp()
        _seed_config(hold_pct='50', hold_from=JUL)

    def _policy(self, no, plan_type, product=models.ProductLine.HEALTH):
        policy = make_policy(self.partner, self.ins, policy_no=no,
                             net_premium='50000.00', product=product,
                             batch=self.batch)
        policy.plan_type = plan_type
        policy.save(update_fields=['plan_type'])
        return policy

    def _batch_net(self):
        invoices.generate_batch(JUL, self.partner.id)
        return models.PayoutBatch.objects.get(
            month=JUL, partner=self.partner).total_net_payable

    def test_fresh_health_policy_defeats_the_hold(self):
        _chain_record(self._policy('FRS1', 'Fresh'), gross='2000.00')
        # 17400 (renewals FULL) + 2320 (fresh: 2000 +360 -40) = 19720.
        self.assertEqual(self._batch_net(), Decimal('19720.00'))
        self.assertFalse(models.CommissionHold.objects.exists())

    def test_fresh_in_another_product_does_not_defeat(self):
        # Health-scoped: a fresh TRAVEL policy is not fresh HEALTH business.
        _chain_record(self._policy('TRV1', 'Fresh',
                                   product=models.ProductLine.TRAVEL),
                      gross='2000.00')
        # Renewals halved (8700) + travel full (2320).
        self.assertEqual(self._batch_net(), Decimal('11020.00'))
        self.assertEqual(models.CommissionHold.objects.count(), 2)

    def test_portability_does_not_defeat_and_is_not_held(self):
        # Portability-counts-as-fresh is OPEN (Q2b, with Rashi): it neither
        # defeats the hold NOR is itself held (it is not a renewal).
        _chain_record(self._policy('PRT1', 'Portability'), gross='2000.00')
        self.assertEqual(self._batch_net(), Decimal('11020.00'))
        holds = models.CommissionHold.objects.all()
        self.assertEqual({h.record_id for h in holds},
                         {self.r1.id, self.r2.id})

    def test_blank_and_unrecognised_do_not_defeat(self):
        # A blank/unrecognised token could be hiding anything - it is never
        # guessed into FRESH (its own record HOLDs at the engine anyway;
        # here it is a calc-HOLD row excluded from the payable set).
        # ('Top Up' was this test's token until TOPUP-APPLY-1 pinned it;
        # it keeps the row, and the next test covers it PRICED.)
        p = self._policy('UNK1', 'Top Up')
        models.CommissionRecord.objects.create(
            policy=p, status=models.CommissionStatus.HOLD,
            hold_reason='unrecognised transaction type (GAP-S1h)')
        p2 = self._policy('UNK2', 'Super Top Up')
        models.CommissionRecord.objects.create(
            policy=p2, status=models.CommissionStatus.HOLD,
            hold_reason='unrecognised transaction type (GAP-S1h)')
        self.assertEqual(self._batch_net(), Decimal('8700.00'))
        self.assertEqual(models.CommissionHold.objects.count(), 2)

    def test_a_priced_top_up_does_not_defeat_and_is_not_held(self):
        # TOPUP-APPLY-1 / D-78: a top-up PRICES as Fresh, but whether it is
        # fresh BUSINESS for the 50% rule is unanswered - so it pays in full
        # itself (it is not a renewal) and the renewals stay halved. If the
        # hold read the transaction type alone, this partner's two renewals
        # would be paid in full on the strength of one top-up.
        _chain_record(self._policy('TOP1', 'Top Up'), gross='2000.00')
        # Renewals halved (8700) + the top-up in full (2000 +360 -40).
        self.assertEqual(self._batch_net(), Decimal('11020.00'))
        holds = models.CommissionHold.objects.all()
        self.assertEqual({h.record_id for h in holds},
                         {self.r1.id, self.r2.id})

    def test_fresh_health_for_another_partner_does_not_defeat(self):
        other = make_partner('Other Partner', gst=True,
                             tds_basis=models.TdsBasis.ORGANISATION)
        p = make_policy(other, self.ins, policy_no='OTH1',
                        net_premium='50000.00', batch=self.batch)
        p.plan_type = 'Fresh'
        p.save(update_fields=['plan_type'])
        _chain_record(p, gross='2000.00')
        # The composition test is PER PARTNER: ours still holds.
        self.assertEqual(self._batch_net(), Decimal('8700.00'))

    def test_non_health_renewals_alone_never_hold(self):
        # A partner with ONLY life renewals: the rule is HEALTH-only.
        life = make_partner('Life Renewals Partner', gst=True,
                            tds_basis=models.TdsBasis.ORGANISATION)
        p = make_policy(life, self.ins, policy_no='LIF1',
                        net_premium='50000.00',
                        product=models.ProductLine.LIFE, batch=self.batch)
        p.plan_type = 'Renewal'
        p.save(update_fields=['plan_type'])
        _chain_record(p, gross='2000.00')
        invoices.generate_batch(JUL, life.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=life)
        self.assertEqual(batch.total_net_payable, Decimal('2320.00'))
        self.assertFalse(
            models.CommissionHold.objects.filter(batch=batch).exists())

    def test_explicit_zero_pct_holds_nothing(self):
        # An explicit 0 is finance saying "hold nothing" - legal, and NOT
        # the same as unconfigured (which refuses).
        row = models.CalcConfig.objects.get(
            key=models.ConfigKey.RENEWAL_HOLD_PCT)
        row.is_archived = True
        row.save(update_fields=['is_archived'])
        models.CalcConfig.objects.create(
            key=models.ConfigKey.RENEWAL_HOLD_PCT, qualifier='',
            value=Decimal('0'), effective_month=JUL)
        self.assertEqual(self._batch_net(), Decimal('17400.00'))
        self.assertFalse(models.CommissionHold.objects.exists())


class SplitArithmeticTests(RenewalOnlyPartnerBase):
    """Q3 to the paise: hold half of GROSS before TDS/GST; the paid half
    carries its OWN GST/TDS with round-at-END quantization."""

    def setUp(self):
        super().setUp()
        _seed_config(hold_pct='50', hold_from=JUL)

    def test_paid_half_figures_to_the_paise(self):
        invoices.generate_batch(JUL, self.partner.id)
        doc = invoices.partner_mis_document(JUL, self.partner.id)
        cells = {r['cells']['policy_no']: r for r in doc['rows']}
        row = cells['REN1']['cells']
        self.assertEqual(row['gross'], '5000.00')   # paid half of 10000
        self.assertEqual(row['gst'], '900.00')      # 18% OF THE PAID HALF
        self.assertEqual(row['tds'], '100.00')      # 2% OF THE PAID HALF
        self.assertEqual(row['net'], '5800.00')
        self.assertEqual(cells['REN1']['hold'],
                         {'held_amount': '5000.00', 'hold_pct': '50.00'})

    def test_odd_paisa_rounds_partner_favorable(self):
        # gross 99.99 -> paid = q(49.995) = 50.00 (HALF_UP), held 49.99.
        odd = _chain_record(
            _renewal_policy(self.partner, self.ins, 'ODD1', self.batch),
            gross='99.99')
        invoices.generate_batch(JUL, self.partner.id)
        hold = models.CommissionHold.objects.get(record=odd)
        self.assertEqual(hold.held_amount, Decimal('49.99'))
        doc = invoices.partner_mis_document(JUL, self.partner.id)
        row = next(r for r in doc['rows']
                   if r['cells']['policy_no'] == 'ODD1')['cells']
        self.assertEqual(row['gross'], '50.00')

    def test_gross_identity_paid_plus_held_is_exact(self):
        invoices.generate_batch(JUL, self.partner.id)
        doc = invoices.partner_mis_document(JUL, self.partner.id)
        # s107 follow-on 48 (AUD-A2-004 site 1, the headline): the identity
        # below is asserted inside `for ... if r['hold']`, over rows the
        # code under test produces - so an empty document, or one where no
        # row carries a hold, used to pass this money check silently. Both
        # are pinned by COUNT, which also catches a row appearing that
        # nobody meant to add.
        held = [r for r in doc['rows'] if r['hold']]
        self.assertTrue(doc['rows'], 'an empty document proves no identity')
        self.assertEqual(
            len(held), models.CommissionHold.objects.filter(
                record__policy__ingestion_batch__cycle_month=JUL).count(),
            'every held record must surface as a held ROW, or the identity '
            'below is being checked on a subset')
        self.assertTrue(held, 'no held row = nothing to add up')
        for r in doc['rows']:
            if r['hold']:
                rec = models.CommissionRecord.objects.get(pk=r['record_id'])
                self.assertEqual(
                    Decimal(r['cells']['gross'])
                    + Decimal(r['hold']['held_amount']),
                    rec.gross_referral)

    def test_non_registered_partner_paid_half_has_zero_gst(self):
        ind = make_partner('Ind Renewals', gst=False,
                           tds_basis=models.TdsBasis.INDIVIDUAL)
        p = make_policy(ind, self.ins, policy_no='INR1',
                        net_premium='50000.00', batch=self.batch)
        p.plan_type = 'Renewal'
        p.save(update_fields=['plan_type'])
        _chain_record(p, gross='1000.00', tds_pct='1', gst_registered=False)
        invoices.generate_batch(JUL, ind.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=ind)
        # paid 500.00, gst 0.00, tds 5.00, net 495.00.
        self.assertEqual(batch.total_gross_referral, Decimal('500.00'))
        self.assertEqual(batch.total_gst, Decimal('0.00'))
        self.assertEqual(batch.total_tds, Decimal('5.00'))
        self.assertEqual(batch.total_net_payable, Decimal('495.00'))

    def test_record_money_is_never_touched(self):
        invoices.generate_batch(JUL, self.partner.id)
        self.r1.refresh_from_db()
        self.assertEqual(self.r1.gross_referral, Decimal('10000.00'))
        self.assertEqual(self.r1.net_payable, Decimal('11600.00'))


class ConsistencyBeltTests(RenewalOnlyPartnerBase):
    """The chain-consistency belt: a candidate whose stored money departs
    from the re-derived chain by more than a paisa REFUSES the derivation
    (an audited EDIT override / a config moved under the record must never
    be mechanically split away)."""

    def setUp(self):
        super().setUp()
        _seed_config(hold_pct='50', hold_from=JUL)

    def test_overridden_net_refuses_loudly(self):
        # Simulate an audited approvals EDIT override: net moved by a rupee.
        self.r1.net_payable = Decimal('11601.00')
        self.r1.save(update_fields=['net_payable'])
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.partner.id)
        self.assertIn('REN1', str(ctx.exception))
        self.assertFalse(models.PayoutBatch.objects.exists())

    def test_one_paisa_drift_is_tolerated(self):
        # D-1 round-at-END legitimately leaves the stored net a paisa off a
        # re-derivation from the 2dp gross - that must NOT refuse.
        self.r1.net_payable = Decimal('11600.01')
        self.r1.save(update_fields=['net_payable'])
        invoices.generate_batch(JUL, self.partner.id)   # no raise
        self.assertEqual(models.CommissionHold.objects.count(), 2)

    def test_missing_gst_pct_refuses_for_registered_partner(self):
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.GST_PCT).delete()
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.partner.id)
        self.assertIn('GST', str(ctx.exception))


class PersistenceAndAuditTests(RenewalOnlyPartnerBase):
    """apply_holds: supersede on re-generate, the RELEASED double-pay guard,
    and the payout_hold_created audit chain."""

    def setUp(self):
        super().setUp()
        _seed_config(hold_pct='50', hold_from=JUL)

    def test_every_hold_is_audited_with_the_split_provenance(self):
        invoices.generate_batch(JUL, self.partner.id)
        rows = models.AuditLog.objects.filter(action='payout_hold_created')
        self.assertEqual(rows.count(), 2)
        payload = rows.get(
            after_values__policy_no='REN1').after_values
        self.assertEqual(payload['held_amount'], '5000.00')
        self.assertEqual(payload['paid_gross'], '5000.00')
        self.assertEqual(payload['paid_net'], '5800.00')
        self.assertEqual(payload['hold_pct'], '50.00')
        self.assertIn('HALF OF GROSS', payload['basis'])
        # The batch-generate audit carries the rollup too.
        gen = models.AuditLog.objects.get(action='payout_batch_generated')
        self.assertEqual(gen.after_values['held_5050_count'], 2)
        self.assertEqual(gen.after_values['held_5050_total'], '7500.00')

    def test_regenerate_supersedes_never_stacks(self):
        invoices.generate_batch(JUL, self.partner.id)
        invoices.generate_batch(JUL, self.partner.id)   # re-generate
        holds = models.CommissionHold.objects.filter(
            status=models.HoldStatus.HELD)
        self.assertEqual(holds.count(), 2)   # superseded, not stacked
        # Both derivations audited (append-only history).
        self.assertEqual(models.AuditLog.objects.filter(
            action='payout_hold_created').count(), 4)

    def test_released_hold_refuses_regenerate(self):
        # Future-proof double-pay guard: once a LATER CYCLE's batch has paid a
        # released hold, this cycle's batch can never be silently re-derived
        # under it. The release batch is an AUGUST one - the realistic release
        # shape (July withholds, a later cycle pays the held half), and the one
        # the slice-1 same-month lifecycle guard does NOT cover, so this proves
        # payout_holds.apply_holds' own guard is still load-bearing end-to-end.
        invoices.generate_batch(JUL, self.partner.id)
        batch = models.PayoutBatch.objects.get(month=JUL,
                                               partner=self.partner)
        release_batch = models.PayoutBatch.objects.create(
            month=date(2026, 8, 1), partner=self.partner, run_no=1)
        hold = models.CommissionHold.objects.get(record=self.r1)
        hold.status = models.HoldStatus.RELEASED
        hold.released_batch = release_batch
        hold.released_trigger = self.r2.policy
        hold.released_at = timezone.now()
        hold.save()
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.partner.id)
        self.assertIn('double pay', str(ctx.exception))
        batch.refresh_from_db()
        self.assertEqual(batch.total_net_payable, Decimal('8700.00'))

    def test_a_supplementary_run_blocks_regenerating_run_1(self):
        """SPRINT_PAYOUT_GUARDS slice 1: a run-2 batch for the SAME partner-
        month stops a run-1 re-generate at the outer lifecycle guard, before
        the hold derivation is even reached - so the refusal is mirrored in
        can_generate and the button is never offered."""
        invoices.generate_batch(JUL, self.partner.id)
        batch = models.PayoutBatch.objects.get(month=JUL,
                                               partner=self.partner, run_no=1)
        models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner, run_no=2)
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.partner.id)
        msg = str(ctx.exception)
        self.assertIn('Run 2', msg)
        self.assertIn('supplementary run', msg)
        batch.refresh_from_db()
        self.assertEqual(batch.total_net_payable, Decimal('8700.00'))


class DocumentAndProjectionTests(RenewalOnlyPartnerBase):
    """The hold is LOUD on every payout surface: both documents, the index
    row, the drawer detail - and the ADVICE FOOT identity still foots."""

    def setUp(self):
        super().setUp()
        _seed_config(hold_pct='50', hold_from=JUL)

    def test_advice_carries_the_renewal_hold_block_and_foots(self):
        doc = invoices.partner_payout_advice(JUL, self.partner.id)
        block = doc['renewal_hold']
        self.assertEqual(block['count'], 2)
        self.assertEqual(block['held_total'], '7500.00')
        self.assertEqual(block['full_gross'], '15000.00')
        self.assertEqual(block['pct'], '50.00')
        # full_gross - held_total = the taxable value advised.
        self.assertEqual(
            Decimal(block['full_gross']) - Decimal(block['held_total']),
            Decimal(doc['taxable_value']))
        # The vertical identity foots over the PAID figures.
        total = (Decimal(doc['taxable_value']) + Decimal(doc['gst']['total'])
                 - Decimal(doc['tds']['amount']))
        if doc['rounding_adjustment'] is not None:
            total += Decimal(doc['rounding_adjustment'])
        self.assertEqual(total, Decimal(doc['net_payable']))
        self.assertEqual(doc['net_payable'], '8700.00')

    def test_mis_reconciles_to_the_advice_net(self):
        mis = invoices.partner_mis_document(JUL, self.partner.id)
        advice = invoices.partner_payout_advice(JUL, self.partner.id)
        self.assertEqual(mis['totals']['net'], advice['net_payable'])
        self.assertEqual(mis['renewal_hold']['held_total'], '7500.00')
        self.assertIn('50.00%', mis['renewal_hold']['note'])

    def test_index_row_shows_the_hold_rollup(self):
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner'] == 'Renewal Only Partner')
        self.assertEqual(row['held_5050_count'], 2)
        self.assertEqual(row['held_5050_total'], '7500.00')
        self.assertIsNone(row['hold_blocked_reason'])
        self.assertEqual(row['net_payable'], '8700.00')

    def test_index_row_blocks_loudly_when_pct_unconfigured(self):
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.RENEWAL_HOLD_PCT).delete()
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner'] == 'Renewal Only Partner')
        self.assertIn('RENEWAL_HOLD_PCT', row['hold_blocked_reason'])
        self.assertFalse(row['can_generate'])
        # Dash totals - a full figure would overstate what the rule allows.
        self.assertIsNone(row['net_payable'])

    def test_detail_shows_rollup_and_blocks_generate_on_refusal(self):
        detail = invoices.build_detail(JUL, self.partner.id)
        self.assertEqual(detail['renewal_hold'],
                         {'count': 2, 'held_total': '7500.00'})
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.RENEWAL_HOLD_PCT).delete()
        blocked = invoices.build_detail(JUL, self.partner.id)
        self.assertIn('RENEWAL_HOLD_PCT',
                      blocked['generate_blocked_reason'])
        self.assertFalse(blocked['can_generate'])

    def test_generated_detail_rollup_comes_from_stored_holds(self):
        invoices.generate_batch(JUL, self.partner.id)
        detail = invoices.build_detail(JUL, self.partner.id)
        self.assertEqual(detail['renewal_hold'],
                         {'count': 2, 'held_total': '7500.00'})
        self.assertEqual(detail['net']['net_payable'], '8700.00')

    def test_invoice_record_reconciles_to_the_paid_net(self):
        invoices.generate_batch(JUL, self.partner.id)
        batch = models.PayoutBatch.objects.get(month=JUL,
                                               partner=self.partner)
        inv = batch.invoices.get(party=models.InvoiceParty.PARTNER)
        self.assertEqual(inv.amount, Decimal('8700.00'))
        self.assertEqual(inv.gst_amount, Decimal('1350.00'))

    def _flat(self, wb):
        import io
        import openpyxl
        buf = io.BytesIO()
        wb.save(buf)
        loaded = openpyxl.load_workbook(buf)
        return [c.value for row in loaded.active.iter_rows() for c in row
                if c.value is not None]

    def test_advice_export_prints_the_hold_provenance(self):
        from core import invoices_export
        doc = invoices.partner_payout_advice(JUL, self.partner.id)
        flat = self._flat(invoices_export.build_payout_advice_xlsx(doc))
        self.assertIn(invoices_export.HOLD_GROSS_LABEL, flat)
        self.assertIn(15000.0, flat)   # gross before hold
        self.assertIn(
            'Less: withheld - renewal hold (50.00% of gross)', flat)
        self.assertIn(8700.0, flat)    # the paid net, untouched

    def test_mis_export_lists_the_withheld_policies(self):
        from core import invoices_export
        doc = invoices.partner_mis_document(JUL, self.partner.id)
        flat = self._flat(invoices_export.build_partner_mis_xlsx(doc))
        self.assertIn(invoices_export.HOLD_BLOCK_TITLE, flat)
        self.assertIn('REN1 - held 5000.00 (50.00% of gross)', flat)
        self.assertIn('Total withheld: 7500.00 of 15000.00 gross', flat)


class DrawerProvenanceTests(RenewalOnlyPartnerBase):
    """The Master Payout drawer's payout_hold projection + timeline event."""

    def setUp(self):
        super().setUp()
        _seed_config(hold_pct='50', hold_from=JUL)
        invoices.generate_batch(JUL, self.partner.id)

    def test_detail_api_carries_the_payout_hold(self):
        from rest_framework.test import APIClient
        fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        client = APIClient()
        client.force_authenticate(fin)
        resp = client.get('/api/payouts/%d/' % self.r1.id)
        self.assertEqual(resp.status_code, 200)
        hold = resp.data['payout_hold']
        self.assertEqual(hold['held_amount'], '5000.00')
        self.assertEqual(hold['hold_pct'], '50.00')
        self.assertEqual(hold['kind'], 'RENEWAL_5050')
        # The timeline carries the withholding as a real recorded event.
        kinds = [e['kind'] for e in resp.data['audit']]
        self.assertIn('hold', kinds)
        # An unheld record serves null (absent, never a fake shape).
        life = make_partner('No Hold Partner')
        p = make_policy(life, self.ins, policy_no='NOH1', batch=self.batch)
        rec = _chain_record(p, gross='100.00', gst_registered=False)
        resp = client.get('/api/payouts/%d/' % rec.id)
        self.assertIsNone(resp.data['payout_hold'])


class WiringTests(TestCase):
    def test_payout_holds_does_not_import_engine(self):
        # NO SILENT WRONG PAYOUT: the split re-derives payout-layer figures
        # from stored records + config DATA - engine.py is deliberately not
        # imported (seam (a) untouched).
        from core import payout_holds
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
        assert_no_engine_import(self, payout_holds)

    def test_audit_scope_docstring_names_the_action(self):
        from core import audit, payout_holds
        self.assertIn(payout_holds.AUDIT_ACTION, audit.__doc__)


# RECALIBRATED s107 follow-on 12 (RECONGATE-1): the reconcile-before-
# generate gate is ON by default now (REQUIRE_RECONCILED_TO_GENERATE
# flipped True the day the first real reconciliation ran, D-20-measured).
# This module predates the gate and tests the 50/50 renewal-hold machinery,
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


class PaidSplitForTests(RenewalOnlyPartnerBase):
    """GAP-S5a R2: what a batch ACTUALLY PAID on a half-held record, restated
    by the same arithmetic that generated it - and refused when the record
    moved under the hold."""

    def setUp(self):
        super().setUp()
        _seed_config(hold_pct='50', hold_from=JUL)

    def test_the_paid_half_is_restated_to_the_paise(self):
        invoices.generate_batch(JUL, self.partner.id)
        self.r1.refresh_from_db()
        split = payout_holds.paid_split_for(self.r1)
        self.assertEqual(split.paid_gross, Decimal('5000.00'))
        self.assertEqual(split.paid_gst, Decimal('900.00'))
        self.assertEqual(split.paid_tds, Decimal('100.00'))
        self.assertEqual(split.paid_net, Decimal('5800.00'))
        self.assertEqual(split.held_gross, Decimal('5000.00'))

    def test_a_record_paid_in_full_has_no_split(self):
        other = make_partner('Full Pay Partner', gst=False,
                             tds_basis=models.TdsBasis.INDIVIDUAL)
        rec = _chain_record(
            make_policy(other, self.ins, policy_no='FULL1',
                        net_premium='10000.00', batch=self.batch),
            gross='1000.00', tds_pct='1', gst_registered=False)
        invoices.generate_batch(JUL, other.id)
        rec.refresh_from_db()
        self.assertIsNotNone(rec.payout_batch_id)
        self.assertIsNone(payout_holds.paid_split_for(rec))

    def test_an_unbatched_record_has_no_split(self):
        self.assertIsNone(payout_holds.paid_split_for(self.r1))
        self.assertIsNone(payout_holds.paid_split_for(None))

    def test_a_record_moved_under_its_hold_is_refused_not_guessed(self):
        invoices.generate_batch(JUL, self.partner.id)
        hold = models.CommissionHold.objects.get(record=self.r1)
        # The stored hold says 5000.00 was withheld; make the record say
        # something else (an out-of-band edit) and the restatement refuses.
        hold.held_amount = Decimal('4000.00')
        hold.save(update_fields=['held_amount'])
        self.r1.refresh_from_db()
        with self.assertRaises(ValueError) as ctx:
            payout_holds.paid_split_for(self.r1)
        self.assertIn('REN1', str(ctx.exception))
        self.assertIn('4000.00', str(ctx.exception))
        self.assertIn('5000.00', str(ctx.exception))
