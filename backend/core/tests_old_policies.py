"""OLD-POLICIES-1 (Pooja, mail 2026-10-30, item 5): old policies loaded by
Excel into a later month - proved end to end, no build.

Her ask: load policies from earlier months by Excel so their commission is
worked out in a later month. The reply says this already works. This suite
is the proof, through the real chain: the upload screen's ingest, consolidate,
the calculation run, and the month the record lands in.

What it pins:
  - an older-dated row loads under the later month (only rows dated AFTER
    the month are held - UPLOAD-MONTH-GUARD-1);
  - it prices on the grid in force on ITS OWN issue date, not the month it
    is paid in (D-43), and sits in that later month's payout;
  - a policy already in Concord is caught, so nothing is paid twice;
  - no grid for its date, or no slab for the partner on its date, HOLDS
    with the reason - never a borrowed rate.

Fixtures are SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import calc_runs, ingestion, models
from core.tests_engine import seed_d2_cell, seed_full_config, seed_slab
from core.tests_ingestion import (build_xlsx, make_template, row,
                                  seed_insurer, seed_partner)

APR, JUN, JUL, AUG = (date(2026, 4, 1), date(2026, 6, 1), date(2026, 7, 1),
                      date(2026, 8, 1))
S = models.IngestionRowStatus
C = models.CommissionStatus
HEALTH = models.ProductLine.HEALTH
TYPE_1 = models.PartnerType.TYPE_1
INSURER = 'Acme General Insurance Ltd'


class OldPoliciesInALaterMonth(TestCase):

    def setUp(self):
        seed_full_config(month=APR)
        seed_insurer(INSURER)
        self.partner = seed_partner()
        self.partner.partner_slab = seed_slab(TYPE_1)
        self.partner.save(update_fields=['partner_slab'])
        # June's grid pays 15%, August's 20%: which one a record used shows
        # whose month it priced on
        seed_d2_cell(HEALTH, TYPE_1, 'Retail', INSURER, '15', month=JUN)
        seed_d2_cell(HEALTH, TYPE_1, 'Retail', INSURER, '20', month=AUG)
        self.template = make_template(name='old policies layout')

    def _load(self, rows, cycle):
        batch = models.IngestionBatch.objects.create(
            cycle_month=cycle, source=models.PolicySource.UPLOAD,
            source_template=self.template)
        ingestion.ingest_workbook(batch, build_xlsx(rows))
        ingestion.consolidate_batch(batch)
        return batch

    def _record(self, policy_no):
        return models.CommissionRecord.objects.get(policy__policy_no=policy_no)

    def test_an_old_policy_loads_under_a_later_month_and_prices_on_its_own_grid(self):
        batch = self._load([row('OLD-JUN', issue='2026-06-10'),
                            row('NEW-AUG', issue='2026-08-05')], AUG)
        self.assertEqual(set(batch.rows.values_list('status', flat=True)),
                         {S.CONSOLIDATED})
        calc_runs.run_cycle(AUG)
        old, new = self._record('OLD-JUN'), self._record('NEW-AUG')
        self.assertEqual((old.status, new.status), (C.CALCULATED, C.CALCULATED))
        self.assertEqual(old.rate_used, Decimal('15'))     # June's grid
        self.assertEqual(new.rate_used, Decimal('20'))     # August's grid
        self.assertEqual(old.rate_cell.version.effective_month, JUN)
        # it is August's business: the run and the payout sheet scope there
        self.assertIn('OLD-JUN', set(calc_runs.scope_for_cycle(AUG)
                                     .values_list('policy_no', flat=True)))
        self.assertFalse(calc_runs.scope_for_cycle(JUN).exists())

    def test_a_policy_already_in_concord_is_not_paid_twice(self):
        self._load([row('OLD-JUN', issue='2026-06-10')], JUN)
        again = self._load([row('OLD-JUN', issue='2026-06-10')], AUG)
        self.assertNotEqual(again.rows.get().status, S.CONSOLIDATED)
        self.assertEqual(models.Policy.objects.filter(
            policy_no='OLD-JUN').count(), 1)
        calc_runs.run_cycle(AUG)
        self.assertFalse(models.CommissionRecord.objects.filter(
            policy__ingestion_batch__cycle_month=AUG).exists())

    def test_no_grid_for_its_date_holds_and_borrows_nothing(self):
        self._load([row('OLD-APR', issue='2026-04-20')], AUG)
        calc_runs.run_cycle(AUG)
        rec = self._record('OLD-APR')
        self.assertEqual(rec.status, C.HOLD)
        self.assertIsNone(rec.net_payable)
        self.assertTrue(rec.hold_reason)

    def test_a_slab_given_from_a_later_month_holds_the_older_policy(self):
        models.PartnerSlabAssignment.objects.create(
            partner=self.partner, slab=seed_slab(TYPE_1), effective_month=JUL)
        self._load([row('OLD-JUN', issue='2026-06-10'),
                    row('NEW-AUG', issue='2026-08-05')], AUG)
        calc_runs.run_cycle(AUG)
        old = self._record('OLD-JUN')
        self.assertEqual(old.status, C.HOLD)
        self.assertIsNone(old.net_payable)
        self.assertIn('NONE effective on-or-before 2026-06-10', old.hold_reason)
        self.assertEqual(self._record('NEW-AUG').status, C.CALCULATED)

    def test_a_policy_dated_after_the_month_is_still_held(self):
        batch = self._load([row('LATE', issue='2026-09-02')], AUG)
        self.assertEqual(batch.rows.get().status, S.HELD)
        self.assertFalse(models.Policy.objects.filter(policy_no='LATE').exists())
