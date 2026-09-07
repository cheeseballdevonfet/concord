"""M7 Reports & MIS tests (spec UI_STRUCTURE screen 9). Runs in the preship gate.

Proves the six read-only reports + their .xlsx exports:
  - the picker index + filter facets;
  - Partner Payout MIS foots gross + GST - TDS = net over the PAYABLE set only
    (a held / mismatched figure is never folded in);
  - Insurance Company Commission compares out vs in + margin and leaves an
    unreceived insurer figure a dash (never assumed);
  - Pending Payout ages the exceptions into the Dashboard buckets and shows a
    dash (never a number) for a no-computable-figure motor row;
  - Error Report separates MIS mismatch / commission loss (out >= in) / duplicate
    and names each reason;
  - GST & TDS charges GST only to registered partners;
  - Recovery Amount reads core.recoveries (GAP-S5a R1 / D-61, s107 follow-on
    35): an empty TABLE for a cycle with no cancellations - never the old
    BLOCKED panel - and exportable like every other report;
  - report TOTALS are the Python-summed Decimals (never a DB Sum());
  - the Master Payout export is the 36-column A1b contract and a held record's
    computed-money columns carry the HOLD marker, never a number.

Fixtures are SYNTHETIC; no client data and no blessed figure is recomputed - the
report service imports core.payouts / core.dashboard, never engine.py (seam (a)).
"""
import io
from datetime import date
from decimal import Decimal

import openpyxl
from rest_framework.test import APITestCase
from unittest import mock

from core import approvals, dashboard, models, reports, reports_export
from core.tests_recon import (make_hold_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)
APR = date(2026, 4, 1)


from core.tests_seam_imports import assert_no_engine_import


