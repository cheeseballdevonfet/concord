"""D2 single-resolver behavior tests (GAP-S2h). Spec:
docs/RATE_GRID_MODEL_DESIGN.md sections 3-6 + the section-7 corrections.

Proves the STRUCTURAL guarantee: resolve_rate() returns exactly one
cell/rule outcome or a categorized HOLD - never a guessed, defaulted or
coerced rate. Also proves the resolver computes NO money and leaves the
engine untouched (it is a read-only consumer of engine.resolve_config).

ALL FIXTURES ARE SYNTHETIC: tokens like ROW_X / CAT_A / SLAB_A and rates
like 5/7/12 are made up. No real referral rate is loaded anywhere this
sprint (finance-gated bless/load sprint, seam (a))."""
import json
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import models, rate_resolver

MONTH = date(2026, 6, 1)
PRIOR = date(2026, 5, 1)
CYCLE = date(2026, 6, 15)

H = models.ProductLine.HEALTH
L = models.ProductLine.LIFE
S = models.ProductLine.SME
T = models.ProductLine.TRAVEL
HC = models.ResolveHoldCategory


def seed_config(month=MONTH):
    for key, qual, val in (
            (models.ConfigKey.GST_PCT, '', '18'),
            (models.ConfigKey.TDS_PCT, models.TdsBasis.ORGANISATION, '2'),
            (models.ConfigKey.TDS_PCT, models.TdsBasis.INDIVIDUAL, '1')):
        models.CalcConfig.objects.create(
            key=key, qualifier=qual, value=Decimal(val),
            effective_month=month)


def make_slab(code='SLAB_A'):
    slab, _ = models.PartnerSlab.objects.get_or_create(
        code=code, defaults=dict(label='Synthetic %s' % code,
                                 slab_pct=Decimal('85')))
    return slab


def make_version(product=H, slab=None, month=MONTH,
                 status=models.GridVersionStatus.ACTIVE):
    return models.RateGridVersion.objects.create(
        product=product, partner_slab=slab or make_slab(),
        effective_month=month, status=status,
        source_ref='synthetic-fixture')


def make_dim(product=H, name='business_type',
             kind=models.DimensionMatchKind.EXACT, source_ref='plan_type',
             weight=1, group_weight=None, required=False):
    return models.RateDimension.objects.create(
        product=product, name=name, match_kind=kind, source_ref=source_ref,
        specificity_weight=weight, group_specificity_weight=group_weight,
        is_required=required)


def make_cell(version, key, rate, basis=models.RateBasis.NET):
    return models.RateGridCell.objects.create(
        version=version, key=key, rate=Decimal(rate), basis=basis)


def make_table(product=H, name='rows', source_field='insurer',
               month=MONTH, entries=()):
    table = models.MembershipTable.objects.create(
        product=product, name=name, source_field=source_field,
        effective_month=month)
    for source_key, member_value, *attrs in entries:
        models.MembershipEntry.objects.create(
            table=table, source_key=source_key, member_value=member_value,
            match_attrs=attrs[0] if attrs else {})
    return table


def make_scheme(product=H, dimension_name='sa_band',
                source_field='sum_insured', month=MONTH, intervals=()):
    scheme = models.BandScheme.objects.create(
        product=product, dimension_name=dimension_name,
        source_field=source_field, effective_month=month)
    for label, lower, lower_inc, upper, upper_inc in intervals:
        models.BandInterval.objects.create(
            scheme=scheme, label=label,
            lower=Decimal(lower) if lower is not None else None,
            lower_inclusive=lower_inc,
            upper=Decimal(upper) if upper is not None else None,
            upper_inclusive=upper_inc)
    return scheme


def make_rule(product=S, code='RULE_X', priority=10, condition=None,
              required=None, outcome=models.RateRuleOutcome.FORCE_HOLD,
              value=None, month=MONTH, reason='synthetic rule'):
    return models.RateRule.objects.create(
        product=product, code=code, priority=priority,
        condition=condition or {}, required_inputs=required or [],
        outcome_type=outcome,
        outcome_value=Decimal(value) if value is not None else None,
        is_terminal=outcome in models.TERMINAL_RULE_OUTCOMES,
        reason=reason, effective_month=month)


def make_partner(name='Synthetic partner', slab=None,
                 tds=models.TdsBasis.ORGANISATION):
    return models.Partner.objects.create(
        name=name, partner_type=models.PartnerType.TYPE_1,
        gst_registered=True, tds_basis=tds, partner_slab=slab)


def make_policy(partner, product=H, insurer='INS_X', policy_no=None,
                net='10000.00', plan_type='FRESH', sum_insured=None,
                issue_date=CYCLE, attrs=None, od_amount=None,
                gst_amount=None, segment=''):
    make_policy.seq = getattr(make_policy, 'seq', 0) + 1
    return models.Policy.objects.create(
        policy_no=policy_no or ('SYN-%04d' % make_policy.seq),
        partner=partner, product=product, insurer=insurer,
        segment=segment,
        net_premium=Decimal(net) if net is not None else None,
        sum_insured=Decimal(sum_insured) if sum_insured else None,
        od_amount=Decimal(od_amount) if od_amount else None,
        gst_amount=Decimal(gst_amount) if gst_amount else None,
        plan_type=plan_type, issue_date=issue_date,
        product_attributes=attrs or {},
        source=models.PolicySource.UPLOAD)


class ResolverCase(TestCase):
    """Shared happy-path scaffold: one slab, one active HEALTH version,
    one EXACT dimension (business_type from plan_type), full config."""
    def setUp(self):
        # Config effective from PRIOR so May-dated as_of probes resolve
        # config too (the resolver checks CONFIG before the grid).
        seed_config(month=PRIOR)
        self.slab = make_slab()
        self.partner = make_partner(slab=self.slab)
        self.version = make_version(slab=self.slab)
        make_dim(name='business_type', weight=2)

    def resolve(self, policy, **kwargs):
        result = rate_resolver.resolve_rate(policy, **kwargs)
        if result.is_hold:
            self.assertIn(result.hold_category, HC.values,
                          'hold category must be a taxonomy member')
            self.assertTrue(result.hold_reason,
                            'every HOLD carries a specific reason')
        return result

    def assertHold(self, result, category, fragment=''):
        self.assertTrue(result.is_hold,
                        'expected HOLD, got %s' % (result,))
        self.assertEqual(result.hold_category, category)
        if fragment:
            self.assertIn(fragment, result.hold_reason)


# ---------------------------------------------------------------------------
# STEP 0/1 - platform, pre-flight, version selection (taxonomy VERSION /
# BASE / PLATFORM)
# ---------------------------------------------------------------------------

class VersionSelectionTests(ResolverCase):
    def test_no_slab_holds_SLAB_not_version(self):
        """AUD-2ND-004 sub-defect (b), s107 follow-on 54. This asserted
        VERSION, which reads as "the rate book has no version for this
        month" and sends the reader to the grid loader. The actual problem
        is that the PARTNER has no slab, so there is no book to look in
        yet - a different owner and a different fix. Flipped by design; the
        record predicted this exact test would move."""
        partner = make_partner(name='No-slab partner', slab=None)
        result = self.resolve(make_policy(partner))
        self.assertHold(result, HC.SLAB, 'no partner slab')
        self.assertNotEqual(result.hold_category, HC.VERSION)

    def test_no_cycle_date_holds_version(self):
        policy = make_policy(self.partner, issue_date=None)
        result = self.resolve(policy)
        self.assertHold(result, HC.VERSION, 'issue/start date')

    def test_no_active_version_holds(self):
        self.version.status = models.GridVersionStatus.ARCHIVED
        self.version.save()
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.VERSION, 'No ACTIVE')

    def test_draft_version_never_resolved_against(self):
        self.version.status = models.GridVersionStatus.DRAFT
        self.version.save()
        make_cell(self.version, {}, '7')
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.VERSION)

    def test_another_slabs_grid_is_never_borrowed(self):
        slab_b = make_slab('SLAB_B')
        version_b = make_version(slab=slab_b)
        make_cell(version_b, {}, '7')
        partner_b_less = make_partner(name='Slabless-in-A', slab=slab_b)
        # slab_b HAS a grid; the SLAB_A version has NO cells -> the A
        # partner must not borrow B's cells.
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.MATCH, 'no active cell')
        # And B resolves from its own grid.
        result_b = self.resolve(make_policy(partner_b_less))
        self.assertFalse(result_b.is_hold)
        self.assertEqual(result_b.version.pk, version_b.pk)

    def test_latest_active_on_or_before_as_of_wins(self):
        make_cell(self.version, {}, '7')  # June version
        prior = make_version(slab=self.slab, month=PRIOR)
        make_cell(prior, {}, '5')
        june = self.resolve(make_policy(self.partner))
        self.assertEqual(june.rate, Decimal('7'))
        may = self.resolve(
            make_policy(self.partner, issue_date=date(2026, 5, 20)))
        self.assertEqual(may.rate, Decimal('5'))
        self.assertEqual(may.version.pk, prior.pk)

    def test_future_version_is_ignored(self):
        future = make_version(slab=self.slab, month=date(2026, 7, 1))
        make_cell(future, {}, '9')
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.MATCH)  # June version has no cells


class PlatformAndBaseTests(ResolverCase):
    def test_motor_resolves_with_a_full_grid(self):
        """RECALIBRATED s107 (the motor RELEASE - this very fixture used
        to pin the STEP 0 refusal as 'held even with a full grid'). The
        refusal is deleted under the recorded go: the SAME fixture now
        RESOLVES, which is the release proven at the resolver's own
        level. Per-gap holds are pinned in tests_motor_release."""
        version = make_version(product=models.ProductLine.MOTOR,
                               slab=self.slab)
        make_cell(version, {}, '7')
        policy = make_policy(self.partner,
                             product=models.ProductLine.MOTOR,
                             od_amount='4000')
        result = self.resolve(policy)
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('7'))

    def test_missing_net_premium_holds_base(self):
        # net_premium is NOT NULL at the DB, so an absent premium can
        # only reach the resolver as an unsaved/in-flight instance - the
        # resolver must still refuse it (defence in depth, never a
        # fabricated base).
        policy = models.Policy(
            policy_no='SYN-UNSAVED', partner=self.partner, product=H,
            insurer='INS_X', net_premium=None, plan_type='FRESH',
            issue_date=CYCLE, product_attributes={},
            source=models.PolicySource.UPLOAD)
        result = self.resolve(policy)
        self.assertHold(result, HC.BASE)

    def test_negative_net_premium_holds_base(self):
        result = self.resolve(make_policy(self.partner, net='-1'))
        self.assertHold(result, HC.BASE)


