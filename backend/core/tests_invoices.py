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
  - the Partner Payout Advice (the instrument finance confirmed 2026-07-22) net
    RECONCILES EXACTLY to the MIS net; an INTRA-state GST-registered partner
    splits CGST + SGST to the paise, an INTER-state one carries IGST, an
    UNKNOWN place of supply WITHHOLDS the split loudly rather than assume it,
    and a non-registered partner shows no GST lines. The taxable value, the GST
    amount and the net payable are IDENTICAL under all three dispositions -
    place of supply is presentation, never money;
  - stage-for-send moves GENERATED -> STAGED and NOTHING is dispatched (seam b);
  - GAP-S5b: a non-DRAFT batch may not carry NULL totals; a supplementary run is
    a new run_no, never blocked;
  - ADVICE FOOT (Pooja 2026-08-03): under D-1 round-at-END each stored figure is
    quantized INDEPENDENTLY, so gross + GST - TDS can differ from the stored net
    by a paisa per row. The documents surface that delta as an EXPLICIT signed
    `rounding_adjustment` line so the printed arithmetic foots; net is the
    ANCHOR (never adjusted - the batch persists it and the ledger settles it);
    a delta beyond one paisa per payable row raises LOUDLY (a real defect,
    never absorbed);
  - report/document TOTALS are the Python-summed Decimals (never a DB Sum());
  - the .xlsx exports load back with the same figures + the HOLD marker;
  - generate / stage are Finance/Admin only + audited;
  - the invoices service imports core.payouts / core.dashboard, never engine.py;
  - ADJ-1 build note 4 (D-39): a RELEASED partner adjustment prints as ITS
    OWN line on both documents ('Adjustment - <kind>') and FOOTS WITH the
    policy rows into the batch's four totals - it is additional referral
    fee, so its gross is taxable value and its GST / TDS / net are inside
    the document's own (the shape of finance's sheet); the advice still
    reconciles to the MIS; the recovery room stays the MEMBERS' net (D-61);
    the line is linked to the batch that printed it, carries to the next
    generated payout when its own cycle's batch has left, and is DRIFT on a
    batch footed before it was released.

Fixtures are SYNTHETIC; no client data and no blessed figure is recomputed.
"""
import io
from datetime import date, datetime
from decimal import Decimal
from unittest import mock

import openpyxl
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from core import (document_config, documents, invoices, invoices_export,
                  ledger, models, users)
from core.tests_recon import (make_hold_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)
# PAY-11 / AUD-P5-001: a PAID / PARTIAL ledger row must carry the date it
# was paid on - the TDS-deposit and GST-return clocks both count from it.
PAID_ON = date(2026, 7, 20)


from core.tests_seam_imports import assert_no_engine_import


def _load_ws(wb):
    """Round-trip a Workbook through real xlsx BYTES and return its active
    sheet - the audit's own method (read what a partner would actually open,
    never the payload the builder was handed)."""
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return openpyxl.load_workbook(buf).active


def _payable(policy, gross, gst, tds):
    """A CALCULATED record whose net foots gross + GST - TDS exactly."""
    g, x, t = Decimal(gross), Decimal(gst), Decimal(tds)
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.CALCULATED,
        rate_used=Decimal('18'), gross_referral=g, gst_amount=x,
        final_referral=g + x, tds_pct=Decimal('2'), tds_amount=t,
        net_payable=g + x - t)


def _engine_shaped(policy, gross, gst, tds, net):
    """A CALCULATED record in the D-1 round-at-END shape: every stored figure
    is quantized INDEPENDENTLY from full precision, so the stored net is NOT
    derived from the other three and the cross-column identity can be off by
    a paisa - exactly the shape the real July book proved (32.24% of rows,
    docs/UPLOAD_DIAGNOSIS_2026-07-30.md)."""
    g, x, t, n = Decimal(gross), Decimal(gst), Decimal(tds), Decimal(net)
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.CALCULATED,
        rate_used=Decimal('18'), gross_referral=g, gst_amount=x,
        final_referral=g + x, tds_pct=Decimal('2'), tds_amount=t,
        net_payable=n)


def _sign_off(*records):
    """Mark payable members APPROVED - what a real cycle does before anything
    is marked ready to send.

    PAY-12 (2026-08-15): `stage_batch` REFUSES a package carrying an unsigned
    member, so any fixture that STAGES has to sign first. Called with no
    arguments it signs every CALCULATED record in the database, which is what
    the API fixtures need - they keep no record handles.

    Tests whose SUBJECT is approval (UnapprovedMemberMarkerTests,
    RequireApprovalFlipTests, StageRequiresApprovalTests) deliberately never
    call this: unsigned IS their fixture.
    """
    rows = records or models.CommissionRecord.objects.filter(
        status=models.CommissionStatus.CALCULATED)
    for rec in rows:
        rec.status = models.CommissionStatus.APPROVED
        rec.current_step = ''
        rec.save(update_fields=['status', 'current_step'])


def _set_gst_pct(value, month=date(2026, 1, 1)):
    """A versioned GST_PCT row - the same CalcConfig the engine reads and,
    since s98, the same one the DOCUMENTS print their rate from."""
    return models.CalcConfig.objects.create(
        key=models.ConfigKey.GST_PCT, qualifier='', value=Decimal(value),
        effective_month=month, note='test')


class InvoicesTestBase(TestCase):
    """A JUL cycle: a GST-registered org partner with two payable policies + a
    held motor policy; a non-registered individual with one payable policy; and a
    held-only partner with just a motor calc-HOLD (on-hold, cannot generate)."""

    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        # The engine reads GST_PCT from versioned config, and since s98 the
        # PRINTED rate resolves from it too. Every gst figure below IS 18% of
        # its gross (10000 -> 1800), so the config that produced them belongs
        # in the fixture; without it the documents correctly print NO rate.
        # All FOUR fixtures in this module share this setup and all four build
        # advices, so all four get it.
        _set_gst_pct('18')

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

    def test_held_row_reason_is_plain_language(self):
        # AUD-D1-004: the Partner-MIS held-row payload must render
        # plain words, never raw enum tokens / the bracketed resolver
        # category. The STORED reason is untouched (display-only).
        raw = ('[VERSION] No active referral-grid rate for '
               'product=HEALTH segment=Individual '
               'insurer=Care Health Insurance Ltd '
               'partner_type=TYPE_1 on-or-before 2026-07-01.')
        held = models.CommissionRecord.objects.filter(
            policy__partner=self.org,
            status=models.CommissionStatus.HOLD).first()
        self.assertIsNotNone(held)
        held.hold_reason = raw
        held.save(update_fields=['hold_reason'])
        doc = invoices.partner_mis_document(JUL, self.org.id)
        reason = doc['held_excluded'][0]['reason']
        self.assertNotIn('[VERSION]', reason)
        self.assertNotIn('TYPE_1', reason)
        self.assertNotIn('HEALTH', reason)
        self.assertIn('Regular', reason)
        self.assertIn('product=Health', reason)
        self.assertIn('Care Health Insurance Ltd', reason)
        held.refresh_from_db()
        self.assertEqual(held.hold_reason, raw)


# ---------------------------------------------------------------------------
# The payout advice (the instrument finance confirmed 2026-07-22) + place of
# supply. The GST AMOUNT never moves; only its attribution does.
# ---------------------------------------------------------------------------

def _set_home_state(code, note='test'):
    return document_config.append_config(
        models.DocumentConfigKey.HOME_STATE_CODE, code, JUL, note=note)


class PlaceOfSupplyTests(InvoicesTestBase):
    """intra / inter / unknown - one amount, three presentations."""

    def test_unknown_when_neither_state_is_on_record(self):
        # Nothing configured, no partner state: the pre-2026-07-22 code assumed
        # intra-state here. It must NOT any more.
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(adv['gst']['disposition'], invoices.UNKNOWN_SUPPLY)
        self.assertTrue(adv['gst']['split_withheld'])
        self.assertIsNone(adv['gst']['cgst'])
        self.assertIsNone(adv['gst']['sgst'])
        self.assertIsNone(adv['gst']['igst'])
        # ... but the AMOUNT is still stated - it is certain either way.
        self.assertEqual(Decimal(adv['gst']['total']), Decimal('2700.00'))
        self.assertIn('NOT ON RECORD', adv['place_of_supply']['note'])

    def test_unknown_when_only_one_side_is_on_record(self):
        _set_home_state('27')                      # ours known, theirs not
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(adv['gst']['disposition'], invoices.UNKNOWN_SUPPLY)
        self.assertTrue(adv['gst']['split_withheld'])
        self.assertIn("partner's registered state",
                      adv['place_of_supply']['note'])

    def test_intra_state_splits_cgst_sgst(self):
        _set_home_state('27')
        self.org.state_code = '27'
        self.org.save()
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        gst = adv['gst']
        self.assertEqual(gst['disposition'], invoices.INTRA_STATE)
        self.assertTrue(gst['intra_state'])
        self.assertFalse(gst['split_withheld'])
        self.assertIsNone(gst['igst'])
        self.assertEqual(Decimal(gst['cgst']) + Decimal(gst['sgst']),
                         Decimal(gst['total']))
        self.assertIn('Intra-state', adv['place_of_supply']['note'])
        self.assertEqual(adv['place_of_supply']['home_state'],
                         '27 - Maharashtra')

    def test_inter_state_charges_igst(self):
        _set_home_state('27')
        self.org.state_code = '29'               # Karnataka -> inter-state
        self.org.save()
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        gst = adv['gst']
        self.assertEqual(gst['disposition'], invoices.INTER_STATE)
        self.assertFalse(gst['intra_state'])
        self.assertFalse(gst['split_withheld'])
        self.assertIsNone(gst['cgst'])
        self.assertIsNone(gst['sgst'])
        self.assertEqual(Decimal(gst['igst']), Decimal(gst['total']))
        self.assertIn('Inter-state', adv['place_of_supply']['note'])

    def test_net_payable_identical_across_all_three_dispositions(self):
        """THE invariant: place of supply is PRESENTATION. It must never move
        the GST amount, the taxable value, or the net payable."""
        seen = []
        for home, theirs in (('', ''), ('27', '27'), ('27', '29')):
            models.DocumentConfig.objects.all().delete()
            if home:
                _set_home_state(home)
            self.org.state_code = theirs
            self.org.save()
            adv = invoices.partner_payout_advice(JUL, self.org.id)
            seen.append((adv['gst']['disposition'], adv['taxable_value'],
                         adv['gst']['total'], adv['net_payable']))
        dispositions = {row[0] for row in seen}
        self.assertEqual(dispositions, {invoices.UNKNOWN_SUPPLY,
                                        invoices.INTRA_STATE,
                                        invoices.INTER_STATE})
        money = {row[1:] for row in seen}
        self.assertEqual(len(money), 1, 'money moved with the tax split: %r' % (seen,))

    def test_unknown_state_code_is_not_invented_into_a_label(self):
        # A code outside the statutory list renders as itself, never guessed
        # into a state name (and cannot be written through append_config).
        with self.assertRaises(ValueError):
            _set_home_state('99')
        self.assertEqual(invoices._state_label('99'), '99')


# ---------------------------------------------------------------------------
# The PRINTED GST rate (s98). CONFIG-NOT-CODE reaches the paperwork.
#
# The rate beside the GST amount used to be the literals '9.00' / '18.00' in
# invoices.py and '@18%' in the export, while the AMOUNT resolved from
# ConfigKey.GST_PCT at runtime. A versioned GST change would therefore have
# printed the OLD rate over the NEW amount on a partner-facing document - and
# the suite would have stayed green, because the only assertion on it asserted
# the literal back. These tests are the guard that was missing: they move the
# CONFIG and require the DOCUMENT to follow.
# ---------------------------------------------------------------------------

class PrintedGstRateTests(InvoicesTestBase):

    def _inter_state(self):
        _set_home_state('27')
        self.org.state_code = '29'                  # Karnataka -> inter-state
        self.org.save()

    def _intra_state(self):
        _set_home_state('27')
        self.org.state_code = '27'
        self.org.save()

    def _flat(self, adv):
        ws = _load_ws(invoices_export.build_payout_advice_xlsx(adv))
        return [c.value for row in ws.iter_rows() for c in row
                if c.value is not None]

    def test_the_printed_rate_follows_a_versioned_change(self):
        """THE regression this class exists for: move GST_PCT to 19 and the
        document must say 19, not the old literal 18."""
        _set_gst_pct('19', month=JUL)               # supersedes the 18 row
        self._inter_state()
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(adv['gst']['igst_pct'], '19.00')
        self.assertIn('IGST at 19.00%', adv['place_of_supply']['note'])
        self.assertIn('IGST @19.00%', self._flat(adv))

    def test_the_intra_state_halves_follow_the_same_change(self):
        """Each half is half the CONFIGURED rate - and an odd rate halves to
        9.50, which no literal ever could."""
        _set_gst_pct('19', month=JUL)
        self._intra_state()
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(adv['gst']['cgst_pct'], '9.50')
        self.assertEqual(adv['gst']['sgst_pct'], '9.50')
        self.assertIn('CGST + SGST at 9.50% each',
                      adv['place_of_supply']['note'])
        flat = self._flat(adv)
        self.assertIn('CGST @9.50%', flat)
        self.assertIn('SGST @9.50%', flat)

    def test_the_rate_is_withheld_when_config_cannot_resolve_it(self):
        """No GST_PCT for the period -> the rate is OMITTED, never defaulted
        back to 18. The AMOUNT is untouched: this is a label, not money."""
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.GST_PCT).delete()
        self._inter_state()
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertIsNone(adv['gst']['igst_pct'])
        self.assertIsNone(adv['gst']['cgst_pct'])
        self.assertIsNone(adv['gst']['sgst_pct'])
        self.assertEqual(Decimal(adv['gst']['total']), Decimal('2700.00'))
        self.assertEqual(Decimal(adv['gst']['igst']), Decimal('2700.00'))
        self.assertNotIn('%', adv['place_of_supply']['note'])
        flat = self._flat(adv)
        self.assertIn('IGST', flat)
        self.assertNotIn('IGST @18.00%', flat)

    def test_a_mixed_book_withholds_the_rate_rather_than_pick_one(self):
        """Two rows charged at DIFFERENT configured rates cannot share one
        printed rate, so none is printed - the _tds_rate discipline."""
        _set_gst_pct('19', month=JUL)               # ORG1 issues 2026-07-01
        older = self.org2.policy
        older.issue_date = date(2026, 6, 15)        # ORG2 resolves the 18 row
        older.save()
        self._inter_state()
        self.assertEqual(invoices._gst_rate([self.org1], JUL),
                         Decimal('19.0000'))
        self.assertEqual(invoices._gst_rate([self.org2], JUL),
                         Decimal('18.0000'))
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertIsNone(adv['gst']['igst_pct'])
        self.assertEqual(Decimal(adv['gst']['total']), Decimal('2700.00'))

    def test_a_partner_with_nothing_payable_still_reads_naturally(self):
        """No rows means no rate to disagree on, so the CYCLE's configured
        rate carries the descriptive sentence. Without this, 4 of 18 partners
        on the live cycle went from 'IGST at 18%.' to a bare 'IGST.'"""
        _set_home_state('27')
        self.held_only.state_code = '29'
        self.held_only.save()
        adv = invoices.partner_payout_advice(JUL, self.held_only.id)
        self.assertEqual(adv['policies'], 0)
        self.assertFalse(adv['gst']['applicable'])       # no amount at all
        self.assertIn('IGST at 18.00%', adv['place_of_supply']['note'])
        self.assertEqual(invoices._gst_rate([], JUL), Decimal('18.0000'))

    def test_an_empty_scope_with_no_config_still_withholds(self):
        """The fallback is a cycle lookup, NOT a default: delete the config
        and the empty-scope case withholds exactly like every other."""
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.GST_PCT).delete()
        self.assertIsNone(invoices._gst_rate([], JUL))

    def test_the_split_withheld_row_carries_the_configured_rate_too(self):
        """The 'unaffected either way' row quotes the full rate - it was the
        fifth hardcoded site, and the audit's count of three missed it."""
        _set_gst_pct('19', month=JUL)
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertTrue(adv['gst']['split_withheld'])
        self.assertIn('19.00% either way', adv['place_of_supply']['note'])
        self.assertIn('GST total @19.00%', self._flat(adv))

    def test_no_rate_literal_survives_in_the_document_builders(self):
        """The guard against the next well-meant '@18%'.

        Scans real STRING LITERALS via the AST, not the raw source: a
        docstring may still describe the finance decision that set the rate at
        18 (`place_of_supply` does, and that provenance is worth keeping) -
        what must never come back is a rate baked into something a partner
        READS.
        """
        import ast
        import inspect
        for module in (invoices, invoices_export):
            tree = ast.parse(inspect.getsource(module))
            docs = set()
            for node in ast.walk(tree):
                body = getattr(node, 'body', None)
                if (isinstance(node, (ast.Module, ast.ClassDef,
                                      ast.FunctionDef, ast.AsyncFunctionDef))
                        and body and isinstance(body[0], ast.Expr)
                        and isinstance(body[0].value, ast.Constant)
                        and isinstance(body[0].value.value, str)):
                    docs.add(id(body[0].value))
            literals = [n.value for n in ast.walk(tree)
                        if isinstance(n, ast.Constant)
                        and isinstance(n.value, str) and id(n) not in docs]
            for text in literals:
                for bad in ('9.00', '18.00', '@18%', 'at 18%', 'at 9%'):
                    self.assertNotIn(
                        bad, text,
                        '%s re-hardcodes the GST rate: %r contains %r'
                        % (module.__name__, text[:80], bad))


class DocumentConfigTests(TestCase):
    """Unset resolves to None (no invented default) and writes are audited."""

    def test_unset_resolves_to_none(self):
        self.assertIsNone(document_config.home_state_code(JUL))
        self.assertIsNone(document_config.hsn_sac_code(JUL))
        self.assertIsNone(document_config.payment_terms(JUL))

    def test_append_is_audited_and_supersedes_by_month(self):
        document_config.append_config(
            models.DocumentConfigKey.HSN_SAC_CODE, '998311', date(2026, 6, 1))
        document_config.append_config(
            models.DocumentConfigKey.HSN_SAC_CODE, '997159', JUL)
        self.assertEqual(document_config.hsn_sac_code(date(2026, 6, 1)), '998311')
        self.assertEqual(document_config.hsn_sac_code(JUL), '997159')
        self.assertEqual(models.AuditLog.objects.filter(
            action=document_config.AUDIT_ACTION,
            entity_type='DocumentConfig').count(), 2)

    def test_loud_on_bad_input(self):
        with self.assertRaises(ValueError):
            document_config.append_config('NOPE', 'x', JUL)
        with self.assertRaises(ValueError):
            document_config.append_config(
                models.DocumentConfigKey.HSN_SAC_CODE, '   ', JUL)
        with self.assertRaises(ValueError):
            document_config.append_config(
                models.DocumentConfigKey.HOME_STATE_CODE, 'Maharashtra', JUL)


