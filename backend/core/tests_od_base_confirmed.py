"""D-79 (finance, 2026-10-06) - an OD-basis motor policy whose stored OD
exceeds its net premium pays on that OD only when finance's confirmation is
recorded ON THE POLICY.

THE HISTORY. The engine holds such a policy: an ex-GST OD component cannot
exceed the net premium it is part of, so the stored OD looks GST-inclusive
(three July policies; pricing on it pays Rs 742.46 more than on the net).
Finance was asked three times and answered the same way each time - the
last, 2026-10-06, to the sentence carrying the Rs 742 and its cause:
"Correct." They pay on the sheet's OD as it stands.

THE RULE. The hold stays. Its one way out is policy_facts.OD_BASE_CONFIRMED,
recorded through the audited act, whose value must equal the policy's
stored od_amount - at recording AND every time the engine reads it, so a
confirmation on a since-changed figure confirms nothing.

Fixtures are SYNTHETIC. Golden figures are hand-derived from the blessed
formula: gross = base x rate% / (1 + gst%), ROUND_HALF_UP at the end.
  3892.00 x 16% / 1.18 = 527.7288... -> 527.73   (the stored OD)
  3298.00 x 16% / 1.18 = 447.1864... -> 447.19   (the net - NOT paid)
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import engine, models, motor_basis, policy_facts
from core.tests_motor_release import M, TATA, motor_grid
from core.tests_rate_resolver import make_partner, make_policy, seed_config

HOLD = models.CommissionStatus.HOLD
CALCULATED = models.CommissionStatus.CALCULATED


class OdBase(TestCase):
    def setUp(self):
        seed_config()
        self.slab, self.version = motor_grid()
        motor_basis.load_motor_basis_matrix(date(2026, 6, 1))
        self.partner = make_partner(slab=self.slab)
        self.finance = models.User.objects.create_user(
            'fin-od', password='x', role=models.Role.FINANCE)

    def policy(self, net='3298.00', od='3892.00'):
        p = make_policy(self.partner, product=M, insurer=TATA, net=net,
                        od_amount=od, attrs={'type_of_policy': 'Comprehensive'})
        p.vehicle_type = 'PVT - 4W'
        p.save(update_fields=['vehicle_type'])
        return p

    def confirm(self, p, value='3892.00'):
        return policy_facts.confirm(p, policy_facts.OD_BASE_CONFIRMED,
                                    value, self.finance)


class UnrecordedItHoldsAsBefore(OdBase):
    def test_the_hold_stands_and_now_names_its_way_out(self):
        result = engine.calculate_for_policy(self.policy())
        self.assertEqual(result.status, HOLD)
        self.assertIn('EXCEEDS', result.hold_reason)
        self.assertIn('3892', result.hold_reason)
        self.assertIn('3298', result.hold_reason)
        self.assertIn('confirm_policy_fact.py --fact od_base_confirmed',
                      result.hold_reason)
        self.assertLessEqual(len(result.hold_reason), 500)


class RecordedItPaysOnTheStoredOd(OdBase):
    def test_the_three_julys_shape_prices_on_the_od_not_the_net(self):
        p = self.policy()
        self.confirm(p)
        result = engine.calculate_for_policy(p)
        self.assertEqual(result.status, CALCULATED)
        self.assertEqual(result.gross_referral, Decimal('527.73'))
        self.assertNotEqual(result.gross_referral, Decimal('447.19'))
        mb = result.applied_rules['motor_basis']
        self.assertEqual(mb['base_field'], 'od_amount')
        self.assertEqual(mb['base'], '3892.00')
        self.assertIn('D-79', mb['od_above_net'])
        self.assertIn('3892.00', mb['od_above_net'])
        self.assertIn('3298.00', mb['od_above_net'])

    def test_the_confirmation_is_audited_with_who_and_what(self):
        p = self.policy()
        self.confirm(p)
        row = models.AuditLog.objects.get(action=policy_facts.AUDIT_ACTION)
        self.assertEqual(row.actor, self.finance)
        self.assertEqual(row.after_values['attribute'],
                         policy_facts.OD_BASE_CONFIRMED)
        self.assertEqual(row.after_values['value'], '3892.00')

    def test_an_ordinary_od_row_is_untouched(self):
        """OD below the net: no hold, no confirmation, no D-79 note."""
        result = engine.calculate_for_policy(
            self.policy(net='12000.00', od='5000.00'))
        self.assertEqual(result.status, CALCULATED)
        self.assertEqual(result.gross_referral, Decimal('677.97'))
        self.assertNotIn('od_above_net', result.applied_rules['motor_basis'])


class AConfirmationIsAboutOneFigure(OdBase):
    def test_a_stale_confirmation_confirms_nothing(self):
        """The stored OD is corrected after the confirmation: the engine
        must hold again - finance confirmed 3892.00, not whatever is there
        now."""
        p = self.policy()
        self.confirm(p)
        p.od_amount = Decimal('3900.00')
        p.save(update_fields=['od_amount'])
        result = engine.calculate_for_policy(p)
        self.assertEqual(result.status, HOLD)
        self.assertIn('EXCEEDS', result.hold_reason)
        self.assertFalse(policy_facts.od_base_confirmed(p))

    def test_it_must_be_the_stored_od(self):
        p = self.policy()
        with self.assertRaisesMessage(ValueError, 'stored OD amount'):
            self.confirm(p, '3000.00')
        p.refresh_from_db()
        self.assertNotIn(policy_facts.OD_BASE_CONFIRMED,
                         p.product_attributes or {})
        self.assertEqual(engine.calculate_for_policy(p).status, HOLD)

    def test_it_must_be_a_number(self):
        with self.assertRaisesMessage(ValueError, 'not a number'):
            self.confirm(self.policy(), 'Pooja said so')

    def test_there_is_nothing_to_confirm_when_the_od_is_within_the_net(self):
        p = self.policy(net='12000.00', od='5000.00')
        with self.assertRaisesMessage(ValueError, 'nothing to confirm'):
            self.confirm(p, '5000.00')

    def test_clearing_it_holds_the_policy_again(self):
        p = self.policy()
        self.confirm(p)
        self.assertEqual(engine.calculate_for_policy(p).status, CALCULATED)
        policy_facts.clear(p, policy_facts.OD_BASE_CONFIRMED, self.finance)
        self.assertEqual(engine.calculate_for_policy(p).status, HOLD)

    def test_another_fact_on_the_policy_is_not_this_one(self):
        p = self.policy()
        policy_facts.confirm(p, policy_facts.CARRY_DISTINCT,
                             'Finance 2026-10-06', self.finance)
        self.assertEqual(engine.calculate_for_policy(p).status, HOLD)
