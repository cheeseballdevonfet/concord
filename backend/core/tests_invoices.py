"""U-10 Partner MIS & Invoices tests (spec UI_STRUCTURE screen 8 / M6). Runs in
the preship gate.

Proves the /invoices read projection + the two outbound documents + the audited
generate / stage-for-send writes:
  - the index rows classify each partner (generated / staged / not-generated /
    on-hold) and the KPIs count them;
  - generate_batch foots gross + GST - TDS = net over the PAYABLE members only,
    persists the snapshot on the PayoutBatch and links the members;
  - an ON-HOLD partner (no payable policy) CANNOT generate - a LOUD error, never
    a fabricated zero document (NO SILENT WRONG PAYOUT);
  - the Partner Payout MIS excludes a held policy from the total (em-dash row);
  - the Partner Tax Invoice net RECONCILES EXACTLY to the MIS net; a GST-
    registered partner splits CGST + SGST to the paise; a non-registered partner
    shows no GST lines;
  - stage-for-send moves GENERATED -> STAGED and NOTHING is dispatched (seam b);
  - GAP-S5b: a non-DRAFT batch may not carry NULL totals; a supplementary run is
    a new run_no, never blocked;
  - report/document TOTALS are the Python-summed Decimals (never a DB Sum());
  - the .xlsx exports load back with the same figures + the HOLD marker;
  - generate / stage are Finance/Admin only + audited;
  - the invoices service imports core.payouts / core.dashboard, never engine.py.

Fixtures are SYNTHETIC; no client data and no blessed figure is recomputed.
"""
import io
from datetime import date
from decimal import Decimal

import openpyxl
from django.db import IntegrityError, transaction
from django.test import TestCase
from rest_framework.test import APITestCase

from core import invoices, invoices_export, models, users
from core.tests_recon import (make_hold_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)


def _payable(policy, gross, gst, tds):
    """A CALCULATED record whose net foots gross + GST - TDS exactly."""
    g, x, t = Decimal(gross), Decimal(gst), Decimal(tds)
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.CALCULATED,
        rate_used=Decimal('18'), gross_referral=g, gst_amount=x,
        final_referral=g + x, tds_pct=Decimal('2'), tds_amount=t,
        net_payable=g + x - t)


class InvoicesTestBase(TestCase):
    """A JUL cycle: a GST-registered org partner with two payable policies + a
    held motor policy; a non-registered individual with one payable policy; and a
    held-only partner with just a motor calc-HOLD (on-hold, cannot generate)."""

    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

        self.org = make_partner('Org Partner', gst=True,
                                tds_basis=models.TdsBasis.ORGANISATION)
        self.org.emails = ['ops@orgpartner.example']
        self.org.save()
        self.ind = make_partner('Ind Partner', gst=False,
                                tds_basis=models.TdsBasis.INDIVIDUAL)
        self.held_only = make_partner('Held Only Partner', gst=False,
                                      tds_basis=models.TdsBasis.INDIVIDUAL)

        # Org: two payable + one held motor (excluded from the total).
        self.org1 = _payable(self._policy('ORG1', self.org),
                             gross='10000.00', gst='1800.00', tds='200.00')
        self.org2 = _payable(self._policy('ORG2', self.org),
                             gross='5000.00', gst='900.00', tds='100.00')
        self.org_held = make_hold_record(
            self._policy('ORGH', self.org, product=models.ProductLine.MOTOR))
        # Org payable totals: gross 15000, gst 2700, tds 300, net 17400.

        # Ind: one payable, non-GST.
        self.ind1 = _payable(self._policy('IND1', self.ind),
                             gross='8000.00', gst='0.00', tds='80.00')
        # Ind payable totals: gross 8000, gst 0, tds 80, net 7920.

        # Held-only: a motor calc-HOLD (no payable).
        make_hold_record(
            self._policy('HLD1', self.held_only, product=models.ProductLine.MOTOR))

    def _policy(self, no, partner, product=None):
        return make_policy(partner, self.ins, policy_no=no,
                           net_premium='100000.00', product=product,
                           batch=self.batch)


# ---------------------------------------------------------------------------
# Index + status classification
# ---------------------------------------------------------------------------