class ReportsTestBase(APITestCase):
    """A rich JUL cycle: two partners (one GST-registered organisation, one
    non-registered individual) x two insurers, with a reconciled payable, an
    unreconciled payable, a premium mismatch, an out>=in loss, a not-found hold,
    a motor calc-HOLD and a duplicate ingestion row."""

    def setUp(self):
        self.user = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.user)
        self.insA = make_insurer('Insurer A General Insurance Ltd')
        self.insB = make_insurer('Insurer B General Insurance Ltd')
        self.p_org = make_partner('Org Partner', gst=True,
                                  tds_basis=models.TdsBasis.ORGANISATION)
        self.p_ind = make_partner('Ind Partner', gst=False,
                                  tds_basis=models.TdsBasis.INDIVIDUAL)
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.run = models.ReconciliationRun.objects.create(cycle_month=JUL)

        # PAYABLE: org, reconciled clean (settled with an insurer figure).
        self.pp1 = self._payable(self._policy('PP1', self.p_org, self.insA),
                                 gross='10000.00', gst='1800.00', tds='200.00')
        self._item(self.pp1, models.MatchResult.MATCHED, incoming='12000.00',
                   premium_matched=True, iexceeds=True)
        # PAYABLE: ind, calculated but not yet reconciled (awaiting insurer MIS).
        self.pp2 = self._payable(self._policy('PP2', self.p_ind, self.insA),
                                 gross='5000.00', gst='0.00', tds='50.00')
        # MISMATCH: org, premium variance, held from APR (ages into 90+).
        self.mm1 = self._payable(self._policy('MM1', self.p_org, self.insB,
                                              product=models.ProductLine.LIFE),
                                 gross='8000.00', gst='1440.00', tds='160.00')
        self._item(self.mm1, models.MatchResult.MISMATCH, incoming='11000.00',
                   premium_matched=False, iexceeds=True, premium_variance='1500.00',
                   payout_hold=True, hold_state=models.HoldState.OPEN,
                   first_held=APR, reason='Premium variance vs insurer MIS.')
        # LOSS: ind, incoming <= outgoing (out>=in), held this cycle.
        self.loss1 = self._payable(self._policy('LOSS1', self.p_ind, self.insB,
                                                product=models.ProductLine.SME),
                                   gross='9000.00', gst='0.00', tds='90.00')
        self._item(self.loss1, models.MatchResult.MISMATCH,
                   incoming=str(Decimal('8910.00') - Decimal('200.00')),
                   margin='-200.00', iexceeds=False, premium_matched=True,
                   payout_hold=True, hold_state=models.HoldState.OPEN,
                   first_held=JUL, reason='Insurer commission does not exceed payout.')
        # NOT_FOUND: org, no insurer MIS row (pending due to non-receipt).
        self.nf1 = self._payable(self._policy('NF1', self.p_org, self.insA),
                                 gross='3000.00', gst='540.00', tds='60.00')
        self._item(self.nf1, models.MatchResult.NOT_FOUND, incoming=None,
                   payout_hold=True, hold_state=models.HoldState.OPEN,
                   first_held=JUL, reason='No insurer MIS row found.')
        # MOTOR calc HOLD: no computable figure (NULL money).
        self.mot = make_hold_record(
            self._policy('MOT1', self.p_ind, self.insB,
                         product=models.ProductLine.MOTOR))
        # DUPLICATE ingestion row (Error Report).
        models.IngestionRow.objects.create(
            batch=self.batch, source_row_number=7, policy_no='DUP1',
            partner_raw='Org Partner', insurer_raw=self.insA.canonical_name,
            product=models.ProductLine.HEALTH,
            status=models.IngestionRowStatus.DUPLICATE,
            reason='Duplicate of an existing policy.')

    # -- factories -------------------------------------------------------
    def _policy(self, no, partner, insurer, product=None):
        return make_policy(partner, insurer, policy_no=no,
                           net_premium='100000.00', product=product,
                           batch=self.batch)

    def _payable(self, policy, gross, gst, tds):
        """A CALCULATED record whose net foots gross + GST - TDS exactly."""
        g, x, t = Decimal(gross), Decimal(gst), Decimal(tds)
        return models.CommissionRecord.objects.create(
            policy=policy, status=models.CommissionStatus.CALCULATED,
            rate_used=Decimal('20'), gross_referral=g, gst_amount=x,
            final_referral=g + x, tds_pct=Decimal('2'), tds_amount=t,
            net_payable=g + x - t)

    def _item(self, record, match_result, incoming='5000.00', margin=None,
              premium_matched=None, iexceeds=None, premium_variance=None,
              payout_hold=False, hold_state='', first_held=None, reason=''):
        inc = None if incoming is None else Decimal(incoming)
        out = record.net_payable
        if margin is not None:
            marg = Decimal(margin)
        elif inc is not None and out is not None:
            marg = inc - out
        else:
            marg = None
        return models.ReconciliationItem.objects.create(
            commission_record=record, run=self.run, cycle_month=JUL,
            match_result=match_result, outgoing_basis='net_payable',
            outgoing_commission=out, incoming_commission=inc,
            commission_margin=marg, incoming_exceeds_outgoing=iexceeds,
            premium_matched=premium_matched,
            premium_variance=(None if premium_variance is None
                              else Decimal(premium_variance)),
            payout_hold=payout_hold, hold_state=hold_state,
            first_held_cycle=first_held,
            hold_reason=reason)

    def _get(self, key, **params):
        qs = '&'.join('%s=%s' % (k, v) for k, v in params.items())
        url = '/api/reports/%s/?cycle=2026-07%s' % (key, ('&' + qs) if qs else '')
        resp = self.client.get(url)
        return resp

    def _rows_by(self, payload, col):
        return {r['cells'][col]: r for r in payload['rows']}


class ReportIndexTests(ReportsTestBase):
    def test_requires_auth(self):
        self.client.force_authenticate(None)
        self.assertIn(self.client.get('/api/reports/').status_code, (401, 403))

    def test_index_lists_every_registered_report_and_the_facets(self):
        data = self.client.get('/api/reports/?cycle=2026-07').data
        keys = [r['key'] for r in data['reports']]
        # Derived, not a hardcoded count: the picker IS the registry, so a
        # new report must never need this number edited (it did, once - the
        # W-1 sweep tripped a literal 6 here, which is the check working).
        self.assertEqual(keys, reports.REPORT_KEYS)
        # All six BRD reports are still present (the W-1 sweep is a
        # money-safety report, additional to them - never a replacement).
        for brd in (reports.PARTNER_PAYOUT, reports.INSURER_COMMISSION,
                    reports.PENDING_PAYOUT, reports.ERROR_REPORT,
                    reports.GST_TDS, reports.RECOVERY):
            self.assertIn(brd, keys)
        # Facets over the whole cycle scope.
        self.assertEqual(set(data['facets']['partners']),
                         {'Org Partner', 'Ind Partner'})
        self.assertIn(self.insA.canonical_name, data['facets']['insurers'])
        prod_values = {p['value'] for p in data['facets']['products']}
        self.assertTrue({'HEALTH', 'LIFE', 'SME', 'MOTOR'} <= prod_values)