# ---------------------------------------------------------------------------
# PAY-4 / AUD-P3-002 + AUD-P3-005 - the printed ENTITY is config, not code
# ---------------------------------------------------------------------------

class EntityNameTests(InvoicesTestBase):
    """D-14 (Pooja, 2026-08-12): documents print SHRIGODA INSURANCE BROKERS
    LIMITED. The audit read 'BeyondSure' back out of the real stored workbook
    bytes, from three hardcoded literals."""

    SHRIGODA = 'SHRIGODA INSURANCE BROKERS LIMITED'

    def _set_entity(self):
        document_config.append_config(
            models.DocumentConfigKey.ENTITY_NAME, self.SHRIGODA, JUL)

    def test_unset_is_loud_never_a_default_name(self):
        self.assertIsNone(document_config.entity_name(JUL))
        marker = document_config.ENTITY_NOT_ON_RECORD
        mis = invoices.partner_mis_document(JUL, self.org.id)
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(mis['brand']['company'], marker)
        self.assertFalse(mis['brand']['company_on_record'])
        self.assertEqual(advice['brand']['company'], marker)
        self.assertEqual(advice['recipient']['name'], marker)
        # And no surface quietly re-introduces the old literal.
        self.assertNotIn('BeyondSure', str(mis))
        self.assertNotIn('BeyondSure', str(advice))

    def test_configured_entity_prints_on_both_documents(self):
        self._set_entity()
        mis = invoices.partner_mis_document(JUL, self.org.id)
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(mis['brand']['company'], self.SHRIGODA)
        self.assertTrue(mis['brand']['company_on_record'])
        self.assertEqual(advice['brand']['company'], self.SHRIGODA)
        self.assertEqual(advice['recipient']['name'], self.SHRIGODA)

    def test_it_reaches_the_stored_workbook_bytes(self):
        # Read back the way the audit did - from the xlsx, not the payload.
        self._set_entity()
        mis = invoices.partner_mis_document(JUL, self.org.id)
        ws = _load_ws(invoices_export.build_partner_mis_xlsx(mis))
        self.assertIn(self.SHRIGODA, str(ws.cell(row=1, column=1).value))
        subtitle = str(ws.cell(row=2, column=1).value)
        self.assertIn(self.SHRIGODA, subtitle)
        # PAY-5 in the same read: the unconditional literal is gone.
        self.assertNotIn('synthetic', subtitle.lower())

        advice = invoices.partner_payout_advice(JUL, self.org.id)
        ws2 = _load_ws(invoices_export.build_payout_advice_xlsx(advice))
        self.assertIn(self.SHRIGODA, str(ws2.cell(row=1, column=1).value))
        self.assertNotIn('synthetic',
                         str(ws2.cell(row=2, column=1).value).lower())

    def test_the_entity_is_versioned_like_every_other_document_field(self):
        document_config.append_config(
            models.DocumentConfigKey.ENTITY_NAME, 'Old Entity Pvt Ltd',
            date(2026, 6, 1))
        self._set_entity()
        self.assertEqual(document_config.entity_name(date(2026, 6, 1)),
                         'Old Entity Pvt Ltd')
        self.assertEqual(document_config.entity_name(JUL), self.SHRIGODA)
        self.assertTrue(models.AuditLog.objects.filter(
            action=document_config.AUDIT_ACTION).exists())


class PayoutAdviceTests(InvoicesTestBase):
    def setUp(self):
        super().setUp()
        # An intra-state pair, so the CGST/SGST assertions below are exercised
        # against a RESOLVED place of supply rather than an assumed one.
        _set_home_state('27')
        for p in (self.org, self.ind):
            p.state_code = '27'
            p.save()

    def test_instrument_is_a_payout_advice(self):
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(adv['doc_type'], 'payout_advice')
        self.assertEqual(adv['doc_type'], invoices.INSTRUMENT_DOC_TYPE)
        self.assertTrue(adv['advice_no'].startswith('BS-PA-'))
        self.assertIn('Payout Advice', adv['title'])

    def test_unset_document_fields_say_so_rather_than_invent(self):
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertIsNone(adv['hsn_sac'])
        self.assertIsNone(adv['payment_terms'])
        self.assertIsNone(adv['supplier']['gstin'])
        document_config.append_config(
            models.DocumentConfigKey.HSN_SAC_CODE, '997159', JUL)
        document_config.append_config(
            models.DocumentConfigKey.PAYMENT_TERMS, 'Net 30 days', JUL)
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(adv['hsn_sac'], '997159')
        self.assertEqual(adv['payment_terms'], 'Net 30 days')

    def test_reconciles_to_mis_and_splits_gst(self):
        mis = invoices.partner_mis_document(JUL, self.org.id)
        inv = invoices.partner_payout_advice(JUL, self.org.id)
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
        inv = invoices.partner_payout_advice(JUL, self.ind.id)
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
        p.state_code = '27'
        p.save()
        _payable(self._policy('ODD1', p), gross='155550.00', gst='27999.01',
                 tds='3111.00')
        inv = invoices.partner_payout_advice(JUL, p.id)
        self.assertEqual(Decimal(inv['gst']['cgst']) + Decimal(inv['gst']['sgst']),
                         Decimal('27999.01'))


# ---------------------------------------------------------------------------
# Stage-for-send (seam b: STAGED only)
# ---------------------------------------------------------------------------

class StageTests(InvoicesTestBase):
    def setUp(self):
        super().setUp()
        # PAY-12: this class STAGES; staging refuses an unsigned member, and a
        # real cycle signs before it marks anything ready to send.
        _sign_off()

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
# PAY-1 / AUD-P1-002 - SEQUENCE: generate-then-reconcile (RED->GREEN)
# ---------------------------------------------------------------------------

class ReconcileBeforeGenerateTests(InvoicesTestBase):
    """The audit's observed shape: a batch footed BEFORE reconciliation keeps
    its number while the screen re-derives the reconciled one. On the real July
    book that was Rs 62,436.51 stored against a Rs 3,405.92 entitlement."""

    def setUp(self):
        super().setUp()
        # PAY-12: this class STAGES; staging refuses an unsigned member, and a
        # real cycle signs before it marks anything ready to send.
        _sign_off()


    def _reconcile_org1_onto_hold(self):
        """Put ORG1 on a payout hold via an ordinary reconciliation - the
        exact mechanism that moved the number in the audit."""
        from core import recon
        from core.tests_recon import cell, make_run, stage_cells
        run = make_run(JUL)
        # A premium the insurer disagrees with -> MISMATCH -> payout hold.
        stage_cells(run, [cell('ORG1', self.ins.canonical_name,
                               premium='99999.00', incoming='2500.00')])
        recon.reconcile_run(run, [self.org1])
        return run

    def test_cycle_without_a_reconciled_run_is_named_loudly(self):
        note = invoices.unreconciled_note(JUL)
        self.assertIsNotNone(note)
        self.assertIn('no RECONCILED', note)
        self.assertIn('July 2026', note)
        self.assertEqual(invoices.build_index(JUL)['unreconciled_reason'],
                         note)
        self.assertEqual(
            invoices.build_detail(JUL, self.org.id)['unreconciled_reason'],
            note)

    def test_an_uploaded_run_is_not_a_reconciled_one(self):
        from core.tests_recon import make_run
        run = make_run(JUL)                     # status UPLOADED
        self.assertEqual(run.status, models.ReconciliationRunStatus.UPLOADED)
        self.assertIsNotNone(invoices.unreconciled_note(JUL))
        run.status = models.ReconciliationRunStatus.RECONCILED
        run.save(update_fields=['status'])
        self.assertIsNone(invoices.unreconciled_note(JUL))

    def test_generate_records_which_moment_the_figure_belongs_to(self):
        invoices.generate_batch(JUL, self.org.id)
        row = models.AuditLog.objects.filter(
            action='payout_batch_generated').order_by('-id').first()
        self.assertFalse(row.after_values['cycle_reconciled'])
        self.assertIsNone(row.after_values['reconciliation_run_id'])

    def test_generate_refuses_when_the_switch_is_on(self):
        with mock.patch.object(invoices, 'REQUIRE_RECONCILED_TO_GENERATE',
                               True):
            with self.assertRaises(ValueError) as ctx:
                invoices.generate_batch(JUL, self.org.id)
        self.assertIn('no RECONCILED', str(ctx.exception))
        self.assertFalse(models.PayoutBatch.objects.filter(
            month=JUL, partner=self.org,
            status=models.PayoutBatchStatus.GENERATED).exists())

    def test_a_batch_the_sheet_moved_under_is_flagged_everywhere(self):
        detail = invoices.generate_batch(JUL, self.org.id)
        self.assertEqual(detail['net']['net_payable'], '17400.00')
        self.assertIsNone(detail['drift_reason'])

        self._reconcile_org1_onto_hold()

        # The drawer, the index row, its KPI and the ledger row all say so.
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertIsNotNone(detail['drift_reason'])
        self.assertIn('STALE', detail['drift_reason'])
        self.assertIn('5800.00', detail['drift_reason'])    # live total
        self.assertIn('17400.00', detail['drift_reason'])   # footed total
        self.assertIn('-11600.00', detail['drift_reason'])  # the gap, named
        self.assertFalse(detail['can_stage'])

        index = invoices.build_index(JUL)
        org_row = [r for r in index['rows'] if r['partner_id'] == self.org.id][0]
        self.assertIsNotNone(org_row['drift_reason'])
        self.assertEqual(index['kpis']['stale'], 1)

        led = ledger.index(JUL)
        led_row = [r for r in led['rows']
                   if r['partner_id'] == self.org.id][0]
        self.assertIsNotNone(led_row['drift_reason'])
        self.assertEqual(led['kpis']['stale_count'], 1)

    def test_staging_a_stale_batch_is_refused(self):
        invoices.generate_batch(JUL, self.org.id)
        self._reconcile_org1_onto_hold()
        with self.assertRaises(ValueError) as ctx:
            invoices.stage_batch(JUL, self.org.id)
        self.assertIn('STALE', str(ctx.exception))
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org)
        self.assertEqual(batch.status, models.PayoutBatchStatus.GENERATED)
        # And the way out is the ordinary one: re-generate, then stage.
        invoices.generate_batch(JUL, self.org.id)
        detail = invoices.stage_batch(JUL, self.org.id)
        self.assertEqual(detail['status'], invoices.STAGED)

    def test_an_untouched_batch_is_never_called_stale(self):
        # The false-positive guard: generate, change nothing, and every
        # surface must stay quiet - a staleness flag that cries wolf on a
        # clean batch would be trained away within a week.
        invoices.generate_batch(JUL, self.org.id)
        invoices.generate_batch(JUL, self.ind.id)
        index = invoices.build_index(JUL)
        self.assertEqual(index['kpis']['stale'], 0)
        for row in index['rows']:
            self.assertIsNone(row['drift_reason'])
        self.assertEqual(ledger.index(JUL)['kpis']['stale_count'], 0)
        invoices.stage_batch(JUL, self.org.id)   # still stageable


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

    def test_advice_export_loads_back(self):
        doc = invoices.partner_payout_advice(JUL, self.org.id)
        ws = self._load(invoices_export.build_payout_advice_xlsx(doc))
        flat = [c.value for row in ws.iter_rows() for c in row if c.value is not None]
        self.assertIn(17400.0, flat)      # net payable
        self.assertIn(doc['advice_no'], flat)

    def test_export_withholds_the_split_it_cannot_attribute(self):
        # No place of supply on record: the export states the GST AMOUNT and
        # the WITHHELD marker - never a CGST/SGST split it cannot justify.
        doc = invoices.partner_payout_advice(JUL, self.org.id)
        ws = self._load(invoices_export.build_payout_advice_xlsx(doc))
        flat = [c.value for row in ws.iter_rows() for c in row if c.value is not None]
        self.assertIn(invoices_export.SPLIT_WITHHELD_MARKER, flat)
        self.assertIn(2700.0, flat)                       # the GST total
        self.assertNotIn(1350.0, flat)                    # the half-split
        self.assertIn(invoices_export._NOT_ON_RECORD, flat)

    def test_export_renders_igst_for_an_inter_state_partner(self):
        _set_home_state('27')
        self.org.state_code = '29'
        self.org.save()
        doc = invoices.partner_payout_advice(JUL, self.org.id)
        ws = self._load(invoices_export.build_payout_advice_xlsx(doc))
        flat = [c.value for row in ws.iter_rows() for c in row if c.value is not None]
        self.assertIn('IGST @18.00%', flat)
        self.assertIn(2700.0, flat)
        self.assertNotIn(invoices_export.SPLIT_WITHHELD_MARKER, flat)


# ---------------------------------------------------------------------------
# ADVICE FOOT (Pooja 2026-08-03): the printed arithmetic foots via an EXPLICIT
# rounding-adjustment line. Presentation only - no stored figure moves.
# ---------------------------------------------------------------------------

class RoundingAdjustmentTests(InvoicesTestBase):
    """The finance decision: "the payout advice columns add up exactly to the
    printed total; a small rounding adjustment of one paisa, wherever
    required, is perfectly fine." The delta is absorbed EXPLICITLY on its own
    labelled line, never folded into a component; net is the anchor."""

    def setUp(self):
        super().setUp()
        # The real worked row (docs/UPLOAD_DIAGNOSIS_2026-07-30.md):
        # 245.85 + 44.25 - 4.92 = 285.18, stored net 285.19 -> delta +0.01.
        self.drift = make_partner('Drift Partner', gst=True,
                                  tds_basis=models.TdsBasis.ORGANISATION)
        _engine_shaped(self._policy('DRIFT1', self.drift),
                       gross='245.85', gst='44.25', tds='4.92', net='285.19')

    def _load(self, wb):
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        return openpyxl.load_workbook(buf).active

    def _flat(self, ws):
        return [c.value for row in ws.iter_rows() for c in row
                if c.value is not None]

    def test_advice_vertical_identity_foots(self):
        adv = invoices.partner_payout_advice(JUL, self.drift.id)
        taxable = Decimal(adv['taxable_value'])
        gst_total = Decimal(adv['gst']['total'])
        tds = Decimal(adv['tds']['amount'])
        adjustment = Decimal(adv.get('rounding_adjustment') or '0')
        # THE decided identity: taxable + GST - TDS + adjustment = net.
        self.assertEqual(taxable + gst_total - tds + adjustment,
                         Decimal(adv['net_payable']))
        self.assertEqual(adv.get('rounding_adjustment'), '0.01')

    def test_mis_totals_row_cross_foots(self):
        doc = invoices.partner_mis_document(JUL, self.drift.id)
        t = doc['totals']
        adjustment = Decimal(doc.get('rounding_adjustment') or '0')
        self.assertEqual(
            Decimal(t['gross']) + Decimal(t['gst']) - Decimal(t['tds'])
            + adjustment,
            Decimal(t['net']))
        self.assertEqual(doc.get('rounding_adjustment'), '0.01')

    def test_negative_drift_is_signed(self):
        p = make_partner('Neg Partner', gst=True,
                         tds_basis=models.TdsBasis.ORGANISATION)
        _engine_shaped(self._policy('NEG1', p),
                       gross='245.85', gst='44.25', tds='4.92', net='285.17')
        adv = invoices.partner_payout_advice(JUL, p.id)
        self.assertEqual(adv['rounding_adjustment'], '-0.01')
        self.assertEqual(
            Decimal(adv['taxable_value']) + Decimal(adv['gst']['total'])
            - Decimal(adv['tds']['amount'])
            + Decimal(adv['rounding_adjustment']),
            Decimal(adv['net_payable']))

    def test_multi_row_drift_accumulates_within_bound(self):
        p = make_partner('Two Row Partner', gst=True,
                         tds_basis=models.TdsBasis.ORGANISATION)
        _engine_shaped(self._policy('TWO1', p),
                       gross='245.85', gst='44.25', tds='4.92', net='285.19')
        _engine_shaped(self._policy('TWO2', p),
                       gross='245.85', gst='44.25', tds='4.92', net='285.19')
        adv = invoices.partner_payout_advice(JUL, p.id)
        # Two rows each +0.01 -> +0.02, within the one-paisa-per-row bound.
        self.assertEqual(adv['rounding_adjustment'], '0.02')

    def test_absent_when_arithmetic_is_clean(self):
        # The org fixture foots by construction: NO adjustment line.
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertIsNone(adv['rounding_adjustment'])
        doc = invoices.partner_mis_document(JUL, self.org.id)
        self.assertIsNone(doc['rounding_adjustment'])

    def test_bound_violation_raises_loudly(self):
        # A 5-paise gap on ONE row is not D-1 rounding drift - it is a real
        # arithmetic defect upstream. LOUD, never absorbed into the line.
        p = make_partner('Broken Partner', gst=True,
                         tds_basis=models.TdsBasis.ORGANISATION)
        _engine_shaped(self._policy('BRK1', p),
                       gross='100.00', gst='18.00', tds='2.00', net='116.05')
        with self.assertRaises(ValueError):
            invoices.partner_payout_advice(JUL, p.id)
        with self.assertRaises(ValueError):
            invoices.partner_mis_document(JUL, p.id)

    def test_net_is_the_anchor_never_adjusted(self):
        # The batch persists the SAME summed net the advice prints, and the
        # ledger settles exactly that figure - the adjustment rides the
        # non-net side only.
        invoices.generate_batch(JUL, self.drift.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.drift)
        self.assertEqual(batch.total_net_payable, Decimal('285.19'))
        adv = invoices.partner_payout_advice(JUL, self.drift.id)
        self.assertEqual(Decimal(adv['net_payable']), Decimal('285.19'))
        row = ledger.record_payment(
            batch.id, models.LedgerPaymentStatus.PAID, '285.19', 'UTR-TEST-1', paid_on=PAID_ON)
        self.assertEqual(row['payment_status'], models.LedgerPaymentStatus.PAID)
        self.assertEqual(row['amount_paid'], '285.19')

    def test_advice_export_shows_the_adjustment_line(self):
        doc = invoices.partner_payout_advice(JUL, self.drift.id)
        flat = self._flat(self._load(
            invoices_export.build_payout_advice_xlsx(doc)))
        self.assertIn('Rounding adjustment', flat)
        self.assertIn(0.01, flat)
        self.assertIn(285.19, flat)   # net exports untouched

    def test_mis_export_shows_the_adjustment_line(self):
        doc = invoices.partner_mis_document(JUL, self.drift.id)
        flat = self._flat(self._load(
            invoices_export.build_partner_mis_xlsx(doc)))
        self.assertIn('Rounding adjustment', flat)
        self.assertIn(0.01, flat)

    def test_clean_exports_have_no_adjustment_line(self):
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        mis = invoices.partner_mis_document(JUL, self.org.id)
        for wb in (invoices_export.build_payout_advice_xlsx(adv),
                   invoices_export.build_partner_mis_xlsx(mis)):
            self.assertNotIn('Rounding adjustment',
                             self._flat(self._load(wb)))


