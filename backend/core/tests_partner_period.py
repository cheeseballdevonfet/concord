"""GAP-S1j: the per-partner, per-quarter, per-segment aggregate.

WHAT THESE PIN. The primitive itself is arithmetic, and arithmetic is the
easy half. The half worth testing is the REFUSALS: the client has settled
the shape of the note-9 release test (7.5% of TOTAL business, health,
portability counts, no carry-forward) and has NOT settled what "business" is
measured in. A module that quietly picked premium or count would release or
withhold real money on a coin-flip, so the tests below hold it to producing
NO verdict until a caller names the basis.

Fixtures are SYNTHETIC; no client data. Nothing here imports or invokes
engine.py (seam (a) untouched, pinned by assert_no_engine_import).
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from core import models, normalize, partner_period, payout_holds
from core.tests_recon import make_insurer, make_partner, make_policy
from core.tests_seam_imports import assert_no_engine_import

APR = date(2026, 4, 1)
MAY = date(2026, 5, 1)
JUN = date(2026, 6, 1)
JUL = date(2026, 7, 1)


def _policy(partner, insurer, no, batch, plan_type, premium='100000.00',
            product=None):
    policy = make_policy(partner, insurer, policy_no=no,
                         net_premium=premium, product=product, batch=batch)
    policy.plan_type = plan_type
    policy.save(update_fields=['plan_type'])
    return policy


def _generated_batch(partner, month=APR):
    """A GENERATED batch with its four totals present - the
    payoutbatch_nondraft_totals_present constraint is the batch-level twin
    of GAP-S1c, so a fixture states the money rather than dodging to
    DRAFT (a DRAFT batch could carry no hold at all)."""
    # get_or_create, not create: one batch per (partner, month, run_no) is
    # a DB constraint, and a fixture with several holds in one month is
    # several holds on ONE batch - which is what a real month looks like.
    batch, _made = models.PayoutBatch.objects.get_or_create(
        partner=partner, month=month,
        defaults=dict(
            status=models.PayoutBatchStatus.GENERATED,
            total_gross_referral=Decimal('1000.00'),
            total_gst=Decimal('180.00'), total_tds=Decimal('20.00'),
            total_net_payable=Decimal('1160.00')))
    return batch


def _record(policy, status=None):
    return models.CommissionRecord.objects.create(
        policy=policy,
        status=status or models.CommissionStatus.CALCULATED,
        rate_used=Decimal('18'), gross_referral=Decimal('1000.00'),
        gst_amount=Decimal('180.00'), final_referral=Decimal('1180.00'),
        tds_pct=Decimal('2'), tds_amount=Decimal('20.00'),
        net_payable=Decimal('1160.00'))


class ClientMeasureTests(TestCase):
    """D-63 (s109): the client named the basis - net premium, health only.
    It is DECLARED with its provenance, not defaulted: test_release still
    refuses a caller that names none."""

    def test_the_client_basis_is_premium_with_its_provenance(self):
        self.assertEqual(partner_period.CLIENT_MEASURE,
                         partner_period.MEASURE_PREMIUM)
        self.assertIn('2026-09-09', partner_period.CLIENT_MEASURE_PROVENANCE)
        self.assertIn('Net Premium always',
                      partner_period.CLIENT_MEASURE_PROVENANCE)


class QuarterConventionTests(TestCase):
    """The financial-quarter boundary is OUR declared convention, not a
    client answer - so it is pinned here, where a change to it is visible,
    rather than assumed at a dozen call sites."""

    def test_the_four_quarters_start_in_april(self):
        for month, label in ((date(2026, 4, 1), '2026-Q1'),
                             (date(2026, 6, 30), '2026-Q1'),
                             (date(2026, 7, 1), '2026-Q2'),
                             (date(2026, 10, 5), '2026-Q3'),
                             (date(2027, 1, 1), '2026-Q4'),
                             (date(2027, 3, 31), '2026-Q4')):
            self.assertEqual(partner_period.quarter_of(month).label, label,
                             month)

    def test_a_january_month_belongs_to_the_PREVIOUS_financial_year(self):
        """The trap in every FY implementation: January 2027 is 2026-Q4, and
        labelling it 2027-Q1 would split one quarter's business across two
        assessments and lose the no-carry-forward boundary."""
        q = partner_period.quarter_of(date(2027, 2, 14))
        self.assertEqual(q.label, '2026-Q4')
        self.assertEqual(q.months, (date(2027, 1, 1), date(2027, 2, 1),
                                    date(2027, 3, 1)))

    def test_a_quarter_is_exactly_three_consecutive_first_of_months(self):
        q = partner_period.quarter_of(JUL)
        self.assertEqual(q.months, (JUL, date(2026, 8, 1), date(2026, 9, 1)))
        self.assertEqual(q.start, JUL)
        self.assertEqual(q.end_month, date(2026, 9, 1))

    def test_every_quarter_carries_the_convention_that_produced_it(self):
        """It is named on the value, not just in a comment, because the
        client has NOT confirmed the boundary - the only statement of it on
        record is our own annotation beside 'Will discuss this further in
        meet.'"""
        self.assertEqual(partner_period.quarter_of(JUL).convention,
                         partner_period.QUARTER_CONVENTION)

    def test_no_month_is_not_a_period(self):
        with self.assertRaises(ValueError):
            partner_period.quarter_of(None)


