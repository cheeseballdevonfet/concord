"""RELIST-GUARD-1 (2026-10-06) - a policy listed again is not a new policy.

FOUND by loading the August testing file as the real users would (sandbox
copy of the real book). Finance re-lists pending policies in the next
month's file: 40 of its 190 loadable rows were JULY policies. The
de-duplication key is insurer + number + issue date + customer name, and
July had been loaded with no customer name - so with the customer column
mapped, not one of the 40 was called a duplicate (2 of them carried a
different issue date and would have slipped through under any layout).
Eight were matched and payable in July AND priced again in August:
Rs 29,782.69 would have been paid twice.

THE RULE. A row whose insurer + policy number already belongs to a policy
of the SAME partner is HELD at staging unless the two are provably
different policies: two different NAMED customers (the 2026-07-15
amendment - real numbers collide across customers), issue dates far enough
apart to be a renewal, or finance's recorded word that they are two
(policy_facts.CARRY_DISTINCT). A blank customer name proves nothing.

Another partner's same number is left to the existing twin rule
(AUD-C3-001); an exact re-upload is still a DUPLICATE.

Fixtures are SYNTHETIC.
"""
from datetime import date

from django.test import TestCase

from core import ingestion, models, policy_facts
from core.tests_ingestion import (STD_HEADERS, STD_MAP, build_xlsx,
                                  make_template, seed_insurer, seed_partner)

JUL, AUG = date(2026, 7, 1), date(2026, 8, 1)
CUST_HEADERS = STD_HEADERS + ['Customer']
CUST_MAP = dict(STD_MAP, customer_name='Customer')
S = models.IngestionRowStatus


def _row(policy_no='POL-1', issue='2026-07-07', net='34489',
         partner='Bright Referrals', customer=None):
    base = [policy_no, 'Health', 'Retail', 'Fresh',
            'Acme General Insurance Ltd', partner, net, '500000', issue]
    return base if customer is None else base + [customer]


class RelistBase(TestCase):
    def setUp(self):
        self.insurer = seed_insurer()
        self.partner = seed_partner()
        self.plain = make_template(name='no customer column')
        self.named = make_template(name='with customer column',
                                   column_map=CUST_MAP)

    def _stage(self, rows, cycle, template):
        batch = models.IngestionBatch.objects.create(
            cycle_month=cycle, source=models.PolicySource.UPLOAD,
            source_template=template)
        headers = CUST_HEADERS if template is self.named else STD_HEADERS
        ingestion.ingest_workbook(batch, build_xlsx(rows, headers=headers))
        return batch

    def _load(self, rows, cycle, template):
        batch = self._stage(rows, cycle, template)
        ingestion.consolidate_batch(batch)
        return batch

    def _only_row(self, batch):
        return batch.rows.get()


class TheSamePolicyListedAgain(RelistBase):
    def test_loaded_without_a_customer_then_listed_with_one_is_held(self):
        """The August file's shape: same number, same date, and now a
        customer name. It used to read VALID - a second policy."""
        self._load([_row()], JUL, self.plain)
        batch = self._stage([_row(customer='Ramakrishna M')], AUG, self.named)
        r = self._only_row(batch)
        self.assertEqual(r.status, S.HELD)
        self.assertIn('already in Concord', r.reason)
        self.assertIn('POL-1', r.reason)
        self.assertIn('July 2026', r.reason)
        self.assertIn('carry_distinct', r.reason)
        self.assertIn('re-check this batch', r.reason)
        self.assertTrue(r.reason.startswith('RELIST-GUARD-1'))
        self.assertEqual(ingestion.consolidate_batch(batch), 0)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_listed_again_a_month_on_with_a_new_date_is_held(self):
        """Two of the real forty: same number, same premium, the issue date
        a month later. A renewal is a year on, not a month."""
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        batch = self._stage([_row(issue='2026-08-12')], AUG, self.plain)
        r = self._only_row(batch)
        self.assertEqual(r.status, S.HELD)
        self.assertIn('already in Concord', r.reason)
        self.assertIn('2026-07-18', r.reason)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_a_second_upload_of_the_same_month_with_names_does_not_double(self):
        """U-08: re-loading a month under a layout that now maps the
        customer column must not mint the whole month again."""
        self._load([_row('POL-1'), _row('POL-2', issue='2026-07-09')],
                   JUL, self.plain)
        batch = self._stage(
            [_row('POL-1', customer='Asha'),
             _row('POL-2', issue='2026-07-09', customer='Bina')],
            JUL, self.named)
        self.assertEqual(sorted(batch.rows.values_list('status', flat=True)),
                         [S.HELD, S.HELD])
        self.assertEqual(ingestion.consolidate_batch(batch), 0)
        self.assertEqual(models.Policy.objects.count(), 2)

    def test_the_named_side_first_then_a_blank_listing_is_held_too(self):
        self._load([_row(customer='Asha')], JUL, self.named)
        batch = self._stage([_row()], AUG, self.plain)
        self.assertEqual(self._only_row(batch).status, S.HELD)


