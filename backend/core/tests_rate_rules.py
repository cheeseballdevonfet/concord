"""s101 (D-26 amended, Pooja 2026-08-25): the audited RateRule write path,
the slab-aware rule input, and the "priced by rule" flag the reviewer sees.

"we have been giving 5% to the SAAS partners for portcases. going forward we
will do the same. But there should be a review of these cases before we
create a final payout on Concord." The grid carries 0 on every PORTABILITY
cell of both books, and a RateRule could not see the partner slab - so the
rule was unexpressible. Now: `partner_slab` is a rule input (the same
resolution STEP 0 makes), the rule is versioned DATA written through
rate_rules.create_rule, and rate_rules.flag_for tells the approval chain
that the figure came from a rule and why.

All fixtures SYNTHETIC: fake insurers, fake tokens, made-up rates.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import engine, models, rate_resolver, rate_rules, serializers
from core.tests_rate_resolver import (
    PRIOR, CYCLE, make_cell, make_dim, make_partner, make_policy,
    make_slab, make_version, seed_config)

H = models.ProductLine.HEALTH
HC = models.ResolveHoldCategory


class CreateRuleTests(TestCase):
    def test_creates_an_audited_terminal_rule(self):
        rule = rate_rules.create_rule(
            H, 'PORTABILITY_SAAS_5', 10,
            {'business_type': 'PORTABILITY', 'partner_slab': 'SLAB_B'},
            models.RateRuleOutcome.FORCE_RATE, '5', date(2026, 7, 1),
            reason='synthetic reason', note='sign-off ref')
        self.assertTrue(rule.is_terminal)
        self.assertEqual(rule.outcome_value, Decimal('5'))
        audit = models.AuditLog.objects.get(action=rate_rules.AUDIT_ACTION)
        self.assertEqual(audit.entity_id, str(rule.pk))
        self.assertEqual(audit.after_values['code'], 'PORTABILITY_SAAS_5')
        self.assertEqual(audit.after_values['outcome_value'], '5')
        self.assertEqual(audit.after_values['note'], 'sign-off ref')

    def test_refuses_a_live_duplicate_version(self):
        rate_rules.create_rule(
            H, 'R', 10, {}, models.RateRuleOutcome.FORCE_NIL, None,
            date(2026, 7, 1), reason='x')
        with self.assertRaises(ValueError):
            rate_rules.create_rule(
                H, 'R', 10, {}, models.RateRuleOutcome.FORCE_NIL, None,
                date(2026, 7, 1), reason='x')
        self.assertEqual(models.RateRule.objects.count(), 1)

    def test_refuses_the_shapes_the_constraints_would_reject(self):
        cases = (
            dict(outcome_type=models.RateRuleOutcome.FORCE_RATE,
                 outcome_value=None),
            dict(outcome_type=models.RateRuleOutcome.FORCE_NIL,
                 outcome_value='1'),
            dict(outcome_type=models.RateRuleOutcome.FORCE_RATE,
                 outcome_value='-1'),
            dict(outcome_type='NOT_A_THING', outcome_value=None),
        )
        for case in cases:
            with self.assertRaises(ValueError, msg=str(case)):
                rate_rules.create_rule(
                    H, 'R', 10, {}, case['outcome_type'],
                    case['outcome_value'], date(2026, 7, 1), reason='x')
        with self.assertRaises(ValueError):
            rate_rules.create_rule(
                H, 'R', 10, {}, models.RateRuleOutcome.FORCE_NIL, None,
                date(2026, 7, 1), reason='   ')
        with self.assertRaises(ValueError):
            rate_rules.create_rule(
                H, 'R', 10, {}, models.RateRuleOutcome.FORCE_NIL, None,
                date(2026, 7, 15), reason='x')
        self.assertEqual(models.RateRule.objects.count(), 0)


class PartnerSlabRuleInputTests(TestCase):
    """The resolver reads `partner_slab` for a rule the way STEP 0 does."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.slab_a = make_slab('SLAB_A')
        self.slab_b = make_slab('SLAB_B')
        self.regular = make_partner(name='Regular partner', slab=self.slab_a)
        self.saas = make_partner(name='SaaS partner', slab=self.slab_b)
        make_dim(name='business_type', source_ref='business_type', weight=2)
        for slab in (self.slab_a, self.slab_b):
            version = make_version(slab=slab)
            make_cell(version, {'business_type': 'PORTABILITY'}, '0')
            make_cell(version, {'business_type': 'FRESH'}, '10')
        rate_rules.create_rule(
            H, 'PORTABILITY_SAAS_5', 10,
            {'business_type': 'PORTABILITY', 'partner_slab': 'SLAB_B'},
            models.RateRuleOutcome.FORCE_RATE, '5', PRIOR,
            reason='synthetic: SaaS portability pays 5')

    def test_the_rule_fires_only_for_the_named_slab(self):
        saas = rate_resolver.resolve_rate(
            make_policy(self.saas, plan_type='Portability'))
        self.assertFalse(saas.is_hold)
        self.assertEqual(saas.rate, Decimal('5'))
        self.assertIsNone(saas.cell)
        self.assertEqual(saas.applied_rules['rules'][0]['role'], 'terminal')
        regular = rate_resolver.resolve_rate(
            make_policy(self.regular, plan_type='Portability'))
        self.assertFalse(regular.is_hold)
        self.assertEqual(regular.rate, Decimal('0'))
        self.assertIsNotNone(regular.cell)

    def test_a_fresh_saas_policy_is_untouched(self):
        fresh = rate_resolver.resolve_rate(
            make_policy(self.saas, plan_type='Fresh'))
        self.assertEqual(fresh.rate, Decimal('10'))
        self.assertEqual(fresh.applied_rules['rules'], [])

    def test_slab_reads_the_dated_assignment_not_the_legacy_fk(self):
        # The partner moves to SLAB_A by assignment; the rule must read the
        # assignment (the same source STEP 0 reads), never the stale FK.
        models.PartnerSlabAssignment.objects.create(
            partner=self.saas, slab=self.slab_a, effective_month=PRIOR)
        result = rate_resolver.resolve_rate(
            make_policy(self.saas, plan_type='Portability'))
        self.assertEqual(result.rate, Decimal('0'))
        self.assertEqual(result.applied_rules['rules'], [])

    def test_the_engine_prices_the_rule_end_to_end(self):
        policy = make_policy(self.saas, plan_type='Portability',
                             net='27958.00')
        record = engine.record_commission(policy)
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.rate_used, Decimal('5.0000'))
        # 27,958 x 5% = 1,397.90 payable; /1.18 = 1,184.66 gross; TDS 2% =
        # 23.69; net 1,374.21 (the frozen D-05 chain, GST-registered).
        self.assertEqual(record.gross_referral, Decimal('1184.66'))
        self.assertEqual(record.net_payable, Decimal('1374.21'))
        self.assertIsNone(record.rate_cell_id)
        # s101 review: the drawer's 'Rate grid' meta names the version the
        # resolver consulted before the rule replaced the grid's answer.
        from core import payouts
        ref = payouts.rate_grid_ref(record)
        self.assertIsNotNone(ref)
        self.assertEqual(ref['effective_month'], date(2026, 6, 1))
        flag = rate_rules.flag_for(record)
        self.assertIsNotNone(flag)
        self.assertEqual(flag['code'], 'PORTABILITY_SAAS_5')
        self.assertEqual(flag['value'], '5.0000')
        self.assertIn('SaaS portability pays 5', flag['note'])
        self.assertIn('Review it before the final payout', flag['note'])


