"""REL-1: the Renewal holds read and the ONE release act (core.hold_release).

What is pinned:
  * the page says, per partner, the result the client's rule gives - quarter
    first, then the year so far - and the held money of the period that
    result refers to;
  * a release is Finance or Admin, one partner, with a note; the server
    tests the 30% again and reads the held rows again under a lock, and
    refuses - writing nothing - when the partner does not meet it, when
    nothing is held, or when the page the person confirmed from is stale;
  * what a release writes: every held row of the releasing period RELEASED
    with its evidence, ONE released adjustment line whose gross is the held
    gross and whose GST / TDS / net are derived on it, one audit row - and
    that line is then printed and footed by the partner's next payout;
  * met by the quarter, the quarter's held money goes; met by the year so
    far, the whole year's goes, earlier quarters included (D-83).

Fixtures are SYNTHETIC: invented partners, policies and amounts.
"""
from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from core import (adjustment_lines, adjustments, hold_release, models,
                  partner_period, users)
from core.tests_recon import make_insurer, make_partner
from core.tests_rate_resolver import seed_config

APR = date(2026, 4, 1)
MAY = date(2026, 5, 1)
JUL = date(2026, 7, 1)
AUG = date(2026, 8, 1)
ORG = models.TdsBasis.ORGANISATION


class Book(TestCase):
    """A small synthetic year: batches for Apr / May / Jul / Aug, GST 18%
    and TDS 2% (organisation) / 1% (individual) from April."""

    # A hold is releasable once the payout that withheld it is staged.
    batch_status = models.PayoutBatchStatus.STAGED

    def setUp(self):
        seed_config(month=APR)
        self.ins = make_insurer('Synthetic Health Insurance Ltd')
        self.batches = {m: models.IngestionBatch.objects.create(
            cycle_month=m, source=models.PolicySource.UPLOAD)
            for m in (APR, MAY, JUL, AUG)}
        self.finance = models.User.objects.create_user(
            'rel.finance', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            'rel.ops', password='x', role=models.Role.OPERATIONS)
        self.seq = 0

    def partner(self, name, gst=True, basis=ORG):
        return make_partner(name, gst=gst, tds_basis=basis)

    def policy(self, partner, month, plan_type, premium,
               sum_insured='500000.00', product=None):
        self.seq += 1
        policy = models.Policy.objects.create(
            policy_no='SYN-REL-%03d' % self.seq, partner=partner,
            insurer=self.ins.canonical_name, insurer_ref=self.ins,
            ingestion_batch=self.batches[month],
            product=product or models.ProductLine.HEALTH, segment='',
            plan_type=plan_type, net_premium=Decimal(premium),
            sum_insured=(Decimal(sum_insured) if sum_insured else None),
            issue_date=month, source=models.PolicySource.UPLOAD)
        record = models.CommissionRecord.objects.create(
            policy=policy, status=models.CommissionStatus.CALCULATED,
            rate_used=Decimal('10'), gross_referral=Decimal('1000.00'),
            gst_amount=Decimal('180.00'), final_referral=Decimal('1180.00'),
            tds_pct=Decimal('2'), tds_amount=Decimal('20.00'),
            net_payable=Decimal('1160.00'))
        return policy, record

    def hold(self, partner, month, amount, plan_type='Renewal',
             premium='10000.00'):
        """A renewal policy of `month` with `amount` of its gross held."""
        _policy, record = self.policy(partner, month, plan_type, premium)
        batch, _ = models.PayoutBatch.objects.get_or_create(
            partner=partner, month=month, defaults=dict(
                status=self.batch_status,
                total_gross_referral=Decimal('1000.00'),
                total_gst=Decimal('180.00'), total_tds=Decimal('20.00'),
                total_net_payable=Decimal('1160.00')))
        return models.CommissionHold.objects.create(
            record=record, kind=models.HoldKind.RENEWAL_5050,
            status=models.HoldStatus.HELD, held_amount=Decimal(amount),
            hold_pct=Decimal('50.00'), batch=batch)