# ---------------------------------------------------------------------------
# API surface + role gate
# ---------------------------------------------------------------------------

class InvoiceApiTests(APITestCase):
    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        # The engine reads GST_PCT from versioned config, and since s98 the
        # PRINTED rate resolves from it too. Every gst figure below IS 18% of
        # its gross (10000 -> 1800), so the config that produced them belongs
        # in the fixture; without it the documents correctly print NO rate.
        # All FOUR fixtures in this module share this setup and all four build
        # advices, so all four get it.
        _set_gst_pct('18')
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
        # PAY-12: signed HERE rather than in setUp - the rest of this class
        # exercises the unsigned fixture on purpose, and signing it wholesale
        # would quietly retire those cases.
        _sign_off()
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

    def test_bound_violation_is_a_loud_400_never_a_500(self):
        # ADVICE FOOT bound: cross-column drift beyond one paisa per payable
        # row is a real data defect. Every document surface refuses LOUDLY
        # (400 naming the drift) - and generate ROLLS BACK, so no defective
        # frozen artifact is ever stored.
        broken = make_partner('Broken Api Partner', gst=True,
                              tds_basis=models.TdsBasis.ORGANISATION)
        _engine_shaped(make_policy(broken, self.ins, policy_no='BRKA1',
                                   net_premium='100000.00', batch=self.batch),
                       gross='100.00', gst='18.00', tds='2.00', net='116.05')
        self.client.force_authenticate(self.finance)
        base = '/api/invoices/partner/%d' % broken.id
        for url in (base + '/invoice/?cycle=2026-07',
                    base + '/mis/?cycle=2026-07',
                    base + '/invoice/export/?cycle=2026-07',
                    base + '/mis/export/?cycle=2026-07'):
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 400, url)
            self.assertIn('drift', resp.data['detail'].lower())
        resp = self.client.post(base + '/generate/?cycle=2026-07')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('drift', resp.data['detail'].lower())
        self.assertFalse(
            models.PayoutBatch.objects.filter(partner=broken).exists())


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
        assert_no_engine_import(self, invoices, invoices_export)


# ---------------------------------------------------------------------------
# S-0 PIN (launch-blockers sprint, slice E): UNAPPROVED MONEY IS VISIBLE.
# invoices._split rides dashboard.PAYABLE_STATUSES (RECONCILED, CALCULATED) -
# it never asks whether a human signed. Combined with "nothing could be sent
# for approval" (slice C) that made a zero-signature payout package the DEFAULT
# outcome, not a corner case.
#
# DECIDED 2026-08-08 (Tanish, verbatim "For item one, yes, we flag it"): WARN
# and RECORD this cycle - the figure does not change and generation is not
# refused. REQUIRE_APPROVAL_TO_GENERATE flips that to a LOUD refusal in one
# line once the chain is proven (planned for after the 15th).
# ---------------------------------------------------------------------------

class UnapprovedMemberMarkerTests(InvoicesTestBase):
    """RED on HEAD: nothing counts unapproved members anywhere."""

    def _approve(self, record):
        record.status = models.CommissionStatus.APPROVED
        record.current_step = ''
        record.save(update_fields=['status', 'current_step'])

    def test_this_cycle_warns_and_does_not_refuse(self):
        self.assertFalse(invoices.REQUIRE_APPROVAL_TO_GENERATE)

    def test_index_row_reports_the_unapproved_count(self):
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner'] == 'Org Partner')
        # Both payable members are CALCULATED - nobody has signed either.
        self.assertEqual(row['unapproved_count'], 2)
        self.assertTrue(row['unapproved'])

    def test_an_approved_member_is_not_counted(self):
        self._approve(self.org1)
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner'] == 'Org Partner')
        self.assertEqual(row['unapproved_count'], 1)
        self._approve(self.org2)
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner'] == 'Org Partner')
        self.assertEqual(row['unapproved_count'], 0)
        self.assertFalse(row['unapproved'])

    def test_detail_reports_it_with_the_blocking_policies_named(self):
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertEqual(detail['unapproved']['count'], 2)
        self.assertIn('ORG1', detail['unapproved']['policy_nos'])
        self.assertIn('ORG2', detail['unapproved']['policy_nos'])
        # Generation is NOT blocked by it this cycle - only marked.
        self.assertIsNone(detail['generate_blocked_reason'])

    def test_a_fully_approved_partner_has_no_marker(self):
        self._approve(self.org1)
        self._approve(self.org2)
        self.assertIsNone(invoices.build_detail(JUL, self.org.id)['unapproved'])

    def test_generate_records_the_count_on_the_audit_row(self):
        invoices.generate_batch(JUL, self.org.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org)
        row = models.AuditLog.objects.get(action='payout_batch_generated',
                                          entity_id=str(batch.id))
        self.assertEqual(row.after_values['unapproved_members'], 2)
        # The money itself is untouched by the marker.
        self.assertEqual(batch.total_net_payable, Decimal('17400.00'))

    def test_both_documents_print_the_unapproved_line(self):
        mis = invoices.partner_mis_document(JUL, self.org.id)
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(mis['unapproved']['count'], 2)
        self.assertEqual(advice['unapproved']['count'], 2)
        for doc in (mis, advice):
            # A marker a reader can act on: it must NAME the gap, not hint.
            self.assertIn('approv', doc['unapproved']['note'].lower())

    def test_the_documents_drop_the_line_once_signed(self):
        self._approve(self.org1)
        self._approve(self.org2)
        self.assertIsNone(
            invoices.partner_mis_document(JUL, self.org.id)['unapproved'])
        self.assertIsNone(
            invoices.partner_payout_advice(JUL, self.org.id)['unapproved'])

    def test_both_xlsx_exports_print_the_unapproved_marker(self):
        mis = invoices_export.build_partner_mis_xlsx(
            invoices.partner_mis_document(JUL, self.org.id))
        advice = invoices_export.build_payout_advice_xlsx(
            invoices.partner_payout_advice(JUL, self.org.id))
        for wb in (mis, advice):
            buf = io.BytesIO()
            wb.save(buf)
            buf.seek(0)
            ws = openpyxl.load_workbook(buf).active
            text = '\n'.join(
                str(c.value) for row in ws.iter_rows() for c in row
                if c.value is not None)
            self.assertIn('NOT YET APPROVED', text)
            self.assertIn('ORG1', text)
            self.assertIn('ORG2', text)

    def _sheet_text(self, wb):
        buf = io.BytesIO()
        wb.save(buf)
        buf.seek(0)
        ws = openpyxl.load_workbook(buf).active
        return '\n'.join(str(c.value) for row in ws.iter_rows() for c in row
                          if c.value is not None)

    def test_the_exports_drop_the_marker_once_signed(self):
        # s107 follow-on 48 (AUD-A2-005 site 6): the name says EXPORTS,
        # plural, and only the MIS workbook was ever rebuilt - the payout
        # ADVICE, the instrument that actually goes to the partner, was
        # never checked in either state.
        before_mis = self._sheet_text(invoices_export.build_partner_mis_xlsx(
            invoices.partner_mis_document(JUL, self.org.id)))
        before_advice = self._sheet_text(
            invoices_export.build_payout_advice_xlsx(
                invoices.partner_payout_advice(JUL, self.org.id)))
        self.assertIn('NOT YET APPROVED', before_mis)
        self.assertIn('NOT YET APPROVED', before_advice,
                      'the marker must be on the ADVICE too, or dropping it '
                      'there proves nothing')

        self._approve(self.org1)
        self._approve(self.org2)

        after_mis = self._sheet_text(invoices_export.build_partner_mis_xlsx(
            invoices.partner_mis_document(JUL, self.org.id)))
        after_advice = self._sheet_text(
            invoices_export.build_payout_advice_xlsx(
                invoices.partner_payout_advice(JUL, self.org.id)))
        self.assertNotIn('NOT YET APPROVED', after_mis)
        self.assertNotIn('NOT YET APPROVED', after_advice)

    def _enqueue(self, record):
        """Put a record MID-CHAIN: signed at the earlier steps, waiting at
        Approve. status stays CALCULATED - only the FINAL step sets APPROVED."""
        record.current_step = models.ApprovalStep.APPROVE
        record.save(update_fields=['current_step'])

    def test_a_mid_chain_record_is_not_told_to_be_re_sent(self):
        # s71 review find: an intermediate APPROVE only advances current_step -
        # only the FINAL step sets status APPROVED. So a record with three
        # signatures still counts as unapproved, and telling its reader to
        # "send it for approval" is advice that cannot be followed (enqueue
        # refuses a record already in the chain).
        self._enqueue(self.org1)
        block = invoices.build_detail(JUL, self.org.id)['unapproved']
        self.assertEqual(block['count'], 2)
        self.assertEqual(block['not_sent'], ['ORG2'])
        self.assertEqual([r['policy_no'] for r in block['in_chain']], ['ORG1'])
        self.assertEqual(block['in_chain'][0]['step_label'], 'Approve')
        # Both instructions appear, because both cases are present.
        self.assertIn('Master Payout sheet', block['note'])
        self.assertIn('cannot be re-sent', block['note'])

    def test_an_all_mid_chain_partner_is_only_told_to_wait(self):
        self._enqueue(self.org1)
        self._enqueue(self.org2)
        note = invoices.build_detail(JUL, self.org.id)['unapproved']['note']
        self.assertIn('cannot be re-sent', note)
        self.assertNotIn('Master Payout sheet', note)

    def test_a_never_submitted_partner_is_only_told_to_send(self):
        note = invoices.build_detail(JUL, self.org.id)['unapproved']['note']
        self.assertIn('Master Payout sheet', note)
        self.assertNotIn('cannot be re-sent', note)


class RequireApprovalFlipTests(InvoicesTestBase):
    """s71 review find: the comment claimed flipping the constant was the only
    change needed, but can_generate did not consult it - the flip would have
    left an enabled Generate button that 400s on every press. Pinned here so
    the after-2026-08-15 flip really is one line."""

    def _flip(self, value):
        # Patch the module constant the way the real flip will edit it.
        self.addCleanup(setattr, invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                        invoices.REQUIRE_APPROVAL_TO_GENERATE)
        invoices.REQUIRE_APPROVAL_TO_GENERATE = value

    def test_this_cycle_the_affordance_is_offered(self):
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner'] == 'Org Partner')
        self.assertTrue(row['can_generate'])
        self.assertIsNone(row['hold_blocked_reason'])

    def test_flipped_the_affordance_goes_away_with_its_reason(self):
        self._flip(True)
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner'] == 'Org Partner')
        self.assertFalse(row['can_generate'])
        self.assertIn('ORG1', row['hold_blocked_reason'])
        detail = invoices.build_detail(JUL, self.org.id, user=None)
        self.assertFalse(detail['can_generate'])
        self.assertIn('no completed approval',
                      detail['generate_blocked_reason'])

    def test_flipped_generate_refuses_before_any_write(self):
        self._flip(True)
        with self.assertRaises(ValueError):
            invoices.generate_batch(JUL, self.org.id)
        self.assertFalse(models.PayoutBatch.objects.filter(
            partner=self.org).exists())

    def test_flipped_a_fully_approved_partner_still_generates(self):
        for rec in (self.org1, self.org2):
            rec.status = models.CommissionStatus.APPROVED
            rec.current_step = ''
            rec.save(update_fields=['status', 'current_step'])
        self._flip(True)
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner'] == 'Org Partner')
        self.assertTrue(row['can_generate'])
        invoices.generate_batch(JUL, self.org.id)
        self.assertTrue(models.PayoutBatch.objects.filter(
            partner=self.org).exists())


# ---------------------------------------------------------------------------
# PAY-12, DECIDED 2026-08-15. D-20 left it open while testing and said it had
# to be settled before a real cycle paid. The answer is an ASYMMETRY, and that
# asymmetry is the whole decision - so it is pinned here rather than described
# in a comment:
#
#   GENERATE stays open. Ops must be able to see what is owed before anyone
#   signs, and nothing leaves the building from GENERATED.
#   STAGE refuses. It is the platform telling a human READY TO SEND, and with
#   seam (b) that is the LAST machine-checkable moment before money leaves.
# ---------------------------------------------------------------------------

class StageRequiresApprovalTests(InvoicesTestBase):

    def setUp(self):
        super().setUp()
        self.fin = models.User.objects.create_user(
            'pay12fin', password='x', role=models.Role.FINANCE)

    def _approve_all(self):
        for rec in (self.org1, self.org2):
            rec.status = models.CommissionStatus.APPROVED
            rec.current_step = ''
            rec.save(update_fields=['status', 'current_step'])

    def _flag(self, value):
        self.addCleanup(setattr, invoices, 'REQUIRE_APPROVAL_TO_STAGE',
                        invoices.REQUIRE_APPROVAL_TO_STAGE)
        invoices.REQUIRE_APPROVAL_TO_STAGE = value

    def test_the_gate_is_ON_and_the_generate_one_is_deliberately_not(self):
        """THE decision, as two booleans. If someone 'tidies' these into one
        flag, the asymmetry is gone and this test says so."""
        self.assertTrue(invoices.REQUIRE_APPROVAL_TO_STAGE)
        self.assertFalse(invoices.REQUIRE_APPROVAL_TO_GENERATE)

    def test_generating_with_no_signatures_still_works(self):
        """Not an oversight - ops has to SEE the figure before chasing the
        signature, and GENERATED dispatches nothing."""
        detail = invoices.generate_batch(JUL, self.org.id)
        self.assertIsNotNone(detail['batch_id'])
        batch = models.PayoutBatch.objects.get(partner=self.org)
        self.assertEqual(batch.status, models.PayoutBatchStatus.GENERATED)

    def test_staging_it_is_REFUSED_and_nothing_moves(self):
        invoices.generate_batch(JUL, self.org.id)
        with self.assertRaises(ValueError) as ctx:
            invoices.stage_batch(JUL, self.org.id)
        msg = str(ctx.exception)
        self.assertIn('NOT READY TO SEND', msg)
        self.assertIn('ORG1', msg)          # the policies are NAMED
        self.assertIn('ORG2', msg)
        batch = models.PayoutBatch.objects.get(partner=self.org)
        self.assertEqual(batch.status, models.PayoutBatchStatus.GENERATED)

    def test_the_action_is_withheld_with_its_reason_attached(self):
        """No enabled button that 400s, and no button that vanishes in
        silence - the drawer renders stage_blocked_reason."""
        invoices.generate_batch(JUL, self.org.id)
        detail = invoices.build_detail(JUL, self.org.id,
                                       user=self.fin)
        self.assertFalse(detail['can_stage'])
        self.assertIn('NOT READY TO SEND', detail['stage_blocked_reason'])
        self.assertIn('ORG1', detail['stage_blocked_reason'])

    def test_one_missing_signature_is_enough(self):
        self.org1.status = models.CommissionStatus.APPROVED
        self.org1.current_step = ''
        self.org1.save(update_fields=['status', 'current_step'])
        invoices.generate_batch(JUL, self.org.id)
        with self.assertRaises(ValueError) as ctx:
            invoices.stage_batch(JUL, self.org.id)
        self.assertIn('ORG2', str(ctx.exception))
        self.assertNotIn('ORG1', str(ctx.exception))

    def test_a_fully_signed_package_stages(self):
        self._approve_all()
        invoices.generate_batch(JUL, self.org.id)
        detail = invoices.build_detail(JUL, self.org.id,
                                       user=self.fin)
        self.assertTrue(detail['can_stage'])
        self.assertIsNone(detail['stage_blocked_reason'])
        invoices.stage_batch(JUL, self.org.id)
        batch = models.PayoutBatch.objects.get(partner=self.org)
        self.assertEqual(batch.status, models.PayoutBatchStatus.STAGED)

    def test_a_stale_figure_reports_BEFORE_a_missing_signature(self):
        """Both stops apply; drift is the harder one and reporting the softer
        one would send the reader after the wrong fix."""
        self._approve_all()
        invoices.generate_batch(JUL, self.org.id)
        # the sheet MOVES under the footed batch, and a signature is withdrawn
        self.org2.net_payable = self.org2.net_payable + Decimal('100.00')
        self.org2.save(update_fields=['net_payable'])
        self.org1.status = models.CommissionStatus.CALCULATED
        self.org1.save(update_fields=['status'])
        detail = invoices.build_detail(JUL, self.org.id,
                                       user=self.fin)
        self.assertIn('STALE', detail['stage_blocked_reason'])
        self.assertNotIn('NOT READY TO SEND', detail['stage_blocked_reason'])
        with self.assertRaises(ValueError) as ctx:
            invoices.stage_batch(JUL, self.org.id)
        self.assertIn('STALE', str(ctx.exception))

    def test_with_the_flag_off_the_old_behaviour_returns(self):
        """The gate is a flag, not a rewrite - it can be taken back out
        without touching the stage path."""
        self._flag(False)
        invoices.generate_batch(JUL, self.org.id)
        detail = invoices.build_detail(JUL, self.org.id,
                                       user=self.fin)
        self.assertTrue(detail['can_stage'])
        self.assertIsNone(detail['stage_blocked_reason'])
        invoices.stage_batch(JUL, self.org.id)
        self.assertEqual(models.PayoutBatch.objects.get(partner=self.org)
                         .status, models.PayoutBatchStatus.STAGED)