class AssessmentArithmeticTests(TestCase):
    """One partner, one quarter, three cycles."""

    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.partner = make_partner('Quarterly Partner')
        self.other = make_partner('Someone Else')
        self.batches = {m: models.IngestionBatch.objects.create(
            cycle_month=m, source=models.PolicySource.UPLOAD)
            for m in (APR, MAY, JUN, JUL)}
        self.q = partner_period.quarter_of(APR)

    def _assess(self, partner=None, product=None):
        return partner_period.assess(
            (partner or self.partner).id, self.q, product=product)

    def test_an_empty_quarter_has_NO_ratio_rather_than_a_zero_one(self):
        """0/0 is not 0%. A partner who wrote nothing has not failed the
        test - there was nothing to test - and reporting 0% would read as a
        failure and withhold money on a fact that does not exist."""
        a = self._assess()
        self.assertTrue(a.is_empty)
        self.assertIsNone(a.ratio_by_premium)
        self.assertIsNone(a.ratio_by_count)

    def test_it_sums_the_three_cycles_of_the_quarter_and_no_others(self):
        for month in (APR, MAY, JUN):
            _record(_policy(self.partner, self.ins, 'P%s' % month.month,
                            self.batches[month], 'Renewal'))
        _record(_policy(self.partner, self.ins, 'PJUL', self.batches[JUL],
                        'Renewal'))
        a = self._assess()
        self.assertEqual(a.total_count, 3, 'July is a different quarter')
        self.assertEqual(a.total_premium, Decimal('300000.00'))
        self.assertEqual(a.months_with_records, (APR, MAY, JUN))

    def test_another_partners_business_is_not_this_partners_business(self):
        _record(_policy(self.partner, self.ins, 'MINE', self.batches[APR],
                        'Renewal'))
        _record(_policy(self.other, self.ins, 'THEIRS', self.batches[APR],
                        'Fresh'))
        a = self._assess()
        self.assertEqual(a.total_count, 1)
        self.assertEqual(a.fresh_count, 0)

    def test_another_product_line_is_not_this_segments_business(self):
        """The grain the client settled twice is per quarter AND per
        segment. A motor policy must not dilute the health ratio."""
        _record(_policy(self.partner, self.ins, 'H1', self.batches[APR],
                        'Renewal'))
        _record(_policy(self.partner, self.ins, 'M1', self.batches[APR],
                        'Fresh', product=models.ProductLine.MOTOR))
        a = self._assess()
        self.assertEqual(a.product, payout_holds.HOLD_PRODUCT)
        self.assertEqual(a.total_count, 1)
        self.assertEqual(a.fresh_count, 0, 'the motor Fresh must not count')

    def test_a_PORTABILITY_case_counts_as_fresh_and_is_shown_separately(self):
        """D-36, in the client's own words: 'Yes port case business can be
        considered under fresh in this case'. It is fresh BY DECISION, not
        by the policy's own word, so the assessment carries the slice
        separately - a reader is entitled to see how much of the ratio it
        is carrying."""
        _record(_policy(self.partner, self.ins, 'R1', self.batches[APR],
                        'Renewal'))
        _record(_policy(self.partner, self.ins, 'P1', self.batches[MAY],
                        'Portability'))
        a = self._assess()
        self.assertEqual(a.fresh_count, 1)
        self.assertEqual(a.fresh_premium, Decimal('100000.00'))
        self.assertEqual(a.portability_count, 1)
        self.assertEqual(a.portability_premium, Decimal('100000.00'))
        self.assertEqual(a.ratio_by_count, Decimal('50.00'))

    def test_a_TOP_UP_counts_as_fresh_and_is_shown_separately(self):
        """RECALIBRATED 2026-10-07 (D-78 / D-81) - this was
        test_a_TOP_UP_is_business_but_is_not_counted_as_fresh. Until then a
        top-up was in the denominator and OUT of the numerator
        (TOPUP-APPLY-1: nobody had said it counts, and the test pinned
        that). Finance then answered "Does a Top Up count as fresh business
        for this 30%?" - "yes"
        (correspondence/2026-10-07-pooja-whatsapp-answers-RAW.md line 21).
        So it counts, and like portability it is fresh BY DECISION, so its
        slice is kept. Same fixture, one assertion more than before."""
        _record(_policy(self.partner, self.ins, 'R1', self.batches[APR],
                        'Renewal'))
        _record(_policy(self.partner, self.ins, 'T1', self.batches[MAY],
                        'Top Up'))
        a = self._assess()
        self.assertEqual(a.total_count, 2)
        self.assertEqual(a.total_premium, Decimal('200000.00'))
        self.assertEqual(a.fresh_count, 1)
        self.assertEqual(a.fresh_premium, Decimal('100000.00'))
        self.assertEqual(a.top_up_count, 1)
        self.assertEqual(a.top_up_premium, Decimal('100000.00'))
        # A genuine Fresh policy counts beside it, and is not a top-up.
        _record(_policy(self.partner, self.ins, 'F1', self.batches[JUN],
                        'Fresh'))
        a = self._assess()
        self.assertEqual(a.fresh_count, 2)
        self.assertEqual(a.fresh_premium, Decimal('200000.00'))
        self.assertEqual(a.top_up_count, 1)

    def test_the_denominator_is_TOTAL_business_not_fresh_business(self):
        """The register warns about this in its own words (D-41): 'NOT
        "7.5% of fresh business" - a first draft of this row said that and
        was corrected on review; a builder reading it would have built the
        wrong test.' One fresh in four is 25%, not 100%."""
        _record(_policy(self.partner, self.ins, 'F1', self.batches[APR],
                        'Fresh'))
        for n in range(3):
            _record(_policy(self.partner, self.ins, 'R%d' % n,
                            self.batches[MAY], 'Renewal'))
        a = self._assess()
        self.assertEqual(a.total_count, 4)
        self.assertEqual(a.ratio_by_count, Decimal('25.00'))

    def test_the_two_measures_DISAGREE_and_that_is_the_whole_point(self):
        """One large renewal and one small fresh policy: 50% by count and
        under 1% by premium. Whichever basis the client names decides
        whether this partner is paid, which is exactly why the module
        refuses to pick one."""
        _record(_policy(self.partner, self.ins, 'BIG', self.batches[APR],
                        'Renewal', premium='1000000.00'))
        _record(_policy(self.partner, self.ins, 'SMALL', self.batches[MAY],
                        'Fresh', premium='5000.00'))
        a = self._assess()
        self.assertEqual(a.ratio_by_count, Decimal('50.00'))
        self.assertEqual(a.ratio_by_premium, Decimal('0.50'))

    def test_a_HELD_record_is_still_business_the_partner_wrote(self):
        """scope_for_cycle includes HOLD records on purpose - the sheet
        surfaces an unresolved figure, it never hides one - and a policy
        our platform could not price is still business the partner did."""
        _record(_policy(self.partner, self.ins, 'HELD1', self.batches[APR],
                        'Fresh'), status=models.CommissionStatus.HOLD)
        a = self._assess()
        self.assertEqual(a.total_count, 1)
        self.assertEqual(a.fresh_count, 1)

    def test_a_REJECTED_record_is_not_business(self):
        """An approval kill is not a payout row, and scope_for_cycle is the
        single source that says so."""
        _record(_policy(self.partner, self.ins, 'REJ', self.batches[APR],
                        'Fresh'), status=models.CommissionStatus.REJECTED)
        self.assertTrue(self._assess().is_empty)

    def _hold(self, policy, amount='500.00', status=None, month=APR):
        record = _record(policy)
        return models.CommissionHold.objects.create(
            record=record, kind=models.HoldKind.RENEWAL_5050,
            status=status or models.HoldStatus.HELD,
            held_amount=Decimal(amount), hold_pct=Decimal('50.00'),
            batch=_generated_batch(policy.partner, month))

    def test_every_filter_on_the_held_money_query_is_load_bearing(self):
        """One hold that should count, and FOUR decoys - one per filter
        clause. Before this, the file's only holds already matched every
        clause, so any of the four could be deleted with the suite green:
        a query whose filters nothing exercises is four assertions nobody
        makes."""
        mine = _policy(self.partner, self.ins, 'MINE', self.batches[APR],
                       'Renewal')
        self._hold(mine, '500.00')

        # (a) another partner's hold
        self._hold(_policy(self.other, self.ins, 'THEIRS',
                           self.batches[APR], 'Renewal'), '111.00')
        # (b) another product line
        self._hold(_policy(self.partner, self.ins, 'MOTOR1',
                           self.batches[APR], 'Renewal',
                           product=models.ProductLine.MOTOR), '222.00')
        # (c) outside the quarter - July is 2026-Q2
        self._hold(_policy(self.partner, self.ins, 'JULY1',
                           self.batches[JUL], 'Renewal'), '333.00',
                   month=JUL)
        # (d) a RELEASED hold. Nothing writes one today, but the release
        # sprint will, and money already paid out is not money still held.
        released = _record(_policy(self.partner, self.ins, 'REL1',
                                   self.batches[APR], 'Renewal'))
        batch = _generated_batch(self.partner)
        models.CommissionHold.objects.create(
            record=released, kind=models.HoldKind.RENEWAL_5050,
            status=models.HoldStatus.RELEASED, held_amount=Decimal('444.00'),
            hold_pct=Decimal('50.00'), batch=batch, released_batch=batch,
            released_trigger=released.policy, released_at=timezone.now())

        a = self._assess()
        self.assertEqual(a.held_record_count, 1)
        self.assertEqual(a.held_amount, Decimal('500.00'),
                         'exactly one of the five holds belongs here')

    def test_it_reports_the_held_money_for_the_quarter(self):
        policy = _policy(self.partner, self.ins, 'R1', self.batches[APR],
                         'Renewal')
        record = _record(policy)
        batch = _generated_batch(self.partner)
        models.CommissionHold.objects.create(
            record=record, kind=models.HoldKind.RENEWAL_5050,
            status=models.HoldStatus.HELD, held_amount=Decimal('500.00'),
            hold_pct=Decimal('50.00'), batch=batch)
        a = self._assess()
        self.assertEqual(a.held_record_count, 1)
        self.assertEqual(a.held_amount, Decimal('500.00'))