class ConfigGateTests(ResolverCase):
    def test_missing_gst_holds_config(self):
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.GST_PCT).delete()
        make_cell(self.version, {}, '7')
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.CONFIG, 'GST')

    def test_missing_tds_for_basis_holds_config(self):
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.TDS_PCT,
            qualifier=models.TdsBasis.ORGANISATION).delete()
        make_cell(self.version, {}, '7')
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.CONFIG, 'TDS')

    def test_negative_config_holds_guard(self):
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.GST_PCT).delete()
        models.CalcConfig.objects.create(
            key=models.ConfigKey.GST_PCT, qualifier='',
            value=Decimal('0'), effective_month=MONTH)
        # A 0%% GST is legal config; force a negative TDS instead (the
        # DB check blocks negatives at the source, so inject via a
        # pre-resolved config object - defence-in-depth is code, not
        # data-reachable).
        config = rate_resolver.engine.ResolvedConfig(
            gst_pct=Decimal('18'),
            tds_pct={models.TdsBasis.ORGANISATION: Decimal('-2'),
                     models.TdsBasis.INDIVIDUAL: Decimal('1')},
            renewal_hold_pct=None)
        make_cell(self.version, {}, '7')
        result = self.resolve(make_policy(self.partner), config=config)
        self.assertHold(result, HC.GUARD, 'Negative')


# ---------------------------------------------------------------------------
# STEP 5 - dimensions, cells, specificity (taxonomy DIMENSION / BAND /
# MEMBERSHIP / MATCH) + the 0%-vs-missing fact
# ---------------------------------------------------------------------------

class ExactDimensionTests(ResolverCase):
    def test_exact_token_resolves(self):
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        result = self.resolve(make_policy(self.partner))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('11.5'))
        self.assertEqual(result.cell.key, {'business_type': 'FRESH'})

    def test_required_blank_dimension_holds_never_defaults(self):
        models.RateDimension.objects.filter(name='business_type').update(
            is_required=True)
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        make_cell(self.version, {}, '2')  # a wildcard exists - irrelevant
        result = self.resolve(make_policy(self.partner, plan_type=''))
        self.assertHold(result, HC.DIMENSION, 'business_type')

    def test_unknown_token_with_no_cell_holds_match(self):
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        result = self.resolve(
            make_policy(self.partner, plan_type='TOP_UP'))
        self.assertHold(result, HC.MATCH, 'no active cell')

    def test_wildcard_cell_ignores_non_keyed_fields(self):
        # The design section-1 complaint: an exact segment match FALSELY
        # holds a Travel policy carrying segment='International'. The
        # dimensional model must NOT reproduce that: an omitted dimension
        # is ANY.
        travel = make_version(product=T, slab=self.slab)
        make_cell(travel, {}, '13.5')
        policy = make_policy(self.partner, product=T,
                             segment='International')
        result = self.resolve(policy)
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('13.5'))


class ZeroVersusMissingTests(ResolverCase):
    def test_explicit_zero_cell_resolves_to_real_zero(self):
        # Session-21 fact: 0%% must stay distinguishable from MISSING.
        make_cell(self.version, {'business_type': 'PORTABILITY'}, '0')
        result = self.resolve(
            make_policy(self.partner, plan_type='PORTABILITY'))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('0'))

    def test_missing_cell_holds_never_a_zero(self):
        make_cell(self.version, {'business_type': 'PORTABILITY'}, '0')
        result = self.resolve(
            make_policy(self.partner, plan_type='RENEWAL'))
        self.assertHold(result, HC.MATCH)
        self.assertIsNone(result.rate)


class BandDimensionTests(ResolverCase):
    SA_INTERVALS = (('SA_GTE_10L', '1000000', True, None, False),
                    ('SA_LT_10L', '0', True, '1000000', False))

    def setUp(self):
        super().setUp()
        make_dim(name='sa_band', kind=models.DimensionMatchKind.BAND,
                 source_ref='', weight=1)
        make_scheme(intervals=self.SA_INTERVALS)

    def test_band_binning_selects_the_right_cell(self):
        make_cell(self.version, {'sa_band': 'SA_GTE_10L'}, '19.5')
        make_cell(self.version, {'sa_band': 'SA_LT_10L'}, '16.5')
        big = self.resolve(make_policy(self.partner,
                                       sum_insured='1500000'))
        self.assertEqual(big.rate, Decimal('19.5'))
        small = self.resolve(make_policy(self.partner,
                                         sum_insured='500000'))
        self.assertEqual(small.rate, Decimal('16.5'))

    def test_boundary_side_is_data_exactly_10l(self):
        # The 10L side is pinned by INTERVAL DATA (C1: >= falls in the
        # upper band here), not by code.
        make_cell(self.version, {'sa_band': 'SA_GTE_10L'}, '19.5')
        make_cell(self.version, {'sa_band': 'SA_LT_10L'}, '16.5')
        result = self.resolve(make_policy(self.partner,
                                          sum_insured='1000000'))
        self.assertEqual(result.rate, Decimal('19.5'))

    def test_null_sa_with_banded_cells_holds_band(self):
        make_cell(self.version, {'sa_band': 'SA_GTE_10L'}, '19.5')
        result = self.resolve(make_policy(self.partner, sum_insured=None))
        self.assertHold(result, HC.BAND, 'absent')

    def test_null_sa_with_unbanded_cell_resolves(self):
        # Section-7 fix 2: the PA-row analogue carries NO sa_band; a
        # NULL SA must NOT trip a blanket hold.
        make_cell(self.version, {'business_type': 'FRESH'}, '16.5')
        result = self.resolve(make_policy(self.partner, sum_insured=None))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('16.5'))

    def test_value_in_no_interval_holds_band(self):
        # The deliberate gap shape (Life PPT 1-4): in-no-interval is an
        # explicit unknown, never binned to a neighbour.
        life = make_version(product=L, slab=self.slab)
        make_dim(product=L, name='ppt_band',
                 kind=models.DimensionMatchKind.BAND, source_ref='',
                 weight=1)
        make_scheme(product=L, dimension_name='ppt_band',
                    source_field='product_attributes.ppt',
                    intervals=(('PPT_0', '0', True, '0', True),
                               ('PPT_5_9', '5', True, '10', False)))
        make_cell(life, {'ppt_band': 'PPT_5_9'}, '31.5')
        make_cell(life, {'ppt_band': 'PPT_0'}, '0')
        result = self.resolve(
            make_policy(self.partner, product=L, attrs={'ppt': 3}))
        self.assertHold(result, HC.BAND, 'NO ppt_band interval')
        # And the blessed-zero PPT_0 cell resolves to a REAL 0.
        zero = self.resolve(
            make_policy(self.partner, product=L, attrs={'ppt': 0}))
        self.assertEqual(zero.rate, Decimal('0'))

    def test_overlapping_intervals_hold_band(self):
        make_scheme(dimension_name='age_band',
                    source_field='product_attributes.age',
                    intervals=(('AGE_A', '40', True, '60', True),
                               ('AGE_B', '50', True, None, False)))
        make_dim(name='age_band', kind=models.DimensionMatchKind.BAND,
                 source_ref='', weight=1)
        make_cell(self.version, {'age_band': 'AGE_A'}, '10')
        result = self.resolve(
            make_policy(self.partner, attrs={'age': 55}))
        self.assertHold(result, HC.BAND, 'OVERLAPPING')


class HealthPaSegmentInputTests(ResolverCase):
    """PA-1 / D-60. Two things the resolver gained: a TOTAL derived input
    `health_pa_segment`, and membership conditions that are read through
    _raw_input - so a condition may name a Policy FIELD or a derived
    token, not only a product_attributes key."""

    def setUp(self):
        super().setUp()
        make_dim(name='rate_row', kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=3)

    def test_the_input_is_total_a_bool_for_every_policy(self):
        from core import rate_resolver
        # 'health -PA' is her own spelling (2026-09-03 answer 5.2) - a
        # space before the hyphen only - and normalize_name keeps hyphen
        # spacing, so every variant is a listed key or it is nothing.
        for segment, want in (('', False), ('Health', False),
                              ('Health-PA', True), ('Health - PA', True),
                              ('health -PA', True), ('Health- PA', True),
                              ('HEALTH-PA', True), ('  health-pa  ', True),
                              ('Health-Travel', False), ('SME', False),
                              ('Health PA', False), ('PA', False)):
            present, value = rate_resolver._raw_input(
                make_policy(self.partner, segment=segment),
                'health_pa_segment')
            self.assertTrue(present, segment)
            self.assertIs(value, want, segment)

    def test_a_condition_on_a_policy_field_now_decides(self):
        """Before: _membership_lookup read product_attributes only, so a
        condition keyed on `segment` was permanently missing - permanently
        undecidable - and the policy HELD. Now it is read like every other
        input. Pinned RED by fix_proof: revert the lookup and this holds."""
        make_table(entries=(('INS_X', 'ROW_A'),
                            ('INS_X', 'ROW_SPECIAL', {'segment': 'Special'})))
        make_cell(self.version, {'rate_row': 'ROW_A'}, '9')
        make_cell(self.version, {'rate_row': 'ROW_SPECIAL'}, '13')
        special = self.resolve(make_policy(self.partner, segment='Special'))
        self.assertEqual(special.rate, Decimal('13'))
        plain = self.resolve(make_policy(self.partner, segment='Ordinary'))
        self.assertEqual(plain.rate, Decimal('9'))

    def test_a_blank_field_condition_is_still_undecidable(self):
        """Nothing here changed what 'absent' means: a condition on a
        field the policy does not carry is still undecidable, still a
        HOLD - only the READING path widened."""
        make_table(entries=(('INS_X', 'ROW_A'),
                            ('INS_X', 'ROW_SPECIAL', {'segment': 'Special'})))
        make_cell(self.version, {'rate_row': 'ROW_A'}, '9')
        make_cell(self.version, {'rate_row': 'ROW_SPECIAL'}, '13')
        result = self.resolve(make_policy(self.partner, segment=''))
        self.assertHold(result, HC.MEMBERSHIP, 'UNDECIDABLE')

    def test_the_pa_condition_beside_a_generic_entry_never_holds_a_blank(self):
        """THE LINE THAT PROTECTS THE 55. The PA refinement is keyed on the
        TOTAL boolean, so a policy whose segment was never captured finds
        it decidably False and takes the generic row - it is NOT the
        undecidable case above."""
        make_table(entries=(('INS_X', 'ROW_A'),
                            ('INS_X', 'ROW_PA', {'health_pa_segment': True})))
        make_cell(self.version, {'rate_row': 'ROW_A'}, '9')
        make_cell(self.version, {'rate_row': 'ROW_PA'}, '12')
        blank = self.resolve(make_policy(self.partner, segment=''))
        self.assertEqual(blank.rate, Decimal('9'))
        pa = self.resolve(make_policy(self.partner, segment='Health-PA'))
        self.assertEqual(pa.rate, Decimal('12'))

    def test_product_attribute_conditions_read_exactly_as_before(self):
        make_table(entries=(('INS_X', 'ROW_A'),
                            ('INS_X', 'ROW_B',
                             {'type_of_policy': 'Personal Accident'})))
        make_cell(self.version, {'rate_row': 'ROW_A'}, '9')
        make_cell(self.version, {'rate_row': 'ROW_B'}, '15')
        hit = self.resolve(make_policy(
            self.partner, attrs={'type_of_policy': 'personal  ACCIDENT'}))
        self.assertEqual(hit.rate, Decimal('15'))
        miss = self.resolve(make_policy(
            self.partner, attrs={'type_of_policy': 'Family'}))
        self.assertEqual(miss.rate, Decimal('9'))
        absent = self.resolve(make_policy(self.partner))
        self.assertHold(absent, HC.MEMBERSHIP, 'UNDECIDABLE')