class PayoutLifecycleGuardTests(InvoicesTestBase):
    """SPRINT_PAYOUT_GUARDS slice 1 - THE FATAL ONE: a payout batch that has
    already LEFT THE BUILDING (staged for send) or carries a recorded
    settlement fact must not be silently re-footed.

    Before this guard, generate_batch's get_or_create returned the existing
    batch in ANY state, overwrote all four totals, reset the status to
    GENERATED, and _store_generated_document(supersede=True) DELETED the frozen
    bytes of the advice that was actually sent - while the ledger row kept its
    old amount_paid against the new net and still counted as settled."""

    def setUp(self):
        super().setUp()
        # PAY-12: this class STAGES; staging refuses an unsigned member.
        _sign_off()

    def _generate(self):
        return invoices.generate_batch(JUL, self.org.id, actor=None)

    def _batch(self):
        return models.PayoutBatch.objects.get(month=JUL, partner=self.org,
                                              run_no=1)

    def _snapshot(self, batch):
        """Everything a silent re-foot would move: the four totals, the status,
        and the frozen documents (pk + sha256 - the byte identity)."""
        batch.refresh_from_db()
        docs = sorted(
            (d.kind, d.pk, d.sha256)
            for d in models.Document.objects.filter(payout_batch=batch))
        return {
            'gross': batch.total_gross_referral,
            'gst': batch.total_gst,
            'tds': batch.total_tds,
            'net': batch.total_net_payable,
            'status': batch.status,
            'documents': docs,
        }

    # --- the refusals ------------------------------------------------------

    def test_regenerate_refused_once_staged_and_nothing_moves(self):
        self._generate()
        invoices.stage_batch(JUL, self.org.id)
        before = self._snapshot(self._batch())
        self.assertEqual(before['status'], models.PayoutBatchStatus.STAGED)
        self.assertEqual(len(before['documents']), 2)

        with self.assertRaises(ValueError) as ctx:
            self._generate()
        msg = str(ctx.exception)
        self.assertIn('Staged', msg)
        self.assertIn('supplementary run', msg)

        # The whole point: totals, status AND the frozen bytes are untouched.
        self.assertEqual(self._snapshot(self._batch()), before)

    def test_regenerate_refused_once_a_payment_is_recorded(self):
        """A GENERATED batch that has been PAID is still beyond re-footing -
        the ledger validates amount_paid against the net only at record time."""
        detail = self._generate()
        batch = self._batch()
        ledger.record_payment(
            batch.id, models.LedgerPaymentStatus.PAID,
            detail['net']['net_payable'], 'UTR-SLICE1-001', paid_on=PAID_ON)
        before = self._snapshot(self._batch())
        self.assertEqual(before['status'], models.PayoutBatchStatus.GENERATED)

        with self.assertRaises(ValueError) as ctx:
            self._generate()
        msg = str(ctx.exception)
        self.assertIn('payment', msg.lower())
        self.assertIn('UTR-SLICE1-001', msg)
        self.assertEqual(self._snapshot(self._batch()), before)

    def test_regenerate_refused_once_a_partial_payment_is_recorded(self):
        self._generate()
        batch = self._batch()
        ledger.record_payment(
            batch.id, models.LedgerPaymentStatus.PARTIAL,
            Decimal('100.00'), 'UTR-SLICE1-002', paid_on=PAID_ON)
        before = self._snapshot(self._batch())
        with self.assertRaises(ValueError):
            self._generate()
        self.assertEqual(self._snapshot(self._batch()), before)

    def test_regenerate_refused_once_tds_is_deposited(self):
        """A recorded TDS deposit is a settlement fact against THIS batch's
        TDS figure - re-footing it desyncs the challan from the deduction."""
        self._generate()
        batch = self._batch()
        ledger.record_tds_deposit(batch.id, challan_ref='CHLN-SLICE1-003')
        before = self._snapshot(self._batch())
        with self.assertRaises(ValueError) as ctx:
            self._generate()
        self.assertIn('CHLN-SLICE1-003', str(ctx.exception))
        self.assertEqual(self._snapshot(self._batch()), before)

    def test_regenerate_refused_once_partner_gst_is_deposited(self):
        self._generate()
        batch = self._batch()
        ledger.record_gst_deposit(batch.id, gst_period='2026-07')
        before = self._snapshot(self._batch())
        with self.assertRaises(ValueError) as ctx:
            self._generate()
        self.assertIn('GST', str(ctx.exception))
        self.assertEqual(self._snapshot(self._batch()), before)

    # --- what must NOT regress --------------------------------------------

    def test_regenerate_still_allowed_while_generated_and_unsettled(self):
        """Re-generating an un-staged, unsettled draft is legitimate (a late
        approval / a released hold changes the scope) and must keep working."""
        self._generate()
        first = self._snapshot(self._batch())
        self._generate()
        after = self._snapshot(self._batch())
        self.assertEqual(after['status'], models.PayoutBatchStatus.GENERATED)
        self.assertEqual(after['net'], first['net'])
        # The documents were re-rendered (new rows), which is the intended
        # supersede - only the SENT copy is protected.
        self.assertEqual(len(after['documents']), 2)

    def test_first_generate_is_unaffected(self):
        self.assertIsNone(invoices.regenerate_block(None))
        detail = self._generate()
        self.assertEqual(detail['status'], invoices.GENERATED)

    # --- the affordance mirrors the rule (no button that 400s) ------------

    def test_can_generate_false_with_a_reason_once_staged(self):
        self._generate()
        invoices.stage_batch(JUL, self.org.id)
        admin = models.User.objects.create_user(
            'slice1admin', password='x', role=models.Role.ADMIN)
        detail = invoices.build_detail(JUL, self.org.id, admin)
        self.assertFalse(detail['can_generate'])
        self.assertIn('supplementary run', detail['generate_blocked_reason'])

    def test_index_row_can_generate_false_once_staged(self):
        self._generate()
        invoices.stage_batch(JUL, self.org.id)
        index = invoices.build_index(JUL)
        row = next(r for r in index['rows'] if r['partner_id'] == self.org.id)
        self.assertFalse(row['can_generate'])
        self.assertIn('supplementary run', row['generate_blocked_reason'])

    def test_can_generate_stays_true_while_generated(self):
        self._generate()
        admin = models.User.objects.create_user(
            'slice1admin2', password='x', role=models.Role.ADMIN)
        detail = invoices.build_detail(JUL, self.org.id, admin)
        self.assertTrue(detail['can_generate'])
        self.assertIsNone(detail['generate_blocked_reason'])


class PayoutLifecycleGuardApiTests(APITestCase):
    """The guard at the HTTP boundary: a re-generate past staging is a LOUD
    400 and writes NO audit row (deny before write)."""

    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        # The engine reads GST_PCT from versioned config, and since s98 the
        # PRINTED rate resolves from it too. Every gst figure below IS 18% of
        # its gross (10000 -> 1800), so the config that produced them belongs
        # in the fixture; without it the documents correctly print NO rate.
        # All FOUR fixtures in this module share this setup and all four build
        # advices, so all four get it.
        _set_gst_pct('18')
        self.partner = make_partner('Api Guard Partner', gst=False,
                                    tds_basis=models.TdsBasis.INDIVIDUAL)
        _payable(make_policy(self.partner, self.ins, policy_no='AG1',
                             net_premium='100000.00', batch=self.batch),
                 gross='9000.00', gst='0.00', tds='90.00')
        self.finance = models.User.objects.create_user(
            'slice1fin', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.finance)
        _sign_off()          # PAY-12: this fixture stages

    def _url(self, action):
        return '/api/invoices/partner/%d/%s/?cycle=2026-07' % (
            self.partner.id, action)

    def test_regenerate_past_staging_is_a_loud_400_with_no_audit_row(self):
        self.assertEqual(self.client.post(self._url('generate')).status_code,
                         200)
        self.assertEqual(self.client.post(self._url('stage')).status_code, 200)
        generated_before = models.AuditLog.objects.filter(
            action='payout_batch_generated').count()

        resp = self.client.post(self._url('generate'))
        self.assertEqual(resp.status_code, 400)
        self.assertIn('supplementary run', resp.data['detail'])
        self.assertEqual(
            models.AuditLog.objects.filter(
                action='payout_batch_generated').count(),
            generated_before)


class PayoutWithdrawTests(InvoicesTestBase):
    """s88 slice 5 - THE WAY OUT of the dead end slices 1+2 created.

    Staging was terminal: nothing moved a batch back from STAGED, and there is
    no un-link action, so once slice 1 refused a re-generate and slice 2
    refused an EDIT/REJECT, a record inside a staged batch could be neither
    corrected nor killed nor re-footed BY ANY ROUTE. Blocking a stop signal
    with no way to act on it is worse than the divergence it prevents.

    withdraw_batch is the missing door: STAGED -> GENERATED, audited, refused
    once a settlement fact exists (then it really is a finance decision).
    Everything else unlocks by ITSELF once the status moves, because both
    guards read the same batch_acted_on."""

    def setUp(self):
        super().setUp()
        # PAY-12: this class STAGES; staging refuses an unsigned member.
        _sign_off()

    def _generate_and_stage(self):
        invoices.generate_batch(JUL, self.org.id)
        invoices.stage_batch(JUL, self.org.id)
        return models.PayoutBatch.objects.get(month=JUL, partner=self.org)

    # --- the move ---------------------------------------------------------

    def test_withdraw_moves_staged_back_to_generated_and_audits_it(self):
        batch = self._generate_and_stage()
        net_before = batch.total_net_payable
        invoices.withdraw_batch(JUL, self.org.id, actor=None)
        batch.refresh_from_db()
        self.assertEqual(batch.status, models.PayoutBatchStatus.GENERATED)
        # A withdrawal is a status act, not a re-foot: the money does not move.
        self.assertEqual(batch.total_net_payable, net_before)
        row = models.AuditLog.objects.filter(
            action='payout_batch_withdrawn').get()
        self.assertEqual(row.entity_type, 'PayoutBatch')
        self.assertEqual(row.before_values['status'],
                         models.PayoutBatchStatus.STAGED)
        self.assertEqual(row.after_values['status'],
                         models.PayoutBatchStatus.GENERATED)

    def test_the_batch_leaves_the_send_log(self):
        self._generate_and_stage()
        self.assertTrue(any(r['partner_id'] == self.org.id
                            for r in invoices.send_log(JUL)['rows']))
        invoices.withdraw_batch(JUL, self.org.id)
        self.assertFalse(any(r['partner_id'] == self.org.id
                             for r in invoices.send_log(JUL)['rows']))

    # --- the loop is restored --------------------------------------------

    def test_regenerate_is_possible_again_after_a_withdrawal(self):
        self._generate_and_stage()
        with self.assertRaises(ValueError):
            invoices.generate_batch(JUL, self.org.id)     # slice 1 refuses
        invoices.withdraw_batch(JUL, self.org.id)
        detail = invoices.generate_batch(JUL, self.org.id)  # now allowed
        self.assertEqual(detail['status'], invoices.GENERATED)

    def test_the_approval_lock_releases_itself_after_a_withdrawal(self):
        """Slice 2's lock reads the SAME batch_acted_on, so withdrawing is all
        it takes - there is no second switch to remember."""
        from core import approvals
        batch = self._generate_and_stage()
        record = models.CommissionRecord.objects.filter(
            payout_batch=batch).first()
        self.assertIsNotNone(approvals.batch_lock_reason(record))
        invoices.withdraw_batch(JUL, self.org.id)
        record.refresh_from_db()
        self.assertIsNone(approvals.batch_lock_reason(record))

    # --- refusals ---------------------------------------------------------

    def test_withdraw_refused_when_the_batch_was_never_staged(self):
        invoices.generate_batch(JUL, self.org.id)
        with self.assertRaises(ValueError) as ctx:
            invoices.withdraw_batch(JUL, self.org.id)
        self.assertIn('Generated', str(ctx.exception))

    def test_withdraw_refused_when_there_is_no_batch(self):
        with self.assertRaises(ValueError):
            invoices.withdraw_batch(JUL, self.ind.id)

    def test_withdraw_refused_once_a_payment_is_recorded(self):
        """Past a recorded settlement it is no longer a withdrawal - it is a
        finance decision about money that has already moved."""
        batch = self._generate_and_stage()
        ledger.record_payment(
            batch.id, models.LedgerPaymentStatus.PAID,
            batch.total_net_payable, 'UTR-SLICE5-001', paid_on=PAID_ON)
        with self.assertRaises(ValueError) as ctx:
            invoices.withdraw_batch(JUL, self.org.id)
        self.assertIn('UTR-SLICE5-001', str(ctx.exception))
        batch.refresh_from_db()
        self.assertEqual(batch.status, models.PayoutBatchStatus.STAGED)

    # --- the affordance mirrors the rule ----------------------------------

    def test_can_withdraw_is_true_only_for_a_staged_batch_and_the_right_role(self):
        admin = models.User.objects.create_user(
            'slice5admin', password='x', role=models.Role.ADMIN)
        viewer = models.User.objects.create_user(
            'slice5view', password='x', role=models.Role.VIEWER)
        invoices.generate_batch(JUL, self.org.id)
        self.assertFalse(
            invoices.build_detail(JUL, self.org.id, admin)['can_withdraw'])
        invoices.stage_batch(JUL, self.org.id)
        self.assertTrue(
            invoices.build_detail(JUL, self.org.id, admin)['can_withdraw'])
        self.assertFalse(
            invoices.build_detail(JUL, self.org.id, viewer)['can_withdraw'])

    def test_a_settled_staged_batch_offers_no_withdrawal_and_says_why(self):
        admin = models.User.objects.create_user(
            'slice5admin2', password='x', role=models.Role.ADMIN)
        batch = self._generate_and_stage()
        ledger.record_payment(
            batch.id, models.LedgerPaymentStatus.PAID,
            batch.total_net_payable, 'UTR-SLICE5-002', paid_on=PAID_ON)
        detail = invoices.build_detail(JUL, self.org.id, admin)
        self.assertFalse(detail['can_withdraw'])
        self.assertIn('UTR-SLICE5-002', detail['withdraw_blocked_reason'])


class PayoutWithdrawApiTests(APITestCase):
    """The withdraw endpoint: Finance/Admin, audited, deny-before-write."""

    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        # The engine reads GST_PCT from versioned config, and since s98 the
        # PRINTED rate resolves from it too. Every gst figure below IS 18% of
        # its gross (10000 -> 1800), so the config that produced them belongs
        # in the fixture; without it the documents correctly print NO rate.
        # All FOUR fixtures in this module share this setup and all four build
        # advices, so all four get it.
        _set_gst_pct('18')
        self.partner = make_partner('Withdraw Api Partner', gst=False,
                                    tds_basis=models.TdsBasis.INDIVIDUAL)
        _payable(make_policy(self.partner, self.ins, policy_no='WD1',
                             net_premium='100000.00', batch=self.batch),
                 gross='9000.00', gst='0.00', tds='90.00')
        self.finance = models.User.objects.create_user(
            'slice5fin', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.finance)
        _sign_off()          # PAY-12: this fixture stages

    def _url(self, action):
        return '/api/invoices/partner/%d/%s/?cycle=2026-07' % (
            self.partner.id, action)

    def _stage(self):
        self.assertEqual(self.client.post(self._url('generate')).status_code,
                         200)
        self.assertEqual(self.client.post(self._url('stage')).status_code, 200)

    def test_finance_can_withdraw(self):
        self._stage()
        resp = self.client.post(self._url('withdraw'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], invoices.GENERATED)

    def test_viewer_refused_403_nothing_written(self):
        self._stage()
        viewer = models.User.objects.create_user(
            'slice5apiview', password='x', role=models.Role.VIEWER)
        self.client.force_authenticate(viewer)
        resp = self.client.post(self._url('withdraw'))
        self.assertEqual(resp.status_code, 403)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.partner)
        self.assertEqual(batch.status, models.PayoutBatchStatus.STAGED)
        self.assertFalse(models.AuditLog.objects.filter(
            action='payout_batch_withdrawn').exists())

    def test_withdrawing_an_unstaged_batch_is_a_loud_400(self):
        self.assertEqual(self.client.post(self._url('generate')).status_code,
                         200)
        resp = self.client.post(self._url('withdraw'))
        self.assertEqual(resp.status_code, 400)


class GstSplitRoundingTests(TestCase):
    """AUD-D1-005: the CGST/SGST split rounds HALF-UP - what its own docstring
    says AND what the platform's blessed D-1 decision says (round-at-END
    ROUND_HALF_UP to paise) - not Decimal's ROUND_HALF_EVEN context default,
    which a bare .quantize() silently inherits.

    Red pre-fix (s93, observed): test_exact_half_paisa_goes_to_cgst_not_sgst
    and test_half_up_never_favours_sgst both FAIL on the audit's own two
    observed values. Green after: 0 failures.

    NO RUPEE MOVES either way, and the exactness test below is the proof of
    that: it passed before the fix too. It is kept precisely because it is the
    property that makes this ATTRIBUTION rather than money - so a future
    'optimisation' that rounds both halves independently goes red here.
    """

    def test_exact_half_paisa_goes_to_cgst_not_sgst(self):
        # The audit's two observed cases, verbatim from AUD-D1-005.
        self.assertEqual(invoices._split_gst(Decimal('0.01')),
                         (Decimal('0.01'), Decimal('0.00')))
        self.assertEqual(invoices._split_gst(Decimal('28677.97')),
                         (Decimal('14338.99'), Decimal('14338.98')))

    def test_half_up_never_favours_sgst(self):
        # Sweep every paisa of two rupees: CGST is the rounded half and SGST
        # the remainder, so CGST may never come out SMALLER. Under half-even
        # it does, on every total whose half lands on an even paisa boundary.
        for paise in range(0, 200):
            total = Decimal(paise) / Decimal('100')
            cgst, sgst = invoices._split_gst(total)
            self.assertGreaterEqual(
                cgst, sgst, 'CGST < SGST on a total of %s' % total)

    def test_the_two_halves_always_sum_to_the_total_exactly(self):
        # The invariant that keeps this out of the money class: SGST is the
        # REMAINDER, never independently rounded, so no paisa is ever created
        # or lost regardless of rounding mode.
        for paise in range(0, 200):
            total = Decimal(paise) / Decimal('100')
            cgst, sgst = invoices._split_gst(total)
            self.assertEqual(cgst + sgst, total)

    def test_even_totals_are_untouched(self):
        # The common case must not move: an even total splits dead level.
        self.assertEqual(invoices._split_gst(Decimal('2700.00')),
                         (Decimal('1350.00'), Decimal('1350.00')))


