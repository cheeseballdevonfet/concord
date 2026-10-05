"""LATE-RELEASE-1 (s113): a policy released after its partner's payout closed
is paid with the partner's NEXT payout - once, on its own month's rules.

THE GAP, found by the July rehearsal (2026-10-05). Finance released a held
policy after the partner's July batch was staged, the chain approved it,
and then nothing could pay it: July refused a re-generate (correctly),
August's scope read August's ingestion only, and no screen showed it
waiting. Worse, the staged July batch read STALE on the ledger for a
policy it could never take.

What is proven here, each from the direction that would PAY if it were
wrong:
  - the record leaves its own closed payout's sheet and joins the next one;
  - it is never a member of two batches, whichever order the acts come in,
    and the link refuses a record another payout took first;
  - the 50% renewal hold is judged on the record's OWN month: a carried
    Fresh policy does not defeat the paying month's hold, and a carried
    renewal is halved by its own month's rule;
  - reconciliation coverage is the record's own, not the paying cycle's;
  - a policy the next month's sheet lists AGAIN is held back, not paid
    twice, and the way out is a recorded fact;
  - a partner with nothing new next month still gets a payout row, and a
    month with no business of its own takes nothing.

Fixtures are SYNTHETIC; figures are chain-exact (gross, 18% GST, 2% TDS).
"""
from datetime import date
from decimal import Decimal
from unittest import mock

from django.test import TestCase

from core import invoices, invoices_export, ledger, models, payout_carry
from core import policy_facts
from core.tests_api_payouts import make_item
from core.tests_payout_holds import _chain_record, _seed_config
from core.tests_recon import (make_hold_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)
AUG = date(2026, 8, 1)
SEP = date(2026, 9, 1)

# The reconcile-before-generate gate is ON by default (RECONGATE-1). Most of
# this module is about WHICH payout pays a record, not the gate - the same
# reason and the same patch tests_payout_unlink uses. CarriedCoverageTests
# turns it back ON for the generate it is about.
_RECON_GATE_OFF = mock.patch.object(
    invoices, 'REQUIRE_RECONCILED_TO_GENERATE', False)


def setUpModule():
    _RECON_GATE_OFF.start()


def tearDownModule():
    _RECON_GATE_OFF.stop()


def _sign(*records):
    for rec in records:
        rec.status = models.CommissionStatus.APPROVED
        rec.current_step = ''
        rec.save(update_fields=['status', 'current_step'])


def _hold(record, run):
    """A reconciliation hold: no insurer statement row found."""
    return make_item(record, run, models.MatchResult.NOT_FOUND,
                     hold_state=models.HoldState.OPEN, payout_hold=True)


def _release(item):
    item.hold_state = models.HoldState.RELEASED
    item.save(update_fields=['hold_state'])


def _members(batch):
    return set(models.CommissionRecord.objects.filter(payout_batch=batch)
               .values_list('id', flat=True))


class CarryBase(TestCase):
    """July: JUL-1 paid on time, JUL-2 on a reconciliation hold. The July
    payout is generated, signed and STAGED; then finance releases JUL-2 and
    the chain approves it. August: AUG-1, payable."""

    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.jul = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.aug = models.IngestionBatch.objects.create(
            cycle_month=AUG, source=models.PolicySource.UPLOAD)
        _seed_config(gst='18', hold_pct='50', hold_from=JUL)
        self.fin = models.User.objects.create_user(
            'carryfin', password='x', role=models.Role.FINANCE)
        self.run = models.ReconciliationRun.objects.create(
            cycle_month=JUL, status=models.ReconciliationRunStatus.RECONCILED)
        self.p = make_partner('Carry Partner', gst=True,
                              tds_basis=models.TdsBasis.ORGANISATION)

        self.j1 = _chain_record(self.policy('JUL-1', self.jul), '10000.00')
        self.j2 = _chain_record(self.policy('JUL-2', self.jul), '5000.00')
        make_item(self.j1, self.run, models.MatchResult.MATCHED)
        self.j2_item = _hold(self.j2, self.run)
        # JUL-1: net 11,600.00. JUL-2: net 5,800.00. AUG-1: net 2,320.00.
        self.a1 = _chain_record(self.policy('AUG-1', self.aug), '2000.00')

        self.close_july(self.p, self.j1)
        _release(self.j2_item)
        _sign(self.j2)

    def policy(self, no, batch, partner=None, plan_type='', customer='',
               issue_date=None):
        policy = make_policy(partner or self.p, self.ins, policy_no=no,
                             net_premium='100000.00', batch=batch,
                             issue_date=issue_date or batch.cycle_month)
        if plan_type or customer:
            policy.plan_type = plan_type
            policy.customer_name = customer
            policy.save()
        return policy

    def close_july(self, partner, *members):
        invoices.generate_batch(JUL, partner.id, actor=self.fin)
        _sign(*members)
        invoices.stage_batch(JUL, partner.id, actor=self.fin)

    def batch(self, cycle, partner=None):
        return models.PayoutBatch.objects.get(
            month=cycle, partner=partner or self.p)


