"""VOLUME-GRIDS-1: the partner's month -> the commitment slab (volume_slabs),
and the resolver reading it as the `commitment_slab` grid dimension.

Synthetic fixtures only. The thresholds used are the ones the slab books
print (Rs 2 / 5 / 10 lakh; 20% health, 20% motor; 30% fresh), set here as
VolumeConfig rows exactly as Finance would set them on the screen.
"""
import ast
import os
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import models, partner_slabs, rate_resolver, volume_slabs
from core.tests_rate_resolver import (make_cell, make_dim, make_version,
                                      seed_config)

NOV = date(2026, 11, 1)
OCT = date(2026, 10, 1)
H = models.ProductLine.HEALTH
M = models.ProductLine.MOTOR
LIFE = models.ProductLine.LIFE
Slab = models.CommitmentSlab
Key = models.VolumeConfigKey
HC = models.ResolveHoldCategory

BOOK_VALUES = {
    Key.SLAB_2L_MIN: '200000', Key.SLAB_5L_MIN: '500000',
    Key.SLAB_10L_MIN: '1000000',
    Key.HEALTH_SHARE_MIN_PCT: '20', Key.MOTOR_SHARE_MIN_PCT: '20',
    Key.POCKET_SHARE_MIN_PCT: '0', Key.FRESH_MIX_MIN_PCT: '30',
}


def set_config(month=OCT, **overrides):
    values = dict(BOOK_VALUES)
    values.update({getattr(Key, k): v for k, v in overrides.items()})
    for key, value in values.items():
        if value is None:
            continue
        volume_slabs.append_config(key, value, month)


def volume_slab(code='VOL_85'):
    slab, _ = models.PartnerSlab.objects.get_or_create(
        code=code, defaults=dict(label='Volume 85', slab_pct=Decimal('85'),
                                 is_volume=True))
    return slab


def plain_slab(code='TYPE_X'):
    slab, _ = models.PartnerSlab.objects.get_or_create(
        code=code, defaults=dict(label='Plain', slab_pct=Decimal('85')))
    return slab


def make_partner(name, slab):
    partner = models.Partner.objects.create(
        name=name, partner_type=models.PartnerType.TYPE_1,
        gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)
    partner_slabs.assign_slab(partner, slab, OCT)
    return partner


def make_batch(month=NOV):
    return models.IngestionBatch.objects.create(
        cycle_month=month, source=models.PolicySource.UPLOAD,
        status=models.IngestionBatchStatus.CONSOLIDATED)


class Month(TestCase):
    """Shared scaffold: one volume partner, one November upload, the book's
    thresholds. `add` writes a policy into the month."""
    def setUp(self):
        set_config()
        self.slab = volume_slab()
        self.partner = make_partner('Volume partner', self.slab)
        self.batch = make_batch()
        self.seq = 0

    def add(self, net, insurer='Acme Health', product=H, plan_type='Fresh',
            partner=None, batch='default', attrs=None, sum_insured='1500000'):
        self.seq += 1
        return models.Policy.objects.create(
            policy_no='VOL-%04d' % self.seq,
            partner=partner or self.partner, product=product,
            insurer=insurer, net_premium=Decimal(net), plan_type=plan_type,
            issue_date=date(2026, 11, 10),
            sum_insured=Decimal(sum_insured) if sum_insured else None,
            ingestion_batch=self.batch if batch == 'default' else batch,
            product_attributes=attrs or {},
            source=models.PolicySource.UPLOAD)

    def balanced_book(self):
        """Enough motor and renewal-free health that every condition is met
        on its own - so a test moves ONE thing."""
        self.add('300000', insurer='Road Motor', product=M)

    def pos(self, partner=None, month=NOV):
        return volume_slabs.position((partner or self.partner).pk, month)

    def line(self, insurer='Acme Health', product=H, **kw):
        return self.pos(**kw).line(product, insurer)


