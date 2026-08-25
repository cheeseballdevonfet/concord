"""F-4: the Fire Preferred-vs-Decline Remark the rate path cannot read.

D-22 (Pooja, WhatsApp 2026-08-14) settles that the Remark column decides
Preferred vs Decline. rate_resolver._membership_lookup matches match_attrs
against product_attributes ONLY, and Policy.remark is a plain model field - so
sme_sub_line_map prices Fire as Preferred UNCONDITIONALLY, and a Decline would
pay 12.0/15.0 where 4.0/5.0 is owed.

These tests pin the guard AND, just as importantly, pin what it must NEVER
touch: the blank-remark case is the blessed Preferred rule (D-15/D-22) and is
the entire July book - 0 of 142 policies carry a remark.

All fixtures SYNTHETIC.
"""
from datetime import date

from django.test import TestCase

from core import calc_runs, models, remark_guard
from core.tests_recon import (make_calc_record, make_hold_record,
                              make_partner, make_policy)

JUL = date(2026, 7, 1)
FIRE = remark_guard.ASSUMED_FIRE_SUB_LINE


def make_insurer(name='Tata AIG General Insurance Company Limited'):
    return models.Insurer.objects.create(canonical_name=name)


def applied(sub_line):
    """The provenance snapshot shape the resolver actually writes - read
    first-hand off record NI5130007328 on 2026-08-14 before this was written,
    rather than assumed."""
    return {
        'resolver': 'D2/rate_resolver/v1',
        'dimensions': {'sub_line': {'kind': 'MEMBERSHIP',
                                    'tokens': [sub_line] if sub_line else [],
                                    'reason': '', 'provenance': {}}},
        'cell': {'id': 1457,
                 'signature': 'category=CAT_A|sub_line=%s' % sub_line,
                 'rate': '12.0000', 'basis': 'NET'},
    }


class RemarkGuardPredicateTests(TestCase):

    def setUp(self):
        self.partner = make_partner('Fire Partner')
        self.insurer = make_insurer()
        self.n = 0

    def _record(self, remark='', sub_line=FIRE, status=None):
        self.n += 1
        policy = make_policy(self.partner, self.insurer,
                             policy_no='FIRE-%d' % self.n,
                             product=models.ProductLine.SME)
        policy.remark = remark
        policy.save(update_fields=['remark'])
        record = make_calc_record(policy, status=status)
        record.applied_rules = applied(sub_line)
        record.save(update_fields=['applied_rules'])
        return record

    def test_fire_with_an_unreadable_remark_is_a_finding(self):
        record = self._record(remark='Fire (Decline)')
        flag = remark_guard.flag_for(record)
        self.assertIsNotNone(flag)
        self.assertEqual(flag['remark'], 'Fire (Decline)')
        self.assertIn('Fire (Decline)', flag['note'])
        self.assertIn('Preferred', flag['note'])

    def test_blank_remark_is_NOT_a_finding(self):
        """The blessed Preferred case and the whole July book. If this ever
        fails, the guard has started holding records that were correct."""
        self.assertIsNone(remark_guard.flag_for(self._record(remark='')))
        self.assertIsNone(remark_guard.flag_for(self._record(remark='   ')))

    def test_non_fire_sub_line_is_NOT_a_finding(self):
        """A remark on a row with no Preferred/Decline split changes no rate."""
        self.assertIsNone(remark_guard.flag_for(
            self._record(remark='anything', sub_line='BURGLARY')))
        self.assertIsNone(remark_guard.flag_for(
            self._record(remark='anything', sub_line='TATA_AIG_GMC')))

    def test_fire_DECLINE_is_NOT_a_finding(self):
        """A record that resolved DECLINE was DECIDED, not assumed - this
        guard must not second-guess it."""
        self.assertIsNone(remark_guard.flag_for(
            self._record(remark='Fire (Decline)', sub_line='FIRE_DECLINE')))

    def test_a_record_already_on_HOLD_is_NOT_a_finding(self):
        policy = make_policy(self.partner, self.insurer, policy_no='FIRE-H',
                             product=models.ProductLine.SME)
        policy.remark = 'Fire (Decline)'
        policy.save(update_fields=['remark'])
        record = make_hold_record(policy)
        record.applied_rules = applied(FIRE)
        record.save(update_fields=['applied_rules'])
        self.assertIsNone(remark_guard.flag_for(record))

    def test_no_provenance_is_NOT_a_finding(self):
        """A legacy record with no applied_rules cannot be SHOWN to have been
        priced on the assumed row, so it is not claimed to have been."""
        record = self._record(remark='Fire (Decline)', sub_line=None)
        record.applied_rules = None
        record.save(update_fields=['applied_rules'])
        self.assertIsNone(remark_guard.flag_for(record))

    def test_sweep_projects_the_same_predicate(self):
        hit = self._record(remark='Decline please')
        self._record(remark='')
        out = remark_guard.sweep(list(models.CommissionRecord.objects.all()))
        self.assertEqual(out['totals']['policies'], 1)
        self.assertEqual(out['rows'][0]['record_id'], hit.id)