# ---------------------------------------------------------------------------
# The gap itself
# ---------------------------------------------------------------------------

class LateReleaseIsPaidNextTests(CarryBase):

    def test_the_closed_payout_does_not_count_it_and_is_not_stale(self):
        sheet = payout_carry.sheet(JUL, self.p.id)
        self.assertEqual([r.id for r in sheet.payable], [self.j1.id])
        self.assertEqual([r.id for r in sheet.left], [self.j2.id])
        detail = invoices.build_detail(JUL, self.p.id, self.fin)
        self.assertIsNone(detail['drift_reason'],
                          'a staged batch cannot take the policy, so it '
                          'must not read stale for lacking it')
        self.assertEqual(detail['policies'], 1)
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner_id'] == self.p.id)
        self.assertIsNone(row['drift_reason'])
        self.assertEqual(invoices.build_index(JUL)['kpis']['stale'], 0)

    def test_it_shows_as_waiting_on_its_own_payout(self):
        detail = invoices.build_detail(JUL, self.p.id, self.fin)
        block = detail['carried_forward']
        self.assertEqual((block['count'], block['waiting'],
                          block['paid_later']), (1, 1, 0))
        self.assertEqual(block['net'], '5800.00')
        self.assertEqual(block['rows'][0]['policy_no'], 'JUL-2')
        self.assertEqual(block['rows'][0]['state'], 'waiting')
        self.assertIn("waiting for the partner's next payout",
                      block['rows'][0]['reason'])
        self.assertEqual([r.id for r in payout_carry.waiting(JUL)],
                         [self.j2.id])

    def test_the_next_payout_carries_it_and_names_the_month(self):
        row = next(r for r in invoices.build_index(AUG)['rows']
                   if r['partner_id'] == self.p.id)
        self.assertEqual(row['policies'], 2)
        self.assertEqual(row['net_payable'], '8120.00')
        self.assertEqual(row['carried_in']['count'], 1)
        self.assertEqual(row['carried_in']['net'], '5800.00')
        self.assertEqual(row['carried_in']['from'], ['July 2026'])
        detail = invoices.build_detail(AUG, self.p.id, self.fin)
        self.assertEqual(detail['carried_in']['rows'][0]['policy_no'],
                         'JUL-2')
        self.assertEqual(detail['carried_in']['rows'][0]['label'],
                         'Carried from July 2026')

    def test_generating_the_next_payout_pays_it_once(self):
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        aug = self.batch(AUG)
        self.assertEqual(_members(aug), {self.a1.id, self.j2.id})
        self.assertEqual(aug.total_gross_referral, Decimal('7000.00'))
        self.assertEqual(aug.total_gst, Decimal('1260.00'))
        self.assertEqual(aug.total_tds, Decimal('140.00'))
        self.assertEqual(aug.total_net_payable, Decimal('8120.00'))
        # July's footed figure is untouched and still not stale.
        jul = self.batch(JUL)
        self.assertEqual(jul.total_net_payable, Decimal('11600.00'))
        self.assertEqual(_members(jul), {self.j1.id})
        self.assertIsNone(
            invoices.build_detail(JUL, self.p.id, self.fin)['drift_reason'])
        self.assertIsNone(
            invoices.build_detail(AUG, self.p.id, self.fin)['drift_reason'])
        # The audit row says which member was carried, and from where.
        audit = (models.AuditLog.objects
                 .filter(action='payout_batch_generated',
                         entity_id=str(aug.pk)).latest('id'))
        self.assertEqual(audit.after_values['carried_policy_nos'], ['JUL-2'])
        self.assertEqual(audit.after_values['carried_from'], ['2026-07'])

    def test_once_carried_its_own_payout_says_where_it_was_paid(self):
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        block = invoices.build_detail(JUL, self.p.id,
                                      self.fin)['carried_forward']
        self.assertEqual((block['waiting'], block['paid_later']), (0, 1))
        self.assertEqual(block['rows'][0]['state'], 'paid_later')
        self.assertIn('paid with the August 2026 payout',
                      block['rows'][0]['reason'])
        self.assertEqual(payout_carry.waiting(JUL), [])

    def test_both_documents_carry_the_row_and_say_so(self):
        mis = invoices.partner_mis_document(AUG, self.p.id)
        paid = [r for r in mis['rows'] if r['paid']]
        self.assertEqual([r['cells']['policy_no'] for r in paid],
                         ['AUG-1', 'JUL-2'])
        self.assertIsNone(paid[0]['carried'])
        self.assertEqual(paid[1]['carried'],
                         {'cycle': '2026-07',
                          'label': 'Carried from July 2026'})
        self.assertEqual(mis['totals']['net'], '8120.00')
        self.assertEqual(mis['carried_in']['count'], 1)
        advice = invoices.partner_payout_advice(AUG, self.p.id)
        self.assertEqual(advice['net_payable'], '8120.00')
        self.assertEqual(advice['reconciles_to_mis'], mis['totals']['net'])
        self.assertEqual(advice['carried_in']['count'], 1)
        self.assertEqual(advice['carried_in']['net'], '5800.00')
        # ...and so do the frozen workbooks a partner is actually sent.
        for wb in (invoices_export.build_partner_mis_xlsx(mis),
                   invoices_export.build_payout_advice_xlsx(advice)):
            text = ' | '.join(str(c.value) for row in wb.active.iter_rows()
                              for c in row if c.value is not None)
            self.assertIn('July 2026', text)
            self.assertIn('carried', text.lower())

    def test_the_carried_payout_stages_only_when_the_policy_is_signed(self):
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        with self.assertRaises(ValueError):          # AUG-1 is unsigned
            invoices.stage_batch(AUG, self.p.id, actor=self.fin)
        _sign(self.a1)
        invoices.stage_batch(AUG, self.p.id, actor=self.fin)
        self.assertEqual(self.batch(AUG).status,
                         models.PayoutBatchStatus.STAGED)

    def test_the_ledger_reads_neither_batch_as_stale(self):
        self.assertEqual(ledger._drift_map(JUL, [self.batch(JUL)]), {})
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        self.assertEqual(ledger._drift_map(AUG, [self.batch(AUG)]), {})
        self.assertEqual(ledger._drift_map(JUL, [self.batch(JUL)]), {})