class MembershipDimensionTests(ResolverCase):
    def setUp(self):
        super().setUp()
        make_dim(name='rate_row', kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=3)

    def test_cluster_two_insurers_share_one_row_cell(self):
        make_table(entries=(('INS_X', 'ROW_CLUSTER'),
                            ('INS_Y', 'ROW_CLUSTER')))
        make_cell(self.version, {'rate_row': 'ROW_CLUSTER'}, '9.75')
        for insurer in ('INS_X', 'INS_Y'):
            result = self.resolve(
                make_policy(self.partner, insurer=insurer))
            self.assertEqual(result.rate, Decimal('9.75'))

    def test_no_entry_holds_membership_no_silent_default(self):
        make_table(entries=(('INS_X', 'ROW_CLUSTER'),))
        make_cell(self.version, {'rate_row': 'ROW_CLUSTER'}, '9.75')
        result = self.resolve(
            make_policy(self.partner, insurer='INS_UNKNOWN'))
        self.assertHold(result, HC.MEMBERSHIP, 'no membership entry')

    def test_ambiguous_membership_holds(self):
        # RECALIBRATED s99. This used to pair a GENERIC entry with a
        # CONDITIONED one and call the pair ambiguous. That is now a
        # specificity WIN (the conditioned entry is a narrower statement,
        # not a rival claim - see _membership_lookup), so the genuine
        # contradiction this test is for is two entries at the SAME
        # specificity disagreeing. Tightened, not relaxed: the old shape
        # is separately pinned as resolving, below.
        table = make_table(entries=(('INS_X', 'ROW_A'),))
        models.MembershipEntry.objects.create(
            table=table, source_key='INS_X',
            match_attrs={'via': 'other'}, member_value='ROW_B')
        models.MembershipEntry.objects.create(
            table=table, source_key='INS_X',
            match_attrs={'alt': 'x'}, member_value='ROW_C')
        # Both conditioned entries match, at equal specificity -> tie.
        make_cell(self.version, {'rate_row': 'ROW_A'}, '9')
        result = self.resolve(make_policy(
            self.partner, attrs={'via': 'other', 'alt': 'x'}))
        self.assertHold(result, HC.MEMBERSHIP, 'AMBIGUOUS')

    def test_composite_attrs_select_the_variant(self):
        # The HDFC 5-variant shape: one insurer, composite sub-keys.
        make_table(entries=(
            ('INS_H', 'VAR_PREF', {'variant': 'PREF'}),
            ('INS_H', 'VAR_STD', {'variant': 'STD'})))
        make_cell(self.version, {'rate_row': 'VAR_PREF'}, '26.5')
        make_cell(self.version, {'rate_row': 'VAR_STD'}, '18')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', attrs={'variant': 'PREF'}))
        self.assertEqual(result.rate, Decimal('26.5'))

    def test_missing_composite_attr_holds_undecidable(self):
        # The variant triplet absent -> which variant is UNDECIDABLE;
        # never fall through to a sibling variant.
        make_table(entries=(
            ('INS_H', 'VAR_PREF', {'variant': 'PREF'}),
            ('INS_H', 'VAR_STD', {'variant': 'STD'})))
        make_cell(self.version, {'rate_row': 'VAR_PREF'}, '26.5')
        make_cell(self.version, {'rate_row': 'VAR_STD'}, '18')
        result = self.resolve(
            make_policy(self.partner, insurer='INS_H'))
        self.assertHold(result, HC.MEMBERSHIP, 'UNDECIDABLE')

    def test_membership_is_versioned_per_month(self):
        # Session-21 fact: category/row maps are PER-MONTH data.
        make_table(month=PRIOR, entries=(('INS_X', 'ROW_OLD'),))
        make_table(month=MONTH, entries=(('INS_X', 'ROW_NEW'),))
        prior_version = make_version(slab=self.slab, month=PRIOR)
        make_cell(prior_version, {'rate_row': 'ROW_OLD'}, '5.25')
        make_cell(self.version, {'rate_row': 'ROW_NEW'}, '6.75')
        june = self.resolve(make_policy(self.partner))
        self.assertEqual(june.rate, Decimal('6.75'))
        may = self.resolve(
            make_policy(self.partner, issue_date=date(2026, 5, 20)))
        self.assertEqual(may.rate, Decimal('5.25'))

    def test_membership_is_per_product(self):
        # Session-21 fact: the same insurer maps differently per product
        # (Chola: Motor Cat B / SME Cat A) - tables are product-scoped.
        make_table(product=H, name='rows', entries=(('INS_X', 'ROW_H'),))
        make_table(product=S, name='rows', entries=(('INS_X', 'ROW_S'),))
        make_dim(product=S, name='rate_row',
                 kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=3)
        sme = make_version(product=S, slab=self.slab)
        make_cell(self.version, {'rate_row': 'ROW_H'}, '7')
        make_cell(sme, {'rate_row': 'ROW_S'}, '3')
        health = self.resolve(make_policy(self.partner))
        self.assertEqual(health.rate, Decimal('7'))
        sme_result = self.resolve(make_policy(self.partner, product=S))
        self.assertEqual(sme_result.rate, Decimal('3'))


class ScopeSpecificityTests(ResolverCase):
    """SME/motor-shaped named-insurer-vs-category precedence (design 5c:
    concrete-insurer scope > category scope > ANY)."""
    def setUp(self):
        super().setUp()
        make_dim(name='insurer_scope',
                 kind=models.DimensionMatchKind.SCOPE,
                 source_ref='categories', weight=4, group_weight=2)
        make_table(name='categories',
                   entries=(('INS_X', 'CAT_A'), ('INS_Y', 'CAT_B')))

    def test_named_insurer_cell_beats_category_cell(self):
        make_cell(self.version, {'insurer_scope': 'CAT_A'}, '10')
        make_cell(self.version, {'insurer_scope': 'INS_X'}, '21.75')
        result = self.resolve(make_policy(self.partner, insurer='INS_X'))
        self.assertEqual(result.rate, Decimal('21.75'))

    def test_category_cell_used_when_no_named_cell(self):
        make_cell(self.version, {'insurer_scope': 'CAT_A'}, '10')
        result = self.resolve(make_policy(self.partner, insurer='INS_X'))
        self.assertEqual(result.rate, Decimal('10'))

    def test_unlisted_insurer_reachable_only_via_named_row(self):
        # The Royal-Sundaram shape: in NEITHER category list; its named
        # cell must win and the category cells must not block it.
        make_cell(self.version, {'insurer_scope': 'CAT_A'}, '10')
        make_cell(self.version, {'insurer_scope': 'INS_RS'}, '33.25')
        result = self.resolve(make_policy(self.partner, insurer='INS_RS'))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('33.25'))

    def test_unlisted_insurer_with_only_category_cells_holds(self):
        make_cell(self.version, {'insurer_scope': 'CAT_A'}, '10')
        result = self.resolve(
            make_policy(self.partner, insurer='INS_UNLISTED'))
        self.assertHold(result, HC.MEMBERSHIP)

    def test_foreign_named_cell_does_not_block_wildcard(self):
        # A named row for ANOTHER insurer is definitively unmatched for
        # this policy (group-universe check) - it must not guard-hold a
        # legitimate wildcard match.
        make_cell(self.version, {'insurer_scope': 'INS_GD'}, '44.25')
        make_cell(self.version, {}, '8')
        result = self.resolve(
            make_policy(self.partner, insurer='INS_UNLISTED'))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('8'))

    def test_ambiguous_category_holds_when_category_matters(self):
        # RECALIBRATED s99, same reason as
        # MembershipDimensionTests.test_ambiguous_membership_holds: a
        # conditioned entry now BEATS the generic one, so ambiguity is
        # tested where it is real - two conditioned entries tied at the
        # same specificity.
        table = models.MembershipTable.objects.get(name='categories')
        models.MembershipEntry.objects.create(
            table=table, source_key='INS_X',
            match_attrs={'alt': True}, member_value='CAT_B')
        models.MembershipEntry.objects.create(
            table=table, source_key='INS_X',
            match_attrs={'beta': True}, member_value='CAT_C')
        make_cell(self.version, {'insurer_scope': 'CAT_A'}, '10')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'alt': True, 'beta': True}))
        self.assertHold(result, HC.MEMBERSHIP)


