"""s107 follow-on 45: the facts finance settles ON a policy (core/policy_facts)
- the way out of the zero-premium and twin-premium holds.

Proven here:
  - confirm() writes the attribute under the platform prefix and audits it
    with the actor and the before/after; re-confirming the same value writes
    nothing; a stale twin base (a since-changed premium) confirms nothing;
  - it REFUSES an unknown fact, a blank value, a non-numeric twin base and a
    twin base that is not this policy's stored premium (this copy would be
    the wrong one - PREM-FIX-1, not a confirmation) - nothing written;
  - the prefix is ingestion's platform prefix, so client_attributes() drops
    the fact from every content signature and a re-upload of the book is not
    turned into a conflict by our own note.

Fixtures SYNTHETIC.
"""
from decimal import Decimal

from django.test import TestCase

from core import ingestion, models, policy_facts
from core.tests_recon import make_insurer, make_partner, make_policy


class PolicyFactsTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.actor = models.User.objects.create_user(
            'fin-facts', password='x', role=models.Role.FINANCE)
        self.policy = make_policy(self.partner, self.ins, policy_no='PF-1',
                                  net_premium='12760.00')

    def test_the_prefix_is_the_platform_prefix(self):
        self.assertEqual(policy_facts.PREFIX, ingestion.PLATFORM_ATTR_PREFIX)
        for fact in policy_facts.FACTS:
            self.assertTrue(fact.startswith(ingestion.PLATFORM_ATTR_PREFIX))

    def test_a_confirmed_nil_is_written_and_audited(self):
        attrs = policy_facts.confirm(self.policy, policy_facts.ZERO_CONFIRMED,
                                     'Pooja 2026-09-10 mail item 3',
                                     actor=self.actor)
        self.policy.refresh_from_db()
        self.assertEqual(attrs[policy_facts.ZERO_CONFIRMED],
                         'Pooja 2026-09-10 mail item 3')
        self.assertTrue(policy_facts.zero_confirmed(self.policy))
        row = models.AuditLog.objects.get(action=policy_facts.AUDIT_ACTION)
        self.assertEqual(row.actor, self.actor)
        self.assertEqual(row.entity_id, str(self.policy.pk))
        self.assertEqual(row.before_values['product_attributes'], {})
        self.assertEqual(row.after_values['attribute'],
                         policy_facts.ZERO_CONFIRMED)
        self.assertEqual(row.after_values['policy_no'], 'PF-1')

    def test_re_confirming_the_same_value_writes_nothing(self):
        policy_facts.confirm(self.policy, policy_facts.ZERO_CONFIRMED, 'ref',
                             actor=self.actor)
        policy_facts.confirm(self.policy, policy_facts.ZERO_CONFIRMED, 'ref',
                             actor=self.actor)
        self.assertEqual(models.AuditLog.objects.filter(
            action=policy_facts.AUDIT_ACTION).count(), 1)

    def test_the_twin_base_must_be_this_policys_premium(self):
        with self.assertRaises(ValueError) as ctx:
            policy_facts.confirm(self.policy, policy_facts.TWIN_PREMIUM_BASE,
                                 '12446.44', actor=self.actor)
        self.assertIn('PREM-FIX-1', str(ctx.exception))
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.product_attributes, {})
        self.assertFalse(models.AuditLog.objects.filter(
            action=policy_facts.AUDIT_ACTION).exists())
        # The right figure, in a looser spelling, is stored as the premium.
        policy_facts.confirm(self.policy, policy_facts.TWIN_PREMIUM_BASE,
                             '12760', actor=self.actor)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.product_attributes[
            policy_facts.TWIN_PREMIUM_BASE], '12760.00')
        self.assertTrue(policy_facts.twin_base_confirmed(self.policy))

    def test_a_stale_twin_base_confirms_nothing(self):
        policy_facts.confirm(self.policy, policy_facts.TWIN_PREMIUM_BASE,
                             '12760.00', actor=self.actor)
        self.policy.net_premium = Decimal('12446.44')
        self.policy.save(update_fields=['net_premium'])
        self.assertFalse(policy_facts.twin_base_confirmed(self.policy))

    def test_refusals_write_nothing(self):
        for fact, value in ((('concord:made_up'), 'x'),
                            (policy_facts.ZERO_CONFIRMED, '   '),
                            (policy_facts.TWIN_PREMIUM_BASE, 'twelve')):
            with self.assertRaises(ValueError):
                policy_facts.confirm(self.policy, fact, value,
                                     actor=self.actor)
        # The actor is not optional: the audit row carries who said so.
        with self.assertRaises(ValueError):
            policy_facts.confirm(self.policy, policy_facts.ZERO_CONFIRMED,
                                 'ref', actor=None)
        self.policy.refresh_from_db()
        self.assertEqual(self.policy.product_attributes, {})
        self.assertFalse(models.AuditLog.objects.filter(
            action=policy_facts.AUDIT_ACTION).exists())

    def test_a_wrong_confirmation_can_be_cleared_audited(self):
        policy_facts.confirm(self.policy, policy_facts.ZERO_CONFIRMED,
                             'wrong policy', actor=self.actor)
        attrs = policy_facts.clear(self.policy, policy_facts.ZERO_CONFIRMED,
                                   actor=self.actor)
        self.assertNotIn(policy_facts.ZERO_CONFIRMED, attrs)
        self.policy.refresh_from_db()
        self.assertFalse(policy_facts.zero_confirmed(self.policy))
        rows = list(models.AuditLog.objects.filter(
            action=policy_facts.AUDIT_ACTION).order_by('pk'))
        self.assertEqual(len(rows), 2)
        self.assertTrue(rows[1].after_values['cleared'])
        self.assertEqual(rows[1].before_values['product_attributes'][
            policy_facts.ZERO_CONFIRMED], 'wrong policy')
        # Nothing to clear writes nothing.
        policy_facts.clear(self.policy, policy_facts.ZERO_CONFIRMED,
                           actor=self.actor)
        self.assertEqual(models.AuditLog.objects.filter(
            action=policy_facts.AUDIT_ACTION).count(), 2)

    def test_the_fact_never_reaches_a_content_signature(self):
        policy_facts.confirm(self.policy, policy_facts.ZERO_CONFIRMED, 'ref',
                             actor=self.actor)
        self.policy.refresh_from_db()
        self.assertEqual(
            ingestion.client_attributes(self.policy.product_attributes), {})