class RulePricedFlagTests(TestCase):
    def setUp(self):
        seed_config(month=PRIOR)
        self.slab = make_slab()
        self.partner = make_partner(slab=self.slab)
        version = make_version(slab=self.slab)
        make_dim(name='business_type', source_ref='business_type', weight=2)
        make_cell(version, {'business_type': 'FRESH'}, '10')

    def test_a_grid_priced_record_carries_no_flag(self):
        record = engine.record_commission(
            make_policy(self.partner, plan_type='Fresh'))
        self.assertIsNone(rate_rules.flag_for(record))

    def test_a_hold_carries_no_flag(self):
        rate_rules.create_rule(
            H, 'HOLD_ALL', 10, {}, models.RateRuleOutcome.FORCE_HOLD, None,
            PRIOR, reason='synthetic gate')
        record = engine.record_commission(
            make_policy(self.partner, plan_type='Fresh'))
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertIsNone(rate_rules.flag_for(record))

    def test_the_two_row_serializers_carry_the_flag(self):
        rate_rules.create_rule(
            H, 'FLAT_7', 10, {}, models.RateRuleOutcome.FORCE_RATE, '7',
            PRIOR, reason='synthetic flat')
        record = engine.record_commission(
            make_policy(self.partner, plan_type='Fresh'))
        for cls in (serializers.PayoutRowSerializer,
                    serializers.CommissionRecordApprovalSerializer):
            data = cls(record).data
            self.assertEqual(data['rule_priced']['code'], 'FLAT_7', cls)
            self.assertEqual(data['rule_priced']['value'], '7.0000', cls)