class WhatIsStillANewPolicy(RelistBase):
    def test_a_renewal_a_year_on(self):
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        batch = self._stage([_row(issue='2027-07-18')], date(2027, 7, 1),
                            self.plain)
        self.assertEqual(self._only_row(batch).status, S.VALID)

    def test_the_gap_that_makes_a_renewal_is_stated_once(self):
        self.assertEqual(ingestion.RELIST_RENEWAL_GAP_DAYS, 300)
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        near = self._stage([_row(issue='2027-05-13')], date(2027, 5, 1),
                           self.plain)       # 299 days
        self.assertEqual(self._only_row(near).status, S.HELD)
        far = self._stage([_row(issue='2027-05-14')], date(2027, 5, 1),
                          self.plain)        # 300 days
        self.assertEqual(self._only_row(far).status, S.VALID)

    def test_two_different_named_customers_on_one_number(self):
        """RECALIBRATED 2026-10-14 (RELIST-GUARD-3). This pinned VALID: two
        different NAMED customers were proof of two policies (the
        2026-07-15 amendment). A customer RESPELT between listings reads
        the same way, and loaded one policy twice. Now it is HELD, and
        freed by finance's recorded word like every other re-list."""
        self._load([_row(customer='Asha')], JUL, self.named)
        batch = self._stage([_row(customer='Bina')], AUG, self.named)
        row = self._only_row(batch)
        self.assertEqual(row.status, S.HELD)
        self.assertIn('another customer spelling', row.reason)
        fin = models.User.objects.create_user(
            'fin-relist3', password='x', role=models.Role.FINANCE)
        policy_facts.confirm(models.Policy.objects.get(),
                             policy_facts.CARRY_DISTINCT,
                             'Finance: two customers, two policies', fin)
        ingestion.revalidate_batch(batch, actor=fin)
        self.assertEqual(self._only_row(batch).status, S.VALID)

    def test_a_respelt_customer_is_held_not_loaded_again(self):
        self._load([_row(customer='Amar Goenka')], JUL, self.named)
        batch = self._stage([_row(customer='Amar Goyenka')], AUG,
                            self.named)
        self.assertEqual(self._only_row(batch).status, S.HELD)
        self.assertEqual(ingestion.consolidate_batch(batch), 0)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_another_partners_same_number_in_the_SAME_month_is_the_twin_rules(self):
        """RECALIBRATED 2026-10-07 (RELIST-GUARD-2) - this was
        test_another_partners_same_number_is_left_to_the_twin_rule, which
        staged the second partner's row in a LATER month and pinned VALID:
        the hole this guard closes (one policy priced for one partner in
        July and another in August). What is still left to the twin rule
        is the SAME month, pinned here; the later month is pinned HELD in
        AnotherPartnersNumberInALaterMonth below."""
        seed_partner('Second Partner')
        batch = self._stage(
            [_row(issue='2026-07-18'),
             _row(issue='2026-07-20', partner='Second Partner')], JUL,
            self.plain)
        rows = list(batch.rows.order_by('source_row_number'))
        self.assertEqual([r.status for r in rows], [S.VALID, S.VALID])
        self.assertTrue(rows[1].reason.startswith('NOTE: policy POL-1'))
        self.assertNotIn('RELIST-GUARD', rows[1].reason)

    def test_an_exact_re_upload_is_still_a_duplicate(self):
        self._load([_row()], JUL, self.plain)
        batch = self._stage([_row()], AUG, self.plain)
        r = self._only_row(batch)
        self.assertEqual(r.status, S.DUPLICATE)
        self.assertIn('Duplicate of existing policy', r.reason)

    def test_a_policy_an_approver_killed_does_not_hold_its_relist(self):
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        models.CommissionRecord.objects.create(
            policy=models.Policy.objects.get(),
            status=models.CommissionStatus.REJECTED,
            hold_reason='killed in the approval chain')
        batch = self._stage([_row(issue='2026-08-12')], AUG, self.plain)
        self.assertEqual(self._only_row(batch).status, S.VALID)