# ---------------------------------------------------------------------------
# PAY-10 / AUD-P1-004 - the drift refusal NAMES the records
# ---------------------------------------------------------------------------

class DriftRefusalNamesRecordsTests(InvoicesTestBase):
    """The refusal used to state a delta and a bound and nothing else - the
    least useful sentence possible at the moment it fires. The audit hit it
    with one -40,968.41 override across 22 rows and the message could not say
    which row carried it."""

    def test_the_refusal_points_at_the_offending_record(self):
        # A record whose OWN columns are far off (the shape a bad override
        # produces): gross 10000 + gst 1800 - tds 200 = 11600, stored net 100.
        broken = _engine_shaped(self._policy('BAD1', self.ind),
                                gross='10000.00', gst='1800.00',
                                tds='200.00', net='100.00')
        with self.assertRaises(ValueError) as ctx:
            invoices.partner_mis_document(JUL, self.ind.id)
        msg = str(ctx.exception)
        self.assertIn('Cross-column drift', msg)
        self.assertIn('record %d' % broken.id, msg)
        self.assertIn('BAD1', msg)
        self.assertIn('its own columns are off by', msg)

    def test_a_distributed_drift_says_so_instead_of_naming_nobody(self):
        # Every row foots on its own columns but the total does not: the
        # message must not stay silent about that - it says where to look.
        from core import invoices as inv
        totals = {'gross': Decimal('100.00'), 'gst': Decimal('0.00'),
                  'tds': Decimal('0.00'), 'net': Decimal('500.00')}
        clean = [_payable(self._policy('CLEAN1', self.ind),
                          gross='100.00', gst='0.00', tds='0.00')]
        with self.assertRaises(ValueError) as ctx:
            inv._rounding_adjustment(totals, clean)
        self.assertIn('No single record accounts for it', str(ctx.exception))

    def test_a_negative_figure_is_named_as_such(self):
        from core import invoices as inv
        rec = _engine_shaped(self._policy('NEG1', self.ind),
                             gross='100.00', gst='0.00', tds='0.00',
                             net='-40968.41')
        totals = {'gross': Decimal('100.00'), 'gst': Decimal('0.00'),
                  'tds': Decimal('0.00'), 'net': Decimal('-40968.41')}
        with self.assertRaises(ValueError) as ctx:
            inv._rounding_adjustment(totals, [rec])
        self.assertIn('NEGATIVE figure', str(ctx.exception))
        self.assertIn('record %d' % rec.id, str(ctx.exception))


# RECALIBRATED s107 follow-on 12 (RECONGATE-1): the reconcile-before-
# generate gate is ON by default now (REQUIRE_RECONCILED_TO_GENERATE
# flipped True the day the first real reconciliation ran, D-20-measured).
# This module predates the gate and tests the payout/invoice machinery at large,
# not the gate; its fixtures never reconcile, so the module keeps the
# pre-flip default. The gate itself is tested UNMOCKED in
# tests_recon_scope (default-on pin, uncovered-refusal and
# covered-generate paths) - this patch narrows nothing there.
_RECON_GATE_OFF = mock.patch.object(
    invoices, 'REQUIRE_RECONCILED_TO_GENERATE', False)


def setUpModule():
    _RECON_GATE_OFF.start()


def tearDownModule():
    _RECON_GATE_OFF.stop()


# ---------------------------------------------------------------------------
# MIS-FORMAT-1: the client's own MIS format (Pooja 2026-09-16, go 2026-09-21)
# ---------------------------------------------------------------------------

class MisClientFormatTests(InvoicesTestBase):
    """The Partner MIS carries the CLIENT'S OWN 24 columns, labels verbatim
    from her Abchlor July book (correspondence/2026-09-16-partner-mis-
    format-RECEIVED.md). Policy FACTS print on every row - held included;
    computed referral figures keep the em-dash / HOLD rule on held rows.
    Supersedes MOTOR-MIS-1's Calc base/Base pair ON THIS DOCUMENT (the
    OD/TP columns carry the split; the approvals drawer keeps the full
    provenance chain - serializers.get_calc_base, untouched)."""

    CLIENT_LABELS = [
        'Segment', 'Partner Name.', 'Customer Name', 'Policy Issue Date',
        'Policy No.', 'Type Of Policy', 'Plan Type', 'Plan Name',
        'Vehicle Type', 'Company Name', 'Sum Assured', 'OD', 'TP',
        'Net Premium Paid', 'GST', 'Final Total Premium',
        'GST Non GST Status', 'Referal rates.', 'Gross Referral fee.',
        'GST.', 'Referral fee Payable.', 'TDS %.', 'TDS.',
        'NET PAYABLE (INCL- OF GST).',
    ]

    def setUp(self):
        super().setUp()
        # A motor row carrying every fact her book prints.
        mot = self._policy('MOT1', self.org, product=models.ProductLine.MOTOR)
        mot.od_amount = Decimal('5600.00')
        mot.tp_amount = Decimal('2100.00')
        mot.gst_amount = Decimal('1386.00')
        mot.sum_insured = Decimal('685000.00')
        mot.vehicle_type = 'PVT - 4W'
        mot.plan_type = 'Fresh'
        mot.segment = 'Motor'
        mot.issue_date = date(2026, 7, 17)
        mot.product_attributes = {'type_of_policy': 'Comprehensive',
                                  'plan_name': 'DRIVE SECURE'}
        mot.save()
        self.mot_row = _payable(mot, gross='759.32', gst='136.68',
                                tds='15.19')

    def _doc(self):
        return invoices.partner_mis_document(JUL, self.org.id)

    def _row(self, doc, policy_no):
        return next(r for r in doc['rows']
                    if r['cells']['policy_no'] == policy_no)

    def test_the_columns_are_the_clients_own_verbatim(self):
        cols = self._doc()['columns']
        self.assertEqual([c['label'] for c in cols], self.CLIENT_LABELS)
        by_key = {c['key']: c for c in cols}
        # Facts print on held rows; computed referral figures do not.
        for k in ('segment', 'partner_name', 'customer', 'issue_date',
                  'policy_no', 'type_of_policy', 'plan_type', 'plan_name',
                  'vehicle_type', 'company', 'sum_assured', 'od', 'tp',
                  'net_premium', 'premium_gst', 'total_premium',
                  'gst_status'):
            self.assertTrue(by_key[k].get('policy_fact'), k)
        for k in ('rate', 'gross', 'gst', 'fee_payable', 'tds_pct',
                  'tds', 'net'):
            self.assertFalse(by_key[k].get('policy_fact'), k)

    def test_a_motor_row_prints_its_captured_facts(self):
        c = self._row(self._doc(), 'MOT1')['cells']
        self.assertEqual(c['segment'], 'Motor')
        self.assertEqual(c['partner_name'], 'Org Partner')
        self.assertEqual(c['issue_date'], '17-07-2026')
        self.assertEqual(c['type_of_policy'], 'Comprehensive')
        self.assertEqual(c['plan_type'], 'Fresh')
        self.assertEqual(c['plan_name'], 'DRIVE SECURE')
        self.assertEqual(c['vehicle_type'], 'PVT - 4W')
        self.assertEqual(c['company'], 'Insurer A General Insurance Ltd')
        self.assertEqual(c['sum_assured'], '685000.00')
        self.assertEqual((c['od'], c['tp']), ('5600.00', '2100.00'))
        self.assertEqual(c['net_premium'], '100000.00')
        self.assertEqual(c['premium_gst'], '1386.00')
        # Her book's arithmetic: Final Total Premium = net + GST.
        self.assertEqual(c['total_premium'], '101386.00')
        self.assertEqual(c['gst_status'], 'GST')
        # Referral fee Payable = gross + its GST, to the paise.
        self.assertEqual(c['fee_payable'], '896.00')
        self.assertEqual(c['tds_pct'], '2.00')

    def test_uncaptured_facts_stay_blank_never_invented(self):
        c = self._row(self._doc(), 'ORG1')['cells']
        for k in ('sum_assured', 'od', 'tp', 'premium_gst'):
            self.assertIsNone(c[k], k)
        self.assertEqual(c['gst_status'], '')
        self.assertEqual(c['type_of_policy'], '')
        self.assertEqual(c['plan_name'], '')
        # GST unknown -> the total premium is the net (her book's blank-as-0)
        self.assertEqual(c['total_premium'], '100000.00')
        # segment falls back to the product line when the source had none
        self.assertEqual(c['segment'], 'Health')
        self.assertEqual(c['issue_date'], '01-07-2026')

    def test_a_held_row_prints_facts_and_holds_computed(self):
        row = self._row(self._doc(), 'ORGH')
        self.assertFalse(row['paid'])
        c = row['cells']
        self.assertEqual(c['net_premium'], '100000.00')
        self.assertEqual(c['segment'], 'Motor')
        for k in ('rate', 'gross', 'gst', 'fee_payable', 'tds_pct',
                  'tds', 'net'):
            self.assertIsNone(c[k], k)

    def test_totals_foot_facts_over_all_rows_and_referrals_over_paid(self):
        t = self._doc()['totals']
        self.assertEqual(t['partner_name'], 'Total (3 paid)')
        self.assertEqual(t['segment'], '')
        # Facts foot over EVERY row - the held ORGH's net premium included.
        self.assertEqual(t['net_premium'], '400000.00')
        self.assertEqual(t['od'], '5600.00')
        self.assertEqual(t['tp'], '2100.00')
        self.assertEqual(t['premium_gst'], '1386.00')
        # Unfooted in her book, unfooted here.
        self.assertIsNone(t['sum_assured'])
        self.assertIsNone(t['total_premium'])
        self.assertIsNone(t['rate'])
        self.assertIsNone(t['tds_pct'])
        # Referral money foots over the payable rows only, and the payable
        # column is exactly gross + GST.
        self.assertEqual(Decimal(t['fee_payable']),
                         Decimal(t['gross']) + Decimal(t['gst']))
        self.assertEqual(Decimal(t['net']),
                         Decimal(t['gross']) + Decimal(t['gst'])
                         - Decimal(t['tds']))

    def test_the_export_prints_her_headers_and_held_facts(self):
        # The held motor row carries a CAPTURED OD: the old builder printed
        # HOLD over every held money cell but net premium - the fact must
        # print (the policy_fact rule is exactly what this pins).
        held_policy = self.org_held.policy
        held_policy.od_amount = Decimal('4321.00')
        held_policy.save(update_fields=['od_amount'])
        doc = self._doc()
        ws = _load_ws(invoices_export.build_partner_mis_xlsx(doc))
        self.assertEqual([c.value for c in ws[4]][:24], self.CLIENT_LABELS)
        col = {c['label']: i for i, c in enumerate(doc['columns'], start=1)}
        held_r = next(
            r for r in range(5, ws.max_row + 1)
            if ws.cell(row=r, column=col['Policy No.']).value == 'ORGH')
        # The held row's FACTS are real figures; its computed cells HOLD.
        self.assertEqual(
            ws.cell(row=held_r, column=col['Net Premium Paid']).value,
            100000.0)
        self.assertEqual(
            ws.cell(row=held_r,
                    column=col['NET PAYABLE (INCL- OF GST).']).value,
            invoices_export.HOLD_MARKER)
        self.assertEqual(
            ws.cell(row=held_r, column=col['Gross Referral fee.']).value,
            invoices_export.HOLD_MARKER)
        self.assertEqual(ws.cell(row=held_r, column=col['OD']).value, 4321.0)

    def test_the_footnote_names_the_matrix_and_the_od_tp_columns(self):
        fn = self._doc()['footnote']
        self.assertIn('OD/TP basis matrix', fn)
        self.assertIn('OD and TP columns', fn)
        self.assertNotIn('Base column', fn)
        texts = [str(c.value) for row in _load_ws(
            invoices_export.build_partner_mis_xlsx(self._doc())).iter_rows()
            for c in row if c.value is not None]
        self.assertTrue(any('OD/TP basis matrix' in t for t in texts))