class PartnerPayoutTests(ReportsTestBase):
    def test_requires_auth(self):
        self.client.force_authenticate(None)
        self.assertIn(self._get('partner-payout').status_code, (401, 403))

    def test_per_partner_payable_totals_foot_exactly(self):
        payload = self._get('partner-payout').data
        rows = self._rows_by(payload, 'partner')
        # Only the PAYABLE records (PP1 org, PP2 ind) - the held / mismatch rows
        # are excluded.
        self.assertEqual(set(rows), {'Org Partner', 'Ind Partner'})
        org = rows['Org Partner']['cells']
        self.assertEqual(org['policies'], 1)
        self.assertEqual(Decimal(org['gross']), Decimal('10000.00'))
        self.assertEqual(Decimal(org['gst']), Decimal('1800.00'))
        self.assertEqual(Decimal(org['net']), Decimal('11600.00'))
        # net = gross + GST - TDS at the row level.
        self.assertEqual(Decimal(org['net']),
                         Decimal(org['gross']) + Decimal(org['gst'])
                         - Decimal(org['tds']))

    def test_totals_are_python_sum_of_rows(self):
        payload = self._get('partner-payout').data
        t = payload['totals']
        self.assertEqual(t['policies'], 2)
        self.assertEqual(Decimal(t['gross']), Decimal('15000.00'))
        self.assertEqual(Decimal(t['gst']), Decimal('1800.00'))
        self.assertEqual(Decimal(t['tds']), Decimal('250.00'))
        self.assertEqual(Decimal(t['net']), Decimal('16550.00'))
        # Grand total foots exactly (foot-to-the-paise; Python-summed).
        self.assertEqual(Decimal(t['net']),
                         Decimal(t['gross']) + Decimal(t['gst'])
                         - Decimal(t['tds']))


class InsurerCommissionTests(ReportsTestBase):
    def test_settled_out_in_margin_and_awaiting(self):
        payload = self._get('insurer-commission').data
        rows = self._rows_by(payload, 'insurer')
        a = rows[self.insA.canonical_name]['cells']
        # Insurer A: PP1 reconciled (settled) + PP2 & NF1 awaiting an MIS figure.
        self.assertEqual(a['policies'], 1)
        self.assertEqual(Decimal(a['out']), Decimal('11600.00'))
        self.assertEqual(Decimal(a['incoming']), Decimal('12000.00'))
        self.assertEqual(Decimal(a['margin']), Decimal('400.00'))
        self.assertEqual(a['awaiting'], 2)

    def test_unreceived_insurer_figure_is_dash_never_assumed(self):
        # An insurer with only awaiting policies shows dashes (None), not a 0.
        lonely = make_insurer('Lonely Insurer Ltd')
        self._payable(self._policy('AW1', self.p_ind, lonely),
                      gross='1000.00', gst='0.00', tds='10.00')
        rows = self._rows_by(self._get('insurer-commission').data, 'insurer')
        cell = rows[lonely.canonical_name]['cells']
        self.assertIsNone(cell['out'])
        self.assertIsNone(cell['incoming'])
        self.assertIsNone(cell['margin'])
        self.assertEqual(cell['awaiting'], 1)


