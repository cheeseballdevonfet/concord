"""SPRINT_PAYOUT_GUARDS slice 3 - the hold-aware aggregates. Preship gate.

THE DEFECT: reports.py and dashboard.py referenced payout_holds / CommissionHold
NOWHERE. They summed the raw stored net_payable while invoices.py applies the
E7 50/50 renewal hold, so a held health renewal showed its FULL amount on the
Partner Payout MIS report and the Dashboard payable KPI while the actual payout
was half. Two numbers, one name.

THE FIX: every payable aggregate now foots from the SAME per-record
contribution invoices._totals uses (payout_holds.contribution - the paid-half
figures for a held record, the stored figures otherwise), so one number means
one thing everywhere.

AND THE REFUSAL CASE, which is the part that could have gone silently wrong:
derive_holds RAISES when the rule fires but RENEWAL_HOLD_PCT is unconfigured
(exactly today's state). A dashboard cannot 500 on that, and it must not fall
back to the full figure either - that is the overstatement this slice exists to
remove. So a partner whose plan REFUSES has no statable payable figure: its
records leave the payable totals and roll up as ON HOLD, with the refusal
sentence surfaced verbatim in the needs-attention feed. Dropping money silently
would be the other half of the same sin, so it is counted where a reader sees
it.

Fixtures are SYNTHETIC (the E7 renewal-only shape, reused from
tests_payout_holds); no client data, and no blessed figure is recomputed.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import dashboard, models, payout_holds, payouts, reports
from core.tests_payout_holds import (JUL, RenewalOnlyPartnerBase,
                                     _chain_record, _renewal_policy,
                                     _seed_config)
from core.tests_recon import make_insurer, make_partner, make_policy


def _partner_row(payload, name):
    return next(r for r in payload['rows'] if r['cells']['partner'] == name)


class PlansForScopeTests(RenewalOnlyPartnerBase):
    """payout_holds.plans_for_scope: ONE derivation pass over a whole cycle,
    grouped by partner, so every read surface shares the invoices service's
    plan instead of inventing its own."""

    def _scope(self):
        records = list(payouts.scope_for_cycle(JUL))
        payable = [r for r in records
                   if payouts.display_status(r) in dashboard.PAYABLE_STATUSES
                   and r.net_payable is not None]
        return records, payable

    def test_configured_hold_yields_a_split_per_candidate(self):
        _seed_config(hold_pct='50', hold_from=JUL)
        records, payable = self._scope()
        plan, blocked = payout_holds.plans_for_scope(JUL, records, payable)
        self.assertEqual(set(plan), {self.r1.id, self.r2.id})
        self.assertEqual(blocked, {})
        self.assertEqual(plan[self.r1.id].paid_gross, Decimal('5000.00'))
        self.assertEqual(plan[self.r1.id].held_gross, Decimal('5000.00'))

    def test_a_refusal_is_reported_per_partner_not_raised(self):
        _seed_config(hold_pct=None)
        records, payable = self._scope()
        plan, blocked = payout_holds.plans_for_scope(JUL, records, payable)
        self.assertEqual(plan, {})
        self.assertIn(self.partner.id, blocked)
        self.assertIn('RENEWAL_HOLD_PCT', blocked[self.partner.id])

    def test_one_partners_refusal_never_poisons_another(self):
        """The whole point of per-partner isolation: an unconfigured hold for
        one partner must not blank the cycle."""
        _seed_config(hold_pct=None)
        other = make_partner('Ordinary Partner', gst=False,
                             tds_basis=models.TdsBasis.INDIVIDUAL)
        rec = _chain_record(
            make_policy(other, self.ins, policy_no='ORD1',
                        net_premium='100000.00', batch=self.batch),
            gross='4000.00', gst_registered=False)
        records, payable = self._scope()
        plan, blocked = payout_holds.plans_for_scope(JUL, records, payable)
        self.assertEqual(list(blocked), [self.partner.id])
        self.assertNotIn(rec.id, plan)          # nothing held for the ordinary one
        self.assertNotIn(other.id, blocked)     # and nothing blocked either


class DashboardHoldAwareTests(RenewalOnlyPartnerBase):
    """The Dashboard's payable KPIs foot to what is actually paid."""

    def test_kpis_state_the_paid_half_not_the_full_gross(self):
        _seed_config(hold_pct='50', hold_from=JUL)
        kpis = dashboard.build_dashboard(JUL)['kpis']
        # Full chain would be 15000 / 2700 / 300 / 17400 - the numbers the
        # dashboard used to print while invoices paid 7500 / 1350 / 150 / 8700.
        self.assertEqual(kpis['gross_referral'], '7500.00')
        self.assertEqual(kpis['gst'], '1350.00')
        self.assertEqual(kpis['tds'], '150.00')
        self.assertEqual(kpis['net_payable'], '8700.00')

    def test_the_withheld_half_is_surfaced_never_just_missing(self):
        _seed_config(hold_pct='50', hold_from=JUL)
        kpis = dashboard.build_dashboard(JUL)['kpis']
        self.assertEqual(kpis['renewal_hold']['count'], 2)
        self.assertEqual(kpis['renewal_hold']['held_amount'], '7500.00')

    def test_charts_and_series_use_the_same_contribution(self):
        _seed_config(hold_pct='50', hold_from=JUL)
        data = dashboard.build_dashboard(JUL)
        self.assertEqual(data['payout_by_partner'][0]['amount'], '8700.00')
        self.assertEqual(data['commission_by_insurer']['total_gross'],
                         '7500.00')
        self.assertEqual(data['net_payable_series'][-1]['net_payable'],
                         '8700.00')

    def test_an_unconfigured_hold_holds_the_money_instead_of_overstating(self):
        _seed_config(hold_pct=None)
        data = dashboard.build_dashboard(JUL)
        kpis = data['kpis']
        # NOT 17400: the rule fires and no percentage is configured, so there
        # is no defensible payable figure for this partner.
        self.assertEqual(kpis['net_payable'], '0')
        self.assertEqual(kpis['payable_count'], 0)
        # And NOT silently dropped either - it rolls up as on-hold money.
        self.assertEqual(kpis['on_hold']['count'], 2)
        self.assertEqual(kpis['on_hold']['amount'], '17400.00')

    def test_the_refusal_reason_reaches_the_needs_attention_feed(self):
        _seed_config(hold_pct=None)
        data = dashboard.build_dashboard(JUL)
        items = data['needs_attention']['items']
        self.assertEqual(len(items), 2)
        self.assertIn('RENEWAL_HOLD_PCT', items[0]['reason'])
        self.assertEqual(items[0]['partner'], self.partner.name)

    def test_a_cycle_with_no_holds_is_byte_identical(self):
        """The regression pin: an ordinary partner's figures must not move."""
        other = make_partner('Ordinary Partner', gst=False,
                             tds_basis=models.TdsBasis.INDIVIDUAL)
        _chain_record(
            make_policy(other, self.ins, policy_no='ORD1',
                        net_premium='100000.00',
                        batch=models.IngestionBatch.objects.create(
                            cycle_month=date(2026, 6, 1),
                            source=models.PolicySource.UPLOAD)),
            gross='4000.00', gst_registered=False)
        kpis = dashboard.build_dashboard(date(2026, 6, 1))['kpis']
        self.assertEqual(kpis['gross_referral'], '4000.00')
        self.assertEqual(kpis['net_payable'], '3920.00')
        self.assertIsNone(kpis['renewal_hold']['held_amount'])