# ---------------------------------------------------------------------------
# Never in two batches
# ---------------------------------------------------------------------------

class NeverPaidTwiceTests(CarryBase):

    def test_reopening_its_own_payout_does_not_take_it_back(self):
        """July is withdrawn and re-generated AFTER August carried the
        policy. It stays August's; July re-foots on its own member only."""
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        invoices.withdraw_batch(JUL, self.p.id, actor=self.fin)
        invoices.generate_batch(JUL, self.p.id, actor=self.fin)
        self.j2.refresh_from_db()
        self.assertEqual(self.j2.payout_batch_id, self.batch(AUG).id)
        self.assertEqual(_members(self.batch(JUL)), {self.j1.id})
        self.assertEqual(self.batch(JUL).total_net_payable,
                         Decimal('11600.00'))
        self.assertEqual(self.batch(AUG).total_net_payable,
                         Decimal('8120.00'))
        for cycle in (JUL, AUG):
            self.assertIsNone(invoices.build_detail(
                cycle, self.p.id, self.fin)['drift_reason'])

    def test_a_payout_that_can_still_be_re_footed_keeps_its_own_policy(self):
        """Withdrawn BEFORE anything carried it: the policy is July's
        again, August does not offer it, and July's re-generate takes it."""
        invoices.withdraw_batch(JUL, self.p.id, actor=self.fin)
        self.assertEqual(payout_carry.sheet(AUG, self.p.id).carried, [])
        self.assertIsNotNone(invoices.build_detail(
            JUL, self.p.id, self.fin)['drift_reason'])
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        self.assertEqual(_members(self.batch(AUG)), {self.a1.id})
        invoices.generate_batch(JUL, self.p.id, actor=self.fin)
        self.assertEqual(_members(self.batch(JUL)),
                         {self.j1.id, self.j2.id})
        self.assertEqual(self.batch(JUL).total_net_payable,
                         Decimal('17400.00'))

    def test_the_first_later_payout_generated_takes_it_and_only_that_one(self):
        sep = models.IngestionBatch.objects.create(
            cycle_month=SEP, source=models.PolicySource.UPLOAD)
        s1 = _chain_record(self.policy('SEP-1', sep), '1000.00')
        # Offered on both later payouts until one is generated...
        self.assertEqual(len(payout_carry.sheet(AUG, self.p.id).carried), 1)
        self.assertEqual(len(payout_carry.sheet(SEP, self.p.id).carried), 1)
        invoices.generate_batch(SEP, self.p.id, actor=self.fin)
        self.assertEqual(_members(self.batch(SEP)), {s1.id, self.j2.id})
        # ...and then on that one alone.
        self.assertEqual(payout_carry.sheet(AUG, self.p.id).carried, [])
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        self.assertEqual(_members(self.batch(AUG)), {self.a1.id})
        self.assertEqual(self.batch(AUG).total_net_payable,
                         Decimal('2320.00'))

    def test_the_link_refuses_a_record_another_payout_took_first(self):
        """The belt under the selection: even if a sheet were handed a
        record that is already another batch's member (a race, a bug), the
        generate links nothing and writes nothing."""
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        invoices.withdraw_batch(JUL, self.p.id, actor=self.fin)
        real = payout_carry.sheet

        def doctored(cycle, partner_id, lock=False):
            sheet = real(cycle, partner_id, lock=lock)
            if cycle == JUL:
                sheet.payable.append(sheet.left.pop())
            return sheet

        audits = models.AuditLog.objects.filter(
            action='payout_batch_generated').count()
        with mock.patch.object(payout_carry, 'sheet', doctored):
            with self.assertRaises(ValueError) as ctx:
                invoices.generate_batch(JUL, self.p.id, actor=self.fin)
        self.assertIn('another payout took one of them first',
                      str(ctx.exception))
        self.j2.refresh_from_db()
        self.assertEqual(self.j2.payout_batch_id, self.batch(AUG).id)
        self.assertEqual(self.batch(JUL).total_net_payable,
                         Decimal('11600.00'))
        self.assertEqual(models.AuditLog.objects.filter(
            action='payout_batch_generated').count(), audits)