class TheVerdictRefusesWithoutAnAnsweredBasisTests(TestCase):
    """The half that matters. premium-vs-count is OPEN with the client, so
    there is no verdict to give - and no default to fall back on."""

    def setUp(self):
        self.ins = make_insurer('Insurer B General Insurance Ltd')
        self.partner = make_partner('Under Test')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=APR, source=models.PolicySource.UPLOAD)
        self.q = partner_period.quarter_of(APR)
        # The two measures MUST differ here, or a test that claims to show
        # both cannot tell them apart: one small fresh policy against three
        # large renewals is 25.00% by count and 1.64% by premium.
        _record(_policy(self.partner, self.ins, 'F1', self.batch, 'Fresh',
                        premium='5000.00'))
        for n in range(3):
            _record(_policy(self.partner, self.ins, 'R%d' % n, self.batch,
                            'Renewal', premium='100000.00'))
        self.a = partner_period.assess(self.partner.id, self.q)

    def test_the_fixture_really_does_separate_the_two_measures(self):
        """Pinned explicitly, because the version of this fixture that
        shipped first had both ratios at 25.00% and quietly disarmed the
        test below."""
        self.assertEqual(self.a.ratio_by_count, Decimal('25.00'))
        self.assertEqual(self.a.ratio_by_premium, Decimal('1.64'))

    def test_no_basis_means_NO_verdict_and_the_reason_names_who_owes_it(self):
        qualifies, reason = partner_period.test_release(self.a,
                                                        threshold_pct='7.5')
        self.assertIsNone(qualifies, 'a quiet False withholds real money')
        self.assertIn('premium-vs-count', reason)
        self.assertIn('open with the client', reason)

    def test_the_refusal_shows_BOTH_ratios_so_the_ask_is_concrete(self):
        """FM-13: name a way out that exists. The way out is the client's
        answer, and the sentence carries the numbers that make the question
        worth asking."""
        _qualifies, reason = partner_period.test_release(
            self.a, threshold_pct='7.5')
        # BOTH figures, and they are different figures - which is the whole
        # reason the answer matters: by count this partner clears 7.5% and
        # by premium it does not.
        self.assertIn('1.64%', reason)
        self.assertIn('25.00%', reason)
        self.assertIn(partner_period.MEASURE_PREMIUM, reason)
        self.assertIn(partner_period.MEASURE_COUNT, reason)

    def test_an_invented_basis_is_refused_rather_than_coerced(self):
        qualifies, reason = partner_period.test_release(
            self.a, threshold_pct='7.5', measure='WHATEVER')
        self.assertIsNone(qualifies)
        self.assertIn('measurement basis is not set', reason)
        with self.assertRaises(ValueError):
            self.a.ratio_for('WHATEVER')

    def test_no_threshold_means_NO_verdict_either(self):
        qualifies, reason = partner_period.test_release(
            self.a, measure=partner_period.MEASURE_COUNT)
        self.assertIsNone(qualifies)
        self.assertIn('no threshold was given', reason)

    def test_with_BOTH_given_it_answers_and_says_it_is_a_measurement(self):
        qualifies, reason = partner_period.test_release(
            self.a, threshold_pct='7.5',
            measure=partner_period.MEASURE_COUNT)
        self.assertTrue(qualifies)
        self.assertIn('not a release', reason)
        # RECALIBRATED 2026-10-08 (REL-1 built): the sentence used to end
        # "the release act itself is REL-1 and is not built". The act now
        # exists, so it names where it happens instead - still a
        # measurement, still not a release.
        self.assertIn('Renewal holds', reason)
        self.assertIn('core.hold_release', reason)
        self.assertNotIn('not built', reason)

    def test_under_the_threshold_it_says_so_and_names_no_carry_forward(self):
        qualifies, reason = partner_period.test_release(
            self.a, threshold_pct='90',
            measure=partner_period.MEASURE_COUNT)
        self.assertFalse(qualifies)
        self.assertIn('No carry-forward', reason)

    def test_an_empty_quarter_is_UNDECIDABLE_not_a_failure(self):
        empty = partner_period.assess(
            make_partner('Wrote Nothing').id, self.q)
        qualifies, reason = partner_period.test_release(
            empty, threshold_pct='7.5',
            measure=partner_period.MEASURE_COUNT)
        self.assertIsNone(qualifies)
        self.assertIn('not a failed quarter', reason)


