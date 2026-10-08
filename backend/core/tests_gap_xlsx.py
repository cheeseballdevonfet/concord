"""GAP-XLSX-1 (finance, 2026-10-08): the gap analysis - what Concord pays a
partner against what the insurer paid - downloads as Excel WITH its policies.

The Insurer report already compared the two per insurer and already
exported. What was missing is the line-by-line view: the export now carries
a second sheet, one line per policy, so a margin on the summary can be
traced to the policies behind it.

Pinned here: the sheet exists, lists every policy in scope once, carries the
STORED figures (never a re-computation), leaves a figure that is not there
EMPTY (never 0), and the summary sheet is exactly what it was.
"""
import io
from decimal import Decimal

import openpyxl

from core import models, reports
from core.tests_reports import ReportsTestBase


class TheDetailTable(ReportsTestBase):
    def detail(self, **params):
        return self._get('insurer-commission', **params).data['detail']

    def test_every_policy_in_scope_is_listed_once(self):
        d = self.detail()
        self.assertEqual(d['title'], 'Policies')
        self.assertEqual(sorted(r['cells']['policy_no'] for r in d['rows']),
                         ['LOSS1', 'MM1', 'MOT1', 'NF1', 'PP1', 'PP2'])
        self.assertEqual([c['label'] for c in d['columns']],
                         ['Insurer', 'Partner', 'Policy no.', 'Product',
                          'Net premium', 'Referral out', 'Commission in',
                          'Margin', 'Statement check', 'Payout hold',
                          'Reason'])

    def row(self, policy_no, **params):
        return [r for r in self.detail(**params)['rows']
                if r['cells']['policy_no'] == policy_no][0]['cells']

    def test_a_matched_policy_carries_out_in_and_margin_as_stored(self):
        c = self.row('PP1')
        self.assertEqual(c['insurer'], self.insA.canonical_name)
        self.assertEqual(c['partner'], 'Org Partner')
        self.assertEqual(Decimal(c['out']), Decimal('11600.00'))
        self.assertEqual(Decimal(c['incoming']), Decimal('12000.00'))
        self.assertEqual(Decimal(c['margin']), Decimal('400.00'))
        self.assertEqual(c['statement'], 'Matched')
        self.assertEqual(c['hold'], '')

    def test_a_loss_shows_its_negative_margin_and_its_hold(self):
        c = self.row('LOSS1')
        self.assertEqual(Decimal(c['margin']), Decimal('-200.00'))
        self.assertEqual(c['statement'], 'Mismatch')
        self.assertEqual(c['hold'], 'On hold')
        self.assertEqual(c['reason'],
                         'Insurer commission does not exceed payout.')

    def test_a_policy_with_no_statement_yet_has_empty_in_and_margin(self):
        c = self.row('PP2')
        self.assertEqual(Decimal(c['out']), Decimal('4950.00'))
        self.assertIsNone(c['incoming'])
        self.assertIsNone(c['margin'])
        self.assertEqual(c['statement'], reports.GAP_AWAITING)

    def test_not_found_is_said_in_the_statements_own_words(self):
        c = self.row('NF1')
        self.assertIsNone(c['incoming'])
        self.assertEqual(c['statement'],
                         models.MatchResult.NOT_FOUND.label)
        self.assertEqual(c['hold'], 'On hold')

    def test_a_held_policy_with_no_figure_shows_none_never_zero(self):
        c = self.row('MOT1')
        self.assertIsNone(c['out'])
        self.assertIsNone(c['incoming'])
        self.assertIsNone(c['margin'])
        self.assertEqual(c['statement'], reports.GAP_NO_FIGURE)

    def test_the_filters_narrow_the_sheet_like_the_report(self):
        d = self.detail(product=models.ProductLine.LIFE)
        self.assertEqual([r['cells']['policy_no'] for r in d['rows']],
                         ['MM1'])
        d = self.detail(partner='Ind Partner')
        self.assertEqual(sorted(r['cells']['policy_no'] for r in d['rows']),
                         ['LOSS1', 'MOT1', 'PP2'])

    def test_the_summary_is_unchanged_by_the_new_sheet(self):
        payload = self._get('insurer-commission').data
        rows = self._rows_by(payload, 'insurer')
        a = rows[self.insA.canonical_name]['cells']
        self.assertEqual(a['policies'], 1)
        self.assertEqual(Decimal(a['margin']), Decimal('400.00'))
        self.assertEqual(a['awaiting'], 2)
        self.assertIn('Policies sheet', payload['note'])


class TheExcelFile(ReportsTestBase):
    def book(self, key='insurer-commission'):
        resp = self.client.get('/api/reports/%s/export/?cycle=2026-07' % key)
        self.assertEqual(resp.status_code, 200)
        self.assertIn('spreadsheetml', resp['Content-Type'])
        return openpyxl.load_workbook(io.BytesIO(resp.content))

    def test_the_gap_analysis_download_has_two_sheets(self):
        wb = self.book()
        self.assertEqual(wb.sheetnames, ['Report', 'Policies'])

    def test_the_policies_sheet_carries_numbers_and_blanks(self):
        ws = self.book()['Policies']
        headers = [c.value for c in ws[4]]
        self.assertEqual(headers[:4], ['Insurer', 'Partner', 'Policy no.',
                                       'Product'])
        by_policy = {}
        for r in range(5, ws.max_row + 1):
            no = ws.cell(row=r, column=headers.index('Policy no.') + 1).value
            if no:
                by_policy[no] = {h: ws.cell(row=r, column=i + 1).value
                                 for i, h in enumerate(headers)}
        self.assertEqual(len(by_policy), 6)
        pp1 = by_policy['PP1']
        self.assertEqual(round(float(pp1['Referral out']), 2), 11600.00)
        self.assertEqual(round(float(pp1['Commission in']), 2), 12000.00)
        self.assertEqual(round(float(pp1['Margin']), 2), 400.00)
        self.assertEqual(pp1['Statement check'], 'Matched')
        pp2 = by_policy['PP2']
        self.assertIsNone(pp2['Commission in'])
        self.assertIsNone(pp2['Margin'])
        self.assertEqual(round(float(by_policy['LOSS1']['Margin']), 2),
                         -200.00)
        self.assertIsNone(by_policy['MOT1']['Referral out'])

    def test_a_report_without_a_detail_table_keeps_one_sheet(self):
        self.assertEqual(self.book('partner-payout').sheetnames, ['Report'])