class TheReasonAlwaysCarriesItsWayOut(RelistBase):
    def test_the_longest_real_shape_still_ends_with_the_instruction(self):
        """A row reason is stored in 500 characters. With a long partner
        name, a long policy number and both differences named, the first
        cut of this sentence lost its last clause - the way out."""
        long_partner = seed_partner(
            'Plantrich Consultancy Limited Liability Partnership And Sons '
            'Financial Services')
        no = '2856 2087 9206 0300 000/ENDT/000123'
        self._load([_row(no, issue='2026-07-18', partner=long_partner.name,
                         net='1234567.89')], JUL, self.plain)
        batch = self._stage(
            [_row(no, issue='2026-08-12', partner=long_partner.name,
                  net='1234567.89', customer='A Customer')], AUG, self.named)
        reason = self._only_row(batch).reason
        self.assertLessEqual(len(reason), 500)
        self.assertTrue(reason.endswith('then re-check this batch.'), reason)
        self.assertIn('a new issue date', reason)
        self.assertIn('the earlier load left blank', reason)


class TheWayOutIsARecordedFact(RelistBase):
    def test_finance_recording_two_policies_frees_the_row_on_re_check(self):
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        batch = self._stage([_row(issue='2026-08-12')], AUG, self.plain)
        self.assertEqual(self._only_row(batch).status, S.HELD)
        fin = models.User.objects.create_user(
            'fin-relist', password='x', role=models.Role.FINANCE)
        policy_facts.confirm(models.Policy.objects.get(),
                             policy_facts.CARRY_DISTINCT,
                             'Finance 2026-10-06: an endorsement, a second '
                             'policy', fin)
        ingestion.revalidate_batch(batch, actor=fin)
        self.assertEqual(self._only_row(batch).status, S.VALID)
        self.assertEqual(ingestion.consolidate_batch(batch), 1)
        self.assertEqual(models.Policy.objects.count(), 2)