class TieAndGuardTests(ResolverCase):
    def test_top_specificity_tie_holds_ambiguous(self):
        make_dim(name='sub_line', weight=2, source_ref='segment')
        make_cell(self.version, {'business_type': 'FRESH'}, '10')
        make_cell(self.version, {'sub_line': 'FIRE'}, '12.75')
        result = self.resolve(
            make_policy(self.partner, segment='FIRE'))
        self.assertHold(result, HC.MATCH, 'tie at top specificity')

    def test_named_cell_guard_blocks_fallthrough(self):
        # Design 5d: a strictly higher-specificity cell needs an extra
        # dimension the policy cannot derive -> HOLD, never the group
        # default.
        make_dim(name='age_band', kind=models.DimensionMatchKind.BAND,
                 source_ref='', weight=4)
        make_scheme(dimension_name='age_band',
                    source_field='product_attributes.age',
                    intervals=(('AGE_LT_60', None, False, '60', False),))
        make_cell(self.version, {'business_type': 'FRESH'}, '10')
        make_cell(self.version,
                  {'business_type': 'FRESH', 'age_band': 'AGE_LT_60'},
                  '6')
        result = self.resolve(make_policy(self.partner))  # age absent
        self.assertHold(result, HC.MATCH, 'named-cell guard')

    def test_lower_potential_blocked_cell_does_not_hold(self):
        # A blocked cell that could NEVER outrank the best full match is
        # safe to ignore (it would lose even if derivable).
        make_dim(name='age_band', kind=models.DimensionMatchKind.BAND,
                 source_ref='', weight=1)
        make_scheme(dimension_name='age_band',
                    source_field='product_attributes.age',
                    intervals=(('AGE_LT_60', None, False, '60', False),))
        make_cell(self.version, {'business_type': 'FRESH'}, '10')
        make_cell(self.version, {'age_band': 'AGE_LT_60'}, '6')
        result = self.resolve(make_policy(self.partner))  # age absent
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('10'))

    def test_all_cells_blocked_holds_with_dimension_category(self):
        make_dim(name='age_band', kind=models.DimensionMatchKind.BAND,
                 source_ref='', weight=1)
        make_scheme(dimension_name='age_band',
                    source_field='product_attributes.age',
                    intervals=(('AGE_LT_60', None, False, '60', False),))
        make_cell(self.version, {'age_band': 'AGE_LT_60'}, '6')
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.BAND, 'underivable')


class DisjunctiveAgeSaMatrixTests(ResolverCase):
    """Section-7 fix 1: the SBI/NI/United third row is
    'AGE>60 AND/OR SA<10L' - a DISJUNCTION. The model expresses it as an
    ENUMERATED conjunctive sub-matrix: every (age_band x sa_band)
    combination carries exactly one cell, so nothing double-matches and
    nothing falls in a gap."""
    RATE_BY_COMBO = {
        ('AGE_LT_45', 'SA_GTE_10L'): '19.5',
        ('AGE_45_59', 'SA_GTE_10L'): '17.25',
        ('AGE_GTE_60', 'SA_GTE_10L'): '8.75',   # age>60 leg
        ('AGE_LT_45', 'SA_LT_10L'): '8.75',     # SA<10L leg
        ('AGE_45_59', 'SA_LT_10L'): '8.75',     # SA<10L leg
        ('AGE_GTE_60', 'SA_LT_10L'): '8.75',    # both legs
    }

    def setUp(self):
        super().setUp()
        make_dim(name='rate_row',
                 kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=4)
        make_dim(name='age_band', kind=models.DimensionMatchKind.BAND,
                 source_ref='', weight=1)
        make_dim(name='sa_band', kind=models.DimensionMatchKind.BAND,
                 source_ref='', weight=1)
        make_table(entries=(('INS_SBI', 'ROW_AGE_MATRIX'),))
        make_scheme(dimension_name='age_band',
                    source_field='product_attributes.age',
                    intervals=(('AGE_LT_45', None, False, '45', False),
                               ('AGE_45_59', '45', True, '60', False),
                               ('AGE_GTE_60', '60', True, None, False)))
        make_scheme(dimension_name='sa_band',
                    intervals=(('SA_GTE_10L', '1000000', True, None,
                                False),
                               ('SA_LT_10L', '0', True, '1000000',
                                False)))
        for (age_band, sa_band), rate in self.RATE_BY_COMBO.items():
            make_cell(self.version,
                      {'rate_row': 'ROW_AGE_MATRIX',
                       'age_band': age_band, 'sa_band': sa_band}, rate)

    def test_every_combination_resolves_uniquely(self):
        probes = {(30, '1500000'): '19.5', (50, '1500000'): '17.25',
                  (65, '1500000'): '8.75', (30, '500000'): '8.75',
                  (50, '500000'): '8.75', (65, '500000'): '8.75'}
        for (age, sa), expected in probes.items():
            with self.subTest(age=age, sa=sa):
                result = self.resolve(make_policy(
                    self.partner, insurer='INS_SBI', sum_insured=sa,
                    attrs={'age': age}))
                self.assertFalse(result.is_hold,
                                 'combo must not gap/double-match: %s'
                                 % result.hold_reason)
                self.assertEqual(result.rate, Decimal(expected))

    def test_missing_age_holds_never_guesses_a_leg(self):
        result = self.resolve(make_policy(
            self.partner, insurer='INS_SBI', sum_insured='1500000'))
        self.assertHold(result, HC.BAND)


# ---------------------------------------------------------------------------
# STEP 3/6 - rules and modifiers (taxonomy RULE_GATE / OVERRIDE_INPUT /
# MODIFIER + the precedence ladder)
# ---------------------------------------------------------------------------

class RuleGateTests(ResolverCase):
    def setUp(self):
        super().setUp()
        self.sme = make_version(product=S, slab=self.slab)
        make_dim(product=S, name='sub_line', source_ref='segment',
                 weight=1)
        make_cell(self.sme, {'sub_line': 'FIRE'}, '4.75')

    def sme_policy(self, **kwargs):
        kwargs.setdefault('product', S)
        kwargs.setdefault('segment', 'FIRE')
        return make_policy(self.partner, **kwargs)

    def test_force_hold_gate_fires(self):
        make_rule(code='SME_NET_GE_10L', priority=1,
                  condition={'net_premium': {'gte': 1000000}},
                  reason='manual SIBL routing above threshold')
        result = self.resolve(self.sme_policy(net='1200000'))
        self.assertHold(result, HC.RULE_GATE, 'SME_NET_GE_10L')
        below = self.resolve(self.sme_policy(net='90000'))
        self.assertFalse(below.is_hold)

    def test_gross_leak_guard_holds_when_gross_unknown(self):
        # Section-7 fix 3: with the >=10L basis unconfirmed, a policy
        # with net < 10L but UNKNOWN gross must HOLD, not auto-compute.
        make_rule(code='SME_GROSS_GE_10L', priority=2,
                  condition={'gross_premium': {'gte': 1000000}},
                  required=['gross_premium'],
                  reason='threshold basis unconfirmed - checks gross too')
        unknown_gross = self.resolve(
            self.sme_policy(net='950000', gst_amount=None))
        self.assertHold(unknown_gross, HC.OVERRIDE_INPUT, 'gross_premium')
        over = self.resolve(
            self.sme_policy(net='950000', gst_amount='171000'))
        self.assertHold(over, HC.RULE_GATE, 'SME_GROSS_GE_10L')
        under = self.resolve(
            self.sme_policy(net='90000', gst_amount='16200'))
        self.assertFalse(under.is_hold)

    def test_flag_rules_hold_until_present(self):
        # Section-7 fix 4: decline/terrorism flags absent -> HOLD; false
        # -> grid; true -> NIL with modifiers skipped.
        make_rule(code='SME_DECLINED_NIL', priority=3,
                  condition={'decline_flag': {'eq': True}},
                  required=['decline_flag'],
                  outcome=models.RateRuleOutcome.FORCE_NIL,
                  reason='declined cases pay nil')
        absent = self.resolve(self.sme_policy())
        self.assertHold(absent, HC.OVERRIDE_INPUT, 'decline_flag')
        clean = self.resolve(
            self.sme_policy(attrs={'decline_flag': False}))
        self.assertFalse(clean.is_hold)
        self.assertEqual(clean.rate, Decimal('4.75'))
        declined = self.resolve(
            self.sme_policy(attrs={'decline_flag': True}))
        self.assertFalse(declined.is_hold)
        self.assertEqual(declined.rate, Decimal('0'))
        self.assertEqual(declined.terminal_rule.code, 'SME_DECLINED_NIL')

    def test_force_nil_skips_modifiers(self):
        make_rule(code='SME_TERROR_NIL', priority=1,
                  condition={'terrorism_flag': {'eq': True}},
                  required=['terrorism_flag'],
                  outcome=models.RateRuleOutcome.FORCE_NIL,
                  reason='terrorism pays nil')
        make_rule(code='SME_EMI_MINUS5', priority=9,
                  condition={'emi_flag': {'eq': True}},
                  required=['emi_flag'],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='-5',
                  reason='EMI/discounted -5pp')
        result = self.resolve(self.sme_policy(
            attrs={'terrorism_flag': True, 'emi_flag': True}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('0'))
        roles = [r['role'] for r in result.applied_rules['rules']]
        self.assertNotIn('delta', roles)  # modifiers skipped entirely

    def test_force_rate_replaces_grid_lookup(self):
        make_rule(code='SME_FLAT_OVERRIDE', priority=2,
                  condition={'sub_line_flat': {'eq': True}},
                  required=[],
                  outcome=models.RateRuleOutcome.FORCE_RATE, value='9.25',
                  reason='named flat override')
        result = self.resolve(
            self.sme_policy(attrs={'sub_line_flat': True}))
        self.assertEqual(result.rate, Decimal('9.25'))
        self.assertIsNone(result.cell)  # the grid lookup was skipped

    def test_priority_orders_terminal_rules(self):
        make_rule(code='B_NIL', priority=2,
                  outcome=models.RateRuleOutcome.FORCE_NIL,
                  reason='later nil')
        make_rule(code='A_GATE', priority=1,
                  reason='earlier gate wins')
        result = self.resolve(self.sme_policy())
        self.assertHold(result, HC.RULE_GATE, 'A_GATE')

    def test_tied_terminal_rules_hold_never_arbitrary(self):
        make_rule(code='T1', priority=5,
                  outcome=models.RateRuleOutcome.FORCE_NIL, reason='t1')
        make_rule(code='T2', priority=5,
                  outcome=models.RateRuleOutcome.FORCE_RATE, value='9',
                  reason='t2')
        result = self.resolve(self.sme_policy())
        self.assertHold(result, HC.MATCH, 'tied at priority 5')

    def test_rule_versioning_latest_on_or_before_wins(self):
        make_rule(code='V_RULE', priority=2, month=PRIOR,
                  outcome=models.RateRuleOutcome.FORCE_RATE, value='4.5',
                  reason='old version')
        make_rule(code='V_RULE', priority=2, month=MONTH,
                  outcome=models.RateRuleOutcome.FORCE_RATE, value='6.25',
                  reason='new version')
        prior_sme = make_version(product=S, slab=self.slab, month=PRIOR)
        make_cell(prior_sme, {'sub_line': 'FIRE'}, '4.75')
        june = self.resolve(self.sme_policy())
        self.assertEqual(june.rate, Decimal('6.25'))
        may = self.resolve(
            self.sme_policy(issue_date=date(2026, 5, 20)))
        self.assertEqual(may.rate, Decimal('4.5'))


class ModifierTests(ResolverCase):
    def setUp(self):
        super().setUp()
        make_cell(self.version, {'business_type': 'FRESH'}, '10')

    def test_additive_delta_applies(self):
        make_rule(product=H, code='H_BONUS', priority=5,
                  condition={'bonus_flag': {'eq': True}}, required=[],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='2',
                  reason='synthetic additive')
        result = self.resolve(
            make_policy(self.partner, attrs={'bonus_flag': True}))
        self.assertEqual(result.rate, Decimal('12'))
        self.assertEqual(result.base_rate, Decimal('10'))

    def test_deltas_apply_in_priority_order_additive_then_emi(self):
        make_rule(product=H, code='H_BONUS', priority=5,
                  condition={'bonus_flag': {'eq': True}}, required=[],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='2',
                  reason='additive first')
        make_rule(product=H, code='H_EMI', priority=9,
                  condition={'emi_flag': {'eq': True}}, required=[],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='-5',
                  reason='EMI last')
        result = self.resolve(make_policy(
            self.partner, attrs={'bonus_flag': True, 'emi_flag': True}))
        self.assertEqual(result.rate, Decimal('7'))  # 10 + 2 - 5

    def test_negative_delta_skipped_on_explicit_zero(self):
        # Section-7 fix 5: Portability 0%% + EMI stays 0 - no negative
        # rate, no spurious HOLD.
        make_cell(self.version, {'business_type': 'PORTABILITY'}, '0')
        make_rule(product=H, code='H_EMI', priority=9,
                  condition={'emi_flag': {'eq': True}}, required=[],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='-5',
                  reason='EMI last')
        result = self.resolve(make_policy(
            self.partner, plan_type='PORTABILITY',
            attrs={'emi_flag': True}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('0'))
        roles = [r['role'] for r in result.applied_rules['rules']]
        self.assertIn('delta_skipped_on_zero', roles)

    def test_underflow_holds_clamp_not_blessed(self):
        make_cell(self.version, {'business_type': 'RENEWAL'}, '3')
        make_rule(product=H, code='H_EMI', priority=9,
                  condition={'emi_flag': {'eq': True}}, required=[],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='-5',
                  reason='EMI last')
        result = self.resolve(make_policy(
            self.partner, plan_type='RENEWAL', attrs={'emi_flag': True}))
        self.assertHold(result, HC.MODIFIER, 'underflow')

    def test_undecidable_delta_holds_modifier(self):
        # Taxonomy MODIFIER: EMI flag ABSENT while 'absent == standard'
        # is unconfirmed -> HOLD-until-present.
        make_rule(product=H, code='H_EMI', priority=9,
                  condition={'emi_flag': {'eq': True}},
                  required=['emi_flag'],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='-5',
                  reason='EMI last')
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.MODIFIER, 'emi_flag')

    def test_delta_applies_on_top_of_force_rate(self):
        # Precedence ladder items 3 + 7: a flat terminal override still
        # takes the EMI modifier afterwards.
        make_rule(product=H, code='H_FLAT', priority=2,
                  condition={'flat_flag': {'eq': True}}, required=[],
                  outcome=models.RateRuleOutcome.FORCE_RATE, value='9.75',
                  reason='flat override')
        make_rule(product=H, code='H_EMI', priority=9,
                  condition={'emi_flag': {'eq': True}}, required=[],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='-5',
                  reason='EMI last')
        result = self.resolve(make_policy(
            self.partner, attrs={'flat_flag': True, 'emi_flag': True}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('4.75'))  # 9.75 - 5


class BasisTests(ResolverCase):
    def test_od_basis_without_od_amount_holds(self):
        # Exercises the basis branch directly (synthetic OD cell on a
        # non-motor product; real OD cells are motor, platform-held).
        make_cell(self.version, {'business_type': 'FRESH'}, '10',
                  basis=models.RateBasis.OD)
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.BASIS, 'never falls back to net')

    def test_od_basis_with_od_amount_resolves(self):
        make_cell(self.version, {'business_type': 'FRESH'}, '10',
                  basis=models.RateBasis.OD)
        result = self.resolve(
            make_policy(self.partner, od_amount='4000'))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.basis, models.RateBasis.OD)