class PendingPayoutTests(ReportsTestBase):
    def test_exceptions_listed_with_aging_and_status(self):
        payload = self._get('pending-payout').data
        rows = self._rows_by(payload, 'policy_no')
        # The exception set: MM1 + LOSS1 (mismatch) + NF1 (DR-1 pending -
        # awaiting insurer) + MOT1 (calc hold). A Pending-Payout report lists
        # all three exception classes; each carries its own softer/loud status.
        self.assertEqual(set(rows), {'MM1', 'LOSS1', 'NF1', 'MOT1'})
        self.assertEqual(rows['MM1']['status'], 'mismatch')
        self.assertEqual(rows['NF1']['status'], 'pending')
        # MM1 was first held in APR -> the 90+ bucket; LOSS1 this cycle -> 0-30.
        self.assertEqual(rows['MM1']['cells']['aged'], '90+')
        self.assertEqual(rows['LOSS1']['cells']['aged'], '0-30')

    def test_motor_no_figure_row_is_dash_never_a_number(self):
        rows = self._rows_by(self._get('pending-payout').data, 'policy_no')
        # NO SILENT WRONG PAYOUT: the motor calc-HOLD has no computable figure.
        self.assertIsNone(rows['MOT1']['cells']['withheld'])
        self.assertEqual(rows['MOT1']['status'], 'hold')

    def test_aging_reuses_dashboard_buckets(self):
        payload = self._get('pending-payout').data
        labels = [b['bucket'] for b in payload['aging']]
        self.assertEqual(labels, ['0-30', '31-60', '61-90', '90+'])
        self.assertEqual(labels, list(dashboard.AGING_BUCKETS))
        by = {b['bucket']: b for b in payload['aging']}
        self.assertEqual(by['90+']['count'], 1)     # MM1
        self.assertEqual(by['0-30']['count'], 3)     # LOSS1, NF1, MOT1

    # F-9b (s107 follow-on 37): the labels are ONE tuple. A new bucket
    # scheme declared on the dashboard reaches the report with no second
    # list to update - before this the report re-typed the four labels and
    # a fifth from _bucket KeyError'd it.
    def test_a_new_bucket_reaches_the_report_without_a_second_list(self):
        five = ('0-7', '8-30', '31-60', '61-90', '90+')

        def bucket(age_days):
            if age_days <= 7:
                return five[0]
            if age_days <= 30:
                return five[1]
            if age_days <= 60:
                return five[2]
            if age_days <= 90:
                return five[3]
            return five[4]

        with mock.patch.object(dashboard, 'AGING_BUCKETS', five), \
                mock.patch.object(dashboard, '_bucket', bucket):
            payload = self._get('pending-payout').data
        labels = [b['bucket'] for b in payload['aging']]
        self.assertEqual(labels, list(five))
        by = {b['bucket']: b for b in payload['aging']}
        self.assertEqual(by['90+']['count'], 1)     # MM1, unchanged
        self.assertEqual(sum(b['count'] for b in payload['aging']), 4)