class ReportsHoldAwareTests(RenewalOnlyPartnerBase):
    """The Partner Payout MIS + GST/TDS reports state the paid figures."""

    def test_partner_payout_states_the_paid_half_and_names_the_withheld(self):
        _seed_config(hold_pct='50', hold_from=JUL)
        payload = reports.build_report(reports.PARTNER_PAYOUT, JUL)
        row = _partner_row(payload, self.partner.name)
        self.assertEqual(row['cells']['gross'], '7500.00')
        self.assertEqual(row['cells']['gst'], '1350.00')
        self.assertEqual(row['cells']['tds'], '150.00')
        self.assertEqual(row['cells']['net'], '8700.00')
        self.assertEqual(row['cells']['withheld'], '7500.00')
        self.assertEqual(payload['totals']['net'], '8700.00')
        self.assertEqual(payload['totals']['withheld'], '7500.00')

    def test_the_withheld_column_exists_for_every_reader(self):
        keys = [c['key'] for c in
                reports.build_report(reports.PARTNER_PAYOUT, JUL)['columns']]
        self.assertIn('withheld', keys)

    def test_gst_tds_taxable_base_is_the_paid_half(self):
        _seed_config(hold_pct='50', hold_from=JUL)
        payload = reports.build_report(reports.GST_TDS, JUL)
        row = _partner_row(payload, self.partner.name)
        self.assertEqual(row['cells']['taxable'], '7500.00')
        self.assertEqual(row['cells']['gst'], '1350.00')
        self.assertEqual(row['cells']['tds'], '150.00')

    def test_a_refused_partner_shows_dashes_and_the_note_says_why(self):
        _seed_config(hold_pct=None)
        payload = reports.build_report(reports.PARTNER_PAYOUT, JUL)
        row = _partner_row(payload, self.partner.name)
        for key in ('gross', 'gst', 'tds', 'net', 'withheld'):
            self.assertIsNone(row['cells'][key],
                              'expected a dash for %s' % key)
        self.assertIn('RENEWAL_HOLD_PCT', payload['note'])
        # The grand total never folds in a figure the rule forbids.
        self.assertEqual(payload['totals']['net'], '0')

    def test_a_refused_partner_is_dashed_on_gst_tds_too(self):
        _seed_config(hold_pct=None)
        payload = reports.build_report(reports.GST_TDS, JUL)
        row = _partner_row(payload, self.partner.name)
        for key in ('taxable', 'gst', 'tds'):
            self.assertIsNone(row['cells'][key])

    def test_reports_still_import_no_engine(self):
        self.assertNotIn('engine', dir(reports))