# ---------------------------------------------------------------------------
# Rule 4: a carried record is judged by its OWN month
# ---------------------------------------------------------------------------

class OwnMonthRenewalHoldTests(CarryBase):

    def _renewal(self, no, batch, partner, gross):
        return _chain_record(
            self.policy(no, batch, partner=partner, plan_type='Renewal'),
            gross)

    def _fresh(self, no, batch, partner, gross):
        return _chain_record(
            self.policy(no, batch, partner=partner, plan_type='Fresh'),
            gross)

    def test_a_carried_FRESH_policy_does_not_defeat_the_paying_months_hold(self):
        """THE PAYING DIRECTION. August is renewal-only, so its renewals are
        halved. A Fresh policy carried from July must not switch that off."""
        partner = make_partner('Fresh Carried Partner', gst=True,
                               tds_basis=models.TdsBasis.ORGANISATION)
        f1 = self._fresh('F-JUL-1', self.jul, partner, '4000.00')
        f2 = self._fresh('F-JUL-2', self.jul, partner, '2000.00')
        make_item(f1, self.run, models.MatchResult.MATCHED)
        item = _hold(f2, self.run)
        self.close_july(partner, f1)
        _release(item)
        _sign(f2)
        r1 = self._renewal('R-AUG-1', self.aug, partner, '10000.00')
        r2 = self._renewal('R-AUG-2', self.aug, partner, '5000.00')

        sheet = payout_carry.sheet(AUG, partner.id)
        self.assertEqual([r.id for r in sheet.carried], [f2.id])
        self.assertEqual(set(sheet.hold_plan()), {r1.id, r2.id})
        invoices.generate_batch(AUG, partner.id, actor=self.fin)
        batch = self.batch(AUG, partner)
        # Halved renewals 5,000 + 2,500, the carried Fresh 2,000 in full.
        self.assertEqual(batch.total_gross_referral, Decimal('9500.00'))
        self.assertEqual(batch.total_net_payable, Decimal('11020.00'))
        self.assertEqual(
            set(models.CommissionHold.objects.filter(batch=batch)
                .values_list('record_id', flat=True)), {r1.id, r2.id})

    def test_a_carried_RENEWAL_is_halved_by_its_own_months_rule(self):
        """July was renewal-only for this partner. August has a Fresh
        policy, so August's own renewal is paid in full - and the renewal
        carried from July is still halved."""
        partner = make_partner('Renewal Carried Partner', gst=True,
                               tds_basis=models.TdsBasis.ORGANISATION)
        j1 = self._renewal('R-JUL-1', self.jul, partner, '10000.00')
        j2 = self._renewal('R-JUL-2', self.jul, partner, '6000.00')
        make_item(j1, self.run, models.MatchResult.MATCHED)
        item = _hold(j2, self.run)
        self.close_july(partner, j1)
        self.assertEqual(self.batch(JUL, partner).total_gross_referral,
                         Decimal('5000.00'))
        _release(item)
        _sign(j2)
        fresh = self._fresh('F-AUG-1', self.aug, partner, '1000.00')
        own = self._renewal('R-AUG-1', self.aug, partner, '2000.00')

        sheet = payout_carry.sheet(AUG, partner.id)
        self.assertEqual(set(sheet.hold_plan()), {j2.id})
        invoices.generate_batch(AUG, partner.id, actor=self.fin)
        batch = self.batch(AUG, partner)
        # Fresh 1,000 + own renewal 2,000 in full + carried renewal 3,000.
        self.assertEqual(batch.total_gross_referral, Decimal('6000.00'))
        hold = models.CommissionHold.objects.get(record=j2)
        self.assertEqual(hold.batch_id, batch.id)
        self.assertEqual(hold.held_amount, Decimal('3000.00'))
        self.assertFalse(models.CommissionHold.objects.filter(
            record__in=[fresh, own]).exists())
        # The waiting figure on July's drawer was already the halved one.
        self.assertEqual(self.batch(JUL, partner).total_gross_referral,
                         Decimal('5000.00'))

    def test_the_waiting_figure_is_the_one_its_own_month_will_pay(self):
        partner = make_partner('Waiting Half Partner', gst=True,
                               tds_basis=models.TdsBasis.ORGANISATION)
        j1 = self._renewal('W-JUL-1', self.jul, partner, '10000.00')
        j2 = self._renewal('W-JUL-2', self.jul, partner, '6000.00')
        make_item(j1, self.run, models.MatchResult.MATCHED)
        item = _hold(j2, self.run)
        self.close_july(partner, j1)
        _release(item)
        block = invoices.build_detail(JUL, partner.id,
                                      self.fin)['carried_forward']
        # Half of 6,000 gross: 3,000 + 540 GST - 60 TDS.
        self.assertEqual(block['net'], '3480.00')

    def test_a_late_released_FRESH_policy_still_counts_on_its_own_sheet(self):
        """July was footed with a held Fresh policy on the sheet, so its
        renewal was paid in full. Releasing that Fresh policy late moves it
        to the next payout - it must not make closed July read as if its
        renewal should have been halved."""
        partner = make_partner('Mixed July Partner', gst=True,
                               tds_basis=models.TdsBasis.ORGANISATION)
        ren = self._renewal('M-JUL-R', self.jul, partner, '10000.00')
        fresh = self._fresh('M-JUL-F', self.jul, partner, '4000.00')
        make_item(ren, self.run, models.MatchResult.MATCHED)
        item = _hold(fresh, self.run)
        self.close_july(partner, ren)
        self.assertEqual(self.batch(JUL, partner).total_gross_referral,
                         Decimal('10000.00'))
        _release(item)
        _sign(fresh)
        detail = invoices.build_detail(JUL, partner.id, self.fin)
        self.assertIsNone(detail['drift_reason'])
        self.assertIsNone(detail['renewal_hold'])
        self.assertEqual(
            ledger._drift_map(JUL, [self.batch(JUL, partner)]), {})