class QuarterMeets(Book):
    """Fresh 40,000 of 1,00,000 in Jul-Sep: the quarter meets."""

    def setUp(self):
        super().setUp()
        self.p = self.partner('Northwind Advisory (synthetic)')
        self.h1 = self.hold(self.p, JUL, '612.40', premium='30000.00')
        self.h2 = self.hold(self.p, AUG, '705.12', premium='30000.00')
        self.fresh, _ = self.policy(self.p, AUG, 'Fresh', '40000.00')
        # an April hold: an EARLIER quarter, which a quarter release leaves
        self.h_apr = self.hold(self.p, APR, '300.00', premium='100000.00')

    def test_the_page_row_says_meets_by_the_quarter(self):
        page = hold_release.overview(AUG, self.finance)
        row = [r for r in page['rows'] if r['partner_id'] == self.p.pk][0]
        self.assertEqual(row['result'], hold_release.MEETS_QUARTER)
        self.assertEqual(row['result_label'], 'Meets 30% - quarter')
        self.assertEqual(row['quarter']['share'], '40.00')
        self.assertEqual(row['held'], '1317.52')           # Jul + Aug only
        self.assertEqual(row['held_note'], 'quarter')
        # 1317.52 + 18% GST 237.15 = 1554.67; TDS 2% of 1317.52 = 26.35
        self.assertEqual(row['would_pay'], '1528.32')
        self.assertTrue(row['releasable'])
        self.assertEqual(page['quarter_label'], 'Jul-Sep 2026')
        self.assertEqual(page['year_label'], 'Apr-Aug 2026')
        self.assertTrue(page['can_release'])

    def test_the_strip_counts_what_is_held_and_what_could_go(self):
        strip = hold_release.overview(AUG, self.finance)['strip']
        self.assertEqual(strip['partners_with_held'], 1)
        self.assertEqual(strip['held_total'], '1617.52')    # the whole year
        self.assertEqual(strip['meet_with_held'], 1)
        self.assertEqual(strip['could_release'], '1528.32')

    def test_the_drawer_shows_both_tests_and_only_the_quarters_rows(self):
        d = hold_release.detail(self.p.pk, AUG, self.finance)
        quarter, year = d['tests']
        self.assertTrue(quarter['releases'])
        self.assertFalse(year['releases'])
        self.assertEqual(quarter['total_premium'], '100000.00')
        self.assertEqual(quarter['fresh_premium'], '40000.00')
        self.assertEqual(quarter['share'], '40.00')
        self.assertEqual(quarter['needed'], '30.00')
        self.assertEqual(year['share'], '20.00')            # 40k of 200k
        self.assertEqual(d['held']['count'], 2)
        self.assertEqual(d['held']['total'], '1317.52')
        self.assertEqual([g['label'] for g in d['held']['groups']],
                         ['Jul-Sep 2026'])
        self.assertEqual(d['pays']['gst_amount'], '237.15')
        self.assertEqual(d['pays']['tds_amount'], '26.35')
        self.assertEqual(d['pays']['net'], '1528.32')
        self.assertTrue(d['can_release'])

    def test_operations_sees_everything_and_no_release(self):
        d = hold_release.detail(self.p.pk, AUG, self.ops)
        self.assertFalse(d['can_release'])
        self.assertEqual(d['say'], 'Finance releases held payouts.')
        self.assertEqual(d['pays']['net'], '1528.32')
        self.assertFalse(hold_release.overview(AUG, self.ops)['can_release'])

    def test_a_release_writes_the_rows_one_line_and_one_audit_row(self):
        expect = hold_release.detail(self.p.pk, AUG, self.finance)['expect']
        out = hold_release.release(self.p.pk, AUG, self.finance,
                                   '  Quarter met; approved by the CFO.  ',
                                   expect=expect)
        for h in (self.h1, self.h2):
            h.refresh_from_db()
            self.assertEqual(h.status, models.HoldStatus.RELEASED)
            self.assertEqual(h.released_trigger_id, self.fresh.pk)
            self.assertIsNotNone(h.released_at)
            self.assertIsNone(h.released_batch_id)
            self.assertEqual(h.notes, 'Quarter met; approved by the CFO.')
        self.h_apr.refresh_from_db()
        self.assertEqual(self.h_apr.status, models.HoldStatus.HELD,
                         'an earlier quarter is not released by the quarter')
        entry = models.AdjustmentEntry.objects.get()
        self.assertEqual(self.h1.released_adjustment_id, entry.pk)
        self.assertEqual(entry.kind, models.AdjustmentKind.HOLD_RELEASE)
        self.assertEqual(entry.status, models.AdjustmentStatus.RELEASED)
        self.assertEqual(entry.partner_id, self.p.pk)
        self.assertEqual(entry.cycle_month, AUG)
        self.assertEqual(entry.gross_amount, Decimal('1317.52'))
        self.assertEqual(entry.gst_amount, Decimal('237.15'))
        self.assertEqual(entry.tds_amount, Decimal('26.35'))
        self.assertEqual(entry.net_payable, Decimal('1528.32'))
        self.assertIn('Jul-Sep 2026', entry.reason)
        self.assertIn('approved by the CFO', entry.reason)
        self.assertIsNone(entry.payout_batch_id)
        audit = models.AuditLog.objects.get(action=hold_release.AUDIT_ACTION)
        self.assertEqual(audit.actor_id, self.finance.pk)
        self.assertEqual(audit.after_values['net'], '1528.32')
        self.assertEqual(audit.after_values['period'],
                         partner_period.PERIOD_QUARTER)
        self.assertEqual(audit.after_values['trigger_policy'],
                         self.fresh.policy_no)
        self.assertEqual(sorted(audit.before_values['held_ids']),
                         sorted([self.h1.pk, self.h2.pk]))
        self.assertEqual(out['released']['net'], '1528.32')
        self.assertEqual(out['released']['count'], 2)
        self.assertEqual(len(out['releases']), 1)
        self.assertEqual(out['releases'][0]['note'],
                         'Quarter met; approved by the CFO.')

    def test_the_released_line_is_what_the_next_payout_selects(self):
        """It rides the adjustment route: the partner's next generate picks
        it up as its own line, with these figures."""
        hold_release.release(self.p.pk, AUG, self.finance, 'Quarter met.')
        entry = models.AdjustmentEntry.objects.get()
        self.assertEqual(
            [e.pk for e in adjustment_lines.select_for(self.p.pk, AUG)],
            [entry.pk])
        self.assertEqual(adjustment_lines.advice_line_label(entry),
                         'Adjustment - Renewal hold release')

    def test_releasing_twice_is_refused_and_writes_nothing_more(self):
        hold_release.release(self.p.pk, AUG, self.finance, 'Quarter met.')
        with self.assertRaises(hold_release.ReleaseRefused) as ctx:
            hold_release.release(self.p.pk, AUG, self.finance, 'Again.')
        self.assertIn('already been released', str(ctx.exception))
        self.assertEqual(models.AdjustmentEntry.objects.count(), 1)
        self.assertEqual(models.AuditLog.objects.filter(
            action=hold_release.AUDIT_ACTION).count(), 1)

    def test_a_stale_page_is_refused(self):
        expect = hold_release.detail(self.p.pk, AUG, self.finance)['expect']
        self.hold(self.p, AUG, '99.00', premium='1.00')    # the book moved
        with self.assertRaises(hold_release.ReleaseRefused) as ctx:
            hold_release.release(self.p.pk, AUG, self.finance, 'Quarter met.',
                                 expect=expect)
        self.assertEqual(str(ctx.exception), hold_release.MOVED)
        self.assertEqual(models.AdjustmentEntry.objects.count(), 0)
        self.assertFalse(models.CommissionHold.objects.filter(
            status=models.HoldStatus.RELEASED).exists())

    def test_a_note_is_required_and_capped(self):
        for note in ('', '   ', None):
            with self.assertRaises(hold_release.ReleaseRefused) as ctx:
                hold_release.release(self.p.pk, AUG, self.finance, note)
            self.assertEqual(str(ctx.exception), 'Say why this is released.')
        with self.assertRaises(hold_release.ReleaseRefused):
            hold_release.release(self.p.pk, AUG, self.finance, 'x' * 501)
        self.assertEqual(models.AdjustmentEntry.objects.count(), 0)

    def test_only_finance_and_admin_may_release(self):
        with self.assertRaises(hold_release.NotAllowed):
            hold_release.release(self.p.pk, AUG, self.ops, 'Quarter met.')
        self.assertEqual(models.AdjustmentEntry.objects.count(), 0)
        self.assertEqual(hold_release.RELEASE_ROLES,
                         (models.Role.FINANCE, models.Role.ADMIN))

    def test_no_such_partner_is_a_key_error(self):
        with self.assertRaises(KeyError):
            hold_release.release(987654, AUG, self.finance, 'Quarter met.')

    def test_after_the_release_the_row_reads_released(self):
        hold_release.release(self.p.pk, AUG, self.finance, 'Quarter met.')
        page = hold_release.overview(AUG, self.finance)
        row = [r for r in page['rows'] if r['partner_id'] == self.p.pk][0]
        self.assertEqual(row['result'], hold_release.RELEASED)
        self.assertEqual(row['held'], '0.00')
        self.assertEqual(row['would_pay'], '1528.32')
        self.assertFalse(row['releasable'])
        self.assertEqual(page['strip']['released_this_year'], 1)
        # the April hold is still held, so the partner still holds money
        self.assertEqual(page['strip']['held_total'], '300.00')