class AnotherPartnersNumberInALaterMonth(RelistBase):
    """RELIST-GUARD-2 (2026-10-07). The same insurer + number, under a
    DIFFERENT partner, in a DIFFERENT month. The twin rule's run-site guard
    looks at one cycle and the earlier month may already be paid, so the
    only place to stop one policy being paid to two partners is here."""

    def setUp(self):
        super().setUp()
        self.second = seed_partner('Second Partner')

    def _later(self, **kw):
        kw.setdefault('issue', '2026-08-12')
        kw.setdefault('partner', 'Second Partner')
        return _row(**kw)

    def test_it_is_held_and_names_both_partners(self):
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        batch = self._stage([self._later()], AUG, self.plain)
        r = self._only_row(batch)
        self.assertEqual(r.status, S.HELD)
        self.assertTrue(r.reason.startswith('RELIST-GUARD-2'), r.reason)
        self.assertIn('July 2026', r.reason)
        self.assertIn('under another partner (Bright Referrals', r.reason)
        self.assertIn('lists it under Second Partner', r.reason)
        self.assertIn('two partners', r.reason)
        self.assertTrue(r.reason.endswith('then re-check this batch.'))
        self.assertEqual(ingestion.consolidate_batch(batch), 0)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_a_blank_customer_then_a_named_one_is_held_too(self):
        """The shape that slipped through: the earlier load mapped no
        customer column, the later one does."""
        self._load([_row()], JUL, self.plain)
        batch = self._stage(
            [_row(partner='Second Partner', customer='Ramakrishna M')],
            AUG, self.named)
        r = self._only_row(batch)
        self.assertEqual(r.status, S.HELD)
        self.assertTrue(r.reason.startswith('RELIST-GUARD-2'), r.reason)

    def test_the_earlier_month_listed_after_the_later_one_is_held_as_well(self):
        self._load([self._later()], AUG, self.plain)
        batch = self._stage([_row(issue='2026-07-18')], JUL, self.plain)
        r = self._only_row(batch)
        self.assertEqual(r.status, S.HELD)
        self.assertIn('August 2026', r.reason)

    def test_a_renewal_a_year_on_under_a_new_partner_is_a_new_policy(self):
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        batch = self._stage(
            [self._later(issue='2027-07-18')], date(2027, 7, 1), self.plain)
        self.assertEqual(self._only_row(batch).status, S.VALID)

    def test_two_different_named_customers_are_two_policies(self):
        """RECALIBRATED 2026-10-14 (RELIST-GUARD-3): pinned VALID while two
        named customers were proof of two policies. Now HELD - a respelt
        customer reads the same way - and freed by finance's word."""
        self._load([_row(customer='Asha')], JUL, self.named)
        batch = self._stage([self._later(customer='Bina')], AUG, self.named)
        self.assertEqual(self._only_row(batch).status, S.HELD)
        self.assertIn('RELIST-GUARD-2', self._only_row(batch).reason)


    def test_a_policy_an_approver_killed_does_not_hold_it(self):
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        models.CommissionRecord.objects.create(
            policy=models.Policy.objects.get(),
            status=models.CommissionStatus.REJECTED,
            hold_reason='killed in the approval chain')
        batch = self._stage([self._later()], AUG, self.plain)
        self.assertEqual(self._only_row(batch).status, S.VALID)

    def test_finance_recording_two_policies_frees_it_on_re_check(self):
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        batch = self._stage([self._later()], AUG, self.plain)
        self.assertEqual(self._only_row(batch).status, S.HELD)
        fin = models.User.objects.create_user(
            'fin-relist2', password='x', role=models.Role.FINANCE)
        policy_facts.confirm(models.Policy.objects.get(),
                             policy_facts.CARRY_DISTINCT,
                             'Finance 2026-10-07: a second policy', fin)
        ingestion.revalidate_batch(batch, actor=fin)
        self.assertEqual(self._only_row(batch).status, S.VALID)

    def test_the_longest_shape_still_ends_with_its_instruction(self):
        first = seed_partner('Plantrich Consultancy Limited Liability '
                             'Partnership And Sons Financial Services')
        second = seed_partner('Kalpavruksh Financial Services (GM Finance) '
                              'And Associates Private Limited')
        no = '2856 2087 9206 0300 000/ENDT/000123'
        self._load([_row(no, issue='2026-07-18', partner=first.name,
                         net='1234567.89')], JUL, self.plain)
        batch = self._stage([_row(no, issue='2026-08-12', partner=second.name,
                                  net='1234567.89')], AUG, self.plain)
        reason = self._only_row(batch).reason
        self.assertLessEqual(len(reason), 500)
        self.assertTrue(reason.endswith('then re-check this batch.'), reason)

    def test_with_no_month_named_another_partner_is_not_judged(self):
        """A caller that names no month (a synthetic path) gets the old
        behaviour for another partner - there is no 'different month' to
        establish - and the same-partner rule regardless."""
        self._load([_row(issue='2026-07-18')], JUL, self.plain)
        insurer = models.Insurer.objects.get()
        fields = {'policy_no': 'POL-1', 'customer_name': '',
                  'issue_date': date(2026, 8, 12)}
        self.assertIsNone(
            ingestion._relisted_policy(insurer, self.second, fields))
        self.assertIsNotNone(
            ingestion._relisted_policy(insurer, self.second, fields,
                                       cycle_month=AUG))
        self.assertIsNotNone(
            ingestion._relisted_policy(insurer, self.partner, fields))