class RecoveryNettingTests(InvoicesTestBase):
    """GAP-S5a R2 (D-61): an OPEN recovery nets into the partner's next
    generated payout - oldest first, whole only if it fits - and every
    surface that states what the partner is paid says so: the batch
    (total_recovered / amount_payable), the two documents, the drawer, the
    index row, the ledger and the drift belt."""

    def setUp(self):
        super().setUp()
        self.jun_batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 6, 1), source=models.PolicySource.UPLOAD)
        self.n = 0

    def _paid_june_recovery(self, partner, gross, gst, tds, cancelled_on,
                            no=None):
        """A June policy of `partner`, PAID in a June batch, then cancelled
        -> an OPEN recovery of the paid figures, due July (D-46)."""
        from core import recoveries
        self.n += 1
        policy = make_policy(partner, self.ins,
                             policy_no=no or ('JUN-%d' % self.n),
                             net_premium='50000.00', batch=self.jun_batch,
                             issue_date=date(2026, 6, 3))
        record = _payable(policy, gross=gross, gst=gst, tds=tds)
        record.status = models.CommissionStatus.APPROVED
        # One June batch per paid record (month/partner/run is unique).
        record.payout_batch = models.PayoutBatch.objects.create(
            month=date(2026, 6, 1), partner=partner, run_no=self.n,
            status=models.PayoutBatchStatus.GENERATED,
            total_gross_referral=Decimal(gross), total_gst=Decimal(gst),
            total_tds=Decimal(tds), total_net_payable=record.net_payable)
        record.save(update_fields=['status', 'payout_batch'])
        return recoveries.record_cancellation(
            policy.pk, cancelled_on=cancelled_on, source='PARTNER',
            note='cancelled')['id']

    def _batch(self, partner=None):
        return models.PayoutBatch.objects.get(month=JUL,
                                              partner=partner or self.org)

    # --- the netting -------------------------------------------------------

    def test_generate_nets_an_open_recovery_and_states_the_amount_payable(self):
        rid = self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                       cancelled_on='2026-06-15')
        invoices.generate_batch(JUL, self.org.id)
        batch = self._batch()
        # The members' totals are untouched (net stays the anchor)...
        self.assertEqual(batch.total_net_payable, Decimal('17400.00'))
        # ...the recovery is netted, and what is paid is the difference.
        self.assertEqual(batch.total_recovered, Decimal('1160.00'))
        self.assertEqual(batch.amount_payable, Decimal('16240.00'))
        rec = models.Recovery.objects.get(pk=rid)
        self.assertEqual(rec.status, models.RecoveryStatus.APPLIED)
        self.assertEqual(rec.applied_batch_id, batch.id)
        self.assertEqual(rec.cycles_carried, 0)
        # Audited twice over: the recovery's own row and the batch's.
        applied = models.AuditLog.objects.get(action='RECOVERY_APPLIED')
        self.assertEqual(applied.entity_id, str(rid))
        self.assertEqual(applied.after_values['batch_id'], batch.id)
        self.assertEqual(applied.after_values['net_payable'], '1160.00')
        gen = models.AuditLog.objects.get(action='payout_batch_generated')
        self.assertEqual(gen.after_values['total_recovered'], '1160.00')
        self.assertEqual(gen.after_values['amount_payable'], '16240.00')
        self.assertEqual(gen.after_values['recoveries_applied'], [rid])
        self.assertEqual(gen.after_values['recovery_policy_nos'], ['JUN-1'])

    def test_nothing_open_means_zero_recovered_and_amount_equals_net(self):
        invoices.generate_batch(JUL, self.org.id)
        batch = self._batch()
        self.assertEqual(batch.total_recovered, Decimal('0.00'))
        self.assertEqual(batch.amount_payable, batch.total_net_payable)
        self.assertFalse(models.AuditLog.objects.filter(
            action='RECOVERY_APPLIED').exists())
        doc = invoices.partner_mis_document(JUL, self.org.id)
        self.assertIsNone(doc['recoveries'])
        self.assertEqual(doc['amount_payable'], '17400.00')

    def test_a_recovery_larger_than_the_net_is_carried_whole_not_split(self):
        rid = self._paid_june_recovery(self.org, '20000.00', '3600.00',
                                       '400.00', cancelled_on='2026-06-15')
        invoices.generate_batch(JUL, self.org.id)
        batch = self._batch()
        self.assertEqual(batch.total_recovered, Decimal('0.00'))
        self.assertEqual(batch.amount_payable, Decimal('17400.00'))
        rec = models.Recovery.objects.get(pk=rid)
        self.assertEqual(rec.status, models.RecoveryStatus.OPEN)
        self.assertIsNone(rec.applied_batch_id)

    def test_oldest_first_and_only_what_fits(self):
        old = self._paid_june_recovery(self.org, '300.00', '54.00', '6.00',
                                       cancelled_on='2026-05-20')   # Jun cycle
        big = self._paid_june_recovery(self.org, '15000.00', '2700.00',
                                       '300.00', cancelled_on='2026-06-02')
        # old = 348.00 (Jun cycle, carried 1 into Jul); big = 17400.00 fits
        # alone but not after old (room 17052) - so old applies, big waits.
        invoices.generate_batch(JUL, self.org.id)
        batch = self._batch()
        self.assertEqual(batch.total_recovered, Decimal('348.00'))
        self.assertEqual(models.Recovery.objects.get(pk=old).status,
                         models.RecoveryStatus.APPLIED)
        self.assertEqual(models.Recovery.objects.get(pk=old).cycles_carried, 1)
        self.assertEqual(models.Recovery.objects.get(pk=big).status,
                         models.RecoveryStatus.OPEN)

    def test_another_partners_recovery_never_nets_into_this_batch(self):
        self._paid_june_recovery(self.ind, '1000.00', '0.00', '10.00',
                                 cancelled_on='2026-06-15')
        invoices.generate_batch(JUL, self.org.id)
        self.assertEqual(self._batch().total_recovered, Decimal('0.00'))

    def test_a_recovery_due_next_month_does_not_net_yet(self):
        # Cancelled in July -> nets in AUGUST (D-46), not in July's payout.
        rid = self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                       cancelled_on='2026-07-02')
        invoices.generate_batch(JUL, self.org.id)
        self.assertEqual(self._batch().total_recovered, Decimal('0.00'))
        self.assertEqual(models.Recovery.objects.get(pk=rid).status,
                         models.RecoveryStatus.OPEN)

    # --- re-generate + drift ---------------------------------------------------

    def test_a_cancellation_recorded_after_generation_is_drift(self):
        invoices.generate_batch(JUL, self.org.id)
        self.assertIsNone(invoices.build_detail(JUL, self.org.id)['drift_reason'])
        self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                 cancelled_on='2026-06-15')
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertIn('STALE', detail['drift_reason'])
        self.assertIn('1 open recovery totalling 1160.00 (JUN-1)',
                      detail['drift_reason'])
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner_id'] == self.org.id)
        self.assertIn('open recovery', row['drift_reason'])
        # And staging is refused on it, like every drift.
        _sign_off()
        with self.assertRaises(ValueError) as ctx:
            invoices.stage_batch(JUL, self.org.id)
        self.assertIn('open recovery', str(ctx.exception))
        # A re-generate nets it and the drift clears.
        invoices.generate_batch(JUL, self.org.id)
        self.assertIsNone(invoices.build_detail(JUL, self.org.id)['drift_reason'])
        self.assertEqual(self._batch().total_recovered, Decimal('1160.00'))

    def test_regenerate_unapplies_then_reselects(self):
        rid = self._paid_june_recovery(self.org, '12000.00', '2160.00',
                                       '240.00', cancelled_on='2026-06-15')
        invoices.generate_batch(JUL, self.org.id)
        self.assertEqual(self._batch().total_recovered, Decimal('13920.00'))
        # The sheet moves: org1 (11600) is held; the live net is 5800 and
        # the applied 13920 no longer fits. The re-generate must re-open it
        # BEFORE the net is re-footed (the recovered-within-net constraint)
        # and leave it OPEN, amount payable 5800.
        self.org1.status = models.CommissionStatus.HOLD
        self.org1.hold_reason = 'moved'
        self.org1.save(update_fields=['status', 'hold_reason'])
        invoices.generate_batch(JUL, self.org.id)
        batch = self._batch()
        self.assertEqual(batch.total_net_payable, Decimal('5800.00'))
        self.assertEqual(batch.total_recovered, Decimal('0.00'))
        self.assertEqual(batch.amount_payable, Decimal('5800.00'))
        rec = models.Recovery.objects.get(pk=rid)
        self.assertEqual(rec.status, models.RecoveryStatus.OPEN)
        self.assertIsNone(rec.applied_batch_id)
        self.assertEqual(models.AuditLog.objects.filter(
            action='RECOVERY_UNAPPLIED', entity_id=str(rid)).count(), 1)

    def test_regenerate_with_the_same_scope_reapplies_once(self):
        rid = self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                       cancelled_on='2026-06-15')
        invoices.generate_batch(JUL, self.org.id)
        invoices.generate_batch(JUL, self.org.id)
        rec = models.Recovery.objects.get(pk=rid)
        self.assertEqual(rec.status, models.RecoveryStatus.APPLIED)
        self.assertEqual(rec.applied_batch_id, self._batch().id)
        self.assertEqual(models.AuditLog.objects.filter(
            action='RECOVERY_UNAPPLIED').count(), 1)
        self.assertEqual(models.AuditLog.objects.filter(
            action='RECOVERY_APPLIED').count(), 2)

    def test_withdraw_is_a_status_act_the_recovery_stays_applied(self):
        rid = self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                       cancelled_on='2026-06-15')
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        invoices.stage_batch(JUL, self.org.id)
        invoices.withdraw_batch(JUL, self.org.id)
        self.assertEqual(models.Recovery.objects.get(pk=rid).status,
                         models.RecoveryStatus.APPLIED)
        self.assertEqual(self._batch().total_recovered, Decimal('1160.00'))

    # --- the surfaces ----------------------------------------------------------

    def test_the_projection_says_what_would_net_before_generation(self):
        self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                 cancelled_on='2026-06-15')
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner_id'] == self.org.id)
        self.assertEqual(row['net_payable'], '17400.00')
        self.assertEqual(row['recovered'], '1160.00')
        self.assertEqual(row['recoveries_count'], 1)
        self.assertEqual(row['amount_payable'], '16240.00')
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertEqual(detail['net']['recovered'], '1160.00')
        self.assertEqual(detail['net']['amount_payable'], '16240.00')
        self.assertEqual(detail['recoveries']['count'], 1)
        self.assertEqual(detail['recoveries']['rows'][0]['policy_no'], 'JUN-1')
        # An on-hold partner has no statable figure - dashes, never 0.00.
        held = next(r for r in invoices.build_index(JUL)['rows']
                    if r['partner_id'] == self.held_only.id)
        self.assertIsNone(held['recovered'])
        self.assertIsNone(held['amount_payable'])

    def test_both_documents_print_the_deduction_and_reconcile(self):
        self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                 cancelled_on='2026-06-15')
        invoices.generate_batch(JUL, self.org.id)
        mis = invoices.partner_mis_document(JUL, self.org.id)
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        # The totals row / net payable stay the members' net...
        self.assertEqual(mis['totals']['net'], '17400.00')
        self.assertEqual(advice['net_payable'], '17400.00')
        self.assertEqual(advice['reconciles_to_mis'], '17400.00')
        # ...and both carry the same block and the same amount payable.
        self.assertEqual(mis['recoveries']['total'], '1160.00')
        self.assertEqual(mis['recoveries']['amount_payable'], '16240.00')
        self.assertEqual(mis['amount_payable'], '16240.00')
        self.assertEqual(advice['recoveries'], mis['recoveries'])
        self.assertEqual(advice['amount_payable'], '16240.00')
        line = mis['recoveries']['rows'][0]
        self.assertEqual(line['policy_no'], 'JUN-1')
        self.assertEqual(line['cancelled_on'], '2026-06-15')
        self.assertEqual((line['gross'], line['gst'], line['tds'], line['net']),
                         ('1000.00', '180.00', '20.00', '1160.00'))
        self.assertIn('month after the cancellation', mis['recoveries']['note'])

    def test_the_exports_carry_the_recovery_lines(self):
        self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                 cancelled_on='2026-06-15')
        invoices.generate_batch(JUL, self.org.id)
        mis = invoices.partner_mis_document(JUL, self.org.id)
        ws = _load_ws(invoices_export.build_partner_mis_xlsx(mis))
        flat = [c.value for row in ws.iter_rows() for c in row
                if c.value is not None]
        self.assertIn(17400.0, flat)
        self.assertIn(1160.0, flat)
        self.assertIn(16240.0, flat)
        self.assertIn('%s (1)' % invoices_export.RECOVERY_LABEL, flat)
        self.assertIn(invoices_export.AMOUNT_PAYABLE_LABEL, flat)
        self.assertIn(invoices_export.RECOVERY_BLOCK_TITLE, flat)
        self.assertTrue(any(isinstance(v, str) and v.startswith('JUN-1 - cancelled 2026-06-15')
                            for v in flat))
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        ws = _load_ws(invoices_export.build_payout_advice_xlsx(advice))
        cells = {(c.row, c.column): c.value for row in ws.iter_rows()
                 for c in row if c.value is not None}
        labels = {v: k for k, v in cells.items() if isinstance(v, str)}
        r_net = labels['Net payable'][0]
        r_less = labels['%s (1)' % invoices_export.RECOVERY_LABEL][0]
        r_amt = labels[invoices_export.AMOUNT_PAYABLE_LABEL][0]
        self.assertEqual(cells[(r_net, 2)], 17400.0)
        self.assertEqual(cells[(r_less, 2)], 1160.0)
        self.assertEqual(cells[(r_amt, 2)], 16240.0)
        self.assertTrue(r_net < r_less < r_amt)

    def test_no_recovery_no_lines(self):
        invoices.generate_batch(JUL, self.org.id)
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        ws = _load_ws(invoices_export.build_payout_advice_xlsx(advice))
        flat = [c.value for row in ws.iter_rows() for c in row
                if isinstance(c.value, str)]
        self.assertFalse(any(v.startswith(invoices_export.RECOVERY_LABEL)
                             for v in flat))
        self.assertNotIn(invoices_export.AMOUNT_PAYABLE_LABEL, flat)

    def test_the_send_log_and_ledger_row_carry_the_amount_payable(self):
        self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                 cancelled_on='2026-06-15')
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        invoices.stage_batch(JUL, self.org.id)
        row = next(r for r in invoices.send_log(JUL)['rows']
                   if r['partner_id'] == self.org.id)
        self.assertEqual(row['recovered'], '1160.00')
        self.assertEqual(row['amount_payable'], '16240.00')
        batch = self._batch()
        lrow = next(r for r in ledger.index(JUL)['rows']
                    if r['batch_id'] == batch.id)
        self.assertEqual(lrow['net_payable'], '17400.00')
        self.assertEqual(lrow['recovered'], '1160.00')
        self.assertEqual(lrow['amount_payable'], '16240.00')
        # The ledger settles the AMOUNT PAYABLE, not the members' net.
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(batch.id, models.LedgerPaymentStatus.PAID,
                                  '17400.00', 'UTR-1', paid_on=PAID_ON)
        self.assertIn('amount payable (net 17400.00 less recoveries 1160.00)',
                      str(ctx.exception))
        out = ledger.record_payment(batch.id, models.LedgerPaymentStatus.PAID,
                                    '16240.00', 'UTR-1', paid_on=PAID_ON)
        self.assertEqual(out['payment_status'], models.LedgerPaymentStatus.PAID)
        self.assertEqual(out['amount_paid'], '16240.00')

    def test_admin_lists_the_recovered_total(self):
        from core import admin
        self.assertIn('total_recovered', admin.PayoutBatchAdmin.list_display)