# ---------------------------------------------------------------------------
# Life shape + slab independence (session-21 facts) + provenance
# ---------------------------------------------------------------------------

class LifeShapeTests(ResolverCase):
    def setUp(self):
        super().setUp()
        make_dim(product=L, name='business_type', source_ref='plan_type',
                 weight=2, required=True)
        make_dim(product=L, name='ppt_band',
                 kind=models.DimensionMatchKind.BAND, source_ref='',
                 weight=1)
        make_scheme(product=L, dimension_name='ppt_band',
                    source_field='product_attributes.ppt',
                    intervals=(('PPT_5_9', '5', True, '10', False),))
        self.life = make_version(product=L, slab=self.slab)
        make_cell(self.life,
                  {'business_type': 'FRESH', 'ppt_band': 'PPT_5_9'}, '41.5')
        make_cell(self.life, {'business_type': 'RENEWAL'}, '0.85')

    def test_fresh_uses_ppt_vector_renewal_is_flat(self):
        fresh = self.resolve(make_policy(
            self.partner, product=L, attrs={'ppt': 7}))
        self.assertEqual(fresh.rate, Decimal('41.5'))
        # RENEWAL resolves WITHOUT a PPT: the FRESH cells mismatch on
        # business_type (definitively - not blocked), so the flat
        # renewal cell wins cleanly.
        renewal = self.resolve(make_policy(
            self.partner, product=L, plan_type='RENEWAL'))
        self.assertFalse(renewal.is_hold)
        self.assertEqual(renewal.rate, Decimal('0.85'))

    def test_blank_business_type_holds_40x_delta_never_defaults(self):
        # Fresh-vs-renewal is a ~40x rate delta: a blank MUST hold.
        result = self.resolve(make_policy(
            self.partner, product=L, plan_type='', attrs={'ppt': 7}))
        self.assertHold(result, HC.DIMENSION, 'business_type')

    def test_fresh_quarterly_additive_bonus(self):
        make_scheme(product=L, dimension_name='quarterly_premium_band',
                    source_field='product_attributes.quarterly_premium',
                    intervals=(('QP_BAND_1', '0', True, '100000',
                                False),))
        make_rule(product=L, code='L_QP_BONUS', priority=5,
                  condition={'plan_type': 'FRESH',
                             'quarterly_premium_band': 'QP_BAND_1'},
                  required=['quarterly_premium_band'],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='0.5',
                  reason='synthetic quarterly additive')
        with_base = self.resolve(make_policy(
            self.partner, product=L,
            attrs={'ppt': 7, 'quarterly_premium': 50000}))
        self.assertEqual(with_base.rate, Decimal('42'))
        # Aggregate unavailable -> the additive is UNDECIDABLE -> HOLD
        # (design 6.2 / D3-L3), never silently un-bonused.
        missing = self.resolve(make_policy(
            self.partner, product=L, attrs={'ppt': 7}))
        self.assertHold(missing, HC.MODIFIER, 'quarterly_premium_band')

    def test_slab_grids_are_independent_even_when_identical(self):
        # Session-21 fact: Life rates are partner-type-invariant - the
        # model represents that as two IDENTICAL per-slab versions; each
        # slab still reads strictly its own.
        slab_b = make_slab('SLAB_B')
        life_b = make_version(product=L, slab=slab_b)
        make_cell(life_b,
                  {'business_type': 'FRESH', 'ppt_band': 'PPT_5_9'}, '41.5')
        partner_b = make_partner(name='Partner in B', slab=slab_b)
        result_a = self.resolve(make_policy(
            self.partner, product=L, attrs={'ppt': 7}))
        result_b = self.resolve(make_policy(
            partner_b, product=L, attrs={'ppt': 7}))
        self.assertEqual(result_a.rate, result_b.rate)
        self.assertNotEqual(result_a.version.pk, result_b.version.pk)
        self.assertEqual(result_b.version.pk, life_b.pk)


class ProvenanceAndPurityTests(ResolverCase):
    def test_resolved_provenance_is_json_serializable_and_complete(self):
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        result = self.resolve(make_policy(self.partner))
        snapshot = json.dumps(result.applied_rules)  # must not raise
        self.assertIn('"resolver": "D2/rate_resolver/v1"', snapshot)
        applied = result.applied_rules
        self.assertEqual(applied['version']['id'], self.version.pk)
        self.assertEqual(applied['cell']['id'], result.cell.pk)
        # The DB pads to 4dp ('11.5000'): compare as Decimal, not string.
        self.assertEqual(Decimal(applied['final_rate']), Decimal('11.5'))
        self.assertIn('business_type', applied['dimensions'])

    def test_hold_provenance_is_json_serializable(self):
        result = self.resolve(make_policy(self.partner))  # no cells
        self.assertTrue(result.is_hold)
        json.dumps(result.applied_rules)  # must not raise

    def test_resolution_is_deterministic(self):
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        policy = make_policy(self.partner)
        first = self.resolve(policy)
        second = self.resolve(policy)
        self.assertEqual(first.rate, second.rate)
        self.assertEqual(first.cell.pk, second.cell.pk)
        self.assertEqual(first.applied_rules, second.applied_rules)

    def test_resolver_computes_no_money(self):
        # The resolution result carries NO money field - the chain stays
        # in engine.py (seam (a)). Structural, not conventional.
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        result = self.resolve(make_policy(self.partner))
        for field_name in ('gross_referral', 'gst_amount',
                           'final_referral', 'tds_amount', 'net_payable'):
            self.assertFalse(hasattr(result, field_name))

    def test_resolver_never_writes_a_commission_record(self):
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        policy = make_policy(self.partner)
        rate_resolver.resolve_rate(policy)
        self.assertEqual(models.CommissionRecord.objects.count(), 0)
# ---------------------------------------------------------------------------
# Review-driven coverage (session-22 adversarial review): the rule
# auto-pay leak, vocabulary/typing strictness, and the remaining
# taxonomy sub-paths.
# ---------------------------------------------------------------------------