class HoldReasonDisplayTests(ReportsTestBase):
    """AUD-D1-004: stored hold reasons carry internal enum tokens (a
    bracketed ResolveHoldCategory prefix + TYPE_1 / HEALTH grid-key
    fragments). Client-facing render surfaces must show plain words; the
    STORED reason is the source of truth and never changes, and the payout
    drawer keeps it verbatim on purpose (provenance)."""

    # The audit's observed Pending-Payout cell, verbatim (AUD-D1-004).
    RAW = ('[VERSION] No active referral-grid rate for product=HEALTH '
           'segment=Individual insurer=Care Health Insurance Ltd '
           'partner_type=TYPE_1 on-or-before 2026-07-01.')

    def _held_with_raw_reason(self):
        rec = make_hold_record(self._policy('HR1', self.p_ind, self.insA))
        rec.hold_reason = self.RAW
        rec.save(update_fields=['hold_reason'])
        return rec

    def test_pending_payout_reason_is_plain_language(self):
        rec = self._held_with_raw_reason()
        payload = self._get('pending-payout').data
        reason = self._rows_by(payload, 'policy_no')['HR1']['cells']['reason']
        self.assertNotIn('[VERSION]', reason)
        self.assertNotIn('TYPE_1', reason)
        self.assertNotIn('HEALTH', reason)          # the raw token
        self.assertIn('Regular', reason)            # the client's own word
        self.assertIn('product=Health', reason)     # label swapped in place
        # Collateral check: the insurer NAME passes through untouched.
        self.assertIn('Care Health Insurance Ltd', reason)
        # The prefix strip leaves the sentence, not a leading bracket.
        self.assertTrue(reason.startswith('No active'))
        # And the STORED reason is unchanged (display-only fix).
        rec.refresh_from_db()
        self.assertEqual(rec.hold_reason, self.RAW)

    def test_quoted_source_spellings_are_never_rewritten(self):
        """s87 REVIEW FIND: the token swap was unanchored, so an ALL-CAPS
        source spelling quoted VERBATIM in a reason ('STAR HEALTH ALLIED')
        was silently re-cased - misquoting the exact string the operator is
        being asked to fix. Only a 'key=TOKEN' grid-key fragment is a
        token; everything else is content."""
        from core import payouts
        quoted = ("Unresolved insurer 'STAR HEALTH ALLIED' - add it to the "
                  "insurer master or an alias, then re-ingest.")
        self.assertEqual(payouts.humanize_hold_reason(quoted), quoted)
        # ... while the real grid-key fragments still humanise.
        self.assertEqual(
            payouts.humanize_hold_reason(
                '[DIMENSION] rate for product=HEALTH partner_type=TYPE_1.'),
            'rate for product=Health partner_type=Regular.')

    def test_the_tds_basis_and_transaction_tokens_humanise_too(self):
        """AUD-D1-004's residual, closed s107 follow-on 57. Measured on the
        real held records, these two families still printed raw onto the
        SAME client-facing cells this humaniser exists for: 'No TDS %
        configured for tds_basis=ORGANISATION', and 'business_type=
        PORTABILITY' inside the grid-key fragment a resolver hold quotes."""
        from core import payouts
        self.assertEqual(
            payouts.humanize_hold_reason(
                'No TDS % configured for tds_basis=ORGANISATION on-or-before '
                '2025-07-03.'),
            'No TDS % configured for tds_basis=Organisation on-or-before '
            '2025-07-03.')
        self.assertEqual(
            payouts.humanize_hold_reason(
                'Grid cell (business_type=PORTABILITY|rate_row=ROW_ICICI)'),
            'Grid cell (business_type=Portability|rate_row=ROW_ICICI)')

    def test_a_grid_row_token_is_left_verbatim(self):
        """THE CONTROL for the test above. A ROW_ token is an IDENTIFIER -
        the operator needs it exactly as stored to find the row in the book
        - so it must survive the same pass that rewrites the others."""
        from core import payouts
        for token in ('ROW_ICICI', 'ROW_HDFC_OPTIMA_SECURE', 'IFFCO_TOKIO'):
            self.assertIn(token, payouts.humanize_hold_reason(
                'rate_row=%s could not be resolved' % token))

    def test_the_transaction_vocabulary_prints_as_words_not_a_list(self):
        """The transaction gate names the whole vocabulary by printing
        list(normalize.TRANSACTION_TYPES), which reaches a client-facing
        cell as a Python list repr. It is rewritten here rather than at the
        source because the source is inside the frozen compute region and a
        cosmetic string is not worth a re-bless."""
        from core import normalize, payouts
        raw = ("Unrecognised transaction/plan type 'Top Up' - not one of %s "
               "(GAP-S1h)" % list(normalize.TRANSACTION_TYPES))
        out = payouts.humanize_hold_reason(raw)
        self.assertNotIn('[', out)
        self.assertNotIn("'FRESH'", out)
        self.assertIn('Fresh, Portability, Renewal or Code change', out)

    def test_the_word_list_is_derived_from_the_single_source(self):
        """A second hand-written list would be free to drift. Adding a
        member to normalize.TRANSACTION_TYPES must put it in the sentence
        with no other edit."""
        from core import normalize, payouts
        for value in normalize.TRANSACTION_TYPES:
            word = value.replace('_', ' ').capitalize()
            self.assertIn(word, payouts._TRANSACTION_LIST_WORDS, value)
        self.assertEqual(payouts._TRANSACTION_LIST_WORDS.count(' or '), 1)

    def test_partner_type_display_words_match_the_wire_vocabulary(self):
        # The display words are the CLIENT's vocabulary (their API's
        # partner_type field). Machine-pin them to vendor_sync's wire map
        # so the two can never drift apart silently.
        from core import normalize, payouts, vendor_sync
        self.assertEqual(set(payouts._PARTNER_TYPE_DISPLAY),
                         set(models.PartnerType))
        for member, word in payouts._PARTNER_TYPE_DISPLAY.items():
            self.assertEqual(
                vendor_sync._WIRE_PARTNER_TYPES[
                    normalize.normalize_name(word)],
                member, word)