class SlabEarnedTests(Month):
    def test_fresh_premium_with_one_insurer_sets_the_slab(self):
        self.balanced_book()
        for net, want in (('199999.99', Slab.NONE), ('0.01', Slab.L2),
                          ('299999.99', Slab.L2), ('0.01', Slab.L5),
                          ('499999.99', Slab.L5), ('0.01', Slab.L10)):
            self.add(net)
            with self.subTest(net=net):
                line = self.line()
                self.assertEqual(line.earned, want)
                self.assertEqual(line.paid, want)

    def test_each_insurer_is_measured_alone(self):
        """D-97: 'for each insurer'. Rs 1.5 lakh with each of two insurers
        is no commitment with either - not Rs 3 lakh together."""
        self.balanced_book()
        self.add('150000', insurer='Acme Health')
        self.add('150000', insurer='Beta Health')
        self.assertEqual(self.line('Acme Health').earned, Slab.NONE)
        self.assertEqual(self.line('Beta Health').earned, Slab.NONE)
        self.add('60000', insurer='Beta Health')
        self.assertEqual(self.line('Acme Health').earned, Slab.NONE)
        self.assertEqual(self.line('Beta Health').earned, Slab.L2)

    def test_only_fresh_counts(self):
        self.balanced_book()
        self.add('210000')                       # fresh: 2 lakh slab
        self.add('400000', plan_type='Renewal')
        self.add('400000', plan_type='Port')
        self.add('400000', plan_type='Code Change')
        line = self.line()
        self.assertEqual(line.fresh, Decimal('210000'))
        self.assertEqual(line.other, Decimal('1200000'))
        self.assertEqual(line.earned, Slab.L2)

    def test_what_does_not_belong_to_the_month_is_left_out(self):
        self.balanced_book()
        self.add('150000')
        other_partner = make_partner('Someone else', self.slab)
        self.add('900000', partner=other_partner)
        self.add('900000', batch=make_batch(OCT))
        self.add('900000', batch=None)
        cancelled = self.add('900000')
        models.PolicyCancellation.objects.create(
            policy=cancelled, cancelled_on=date(2026, 11, 20),
            source=models.CancellationSource.OTHER)
        line = self.line()
        self.assertEqual(line.fresh, Decimal('150000'))
        self.assertEqual(line.earned, Slab.NONE)

    def test_insurer_spelling_noise_is_one_insurer(self):
        self.balanced_book()
        self.add('120000', insurer='Acme Health')
        self.add('120000', insurer='  ACME   health ')
        self.assertEqual(self.line('acme health').fresh, Decimal('240000'))
        self.assertEqual(self.line('acme health').earned, Slab.L2)

    def test_motor_has_its_own_lines(self):
        self.add('250000', insurer='Road Motor', product=M)
        self.add('250000')                       # health, so the mix holds
        self.assertEqual(self.line('Road Motor', M).earned, Slab.L2)
        self.assertIsNone(self.line('Road Motor', M).mix)


class UnsureTests(Month):
    """A plan type nobody has settled as counting toward a commitment is
    counted both ways; the slab stands only when both land together."""
    def test_unsettled_plan_types_are_unsure(self):
        for plan_type, sub, want in (
                ('Fresh', None, volume_slabs.FRESH),
                ('Renewal', None, volume_slabs.OTHER),
                ('Port', None, volume_slabs.OTHER),
                ('Code Change', None, volume_slabs.OTHER),
                ('Top Up', None, volume_slabs.UNSURE),
                ('Fresh Multi-Year', None, volume_slabs.UNSURE),
                ('Fresh', 'MULTI- YEAR ', volume_slabs.UNSURE),
                ('Super Top Up', None, volume_slabs.UNSURE),
                ('', None, volume_slabs.UNSURE)):
            with self.subTest(plan_type=plan_type, sub=sub):
                self.assertEqual(volume_slabs.classify(plan_type, sub), want)

    def test_a_straddling_unsure_policy_leaves_the_slab_unknown(self):
        self.balanced_book()
        self.add('190000')
        self.add('20000', plan_type='Top Up')
        line = self.line()
        self.assertIsNone(line.earned)
        self.assertIsNone(line.paid)
        self.assertIn('1 policy', line.earned_reason)
        self.assertIn('Rs 2,10,000.00 (Rs 2 lakh)', line.earned_reason)
        self.assertIn('Rs 1,90,000.00 (No commitment)', line.earned_reason)
        self.assertEqual(line.fresh_low, Decimal('190000'))
        self.assertEqual(line.fresh_high, Decimal('210000'))

    def test_an_unsure_policy_that_cannot_move_the_slab_changes_nothing(self):
        self.balanced_book()
        self.add('250000')
        self.add('20000', plan_type='Top Up')
        self.assertEqual(self.line().earned, Slab.L2)
        self.assertEqual(self.line().paid, Slab.L2)

    def test_an_unsure_refund_is_counted_downwards(self):
        self.balanced_book()
        self.add('210000')
        self.add('-20000', plan_type='')
        line = self.line()
        self.assertEqual(line.fresh_low, Decimal('190000'))
        self.assertIsNone(line.earned)