class RuleStrictnessTests(ResolverCase):
    def setUp(self):
        super().setUp()
        self.sme = make_version(product=S, slab=self.slab)
        make_dim(product=S, name='sub_line', source_ref='segment',
                 weight=1)
        make_cell(self.sme, {'sub_line': 'FIRE'}, '4.75')

    def sme_policy(self, **kwargs):
        kwargs.setdefault('product', S)
        kwargs.setdefault('segment', 'FIRE')
        return make_policy(self.partner, **kwargs)

    def test_conditioned_input_is_decisive_even_if_not_required(self):
        # THE auto-pay leak (review finding, 5 independent lenses): a
        # data author omitting required_inputs must not turn a missing
        # decline flag into a silent skip-and-pay.
        make_rule(code='SME_DECL_NIL_NOREQ', priority=3,
                  condition={'decline_flag': {'eq': True}}, required=[],
                  outcome=models.RateRuleOutcome.FORCE_NIL,
                  reason='declined pays nil')
        result = self.resolve(self.sme_policy())
        self.assertHold(result, HC.OVERRIDE_INPUT, 'decline_flag')

    def test_wrong_typed_flag_is_undecidable_not_a_silent_skip(self):
        # 'yes' is not JSON true: surfaced, never a defeated NIL gate.
        make_rule(code='SME_TERROR_NIL', priority=1,
                  condition={'terrorism_flag': {'eq': True}}, required=[],
                  outcome=models.RateRuleOutcome.FORCE_NIL,
                  reason='terrorism pays nil')
        result = self.resolve(
            self.sme_policy(attrs={'terrorism_flag': 'yes'}))
        self.assertHold(result, HC.OVERRIDE_INPUT)

    def test_bare_list_condition_is_corrupt_not_a_silent_skip(self):
        make_rule(code='SME_CORRUPT', priority=1,
                  condition={'segment': ['FIRE', 'MARINE']},
                  reason='corrupt shape')
        result = self.resolve(self.sme_policy())
        self.assertHold(result, HC.OVERRIDE_INPUT, 'bare list')

    def test_tied_deltas_hold_never_arbitrary_order(self):
        # Delta order is payout-relevant (skip-on-zero / underflow):
        # a priority tie must never fall to the code sort.
        make_rule(code='D_A', priority=5, condition={}, required=[],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='2',
                  reason='a')
        make_rule(code='D_B', priority=5, condition={}, required=[],
                  outcome=models.RateRuleOutcome.RATE_DELTA, value='-1',
                  reason='b')
        result = self.resolve(self.sme_policy())
        self.assertHold(result, HC.MODIFIER, 'tied at priority 5')

    def test_ten_lakh_gate_both_legs_together(self):
        # Section-7 fix 3 END-TO-END: the mandated TWO-rule set (net leg
        # + gross leg) loaded together.
        make_rule(code='SME_NET_GE_10L', priority=1,
                  condition={'net_premium': {'gte': 1000000}},
                  reason='manual routing (net leg)')
        make_rule(code='SME_GROSS_GE_10L', priority=2,
                  condition={'gross_premium': {'gte': 1000000}},
                  required=['gross_premium'],
                  reason='manual routing (gross leg)')
        over_net = self.resolve(self.sme_policy(net='1200000',
                                                gst_amount='216000'))
        self.assertHold(over_net, HC.RULE_GATE, 'SME_NET_GE_10L')
        over_gross = self.resolve(self.sme_policy(net='950000',
                                                  gst_amount='171000'))
        self.assertHold(over_gross, HC.RULE_GATE, 'SME_GROSS_GE_10L')
        unknown = self.resolve(self.sme_policy(net='950000'))
        self.assertHold(unknown, HC.OVERRIDE_INPUT, 'gross_premium')
        under = self.resolve(self.sme_policy(net='90000',
                                             gst_amount='16200'))
        self.assertFalse(under.is_hold)

    def test_rule_condition_reads_membership_derived_token(self):
        # Design 2.7: conditions range over derived tokens too.
        make_dim(product=S, name='rate_row',
                 kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=3)
        make_table(product=S, name='rows',
                   entries=(('INS_X', 'ROW_SPECIAL'),))
        make_cell(self.sme, {'rate_row': 'ROW_SPECIAL',
                             'sub_line': 'FIRE'}, '6.5')
        make_rule(code='SME_ROW_GATE', priority=1,
                  condition={'rate_row': 'ROW_SPECIAL'},
                  reason='special row routes to manual')
        result = self.resolve(self.sme_policy(insurer='INS_X'))
        self.assertHold(result, HC.RULE_GATE, 'SME_ROW_GATE')

    def test_band_scheme_authoritative_over_raw_attribute(self):
        # A stale precomputed label in product_attributes must not
        # shadow the versioned BandScheme binning.
        make_scheme(product=S, dimension_name='premium_band',
                    source_field='net_premium',
                    intervals=(('BAND_HIGH', '100000', True, None,
                                False),))
        make_rule(code='SME_BAND_GATE', priority=1,
                  condition={'premium_band': 'BAND_HIGH'},
                  reason='high band routes to manual')
        result = self.resolve(self.sme_policy(
            net='500000', attrs={'premium_band': 'BAND_LOW'}))
        self.assertHold(result, HC.RULE_GATE, 'SME_BAND_GATE')


class VocabularyAndTypingTests(ResolverCase):
    def test_unrecognised_exact_token_never_resolves_broader(self):
        # Taxonomy DIMENSION row: an unrecognised business_type must
        # HOLD, never resolve against a broader catch-all cell.
        models.RateDimension.objects.filter(name='business_type').update(
            is_required=True,
            token_vocabulary=['FRESH', 'PORTABILITY', 'RENEWAL'])
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        make_cell(self.version, {}, '2')  # broader catch-all
        result = self.resolve(
            make_policy(self.partner, plan_type='TOP_UP'))
        self.assertHold(result, HC.DIMENSION, 'vocabulary')

    def test_match_attrs_bool_int_not_conflated(self):
        # JSON 1 is NOT true: a mis-typed source attribute must never
        # silently select a composite variant.
        make_dim(name='rate_row',
                 kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=3)
        make_table(entries=(
            ('INS_H', 'VAR_PREF', {'preferred': True}),
            ('INS_H', 'VAR_STD', {'preferred': False})))
        make_cell(self.version, {'rate_row': 'VAR_PREF'}, '26.5')
        make_cell(self.version, {'rate_row': 'VAR_STD'}, '17.25')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', attrs={'preferred': 1}))
        self.assertHold(result, HC.MEMBERSHIP)

    def test_retired_slab_holds_SLAB_not_version(self):
        """Same correction: a deactivated slab is a SLAB problem. Note the
        cell EXISTS here - the version is fine and the book is there, which
        is exactly why calling it VERSION misdirected."""
        self.slab.is_active = False
        self.slab.save()
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.SLAB, 'deactivated')
        self.assertNotEqual(result.hold_category, HC.VERSION)