class IndexTests(InvoicesTestBase):
    def test_rows_classify_partners(self):
        payload = invoices.build_index(JUL)
        by_name = {r['partner']: r for r in payload['rows']}
        self.assertEqual(by_name['Org Partner']['status'], invoices.NOT_GENERATED)
        self.assertEqual(by_name['Ind Partner']['status'], invoices.NOT_GENERATED)
        self.assertEqual(by_name['Held Only Partner']['status'],
                         invoices.ON_HOLD)
        # Org: 2 payable, 1 held excluded.
        self.assertEqual(by_name['Org Partner']['policies'], 2)
        self.assertEqual(by_name['Org Partner']['held_count'], 1)
        # An on-hold partner shows no payable total (a dash, never a fake 0).
        self.assertIsNone(by_name['Held Only Partner']['net_payable'])
        self.assertFalse(by_name['Held Only Partner']['can_generate'])

    def test_kpis_and_counts(self):
        payload = invoices.build_index(JUL)
        self.assertEqual(payload['kpis']['not_generated'], 2)
        self.assertEqual(payload['kpis']['on_hold'], 1)
        self.assertEqual(payload['kpis']['ready_to_send'], 0)
        self.assertEqual(payload['kpis']['partners_total'], 3)
        self.assertEqual(payload['counts']['hold'], 1)

    def test_projected_total_foots(self):
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner'] == 'Org Partner')
        gross, gst, tds, net = (Decimal(row['gross']), Decimal(row['gst']),
                                Decimal(row['tds']), Decimal(row['net_payable']))
        self.assertEqual(net, gross + gst - tds)
        self.assertEqual(net, Decimal('17400.00'))


# ---------------------------------------------------------------------------
# Generate
# ---------------------------------------------------------------------------

class GenerateTests(InvoicesTestBase):
    def test_generate_foots_persists_and_links(self):
        invoices.generate_batch(JUL, self.org.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org)
        self.assertEqual(batch.status, models.PayoutBatchStatus.GENERATED)
        self.assertEqual(batch.total_gross_referral, Decimal('15000.00'))
        self.assertEqual(batch.total_gst, Decimal('2700.00'))
        self.assertEqual(batch.total_tds, Decimal('300.00'))
        self.assertEqual(batch.total_net_payable, Decimal('17400.00'))
        self.assertEqual(batch.total_net_payable,
                         batch.total_gross_referral + batch.total_gst
                         - batch.total_tds)
        # The payable records are linked; the held record is NOT a member.
        members = set(batch.commission_records.values_list('id', flat=True))
        self.assertEqual(members, {self.org1.id, self.org2.id})
        # A PARTNER invoice record exists, reconciling to the net.
        inv = batch.invoices.get(party=models.InvoiceParty.PARTNER)
        self.assertEqual(inv.amount, Decimal('17400.00'))
        self.assertEqual(inv.gst_amount, Decimal('2700.00'))
        # Audited.
        self.assertTrue(models.AuditLog.objects.filter(
            action='payout_batch_generated', entity_id=str(batch.id)).exists())

    def test_generate_on_hold_partner_refused(self):
        with self.assertRaises(ValueError):
            invoices.generate_batch(JUL, self.held_only.id)
        self.assertFalse(models.PayoutBatch.objects.filter(
            partner=self.held_only).exists())

    def test_regenerate_refreshes_run_one(self):
        invoices.generate_batch(JUL, self.org.id)
        invoices.generate_batch(JUL, self.org.id)
        batches = models.PayoutBatch.objects.filter(month=JUL, partner=self.org)
        self.assertEqual(batches.count(), 1)
        self.assertEqual(batches.first().run_no, 1)

    def test_generate_unknown_partner(self):
        with self.assertRaises(KeyError):
            invoices.generate_batch(JUL, 999999)


# ---------------------------------------------------------------------------
# The MIS document
# ---------------------------------------------------------------------------