class ConfigTests(Month):
    def test_an_unset_key_leaves_every_slab_unknown(self):
        models.VolumeConfig.objects.filter(key=Key.SLAB_5L_MIN).delete()
        self.balanced_book()
        self.add('250000')
        pos = self.pos()
        self.assertIn('Rs 5 lakh slab floor', pos.config_reason)
        self.assertNotIn('SLAB_5L_MIN', pos.config_reason)
        self.assertEqual(pos.conditions, ())
        self.assertIsNone(self.line().earned)
        self.assertIsNone(self.line().paid)

    def test_a_value_set_for_a_later_month_is_not_in_force(self):
        models.VolumeConfig.objects.all().delete()
        set_config(month=date(2026, 12, 1))
        self.add('250000')
        self.assertTrue(self.pos().config_reason)

    def test_floors_that_do_not_rise_are_refused_at_read(self):
        volume_slabs.append_config(Key.SLAB_5L_MIN, '150000', NOV)
        self.add('250000')
        self.assertIn('must rise', self.pos().config_reason)
        self.assertIsNone(self.line().paid)

    def test_the_latest_value_on_or_before_the_month_wins(self):
        volume_slabs.append_config(Key.SLAB_2L_MIN, '300000', NOV)
        self.balanced_book()
        self.add('250000')
        self.assertEqual(self.line().earned, Slab.NONE)
        self.assertEqual(self.line(month=NOV).earned, Slab.NONE)

    def test_append_config_validates_and_audits(self):
        for key, value in ((Key.SLAB_2L_MIN, '0'), (Key.SLAB_2L_MIN, '-1'),
                           (Key.FRESH_MIX_MIN_PCT, '101'),
                           (Key.FRESH_MIX_MIN_PCT, 'abc'),
                           (Key.FRESH_MIX_MIN_PCT, '1.23456'),
                           ('NOT_A_KEY', '1'), (Key.SLAB_2L_MIN, True)):
            with self.subTest(key=key, value=value):
                with self.assertRaises(ValueError):
                    volume_slabs.append_config(key, value, NOV)
        with self.assertRaises(ValueError):
            volume_slabs.append_config(Key.SLAB_2L_MIN, '1',
                                       date(2026, 11, 2))
        before = models.AuditLog.objects.filter(
            action=volume_slabs.VOLUME_CONFIG_AUDIT_ACTION).count()
        row = volume_slabs.append_config(Key.POCKET_SHARE_MIN_PCT, '10', NOV,
                                         note='as the grid note says')
        audit = models.AuditLog.objects.filter(
            action=volume_slabs.VOLUME_CONFIG_AUDIT_ACTION)
        self.assertEqual(audit.count(), before + 1)
        self.assertEqual(audit.order_by('-id').first().after_values['value'],
                         str(row.value))

    def test_only_finance_and_admin_may_set_a_value(self):
        for role, want in ((models.Role.FINANCE, True),
                           (models.Role.ADMIN, True),
                           (models.Role.OPERATIONS, False),
                           (models.Role.VIEWER, False)):
            user = models.User(username='u-%s' % role, role=role)
            self.assertEqual(volume_slabs.can_edit_volume_config(user), want)