class ReleaseAffordanceTests(TestCase):
    """release_block mirrors the withdraw_block / unlink_block shape: a
    sentence when the period cannot be released, None when it can.

    RECALIBRATED 2026-10-08 (REL-1 built). It used to refuse always,
    because no release writer existed. core.hold_release is that writer
    now, so a period with held money that MEETS the test returns None; one
    with nothing held, or that does not meet it, still returns its
    sentence."""

    def setUp(self):
        self.ins = make_insurer('Insurer C General Insurance Ltd')
        self.partner = make_partner('Held Partner')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=APR, source=models.PolicySource.UPLOAD)
        self.q = partner_period.quarter_of(APR)

    def test_with_nothing_held_it_says_there_is_nothing_to_release(self):
        _record(_policy(self.partner, self.ins, 'R1', self.batch,
                        'Renewal'))
        a = partner_period.assess(self.partner.id, self.q)
        self.assertIn('nothing to release',
                      partner_period.release_block(a))

    def _held(self, amount='500.00'):
        record = _record(_policy(self.partner, self.ins, 'R1', self.batch,
                                 'Renewal'))
        batch = _generated_batch(self.partner)
        models.CommissionHold.objects.create(
            record=record, kind=models.HoldKind.RENEWAL_5050,
            status=models.HoldStatus.HELD, held_amount=Decimal(amount),
            hold_pct=Decimal('50.00'), batch=batch)

    def test_with_money_held_and_the_test_unmet_it_says_why(self):
        """RECALIBRATED 2026-10-08, renamed from
        test_with_money_held_it_still_refuses_because_REL_1_is_not_built:
        the refusal is now about the TEST (only a renewal was written, so
        fresh is 0%), not about a missing writer."""
        self._held()
        a = partner_period.assess(self.partner.id, self.q)
        said = partner_period.release_block(
            a, threshold_pct=partner_period.CLIENT_THRESHOLD_PCT,
            measure=partner_period.CLIENT_MEASURE)
        self.assertIn('cannot be released on this period', said)
        self.assertIn('not met', said)
        self.assertNotIn('not built', said)

    def test_with_money_held_and_the_test_met_nothing_blocks_it(self):
        self._held()
        _record(_policy(self.partner, self.ins, 'F1', self.batch, 'Fresh'))
        a = partner_period.assess(self.partner.id, self.q)
        self.assertIsNone(partner_period.release_block(
            a, threshold_pct=partner_period.CLIENT_THRESHOLD_PCT,
            measure=partner_period.CLIENT_MEASURE))

    def test_without_a_basis_it_still_refuses_to_judge(self):
        self._held()
        a = partner_period.assess(self.partner.id, self.q)
        self.assertIn('measurement basis is not set',
                      partner_period.release_block(a))