class PayoutBatchRecoveredConstraintTests(TestCase):
    """The two R2 CheckConstraints bite (RED) while valid shapes pass."""

    def setUp(self):
        self.partner = make_partner('Constraint Partner')

    def _batch(self, recovered, net='100.00', status=None, run_no=1):
        return models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner, run_no=run_no,
            status=status or models.PayoutBatchStatus.GENERATED,
            total_gross_referral=Decimal('100.00'), total_gst=Decimal('0.00'),
            total_tds=Decimal('0.00'),
            total_net_payable=None if net is None else Decimal(net),
            total_recovered=Decimal(recovered))

    def test_negative_recovered_is_unstorable(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._batch('-0.01')

    def test_recovered_beyond_the_net_is_unstorable(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            self._batch('100.01')

    def test_recovered_equal_to_the_net_is_a_zero_amount_payable(self):
        batch = self._batch('100.00')
        self.assertEqual(batch.amount_payable, Decimal('0.00'))

    def test_a_draft_with_no_net_carries_zero_recovered(self):
        batch = models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner,
            status=models.PayoutBatchStatus.DRAFT)
        self.assertEqual(batch.total_recovered, Decimal('0.00'))
        self.assertIsNone(batch.amount_payable)


# ---------------------------------------------------------------------------
# ADJ-1 build note 4 (D-39, s109 follow-on 7): the adjustment LINE and FOOT
# ---------------------------------------------------------------------------

class AdjustmentLineTests(InvoicesTestBase):
    """ADJ-1 build note 4 (D-39, s109 follow-on 7). A RELEASED partner
    adjustment prints as its own line on the advice and the MIS and FOOTS
    WITH the policy rows into the batch's four totals: it is additional
    referral fee, so its gross is taxable value and its GST, TDS and net are
    inside the document's own - the TDS the ledger says is due and the GST
    the advice states are the WHOLE document's. Every surface that states
    what the partner is paid says so: the batch, both documents and their
    frozen workbooks, the drawer, the index row, the send log, the ledger
    and the drift belt. The recovery room stays the members' net (D-61).
    RECALIBRATED the same day the class was written (the refuters): the
    first cut kept the line OUTSIDE the totals and added it to the amount
    payable, which left the adjustment's own TDS out of the ledger's
    TDS-due and its GST out of the advice's GST statement - a figure that
    PAYS rather than HOLDS."""

    # Org (GST-registered organisation): members 15,000 / 2,700 / 300 /
    # 17,400; one released REWARD on 10,000 -> 1,800 / 200 / 11,600; the
    # whole document 25,000 / 4,500 / 500 / 29,000.
    def setUp(self):
        super().setUp()
        # An adjustment's figures derive from CONFIG effective for its cycle
        # (calc_runs.adjustment_figures): the fixture already carries GST
        # 18%; the TDS % per basis is added here, effective before July.
        # (INDIVIDUAL at 2% too: the fixture's records all carry tds_pct 2,
        # and generate_batch REFUSES a partner whose basis resolves to a
        # different rate than its records were computed at - AUD-B7-002.)
        for basis, pct in ((models.TdsBasis.ORGANISATION, '2'),
                           (models.TdsBasis.INDIVIDUAL, '2')):
            models.CalcConfig.objects.create(
                key=models.ConfigKey.TDS_PCT, qualifier=basis,
                value=Decimal(pct), effective_month=date(2026, 1, 1),
                note='test')
        mk = models.User.objects.create_user
        self.ops = mk('adj_ops', password='pw', role=models.Role.OPERATIONS)
        self.ops2 = mk('adj_ops2', password='pw', role=models.Role.OPERATIONS)
        self.fin = mk('adj_fin', password='pw', role=models.Role.FINANCE)
        self.fin2 = mk('adj_fin2', password='pw', role=models.Role.FINANCE)
        self.jun_batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 6, 1), source=models.PolicySource.UPLOAD)
        self.n = 0

    def _released(self, partner=None, cycle='2026-07', gross='10000.00',
                  kind='REWARD',
                  reason='reward on the June policy, agreed by mail'):
        from core import adjustments
        e = adjustments.create_draft(self.ops, (partner or self.org).pk, cycle,
                                     kind, gross, reason)
        e = adjustments.submit(e.pk, self.ops)
        e = adjustments.decide(e.pk, self.ops2, 'APPROVE')
        e = adjustments.decide(e.pk, self.fin, 'APPROVE')
        return adjustments.decide(e.pk, self.fin2, 'APPROVE')

    def _paid_june_recovery(self, partner, gross, gst, tds, cancelled_on):
        """The R2 fixture: a June policy PAID in a June batch, then cancelled
        -> an OPEN recovery of the paid figures, due July."""
        from core import recoveries
        self.n += 1
        policy = make_policy(partner, self.ins, policy_no='AJUN-%d' % self.n,
                             net_premium='50000.00', batch=self.jun_batch,
                             issue_date=date(2026, 6, 3))
        record = _payable(policy, gross=gross, gst=gst, tds=tds)
        record.status = models.CommissionStatus.APPROVED
        record.payout_batch = models.PayoutBatch.objects.create(
            month=date(2026, 6, 1), partner=partner, run_no=self.n,
            status=models.PayoutBatchStatus.GENERATED,
            total_gross_referral=Decimal(gross), total_gst=Decimal(gst),
            total_tds=Decimal(tds), total_net_payable=record.net_payable)
        record.save(update_fields=['status', 'payout_batch'])
        return recoveries.record_cancellation(
            policy.pk, cancelled_on=cancelled_on, source='PARTNER',
            note='cancelled')['id']

    def _batch(self, partner=None):
        return models.PayoutBatch.objects.get(month=JUL,
                                              partner=partner or self.org)

    @staticmethod
    def _cells(ws):
        cells = {(c.row, c.column): c.value for row in ws.iter_rows()
                 for c in row if c.value is not None}
        labels = {v: k for k, v in cells.items() if isinstance(v, str)}
        return cells, labels

    def _index_row(self, partner):
        return next(r for r in invoices.build_index(JUL)['rows']
                    if r['partner_id'] == partner.id)

    # --- the foot ------------------------------------------------------------

    def test_generate_foots_the_line_into_the_four_totals(self):
        e = self._released()
        invoices.generate_batch(JUL, self.org.id, self.fin)
        batch = self._batch()
        # The whole document: members + the line, in every column...
        self.assertEqual(batch.total_gross_referral, Decimal('25000.00'))
        self.assertEqual(batch.total_gst, Decimal('4500.00'))
        self.assertEqual(batch.total_tds, Decimal('500.00'))
        self.assertEqual(batch.total_net_payable, Decimal('29000.00'))
        # ...of which the adjustment line (inside, never added again)...
        self.assertEqual(batch.total_adjustments, Decimal('11600.00'))
        self.assertEqual(batch.total_recovered, Decimal('0.00'))
        self.assertEqual(batch.amount_payable, Decimal('29000.00'))
        # ...the partner invoice record carries the document's figures...
        inv = batch.invoices.get(party=models.InvoiceParty.PARTNER)
        self.assertEqual((inv.amount, inv.gst_amount),
                         (Decimal('29000.00'), Decimal('4500.00')))
        # ...and the entry names the batch.
        e.refresh_from_db()
        self.assertEqual(e.payout_batch_id, batch.id)
        applied = models.AuditLog.objects.get(action='adjustment_applied')
        self.assertEqual(applied.entity_id, str(e.pk))
        self.assertEqual(applied.after_values['batch_id'], batch.id)
        self.assertEqual(applied.after_values['advice_line'], 'Adjustment - Reward')
        self.assertEqual(applied.after_values['tds_amount'], '200.00')
        gen = models.AuditLog.objects.get(action='payout_batch_generated')
        self.assertEqual(gen.after_values['total_net_payable'], '29000.00')
        self.assertEqual(gen.after_values['members_net_payable'], '17400.00')
        self.assertEqual(gen.after_values['total_adjustments'], '11600.00')
        self.assertEqual(gen.after_values['amount_payable'], '29000.00')
        self.assertEqual(gen.after_values['adjustments_applied'], [e.pk])
        self.assertEqual(gen.after_values['adjustment_lines'],
                         ['Adjustment - Reward'])

    def test_nothing_released_changes_nothing(self):
        invoices.generate_batch(JUL, self.org.id)
        batch = self._batch()
        self.assertEqual(batch.total_net_payable, Decimal('17400.00'))
        self.assertEqual(batch.total_adjustments, Decimal('0.00'))
        self.assertEqual(batch.amount_payable, Decimal('17400.00'))
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertIsNone(advice['adjustments'])
        self.assertEqual(advice['taxable_value'], '15000.00')
        self.assertEqual(advice['referral_fees'], '15000.00')
        mis = invoices.partner_mis_document(JUL, self.org.id)
        self.assertIsNone(mis['adjustments'])
        self.assertEqual(mis['totals']['partner_name'], 'Total (2 paid)')
        self.assertEqual([r['status'] for r in mis['rows']
                          if r['status'] == 'adjustment'], [])
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertIsNone(detail['adjustments'])
        self.assertEqual(detail['net']['adjustments'], '0.00')
        row = self._index_row(self.org)
        self.assertEqual((row['adjustments_total'], row['adjustments_count']),
                         ('0.00', 0))
        self.assertFalse(models.AuditLog.objects.filter(
            action='adjustment_applied').exists())

    # --- the documents -------------------------------------------------------

    def test_both_documents_carry_the_line_inside_their_totals(self):
        e = self._released()
        invoices.generate_batch(JUL, self.org.id)
        mis = invoices.partner_mis_document(JUL, self.org.id)
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        # The advice: taxable value, GST, TDS and net are the WHOLE document's
        self.assertEqual(advice['taxable_value'], '25000.00')
        self.assertEqual(advice['referral_fees'], '15000.00')
        self.assertEqual(advice['gst']['total'], '4500.00')
        self.assertEqual(advice['tds']['amount'], '500.00')
        self.assertEqual(advice['tds']['pct'], '2.00')
        self.assertEqual(advice['tds']['basis_label'], 'Organisation')
        self.assertEqual(advice['net_payable'], '29000.00')
        self.assertEqual(advice['amount_payable'], '29000.00')
        # ...and it still reconciles to the MIS, whose totals row foots the
        # line with the policy rows.
        self.assertEqual(advice['reconciles_to_mis'], '29000.00')
        self.assertEqual(mis['totals']['net'], '29000.00')
        self.assertEqual(mis['totals']['gross'], '25000.00')
        self.assertEqual(mis['totals']['gst'], '4500.00')
        self.assertEqual(mis['totals']['tds'], '500.00')
        self.assertEqual(mis['totals']['partner_name'],
                         'Total (2 paid + 1 adjustment)')
        # The MIS row: its own row under the policy rows, before the held
        line_rows = [r for r in mis['rows'] if r['status'] == 'adjustment']
        self.assertEqual(len(line_rows), 1)
        row = line_rows[0]
        self.assertEqual(row['id'], 'adjustment-%d' % e.pk)
        self.assertEqual((row['record_id'], row['adjustment_id'], row['paid']),
                         (None, e.pk, True))
        self.assertEqual(row['cells']['policy_no'], 'Adjustment - Reward')
        self.assertEqual(row['cells']['type_of_policy'],
                         'Partner adjustment - Reward')
        self.assertEqual(row['cells']['fee_payable'], '11800.00')
        self.assertEqual((row['cells']['gross'], row['cells']['gst'],
                          row['cells']['tds'], row['cells']['net']),
                         ('10000.00', '1800.00', '200.00', '11600.00'))
        self.assertIsNone(row['cells']['net_premium'])
        ids = [r['id'] for r in mis['rows']]
        paid_ids = [r['id'] for r in mis['rows'] if r['paid'] and r['status'] != 'adjustment']
        held_ids = [r['id'] for r in mis['rows'] if not r['paid']]
        self.assertTrue(max(ids.index(i) for i in paid_ids) < ids.index(row['id'])
                        < min(ids.index(i) for i in held_ids))
        # Both carry the SAME block.
        self.assertEqual(advice['adjustments'], mis['adjustments'])
        blk = advice['adjustments']
        self.assertEqual((blk['count'], blk['total'], blk['gross_total'],
                          blk['gst_total'], blk['tds_total']),
                         (1, '11600.00', '10000.00', '1800.00', '200.00'))
        line = blk['rows'][0]
        self.assertEqual(line['label'], 'Adjustment - Reward')
        self.assertEqual(line['adjustment_id'], e.pk)
        self.assertEqual((line['kind'], line['kind_label']), ('REWARD', 'Reward'))
        self.assertEqual((line['gross'], line['gst'], line['tds'], line['net']),
                         ('10000.00', '1800.00', '200.00', '11600.00'))
        self.assertEqual(line['reason'], 'reward on the June policy, agreed by mail')
        self.assertEqual((line['cycle_month'], line['cycle_label']),
                         ('2026-07-01', 'July 2026'))
        self.assertIn('footed with the policy rows', blk['note'])
        # the whole-document zero verdict is not fooled by zero-net members
        self.assertIsNone(advice['zero_payout'])

    def test_the_exports_carry_the_line_in_its_own_row_and_columns(self):
        self._released()
        invoices.generate_batch(JUL, self.org.id)
        mis = invoices.partner_mis_document(JUL, self.org.id)
        cells, labels = self._cells(_load_ws(
            invoices_export.build_partner_mis_xlsx(mis)))
        col = {c['label']: i for i, c in enumerate(mis['columns'], start=1)}
        r_line = labels['Adjustment - Reward'][0]
        self.assertEqual(cells[(r_line, col['Gross Referral fee.'])], 10000.0)
        self.assertEqual(cells[(r_line, col['GST.'])], 1800.0)
        self.assertEqual(cells[(r_line, col['TDS.'])], 200.0)
        self.assertEqual(
            cells[(r_line, col['NET PAYABLE (INCL- OF GST).'])], 11600.0)
        self.assertEqual(cells[(r_line, col['Type Of Policy'])],
                         'Partner adjustment - Reward')
        r_total = labels['Total (2 paid + 1 adjustment)'][0]
        self.assertEqual(
            cells[(r_total, col['NET PAYABLE (INCL- OF GST).'])], 29000.0)
        self.assertEqual(cells[(r_total, col['TDS.'])], 500.0)
        self.assertTrue(r_line < r_total)
        # no recoveries: no amount-payable line, the totals row IS it
        self.assertNotIn(invoices_export.AMOUNT_PAYABLE_LABEL, labels)
        self.assertIn(invoices_export.ADJUSTMENT_BLOCK_TITLE, labels)
        self.assertTrue(any(
            v.startswith('Adjustment - Reward - reward on the June policy')
            and v.endswith('gross 10000.00, GST 1800.00, TDS 200.00, net 11600.00')
            for v in labels))
        # the advice: the composition above the taxable value, then the
        # whole document's figures
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        cells, labels = self._cells(_load_ws(
            invoices_export.build_payout_advice_xlsx(advice)))
        r_fees = labels[invoices_export.REFERRAL_FEES_LABEL][0]
        r_line = labels['Adjustment - Reward'][0]
        r_tax = labels['Taxable value (referral fees)'][0]
        r_net = labels['Net payable'][0]
        self.assertEqual(cells[(r_fees, 2)], 15000.0)
        self.assertEqual(cells[(r_line, 2)], 10000.0)
        self.assertEqual(cells[(r_tax, 2)], 25000.0)
        self.assertEqual(cells[(r_net, 2)], 29000.0)
        self.assertTrue(r_fees < r_line < r_tax < r_net)
        r_tds = next(k[0] for k, v in cells.items()
                     if isinstance(v, str) and v.startswith('TDS u/s 194H'))
        self.assertEqual(cells[(r_tds, 2)], 500.0)
        self.assertNotIn(invoices_export.AMOUNT_PAYABLE_LABEL, labels)
        self.assertIn(invoices_export.ADJUSTMENT_BLOCK_TITLE, labels)

    def test_two_lines_and_a_carried_cycle(self):
        # A June-cycle release with NO June batch for the Org carries to
        # July's payout, its line names its cycle, and both foot.
        jun = self._released(cycle='2026-06', gross='1000.00', kind='CORRECTION',
                             reason='premium corrected after the June run')
        jul = self._released()
        invoices.generate_batch(JUL, self.org.id)
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        blk = advice['adjustments']
        self.assertEqual(blk['count'], 2)
        self.assertEqual([r['label'] for r in blk['rows']],
                         ['Adjustment - Correction (for June 2026)',
                          'Adjustment - Reward'])
        self.assertEqual(blk['total'], '12760.00')          # 1160 + 11600
        self.assertEqual(advice['taxable_value'], '26000.00')
        self.assertEqual(advice['net_payable'], '30160.00')
        batch = self._batch()
        self.assertEqual(batch.total_net_payable, Decimal('30160.00'))
        self.assertEqual(batch.total_adjustments, Decimal('12760.00'))
        jun.refresh_from_db()
        jul.refresh_from_db()
        self.assertEqual((jun.payout_batch_id, jul.payout_batch_id),
                         (batch.id, batch.id))
        mis = invoices.partner_mis_document(JUL, self.org.id)
        self.assertEqual(mis['totals']['partner_name'],
                         'Total (2 paid + 2 adjustments)')
        self.assertEqual([r['cells']['policy_no'] for r in mis['rows']
                          if r['status'] == 'adjustment'],
                         ['Adjustment - Correction (for June 2026)',
                          'Adjustment - Reward'])
        # the drawer's word for the carried entry is the printed line
        from core import adjustments
        self.assertEqual(adjustments.detail(jun.pk, self.fin)['advice_line_label'],
                         'Adjustment - Correction (for June 2026)')

    def test_what_does_not_print(self):
        from core import adjustments
        # a later cycle's release, an in-chain entry and another partner's
        # release: none reaches the Org's July advice
        self._released(cycle='2026-08')
        d = adjustments.create_draft(self.ops, self.org.pk, '2026-07', 'REWARD',
                                     '500.00', 'still in the chain, not released')
        adjustments.submit(d.pk, self.ops)
        self._released(partner=self.ind, gross='1000.00')
        invoices.generate_batch(JUL, self.org.id)
        self.assertEqual(self._batch().total_adjustments, Decimal('0.00'))
        self.assertEqual(self._batch().total_net_payable, Decimal('17400.00'))
        self.assertIsNone(invoices.partner_payout_advice(JUL, self.org.id)['adjustments'])
        # the individual's own payout prints THEIRS - non-GST, so the line
        # carries an explicit 0.00 GST (never NULL, never a guess) and the
        # individual basis rate the config resolves for it; the document
        # stays 'GST not applicable' because no GST is in the money
        invoices.generate_batch(JUL, self.ind.id)
        adv = invoices.partner_payout_advice(JUL, self.ind.id)
        line = adv['adjustments']['rows'][0]
        self.assertEqual((line['gross'], line['gst'], line['tds'], line['net']),
                         ('1000.00', '0.00', '20.00', '980.00'))
        self.assertEqual(adv['taxable_value'], '9000.00')
        self.assertEqual(adv['tds']['amount'], '100.00')
        self.assertEqual(adv['net_payable'], '8900.00')
        self.assertEqual(adv['amount_payable'], '8900.00')
        self.assertIsNotNone(adv['gst_not_applicable_note'])
        self.assertFalse(adv['gst']['applicable'])
        self.assertEqual(self._batch(self.ind).total_tds, Decimal('100.00'))

    def test_a_line_never_hides_behind_a_zero_verdict(self):
        # members netting to ZERO plus a released line: the document pays
        # the line, and says so - no 'totals ZERO' beside a payable amount
        for r in (self.org1, self.org2):
            r.gross_referral = r.gst_amount = r.tds_amount = ZERO_MONEY
            r.final_referral = r.net_payable = ZERO_MONEY
            r.save()
        self._released(gross='1000.00')
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(advice['net_payable'], '1160.00')
        self.assertEqual(advice['amount_payable'], '1160.00')
        z = advice['zero_payout']
        self.assertFalse(z['whole_document'])
        self.assertEqual(z['rows'], 2)

    # --- the belts -----------------------------------------------------------

    def test_a_release_after_generate_is_drift_and_staging_refuses(self):
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        self.assertIsNone(invoices.build_detail(JUL, self.org.id)['drift_reason'])
        e = self._released()
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertIn('1 released adjustment totalling 11600.00 '
                      '(Adjustment - Reward) would print on it and does not',
                      detail['drift_reason'])
        self.assertFalse(detail['can_stage'])
        self.assertIsNotNone(self._index_row(self.org)['drift_reason'])
        self.assertEqual(invoices.build_index(JUL)['kpis']['stale'], 1)
        # the generated batch's documents are the PERSISTED set - the line
        # does not quietly appear on a batch that was footed without it
        self.assertIsNone(invoices.partner_payout_advice(JUL, self.org.id)['adjustments'])
        self.assertEqual(invoices.build_detail(JUL, self.org.id)['net']['net_payable'],
                         '17400.00')
        with self.assertRaises(ValueError) as ctx:
            invoices.stage_batch(JUL, self.org.id)
        self.assertIn('released adjustment', str(ctx.exception))
        lrow = next(r for r in ledger.index(JUL)['rows']
                    if r['batch_id'] == self._batch().id)
        self.assertIn('released adjustment', lrow['drift_reason'])
        # re-generating foots it, and the drift is gone
        invoices.generate_batch(JUL, self.org.id)
        e.refresh_from_db()
        self.assertEqual(e.payout_batch_id, self._batch().id)
        self.assertIsNone(invoices.build_detail(JUL, self.org.id)['drift_reason'])
        self.assertEqual(self._batch().total_net_payable, Decimal('29000.00'))
        invoices.stage_batch(JUL, self.org.id)
        self.assertEqual(self._batch().status, models.PayoutBatchStatus.STAGED)

    def test_a_late_release_on_a_paid_batch_carries_and_is_not_drift(self):
        _sign_off()
        invoices.generate_batch(JUL, self.org.id)
        invoices.stage_batch(JUL, self.org.id)
        batch = self._batch()
        batch.status = models.PayoutBatchStatus.PAID
        batch.save(update_fields=['status'])
        e = self._released()
        # a PAID batch cannot be re-footed, so the entry is not held
        # against it - it awaits the partner's next generated payout
        self.assertIsNone(invoices.batch_drift(batch, [self.org1, self.org2]))
        from core import adjustments
        self.assertEqual([x.pk for x in adjustments.select_for(
            self.org.pk, date(2026, 8, 1))], [e.pk])

    def test_regenerate_relinks_the_same_line_once(self):
        e = self._released()
        invoices.generate_batch(JUL, self.org.id)
        invoices.generate_batch(JUL, self.org.id)
        e.refresh_from_db()
        self.assertEqual(e.payout_batch_id, self._batch().id)
        self.assertEqual(self._batch().total_adjustments, Decimal('11600.00'))
        self.assertEqual(self._batch().total_net_payable, Decimal('29000.00'))
        self.assertEqual(models.AuditLog.objects.filter(
            action='adjustment_unapplied').count(), 1)
        self.assertEqual(models.AuditLog.objects.filter(
            action='adjustment_applied').count(), 2)
        self.assertEqual(invoices.partner_payout_advice(
            JUL, self.org.id)['adjustments']['count'], 1)
        gen = models.AuditLog.objects.filter(
            action='payout_batch_generated').order_by('-id').first()
        self.assertEqual(gen.before_values['total_adjustments'], '11600.00')

    def test_with_a_recovery_too(self):
        self._paid_june_recovery(self.org, '1000.00', '180.00', '20.00',
                                 cancelled_on='2026-06-15')
        self._released()
        invoices.generate_batch(JUL, self.org.id)
        batch = self._batch()
        self.assertEqual((batch.total_net_payable, batch.total_adjustments,
                          batch.total_recovered, batch.amount_payable),
                         (Decimal('29000.00'), Decimal('11600.00'),
                          Decimal('1160.00'), Decimal('27840.00')))
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(advice['net_payable'], '29000.00')
        self.assertEqual(advice['amount_payable'], '27840.00')
        # the recovery note's identity holds: net payable less recoveries
        self.assertEqual(advice['recoveries']['net_payable'], '29000.00')
        self.assertEqual(advice['recoveries']['amount_payable'], '27840.00')
        cells, labels = self._cells(_load_ws(
            invoices_export.build_payout_advice_xlsx(advice)))
        r_net = labels['Net payable'][0]
        r_less = labels['%s (1)' % invoices_export.RECOVERY_LABEL][0]
        r_amt = labels[invoices_export.AMOUNT_PAYABLE_LABEL][0]
        self.assertTrue(labels['Adjustment - Reward'][0] < r_net < r_less < r_amt)
        self.assertEqual(cells[(r_amt, 2)], 27840.0)
        mis = invoices.partner_mis_document(JUL, self.org.id)
        self.assertEqual(mis['amount_payable'], '27840.00')
        self.assertEqual(mis['recoveries']['amount_payable'], '27840.00')

    def test_an_adjustment_never_widens_the_recovery_room(self):
        # D-61: a batch never recovers more than its MEMBERS are worth. A
        # recovery of 18000 does not fit the members' net of 17400, and the
        # 11600 line - though inside the document's 29000 net - must not be
        # used to make it fit.
        rid = self._paid_june_recovery(self.org, '15517.24', '2793.10',
                                       '310.34', cancelled_on='2026-06-15')
        rec = models.Recovery.objects.get(pk=rid)
        self.assertEqual(rec.net_payable, Decimal('18000.00'))
        self._released()
        invoices.generate_batch(JUL, self.org.id)
        batch = self._batch()
        rec.refresh_from_db()
        self.assertEqual(rec.status, models.RecoveryStatus.OPEN)
        self.assertEqual(batch.total_recovered, Decimal('0.00'))
        self.assertEqual(batch.total_net_payable, Decimal('29000.00'))
        self.assertEqual(batch.amount_payable, Decimal('29000.00'))
        # and the live projection agrees (no recovery selected either)
        row = self._index_row(self.org)
        self.assertEqual((row['recovered'], row['recoveries_count']), ('0.00', 0))

    def test_a_line_whose_snapshot_left_the_partner_master_is_refused(self):
        e = self._released()
        # the GST flag flipped after the release: the line carries GST the
        # document would now call 'not applicable' - refused, named
        self.org.gst_registered = False
        self.org.save(update_fields=['gst_registered'])
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.org.id)
        self.assertIn('released adjustment', str(ctx.exception))
        self.assertIn('Adjustment - Reward (adjustment %d' % e.pk,
                      str(ctx.exception))
        self.assertFalse(models.PayoutBatch.objects.filter(
            month=JUL, partner=self.org).exists())
        self.org.gst_registered = True
        self.org.save(update_fields=['gst_registered'])
        # the TDS basis flipped: the line names its basis outright
        self.org.tds_basis = models.TdsBasis.INDIVIDUAL
        self.org.save(update_fields=['tds_basis'])
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.org.id)
        self.assertIn('(adjustment %d): derived under basis ORGANISATION' % e.pk,
                      str(ctx.exception))

    def test_the_rounding_bound_counts_the_lines_and_names_them(self):
        # a line quantized independently may carry its own paisa: the
        # bound grows with it, and a line that does not foot is named
        e = self._released()
        e.net_payable = Decimal('11599.99')          # off by one paisa
        e.save(update_fields=['net_payable'])
        t = invoices._totals([self.org1, self.org2], None, [e])
        self.assertEqual(invoices._rounding_adjustment(t, [self.org1, self.org2], [e]),
                         Decimal('-0.01'))
        e.net_payable = Decimal('11590.00')
        e.save(update_fields=['net_payable'])
        t = invoices._totals([self.org1, self.org2], None, [e])
        with self.assertRaises(ValueError) as ctx:
            invoices._rounding_adjustment(t, [self.org1, self.org2], [e])
        self.assertIn('adjustment %d (Adjustment - Reward) - its own columns '
                      'are off by -10.00' % e.pk, str(ctx.exception))

    # --- every surface -------------------------------------------------------

    def test_the_frozen_workbooks_carry_the_line(self):
        from core import documents
        self._released()
        invoices.generate_batch(JUL, self.org.id)
        for slug in ('invoice', 'mis'):
            doc = invoices.stored_document(JUL, self.org.id, slug)
            wb = openpyxl.load_workbook(io.BytesIO(documents.load(doc)))
            flat = [c.value for row in wb.active.iter_rows() for c in row
                    if c.value is not None]
            self.assertIn('Adjustment - Reward', flat, slug)
            self.assertIn(29000.0, flat, slug)
            self.assertIn(invoices_export.ADJUSTMENT_BLOCK_TITLE, flat, slug)

    def test_index_detail_send_log_and_ledger_all_say_it(self):
        from core import adjustments
        _sign_off()
        e = self._released()
        invoices.generate_batch(JUL, self.org.id)
        row = self._index_row(self.org)
        self.assertEqual((row['net_payable'], row['tds'], row['adjustments_total'],
                          row['adjustments_count'], row['amount_payable']),
                         ('29000.00', '500.00', '11600.00', 1, '29000.00'))
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertEqual(detail['net']['net_payable'], '29000.00')
        self.assertEqual(detail['net']['adjustments'], '11600.00')
        self.assertEqual(detail['net']['amount_payable'], '29000.00')
        self.assertEqual(detail['adjustments']['rows'][0]['label'],
                         'Adjustment - Reward')
        invoices.stage_batch(JUL, self.org.id)
        srow = next(r for r in invoices.send_log(JUL)['rows']
                    if r['partner_id'] == self.org.id)
        self.assertEqual((srow['net_payable'], srow['adjustments'],
                          srow['amount_payable']),
                         ('29000.00', '11600.00', '29000.00'))
        batch = self._batch()
        lrow = next(r for r in ledger.index(JUL)['rows']
                    if r['batch_id'] == batch.id)
        # THE ledger figures: the TDS due is the whole document's
        self.assertEqual((lrow['net_payable'], lrow['adjustments'], lrow['tds'],
                          lrow['amount_payable']),
                         ('29000.00', '11600.00', '500.00', '29000.00'))
        kpis = ledger.index(JUL)['kpis']
        self.assertEqual((kpis['net_total'], kpis['adjustments_total'],
                          kpis['tds_due_total'], kpis['payable_total']),
                         ('29000.00', '11600.00', '500.00', '29000.00'))
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(batch.id, models.LedgerPaymentStatus.PAID,
                                  '17400.00', 'UTR-A', paid_on=PAID_ON)
        self.assertIn('must settle the full net payable (29000.00)',
                      str(ctx.exception))
        out = ledger.record_payment(batch.id, models.LedgerPaymentStatus.PAID,
                                    '29000.00', 'UTR-A', paid_on=PAID_ON)
        self.assertEqual(out['amount_paid'], '29000.00')
        ref = adjustments.detail(e.pk, self.fin)['payout_batch']
        self.assertEqual((ref['id'], ref['status'], ref['status_label']),
                         (batch.id, 'STAGED', 'Staged'))

    def test_the_projection_before_generate_shows_the_line_live(self):
        e = self._released()
        row = self._index_row(self.org)
        self.assertEqual((row['status'], row['net_payable'], row['adjustments_total'],
                          row['adjustments_count'], row['amount_payable']),
                         (invoices.NOT_GENERATED, '29000.00', '11600.00', 1,
                          '29000.00'))
        self.assertIsNone(row['drift_reason'])
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertEqual(detail['adjustments']['rows'][0]['adjustment_id'], e.pk)
        self.assertEqual(detail['net']['net_payable'], '29000.00')
        advice = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(advice['adjustments']['count'], 1)
        self.assertEqual(advice['net_payable'], '29000.00')
        # a held-only partner states no net, so it adds nothing (dash, not 0)
        held = self._index_row(self.held_only)
        self.assertIsNone(held['adjustments_total'])
        self.assertEqual(held['adjustments_count'], 0)
        self.assertIsNone(held['amount_payable'])

    def test_the_index_costs_no_query_per_generated_batch(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        self._released()
        invoices.generate_batch(JUL, self.org.id)
        with CaptureQueriesContext(connection) as one:
            invoices.build_index(JUL)
        self._released(partner=self.ind, gross='1000.00')
        invoices.generate_batch(JUL, self.ind.id)
        with CaptureQueriesContext(connection) as two:
            invoices.build_index(JUL)
        adj = lambda ctx: sum(1 for q in ctx.captured_queries
                              if 'core_adjustmententry' in q['sql'])
        self.assertEqual(adj(one), adj(two))
        self.assertEqual(adj(one), 2)     # open_by_partner + applied_by_batch

    def test_a_partner_with_nothing_payable_is_not_paid_a_fabricated_batch(self):
        # NO SILENT WRONG PAYOUT the other way round: the held-only partner
        # cannot generate (no payable policy), so its released adjustment
        # is not paid on an invented batch - it stays unprinted and the
        # adjustments screen shows it awaiting a payout.
        from core import adjustments
        e = self._released(partner=self.held_only, gross='1000.00')
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.held_only.id)
        self.assertIn('no payable policy', str(ctx.exception))
        e.refresh_from_db()
        self.assertIsNone(e.payout_batch_id)
        self.assertIsNone(adjustments.detail(e.pk, self.fin)['payout_batch'])
        self.assertEqual([x.pk for x in adjustments.select_for(
            self.held_only.pk, JUL)], [e.pk])

    def test_admin_lists_the_adjustments_total_and_the_batch(self):
        from core import admin
        self.assertIn('total_adjustments', admin.PayoutBatchAdmin.list_display)
        self.assertIn('payout_batch', admin.AdjustmentEntryAdmin.list_display)

    def test_the_service_and_the_line_module_never_import_the_engine(self):
        from core import adjustment_lines
        assert_no_engine_import(self, adjustment_lines)
        # and the payout builders reach the lines through THAT module only
        self.assertIs(invoices.adjustment_lines, adjustment_lines)
        self.assertNotIn('adjustments', vars(invoices))