class YearMeets(Book):
    """Jul-Sep is all renewals (0%); April's fresh makes the year 40%. The
    whole year's held money releases, the earlier quarter included."""

    def setUp(self):
        super().setUp()
        self.p = self.partner('Harbourline Services (synthetic)')
        self.fresh, _ = self.policy(self.p, APR, 'Fresh', '80000.00',
                                    sum_insured='1000000.00')
        self.h_may = self.hold(self.p, MAY, '1288.30', premium='40000.00')
        self.h_jul = self.hold(self.p, JUL, '1402.18', premium='40000.00')
        self.h_aug = self.hold(self.p, AUG, '997.06', premium='40000.00')

    def test_the_row_says_meets_by_the_year_so_far(self):
        page = hold_release.overview(AUG, self.finance)
        row = [r for r in page['rows'] if r['partner_id'] == self.p.pk][0]
        self.assertEqual(row['result'], hold_release.MEETS_YEAR)
        self.assertEqual(row['quarter']['share'], '0.00')
        self.assertEqual(row['year']['share'], '40.00')     # 80k of 200k
        self.assertEqual(row['held'], '3687.54')
        self.assertEqual(row['held_note'], 'year so far')

    def test_the_drawer_groups_the_earlier_quarter_and_includes_it(self):
        d = hold_release.detail(self.p.pk, AUG, self.finance)
        self.assertFalse(d['tests'][0]['releases'])
        self.assertTrue(d['tests'][1]['releases'])
        self.assertEqual([(g['label'], g['earlier'], g['count'], g['total'])
                          for g in d['held']['groups']],
                         [('Apr-Jun 2026', True, 1, '1288.30'),
                          ('Jul-Sep 2026', False, 2, '2399.24')])
        self.assertEqual(d['held']['period'], 'year so far')

    def test_the_release_takes_the_whole_year(self):
        hold_release.release(self.p.pk, AUG, self.finance, 'Year met.')
        self.assertEqual(models.CommissionHold.objects.filter(
            status=models.HoldStatus.RELEASED).count(), 3)
        entry = models.AdjustmentEntry.objects.get()
        self.assertEqual(entry.gross_amount, Decimal('3687.54'))
        audit = models.AuditLog.objects.get(action=hold_release.AUDIT_ACTION)
        self.assertEqual(audit.after_values['period'],
                         partner_period.PERIOD_YEAR_TO_DATE)
        self.assertEqual(audit.after_values['trigger_policy'],
                         self.fresh.policy_no)