class TheModuleStaysAboveTheEngineTests(TestCase):
    """GAP-S1j's own constraint: the engine STAYS pure and per-policy, and
    the aggregate lives in a layer above it."""

    def test_it_does_not_reach_engine_py(self):
        assert_no_engine_import(self, partner_period)

    def test_the_scope_and_the_fresh_set_are_IMPORTED_not_retyped(self):
        """FULL-CHAIN PROPAGATION: the product this rule scopes to has one
        home (payout_holds.HOLD_PRODUCT) and the transaction vocabulary has
        one home (normalize). A second spelling of either would drift."""
        self.assertFalse(
            hasattr(partner_period, 'HOLD_PRODUCT'),
            'a second home for the product scope would be a '
            'parallel list waiting to drift')
        self.assertEqual(payout_holds.HOLD_PRODUCT,
                         models.ProductLine.HEALTH)
        self.assertEqual(
            partner_period.FRESH_TRANSACTIONS,
            (normalize.TRANSACTION_FRESH, normalize.TRANSACTION_PORTABILITY))

    def test_the_release_fresh_set_is_WIDER_than_the_hold_predicates(self):
        """Deliberate asymmetry, and it must stay visible. The cycle-level
        hold treats PORTABILITY as NOT defeating the hold (conservative: an
        over-hold is recoverable, an over-pay is not); the release test
        counts it as fresh, because the client answered that it does. Same
        rule, two ends, safe direction at both."""
        self.assertIn(normalize.TRANSACTION_PORTABILITY,
                      partner_period.FRESH_TRANSACTIONS)
        self.assertTrue(partner_period.FRESH_DIFFERS_FROM_HOLD_PREDICATE)