class RemainingTaxonomyPathTests(ResolverCase):
    def test_corrupt_cell_unknown_dimension_holds_guard(self):
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5')
        models.RateDimension.objects.filter(name='business_type').update(
            is_active=False)
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.GUARD, 'not in the active')

    def test_od_basis_zero_amount_holds(self):
        # Taxonomy BASIS row: od_amount <= 0, not only NULL.
        make_cell(self.version, {'business_type': 'FRESH'}, '11.5',
                  basis=models.RateBasis.OD)
        result = self.resolve(make_policy(self.partner, od_amount='0'))
        self.assertHold(result, HC.BASIS)

    def test_no_active_membership_table_holds(self):
        make_dim(name='rate_row',
                 kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows_missing', weight=3)
        make_cell(self.version, {'rate_row': 'ROW_X'}, '9.75')
        result = self.resolve(make_policy(self.partner))
        self.assertHold(result, HC.MEMBERSHIP,
                        'no active MembershipTable')

    def test_non_numeric_band_source_holds(self):
        make_dim(name='age_band', kind=models.DimensionMatchKind.BAND,
                 source_ref='', weight=1)
        make_scheme(dimension_name='age_band',
                    source_field='product_attributes.age',
                    intervals=(('AGE_LT_60', None, False, '60', False),))
        make_cell(self.version, {'age_band': 'AGE_LT_60'}, '6.25')
        result = self.resolve(
            make_policy(self.partner, attrs={'age': 'unknown'}))
        self.assertHold(result, HC.BAND, 'not numeric')

    def test_scope_vocabulary_collision_holds(self):
        # An insurer literally named like a group token must never score
        # category cells at concrete weight.
        make_dim(name='insurer_scope',
                 kind=models.DimensionMatchKind.SCOPE,
                 source_ref='categories', weight=4, group_weight=2)
        make_table(name='categories', entries=(('INS_X', 'CAT_A'),))
        make_cell(self.version, {'insurer_scope': 'CAT_A'}, '11.25')
        result = self.resolve(make_policy(self.partner, insurer='CAT_A'))
        self.assertHold(result, HC.MEMBERSHIP, 'collision')

    def test_provenance_names_membership_and_band_versions(self):
        # Design 2.8: the snapshot must say WHICH table/scheme versions
        # fired.
        make_dim(name='rate_row',
                 kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=3)
        table = make_table(entries=(('INS_X', 'ROW_A'),))
        make_dim(name='sa_band', kind=models.DimensionMatchKind.BAND,
                 source_ref='', weight=1)
        scheme = make_scheme(
            intervals=(('SA_ANY', None, False, None, False),))
        make_cell(self.version,
                  {'rate_row': 'ROW_A', 'sa_band': 'SA_ANY'}, '7.75')
        result = self.resolve(
            make_policy(self.partner, sum_insured='500000'))
        self.assertFalse(result.is_hold)
        dims = result.applied_rules['dimensions']
        self.assertEqual(dims['rate_row']['provenance']['table_id'],
                         table.pk)
        self.assertEqual(dims['sa_band']['provenance']['scheme_id'],
                         scheme.pk)


class MembershipSpecificityTests(ResolverCase):
    """s99: a CONDITIONED membership entry outranks a GENERIC one for the
    same source key.

    The client's answer that a Personal Accident policy prices on the
    health grid's PA row was unexpressible before this. `health_rate_row`
    maps every insurer to its row unconditionally, so adding
    'Tata AIG WHEN type_of_policy=Personal Accident -> ROW_PA'
    made BOTH entries match and the lookup called itself ambiguous. The
    alternatives were worse: a FORCE_RATE RateRule cannot see the partner
    slab, and PA is 12% on one slab's book and 15% on the other, so one
    forced rate is wrong for one partner type.

    RECALIBRATED 2026-08-26 (s102, D-37): the fixture token was 'Group
    Personal Accident' when this was written; a GROUP PA policy is SME
    business (Pooja 2026-08-26) and never reaches this table. The token here
    is the INDIVIDUAL PA reading (finance 2026-07-10 C5; Pooja 2026-08-19).
    The mechanism under test - refinement between a generic and a
    conditioned entry - is product-agnostic and unchanged.
    """
    def setUp(self):
        super().setUp()
        make_dim(name='rate_row', kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=3)
        self.table = make_table(entries=(('INS_X', 'ROW_DEFAULT'),))
        make_cell(self.version, {'rate_row': 'ROW_DEFAULT'}, '10')
        make_cell(self.version, {'rate_row': 'ROW_PA'}, '15')

    def _add_pa_entry(self, value='ROW_PA'):
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X',
            match_attrs={'type_of_policy': 'Personal Accident'},
            member_value=value)

    def test_conditioned_entry_beats_generic(self):
        # THE PA CASE ITSELF.
        self._add_pa_entry()
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'type_of_policy': 'Personal Accident'}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('15'))

    def test_generic_still_wins_when_the_condition_is_false(self):
        # Every OTHER policy of that insurer is untouched - this is the
        # half that makes the change safe to ship on live data.
        self._add_pa_entry()
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'type_of_policy': 'Individual'}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('10'))

    def test_generic_wins_when_no_conditioned_entry_exists(self):
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'type_of_policy': 'Individual'}))
        self.assertEqual(result.rate, Decimal('10'))

    def test_more_specific_undecidable_still_blocks(self):
        # FAIL-SAFE PRESERVED: the discriminator is ABSENT, so the PA
        # entry COULD have applied. Falling through to the insurer
        # default would be exactly the silent wrong rate this product
        # exists to prevent.
        self._add_pa_entry()
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X', attrs={}))
        self.assertHold(result, HC.MEMBERSHIP, 'UNDECIDABLE')

    def test_a_non_refining_undecidable_entry_STILL_blocks(self):
        # RECALIBRATED. This first shipped asserting the OPPOSITE - that
        # an entry carrying fewer attributes than the winner "could only
        # ever lose" and so need not block. That reasoning holds only if
        # specificity is a COUNT. It is not: `unrelated` is not a
        # condition the winner also states, so had the attribute been
        # present the two would have been rivals, not a refinement. It is
        # absent - which is exactly the unknown the undecidable guard
        # exists for. Tightened, not relaxed.
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X',
            match_attrs={'unrelated': 'yes'}, member_value='ROW_OTHER')
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X',
            match_attrs={'type_of_policy': 'Personal Accident',
                         'tier': 'A'},
            member_value='ROW_PA')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'type_of_policy': 'Personal Accident',
                   'tier': 'A'}))
        self.assertHold(result, HC.MEMBERSHIP, 'UNDECIDABLE')

    def test_same_specificity_tie_still_holds(self):
        # RECALIBRATED s101 (comment only, assertions untouched): a tie is
        # now a CANDIDATE PAIR, priced only if both readings agree. This
        # one still holds because ROW_RIVAL has NO cell in the fixture -
        # a reading with no cell is not a reading that agrees. Equal-cell
        # rivals pricing is pinned in CandidateSetTests
        # .test_two_rival_plain_entries_now_agree_or_hold.
        # A tie is necessarily between DIFFERENTLY conditioned entries:
        # uniq (table, entry_signature) already makes an identical
        # source_key + match_attrs pair impossible at the database level,
        # which is why this uses two different single-attr conditions.
        self._add_pa_entry()
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X',
            match_attrs={'plan': 'GROUP'}, member_value='ROW_RIVAL')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'type_of_policy': 'Personal Accident',
                   'plan': 'GROUP'}))
        self.assertHold(result, HC.MEMBERSHIP, 'AMBIGUOUS')

    def test_rival_conditions_are_a_TIE_even_at_different_lengths(self):
        # RECALIBRATED s101 (comment only): the rivals are now a candidate
        # pair; this still holds because ROW_DEFAULT (10) and ROW_PA (15)
        # disagree - the count trap below is what the test is about.
        # THE COUNT TRAP, and the reason specificity is not len().
        # `unrelated=yes` and `PA + tier A` are claims about DIFFERENT
        # things - neither is the narrower reading of the other. Ranking
        # by how MANY attributes an entry carries would let the longer,
        # unrelated entry silently outrank a genuinely conflicting one:
        # a wrong rate, priced, with nothing on it to look at. Only a
        # strict REFINEMENT wins; rivals tie, and a tie holds.
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X',
            match_attrs={'unrelated': 'yes'}, member_value='ROW_DEFAULT')
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X',
            match_attrs={'type_of_policy': 'Personal Accident',
                         'tier': 'A'},
            member_value='ROW_PA')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'unrelated': 'yes',
                   'type_of_policy': 'Personal Accident',
                   'tier': 'A'}))
        self.assertHold(result, HC.MEMBERSHIP, 'AMBIGUOUS')

    def test_a_real_refinement_chain_still_ranks(self):
        # The other half: generic -> PA -> PA+tier IS a genuine chain,
        # each link stating everything the link below it states and more.
        # The deepest wins and the two it beats are not consulted.
        self._add_pa_entry(value='ROW_OTHER')
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X',
            match_attrs={'type_of_policy': 'Personal Accident',
                         'tier': 'A'},
            member_value='ROW_PA')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'type_of_policy': 'Personal Accident',
                   'tier': 'A'}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('15'))

    def test_the_condition_reads_the_token_as_the_front_door_does(self):
        # THE CASE TRAP, and it is a MONEY one. The front door reads
        # `Type of Policy` through normalize.normalize_name, so
        # 'GROUP  personal Accident' IS re-pointed onto the health grid.
        # Were the condition here compared verbatim, that same row would
        # then MISS its PA entry, match the insurer's generic one
        # instead, and price on the ordinary health row - a plausible
        # number, no hold, nothing to see. Two layers, one token, one
        # reading of it.
        self._add_pa_entry()
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'type_of_policy': '  personal   Accident '}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('15'))

    def test_a_different_token_is_still_a_different_token(self):
        # Casing and padding are ALL that collapse. 'GPA' is not
        # 'Personal Accident' and must not be read as one - it
        # falls to the generic entry, which is the honest answer until
        # someone adds the spelling.
        self._add_pa_entry()
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X',
            attrs={'type_of_policy': 'GPA'}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('10'))

    def test_a_bool_condition_stays_type_strict(self):
        # The string form of a flag is NOT the flag. Collapsing case
        # must not have opened a door for 'true' to select a variant.
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X',
            match_attrs={'flagged': True}, member_value='ROW_PA')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_X', attrs={'flagged': 'true'}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('10'))