class DoesNotMeet(Book):
    def setUp(self):
        super().setUp()
        self.p = self.partner('Cedar Grove (synthetic)')
        self.hold(self.p, JUL, '1140.20', premium='50000.00')
        self.policy(self.p, MAY, 'Fresh', '10000.00')        # 10% of year
        # a fresh policy UNDER the 5 lakh floor counts for nothing (D-77)
        self.policy(self.p, AUG, 'Fresh', '40000.00', sum_insured='300000.00')

    def test_the_row_and_the_drawer_say_what_is_short(self):
        page = hold_release.overview(AUG, self.finance)
        row = [r for r in page['rows'] if r['partner_id'] == self.p.pk][0]
        self.assertEqual(row['result'], hold_release.DOES_NOT_MEET)
        self.assertIsNone(row['would_pay'])
        self.assertEqual(row['would_pay_note'], 'does not meet')
        self.assertFalse(row['releasable'])
        d = hold_release.detail(self.p.pk, AUG, self.finance)
        self.assertFalse(d['can_release'])
        self.assertIsNone(d['pays'])
        self.assertEqual(d['say'], 'Fresh is 0.00% of the quarter and 10.00% '
                                   'of the year so far - 30% is needed.')
        self.assertEqual(d['tests'][0]['below_floor_count'], 1)
        self.assertEqual(d['tests'][0]['below_floor_premium'], '40000.00')

    def test_a_forged_release_is_refused(self):
        with self.assertRaises(hold_release.ReleaseRefused) as ctx:
            hold_release.release(self.p.pk, AUG, self.finance, 'Please.')
        self.assertIn('does not meet the 30%', str(ctx.exception))
        self.assertIn('Nothing was released', str(ctx.exception))
        self.assertEqual(models.AdjustmentEntry.objects.count(), 0)
        self.assertFalse(models.AuditLog.objects.filter(
            action=hold_release.AUDIT_ACTION).exists())