ZERO_MONEY = Decimal('0.00')
# ---------------------------------------------------------------------------
# INVOICE-DATE-1: the advice prints WHEN it was made
# ---------------------------------------------------------------------------

class AdviceDateTests(InvoicesTestBase):
    """INVOICE-DATE-1 (Tanish 2026-09-21): the advice carries its creation
    date beside the cycle it pays - and once a batch is generated, the date
    is the FROZEN copy's store moment, so the on-screen document and the
    stored .xlsx can never disagree about when the instrument was made."""

    def _label_rows(self, ws):
        return {ws.cell(row=r, column=1).value: ws.cell(row=r, column=2).value
                for r in range(1, ws.max_row + 1)}

    def test_ungenerated_preview_dates_today(self):
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        today = timezone.localdate()
        self.assertEqual(adv['advice_date'], today.isoformat())
        self.assertEqual(adv['advice_date_label'], today.strftime('%d %b %Y'))

    def test_generated_advice_dates_from_the_frozen_copy(self):
        invoices.generate_batch(JUL, self.org.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org)
        doc = documents.latest_for_batch(
            batch, models.DocumentKind.PAYOUT_ADVICE)
        # Backdate the frozen copy (queryset update: Document.save is
        # write-once by design) - the payload must read ITS moment, not today.
        models.Document.objects.filter(pk=doc.pk).update(
            created_at=timezone.make_aware(datetime(2026, 8, 3, 11, 30)))
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        self.assertEqual(adv['advice_date'], '2026-08-03')
        self.assertEqual(adv['advice_date_label'], '03 Aug 2026')

    def test_regenerate_stamps_the_new_render_not_the_old_copy(self):
        invoices.generate_batch(JUL, self.org.id)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org)
        doc = documents.latest_for_batch(
            batch, models.DocumentKind.PAYOUT_ADVICE)
        models.Document.objects.filter(pk=doc.pk).update(
            created_at=timezone.make_aware(datetime(2026, 8, 3, 11, 30)))
        # The re-generate renders NEW bytes: they must carry the re-generate
        # day, never the superseded copy's date.
        invoices.generate_batch(JUL, self.org.id)
        fresh = invoices.stored_document(JUL, self.org.id, 'invoice')
        ws = openpyxl.load_workbook(
            io.BytesIO(documents.load(fresh))).active
        labels = self._label_rows(ws)
        self.assertEqual(labels.get('Advice date'),
                         timezone.localdate().strftime('%d %b %Y'))

    def test_xlsx_prints_the_advice_date_row(self):
        adv = invoices.partner_payout_advice(JUL, self.org.id)
        ws = _load_ws(invoices_export.build_payout_advice_xlsx(adv))
        labels = self._label_rows(ws)
        self.assertEqual(labels.get('Advice date'), adv['advice_date_label'])
# ---------------------------------------------------------------------------
# SIGNED-INVOICE-1: the partner-signed copy comes back into the platform
# ---------------------------------------------------------------------------

class SignedInvoiceTests(InvoicesTestBase):
    """SIGNED-INVOICE-1 (Tanish 2026-09-21): the partner signs the payout
    advice and the signed PDF attaches to the batch it signs - refused
    before a batch exists, PDF-sniffed, size-capped, superseded on
    re-upload, audited, frozen once stored."""

    PDF = b'%PDF-1.4 signed by the partner'

    def test_refused_before_a_batch_is_generated(self):
        with self.assertRaises(ValueError) as ctx:
            invoices.store_signed_invoice(
                JUL, self.org.id, 'signed.pdf', self.PDF, None)
        self.assertIn('generate the payout first', str(ctx.exception))
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertIsNone(detail['signed_invoice'])
        self.assertFalse(detail['can_upload_signed'])

    def test_stores_supersedes_and_reads_back(self):
        invoices.generate_batch(JUL, self.org.id)
        info = invoices.store_signed_invoice(
            JUL, self.org.id, 'Org signed.pdf', self.PDF, None)
        self.assertEqual(info['filename'], 'Org signed.pdf')
        self.assertEqual(info['byte_size'], len(self.PDF))
        doc = invoices.signed_invoice_document(JUL, self.org.id)
        self.assertEqual(doc.kind, models.DocumentKind.PARTNER_INVOICE)
        self.assertEqual(documents.load(doc), self.PDF)
        # A re-upload SUPERSEDES: exactly one stored signed copy per batch.
        invoices.store_signed_invoice(
            JUL, self.org.id, 'v2.pdf', b'%PDF-1.7 v2', None)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org)
        self.assertEqual(batch.documents.filter(
            kind=models.DocumentKind.PARTNER_INVOICE).count(), 1)
        self.assertEqual(
            invoices.signed_invoice_info(JUL, self.org.id)['filename'],
            'v2.pdf')
        # The OUTBOUND frozen documents are untouched by the intake.
        self.assertIsNotNone(invoices.stored_document(JUL, self.org.id,
                                                      'invoice'))
        self.assertIsNotNone(invoices.stored_document(JUL, self.org.id,
                                                      'mis'))
        # Audited through documents.store.
        self.assertTrue(models.AuditLog.objects.filter(
            action='document_stored',
            entity_id=str(batch.documents.get(
                kind=models.DocumentKind.PARTNER_INVOICE).pk)).exists())
        detail = invoices.build_detail(JUL, self.org.id)
        self.assertEqual(detail['signed_invoice']['filename'], 'v2.pdf')

    def test_refuses_a_non_pdf_and_an_oversize_file(self):
        invoices.generate_batch(JUL, self.org.id)
        with self.assertRaises(ValueError) as ctx:
            invoices.store_signed_invoice(
                JUL, self.org.id, 'scan.xlsx',
                b'PK' + bytes([3, 4]) + b' a spreadsheet, not a pdf', None)
        self.assertIn('does not read as a PDF', str(ctx.exception))
        with self.assertRaises(ValueError) as ctx:
            invoices.store_signed_invoice(
                JUL, self.org.id, 'big.pdf',
                b'%PDF-' + b'0' * invoices.SIGNED_INVOICE_MAX_BYTES, None)
        self.assertIn('limit is 10 MB', str(ctx.exception))
        self.assertIsNone(invoices.signed_invoice_document(JUL, self.org.id))

    def test_upload_roles_are_ops_finance_admin(self):
        for role, allowed in ((models.Role.OPERATIONS, True),
                              (models.Role.FINANCE, True),
                              (models.Role.ADMIN, True),
                              (models.Role.VIEWER, False)):
            user = models.User.objects.create_user(
                'u-%s' % role.lower(), password='x', role=role)
            self.assertEqual(invoices.can_upload_signed_invoice(user),
                             allowed, role)


class SignedInvoiceApiTests(APITestCase):
    """The HTTP boundary: role-gated upload, PDF served back, 404 until one
    is uploaded, and the <slug:doc> routes never swallow 'signed'."""

    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        _set_gst_pct('18')
        self.partner = make_partner('Org Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        _payable(make_policy(self.partner, self.ins, policy_no='ORG1',
                             net_premium='100000.00', batch=self.batch),
                 gross='10000.00', gst='1800.00', tds='200.00')
        invoices.generate_batch(JUL, self.partner.id)
        self.ops = models.User.objects.create_user(
            'ops.user', password='x', role=models.Role.OPERATIONS)
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)
        self.url = ('/api/invoices/partner/%d/signed/?cycle=2026-07'
                    % self.partner.id)

    def _pdf(self, name='signed.pdf'):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return SimpleUploadedFile(name, b'%PDF-1.4 signed',
                                  content_type='application/pdf')

    def test_viewer_cannot_upload(self):
        self.client.force_authenticate(self.viewer)
        resp = self.client.post(self.url, {'file': self._pdf()},
                                format='multipart')
        self.assertEqual(resp.status_code, 403)

    def test_download_is_404_until_uploaded_then_serves_the_pdf(self):
        self.client.force_authenticate(self.viewer)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.client.force_authenticate(self.ops)
        resp = self.client.post(self.url, {'file': self._pdf('Org signed.pdf')},
                                format='multipart')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['filename'], 'Org signed.pdf')
        resp = self.client.get(self.url)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp['Content-Type'], 'application/pdf')
        self.assertEqual(resp.content, b'%PDF-1.4 signed')
        self.assertIn('Org signed.pdf', resp['Content-Disposition'])

    def test_a_non_pdf_upload_is_a_loud_400(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        self.client.force_authenticate(self.ops)
        resp = self.client.post(
            self.url,
            {'file': SimpleUploadedFile('x.pdf', b'not a pdf at all')},
            format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('does not read as a PDF', resp.data['detail'])
# ---------------------------------------------------------------------------
# LEDGER-UX-2 items 1 + 2: the drawer mirrors the generate-time refusals
# ---------------------------------------------------------------------------

class GenerateDriftMirrorTests(InvoicesTestBase):
    """Item 1: a drift refusal WITHHOLDS Generate in the drawer with the
    exact sentence generate_batch would raise. Item 2: the missing-frozen-
    copy 409 no longer advises a re-generate the gates would refuse."""

    def setUp(self):
        super().setUp()
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        # The drift check speaks only when the CONFIG can answer: the two
        # bases resolve to different rates (the tests_tds_basis_drift seed).
        for basis, value in ((models.TdsBasis.ORGANISATION, '2'),
                             (models.TdsBasis.INDIVIDUAL, '1')):
            models.CalcConfig.objects.create(
                key=models.ConfigKey.TDS_PCT, qualifier=basis,
                value=Decimal(value), effective_month=date(2026, 1, 1))

    def _flip_tds_basis(self):
        # The records were computed under ORGANISATION; the master now says
        # INDIVIDUAL - the generate-time TDS-basis drift refusal fires.
        self.org.tds_basis = models.TdsBasis.INDIVIDUAL
        self.org.save(update_fields=['tds_basis'])

    def test_the_drawer_withholds_generate_with_the_drift_sentence(self):
        detail = invoices.build_detail(JUL, self.org.id, user=self.fin)
        self.assertTrue(detail['can_generate'])
        self._flip_tds_basis()
        detail = invoices.build_detail(JUL, self.org.id, user=self.fin)
        self.assertFalse(detail['can_generate'])
        with self.assertRaises(ValueError) as ctx:
            invoices.generate_batch(JUL, self.org.id, self.fin)
        # The drawer's reason IS the refusal, word for word.
        self.assertEqual(detail['generate_blocked_reason'],
                         str(ctx.exception))

    def test_the_missing_copy_advice_names_the_refused_gate(self):
        invoices.generate_batch(JUL, self.org.id, self.fin)
        batch = models.PayoutBatch.objects.get(month=JUL, partner=self.org)
        batch.documents.all().delete()
        # Gates clear: the advice offers the re-generate, with no NOTE.
        reason = invoices.frozen_copy_missing_reason(JUL, self.org.id, 'mis')
        self.assertIn('Re-generate the batch', reason)
        self.assertNotIn('currently REFUSED', reason)
        # A drift appears: the same advice now says the button would refuse.
        self._flip_tds_basis()
        reason = invoices.frozen_copy_missing_reason(JUL, self.org.id, 'mis')
        self.assertIn('currently REFUSED', reason)