class TheSameNumberTwiceInOneFile(RelistBase):
    """RELIST-GUARD-3 (2026-10-14). Two rows of ONE file, one number, one
    partner, two identities (the date or the customer differs). Step 3a
    compares whole identities and the re-list check only looks at loaded
    policies, so both rows used to load and both were priced."""

    def test_a_second_row_with_another_date_is_held(self):
        batch = self._stage([_row(issue='2026-07-07'),
                             _row(issue='2026-07-09')], JUL, self.plain)
        rows = list(batch.rows.order_by('source_row_number'))
        self.assertEqual([r.status for r in rows], [S.VALID, S.HELD])
        self.assertTrue(rows[1].reason.startswith('LISTED-TWICE: policy '
                                                  'POL-1'))
        self.assertIn('row %d has it too' % rows[0].source_row_number,
                      rows[1].reason)
        self.assertTrue(rows[1].reason.endswith(
            'press Two different policies there.'))
        self.assertEqual(ingestion.consolidate_batch(batch), 1)
        self.assertEqual(models.Policy.objects.count(), 1)

    def test_a_second_row_with_another_customer_is_held(self):
        batch = self._stage([_row(customer='Asha'), _row(customer='Bina')],
                            JUL, self.named)
        statuses = sorted(batch.rows.values_list('status', flat=True))
        self.assertEqual(statuses, [S.HELD, S.VALID])

    def test_re_check_holds_it_the_same_way(self):
        batch = self._stage([_row(issue='2026-07-07'),
                             _row(issue='2026-07-09')], JUL, self.plain)
        ingestion.revalidate_batch(batch)
        rows = list(batch.rows.order_by('source_row_number'))
        self.assertEqual([r.status for r in rows], [S.VALID, S.HELD])
        self.assertTrue(rows[1].reason.startswith('LISTED-TWICE'))

    def test_a_renewal_a_year_apart_in_one_file_is_two_policies(self):
        batch = self._stage([_row(issue='2025-07-10'),
                             _row(issue='2026-07-07')], JUL, self.plain)
        self.assertEqual(sorted(batch.rows.values_list('status', flat=True)),
                         [S.VALID, S.VALID])

    def test_another_partner_in_the_same_file_is_left_to_the_twin_rule(self):
        seed_partner('Second Partner')
        batch = self._stage([_row(issue='2026-07-07'),
                             _row(issue='2026-07-09',
                                  partner='Second Partner')], JUL,
                            self.plain)
        self.assertEqual(sorted(batch.rows.values_list('status', flat=True)),
                         [S.VALID, S.VALID])

    def test_an_identical_second_row_is_still_a_duplicate(self):
        batch = self._stage([_row(), _row()], JUL, self.plain)
        self.assertEqual(sorted(batch.rows.values_list('status', flat=True)),
                         [S.DUPLICATE, S.VALID])

    def test_after_consolidating_the_row_comes_back_as_a_re_list(self):
        first = self._stage([_row(issue='2026-07-07'),
                             _row(issue='2026-07-09')], JUL, self.plain)
        ingestion.consolidate_batch(first)
        again = self._stage([_row(issue='2026-07-09')], JUL, self.plain)
        row = self._only_row(again)
        self.assertEqual(row.status, S.HELD)
        self.assertTrue(row.reason.startswith('RELIST-GUARD-1'))