class AShareNeverArguesWithItsResult(Book):
    """29.996% rounds to "30.00" at two decimals. Beside "Does not meet"
    that is a figure contradicting its own result, so more decimals are
    shown until it does not."""

    def test_just_under_the_threshold_is_not_shown_as_thirty(self):
        p = self.partner('Boundary (synthetic)')
        self.hold(p, AUG, '100.00', premium='70004.00')
        self.policy(p, AUG, 'Fresh', '29996.00')
        d = hold_release.detail(p.pk, AUG, self.finance)
        self.assertEqual(d['result'], hold_release.DOES_NOT_MEET)
        share = d['tests'][0]['share']
        self.assertEqual(share, '29.996')
        self.assertLess(float(share), 30.0)
        self.assertIn('29.996%', d['say'])

    def test_exactly_thirty_meets_and_reads_thirty(self):
        p = self.partner('Exactly (synthetic)')
        self.hold(p, AUG, '100.00', premium='70000.00')
        self.policy(p, AUG, 'Fresh', '30000.00')
        d = hold_release.detail(p.pk, AUG, self.finance)
        self.assertEqual(d['result'], hold_release.MEETS_QUARTER)
        self.assertEqual(d['tests'][0]['share'], '30.00')


class OnlyAStagedPayoutsHoldsRelease(Book):
    """A payout that is generated but not staged can still be generated
    again; releasing its holds would trap it. So the release waits."""

    batch_status = models.PayoutBatchStatus.GENERATED

    def setUp(self):
        super().setUp()
        self.p = self.partner('Unstaged (synthetic)')
        self.h = self.hold(self.p, AUG, '612.40', premium='30000.00')
        self.policy(self.p, AUG, 'Fresh', '40000.00')

    def test_the_screen_says_which_payout_to_stage_and_offers_no_release(self):
        row = [r for r in hold_release.overview(AUG, self.finance)['rows']
               if r['partner_id'] == self.p.pk][0]
        self.assertEqual(row['result'], hold_release.MEETS_QUARTER)
        self.assertFalse(row['releasable'])
        self.assertIsNone(row['would_pay'])
        self.assertEqual(row['would_pay_note'], 'stage its payout first')
        d = hold_release.detail(self.p.pk, AUG, self.finance)
        self.assertFalse(d['can_release'])
        self.assertIn('August 2026 payout', d['say'])
        self.assertIn('has not been staged yet', d['say'])
        strip = hold_release.overview(AUG, self.finance)['strip']
        self.assertEqual(strip['could_release'], '0.00')

    def test_a_forged_release_is_refused_and_writes_nothing(self):
        with self.assertRaises(hold_release.ReleaseRefused) as ctx:
            hold_release.release(self.p.pk, AUG, self.finance, 'Try.')
        self.assertIn('has not been staged yet', str(ctx.exception))
        self.assertIn('Nothing was released', str(ctx.exception))
        self.h.refresh_from_db()
        self.assertEqual(self.h.status, models.HoldStatus.HELD)
        self.assertEqual(models.AdjustmentEntry.objects.count(), 0)

    def test_once_staged_it_releases(self):
        models.PayoutBatch.objects.filter(partner=self.p).update(
            status=models.PayoutBatchStatus.STAGED)
        hold_release.release(self.p.pk, AUG, self.finance, 'Staged now.')
        self.h.refresh_from_db()
        self.assertEqual(self.h.status, models.HoldStatus.RELEASED)