class ConditionTests(Month):
    def test_all_met_reads_the_grid_at_the_slab_earned(self):
        self.balanced_book()
        self.add('250000')
        pos = self.pos()
        self.assertEqual(
            {c.code: c.status for c in pos.conditions},
            {volume_slabs.COND_HEALTH_SHARE: volume_slabs.MET,
             volume_slabs.COND_MOTOR_SHARE: volume_slabs.MET,
             volume_slabs.COND_POCKET_SHARE: volume_slabs.LEFT_OUT,
             volume_slabs.COND_FRESH_MIX: volume_slabs.MET})
        self.assertEqual(self.line().paid, Slab.L2)

    def test_a_missed_book_share_reads_no_commitment(self):
        """D-105: a partner under 20% is paid the No Commitment column."""
        # RECALIBRATED s117 (D-105, Pooja 2026-12-16): was
        # test_a_missed_book_share_holds_it_is_not_guessed_down, which held
        # because nobody had said what a miss pays. She has; the hold for an
        # UNMEASURABLE share is kept below (test_an_unmeasurable_share_...).
        self.add('250000')                        # health
        self.add('50000', insurer='Road Motor', product=M)   # 16.7% motor
        pos = self.pos()
        self.assertEqual(pos.condition(volume_slabs.COND_MOTOR_SHARE).status,
                         volume_slabs.NOT_MET)
        line = self.line()
        self.assertEqual(line.earned, Slab.L2)
        self.assertEqual(line.paid, Slab.NONE)
        self.assertIn('read at No commitment', line.paid_reason)
        self.assertIn('Motor share of the book', line.paid_reason)
        # ... and a line that earned nothing is read there too, with why.
        motor = self.line('Road Motor', M)
        self.assertEqual(motor.paid, Slab.NONE)
        self.assertIn('Motor share of the book', motor.paid_reason)

    def test_a_missed_health_share_takes_the_uplift_from_every_line(self):
        """The share is the partner's, not the line's: a health miss reads
        the MOTOR line at No commitment too."""
        self.add('100000')                                   # 10% health
        self.add('900000', insurer='Road Motor', product=M)  # 90% motor
        self.assertEqual(
            self.pos().condition(volume_slabs.COND_HEALTH_SHARE).status,
            volume_slabs.NOT_MET)
        motor = self.line('Road Motor', M)
        self.assertEqual(motor.earned, Slab.L5)
        self.assertEqual(motor.paid, Slab.NONE)
        self.assertIn('Health share of the book', motor.paid_reason)

    def test_an_unmeasurable_share_still_holds_not_no_commitment(self):
        """Only a MISSED share reads No commitment; a share that cannot be
        measured (Pocket set above 0) still holds the line."""
        volume_slabs.append_config(Key.POCKET_SHARE_MIN_PCT, '10', NOV)
        self.add('250000')
        self.add('50000', insurer='Road Motor', product=M)   # motor missed
        self.assertIsNone(self.line().paid)
        self.assertIn('Pocket', self.line().paid_reason)

    def test_the_share_is_of_the_whole_book_every_product(self):
        self.add('250000')
        self.add('250000', insurer='Road Motor', product=M)
        self.assertEqual(self.line().paid, Slab.L2)
        self.add('900000', insurer='Long Life', product=LIFE)
        pos = self.pos()
        self.assertEqual(pos.total_book, Decimal('1400000'))
        self.assertEqual(pos.condition(volume_slabs.COND_HEALTH_SHARE).status,
                         volume_slabs.NOT_MET)
        self.assertEqual(self.line().paid, Slab.NONE)

    def test_exactly_the_share_asked_is_met(self):
        self.add('200000')
        self.add('200000', insurer='Road Motor', product=M)
        self.add('600000', insurer='Long Life', product=LIFE)
        pos = self.pos()
        self.assertEqual(pos.condition(volume_slabs.COND_HEALTH_SHARE).status,
                         volume_slabs.MET)
        self.assertEqual(self.line().paid, Slab.L2)

    def test_a_pocket_share_cannot_be_measured_so_it_holds(self):
        volume_slabs.append_config(Key.POCKET_SHARE_MIN_PCT, '10', NOV)
        self.balanced_book()
        self.add('250000')
        self.assertEqual(
            self.pos().condition(volume_slabs.COND_POCKET_SHARE).status,
            volume_slabs.UNKNOWN)
        self.assertIsNone(self.line().paid)
        self.assertIn('Pocket', self.line().paid_reason)

    def test_fresh_mix_missed_reads_health_at_no_commitment(self):
        self.add('900000', insurer='Road Motor', product=M)
        self.add('250000')
        self.add('750000', plan_type='Renewal')   # 25% fresh, both readings
        line = self.line()
        self.assertEqual(line.earned, Slab.L2)
        self.assertEqual(line.mix, volume_slabs.NOT_MET)
        self.assertEqual(line.paid, Slab.NONE)
        self.assertIn('No commitment', line.paid_reason)
        # Motor carries no fresh mix: its line is untouched.
        self.assertEqual(self.line('Road Motor', M).paid, Slab.L5)

    def test_fresh_mix_is_the_whole_health_book_not_one_insurer(self):
        """D-105. Whole health book 65% fresh; this insurer alone 25%: the
        book's reading stands, so the insurer keeps its slab."""
        # RECALIBRATED s117 (D-105): was test_fresh_mix_that_reads_two_ways_
        # holds. The mix is now the whole health book only; the hold for a
        # mix that cannot be settled is kept in
        # test_a_book_mix_that_cannot_be_settled_holds.
        self.add('900000', insurer='Road Motor', product=M)
        self.add('250000', insurer='Acme Health')
        self.add('750000', insurer='Acme Health', plan_type='Renewal')
        self.add('1600000', insurer='Beta Health')
        acme = self.line('Acme Health')
        self.assertEqual(acme.earned, Slab.L2)
        self.assertEqual(acme.mix, volume_slabs.MET)
        self.assertEqual(acme.paid, Slab.L2)
        self.assertEqual(self.line('Beta Health').paid, Slab.L10)

    def test_a_book_under_the_mix_reads_every_health_line_at_none(self):
        """The other way round: Beta alone is 100% fresh, but the whole
        health book is 25%, so Beta's uplift goes too."""
        self.add('3000000', insurer='Road Motor', product=M)
        self.add('500000', insurer='Beta Health')
        self.add('1500000', insurer='Acme Health', plan_type='Renewal')
        beta = self.line('Beta Health')
        self.assertEqual(beta.earned, Slab.L5)
        self.assertEqual(beta.mix, volume_slabs.NOT_MET)
        self.assertEqual(beta.paid, Slab.NONE)
        self.assertIn('Health book', beta.paid_reason)

    def test_a_book_mix_that_cannot_be_settled_holds(self):
        """Unsure premium that straddles the 30% on the whole book holds:
        never read at either side."""
        self.add('3000000', insurer='Road Motor', product=M)
        self.add('250000', insurer='Acme Health')
        self.add('150000', insurer='Beta Health', plan_type='Top Up')
        self.add('600000', insurer='Beta Health', plan_type='Renewal')
        acme = self.line('Acme Health')
        self.assertEqual(acme.earned, Slab.L2)
        self.assertEqual(acme.mix, volume_slabs.UNKNOWN)
        self.assertIsNone(acme.paid)
        self.assertIn('cannot be settled', acme.paid_reason)

    def test_no_commitment_earned_is_read_there_whatever_the_mix(self):
        self.add('900000', insurer='Road Motor', product=M)
        self.add('100000', insurer='Acme Health')
        self.add('700000', insurer='Acme Health', plan_type='Renewal')
        self.add('900000', insurer='Beta Health')
        acme = self.line('Acme Health')
        self.assertEqual(acme.mix, volume_slabs.MET)
        self.assertEqual(acme.paid, Slab.NONE)

    def test_exactly_the_fresh_mix_asked_is_met(self):
        self.add('900000', insurer='Road Motor', product=M)
        self.add('300000')
        self.add('700000', plan_type='Renewal')
        self.assertEqual(self.line().mix, volume_slabs.MET)
        self.assertEqual(self.line().paid, Slab.L2)


