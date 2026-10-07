"""D-82 (finance, 2026-10-07) - an HDFC ERGO renewal pays the non-deductible
rate unless the policy is marked as a deductible plan.

THE HISTORY. The health book splits HDFC ERGO over five rows and nothing on
a policy picks one, so the resolver prices an HDFC policy only when every
row agrees. For a renewal four rows read 2.8% and the Deductibles row reads
15%, so every HDFC renewal with no telling plan name HELD. Finance's July
sheet pays the three such renewals 2.8%; asked on 2026-09-29 and again on
2026-10-07 - "HDFC ERGO renewals: we pay 2.8% unless the policy is marked as
a deductible plan. OK?" - "correct".

THE RULE, as declared data (grid_name_maps._HEALTH_D82): for a RENEWAL that
is not marked deductible and is not a Personal Accident policy, the
candidates are the four non-deductible rows. It prices where those agree -
at whatever their cells say, never a typed 2.8. A FRESH or PORTABILITY
policy, and a renewal that IS marked deductible, keep the five-row set and
behave exactly as before.

Fixtures are SYNTHETIC (the CandidateSetTests scaffold; three rows stand in
for five).
"""
from decimal import Decimal

from core import grid_name_maps, models, normalize, rate_resolver
from core.tests_rate_resolver import (HC, ResolverCase, make_cell, make_dim,
                                      make_policy, make_table)

D82_ATTRS = {'business_type': 'RENEWAL', 'deductible_plan': False,
             'health_pa_segment': False}
HDFC = 'HDFC ERGO General Insurance Company Limited'


class MarkedAsADeductiblePlan(ResolverCase):
    def test_the_word_in_the_plan_name_is_the_mark(self):
        for name in ('Deductible', 'my:health Medisure Super Top Up '
                     '(Deductible)', 'OPTIMA RESTORE - DEDUCTIBLES'):
            self.assertTrue(normalize.is_deductible_plan(name), name)

    def test_a_plan_that_says_non_deductible_is_not_one(self):
        for name in ('Non Deductible', 'Non-Deductibles - Optima Secure',
                     'NONDEDUCTIBLE plan', 'No deductible'):
            self.assertFalse(normalize.is_deductible_plan(name), name)

    def test_top_up_a_blank_and_an_ordinary_name_mark_nothing(self):
        """Her July sheet pays a TOP UP renewal 2.8%."""
        for name in ('TOP UP', 'Optima Secure', '', None, '   '):
            self.assertFalse(normalize.is_deductible_plan(name), name)

    def test_the_resolver_reads_it_as_a_total_boolean(self):
        plain = make_policy(self.partner, insurer='INS_H', plan_type='RENEWAL')
        self.assertEqual(rate_resolver._raw_input(plain, 'deductible_plan'),
                         (True, False))
        marked = make_policy(self.partner, insurer='INS_H',
                             plan_type='RENEWAL',
                             attrs={'plan_name': 'Deductible plan'})
        self.assertEqual(rate_resolver._raw_input(marked, 'deductible_plan'),
                         (True, True))


class ARenewalNotMarkedDeductible(ResolverCase):
    def setUp(self):
        super().setUp()
        make_dim(name='rate_row', kind=models.DimensionMatchKind.MEMBERSHIP,
                 source_ref='rows', weight=4)
        self.table = make_table(entries=(('INS_ONE', 'ROW_ONE'),))
        # the five-row set, in miniature: one Deductibles row and two others
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_H', member_value='ROW_DED',
            alternatives=['ROW_A', 'ROW_B'])
        # the D-82 entry: the same insurer, the Deductibles row left out
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_H', member_value='ROW_A',
            alternatives=['ROW_B'], match_attrs=dict(D82_ATTRS))
        for row, rates in {
                'ROW_DED': {'RENEWAL': '15', 'FRESH': '15'},
                'ROW_A': {'RENEWAL': '2.8', 'FRESH': '17.5'},
                'ROW_B': {'RENEWAL': '2.8', 'FRESH': '14'}}.items():
            for bt, value in rates.items():
                make_cell(self.version,
                          {'rate_row': row, 'business_type': bt}, value)

    def policy(self, plan_type='RENEWAL', **attrs):
        return make_policy(self.partner, insurer='INS_H', plan_type=plan_type,
                           attrs=attrs or None)

    def test_it_prices_on_the_rows_that_are_left(self):
        result = self.resolve(self.policy())
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('2.8'))
        agreed = result.applied_rules['membership_candidates']['rate_row']
        self.assertEqual(sorted(agreed['readings']), ['ROW_A', 'ROW_B'])
        self.assertNotIn('ROW_DED', agreed['readings'])

    def test_a_top_up_renewal_prices_too(self):
        result = self.resolve(self.policy(plan_name='TOP UP'))
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('2.8'))

    def test_marked_deductible_it_holds_as_before(self):
        """She said what such a policy does NOT pay, not what it does."""
        result = self.resolve(self.policy(plan_name='Health Deductible plan'))
        self.assertHold(result, HC.MEMBERSHIP, 'AMBIGUOUS')
        self.assertIn('ROW_DED -> 15', result.hold_reason)
        self.assertIn('ROW_A -> 2.8', result.hold_reason)

    def test_a_fresh_policy_is_untouched_by_it(self):
        result = self.resolve(self.policy(plan_type='FRESH'))
        self.assertHold(result, HC.MEMBERSHIP, 'AMBIGUOUS')
        for fragment in ('ROW_DED -> 15', 'ROW_A -> 17.5', 'ROW_B -> 14'):
            self.assertIn(fragment, result.hold_reason)

    def test_a_personal_accident_renewal_stays_on_its_own_row(self):
        models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_H', member_value='ROW_PA',
            match_attrs={'health_pa_segment': True})
        make_cell(self.version,
                  {'rate_row': 'ROW_PA', 'business_type': 'RENEWAL'}, '12')
        pa = self.policy()
        pa.segment = 'Health -PA'
        pa.save(update_fields=['segment'])
        result = self.resolve(pa)
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('12'))


class TheDeclaration(ResolverCase):
    def test_one_pair_exactly_her_condition_and_the_four_rows(self):
        pairs = [p for p in grid_name_maps.PAIRS
                 if p.table == 'health_rate_row' and p.source_key == HDFC
                 and 'deductible_plan' in (p.match_attrs or {})]
        self.assertEqual(len(pairs), 1)
        pair = pairs[0]
        self.assertEqual(pair.match_attrs, D82_ATTRS)
        self.assertEqual(
            {pair.member_value, *pair.alternatives},
            {'ROW_HDFC_NONPREF_NONDEDUCT_OS',
             'ROW_HDFC_NONPREF_NONDEDUCT_OTHER', 'ROW_HDFC_OPTIMA_SECURE',
             'ROW_HDFC_OTHER_THAN_OS'})
        self.assertNotIn('ROW_HDFC_NONPREF_DEDUCT',
                         (pair.member_value,) + tuple(pair.alternatives))
        self.assertIn('D-82', pair.provenance)