class ErrorReportTests(ReportsTestBase):
    def test_mismatch_loss_and_duplicate_each_named(self):
        payload = self._get('error-report').data
        by_policy = {r['cells']['policy_no']: r['cells'] for r in payload['rows']}
        self.assertEqual(by_policy['MM1']['type'], 'MIS mismatch')
        self.assertEqual(by_policy['LOSS1']['type'], 'Commission loss (out >= in)')
        self.assertEqual(by_policy['DUP1']['type'], 'Duplicate policy')
        # NF1 (not-found) is a PENDING payout, not an error - never listed here.
        self.assertNotIn('NF1', by_policy)
        # Each error carries a reason.
        self.assertTrue(all(r['cells']['detail'] for r in payload['rows']))


class GstTdsTests(ReportsTestBase):
    def test_gst_only_for_registered_partner(self):
        rows = self._rows_by(self._get('gst-tds').data, 'partner')
        org = rows['Org Partner']['cells']
        ind = rows['Ind Partner']['cells']
        self.assertEqual(org['gst_registered'], 'Yes')
        self.assertEqual(Decimal(org['gst']), Decimal('1800.00'))
        self.assertEqual(ind['gst_registered'], 'No')
        self.assertEqual(Decimal(ind['gst']), Decimal('0.00'))
        self.assertEqual(org['tds_basis'], 'Organisation')