# ---------------------------------------------------------------------------
# Rule 4: reconciliation coverage is the record's own
# ---------------------------------------------------------------------------

class CarriedCoverageTests(CarryBase):

    def setUp(self):
        super().setUp()
        gate_on = mock.patch.object(
            invoices, 'REQUIRE_RECONCILED_TO_GENERATE', True)
        gate_on.start()
        self.addCleanup(gate_on.stop)

    def _reconcile_august(self, *records):
        run = models.ReconciliationRun.objects.create(
            cycle_month=AUG, status=models.ReconciliationRunStatus.RECONCILED)
        for r in records:
            make_item(r, run, models.MatchResult.MATCHED)

    def test_a_released_policy_is_covered_by_its_own_reconciliation(self):
        """JUL-2 was evaluated by July's run and released. August's run
        never saw it - and need not."""
        self._reconcile_august(self.a1)
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        self.assertEqual(_members(self.batch(AUG)),
                         {self.a1.id, self.j2.id})

    def test_this_months_own_policy_still_needs_this_months_run(self):
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        self.assertIn('Reconcile first', str(ctx.exception))
        self.assertFalse(models.PayoutBatch.objects.filter(month=AUG).exists())

    def test_a_carried_policy_nothing_ever_reconciled_is_refused(self):
        """A July policy priced after July closed and never reconciled is
        the LEAST-checked money on the sheet. It is named and refused."""
        late = make_hold_record(self.policy('JUL-3', self.jul))
        late.status = models.CommissionStatus.APPROVED
        late.hold_reason = ''
        late.rate_used = Decimal('18')
        late.gross_referral = Decimal('1000.00')
        late.gst_amount = Decimal('180.00')
        late.final_referral = Decimal('1180.00')
        late.tds_pct = Decimal('2')
        late.tds_amount = Decimal('20.00')
        late.net_payable = Decimal('1160.00')
        late.save()
        self._reconcile_august(self.a1)
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        self.assertIn('JUL-3', str(ctx.exception))
        self.assertIn('never evaluated', str(ctx.exception))
        self.assertFalse(models.PayoutBatch.objects.filter(month=AUG).exists())

    def test_a_payout_of_carried_policies_alone_does_not_wait_on_this_month(self):
        """A partner with nothing new in August: its carried policy was
        reconciled in July, and August has no run at all."""
        partner = make_partner('Nothing New Partner', gst=True,
                               tds_basis=models.TdsBasis.ORGANISATION)
        q1 = _chain_record(self.policy('Q-JUL-1', self.jul, partner),
                           '3000.00')
        q2 = _chain_record(self.policy('Q-JUL-2', self.jul, partner),
                           '1000.00')
        make_item(q1, self.run, models.MatchResult.MATCHED)
        item = _hold(q2, self.run)
        self.close_july(partner, q1)
        _release(item)
        _sign(q2)
        invoices.generate_batch(AUG, partner.id, actor=self.fin)
        self.assertEqual(_members(self.batch(AUG, partner)), {q2.id})