# ---------------------------------------------------------------------------
# The resolver reads the slab as a grid dimension
# ---------------------------------------------------------------------------

RATES = {Slab.NONE: '29', Slab.L2: '33.4', Slab.L5: '37.7', Slab.L10: '42'}


class ResolverTests(Month):
    def setUp(self):
        super().setUp()
        seed_config(month=OCT)
        make_dim(name='business_type', source_ref='business_type', weight=2)
        self.dim = models.RateDimension.objects.create(
            product=H, name=volume_slabs.DIMENSION,
            match_kind=models.DimensionMatchKind.EXACT,
            source_ref=volume_slabs.DIMENSION,
            token_vocabulary=sorted(Slab.values), specificity_weight=1)
        self.version = make_version(slab=self.slab, month=NOV)
        for slab, rate in RATES.items():
            make_cell(self.version, {'business_type': 'FRESH',
                                     volume_slabs.DIMENSION: str(slab)}, rate)
        make_cell(self.version, {'business_type': 'RENEWAL'}, '12')

    def resolve(self, policy):
        return rate_resolver.resolve_rate(policy)

    def test_a_fresh_policy_is_priced_at_the_slab_its_month_earned(self):
        self.balanced_book()
        first = self.add('150000')
        self.assertEqual(self.resolve(first).rate, Decimal('29'))
        self.add('60000')
        result = self.resolve(first)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('33.4'))
        self.add('800000')
        self.assertEqual(self.resolve(first).rate, Decimal('42'))

    def test_the_record_carries_what_was_measured(self):
        self.balanced_book()
        policy = self.add('250000')
        result = self.resolve(policy)
        text = repr(result.applied_rules)
        for fragment in ('250000.00', 'SLAB_2L', '2026-11-01', 'Acme Health'):
            self.assertIn(fragment, text)

    def test_unset_settings_hold_the_fresh_policy(self):
        models.VolumeConfig.objects.all().delete()
        self.balanced_book()
        policy = self.add('250000')
        result = self.resolve(policy)
        self.assertTrue(result.is_hold, result)
        self.assertIn('Volume slab settings are not set', result.hold_reason)

    def test_a_missed_book_share_prices_at_no_commitment(self):
        # RECALIBRATED s117 (D-105): was
        # test_a_missed_book_share_holds_the_fresh_policy.
        policy = self.add('250000')          # no motor at all
        result = self.resolve(policy)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('29'))
        self.assertIn('Motor share of the book', repr(result.applied_rules))

    def test_a_straddling_month_holds_the_fresh_policy(self):
        self.balanced_book()
        policy = self.add('190000')
        self.add('20000', plan_type='Top Up')
        result = self.resolve(policy)
        self.assertTrue(result.is_hold, result)
        self.assertIn('not settled as fresh', result.hold_reason)

    def test_a_policy_with_no_upload_has_no_month_and_holds(self):
        self.balanced_book()
        policy = self.add('250000', batch=None)
        result = self.resolve(policy)
        self.assertTrue(result.is_hold, result)
        self.assertIn('no upload', result.hold_reason)

    def test_renewal_does_not_move_with_the_slab(self):
        """'Only Fresh commission moves with the slab': the renewal cell
        carries no slab key, so it prices even when the slab is unknown."""
        models.VolumeConfig.objects.all().delete()
        policy = self.add('250000', plan_type='Renewal')
        result = self.resolve(policy)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('12'))

    def test_fresh_mix_missed_prices_at_no_commitment(self):
        self.add('900000', insurer='Road Motor', product=M)
        policy = self.add('250000')
        self.add('750000', plan_type='Renewal')
        result = self.resolve(policy)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('29'))

    def test_a_partner_on_a_plain_slab_never_reads_the_month(self):
        """The dimension is in the product's catalog for every slab. A
        partner on a grid with no slab cells prices exactly as before, and
        the month is not even queried for it."""
        plain = plain_slab()
        other = make_partner('Plain partner', plain)
        version = make_version(slab=plain, month=NOV)
        make_cell(version, {'business_type': 'FRESH'}, '18')
        policy = self.add('250000', partner=other)
        present, token, why, _meta = volume_slabs.slab_for_policy(policy)
        self.assertFalse(present)
        self.assertIn('not on a volume grid', why)
        result = self.resolve(policy)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('18'))

    def test_a_slab_token_outside_the_vocabulary_holds(self):
        self.dim.token_vocabulary = ['SLAB_NONE']
        self.dim.save()
        self.balanced_book()
        policy = self.add('250000')
        result = self.resolve(policy)
        self.assertTrue(result.is_hold, result)