class RecoveryTests(ReportsTestBase):
    """RECALIBRATED 2026-09-06 (GAP-S5a R1 / D-61). These two used to pin
    the BLOCKED state and its export refusal - the honest shape while the
    report had no data home. It has one now (core.recoveries), so the honest
    empty state is an empty TABLE with the report's own note, and the
    export path is the same as every other report's. The per-row behaviour
    is pinned in tests_recoveries."""

    def test_recovery_is_an_empty_table_not_blocked(self):
        payload = self._get('recovery').data
        self.assertEqual(payload['rows'], [])
        self.assertIsNone(payload['blocked'])
        self.assertTrue(payload['columns'])
        self.assertIn('paid_net', {c['key'] for c in payload['columns']})
        self.assertIn('never re-priced', payload['note'])
        self.assertIsNone(payload['totals']['paid_net'])

    def test_recovery_exports_like_every_other_report(self):
        resp = self.client.get('/api/reports/recovery/export/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        self.assertIn('spreadsheet', resp['Content-Type'])

    def test_unknown_report_is_404(self):
        self.assertEqual(self._get('no-such-report').status_code, 404)


class FilterTests(ReportsTestBase):
    def test_partner_filter_narrows_rows(self):
        rows = self._rows_by(
            self._get('partner-payout', partner='Org Partner').data, 'partner')
        self.assertEqual(set(rows), {'Org Partner'})

    def test_product_filter_scopes_pending(self):
        rows = self._rows_by(
            self._get('pending-payout', product='MOTOR').data, 'policy_no')
        self.assertEqual(set(rows), {'MOT1'})


class ExportTests(ReportsTestBase):
    def _load(self, resp):
        self.assertEqual(resp.status_code, 200)
        self.assertIn('spreadsheetml', resp['Content-Type'])
        return openpyxl.load_workbook(io.BytesIO(resp.content))

    def test_report_xlsx_has_headers_and_python_totals(self):
        resp = self.client.get('/api/reports/partner-payout/export/?cycle=2026-07')
        ws = self._load(resp).active
        # Header row is row 4; the totals row carries "All partners".
        headers = [c.value for c in ws[4]]
        self.assertIn('Net payable', headers)
        col = headers.index('Net payable') + 1
        cells = [str(ws.cell(row=r, column=1).value) for r in range(5, ws.max_row + 1)]
        self.assertIn('All partners', cells)
        total_r = 5 + cells.index('All partners')
        self.assertEqual(round(float(ws.cell(row=total_r, column=col).value), 2),
                         16550.00)

    def test_master_payout_export_is_36_columns_with_hold_marker(self):
        self.assertEqual(len(reports_export.MASTER_PAYOUT_COLUMNS), 36)
        resp = self.client.get(
            '/api/reports/master-payout/export/?cycle=2026-07')
        ws = self._load(resp).active
        headers = [c.value for c in ws[4]]
        self.assertEqual(len(headers), 36)
        self.assertEqual(headers[2], 'Customer Name')   # anchor col C
        self.assertEqual(headers[17], 'PPT')            # anchor col R
        pol_col = headers.index('Policy No.') + 1
        net_col = headers.index('Net Payable') + 1
        by_policy = {}
        for r in range(5, ws.max_row + 1):
            by_policy[ws.cell(row=r, column=pol_col).value] = r
        # The motor calc-HOLD's Net Payable is the HOLD marker, never a number.
        self.assertEqual(ws.cell(row=by_policy['MOT1'], column=net_col).value,
                         reports_export.HOLD_MARKER)
        # A payable row carries the real number.
        self.assertEqual(round(float(ws.cell(row=by_policy['PP1'],
                                             column=net_col).value), 2), 11600.00)

    def test_master_payout_export_says_when_a_rate_is_an_edit_or_a_rule(self):
        # s102 follow-on 3: the export's 'Rate Grid' column read the grid
        # label beside an EDITed rate exactly as beside the grid's own
        # figure, while every screen had said "EDITED at <step>, was <x>"
        # since follow-on 2. Same two server verdicts, same column, no
        # column added (the contract stays 36 wide).
        ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        approvals.enqueue(self.pp1, actor=ops)
        # The engine's own shape at 18% on Rs 1,00,000 (GST 18%, TDS 2%).
        approvals.decide(
            self.pp1, ops, models.ApprovalDecision.EDIT,
            comment='her sheet figure for this case',
            edits={'rate_used': '18', 'gross_referral': '15254.24',
                   'gst_amount': '2745.76', 'final_referral': '18000.00',
                   'tds_pct': '2', 'tds_amount': '305.08',
                   'net_payable': '17694.92'})
        self.pp2.applied_rules = {'rules': [{
            'role': 'terminal', 'id': 0, 'code': 'SAAS_PORTABILITY_5',
            'outcome': str(models.RateRuleOutcome.FORCE_RATE), 'value': '5'}]}
        self.pp2.save(update_fields=['applied_rules'])
        resp = self.client.get(
            '/api/reports/master-payout/export/?cycle=2026-07')
        ws = self._load(resp).active
        headers = [c.value for c in ws[4]]
        self.assertEqual(len(headers), 36)
        pol_col = headers.index('Policy No.') + 1
        grid_col = headers.index('Rate Grid') + 1
        rate_col = headers.index('Rate %') + 1
        by_policy = {ws.cell(row=r, column=pol_col).value: r
                     for r in range(5, ws.max_row + 1)}
        edited = ws.cell(row=by_policy['PP1'], column=grid_col).value
        self.assertIn('EDITED at %s, was 20%%'
                      % models.ApprovalStep.OPERATIONS.label, edited)
        self.assertEqual(
            ws.cell(row=by_policy['PP1'], column=rate_col).value, 18.0)
        self.assertIn('by rule SAAS_PORTABILITY_5',
                      ws.cell(row=by_policy['PP2'], column=grid_col).value)
        # An untouched record's column carries neither word.
        untouched = ws.cell(row=by_policy['NF1'], column=grid_col).value or ''
        self.assertNotIn('EDITED', untouched)
        self.assertNotIn('by rule', untouched)


class SeamTests(ReportsTestBase):
    def test_report_service_does_not_import_engine(self):
        # The read services compute NO money and never recompute a blessed
        # figure - engine.py is deliberately not imported (seam (a) untouched).
        # RECALIBRATED s107 follow-on 48 (AUD-A2-003 / AUD-A2-006).
        # This body used to be `assertNotIn('engine', vars(...))`, which
        # by Python import semantics catches ONLY the `from core import
        # engine` spelling - `from core.engine import X`, `import
        # core.engine`, an `as` alias and any function-local import all
        # load engine.py and left it green. NO ASSERTION WAS DROPPED: the
        # count fell because both moved into assert_no_engine_import,
        # which makes the SAME name-binding assertion AND an AST walk over
        # every import statement at any depth. The helper's own behaviour
        # - that it catches all five spellings, flags calc_runs (which
        # imports the engine by design), and does not fire on innocent
        # imports - is pinned in tests_seam_imports.
        assert_no_engine_import(self, reports, reports_export)