class ApiShapeTests(RenewalOnlyPartnerBase):
    """The dashboard endpoint serves the new rollup (the UI mirrors it)."""

    def test_dashboard_endpoint_carries_the_renewal_hold_rollup(self):
        _seed_config(hold_pct='50', hold_from=JUL)
        user = models.User.objects.create_user(
            'holdaware', password='x', role=models.Role.FINANCE)
        self.client.force_login(user)
        resp = self.client.get('/api/dashboard/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['kpis']['renewal_hold'],
                         {'count': 2, 'held_amount': '7500.00'})


class InsurerReportUnaffectedTests(TestCase):
    """The insurer-commission report compares RECONCILED insurer figures, not
    partner payouts - the hold does not belong in it. Pinned so a later reader
    does not 'fix' it into the wrong number."""

    def test_insurer_report_reads_reconciliation_items_only(self):
        payload = reports.build_report(reports.INSURER_COMMISSION, JUL)
        self.assertEqual(payload['rows'], [])
        self.assertNotIn('withheld',
                         [c['key'] for c in payload['columns']])


class BlockedNoteTests(RenewalOnlyPartnerBase):
    """Adversarial-review finding (s88): the note printed ONE partner's reason
    for every blocked partner. Two partners can refuse for different causes and
    the remedies differ, so each is named with its own."""

    def test_two_partners_refusing_differently_each_get_their_own_reason(self):
        _seed_config(hold_pct='50', hold_from=JUL)
        # Partner A refuses because its policies carry no date to resolve the
        # paid half's GST at.
        for policy in models.Policy.objects.filter(partner=self.partner):
            policy.issue_date = None
            policy.start_date = None
            policy.save(update_fields=['issue_date', 'start_date'])
        # Partner B refuses for a DIFFERENT reason: its stored chain no longer
        # re-derives (the consistency belt). Same table, different remedy.
        other = make_partner('Second Renewal Partner', gst=True,
                             tds_basis=models.TdsBasis.ORGANISATION)
        rec = _chain_record(
            _renewal_policy(other, self.ins, 'REN9', self.batch),
            gross='2000.00')
        rec.gst_amount = Decimal('999.00')
        rec.save(update_fields=['gst_amount'])

        note = reports.build_report(reports.PARTNER_PAYOUT, JUL)['note']
        self.assertIn('2 partner(s)', note)
        self.assertIn(self.partner.name, note)
        self.assertIn(other.name, note)
        # Both distinct reasons present - not one printed over the other.
        self.assertIn('no issue/start date', note)
        self.assertIn('paisa', note)