# ---------------------------------------------------------------------------
# Rule 5: a policy the next sheet lists again is held back, not paid twice
# ---------------------------------------------------------------------------

class RelistedPolicyTests(CarryBase):

    def _relist(self, batch, partner=None, no='jul-2 ', customer='Respelt'):
        """The same insurer and policy number on a later sheet - different
        casing and spacing, a different customer spelling and date, so
        ingestion's de-duplication key does NOT catch it."""
        policy = self.policy(no, batch, partner=partner, customer=customer,
                             issue_date=date(2026, 8, 9))
        self.assertNotEqual(policy.dedup_key, self.j2.policy.dedup_key)
        return _chain_record(policy, '3000.00')

    def test_it_is_held_back_and_the_later_row_is_the_one_that_pays(self):
        twin = self._relist(self.aug)
        sheet = payout_carry.sheet(AUG, self.p.id)
        self.assertEqual(sheet.carried, [])
        self.assertEqual([r.id for r, _why in sheet.held_back], [self.j2.id])
        detail = invoices.build_detail(AUG, self.p.id, self.fin)
        self.assertEqual(detail['carried_in']['held_back'][0]['policy_no'],
                         'JUL-2')
        why = detail['carried_in']['held_back'][0]['reason']
        self.assertIn('August 2026 sheet lists the same policy number', why)
        self.assertIn('carry_distinct', why)
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        self.assertEqual(_members(self.batch(AUG)), {self.a1.id, twin.id})
        self.j2.refresh_from_db()
        self.assertIsNone(self.j2.payout_batch_id)
        # Its own payout says why it is still waiting.
        left = invoices.build_detail(JUL, self.p.id,
                                     self.fin)['carried_forward']['rows'][0]
        self.assertEqual(left['state'], 'waiting')
        self.assertIn('is not carried', left['reason'])

    def test_a_relist_under_another_partner_holds_it_back_too(self):
        other = make_partner('Other Partner', gst=True,
                             tds_basis=models.TdsBasis.ORGANISATION)
        self._relist(self.aug, partner=other)
        self.assertEqual(payout_carry.sheet(AUG, self.p.id).carried, [])
        self.assertEqual(payout_carry.sheet(AUG, other.id).carried, [])

    def test_finance_recording_they_are_two_policies_lets_it_carry(self):
        self._relist(self.aug)
        policy_facts.confirm(self.j2.policy, policy_facts.CARRY_DISTINCT,
                             'Pooja 2026-10-05: a separate top-up', self.fin)
        sheet = payout_carry.sheet(AUG, self.p.id)
        self.assertEqual([r.id for r in sheet.carried], [self.j2.id])
        self.assertEqual(sheet.held_back, [])
        # ...and clearing the fact holds it back again.
        policy_facts.clear(models.Policy.objects.get(pk=self.j2.policy_id),
                           policy_facts.CARRY_DISTINCT, self.fin)
        self.assertEqual(payout_carry.sheet(AUG, self.p.id).carried, [])

    def test_a_rejected_relist_does_not_hold_it_back(self):
        twin = self._relist(self.aug)
        twin.status = models.CommissionStatus.REJECTED
        twin.rate_used = twin.gross_referral = twin.gst_amount = None
        twin.final_referral = twin.tds_pct = twin.tds_amount = None
        twin.net_payable = None
        twin.save()
        self.assertEqual(
            [r.id for r in payout_carry.sheet(AUG, self.p.id).carried],
            [self.j2.id])

    def test_another_number_and_the_same_number_in_its_own_month_do_not(self):
        """Controls: only a LATER sheet carrying THIS number holds it back.
        A same-number policy in its OWN month is the D-27 shape - two
        policies, kept separate - and is itself a late July policy here, so
        it carries beside JUL-2 rather than blocking it."""
        self._relist(self.aug, no='JUL-22')          # a different number
        same_month = self._relist(self.jul, customer='Twin')
        sheet = payout_carry.sheet(AUG, self.p.id)
        self.assertEqual(sheet.held_back, [])
        self.assertEqual({r.id for r in sheet.carried},
                         {self.j2.id, same_month.id})

    def test_a_relist_that_arrives_after_the_carry_makes_the_batch_stale(self):
        """Generated with the carried policy, then the August file lists it
        again: the batch is loudly out of step, staging is refused, and a
        re-generate drops the carried one."""
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        twin = self._relist(self.aug)
        _sign(self.a1, twin)
        self.assertIsNotNone(invoices.build_detail(
            AUG, self.p.id, self.fin)['drift_reason'])
        with self.assertRaises(ValueError):
            invoices.stage_batch(AUG, self.p.id, actor=self.fin)
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        self.assertEqual(_members(self.batch(AUG)), {self.a1.id, twin.id})

    def test_with_nothing_else_payable_the_refusal_says_why(self):
        partner = make_partner('Only Held Back Partner', gst=True,
                               tds_basis=models.TdsBasis.ORGANISATION)
        q1 = _chain_record(self.policy('HB-JUL-1', self.jul, partner),
                           '3000.00')
        q2 = _chain_record(self.policy('HB-JUL-2', self.jul, partner),
                           '1000.00')
        make_item(q1, self.run, models.MatchResult.MATCHED)
        item = _hold(q2, self.run)
        self.close_july(partner, q1)
        _release(item)
        _sign(q2)
        self._relist(self.aug, no='HB-JUL-2')
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(AUG, partner.id, actor=self.fin)
        self.assertIn('HB-JUL-2', str(ctx.exception))
        self.assertIn('is not carried', str(ctx.exception))
        detail = invoices.build_detail(AUG, partner.id, self.fin)
        self.assertFalse(detail['can_generate'])
        self.assertIn('is not carried', detail['generate_blocked_reason'])