class RemarkGuardRoutingTests(TestCase):
    """calc_runs turns a finding into a HOLD with NULL money - the same shape
    PAY-3 uses for an unexplained zero."""

    def setUp(self):
        self.partner = make_partner('Fire Partner')
        self.insurer = make_insurer()
        self.n = 0

    def _record(self, remark, sub_line=FIRE):
        self.n += 1
        policy = make_policy(self.partner, self.insurer,
                             policy_no='FIRE-R%d' % self.n,
                             product=models.ProductLine.SME)
        policy.remark = remark
        policy.save(update_fields=['remark'])
        record = make_calc_record(policy, net_payable='1960.00')
        record.applied_rules = applied(sub_line)
        record.save(update_fields=['applied_rules'])
        return record

    def test_routing_holds_and_nulls_the_money(self):
        record = self._record('Fire (Decline)')
        self.assertTrue(calc_runs._hold_unreadable_fire_remark(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertTrue(record.hold_reason.startswith(
            calc_runs.REMARK_HOLD_PREFIX))
        self.assertIn('Fire (Decline)', record.hold_reason)
        for f in ('rate_used', 'gross_referral', 'gst_amount',
                  'final_referral', 'tds_pct', 'tds_amount', 'net_payable'):
            self.assertIsNone(getattr(record, f), f)
        # provenance is KEPT so the assumed cell is still nameable
        self.assertIsNotNone(record.applied_rules)

    def test_routing_leaves_a_blank_remark_completely_alone(self):
        record = self._record('')
        before = (record.status, record.net_payable, record.rate_used)
        self.assertFalse(calc_runs._hold_unreadable_fire_remark(record))
        record.refresh_from_db()
        self.assertEqual((record.status, record.net_payable,
                          record.rate_used), before)

    def test_routing_leaves_a_non_fire_row_alone(self):
        record = self._record('some note', sub_line='BURGLARY')
        self.assertFalse(calc_runs._hold_unreadable_fire_remark(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)

    def test_summary_carries_the_counter(self):
        s = calc_runs.RunSummary(cycle='2026-07')
        self.assertEqual(s.as_dict()['remark_held'], 0)
        self.assertEqual(s.as_dict()['remark_held_ids'], [])


class CandidateTokensTests(TestCase):
    """s101: a record priced on an AGREED candidate set has no single token
    - every candidate is a row it was priced on, and the assumed Fire row
    counts if it is among them."""

    def setUp(self):
        self.partner = make_partner('Fire Partner 2')
        self.insurer = make_insurer('Acme SME Insurance Ltd')

    def _record(self, tokens, candidates, remark):
        policy = make_policy(self.partner, self.insurer, policy_no='FIRE-C',
                             product=models.ProductLine.SME)
        policy.remark = remark
        policy.save(update_fields=['remark'])
        record = make_calc_record(policy)
        record.applied_rules = {
            'dimensions': {'sub_line': {'kind': 'MEMBERSHIP',
                                        'tokens': list(tokens),
                                        'candidates': list(candidates),
                                        'reason': '', 'provenance': {}}},
            'cell': None}
        record.save(update_fields=['applied_rules'])
        return record

    def test_assumed_row_among_the_candidates_is_a_finding(self):
        record = self._record((), (FIRE, 'OTHER_ROW'), 'Fire (Decline)')
        self.assertEqual(remark_guard.resolved_sub_lines(record),
                         (FIRE, 'OTHER_ROW'))
        self.assertIsNone(remark_guard.resolved_sub_line(record))
        self.assertIsNotNone(remark_guard.flag_for(record))

    def test_candidates_without_the_assumed_row_are_not(self):
        record = self._record((), ('ROW_X', 'ROW_Y'), 'Fire (Decline)')
        self.assertIsNone(remark_guard.flag_for(record))