class MisDocumentTests(InvoicesTestBase):
    def test_held_policy_excluded_from_total(self):
        doc = invoices.partner_mis_document(JUL, self.org.id)
        paid = [r for r in doc['rows'] if r['paid']]
        held = [r for r in doc['rows'] if not r['paid']]
        self.assertEqual(len(paid), 2)
        self.assertEqual(len(held), 1)
        # The held row shows no computed money (em-dash), source premium stays.
        held_row = held[0]
        self.assertIsNone(held_row['cells']['net'])
        self.assertIsNone(held_row['cells']['gross'])
        self.assertIsNotNone(held_row['cells']['net_premium'])
        # Totals foot over the PAYABLE set only.
        t = doc['totals']
        self.assertEqual(Decimal(t['net']), Decimal('17400.00'))
        self.assertEqual(Decimal(t['net']),
                         Decimal(t['gross']) + Decimal(t['gst'])
                         - Decimal(t['tds']))
        self.assertEqual(len(doc['held_excluded']), 1)
        self.assertTrue(doc['held_excluded'][0]['reason'])

    def test_totals_none_when_no_payable(self):
        doc = invoices.partner_mis_document(JUL, self.held_only.id)
        self.assertIsNone(doc['totals'])


# ---------------------------------------------------------------------------
# The tax invoice
# ---------------------------------------------------------------------------

class TaxInvoiceTests(InvoicesTestBase):
    def test_reconciles_to_mis_and_splits_gst(self):
        mis = invoices.partner_mis_document(JUL, self.org.id)
        inv = invoices.partner_tax_invoice(JUL, self.org.id)
        # Net reconciles EXACTLY to the MIS net.
        self.assertEqual(inv['net_payable'], mis['totals']['net'])
        self.assertEqual(inv['reconciles_to_mis'], mis['totals']['net'])
        # taxable + GST - TDS = net.
        taxable = Decimal(inv['taxable_value'])
        gst_total = Decimal(inv['gst']['total'])
        tds = Decimal(inv['tds']['amount'])
        self.assertEqual(taxable + gst_total - tds, Decimal(inv['net_payable']))
        # CGST + SGST sum EXACTLY to the GST total (no dropped paise).
        self.assertTrue(inv['gst']['applicable'])
        self.assertEqual(Decimal(inv['gst']['cgst']) + Decimal(inv['gst']['sgst']),
                         gst_total)
        # TDS u/s 194H at the partner's basis rate.
        self.assertEqual(inv['tds']['section'], '194H')
        self.assertEqual(inv['tds']['pct'], '2.00')

    def test_non_gst_partner_has_no_gst_lines(self):
        inv = invoices.partner_tax_invoice(JUL, self.ind.id)
        self.assertFalse(inv['gst']['applicable'])
        self.assertIsNone(inv['gst']['cgst'])
        self.assertIsNone(inv['gst']['sgst'])
        self.assertEqual(Decimal(inv['gst']['total']), Decimal('0.00'))
        self.assertTrue(inv['gst_not_applicable_note'])
        # net = taxable - TDS when no GST applies.
        self.assertEqual(Decimal(inv['net_payable']),
                         Decimal(inv['taxable_value']) - Decimal(inv['tds']['amount']))

    def test_gst_split_survives_odd_paise(self):
        # An odd GST total (27999.01) must still split so CGST + SGST == total.
        p = make_partner('Odd Partner', gst=True,
                         tds_basis=models.TdsBasis.ORGANISATION)
        _payable(self._policy('ODD1', p), gross='155550.00', gst='27999.01',
                 tds='3111.00')
        inv = invoices.partner_tax_invoice(JUL, p.id)
        self.assertEqual(Decimal(inv['gst']['cgst']) + Decimal(inv['gst']['sgst']),
                         Decimal('27999.01'))


# ---------------------------------------------------------------------------
# Stage-for-send (seam b: STAGED only)
# ---------------------------------------------------------------------------