# ---------------------------------------------------------------------------
# A partner with nothing new, and a month with no business
# ---------------------------------------------------------------------------

class NextPayoutRowTests(CarryBase):

    def setUp(self):
        super().setUp()
        self.q = make_partner('Nothing New Partner', gst=True,
                              tds_basis=models.TdsBasis.ORGANISATION)
        self.q1 = _chain_record(self.policy('Q-JUL-1', self.jul, self.q),
                                '3000.00')
        self.q2 = _chain_record(self.policy('Q-JUL-2', self.jul, self.q),
                                '1000.00')
        make_item(self.q1, self.run, models.MatchResult.MATCHED)
        item = _hold(self.q2, self.run)
        self.close_july(self.q, self.q1)
        _release(item)
        _sign(self.q2)

    def test_a_partner_with_nothing_new_still_gets_a_payout_row(self):
        row = next((r for r in invoices.build_index(AUG)['rows']
                    if r['partner_id'] == self.q.id), None)
        self.assertIsNotNone(row, 'the carried policy needs a payout row')
        self.assertEqual(row['status'], invoices.NOT_GENERATED)
        self.assertEqual(row['policies'], 1)
        self.assertEqual(row['net_payable'], '1160.00')
        self.assertTrue(row['can_generate'])
        invoices.generate_batch(AUG, self.q.id, actor=self.fin)
        batch = self.batch(AUG, self.q)
        self.assertEqual(_members(batch), {self.q2.id})
        self.assertEqual(batch.total_net_payable, Decimal('1160.00'))
        mis = invoices.partner_mis_document(AUG, self.q.id)
        self.assertEqual(mis['rows'][0]['carried']['label'],
                         'Carried from July 2026')

    def test_a_month_with_no_business_of_its_own_takes_nothing(self):
        """September's closure file is not loaded. Generating - and
        closing - a September payout now would push September's own
        business out of September when it arrives."""
        self.assertEqual(invoices.build_index(SEP)['rows'], [])
        self.assertEqual(payout_carry.sheet(SEP, self.q.id).carried, [])
        with self.assertRaises(ValueError):
            invoices.generate_batch(SEP, self.q.id, actor=self.fin)
        self.assertFalse(models.PayoutBatch.objects.filter(month=SEP).exists())

    def test_an_earlier_month_never_takes_a_later_months_policy(self):
        jun = date(2026, 6, 1)
        models.IngestionBatch.objects.create(
            cycle_month=jun, source=models.PolicySource.UPLOAD)
        self.assertEqual(payout_carry.sheet(jun, self.q.id).carried, [])
        self.assertEqual(payout_carry.sheet(JUL, self.q.id).carried, [])

    def test_a_held_or_unpriced_policy_is_never_carried(self):
        """Controls: only a PAYABLE record in no batch carries."""
        still = _chain_record(self.policy('Q-JUL-3', self.jul, self.q),
                              '500.00')
        _hold(still, self.run)                       # hold never released
        make_hold_record(self.policy('Q-JUL-4', self.jul, self.q))
        self.assertEqual(
            [r.id for r in payout_carry.sheet(AUG, self.q.id).carried],
            [self.q2.id])