class AReleasedHoldBlocksItsPayoutsReGenerate(Book):
    def test_the_refusal_names_what_pays_the_released_hold(self):
        from core import payout_holds
        p = self.partner('Regenerate (synthetic)')
        h = self.hold(p, AUG, '612.40', premium='30000.00')
        self.policy(p, AUG, 'Fresh', '40000.00')
        hold_release.release(p.pk, AUG, self.finance, 'Quarter met.')
        entry = models.AdjustmentEntry.objects.get()
        with self.assertRaises(ValueError) as ctx:
            payout_holds.apply_holds(h.batch, {}, [h.record_id])
        said = str(ctx.exception)
        self.assertIn('already had its hold RELEASED', said)
        self.assertIn('adjustment line %d' % entry.pk, said)
        self.assertNotIn('None', said)


class OtherShapes(Book):
    def test_a_negative_premium_makes_it_untestable_with_the_reason(self):
        p = self.partner('Meridian (synthetic)')
        self.hold(p, AUG, '912.40', premium='-5000.00')
        self.policy(p, AUG, 'Fresh', '20000.00')
        row = [r for r in hold_release.overview(AUG, self.finance)['rows']
               if r['partner_id'] == p.pk][0]
        self.assertEqual(row['result'], hold_release.CANNOT_TEST)
        self.assertEqual(row['quarter']['note'], 'cannot be tested')
        d = hold_release.detail(p.pk, AUG, self.finance)
        self.assertTrue(d['cannot_test_reason'])
        self.assertTrue(d['say'].startswith('Cannot be tested: '))
        self.assertFalse(d['can_release'])
        with self.assertRaises(hold_release.ReleaseRefused):
            hold_release.release(p.pk, AUG, self.finance, 'Try.')

    def test_meeting_with_nothing_held_has_nothing_to_release(self):
        p = self.partner('Lakeshore (synthetic)')
        self.policy(p, MAY, 'Fresh', '34489.00')
        row = [r for r in hold_release.overview(AUG, self.finance)['rows']
               if r['partner_id'] == p.pk][0]
        self.assertEqual(row['result'], hold_release.MEETS_YEAR)
        self.assertEqual(row['quarter']['note'], 'no health business')
        self.assertEqual(row['held'], '0.00')
        self.assertEqual(row['would_pay_note'], 'nothing to release')
        self.assertFalse(row['releasable'])
        with self.assertRaises(hold_release.ReleaseRefused) as ctx:
            hold_release.release(p.pk, AUG, self.finance, 'Try.')
        self.assertIn('Nothing is held', str(ctx.exception))

    def test_a_partner_with_no_health_business_and_no_hold_is_not_listed(self):
        p = self.partner('Motor Only (synthetic)')
        self.policy(p, AUG, 'Fresh', '9000.00',
                    product=models.ProductLine.MOTOR)
        ids = [r['partner_id']
               for r in hold_release.overview(AUG, self.finance)['rows']]
        self.assertNotIn(p.pk, ids)

    def test_an_empty_month_is_an_empty_page_not_an_error(self):
        page = hold_release.overview(date(2027, 2, 1), self.finance)
        self.assertEqual(page['rows'], [])
        self.assertEqual(page['strip']['partners_with_held'], 0)
        self.assertEqual(page['strip']['held_total'], '0.00')
        self.assertEqual(page['fy_label'], 'FY 2026-27')

    def test_a_partner_without_gst_pays_no_gst_on_the_release(self):
        p = self.partner('Ravi (synthetic)', gst=False,
                         basis=models.TdsBasis.INDIVIDUAL)
        self.hold(p, AUG, '1000.00', premium='10000.00')
        self.policy(p, AUG, 'Fresh', '10000.00')
        d = hold_release.detail(p.pk, AUG, self.finance)
        self.assertFalse(d['pays']['gst_registered'])
        self.assertEqual(d['pays']['gst_amount'], '0.00')
        self.assertEqual(d['pays']['tds_amount'], '10.00')    # 1% individual
        self.assertEqual(d['pays']['net'], '990.00')