class RoundingMustNotDecideTheVerdictTests(TestCase):
    """Found reviewing the module before shipping it: the verdict compared
    the 2dp READING figure against the threshold, so a partner at 7.4999%
    of total business rounded to 7.50% and PASSED a 7.5% test.

    That is a display rule moving money, and it fails in the direction that
    cannot be undone - payout_holds' own asymmetry is that an over-hold is
    recoverable at release while an over-pay is not. D-06's round-at-END
    says the same: only the shown figure is quantized, never an
    intermediate, and a threshold comparison is an intermediate.
    """

    def setUp(self):
        self.ins = make_insurer('Insurer D General Insurance Ltd')
        self.partner = make_partner('On The Boundary')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=APR, source=models.PolicySource.UPLOAD)
        self.q = partner_period.quarter_of(APR)

    def _assess_with(self, fresh_premium, renewal_premium):
        _record(_policy(self.partner, self.ins, 'F1', self.batch, 'Fresh',
                        premium=fresh_premium))
        _record(_policy(self.partner, self.ins, 'R1', self.batch, 'Renewal',
                        premium=renewal_premium))
        return partner_period.assess(self.partner.id, self.q)

    def test_a_ratio_that_ROUNDS_up_to_the_threshold_still_FAILS(self):
        """7,499.00 fresh of 1,00,000.00 total is 7.499%, which quantizes
        to 7.50% - the exact figure the threshold names. It must fail."""
        a = self._assess_with('7499.00', '92501.00')
        self.assertEqual(a.total_premium, Decimal('100000.00'))
        self.assertEqual(a.ratio_by_premium, Decimal('7.50'),
                         'the READING figure does round to the threshold')
        qualifies, _reason = partner_period.test_release(
            a, threshold_pct='7.5',
            measure=partner_period.MEASURE_PREMIUM)
        self.assertFalse(qualifies,
                         'a display rounding must never release money')

    def test_the_exact_ratio_is_available_unrounded(self):
        a = self._assess_with('7499.00', '92501.00')
        self.assertLess(a.exact_ratio_by_premium, Decimal('7.5'))
        self.assertEqual(
            a.ratio_for(partner_period.MEASURE_PREMIUM, exact=True),
            a.exact_ratio_by_premium)

    def test_exactly_on_the_threshold_PASSES(self):
        """The boundary itself is inclusive - 7.5% of total business
        REACHES 7.5%, and the grid says "must reach"."""
        a = self._assess_with('7500.00', '92500.00')
        qualifies, _reason = partner_period.test_release(
            a, threshold_pct='7.5',
            measure=partner_period.MEASURE_PREMIUM)
        self.assertTrue(qualifies)

    def test_the_SENTENCE_cannot_contradict_its_own_verdict(self):
        """The second half of the same defect, and the one my own test
        pinned the wrong way round at first: the verdict was right and the
        SENTENCE was impossible - "Fresh business is 7.50% of total ...
        under the 7.5% threshold" asserts 7.50 < 7.5. A reader who catches
        that stops believing the rest of the paragraph.

        The figure is now shown at the coarsest precision that agrees with
        the comparison actually made."""
        a = self._assess_with('7499.00', '92501.00')
        _qualifies, reason = partner_period.test_release(
            a, threshold_pct='7.5',
            measure=partner_period.MEASURE_PREMIUM)
        self.assertIn('7.499%', reason)
        self.assertNotIn('7.50%', reason)

    def test_a_clear_result_is_still_shown_at_two_places(self):
        """Precision is added only when it is needed. 25% does not need
        seven decimal places to be believable."""
        a = self._assess_with('25000.00', '75000.00')
        _qualifies, reason = partner_period.test_release(
            a, threshold_pct='7.5',
            measure=partner_period.MEASURE_PREMIUM)
        self.assertIn('25.00%', reason)


