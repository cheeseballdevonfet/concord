"""RECON-POSTINGS-1 (s112, D-76) - an insurer that pays one policy's
commission in several postings. Runs in the preship gate.

Pooja, 2026-10-05, on Tata AIG's two commission lines per motor policy (a
weekly cycle line and a monthly 1.5-3% line): "Consider it received." Until
then two statement rows with differing commission for one policy HELD as
ambiguous - correct while nobody had said what the second line was.

THE RULE, stated without naming the insurer: rows a layout DECLARES as
separate postings - the same premium, DISTINCT values in the declared
posting column - are one receivable paid in parts, and their commission is
summed. Every other shape keeps the ambiguous HOLD: no declared column, a
blank or repeated posting value (a duplicate row), or differing premiums (a
different receivable).

Claims pinned here, each RED without the change:
  * declared + distinct postings + one premium -> summed, every row MATCHED;
  * the SAME file without the declaration holds exactly as before;
  * a repeated posting value, a blank one, or differing premiums still hold;
  * the sum is what the margin check compares (a policy the first line
    alone would have held for out >= in now matches);
  * only the measured layout declares a posting column.

Fixtures are SYNTHETIC; no client data. Nothing here computes a payout.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APITestCase

from core import models, recon, recon_statement_maps

JUL = date(2026, 7, 1)
INSURER = 'Acme General Insurance Ltd'

LAYOUT = {
    'insurer': INSURER,
    'sheet_name': '',
    'header_row_index': 0,
    'column_map': {
        'policy_no': 'Pol Ref',
        'premium': 'Prem Base',
        'incoming_commission': 'Comm Recd',
    },
}
DECLARED = dict(LAYOUT, posting_ref_column='Posting No')

# P-1: weekly 400 + monthly 150 on the same premium, two posting numbers.
TWO_POSTINGS = (
    b'Pol Ref\tPrem Base\tComm Recd\tPosting No\n'
    b'P-1\t10000.00\t400.00\tDOC-WEEK\n'
    b'P-1\t10000.00\t150.00\tDOC-MONTH\n'
    b'P-2\t8000.00\t2000.00\tDOC-WEEK\n'
)


def make_book(numbers, net_payable='500.00'):
    insurer = models.Insurer.objects.create(canonical_name=INSURER)
    partner = models.Partner.objects.create(
        name='Acme Partners', partner_type=models.PartnerType.TYPE_1,
        gst_registered=False, tds_basis=models.TdsBasis.INDIVIDUAL)
    batch = models.IngestionBatch.objects.create(
        cycle_month=JUL, source=models.PolicySource.UPLOAD)
    for no, net in numbers:
        pol = models.Policy.objects.create(
            policy_no=no, partner=partner,
            insurer=insurer.canonical_name, insurer_ref=insurer,
            ingestion_batch=batch, product=models.ProductLine.MOTOR,
            segment='', net_premium=Decimal(net), issue_date=JUL,
            source=models.PolicySource.UPLOAD)
        np = Decimal(net_payable)
        models.CommissionRecord.objects.create(
            policy=pol, status=models.CommissionStatus.CALCULATED,
            rate_used=Decimal('10'), gross_referral=np,
            gst_amount=Decimal('0.00'), final_referral=np,
            tds_pct=Decimal('10'), tds_amount=Decimal('0.00'),
            net_payable=np)
    return insurer


class PostingSumTests(TestCase):

    def _run(self, decl, statement=TWO_POSTINGS):
        mapping, _ins = recon_statement_maps.build_mapping_from_decl(decl)
        mapping.name = 'post-%d' % models.MisColumnMapping.objects.count()
        mapping.save()
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        report = recon.reconcile_workbook(
            run, statement, recon.default_scope_for_cycle(JUL),
            mapping=mapping)
        return run, report

    def _item(self, policy_no):
        return models.ReconciliationItem.objects.get(
            commission_record__policy__policy_no=policy_no)

    def test_declared_postings_are_summed_and_every_row_is_matched(self):
        make_book([('P-1', '10000.00'), ('P-2', '8000.00')])
        run, report = self._run(DECLARED)
        self.assertEqual((report['matched'], report['mismatch']), (2, 0))
        item = self._item('P-1')
        # 400 + 150: the receivable is the SUM, against the one premium.
        self.assertEqual(item.incoming_commission, Decimal('550.00'))
        self.assertEqual(item.insurer_premium, Decimal('10000.00'))
        self.assertFalse(item.payout_hold)
        self.assertEqual(item.commission_record.incoming_commission,
                         Decimal('550.00'))
        rows = run.mis_rows.filter(policy_no='P-1')
        self.assertEqual(rows.count(), 2)
        for row in rows:
            self.assertEqual(row.status, models.InsurerMisRowStatus.MATCHED)
            self.assertEqual(row.matched_policy.policy_no, 'P-1')
        # The trail says which policy's incoming is a sum, and of how many.
        audit = models.AuditLog.objects.filter(
            action=recon.RUN_AUDIT_ACTION, entity_id=str(run.pk)).latest('id')
        self.assertEqual(audit.after_values['postings_summed'], {'P-1': 2})

    def test_the_same_file_without_the_declaration_holds_as_before(self):
        make_book([('P-1', '10000.00'), ('P-2', '8000.00')])
        run, report = self._run(LAYOUT)
        self.assertEqual((report['matched'], report['mismatch']), (1, 1))
        item = self._item('P-1')
        self.assertTrue(item.payout_hold)
        self.assertIn('ambiguous', item.hold_reason)
        self.assertIsNone(item.incoming_commission)
        for row in run.mis_rows.filter(policy_no='P-1'):
            self.assertEqual(row.status, models.InsurerMisRowStatus.AMBIGUOUS)

    def test_the_sum_is_what_the_margin_check_compares(self):
        # Partner net 500: the weekly 400 alone is out >= in (a HOLD); the
        # two postings together are 550 > 500 (a match).
        make_book([('P-1', '10000.00')])
        _run, report = self._run(DECLARED)
        self.assertEqual(report['matched'], 1)
        self.assertEqual(self._item('P-1').commission_margin,
                         Decimal('50.00'))

    def test_a_repeated_posting_value_is_a_duplicate_not_a_posting(self):
        make_book([('P-1', '10000.00')])
        _run, report = self._run(DECLARED, (
            b'Pol Ref\tPrem Base\tComm Recd\tPosting No\n'
            b'P-1\t10000.00\t400.00\tDOC-WEEK\n'
            b'P-1\t10000.00\t150.00\tDOC-WEEK\n'))
        self.assertEqual((report['matched'], report['mismatch']), (0, 1))
        self.assertIn('ambiguous', self._item('P-1').hold_reason)

    def test_a_blank_posting_value_holds(self):
        make_book([('P-1', '10000.00')])
        _run, report = self._run(DECLARED, (
            b'Pol Ref\tPrem Base\tComm Recd\tPosting No\n'
            b'P-1\t10000.00\t400.00\tDOC-WEEK\n'
            b'P-1\t10000.00\t150.00\t\n'))
        self.assertEqual(report['mismatch'], 1)
        self.assertIn('ambiguous', self._item('P-1').hold_reason)

    def test_differing_premiums_are_a_different_receivable(self):
        make_book([('P-1', '10000.00')])
        _run, report = self._run(DECLARED, (
            b'Pol Ref\tPrem Base\tComm Recd\tPosting No\n'
            b'P-1\t10000.00\t400.00\tDOC-WEEK\n'
            b'P-1\t9000.00\t150.00\tDOC-MONTH\n'))
        self.assertEqual(report['mismatch'], 1)
        self.assertIn('ambiguous', self._item('P-1').hold_reason)

    def test_a_declared_column_absent_from_the_file_holds(self):
        # The layout declares a posting column the file does not carry: no
        # reference to tell the rows apart -> the ambiguous hold, never a sum.
        make_book([('P-1', '10000.00')])
        _run, report = self._run(DECLARED, (
            b'Pol Ref\tPrem Base\tComm Recd\n'
            b'P-1\t10000.00\t400.00\n'
            b'P-1\t10000.00\t150.00\n'))
        self.assertEqual(report['mismatch'], 1)
        self.assertIn('ambiguous', self._item('P-1').hold_reason)


class DeclarationTests(TestCase):

    def test_only_the_measured_layout_declares_a_posting_column(self):
        declared = {name: decl['posting_ref_column'] for name, decl
                    in recon_statement_maps.STATEMENT_LAYOUTS.items()
                    if decl.get('posting_ref_column')}
        self.assertEqual(declared, {'TATA_AIG': 'sap_doc_posting_no'})

    def test_the_declaration_reaches_the_saved_mapping_and_its_audit(self):
        models.Insurer.objects.create(canonical_name=INSURER)
        mapping, insurer = recon_statement_maps.build_mapping_from_decl(
            DECLARED)
        self.assertEqual(mapping.posting_ref_column, 'Posting No')
        saved = recon.save_mapping(None, {
            'name': 'post-audit', 'insurer': insurer,
            'column_map': mapping.column_map,
            'posting_ref_column': '  Posting No  ', 'is_active': True})
        self.assertEqual(saved.posting_ref_column, 'Posting No')
        audit = models.AuditLog.objects.filter(
            action='mis_mapping_created', entity_id=str(saved.pk)).get()
        self.assertEqual(audit.after_values['posting_ref_column'],
                         'Posting No')
        with self.assertRaises(ValueError):
            recon.save_mapping(None, {'posting_ref_column': 'x' * 121},
                               instance=saved)


class MappingApiTests(APITestCase):
    """The declared posting column is READABLE on the mappings API - the
    layout a reviewer sees must say why two rows became one receivable."""

    def test_the_mapping_payload_carries_the_posting_column(self):
        models.Insurer.objects.create(canonical_name=INSURER)
        mapping, _ins = recon_statement_maps.build_mapping_from_decl(DECLARED)
        mapping.name = 'post-api'
        mapping.save()
        user = models.User.objects.create_user(
            'fin.post', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(user)
        resp = self.client.get('/api/recon/mappings/')
        self.assertEqual(resp.status_code, 200)
        rows = resp.data['results'] if isinstance(resp.data, dict)             and 'results' in resp.data else resp.data
        row = next(r for r in rows if r['name'] == 'post-api')
        self.assertEqual(row['posting_ref_column'], 'Posting No')