SME = models.ProductLine.SME
TRAVEL = models.ProductLine.TRAVEL


class BaseGridTests(Month):
    """D-105: Life, SME and Travel of a volume partner are paid on the 85%
    grid (TYPE_2) when the volume grid type has no grid of its own."""
    def setUp(self):
        super().setUp()
        seed_config(month=OCT)
        self.base = models.PartnerSlab.objects.create(
            code='TYPE_2', label='SaaS 85', slab_pct=Decimal('85'))
        self.base_sme = make_version(product=SME, slab=self.base, month=OCT)
        make_cell(self.base_sme, {}, '20')

    def resolve(self, policy):
        return rate_resolver.resolve_rate(policy)

    def test_sme_with_no_volume_grid_is_read_on_the_85_grid(self):
        policy = self.add('50000', insurer='Shop Cover', product=SME)
        result = self.resolve(policy)
        self.assertFalse(result.is_hold, result)
        self.assertEqual(result.rate, Decimal('20'))
        self.assertEqual(result.applied_rules['grid_from']['slab'], 'TYPE_2')
        self.assertEqual(result.applied_rules['version']['id'],
                         self.base_sme.pk)
        self.assertEqual(result.applied_rules['slab'], 'VOL_85')

    def test_travel_and_life_fall_back_too(self):
        for product, rate in ((TRAVEL, '30'), (LIFE, '40')):
            make_cell(make_version(product=product, slab=self.base,
                                   month=OCT), {}, rate)
            policy = self.add('10000', insurer='Any', product=product)
            result = self.resolve(policy)
            self.assertFalse(result.is_hold, result)
            self.assertEqual(result.rate, Decimal(rate))

    def test_a_volume_grid_of_its_own_wins(self):
        make_cell(make_version(product=SME, slab=self.slab, month=NOV),
                  {}, '25')
        policy = self.add('50000', insurer='Shop Cover', product=SME)
        result = self.resolve(policy)
        self.assertEqual(result.rate, Decimal('25'))
        self.assertNotIn('grid_from', result.applied_rules)

    def test_health_and_motor_never_fall_back(self):
        for product in (H, M):
            make_cell(make_version(product=product, slab=self.base,
                                   month=OCT), {}, '18')
            policy = self.add('250000', insurer='Any', product=product)
            result = self.resolve(policy)
            self.assertTrue(result.is_hold, result)
            self.assertEqual(result.hold_category, HC.VERSION)
            self.assertNotIn('grid_from', result.applied_rules)

    def test_a_base_paying_another_share_holds(self):
        self.base.slab_pct = Decimal('70')
        self.base.save()
        result = self.resolve(self.add('50000', product=SME))
        self.assertTrue(result.is_hold, result)
        self.assertIn('must be the same share', result.hold_reason)

    def test_a_missing_or_deactivated_or_volume_base_holds(self):
        policy = self.add('50000', product=SME)
        self.base.is_active = False
        self.base.save()
        self.assertIn('deactivated', self.resolve(policy).hold_reason)
        self.base.is_active = True
        self.base.is_volume = True
        self.base.save()
        self.assertIn('itself a volume', self.resolve(policy).hold_reason)
        models.RateGridCell.objects.all().delete()
        models.RateGridVersion.objects.all().delete()
        self.base.delete()
        self.assertIn('does not exist', self.resolve(policy).hold_reason)

    def test_a_base_with_no_grid_for_the_product_holds_naming_it(self):
        result = self.resolve(self.add('10000', product=TRAVEL))
        self.assertTrue(result.is_hold, result)
        self.assertIn('base grid type TYPE_2 has no ACTIVE TRAVEL',
                      result.hold_reason)

    def test_a_plain_partner_never_borrows(self):
        """The fallback belongs to the volume grid type only: a plain
        slab with no SME grid holds as before."""
        other = make_partner('Plain partner', plain_slab())
        result = self.resolve(self.add('50000', product=SME, partner=other))
        self.assertTrue(result.is_hold, result)
        self.assertNotIn('grid_from', result.applied_rules)
        self.assertNotIn('base grid', result.hold_reason)

    def test_the_declared_base_is_the_85_book(self):
        from core import grid_slab_specs
        self.assertEqual(grid_slab_specs.BASE_SLAB_CODES,
                         {grid_slab_specs.VOLUME_SLAB['code']: 'TYPE_2'})