class ThePremiumBasisRefusesRatherThanLieTests(TestCase):
    """Two states an adversarial pass found, both reachable, both answered
    wrongly by a single `total_premium <= 0` branch.

    A NEGATIVE net premium is a persisted state, not a hypothesis: the rate
    resolver refuses it as a referral base ("Net premium missing or
    negative - no usable referral base") and the record stays in scope,
    HELD - and this module counts HELD records on purpose. Netting one
    against a good policy shrinks the denominator below the numerator, so
    the fresh SHARE reads over 100% and clears any threshold. That is the
    unrecoverable direction: an unreleased rupee can still be paid, a
    released one cannot be taken back.

    A quarter of ZERO-premium policies is the mirror image: the partner
    wrote business, so "wrote nothing at all" is a lie about them - and the
    COUNT basis measures it perfectly well.
    """

    def setUp(self):
        self.ins = make_insurer('Insurer E General Insurance Ltd')
        self.partner = make_partner('Odd Premiums')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=APR, source=models.PolicySource.UPLOAD)
        self.q = partner_period.quarter_of(APR)

    def _assess(self):
        return partner_period.assess(self.partner.id, self.q)

    def test_a_negative_premium_makes_the_share_exceed_100_percent(self):
        """The arithmetic, stated plainly so the refusal below is visibly
        necessary rather than defensive."""
        _record(_policy(self.partner, self.ins, 'F1', self.batch, 'Fresh',
                        premium='100000.00'))
        _record(_policy(self.partner, self.ins, 'R1', self.batch, 'Renewal',
                        premium='-95000.00'))
        a = self._assess()
        self.assertEqual(a.total_premium, Decimal('5000.00'))
        self.assertEqual(a.fresh_premium, Decimal('100000.00'))
        self.assertEqual(a.negative_premium_count, 1)

    def test_so_the_premium_basis_is_REFUSED_not_reported(self):
        _record(_policy(self.partner, self.ins, 'F1', self.batch, 'Fresh',
                        premium='100000.00'))
        _record(_policy(self.partner, self.ins, 'R1', self.batch, 'Renewal',
                        premium='-95000.00'))
        a = self._assess()
        self.assertIsNone(a.ratio_by_premium)
        self.assertIsNotNone(a.premium_basis_problem)
        qualifies, reason = partner_period.test_release(
            a, threshold_pct='7.5',
            measure=partner_period.MEASURE_PREMIUM)
        self.assertIsNone(qualifies, 'never a PASS on a broken denominator')
        self.assertIn('NEGATIVE net premium', reason)

    def test_the_COUNT_basis_still_works_beside_a_negative_premium(self):
        """Refusing the premium basis must not take the count basis with
        it - they fail for different reasons and only one is broken."""
        _record(_policy(self.partner, self.ins, 'F1', self.batch, 'Fresh',
                        premium='100000.00'))
        _record(_policy(self.partner, self.ins, 'R1', self.batch, 'Renewal',
                        premium='-95000.00'))
        a = self._assess()
        self.assertEqual(a.ratio_by_count, Decimal('50.00'))
        qualifies, _reason = partner_period.test_release(
            a, threshold_pct='7.5', measure=partner_period.MEASURE_COUNT)
        self.assertTrue(qualifies)

    def test_all_zero_premiums_is_NOT_reported_as_an_empty_quarter(self):
        """The lie this replaces: the same object reported 25.00% by count
        over four policies while the premium branch said the partner
        "wrote no HEALTH business at all"."""
        _record(_policy(self.partner, self.ins, 'F1', self.batch, 'Fresh',
                        premium='0.00'))
        for n in range(3):
            _record(_policy(self.partner, self.ins, 'R%d' % n, self.batch,
                            'Renewal', premium='0.00'))
        a = self._assess()
        self.assertFalse(a.is_empty, 'four policies is not an empty quarter')
        self.assertEqual(a.ratio_by_count, Decimal('25.00'))
        _qualifies, reason = partner_period.test_release(
            a, threshold_pct='7.5',
            measure=partner_period.MEASURE_PREMIUM)
        self.assertIn('wrote 4 policies', reason)
        self.assertNotIn('wrote no', reason)

    def test_a_genuinely_empty_quarter_still_says_it_wrote_nothing(self):
        """The other side of the same split: emptiness keeps its own
        sentence, which is the one it was always meant to have."""
        a = self._assess()
        self.assertTrue(a.is_empty)
        self.assertIsNone(a.premium_basis_problem,
                          'an empty quarter has no BASIS problem')
        _qualifies, reason = partner_period.test_release(
            a, threshold_pct='7.5',
            measure=partner_period.MEASURE_PREMIUM)
        self.assertIn('wrote no', reason)


