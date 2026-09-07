"""Dashboard HTTP surface tests (spec UI_STRUCTURE screen 2). Runs in the
preship gate.

Proves the read-only aggregate endpoint: it stays behind the IsAuthenticated
default, scopes to a cycle, and - the load-bearing invariant - NEVER folds a
HELD / motor / withheld figure into a payable total (NO SILENT WRONG PAYOUT). A
held record rolls up as an on-hold COUNT with its amount surfaced separately; the
hero derivation Gross + GST - TDS = Net stays exact over the payable set; and a
trend against a missing prior cycle is null, never fabricated.

Fixtures are SYNTHETIC; no client data and no blessed figure is recomputed
(engine.py untouched, seam (a)). Aggregation only - core.dashboard imports
core.payouts for the composite status, never engine.py.
"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APITestCase

from core import models
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy)
from core.tests_api_payouts import make_hold_record, make_item

JUL = date(2026, 7, 1)
JUN = date(2026, 6, 1)


class DashboardApiTests(APITestCase):
    def setUp(self):
        self.user = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.user)
        self.ins = make_insurer()
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.run = models.ReconciliationRun.objects.create(cycle_month=JUL)

    def _policy(self, no, partner=None, insurer=None, product=None, batch=None):
        return make_policy(partner or self.partner, insurer or self.ins,
                           policy_no=no, net_premium='100000.00',
                           product=product, batch=batch or self.batch)

    def _get(self, cycle='2026-07'):
        resp = self.client.get('/api/dashboard/?cycle=%s' % cycle)
        self.assertEqual(resp.status_code, 200)
        return resp.data

    # -- auth ------------------------------------------------------------
    def test_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/dashboard/?cycle=2026-07')
        self.assertIn(resp.status_code, (401, 403))

    # -- payable totals --------------------------------------------------
    def test_net_payable_sums_only_payable_set(self):
        make_calc_record(self._policy('R1'), net_payable='1000.00')   # calculated
        rec = make_calc_record(self._policy('R2'), net_payable='2000.00')
        make_item(rec, self.run, models.MatchResult.MATCHED)          # reconciled
        make_hold_record(self._policy('H1'))                          # calc HOLD
        k = self._get()['kpis']
        # 1000 + 2000; the held record contributes nothing to the payable total.
        self.assertEqual(Decimal(k['net_payable']), Decimal('3000.00'))
        self.assertEqual(k['payable_count'], 2)

    def test_held_motor_counts_but_never_folds_into_payable(self):
        make_hold_record(
            self._policy('MOT', product=models.ProductLine.MOTOR),
            reason='Motor OD/TP basis awaiting sign-off.')
        k = self._get()['kpis']
        # NO SILENT WRONG PAYOUT: a motor calc-HOLD carries NULL money -> it is
        # counted, never summed.
        self.assertEqual(Decimal(k['net_payable']), Decimal('0'))
        self.assertEqual(k['on_hold']['count'], 1)
        self.assertEqual(k['on_hold']['no_figure_count'], 1)
        self.assertEqual(Decimal(k['on_hold']['amount']), Decimal('0'))

    def test_mismatch_withheld_amount_in_on_hold_not_in_net(self):
        rec = make_calc_record(self._policy('MM'), net_payable='1500.00')
        make_item(rec, self.run, models.MatchResult.MISMATCH,
                  hold_state=models.HoldState.OPEN, payout_hold=True)
        k = self._get()['kpis']
        # A mismatch has a computed figure, but it is WITHHELD: it belongs to the
        # on-hold rollup, never the payable net.
        self.assertEqual(Decimal(k['net_payable']), Decimal('0'))
        self.assertEqual(k['on_hold']['count'], 1)
        self.assertEqual(k['on_hold']['mismatch_count'], 1)
        self.assertEqual(k['on_hold']['no_figure_count'], 0)
        self.assertEqual(Decimal(k['on_hold']['amount']), Decimal('1500.00'))

    def test_hero_derivation_gross_plus_gst_minus_tds_equals_net(self):
        # A record with a non-zero GST so the derivation is a real check.
        models.CommissionRecord.objects.create(
            policy=self._policy('D1'), status=models.CommissionStatus.CALCULATED,
            rate_used=Decimal('20'),
            gross_referral=Decimal('2000.00'), gst_amount=Decimal('360.00'),
            final_referral=Decimal('2360.00'), tds_pct=Decimal('2'),
            tds_amount=Decimal('40.00'), net_payable=Decimal('2320.00'))
        k = self._get()['kpis']
        self.assertEqual(
            Decimal(k['gross_referral']) + Decimal(k['gst'])
            - Decimal(k['tds']),
            Decimal(k['net_payable']))
        self.assertEqual(Decimal(k['net_payable']), Decimal('2320.00'))

    def test_reconciled_tile_counts_reconciled_only(self):
        rec = make_calc_record(self._policy('OK'), net_payable='900.00')
        make_item(rec, self.run, models.MatchResult.MATCHED)
        make_calc_record(self._policy('CALC'), net_payable='800.00')  # calculated
        k = self._get()['kpis']
        self.assertEqual(k['reconciled']['count'], 1)
        self.assertEqual(Decimal(k['reconciled']['amount']), Decimal('900.00'))

    def test_partners_cleared_vs_total(self):
        p2 = make_partner(name='Beta Partners')
        rec = make_calc_record(self._policy('A1'), net_payable='1000.00')
        make_item(rec, self.run, models.MatchResult.MATCHED)          # cleared
        make_hold_record(self._policy('B1', partner=p2))              # not cleared
        k = self._get()['kpis']
        self.assertEqual(k['partners']['total'], 2)
        self.assertEqual(k['partners']['cleared'], 1)

    # -- charts ----------------------------------------------------------
    def test_payout_by_partner_ranked_desc(self):
        p2 = make_partner(name='Beta Partners')
        make_calc_record(self._policy('A1'), net_payable='500.00')
        make_calc_record(self._policy('B1', partner=p2), net_payable='4000.00')
        rows = self._get()['payout_by_partner']
        self.assertEqual(rows[0]['partner'], 'Beta Partners')
        self.assertEqual(Decimal(rows[0]['amount']), Decimal('4000.00'))
        self.assertGreaterEqual(len(rows), 2)

    def test_commission_by_insurer_shares(self):
        ins2 = make_insurer(canonical='Beta General Insurance Ltd')
        make_calc_record(self._policy('A1'), gross_referral='3000.00',
                         net_payable='3000.00')
        make_calc_record(self._policy('B1', insurer=ins2),
                         gross_referral='1000.00', net_payable='1000.00')
        c = self._get()['commission_by_insurer']
        self.assertEqual(Decimal(c['total_gross']), Decimal('4000.00'))
        self.assertEqual(c['slices'][0]['insurer'], self.ins.canonical_name)
        self.assertEqual(c['slices'][0]['share'], 75.0)

    def test_hold_aging_current_cycle_is_0_30(self):
        rec = make_calc_record(self._policy('NF'), net_payable='700.00')
        models.ReconciliationItem.objects.create(
            commission_record=rec, run=self.run, cycle_month=JUL,
            match_result=models.MatchResult.NOT_FOUND, payout_hold=True,
            hold_state=models.HoldState.OPEN, first_held_cycle=JUL,
            outgoing_basis='net_payable')
        aging = {b['bucket']: b for b in self._get()['hold_aging']}
        self.assertEqual(aging['0-30']['count'], 1)
        self.assertEqual(Decimal(aging['0-30']['amount']), Decimal('700.00'))
        self.assertEqual(aging['90+']['count'], 0)

    def test_hold_aging_excludes_rejected_record(self):
        # A record on an OPEN recon hold that is later REJECTED in the approval
        # chain keeps a stale OPEN item (reject does not supersede it). A killed
        # record is never a pending payout: it must not inflate the aging chart
        # (consistency with the cycle-scoped KPIs, which drop REJECTED).
        rec = make_calc_record(self._policy('REJH'), net_payable='700.00')
        models.ReconciliationItem.objects.create(
            commission_record=rec, run=self.run, cycle_month=JUL,
            match_result=models.MatchResult.MISMATCH, payout_hold=True,
            hold_state=models.HoldState.OPEN, first_held_cycle=JUL,
            outgoing_basis='net_payable')
        rec.status = models.CommissionStatus.REJECTED
        rec.save(update_fields=['status'])
        aging = {b['bucket']: b for b in self._get()['hold_aging']}
        self.assertEqual(aging['0-30']['count'], 0)
        self.assertEqual(Decimal(aging['0-30']['amount']), Decimal('0'))

    # -- needs attention -------------------------------------------------
    def test_needs_attention_lists_exceptions_and_approvals(self):
        make_hold_record(self._policy('H1'), reason='No rate-grid row resolves.')
        rec = make_calc_record(self._policy('MM'))
        item = make_item(rec, self.run, models.MatchResult.MISMATCH,
                         hold_state=models.HoldState.OPEN, payout_hold=True)
        # Real recon always writes a reason on a held item; mirror that.
        item.hold_reason = 'Reconciliation mismatch: premium differs.'
        item.save(update_fields=['hold_reason'])
        # A record in-flight in the approval chain.
        inflight = make_calc_record(self._policy('AP'))
        inflight.current_step = models.ApprovalStep.RELEASE
        inflight.save(update_fields=['current_step'])
        na = self._get()['needs_attention']
        self.assertEqual(na['total'], 2)                 # hold + mismatch
        kinds = {i['kind'] for i in na['items']}
        self.assertEqual(kinds, {'hold', 'mismatch'})
        self.assertTrue(all(i['reason'] for i in na['items']))
        self.assertEqual(na['approvals']['count'], 1)
        self.assertEqual(na['approvals']['steps'][0]['step'],
                         models.ApprovalStep.RELEASE)

    # -- trends ----------------------------------------------------------
    def test_trends_null_without_prior_cycle(self):
        make_calc_record(self._policy('R1'), net_payable='1000.00')
        d = self._get()
        self.assertEqual(d['prior_cycle'], '2026-06')
        # s107 follow-on 48 (AUD-A2-004 site 3): all() over an empty dict is
        # True, so `trends: {}` - the shape a broken projection returns -
        # used to pass. The KEYS are the contract; only their values are
        # null without a prior cycle.
        self.assertTrue(d['trends'], 'trends must carry its keys, not {}')
        self.assertEqual(
            set(d['trends']),
            set(self._get(cycle='2026-07')['trends']),
            'the same keys with and without a prior cycle - a trend that '
            'disappears reads as "no change"')
        self.assertTrue(all(v is None for v in d['trends'].values()))

    def test_trends_computed_with_prior_cycle(self):
        prior_batch = models.IngestionBatch.objects.create(
            cycle_month=JUN, source=models.PolicySource.UPLOAD)
        make_calc_record(
            make_policy(self.partner, self.ins, policy_no='OLD',
                        net_premium='100000.00', batch=prior_batch),
            net_payable='1000.00')
        make_calc_record(self._policy('NEW'), net_payable='2000.00')
        d = self._get()
        # JUL 2000 vs JUN 1000 -> +100.0%.
        self.assertEqual(d['trends']['net_payable'], 100.0)

    def test_net_payable_series_reflects_cycles_with_data(self):
        prior_batch = models.IngestionBatch.objects.create(
            cycle_month=JUN, source=models.PolicySource.UPLOAD)
        make_calc_record(
            make_policy(self.partner, self.ins, policy_no='OLD',
                        net_premium='100000.00', batch=prior_batch),
            net_payable='1000.00')
        make_calc_record(self._policy('NEW'), net_payable='2000.00')
        series = self._get()['net_payable_series']
        self.assertEqual([p['cycle'] for p in series], ['2026-06', '2026-07'])
        self.assertEqual(Decimal(series[-1]['net_payable']), Decimal('2000.00'))

    # -- scope + empties -------------------------------------------------
    def test_rejected_record_excluded(self):
        rec = make_calc_record(self._policy('REJ'), net_payable='1000.00')
        rec.status = models.CommissionStatus.REJECTED
        rec.save(update_fields=['status'])
        k = self._get()['kpis']
        self.assertEqual(Decimal(k['net_payable']), Decimal('0'))
        self.assertEqual(k['payable_count'], 0)

    def test_empty_cycle_has_data_false(self):
        d = self._get('2026-05')
        self.assertFalse(d['has_data'])
        self.assertEqual(Decimal(d['kpis']['net_payable']), Decimal('0'))
        self.assertEqual(d['payout_by_partner'], [])
        self.assertEqual(d['needs_attention']['total'], 0)