class ScreenReadTests(Month):
    def test_month_view_lists_volume_partners_with_lines_and_conditions(self):
        self.balanced_book()
        self.add('250000')
        plain = make_partner('Plain partner', plain_slab())
        self.add('250000', partner=plain)
        view = volume_slabs.month_view(NOV)
        self.assertEqual([p['partner_name'] for p in view['partners']],
                         ['Volume partner'])
        row = view['partners'][0]
        self.assertTrue(row['on_volume_grid'])
        self.assertEqual(row['lines_held'], 0)
        health = [ln for ln in row['lines'] if ln['product'] == H][0]
        self.assertEqual(health['paid'], 'SLAB_2L')
        self.assertEqual(health['fresh'], '250000.00')
        self.assertEqual(len(row['conditions']), 4)
        self.assertEqual(view['config_reason'], '')
        everyone = volume_slabs.month_view(NOV, volume_only=False)
        self.assertEqual(len(everyone['partners']), 2)
        self.assertFalse(everyone['partners'][1]['on_volume_grid'])

    def test_month_view_says_when_settings_are_missing(self):
        models.VolumeConfig.objects.all().delete()
        self.add('250000')
        view = volume_slabs.month_view(NOV)
        self.assertIn('not set', view['config_reason'])
        self.assertEqual(view['partners'][0]['lines_held'], 1)
        self.assertTrue(all(s['value'] is None for s in view['settings']))