class StageTests(InvoicesTestBase):
    def test_stage_moves_generated_to_staged(self):
        invoices.generate_batch(JUL, self.org.id)
        detail = invoices.stage_batch(JUL, self.org.id)
        self.assertEqual(detail['status'], invoices.STAGED)
        self.assertFalse(detail['delivery']['dispatched'])
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org)
        self.assertEqual(batch.status, models.PayoutBatchStatus.STAGED)
        self.assertTrue(models.AuditLog.objects.filter(
            action='payout_batch_staged', entity_id=str(batch.id)).exists())

    def test_stage_without_generate_refused(self):
        with self.assertRaises(ValueError):
            invoices.stage_batch(JUL, self.org.id)

    def test_stage_twice_refused(self):
        invoices.generate_batch(JUL, self.org.id)
        invoices.stage_batch(JUL, self.org.id)
        with self.assertRaises(ValueError):
            invoices.stage_batch(JUL, self.org.id)

    def test_send_log_lists_staged_only(self):
        invoices.generate_batch(JUL, self.org.id)      # generated, not staged
        invoices.generate_batch(JUL, self.ind.id)
        invoices.stage_batch(JUL, self.ind.id)         # staged
        log = invoices.send_log(JUL)
        self.assertFalse(log['dispatched'])
        names = {r['partner'] for r in log['rows']}
        self.assertEqual(names, {'Ind Partner'})
        self.assertFalse(log['rows'][0]['dispatched'])


# ---------------------------------------------------------------------------
# GAP-S5b - the PayoutBatch constraints (RED->GREEN)
# ---------------------------------------------------------------------------

class GapS5bTests(TestCase):
    def test_nondraft_batch_may_not_carry_null_totals(self):
        partner = make_partner()
        # A DRAFT batch with NULL totals is fine (figures not yet computed).
        draft = models.PayoutBatch.objects.create(month=JUL, partner=partner)
        self.assertEqual(draft.status, models.PayoutBatchStatus.DRAFT)
        # A GENERATED batch with NULL totals is REFUSED at the DB layer.
        with transaction.atomic(), self.assertRaises(IntegrityError):
            models.PayoutBatch.objects.create(
                month=JUL, partner=partner, run_no=2,
                status=models.PayoutBatchStatus.GENERATED)

    def test_nondraft_batch_with_full_totals_ok(self):
        partner = make_partner()
        b = models.PayoutBatch.objects.create(
            month=JUL, partner=partner, status=models.PayoutBatchStatus.GENERATED,
            total_gross_referral=Decimal('100.00'), total_gst=Decimal('18.00'),
            total_tds=Decimal('2.00'), total_net_payable=Decimal('116.00'))
        self.assertEqual(b.status, models.PayoutBatchStatus.GENERATED)

    def test_supplementary_run_allowed_same_run_blocked(self):
        partner = make_partner()
        totals = dict(status=models.PayoutBatchStatus.GENERATED,
                      total_gross_referral=Decimal('100.00'),
                      total_gst=Decimal('18.00'), total_tds=Decimal('2.00'),
                      total_net_payable=Decimal('116.00'))
        models.PayoutBatch.objects.create(month=JUL, partner=partner,
                                          run_no=1, **totals)
        # A supplementary mid-cycle run for the SAME partner-month is allowed.
        models.PayoutBatch.objects.create(month=JUL, partner=partner,
                                          run_no=2, **totals)
        # Re-using a run_no collides (one batch per run).
        with transaction.atomic(), self.assertRaises(IntegrityError):
            models.PayoutBatch.objects.create(month=JUL, partner=partner,
                                              run_no=2, **totals)


# ---------------------------------------------------------------------------
# .xlsx exports (load-back)
# ---------------------------------------------------------------------------

class ExportTests(InvoicesTestBase):
    def _load(self, wb):
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return openpyxl.load_workbook(buf).active

    def test_mis_export_totals_and_hold_marker(self):
        doc = invoices.partner_mis_document(JUL, self.org.id)
        ws = self._load(invoices_export.build_partner_mis_xlsx(doc))
        values = [[c.value for c in row] for row in ws.iter_rows()]
        flat = [v for row in values for v in row if v is not None]
        # The Python-summed net total appears verbatim.
        self.assertIn(17400.0, flat)
        # A held row exports the HOLD marker (never a number) in a money column.
        self.assertIn(invoices_export.HOLD_MARKER, flat)

    def test_invoice_export_loads_back(self):
        doc = invoices.partner_tax_invoice(JUL, self.org.id)
        ws = self._load(invoices_export.build_tax_invoice_xlsx(doc))
        flat = [c.value for row in ws.iter_rows() for c in row if c.value is not None]
        self.assertIn(17400.0, flat)      # net payable
        self.assertIn(doc['invoice_no'], flat)