class TheEvidenceAHoldMustCarry(Book):
    """The database's own shape rule for a RELEASED hold."""

    def test_released_needs_what_pays_it_the_trigger_and_the_time(self):
        p = self.partner('Shape (synthetic)')
        hold = self.hold(p, AUG, '100.00')
        policy = hold.record.policy
        entry = adjustments.create_hold_release(
            self.finance, p, AUG, Decimal('100.00'),
            'Renewal hold released (synthetic shape check)')
        full = dict(status=models.HoldStatus.RELEASED,
                    released_adjustment=entry, released_trigger=policy,
                    released_at=timezone.now())
        for missing in ('released_adjustment', 'released_trigger',
                        'released_at'):
            fields = dict(full)
            fields[missing] = None
            with self.assertRaises(IntegrityError, msg=missing):
                with transaction.atomic():
                    models.CommissionHold.objects.filter(pk=hold.pk).update(
                        **fields)
        models.CommissionHold.objects.filter(pk=hold.pk).update(**full)
        hold.refresh_from_db()
        self.assertEqual(hold.status, models.HoldStatus.RELEASED)

    def test_a_held_row_may_not_name_an_adjustment(self):
        p = self.partner('Shape Two (synthetic)')
        hold = self.hold(p, AUG, '100.00')
        entry = adjustments.create_hold_release(
            self.finance, p, AUG, Decimal('100.00'),
            'Renewal hold released (synthetic shape check)')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                models.CommissionHold.objects.filter(pk=hold.pk).update(
                    released_adjustment=entry)


class TheRaiseFormNeverOffersIt(Book):
    def test_hold_release_is_not_a_raisable_kind(self):
        self.assertNotIn(models.AdjustmentKind.HOLD_RELEASE,
                         adjustments.RAISABLE_KINDS)
        p = self.partner('Raise (synthetic)')
        with self.assertRaises(adjustments.AdjustmentError):
            adjustments.create_draft(
                self.finance, p.pk, AUG, 'HOLD_RELEASE', '100.00',
                'trying to raise a hold release by hand')
        kinds = adjustments.index(AUG, user=self.finance)['kinds']
        self.assertEqual([k['value'] for k in kinds],
                         ['REWARD', 'CORRECTION', 'OTHER'])


class Endpoints(QuarterMeets):
    def client_for(self, user):
        client = APIClient()
        client.force_authenticate(user)
        return client

    def test_the_page_and_the_drawer_are_readable_by_operations(self):
        client = self.client_for(self.ops)
        page = client.get(reverse('renewal-holds'), {'month': '2026-08'})
        self.assertEqual(page.status_code, 200)
        self.assertEqual(page.data['month'], '2026-08')
        self.assertFalse(page.data['can_release'])
        drawer = client.get(reverse('renewal-hold-detail', args=[self.p.pk]),
                            {'month': '2026-08'})
        self.assertEqual(drawer.status_code, 200)
        self.assertEqual(drawer.data['result'], hold_release.MEETS_QUARTER)
        self.assertEqual(client.get(
            reverse('renewal-hold-detail', args=[987654]),
            {'month': '2026-08'}).status_code, 404)

    def test_operations_cannot_release(self):
        resp = self.client_for(self.ops).post(
            reverse('renewal-hold-release'),
            {'partner_id': self.p.pk, 'month': '2026-08', 'note': 'Try.'},
            format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.AdjustmentEntry.objects.count(), 0)

    def test_finance_releases_and_a_refusal_is_a_400_with_the_sentence(self):
        client = self.client_for(self.finance)
        url = reverse('renewal-hold-release')
        bad = client.post(url, {'partner_id': self.p.pk, 'month': '2026-08',
                                'note': ''}, format='json')
        self.assertEqual(bad.status_code, 400)
        self.assertEqual(bad.data['detail'], 'Say why this is released.')
        ok = client.post(url, {'partner_id': self.p.pk, 'month': '2026-08',
                               'note': 'Quarter met.'}, format='json')
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.data['released']['net'], '1528.32')
        again = client.post(url, {'partner_id': self.p.pk, 'month': '2026-08',
                                  'note': 'Again.'}, format='json')
        self.assertEqual(again.status_code, 400)
        self.assertEqual(client.post(url, {'month': '2026-08', 'note': 'x'},
                                     format='json').status_code, 400)

    def test_the_permission_matrix_names_the_release(self):
        self.assertIn('renewal_hold_release',
                      repr(users.permission_matrix()))