class BoundaryTests(TestCase):
    def test_volume_slabs_never_imports_the_engine(self):
        path = os.path.join(os.path.dirname(__file__), 'volume_slabs.py')
        tree = ast.parse(open(path, encoding='ascii').read())
        names = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom):
                names.update(alias.name for alias in node.names)
                names.add(node.module or '')
            elif isinstance(node, ast.Import):
                names.update(alias.name for alias in node.names)
        self.assertNotIn('engine', names)
        self.assertNotIn('core.engine', names)
        self.assertNotIn('rate_resolver', names)

    def test_rupees_in_a_sentence_use_lakh_grouping(self):
        for value, want in (('0', 'Rs 0.00'), ('999.5', 'Rs 999.50'),
                            ('1000', 'Rs 1,000.00'),
                            ('210000', 'Rs 2,10,000.00'),
                            ('12345678.9', 'Rs 1,23,45,678.90'),
                            ('-20000', '-Rs 20,000.00')):
            self.assertEqual(volume_slabs._rs(Decimal(value)), want)

    def test_every_setting_has_a_plain_name(self):
        self.assertEqual(set(volume_slabs.KEY_NAMES), set(Key.values))

    def test_slab_tokens_are_the_single_source(self):
        self.assertEqual([str(s) for s in volume_slabs.SLAB_ORDER],
                         list(Slab.values))
        self.assertEqual([str(t) for t, _k in volume_slabs.SLAB_FLOORS],
                         list(Slab.values)[1:])