# ---------------------------------------------------------------------------
# API surface + role gate
# ---------------------------------------------------------------------------

class InvoiceApiTests(APITestCase):
    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.partner = make_partner('Org Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        _payable(make_policy(self.partner, self.ins, policy_no='ORG1',
                             net_premium='100000.00', batch=self.batch),
                 gross='10000.00', gst='1800.00', tds='200.00')
        self.finance = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)

    def test_index_reports_can_generate_per_role(self):
        self.client.force_authenticate(self.finance)
        resp = self.client.get('/api/invoices/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['can_generate'])
        self.client.force_authenticate(self.viewer)
        self.assertFalse(
            self.client.get('/api/invoices/?cycle=2026-07').data['can_generate'])

    def test_generate_requires_finance_or_admin(self):
        url = '/api/invoices/partner/%d/generate/?cycle=2026-07' % self.partner.id
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.post(url).status_code, 403)
        self.assertFalse(models.PayoutBatch.objects.exists())
        self.client.force_authenticate(self.finance)
        self.assertEqual(self.client.post(url).status_code, 200)
        self.assertTrue(models.PayoutBatch.objects.exists())

    def test_generate_on_hold_partner_is_400(self):
        held = make_partner('Held', gst=False)
        make_hold_record(make_policy(held, self.ins, policy_no='H1',
                                     product=models.ProductLine.MOTOR,
                                     batch=self.batch))
        self.client.force_authenticate(self.finance)
        url = '/api/invoices/partner/%d/generate/?cycle=2026-07' % held.id
        self.assertEqual(self.client.post(url).status_code, 400)

    def test_document_and_export_endpoints(self):
        self.client.force_authenticate(self.finance)
        base = '/api/invoices/partner/%d' % self.partner.id
        self.assertEqual(
            self.client.get(base + '/mis/?cycle=2026-07').status_code, 200)
        self.assertEqual(
            self.client.get(base + '/invoice/?cycle=2026-07').status_code, 200)
        xlsx = self.client.get(base + '/mis/export/?cycle=2026-07')
        self.assertEqual(xlsx.status_code, 200)
        self.assertIn('spreadsheet', xlsx['Content-Type'])

    def test_stage_flow_and_send_log(self):
        self.client.force_authenticate(self.finance)
        gen = '/api/invoices/partner/%d/generate/?cycle=2026-07' % self.partner.id
        stage = '/api/invoices/partner/%d/stage/?cycle=2026-07' % self.partner.id
        self.client.post(gen)
        self.assertEqual(self.client.post(stage).status_code, 200)
        log = self.client.get('/api/invoices/send-log/?cycle=2026-07')
        self.assertEqual(log.status_code, 200)
        self.assertEqual(len(log.data['rows']), 1)
        self.assertFalse(log.data['dispatched'])

    def test_unauthenticated_denied(self):
        self.assertEqual(
            self.client.get('/api/invoices/?cycle=2026-07').status_code, 403)


# ---------------------------------------------------------------------------
# FULL-CHAIN: the permission matrix + no-engine invariant
# ---------------------------------------------------------------------------

class WiringTests(TestCase):
    def test_permission_matrix_has_invoice_capability(self):
        matrix = users.permission_matrix()
        cap = None
        for group in matrix['groups']:
            for c in group['capabilities']:
                if c['key'] == 'invoice_generate':
                    cap = c
        self.assertIsNotNone(cap, 'invoice_generate capability missing')
        self.assertTrue(cap['allow']['FINANCE'])
        self.assertTrue(cap['allow']['ADMIN'])
        self.assertFalse(cap['allow']['VIEWER'])
        self.assertFalse(cap['allow']['OPERATIONS'])

    def test_service_does_not_import_engine(self):
        # NO SILENT WRONG PAYOUT: the invoices service RENDERS already-computed
        # figures - engine.py is deliberately not imported (seam (a) untouched).
        self.assertNotIn('engine', vars(invoices))
        self.assertNotIn('engine', vars(invoices_export))