# ---------------------------------------------------------------------------
# It is visible while it waits: the Pending Payout report and the dashboard
# ---------------------------------------------------------------------------

class WaitingIsVisibleTests(CarryBase):

    def test_the_pending_payout_report_lists_it_with_what_it_waits_for(self):
        from core import reports
        report = reports.build_report(reports.PENDING_PAYOUT, JUL)
        rows = [r for r in report['rows']
                if r['cells']['policy_no'] == 'JUL-2']
        self.assertEqual(len(rows), 1)
        self.assertEqual(rows[0]['status'], 'reconciled')
        self.assertEqual(rows[0]['cells']['withheld'], '5800.00')
        self.assertIn("waiting for the partner's next payout",
                      rows[0]['cells']['reason'])
        self.assertEqual(report['totals']['withheld'], '5800.00')
        # A partner filter that excludes it excludes the row.
        other = reports.build_report(reports.PENDING_PAYOUT, JUL,
                                     {'partner': 'Nobody'})
        self.assertEqual(other['rows'], [])

    def test_the_dashboard_counts_it_and_puts_it_first(self):
        from core import dashboard
        payload = dashboard.build_dashboard(JUL)
        self.assertEqual(payload['kpis']['waiting_payout'],
                         {'count': 1, 'amount': '5800.00'})
        first = payload['needs_attention']['items'][0]
        self.assertEqual(first['policy_no'], 'JUL-2')
        self.assertIn("waiting for the partner's next payout",
                      first['reason'])
        self.assertEqual(payload['needs_attention']['total'], 1)

    def test_it_leaves_both_once_a_payout_carries_it(self):
        from core import dashboard, reports
        invoices.generate_batch(AUG, self.p.id, actor=self.fin)
        report = reports.build_report(reports.PENDING_PAYOUT, JUL)
        self.assertEqual(report['rows'], [])
        payload = dashboard.build_dashboard(JUL)
        self.assertEqual(payload['kpis']['waiting_payout'],
                         {'count': 0, 'amount': None})
        self.assertEqual(payload['needs_attention']['total'], 0)


# ---------------------------------------------------------------------------
# It does not ask the database once per waiting policy
# ---------------------------------------------------------------------------

class CarryReadsOncePerCycleTests(CarryBase):
    """The real July book has dozens of late releases per cycle. The index,
    the dashboard and the report ask "is this number listed again?" of all
    of them - in ONE read, however many there are."""

    def _more_late_releases(self, n):
        for i in range(n):
            rec = _chain_record(self.policy('JUL-L%d' % i, self.jul),
                                '1000.00')
            make_item(rec, self.run, models.MatchResult.MATCHED)
            _sign(rec)

    def _count(self, fn):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as ctx:
            fn()
        return len(ctx)

    def test_the_next_months_index_holds_its_query_count(self):
        small = self._count(lambda: invoices.build_index(AUG))
        self._more_late_releases(6)
        self.assertEqual(
            len(payout_carry.sheet(AUG, self.p.id).carried), 7)
        self.assertEqual(self._count(lambda: invoices.build_index(AUG)),
                         small)

    def test_the_waiting_list_holds_its_query_count(self):
        small = self._count(lambda: payout_carry.waiting_rows(JUL))
        self._more_late_releases(6)
        self.assertEqual(len(payout_carry.waiting_rows(JUL)), 7)
        self.assertEqual(
            self._count(lambda: payout_carry.waiting_rows(JUL)), small)