class TheClientsRuleD81Tests(TestCase):
    """D-81 (finance, 2026-10-07): the 50% is released when fresh business
    is 30% of the partner's total, over the quarter OR over the financial
    year so far, whichever comes first; a fresh policy counts only at 5
    lakh sum insured or more (D-77); a Top Up counts (D-78)."""

    AUG, SEP = date(2026, 8, 1), date(2026, 9, 1)

    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.partner = make_partner('Release Partner')
        self.batches = {m: models.IngestionBatch.objects.create(
            cycle_month=m, source=models.PolicySource.UPLOAD)
            for m in (APR, MAY, JUN, JUL, self.AUG, self.SEP)}
        self.n = 0

    def _add(self, month, plan_type, premium, sum_insured='500000.00'):
        self.n += 1
        policy = _policy(self.partner, self.ins, 'D81-%d' % self.n,
                         self.batches[month], plan_type, premium=premium)
        policy.sum_insured = (Decimal(sum_insured)
                              if sum_insured is not None else None)
        policy.save(update_fields=['sum_insured'])
        _record(policy)
        return policy

    def test_the_threshold_and_the_floor_carry_their_provenance(self):
        self.assertEqual(partner_period.CLIENT_THRESHOLD_PCT, Decimal('30'))
        self.assertIn('D-81', partner_period.CLIENT_THRESHOLD_PROVENANCE)
        self.assertIn('whichever', partner_period.CLIENT_THRESHOLD_PROVENANCE)
        self.assertEqual(partner_period.FRESH_SUM_INSURED_FLOOR,
                         Decimal('500000'))
        self.assertIn('D-77', partner_period.FRESH_SUM_INSURED_PROVENANCE)

    def test_the_year_so_far_runs_from_april_through_the_month(self):
        ytd = partner_period.year_to_date(self.AUG)
        self.assertEqual(ytd.months, (APR, MAY, JUN, JUL, self.AUG))
        self.assertEqual(ytd.kind, partner_period.PERIOD_YEAR_TO_DATE)
        self.assertEqual(ytd.label, 'FY2026 to Aug 2026')
        jan = partner_period.year_to_date(date(2027, 1, 1))
        self.assertEqual(jan.months[0], APR)
        self.assertEqual(len(jan.months), 10)
        self.assertEqual(partner_period.year_to_date(APR).months, (APR,))
        with self.assertRaises(ValueError):
            partner_period.year_to_date(None)

    def test_a_fresh_policy_under_5_lakh_is_business_but_not_fresh(self):
        self._add(JUL, 'Renewal', '700000.00')
        self._add(JUL, 'Fresh', '300000.00', sum_insured='499999.99')
        r = partner_period.assess_release(self.partner.id, JUL)
        self.assertEqual(r.quarter.total_count, 2)
        self.assertEqual(r.quarter.fresh_count, 0)
        self.assertEqual(r.quarter.below_floor_count, 1)
        self.assertEqual(r.quarter.below_floor_premium, Decimal('300000.00'))
        self.assertIs(r.qualifies, False)

    def test_exactly_5_lakh_counts_and_an_unknown_sum_insured_does_not(self):
        self._add(JUL, 'Renewal', '700000.00')
        self._add(JUL, 'Fresh', '300000.00', sum_insured='500000.00')
        self._add(JUL, 'Fresh', '100000.00', sum_insured=None)
        r = partner_period.assess_release(self.partner.id, JUL)
        self.assertEqual(r.quarter.fresh_count, 1)
        self.assertEqual(r.quarter.fresh_premium, Decimal('300000.00'))
        self.assertEqual(r.quarter.below_floor_count, 1)

    def test_met_in_the_quarter_it_qualifies_by_the_quarter(self):
        self._add(JUL, 'Renewal', '700000.00')
        self._add(JUL, 'Fresh', '300000.00')            # exactly 30%
        r = partner_period.assess_release(self.partner.id, JUL)
        self.assertIs(r.quarter_met, True)
        self.assertIs(r.qualifies, True)
        self.assertEqual(r.met_by, partner_period.PERIOD_QUARTER)
        self.assertIn('30', r.quarter_reason)

    def test_missed_in_the_quarter_but_met_over_the_year_so_far(self):
        """The second look her answer adds: a weak quarter after a strong
        start to the year still qualifies."""
        self._add(APR, 'Fresh', '600000.00')
        self._add(JUL, 'Renewal', '900000.00')
        self._add(JUL, 'Fresh', '100000.00')             # 10% of the quarter
        r = partner_period.assess_release(self.partner.id, JUL)
        self.assertIs(r.quarter_met, False)
        self.assertIs(r.year_met, True)                  # 7 of 16 lakh
        self.assertIs(r.qualifies, True)
        self.assertEqual(r.met_by, partner_period.PERIOD_YEAR_TO_DATE)
        self.assertNotIn('carry', r.year_reason)

    def test_met_in_neither_it_does_not_qualify_and_says_both(self):
        self._add(APR, 'Renewal', '500000.00')
        self._add(JUL, 'Renewal', '900000.00')
        self._add(JUL, 'Fresh', '100000.00')
        r = partner_period.assess_release(self.partner.id, JUL)
        self.assertIs(r.quarter_met, False)
        self.assertIs(r.year_met, False)
        self.assertIs(r.qualifies, False)
        self.assertEqual(r.met_by, '')
        self.assertIn('Quarter:', r.reason)
        self.assertIn('Year so far:', r.reason)

    def test_a_ratio_just_under_30_does_not_round_its_way_in(self):
        self._add(JUL, 'Renewal', '700001.00')
        self._add(JUL, 'Fresh', '299999.00')             # 29.9999%
        r = partner_period.assess_release(self.partner.id, JUL)
        self.assertIs(r.quarter_met, False)

    def test_a_top_up_and_a_portability_case_both_count(self):
        self._add(JUL, 'Renewal', '700000.00')
        self._add(JUL, 'Top Up', '150000.00')
        self._add(JUL, 'Portability', '150000.00')
        r = partner_period.assess_release(self.partner.id, JUL)
        self.assertEqual(r.quarter.fresh_count, 2)
        self.assertEqual(r.quarter.top_up_count, 1)
        self.assertEqual(r.quarter.portability_count, 1)
        self.assertIs(r.qualifies, True)

    def test_a_partner_with_no_health_business_is_undecidable_not_failed(self):
        r = partner_period.assess_release(self.partner.id, JUL)
        self.assertIsNone(r.quarter_met)
        self.assertIsNone(r.year_met)
        self.assertIsNone(r.qualifies)

    def test_a_later_month_of_the_quarter_does_not_look_past_itself(self):
        """The year so far stops at the month asked about; the quarter is
        its three months whatever month of it is asked."""
        self._add(JUL, 'Renewal', '900000.00')
        self._add(self.SEP, 'Fresh', '900000.00')
        july = partner_period.assess_release(self.partner.id, JUL)
        self.assertEqual(july.year.total_count, 1)       # April..July only
        self.assertEqual(july.quarter.total_count, 2)    # Jul-Sep
        self.assertIs(july.year_met, False)
        self.assertIs(july.quarter_met, True)