class CandidateSetTests(ResolverCase):
    """s101: a source token that maps to a SET of groups (one entry with
    alternatives - the HDFC shape: one insurer, five rate rows, nothing on
    the policy picking one). The policy is priced ONLY when every candidate
    reading resolves to the same rate and basis; otherwise it HOLDs naming
    each reading. Readings are never ranked against each other."""

    def setUp(self):
        super().setUp()
        make_dim(name='rate_row', kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=4)
        self.table = make_table(entries=(('INS_ONE', 'ROW_ONE'),))
        self.entry = models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_H', member_value='ROW_A',
            alternatives=['ROW_B', 'ROW_C'])

    def _cells(self, rates):
        for row, rate in rates.items():
            if rate is None:
                continue
            for bt, value in rate.items():
                make_cell(self.version,
                          {'rate_row': row, 'business_type': bt}, value)

    def test_every_reading_agreeing_prices_with_no_single_cell(self):
        self._cells({'ROW_A': {'RENEWAL': '2.8', 'FRESH': '17.5'},
                     'ROW_B': {'RENEWAL': '2.8', 'FRESH': '14'},
                     'ROW_C': {'RENEWAL': '2.8', 'FRESH': '10.5'}})
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='RENEWAL'))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('2.8'))
        self.assertIsNone(result.cell, 'no one row is the truth')
        self.assertIsNone(result.applied_rules['cell'])
        agreed = result.applied_rules['membership_candidates']['rate_row']
        self.assertEqual(agreed['source_token'], 'INS_H')
        self.assertEqual(agreed['agreed_rate'], '2.8000')
        self.assertEqual(sorted(agreed['readings']),
                         ['ROW_A', 'ROW_B', 'ROW_C'])
        self.assertEqual(agreed['readings']['ROW_B']['rate'], '2.8000')
        dims = result.applied_rules['dimensions']['rate_row']
        self.assertEqual(dims['candidates'], ['ROW_A', 'ROW_B', 'ROW_C'])

    def test_readings_that_differ_hold_naming_each_reading(self):
        self._cells({'ROW_A': {'RENEWAL': '2.8', 'FRESH': '17.5'},
                     'ROW_B': {'RENEWAL': '2.8', 'FRESH': '14'},
                     'ROW_C': {'RENEWAL': '2.8', 'FRESH': '10.5'}})
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='FRESH'))
        self.assertHold(result, HC.MEMBERSHIP, 'AMBIGUOUS')
        for fragment in ('ROW_A -> 17.5', 'ROW_B -> 14', 'ROW_C -> 10.5',
                         "rate_row='INS_H'"):
            self.assertIn(fragment, result.hold_reason)
        # The readings are provenance on the HOLD too, cells named, so the
        # 500-char hold reason can stay compact.
        readings = result.applied_rules['membership_candidates']['rate_row']
        self.assertIsNone(readings['agreed_rate'])
        self.assertEqual(readings['readings']['ROW_B']['rate'], '14.0000')
        self.assertIn('rate_row=ROW_B', readings['readings']['ROW_B']['signature'])
        self.assertLess(len(result.hold_reason), 500)

    def test_one_reading_holding_holds_the_whole_set(self):
        # ROW_C has no RENEWAL cell: that reading holds, so the set holds -
        # a row with no cell is not a row that agrees.
        self._cells({'ROW_A': {'RENEWAL': '2.8'},
                     'ROW_B': {'RENEWAL': '2.8'},
                     'ROW_C': {'FRESH': '10.5'}})
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='RENEWAL'))
        self.assertHold(result, HC.MEMBERSHIP, 'AMBIGUOUS')
        self.assertIn('ROW_C -> HOLD', result.hold_reason)

    def test_an_any_cell_on_one_row_is_a_real_reading(self):
        # THE HDFC DEDUCTIBLES SHAPE, measured 2026-08-25: four rows say
        # 2.8 on renewal and the fifth is a single ANY cell at 15. The ANY
        # cell IS that row's reading (specificity ranks cells within one
        # reading, never across rows) - so the set disagrees and holds.
        self._cells({'ROW_A': {'RENEWAL': '2.8'},
                     'ROW_B': {'RENEWAL': '2.8'}})
        make_cell(self.version, {'rate_row': 'ROW_C'}, '15')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='RENEWAL'))
        self.assertHold(result, HC.MEMBERSHIP, 'AMBIGUOUS')
        self.assertIn('ROW_C -> 15', result.hold_reason)
        self.assertIn('ROW_A -> 2.8', result.hold_reason)

    def test_a_refinement_narrows_the_set(self):
        # plan_name decides: the conditioned entry refines the generic
        # set entry, so a policy carrying the attribute prices on ONE row
        # even where the set would disagree.
        self._cells({'ROW_A': {'FRESH': '17.5'},
                     'ROW_B': {'FRESH': '14'},
                     'ROW_C': {'FRESH': '10.5'}})
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_H', member_value='ROW_A',
            match_attrs={'plan_name': 'Plan A'})
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='FRESH',
            attrs={'plan_name': 'PLAN A'}))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('17.5'))
        self.assertIsNotNone(result.cell)
        self.assertNotIn('membership_candidates', result.applied_rules)
        other = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='FRESH',
            attrs={'plan_name': 'Plan Z'}))
        self.assertHold(other, HC.MEMBERSHIP, 'AMBIGUOUS')

    def test_a_refinement_to_a_smaller_set_still_needs_agreement(self):
        # A conditioned entry may itself be a set (two rows carry the plan
        # name): it beats the generic five, and then agrees or holds
        # within its own two.
        self._cells({'ROW_A': {'FRESH': '17.5', 'RENEWAL': '2.8'},
                     'ROW_B': {'FRESH': '14', 'RENEWAL': '2.8'},
                     'ROW_C': {'FRESH': '10.5', 'RENEWAL': '2.8'}})
        make_cell(self.version, {'rate_row': 'ROW_D'}, '15')
        self.entry.alternatives = ['ROW_B', 'ROW_C', 'ROW_D']
        self.entry.save()
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_H', member_value='ROW_A',
            alternatives=['ROW_B'], match_attrs={'plan_name': 'Plan AB'})
        renewal = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='RENEWAL',
            attrs={'plan_name': 'Plan AB'}))
        self.assertFalse(renewal.is_hold)
        self.assertEqual(renewal.rate, Decimal('2.8'))
        self.assertEqual(
            sorted(renewal.applied_rules['membership_candidates']
                   ['rate_row']['readings']), ['ROW_A', 'ROW_B'])
        fresh = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='FRESH',
            attrs={'plan_name': 'Plan AB'}))
        self.assertHold(fresh, HC.MEMBERSHIP, 'AMBIGUOUS')
        self.assertNotIn('ROW_D', fresh.hold_reason)
        # A BLANK plan name: the conditioned pair is undecidable, but its
        # values lie INSIDE the five-row set, so it does not add an unseen
        # reading - the policy falls to the full set, where ROW_D's 15
        # disagrees with the 2.8 rows, and it holds naming that.
        blank = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='RENEWAL'))
        self.assertHold(blank, HC.MEMBERSHIP, 'AMBIGUOUS')
        self.assertIn('ROW_D -> 15', blank.hold_reason)

    def test_an_undecidable_entry_outside_the_set_still_blocks(self):
        # An entry needing an ABSENT attribute whose value lies OUTSIDE the
        # set is an unseen reading - it must still block (never priced on
        # the set as if that entry did not exist).
        self._cells({'ROW_A': {'RENEWAL': '2.8'},
                     'ROW_B': {'RENEWAL': '2.8'},
                     'ROW_C': {'RENEWAL': '2.8'}})
        make_cell(self.version, {'rate_row': 'ROW_X',
                                 'business_type': 'RENEWAL'}, '9')
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_H', member_value='ROW_X',
            match_attrs={'tier': 'special'})
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='RENEWAL'))
        self.assertHold(result, HC.MEMBERSHIP, 'UNDECIDABLE')

    def test_an_undecidable_entry_inside_the_set_does_not_block(self):
        self._cells({'ROW_A': {'RENEWAL': '2.8'},
                     'ROW_B': {'RENEWAL': '2.8'},
                     'ROW_C': {'RENEWAL': '2.8'}})
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_H', member_value='ROW_B',
            match_attrs={'plan_name': 'Plan B'})
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='RENEWAL'))
        self.assertFalse(result.is_hold)
        self.assertEqual(result.rate, Decimal('2.8'))

    def test_readings_that_agree_on_rate_but_not_basis_hold(self):
        # s101 review: the rule is "same rate AND basis". Two readings at
        # the same number on different bases are NOT the same money (OD vs
        # NET multiply different premiums) - a rate-only comparison would
        # pay one of them on an arbitrary basis.
        make_cell(self.version, {'rate_row': 'ROW_A',
                                 'business_type': 'RENEWAL'}, '5')
        make_cell(self.version, {'rate_row': 'ROW_B',
                                 'business_type': 'RENEWAL'}, '5',
                  basis=models.RateBasis.OD)
        make_cell(self.version, {'rate_row': 'ROW_C',
                                 'business_type': 'RENEWAL'}, '5')
        result = self.resolve(make_policy(
            self.partner, insurer='INS_H', plan_type='RENEWAL',
            od_amount='4000'))
        self.assertHold(result, HC.MEMBERSHIP, 'AMBIGUOUS')
        readings = result.applied_rules['membership_candidates']['rate_row']
        self.assertEqual(readings['readings']['ROW_B']['basis'], 'OD')
        self.assertEqual(readings['readings']['ROW_A']['basis'], 'NET')

    def test_a_single_value_entry_is_unchanged(self):
        make_cell(self.version, {'rate_row': 'ROW_ONE'}, '7')
        result = self.resolve(make_policy(self.partner, insurer='INS_ONE'))
        self.assertEqual(result.rate, Decimal('7'))
        self.assertIsNotNone(result.cell)
        self.assertNotIn('membership_candidates', result.applied_rules)

    def test_two_rival_plain_entries_now_agree_or_hold(self):
        # Two rival conditioned entries at equal specificity used to be an
        # AMBIGUOUS hold outright; under s101 they are a candidate pair -
        # priced if they agree, held (still worded AMBIGUOUS) if not.
        table = make_table(name='rows2', entries=(('INS_R', 'ROW_P'),))
        self.table.delete()
        models.MembershipEntry.objects.create(
            table=table, source_key='INS_R', member_value='ROW_Q',
            match_attrs={'via': 'x'})
        models.MembershipEntry.objects.create(
            table=table, source_key='INS_R', member_value='ROW_R',
            match_attrs={'alt': 'y'})
        models.RateDimension.objects.filter(name='rate_row').update(
            source_ref='rows2')
        make_cell(self.version, {'rate_row': 'ROW_Q'}, '9')
        make_cell(self.version, {'rate_row': 'ROW_R'}, '9')
        agree = self.resolve(make_policy(
            self.partner, insurer='INS_R', attrs={'via': 'x', 'alt': 'y'}))
        self.assertFalse(agree.is_hold)
        self.assertEqual(agree.rate, Decimal('9'))
        models.RateGridCell.objects.filter(
            key__rate_row='ROW_R').update(rate=Decimal('11'))
        differ = self.resolve(make_policy(
            self.partner, insurer='INS_R', attrs={'via': 'x', 'alt': 'y'}))
        self.assertHold(differ, HC.MEMBERSHIP, 'AMBIGUOUS')

    def test_engine_and_provenance_surfaces_read_an_agreed_record(self):
        # End to end through the frozen engine: rate_cell is NULL, the
        # payout drawer still names the grid version, and the zero sweep
        # names the readings instead of "no provenance".
        from core import engine, payouts, zero_sweep
        self._cells({'ROW_A': {'PORTABILITY': '0'},
                     'ROW_B': {'PORTABILITY': '0'},
                     'ROW_C': {'PORTABILITY': '0'}})
        policy = make_policy(self.partner, insurer='INS_H',
                             plan_type='PORTABILITY')
        record = engine.record_commission(policy)
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.rate_used, Decimal('0.0000'))
        self.assertIsNone(record.rate_cell_id)
        # A LATER active version exists too, so the drawer label must come
        # from the record's own provenance, not from "the newest version".
        make_version(slab=self.slab, month=date(2026, 8, 1))
        ref = payouts.rate_grid_ref(record)
        self.assertIsNotNone(ref)
        self.assertEqual(ref['id'], self.version.id)
        self.assertEqual(ref['effective_month'], MONTH)
        flag = zero_sweep.flag_for(record)
        self.assertIsNotNone(flag)
        self.assertFalse(flag['explained'])
        self.assertIn('Agreed candidate readings', flag['provenance'])
        self.assertIn('ROW_A, ROW_B, ROW_C', flag['provenance'])
        # ...and a HOLD carrying the same readings still reads "never
        # rated": the label is for a figure, not for a consultation.
        record.status = models.CommissionStatus.HOLD
        record.rate_used = None
        record.gross_referral = None
        record.gst_amount = None
        record.final_referral = None
        record.tds_pct = None
        record.tds_amount = None
        record.net_payable = None
        record.hold_reason = 'synthetic'
        record.save()
        self.assertIsNone(payouts.rate_grid_ref(record))


class CandidateSetScopeUniverseTests(ResolverCase):
    """s101 review: the SCOPE dimension's vocabulary-collision refusal must
    see EVERY member value a table denotes - a token that is only an
    alternative of a set is still a group token, and an insurer literally
    named after it must be refused, never scored at full concrete weight."""

    def test_an_alternative_token_counts_as_a_group_token(self):
        make_dim(name='category', kind=models.DimensionMatchKind.SCOPE,
                 source_ref='cats', weight=3, group_weight=1)
        table = make_table(name='cats', entries=(('INS_A', 'CAT_A'),))
        models.MembershipEntry.objects.create(
            table=table, source_key='INS_S', member_value='CAT_A',
            alternatives=['CAT_B'])
        make_cell(self.version, {'category': 'CAT_B'}, '9')
        make_cell(self.version, {'category': 'CAT_A'}, '7')
        # A policy whose INSURER STRING is literally the alternative token.
        result = self.resolve(make_policy(self.partner, insurer='CAT_B'))
        self.assertHold(result, HC.MEMBERSHIP, 'vocabulary collision')
