"""E5 accounting-ledger behavior suite (part of the preship behavior gate).

Covers: the two DB CheckConstraints (amount-present-when-paid;
NA-only-for-non-GST, both RED->GREEN), the audited record_* writes with their
LOUD-at-entry guards (NO SILENT WRONG PAYOUT), the index() classification +
Python-summed KPIs, the role gate (403), the derived permission-matrix row, and
the no-engine-import guard (seam (a) untouched).
"""
from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.utils import timezone
from django.test import TestCase
from rest_framework.test import APITestCase

from core import ledger, models, users
from core.tests_recon import make_partner

JUL = date(2026, 7, 1)
# PAY-11 / AUD-P5-001: a PAID / PARTIAL ledger row must carry the date it
# was paid on - the TDS-deposit and GST-return clocks both count from it.
PAID_ON = date(2026, 7, 20)


from core.tests_seam_imports import assert_no_engine_import


def make_batch(partner, net='17400.00', tds='300.00', gross='15000.00',
               gst='2700.00', run_no=1, status=None):
    """A fully-footed GENERATED PayoutBatch (the settlement unit a ledger entry
    hangs off). Direct ORM create - the ledger reads the totals, never recomputes."""
    return models.PayoutBatch.objects.create(
        month=JUL, partner=partner, run_no=run_no,
        status=status or models.PayoutBatchStatus.GENERATED,
        total_gross_referral=Decimal(gross), total_gst=Decimal(gst),
        total_tds=Decimal(tds), total_net_payable=Decimal(net))


class LedgerConstraintTests(TestCase):
    """The two DB CheckConstraints bite (RED) while valid shapes pass (GREEN)."""

    def setUp(self):
        self.partner = make_partner('Ledger Partner', gst=False)

    def _batch(self, run_no=1):
        return make_batch(self.partner, run_no=run_no)

    # -- amount_paid present when PAID / PARTIAL (GAP-S1c-style) -----------
    def test_pending_entry_may_carry_null_amount(self):
        entry = models.PaymentLedgerEntry.objects.create(
            batch=self._batch(), gst_registered=False,
            gst_deposit_status=models.GstDepositStatus.NA)
        self.assertEqual(entry.payment_status, models.LedgerPaymentStatus.PENDING)
        self.assertIsNone(entry.amount_paid)

    def test_paid_entry_requires_amount(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            models.PaymentLedgerEntry.objects.create(
                batch=self._batch(), gst_registered=False,
                gst_deposit_status=models.GstDepositStatus.NA,
                payment_status=models.LedgerPaymentStatus.PAID)

    def test_partial_entry_requires_amount(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            models.PaymentLedgerEntry.objects.create(
                batch=self._batch(), gst_registered=False,
                gst_deposit_status=models.GstDepositStatus.NA,
                payment_status=models.LedgerPaymentStatus.PARTIAL)

    def test_paid_entry_with_amount_ok(self):
        entry = models.PaymentLedgerEntry.objects.create(
            batch=self._batch(), gst_registered=False,
            gst_deposit_status=models.GstDepositStatus.NA,
            payment_status=models.LedgerPaymentStatus.PAID,
            amount_paid=Decimal('17400.00'), paid_on=PAID_ON)
        self.assertEqual(entry.amount_paid, Decimal('17400.00'))

    # -- PAY-11 / AUD-P5-001: paid_on present when PAID / PARTIAL ----------
    def test_paid_entry_requires_a_date(self):
        # RED before s97: a PAID row with no payment date persisted happily,
        # so the TDS-deposit and GST-return clocks had nothing to count from.
        with transaction.atomic(), self.assertRaises(IntegrityError):
            models.PaymentLedgerEntry.objects.create(
                batch=self._batch(), gst_registered=False,
                gst_deposit_status=models.GstDepositStatus.NA,
                payment_status=models.LedgerPaymentStatus.PAID,
                amount_paid=Decimal('17400.00'))

    def test_partial_entry_requires_a_date(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            models.PaymentLedgerEntry.objects.create(
                batch=self._batch(), gst_registered=False,
                gst_deposit_status=models.GstDepositStatus.NA,
                payment_status=models.LedgerPaymentStatus.PARTIAL,
                amount_paid=Decimal('400.00'))

    def test_pending_entry_needs_no_date(self):
        entry = models.PaymentLedgerEntry.objects.create(
            batch=self._batch(), gst_registered=False,
            gst_deposit_status=models.GstDepositStatus.NA)
        self.assertIsNone(entry.paid_on)

    def test_the_service_refuses_a_dateless_payment_with_a_sentence(self):
        # A LOUD ValueError at entry, not an IntegrityError from the DB - the
        # operator gets told what to supply. Mirrors the reference check.
        batch = self._batch()
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(
                batch.id, models.LedgerPaymentStatus.PAID, '17400.00',
                'UTR-NO-DATE')
        self.assertIn('payment date is required', str(ctx.exception))
        self.assertFalse(
            models.PaymentLedgerEntry.objects.filter(batch=batch).exists())

    # -- NA-only-for-non-GST (biconditional on the snapshotted flag) ------
    def test_non_gst_entry_may_not_be_awaiting(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            models.PaymentLedgerEntry.objects.create(
                batch=self._batch(), gst_registered=False,
                gst_deposit_status=models.GstDepositStatus.AWAITING)

    def test_gst_entry_may_not_be_na(self):
        with transaction.atomic(), self.assertRaises(IntegrityError):
            models.PaymentLedgerEntry.objects.create(
                batch=self._batch(), gst_registered=True,
                gst_deposit_status=models.GstDepositStatus.NA)

    def test_non_gst_na_ok(self):
        entry = models.PaymentLedgerEntry.objects.create(
            batch=self._batch(), gst_registered=False,
            gst_deposit_status=models.GstDepositStatus.NA)
        self.assertEqual(entry.gst_deposit_status, models.GstDepositStatus.NA)

    def test_gst_awaiting_ok(self):
        entry = models.PaymentLedgerEntry.objects.create(
            batch=self._batch(), gst_registered=True,
            gst_deposit_status=models.GstDepositStatus.AWAITING)
        self.assertEqual(entry.gst_deposit_status,
                         models.GstDepositStatus.AWAITING)


class LedgerServiceTests(TestCase):
    """record_payment / record_tds_deposit / record_gst_deposit: audited writes
    with LOUD-at-entry guards."""

    def setUp(self):
        self.gst = make_partner('GST Org', gst=True,
                                tds_basis=models.TdsBasis.ORGANISATION)
        self.non_gst = make_partner('Ind Partner', gst=False,
                                    tds_basis=models.TdsBasis.INDIVIDUAL)

    def test_record_full_payment_audited(self):
        batch = make_batch(self.gst, net='17400.00', tds='300.00')
        row = ledger.record_payment(
            batch.id, models.LedgerPaymentStatus.PAID, '17400.00', 'UTR-1',
            paid_on=JUL)
        self.assertEqual(row['payment_status'], models.LedgerPaymentStatus.PAID)
        self.assertEqual(row['amount_paid'], '17400.00')
        entry = models.PaymentLedgerEntry.objects.get(batch=batch)
        self.assertEqual(entry.payment_reference, 'UTR-1')
        # A GST partner AWAITS its own GST deposit by default (not NA).
        self.assertEqual(entry.gst_deposit_status,
                         models.GstDepositStatus.AWAITING)
        self.assertTrue(models.AuditLog.objects.filter(
            action='ledger_payment_recorded',
            entity_id=str(entry.pk)).exists())

    def test_record_partial_payment(self):
        batch = make_batch(self.gst, net='1000.00')
        row = ledger.record_payment(
            batch.id, models.LedgerPaymentStatus.PARTIAL, '400.00', 'UTR-2', paid_on=PAID_ON)
        self.assertEqual(row['payment_status'],
                         models.LedgerPaymentStatus.PARTIAL)
        self.assertEqual(row['amount_paid'], '400.00')

    def test_paid_must_settle_full_net(self):
        batch = make_batch(self.gst, net='1000.00')
        with self.assertRaises(ValueError):
            ledger.record_payment(
                batch.id, models.LedgerPaymentStatus.PAID, '400.00', 'UTR-3', paid_on=PAID_ON)

    def test_partial_must_be_below_net(self):
        batch = make_batch(self.gst, net='1000.00')
        with self.assertRaises(ValueError):
            ledger.record_payment(
                batch.id, models.LedgerPaymentStatus.PARTIAL, '1000.00', 'UTR-4', paid_on=PAID_ON)

    def test_amount_over_net_refused(self):
        batch = make_batch(self.gst, net='1000.00')
        with self.assertRaises(ValueError):
            ledger.record_payment(
                batch.id, models.LedgerPaymentStatus.PARTIAL, '2000.00', 'UTR-5', paid_on=PAID_ON)

    def test_nan_amount_refused_as_valueerror(self):
        # A NaN Decimal literal PARSES; it must be rejected as a ValueError, not
        # slip through to a comparison that raises an uncaught ArithmeticError
        # (which the view would surface as a 500, not a clean 400).
        batch = make_batch(self.gst, net='1000.00')
        for bad in ('nan', 'NaN', 'sNaN'):
            with self.assertRaises(ValueError):
                ledger.record_payment(
                    batch.id, models.LedgerPaymentStatus.PARTIAL, bad, 'UTR-N', paid_on=PAID_ON)

    def test_infinity_amount_refused(self):
        batch = make_batch(self.gst, net='1000.00')
        for bad in ('inf', '-inf', 'Infinity'):
            with self.assertRaises(ValueError):
                ledger.record_payment(
                    batch.id, models.LedgerPaymentStatus.PARTIAL, bad, 'UTR-I', paid_on=PAID_ON)

    def test_sub_paise_amount_refused(self):
        # >2dp would silently round to net on save (999.999 -> 1000.00), turning
        # a PARTIAL into a full settlement AND diverging from the returned /
        # audited figure (NO SILENT WRONG PAYOUT).
        batch = make_batch(self.gst, net='1000.00')
        with self.assertRaises(ValueError):
            ledger.record_payment(
                batch.id, models.LedgerPaymentStatus.PARTIAL, '999.999', 'UTR-S', paid_on=PAID_ON)

    def test_two_decimal_place_amount_ok(self):
        batch = make_batch(self.gst, net='1000.00')
        row = ledger.record_payment(
            batch.id, models.LedgerPaymentStatus.PARTIAL, '999.99', 'UTR-2DP', paid_on=PAID_ON)
        self.assertEqual(row['amount_paid'], '999.99')

    def test_tds_refused_on_uncomputed_batch(self):
        batch = models.PayoutBatch.objects.create(month=JUL, partner=self.gst)
        with self.assertRaises(ValueError):
            ledger.record_tds_deposit(batch.id, challan_ref='CIN-D')
        self.assertFalse(models.PaymentLedgerEntry.objects.exists())

    def test_gst_refused_on_uncomputed_batch(self):
        # A DRAFT (uncomputed) batch of a GST partner must NOT get a ledger entry
        # or a recorded GST deposit - no fact against a fabricated figure.
        batch = models.PayoutBatch.objects.create(month=JUL, partner=self.gst)
        with self.assertRaises(ValueError):
            ledger.record_gst_deposit(batch.id, gst_period='2026-07')
        self.assertFalse(models.PaymentLedgerEntry.objects.exists())

    def test_payment_requires_reference(self):
        batch = make_batch(self.gst, net='1000.00')
        with self.assertRaises(ValueError):
            ledger.record_payment(
                batch.id, models.LedgerPaymentStatus.PAID, '1000.00', '   ', paid_on=PAID_ON)

    def test_payment_refused_on_draft_batch(self):
        batch = models.PayoutBatch.objects.create(month=JUL, partner=self.gst)
        with self.assertRaises(ValueError):
            ledger.record_payment(
                batch.id, models.LedgerPaymentStatus.PAID, '0', 'UTR-6', paid_on=PAID_ON)
        self.assertFalse(models.PaymentLedgerEntry.objects.exists())

    def test_missing_batch_is_keyerror(self):
        with self.assertRaises(KeyError):
            ledger.record_payment(
                999999, models.LedgerPaymentStatus.PAID, '1', 'UTR-7', paid_on=PAID_ON)

    def test_record_tds_deposit_audited(self):
        batch = make_batch(self.gst, tds='300.00')
        row = ledger.record_tds_deposit(
            batch.id, deposited_on=JUL, challan_ref='CIN-1')
        self.assertEqual(row['tds_status'], models.TdsDepositStatus.DEPOSITED)
        entry = models.PaymentLedgerEntry.objects.get(batch=batch)
        self.assertEqual(entry.tds_challan_ref, 'CIN-1')
        self.assertTrue(models.AuditLog.objects.filter(
            action='ledger_tds_recorded', entity_id=str(entry.pk)).exists())

    def test_tds_requires_challan(self):
        batch = make_batch(self.gst, tds='300.00')
        with self.assertRaises(ValueError):
            ledger.record_tds_deposit(batch.id, challan_ref='')

    def test_tds_refused_when_no_tds(self):
        batch = make_batch(self.gst, tds='0.00')
        with self.assertRaises(ValueError):
            ledger.record_tds_deposit(batch.id, challan_ref='CIN-2')

    def test_record_gst_deposit_audited(self):
        batch = make_batch(self.gst)
        row = ledger.record_gst_deposit(batch.id, gst_period='2026-07')
        self.assertEqual(row['gst_status'], models.GstDepositStatus.DEPOSITED)
        entry = models.PaymentLedgerEntry.objects.get(batch=batch)
        self.assertEqual(entry.gst_period, '2026-07')
        self.assertTrue(models.AuditLog.objects.filter(
            action='ledger_gst_recorded', entity_id=str(entry.pk)).exists())

    def test_gst_deposit_refused_for_non_gst_partner(self):
        batch = make_batch(self.non_gst)
        with self.assertRaises(ValueError):
            ledger.record_gst_deposit(batch.id, gst_period='2026-07')

    def test_gst_requires_period(self):
        batch = make_batch(self.gst)
        with self.assertRaises(ValueError):
            ledger.record_gst_deposit(batch.id, gst_period='')


class LedgerIndexTests(TestCase):
    """index(): classification + Python-summed KPIs (never DB Sum())."""

    def test_index_classifies_and_foots(self):
        gst = make_partner('GST Co', gst=True,
                           tds_basis=models.TdsBasis.ORGANISATION)
        non = make_partner('Ind Co', gst=False,
                           tds_basis=models.TdsBasis.INDIVIDUAL)
        paid = make_batch(gst, net='1000.00', tds='100.00')
        make_batch(non, net='500.00', tds='50.00')   # left pending (no entry)
        ledger.record_payment(
            paid.id, models.LedgerPaymentStatus.PAID, '1000.00', 'UTR-A', paid_on=PAID_ON)

        data = ledger.index(JUL)
        self.assertEqual(data['kpis']['batches_total'], 2)
        self.assertEqual(data['kpis']['paid_count'], 1)
        self.assertEqual(data['kpis']['pending_count'], 1)
        self.assertEqual(data['kpis']['net_total'], '1500.00')
        self.assertEqual(data['kpis']['paid_total'], '1000.00')
        # Both batches' TDS still owed (paid batch TDS not deposited; pending
        # batch default PENDING): 100 + 50.
        self.assertEqual(data['kpis']['tds_due_total'], '150.00')
        self.assertEqual(data['counts'],
                         {'all': 2, 'paid': 1, 'pending': 1, 'partial': 0})
        rows = {r['partner']: r for r in data['rows']}
        # A non-GST batch with no entry shows GST NA (never awaiting) by default.
        self.assertEqual(rows['Ind Co']['gst_status'],
                         models.GstDepositStatus.NA)
        self.assertFalse(rows['Ind Co']['has_entry'])
        self.assertEqual(rows['GST Co']['payment_status'],
                         models.LedgerPaymentStatus.PAID)
        self.assertTrue(rows['GST Co']['has_entry'])


class WiringTests(TestCase):
    def test_service_does_not_import_engine(self):
        # NO SILENT WRONG PAYOUT: the ledger RECORDS already-computed figures -
        # engine.py is deliberately not imported (seam (a) untouched).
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
        assert_no_engine_import(self, ledger)

    def test_permission_matrix_has_ledger_edit_capability(self):
        matrix = users.permission_matrix()
        cap = None
        for group in matrix['groups']:
            for c in group['capabilities']:
                if c['key'] == 'ledger_edit':
                    cap = c
        self.assertIsNotNone(cap)
        self.assertTrue(cap['allow']['FINANCE'])
        self.assertTrue(cap['allow']['ADMIN'])
        self.assertFalse(cap['allow']['OPERATIONS'])
        self.assertFalse(cap['allow']['VIEWER'])


class LedgerApiTests(APITestCase):
    def setUp(self):
        self.finance = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.partner = make_partner('Api Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        self.batch = make_batch(self.partner, net='1000.00', tds='100.00')

    def test_index_requires_auth(self):
        resp = self.client.get('/api/ledger/?cycle=2026-07')
        self.assertIn(resp.status_code, (401, 403))

    def test_index_open_to_any_role_but_can_edit_role_aware(self):
        self.client.force_authenticate(self.viewer)
        resp = self.client.get('/api/ledger/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(resp.data['can_edit'])
        self.client.force_authenticate(self.finance)
        resp = self.client.get('/api/ledger/?cycle=2026-07')
        self.assertTrue(resp.data['can_edit'])

    def test_record_payment_role_gate(self):
        url = '/api/ledger/batch/%d/payment/' % self.batch.id
        body = {'status': 'PAID', 'amount_paid': '1000.00',
                'payment_reference': 'UTR-9', 'paid_on': '2026-07-31'}
        for user in (self.viewer, self.ops):
            self.client.force_authenticate(user)
            self.assertEqual(
                self.client.post(url, body, format='json').status_code, 403)
        self.assertFalse(models.PaymentLedgerEntry.objects.exists())
        self.client.force_authenticate(self.finance)
        resp = self.client.post(url, body, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['payment_status'], 'PAID')
        self.assertTrue(models.PaymentLedgerEntry.objects.filter(
            batch=self.batch).exists())

    def test_reset_payment_is_finance_on_screen(self):
        """LEDGER-RESET-1 (2026-10-14): the route for ledger.reset_payment,
        which only a developer command could reach."""
        pay = '/api/ledger/batch/%d/payment/' % self.batch.id
        url = '/api/ledger/batch/%d/payment/reset/' % self.batch.id
        self.client.force_authenticate(self.finance)
        self.client.post(pay, {'status': 'PARTIAL', 'amount_paid': '400.00',
                               'payment_reference': 'UTR-1',
                               'paid_on': '2026-07-31'}, format='json')
        for user in (self.viewer, self.ops):
            self.client.force_authenticate(user)
            self.assertEqual(self.client.post(
                url, {'reason': 'Typo in the amount'},
                format='json').status_code, 403)
        self.client.force_authenticate(self.finance)
        resp = self.client.post(url, {'reason': ''}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('A reason is required', resp.data['detail'])
        resp = self.client.post(url, {'reason': 'Typo in the amount'},
                                format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual((resp.data['payment_status'],
                          resp.data['amount_paid']), ('PENDING', None))
        self.assertEqual(resp.data['history'][-1]['detail'],
                         'Reset to pending: Typo in the amount')
        # Nothing recorded any more: a second reset is refused, in words.
        resp = self.client.post(url, {'reason': 'Again'}, format='json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('no recorded payment', resp.data['detail'])
        self.assertEqual(self.client.post(
            '/api/ledger/batch/999999/payment/reset/', {'reason': 'x'},
            format='json').status_code, 404)

    def test_record_payment_bad_amount_is_400(self):
        self.client.force_authenticate(self.finance)
        url = '/api/ledger/batch/%d/payment/' % self.batch.id
        resp = self.client.post(
            url, {'status': 'PAID', 'amount_paid': '5.00',
                  'payment_reference': 'UTR-X'}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_record_payment_nan_amount_is_400_not_500(self):
        # A NaN amount must be a clean 400, never a 500 (the InvalidOperation
        # comparison bug) - the endpoint validates it as a bad request.
        self.client.force_authenticate(self.finance)
        url = '/api/ledger/batch/%d/payment/' % self.batch.id
        resp = self.client.post(
            url, {'status': 'PARTIAL', 'amount_paid': 'nan',
                  'payment_reference': 'UTR-N'}, format='json')
        self.assertEqual(resp.status_code, 400)

    def test_record_payment_missing_batch_is_404(self):
        self.client.force_authenticate(self.finance)
        resp = self.client.post(
            '/api/ledger/batch/999999/payment/',
            {'status': 'PAID', 'amount_paid': '1', 'payment_reference': 'r'},
            format='json')
        self.assertEqual(resp.status_code, 404)

    def test_record_gst_for_non_gst_partner_is_400(self):
        non = make_partner('NonGST Api', gst=False,
                           tds_basis=models.TdsBasis.INDIVIDUAL)
        batch = make_batch(non, net='500.00')
        self.client.force_authenticate(self.finance)
        resp = self.client.post(
            '/api/ledger/batch/%d/gst/' % batch.id,
            {'gst_period': '2026-07'}, format='json')
        self.assertEqual(resp.status_code, 400)


class LedgerComplianceHistoryTests(TestCase):
    """The drawer's recorded-fact trail: assembled from the REAL audit rows the
    service writes, never fabricated, and embedded in the row (NOT fetched from
    the Admin/Finance-gated /api/audit/, which would blank the section for the
    Operations + Viewer roles the ledger is open to)."""

    def setUp(self):
        self.actor = models.User.objects.create_user(
            'ledger-clerk', password='x', role=models.Role.FINANCE)
        self.partner = make_partner('History Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        self.batch = make_batch(self.partner, net='1000.00', tds='100.00')

    def test_nothing_recorded_yields_an_empty_trail(self):
        rows = ledger.index(JUL)['rows']
        row = next(r for r in rows if r['batch_id'] == self.batch.id)
        self.assertFalse(row['has_entry'])
        self.assertEqual(row['history'], [])

    def test_each_recorded_fact_appends_one_event_oldest_first(self):
        ledger.record_payment(
            self.batch.id, status=models.LedgerPaymentStatus.PAID,
            amount_paid='1000.00', payment_reference='UTR-1', actor=self.actor, paid_on=PAID_ON)
        ledger.record_tds_deposit(
            self.batch.id, challan_ref='CIN-1', actor=self.actor)
        row = ledger.record_gst_deposit(
            self.batch.id, gst_period='2026-07', actor=self.actor)

        what = [e['what'] for e in row['history']]
        self.assertEqual(what, ['Payment recorded', 'TDS deposit recorded',
                                'GST deposit recorded'])
        for event in row['history']:
            self.assertEqual(event['kind'], 'ledger')
            self.assertEqual(event['who'], 'ledger-clerk')
            self.assertIsNotNone(event['when'])

    def test_history_when_is_local_time(self):
        # ONE CLOCK (s102 follow-on 3): the screen slices the ISO text; a raw
        # UTC datetime here read 07:37 beside a decision history at 13:07.
        from django.utils import timezone
        ledger.record_payment(
            self.batch.id, status=models.LedgerPaymentStatus.PAID,
            amount_paid='1000.00', payment_reference='UTR-1',
            actor=self.actor, paid_on=PAID_ON)
        rows = ledger.index(JUL)['rows']
        row = next(r for r in rows if r['batch_id'] == self.batch.id)
        event = row['history'][0]
        audit = models.AuditLog.objects.filter(
            action='ledger_payment_recorded').latest('pk')
        local = timezone.localtime(audit.timestamp)
        self.assertEqual(event['when'].isoformat()[:19],
                         local.isoformat()[:19])
        self.assertEqual(event['when'].utcoffset(), local.utcoffset())

    def test_a_part_payment_says_so_in_the_trail(self):
        # 'Payment recorded' alone would imply the batch was settled in full.
        row = ledger.record_payment(
            self.batch.id, status=models.LedgerPaymentStatus.PARTIAL,
            amount_paid='400.00', payment_reference='UTR-P', actor=self.actor, paid_on=PAID_ON)
        self.assertEqual([e['what'] for e in row['history']],
                         ['Payment recorded (partial)'])

    def test_a_systemless_actor_reads_as_System(self):
        ledger.record_payment(
            self.batch.id, status=models.LedgerPaymentStatus.PAID,
            amount_paid='1000.00', payment_reference='UTR-S', actor=None, paid_on=PAID_ON)
        row = ledger.index(JUL)['rows'][0]
        self.assertEqual(row['history'][0]['who'], 'System')

    def test_history_is_scoped_to_its_own_entry(self):
        other = make_batch(make_partner('Other History', gst=False),
                           net='500.00', tds='0.00')
        ledger.record_payment(
            self.batch.id, status=models.LedgerPaymentStatus.PAID,
            amount_paid='1000.00', payment_reference='UTR-A', actor=self.actor, paid_on=PAID_ON)
        ledger.record_payment(
            other.id, status=models.LedgerPaymentStatus.PAID,
            amount_paid='500.00', payment_reference='UTR-B', actor=self.actor, paid_on=PAID_ON)

        rows = {r['batch_id']: r for r in ledger.index(JUL)['rows']}
        self.assertEqual(len(rows[self.batch.id]['history']), 1)
        self.assertEqual(len(rows[other.id]['history']), 1)

    def test_index_builds_every_trail_in_one_query(self):
        # A per-row audit fetch would be an N+1 across the cycle's batches.
        for i in range(4):
            batch = make_batch(make_partner('N1 Partner %d' % i, gst=False),
                               net='100.00', tds='0.00')
            ledger.record_payment(
                batch.id, status=models.LedgerPaymentStatus.PAID,
                amount_paid='100.00', payment_reference='UTR-%d' % i,
                actor=self.actor, paid_on=PAID_ON)

        # batches + entries + ONE history read + the PAY-1 staleness pair
        # (the cycle's payable scope, and every batch's members in one
        # values_list) + the GAP-S5a R2 OPEN-recoveries prefetch (one
        # query for the cycle) + the ADJ-1 build-note-4 pair - the
        # RELEASED-unprinted adjustments (the drift leg) and every batch's
        # printed lines (the set its foot re-derives on), one query each
        # for the cycle. RECALIBRATED from 3 in the same commit as PAY-1,
        # from 5 with R2 and from 6 with build note 4, per the working
        # model's rule 5: the tripwire's job is to catch a per-ROW fetch,
        # and every new query is per-CYCLE - the invariance test below
        # proves that by adding more batches and holding the same count.
        # RECALIBRATED from 8 with LATE-RELEASE-1 (s113): the drift map now
        # reads the payout sheet payout_carry builds, which asks four more
        # things ONCE for the cycle - the latest batch per partner, those
        # batches' ledger rows (has the money moved?), the earlier-cycle
        # policies carried into them, and whether the cycle has business
        # of its own (or, when it does, which policies are waiting to
        # carry). Still per-CYCLE: the invariance test below holds.
        with self.assertNumQueries(12):
            payload = ledger.index(JUL)
        self.assertEqual(
            sum(len(r['history']) for r in payload['rows']), 4)

    def test_index_query_count_does_not_grow_with_batches(self):
        # The real anti-N+1 assertion, stated as INVARIANCE rather than a
        # magic number: the same query count for 1 batch and for 11. A
        # per-row drift check (the PAY-1 hazard) fails this by 10.
        from django.db import connection
        from django.test.utils import CaptureQueriesContext

        with CaptureQueriesContext(connection) as small:
            ledger.index(JUL)
        for i in range(10):
            make_batch(make_partner('N2 Partner %d' % i, gst=False),
                       net='100.00', tds='0.00')
        with CaptureQueriesContext(connection) as large:
            ledger.index(JUL)
        self.assertEqual(len(large), len(small))

    def test_history_reaches_every_role_through_the_ledger_payload(self):
        # The audit LOG screen is Admin/Finance-gated; the ledger is not, so the
        # trail must ride the ledger payload to be visible to Operations/Viewer.
        self.assertNotIn(models.Role.VIEWER, __import__(
            'core.audit', fromlist=['audit']).VIEW_ROLES)
        ledger.record_payment(
            self.batch.id, status=models.LedgerPaymentStatus.PAID,
            amount_paid='1000.00', payment_reference='UTR-V', actor=self.actor, paid_on=PAID_ON)
        row = next(r for r in ledger.index(JUL)['rows']
                   if r['batch_id'] == self.batch.id)
        self.assertEqual(len(row['history']), 1)


class RehearsalLedgerCorrectionTests(TestCase):
    """`scripts/clear_rehearsal_ledger.py` takes a REHEARSAL payment claim back
    off the ledger (D-21). The 2026-08-14 e2e run recorded batch 6 as PAID
    Rs 3,964.18 on the LIVE instance; no partner was paid.

    The property under test is the one that would break the script against a
    real ledger: a PAID row must be resettable to PENDING with a NULL amount
    and a NULL date WITHOUT tripping either CheckConstraint. There is no VOID
    or REVERSED member in LedgerPaymentStatus and no reversal function in
    ledger.py, so PENDING + NULLs IS the model's documented "not paid" state -
    not a workaround.
    """

    def setUp(self):
        self.partner = make_partner('Rehearsal Partner', gst=False)

    def _rehearsal_entry(self):
        batch = make_batch(self.partner, net='3964.18', gross='3800.00',
                           gst='0.00', tds='0.00')
        ledger.record_payment(
            batch.id, models.LedgerPaymentStatus.PAID, '3964.18',
            'E2E-REHEARSAL-001', paid_on=PAID_ON)
        return models.PaymentLedgerEntry.objects.get(batch=batch)

    def test_paid_rehearsal_row_resets_to_pending_with_nulls(self):
        entry = self._rehearsal_entry()
        self.assertEqual(entry.payment_status,
                         models.LedgerPaymentStatus.PAID)
        self.assertEqual(entry.amount_paid, Decimal('3964.18'))

        # exactly what the script writes
        entry.payment_status = models.LedgerPaymentStatus.PENDING
        entry.amount_paid = None
        entry.paid_on = None
        entry.payment_reference = ''
        entry.notes = 'Rehearsal artefact corrected.'
        entry.save(update_fields=['payment_status', 'amount_paid', 'paid_on',
                                  'payment_reference', 'notes'])

        entry.refresh_from_db()
        self.assertEqual(entry.payment_status,
                         models.LedgerPaymentStatus.PENDING)
        self.assertIsNone(entry.amount_paid)
        self.assertIsNone(entry.paid_on)
        self.assertEqual(entry.payment_reference, '')
        self.assertEqual(
            models.PaymentLedgerEntry.objects.filter(
                payment_status=models.LedgerPaymentStatus.PAID).count(), 0)

    def test_the_stamp_never_selects_a_real_payment(self):
        """The script's whole safety property: it can only ever touch rows it
        stamped itself. A genuine UTR must not match."""
        rehearsal = self._rehearsal_entry()
        real_batch = make_batch(self.partner, net='500.00', gross='500.00',
                                gst='0.00', tds='0.00', run_no=2)
        ledger.record_payment(
            real_batch.id, models.LedgerPaymentStatus.PAID, '500.00',
            'UTR-REAL-99', paid_on=PAID_ON)
        real = models.PaymentLedgerEntry.objects.get(batch=real_batch)

        stamp = 'E2E-REHEARSAL'
        selected = [e for e in models.PaymentLedgerEntry.objects.all()
                    if stamp in (e.payment_reference or '')]
        self.assertEqual([e.pk for e in selected], [rehearsal.pk])
        self.assertNotIn(real.pk, [e.pk for e in selected])


class RecoveryAwareSettlementTests(TestCase):
    """GAP-S5a R2: a payment settles the AMOUNT PAYABLE (net less the
    recoveries netted into the batch). The two are equal when none was."""

    def setUp(self):
        self.partner = make_partner('Netted Partner', gst=False)
        self.batch = make_batch(self.partner, net='17400.00', tds='300.00')
        self.batch.total_recovered = Decimal('1160.00')
        self.batch.save(update_fields=['total_recovered'])

    def test_paid_must_settle_the_amount_payable_not_the_net(self):
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(self.batch.id, models.LedgerPaymentStatus.PAID,
                                  '17400.00', 'UTR-N', paid_on=PAID_ON)
        self.assertIn('exceeds the amount payable (net 17400.00 less '
                      'recoveries 1160.00) (16240.00)', str(ctx.exception))
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(self.batch.id, models.LedgerPaymentStatus.PAID,
                                  '16000.00', 'UTR-N', paid_on=PAID_ON)
        self.assertIn('must settle the full amount payable', str(ctx.exception))
        row = ledger.record_payment(self.batch.id,
                                    models.LedgerPaymentStatus.PAID,
                                    '16240.00', 'UTR-N', paid_on=PAID_ON)
        self.assertEqual(row['amount_paid'], '16240.00')
        self.assertEqual(row['recovered'], '1160.00')
        self.assertEqual(row['amount_payable'], '16240.00')
        self.assertEqual(row['net_payable'], '17400.00')

    def test_partial_is_bounded_by_the_amount_payable(self):
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(self.batch.id,
                                  models.LedgerPaymentStatus.PARTIAL,
                                  '16240.00', 'UTR-P', paid_on=PAID_ON)
        self.assertIn('less than the amount payable', str(ctx.exception))
        row = ledger.record_payment(self.batch.id,
                                    models.LedgerPaymentStatus.PARTIAL,
                                    '16239.99', 'UTR-P', paid_on=PAID_ON)
        self.assertEqual(row['payment_status'],
                         models.LedgerPaymentStatus.PARTIAL)

    def test_a_batch_recovered_in_full_settles_at_zero_as_paid_only(self):
        full = make_batch(self.partner, net='500.00', tds='0.00', run_no=2)
        full.total_recovered = Decimal('500.00')
        full.save(update_fields=['total_recovered'])
        with self.assertRaises(ValueError):
            ledger.record_payment(full.id, models.LedgerPaymentStatus.PARTIAL,
                                  '0.00', 'NETTED', paid_on=PAID_ON)
        row = ledger.record_payment(full.id, models.LedgerPaymentStatus.PAID,
                                    '0.00', 'NETTED IN FULL', paid_on=PAID_ON)
        self.assertEqual(row['amount_paid'], '0.00')
        self.assertEqual(row['amount_payable'], '0.00')
        # ...and a zero on an ordinary batch is still refused.
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(self.batch.id, models.LedgerPaymentStatus.PAID,
                                  '0.00', 'UTR-Z', paid_on=PAID_ON)
        self.assertIn('must be positive', str(ctx.exception))

    def test_an_ordinary_batch_still_names_the_net_payable(self):
        plain = make_batch(self.partner, net='100.00', tds='0.00', run_no=3)
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(plain.id, models.LedgerPaymentStatus.PAID,
                                  '100.01', 'UTR-O', paid_on=PAID_ON)
        self.assertIn('exceeds the net payable (100.00)', str(ctx.exception))

    def test_the_index_kpis_split_net_recovered_and_payable(self):
        data = ledger.index(JUL)
        self.assertEqual(data['kpis']['net_total'], '17400.00')
        self.assertEqual(data['kpis']['recovered_total'], '1160.00')
        self.assertEqual(data['kpis']['payable_total'], '16240.00')


class AdjustmentAwareSettlementTests(TestCase):
    """ADJ-1 build note 4: the released adjustment lines are INSIDE the
    batch's net (footed with the policy rows), so a payment settles the same
    amount payable as ever - net less recoveries - and the row says how much
    of the net the lines are ('of which'). RECALIBRATED the day it was
    written: the first cut added the lines to the amount payable and named
    them in every refusal; the refuters showed that left the lines' TDS out
    of the ledger's TDS due, so the foot moved inside the four totals."""

    def setUp(self):
        self.partner = make_partner('Adjusted Partner', gst=False)
        # net 29,000 = members 17,400 + an 11,600 line; TDS 500 = 300 + 200
        self.batch = make_batch(self.partner, net='29000.00', tds='500.00',
                                gross='25000.00', gst='4500.00')
        self.batch.total_adjustments = Decimal('11600.00')
        self.batch.save(update_fields=['total_adjustments'])

    def test_paid_settles_the_net_which_already_holds_the_line(self):
        self.assertEqual(ledger.settle_label(self.batch), 'net payable')
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(self.batch.id, models.LedgerPaymentStatus.PAID,
                                  '17400.00', 'UTR-A', paid_on=PAID_ON)
        self.assertIn('must settle the full net payable (29000.00)',
                      str(ctx.exception))
        row = ledger.record_payment(self.batch.id,
                                    models.LedgerPaymentStatus.PAID,
                                    '29000.00', 'UTR-A', paid_on=PAID_ON)
        self.assertEqual((row['net_payable'], row['adjustments'], row['tds'],
                          row['recovered'], row['amount_payable'],
                          row['amount_paid']),
                         ('29000.00', '11600.00', '500.00', '0.00',
                          '29000.00', '29000.00'))

    def test_with_a_recovery_the_r2_wording_names_net_and_recoveries_only(self):
        self.batch.total_recovered = Decimal('1160.00')
        self.batch.save(update_fields=['total_recovered'])
        self.assertEqual(ledger.settle_label(self.batch),
                         'amount payable (net 29000.00 less recoveries 1160.00)')
        self.assertEqual(self.batch.amount_payable, Decimal('27840.00'))
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(self.batch.id,
                                  models.LedgerPaymentStatus.PARTIAL,
                                  '27840.00', 'UTR-P', paid_on=PAID_ON)
        self.assertIn('less than the amount payable (net 29000.00 less '
                      'recoveries 1160.00) (27840.00)', str(ctx.exception))
        self.assertNotIn('adjustments', str(ctx.exception))
        row = ledger.record_payment(self.batch.id,
                                    models.LedgerPaymentStatus.PARTIAL,
                                    '27839.99', 'UTR-P', paid_on=PAID_ON)
        self.assertEqual(row['payment_status'],
                         models.LedgerPaymentStatus.PARTIAL)

    def test_the_index_kpis_carry_the_of_which_and_the_whole_tds_due(self):
        data = ledger.index(JUL)
        k = data['kpis']
        self.assertEqual((k['net_total'], k['adjustments_total'],
                          k['recovered_total'], k['payable_total'],
                          k['tds_due_total']),
                         ('29000.00', '11600.00', '0.00', '29000.00',
                          '500.00'))
        row = data['rows'][0]
        self.assertEqual((row['adjustments'], row['amount_payable']),
                         ('11600.00', '29000.00'))

    def test_the_store_keeps_the_lines_inside_the_net(self):
        self.batch.total_adjustments = Decimal('29000.01')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                self.batch.save(update_fields=['total_adjustments'])
        self.batch.total_adjustments = Decimal('29000.00')
        self.batch.save(update_fields=['total_adjustments'])
        plain = make_batch(self.partner, net='100.00', tds='0.00', run_no=2)
        self.assertEqual(ledger.settle_label(plain), 'net payable')


class PartPaymentTopUpTests(TestCase):
    """LEDGER-UX-1 (s109 follow-on 9). A part payment stays OPEN on the
    ledger so the balance can be recorded later - and recording it used to
    OVERWRITE the entry: the first transfer's amount, date and reference
    vanished from every screen (the trail said only 'Payment recorded
    (partial)'), and a second PARTIAL of the balance LOWERED the amount
    recorded as paid, leaving the ledger showing money still owed that had
    been paid. THE RULE: a recorded payment is only ever ADDED TO. Each
    recording is one transfer; the entry holds the total recorded so far;
    nothing already recorded is replaced, and every transfer keeps its own
    amount, date and reference in the trail."""

    D1 = date(2026, 7, 20)
    D2 = date(2026, 7, 25)

    def setUp(self):
        self.partner = make_partner('TopUp Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        self.batch = make_batch(self.partner, net='1000.00', tds='100.00')

    def _pay(self, status, amount, ref, on):
        return ledger.record_payment(self.batch.id, status, amount, ref,
                                     paid_on=on)

    def _entry(self):
        return models.PaymentLedgerEntry.objects.get(batch=self.batch)

    def _part(self, amount='400.00', ref='UTR-1', on=None):
        return self._pay(models.LedgerPaymentStatus.PARTIAL, amount, ref,
                         on or self.D1)

    def test_the_balance_settles_the_payout_and_the_total_is_kept(self):
        self._part()
        row = self._pay(models.LedgerPaymentStatus.PAID, '600.00', 'UTR-2',
                        self.D2)
        self.assertEqual(row['payment_status'],
                         models.LedgerPaymentStatus.PAID)
        self.assertEqual(row['amount_paid'], '1000.00')
        self.assertEqual(row['balance_payable'], '0.00')
        entry = self._entry()
        self.assertEqual(entry.amount_paid, Decimal('1000.00'))
        # The entry names the transfer that settled it...
        self.assertEqual((entry.payment_reference, entry.paid_on),
                         ('UTR-2', self.D2))
        # ...and the trail keeps BOTH transfers, each with its own facts.
        details = [e['detail'] for e in row['history']]
        self.assertEqual(len(details), 2)
        self.assertIn('400.00', details[0])
        self.assertIn('UTR-1', details[0])
        self.assertIn('20 Jul 2026', details[0])
        self.assertIn('600.00', details[1])
        self.assertIn('UTR-2', details[1])
        self.assertIn('25 Jul 2026', details[1])
        self.assertIn('1,000.00 recorded in total', details[1])

    def test_a_second_part_payment_adds_to_the_first(self):
        self._part()
        row = self._pay(models.LedgerPaymentStatus.PARTIAL, '250.00', 'UTR-2',
                        self.D2)
        self.assertEqual(row['payment_status'],
                         models.LedgerPaymentStatus.PARTIAL)
        self.assertEqual(row['amount_paid'], '650.00')
        self.assertEqual(row['balance_payable'], '350.00')

    def test_a_transfer_beyond_the_balance_is_refused_and_nothing_moves(self):
        self._part()
        with self.assertRaises(ValueError) as ctx:
            self._pay(models.LedgerPaymentStatus.PAID, '1000.00', 'UTR-2',
                      self.D2)
        self.assertIn('400.00 already recorded', str(ctx.exception))
        entry = self._entry()
        self.assertEqual((entry.amount_paid, entry.payment_reference,
                          entry.paid_on),
                         (Decimal('400.00'), 'UTR-1', self.D1))
        self.assertEqual(models.AuditLog.objects.filter(
            action='ledger_payment_recorded').count(), 1)

    def test_paid_must_be_exactly_the_balance(self):
        self._part()
        with self.assertRaises(ValueError) as ctx:
            self._pay(models.LedgerPaymentStatus.PAID, '500.00', 'UTR-2',
                      self.D2)
        self.assertIn('600.00', str(ctx.exception))
        self.assertEqual(self._entry().amount_paid, Decimal('400.00'))

    def test_a_part_payment_that_clears_the_balance_is_refused(self):
        self._part()
        with self.assertRaises(ValueError) as ctx:
            self._pay(models.LedgerPaymentStatus.PARTIAL, '600.00', 'UTR-2',
                      self.D2)
        self.assertIn('record it as PAID', str(ctx.exception))
        self.assertEqual(self._entry().payment_status,
                         models.LedgerPaymentStatus.PARTIAL)

    def test_a_payout_paid_in_full_takes_no_further_recording(self):
        self._pay(models.LedgerPaymentStatus.PAID, '1000.00', 'UTR-1', self.D1)
        for status, amount in ((models.LedgerPaymentStatus.PAID, '1000.00'),
                               (models.LedgerPaymentStatus.PARTIAL, '10.00')):
            with self.assertRaises(ValueError) as ctx:
                self._pay(status, amount, 'UTR-9', self.D2)
            self.assertIn('already recorded as paid in full',
                          str(ctx.exception))
        entry = self._entry()
        self.assertEqual((entry.payment_reference, entry.paid_on),
                         ('UTR-1', self.D1))

    def test_a_reference_already_recorded_is_refused(self):
        self._part()
        self._pay(models.LedgerPaymentStatus.PARTIAL, '100.00', 'UTR-2',
                  self.D2)
        for ref in ('UTR-2', 'UTR-1', '  UTR-1 '):
            with self.assertRaises(ValueError) as ctx:
                self._pay(models.LedgerPaymentStatus.PARTIAL, '50.00', ref,
                          self.D2)
            self.assertIn('already recorded on this payout',
                          str(ctx.exception))
        self.assertEqual(self._entry().amount_paid, Decimal('500.00'))

    def test_a_transfer_dated_before_the_recorded_one_is_refused(self):
        self._part(on=self.D2)
        with self.assertRaises(ValueError) as ctx:
            self._pay(models.LedgerPaymentStatus.PAID, '600.00', 'UTR-2',
                      self.D1)
        self.assertIn('before the transfer already recorded',
                      str(ctx.exception))
        # The same day is not "before".
        row = self._pay(models.LedgerPaymentStatus.PAID, '600.00', 'UTR-2',
                        self.D2)
        self.assertEqual(row['amount_paid'], '1000.00')

    def test_a_first_recording_reads_exactly_as_before(self):
        row = self._part()
        self.assertEqual(row['amount_paid'], '400.00')
        self.assertEqual(row['balance_payable'], '600.00')
        self.assertEqual([e['what'] for e in row['history']],
                         ['Payment recorded (partial)'])
        self.assertEqual(row['history'][0]['detail'],
                         '\u20b9400.00 paid on 20 Jul 2026, reference UTR-1')

    def test_the_balance_on_every_row_state(self):
        row = next(r for r in ledger.index(JUL)['rows']
                   if r['batch_id'] == self.batch.id)
        self.assertEqual(row['balance_payable'], '1000.00')   # nothing yet
        draft = models.PayoutBatch.objects.create(
            month=JUL, partner=make_partner('Draft TopUp', gst=False),
            run_no=1)
        drow = next(r for r in ledger.index(JUL)['rows']
                    if r['batch_id'] == draft.id)
        self.assertIsNone(drow['balance_payable'])            # no net yet

    def test_the_tds_and_gst_facts_carry_their_evidence_in_the_trail(self):
        ledger.record_tds_deposit(self.batch.id, challan_ref='CIN-7',
                                  deposited_on=date(2026, 8, 7))
        row = ledger.record_gst_deposit(self.batch.id, gst_period='2026-07')
        details = [e['detail'] for e in row['history']]
        self.assertEqual(details, ['Challan CIN-7, deposited on 07 Aug 2026',
                                   'Return period 2026-07'])

    # --- the refutation round (LEDGER-UX-1, s109 follow-on 9) --------------

    def test_an_added_transfer_is_its_own_action(self):
        """Before the rule a second recording REPLACED the first under the
        same action as a first recording; the trail could not tell them
        apart. A transfer added to the total is its own audit action."""
        self._part()
        row = self._pay(models.LedgerPaymentStatus.PAID, '600.00', 'UTR-2',
                        self.D2)
        self.assertEqual([e['what'] for e in row['history']],
                         ['Payment recorded (partial)', 'Payment added'])
        self.assertEqual(
            list(models.AuditLog.objects.filter(
                entity_type='PaymentLedgerEntry').order_by('id')
                .values_list('action', flat=True)),
            [ledger.PAYMENT_RECORDED, ledger.PAYMENT_ADDED])
        self.assertEqual(row['payment_transfers'], 2)

    def test_references_compare_letters_and_digits_only(self):
        self._part(ref='UTR-1')
        for ref in ('utr-1', 'UTR 1', 'UTR1'):
            with self.assertRaises(ValueError) as ctx:
                self._pay(models.LedgerPaymentStatus.PARTIAL, '50.00', ref,
                          self.D2)
            self.assertIn('already recorded on this payout',
                          str(ctx.exception))
        self.assertEqual(self._entry().amount_paid, Decimal('400.00'))

    def test_a_payment_or_deposit_dated_in_the_future_is_refused(self):
        from datetime import timedelta

        from django.utils import timezone
        tomorrow = timezone.localdate() + timedelta(days=1)
        with self.assertRaises(ValueError) as ctx:
            self._part(on=tomorrow)
        self.assertIn('cannot be dated in the future', str(ctx.exception))
        self.assertFalse(models.PaymentLedgerEntry.objects.exists())
        with self.assertRaises(ValueError):
            ledger.record_tds_deposit(self.batch.id, challan_ref='CIN-F',
                                      deposited_on=tomorrow)
        # Today is not the future.
        row = self._part(on=timezone.localdate())
        self.assertEqual(row['amount_paid'], '400.00')

    def test_a_paid_entry_that_differs_from_the_payable_shows_it(self):
        """The balance of a PAID entry is not assumed to be zero."""
        models.PaymentLedgerEntry.objects.create(
            batch=self.batch, gst_registered=True,
            gst_deposit_status=models.GstDepositStatus.AWAITING,
            payment_status=models.LedgerPaymentStatus.PAID,
            amount_paid=Decimal('900.00'), paid_on=self.D1,
            payment_reference='UTR-X')
        row = next(r for r in ledger.index(JUL)['rows']
                   if r['batch_id'] == self.batch.id)
        self.assertEqual(row['balance_payable'], '100.00')

    def _replace_the_old_way(self):
        """What a second recording did before the rule: the entry's figures
        REPLACED (400 -> 250, UTR-1 -> UTR-2), audited as a recording."""
        self._part()
        entry = self._entry()
        before = ledger._snapshot(entry)
        entry.amount_paid = Decimal('250.00')
        entry.payment_reference = 'UTR-2'
        entry.paid_on = self.D2
        entry.save()
        models.AuditLog.objects.create(
            action=ledger.PAYMENT_RECORDED, entity_type='PaymentLedgerEntry',
            entity_id=str(entry.pk), before_values=before,
            after_values=ledger._snapshot(entry))
        return entry

    def test_a_part_payment_replaced_before_the_rule_holds(self):
        self._replace_the_old_way()
        row = next(r for r in ledger.index(JUL)['rows']
                   if r['batch_id'] == self.batch.id)
        self.assertIn('REPLACED the first', row['payment_blocked_reason'])
        self.assertIsNone(row['balance_payable'])
        self.assertIn('replacing \u20b9400.00', row['history'][-1]['detail'])
        with self.assertRaises(ValueError) as ctx:
            self._pay(models.LedgerPaymentStatus.PAID, '750.00', 'UTR-3',
                      self.D2)
        self.assertIn('REPLACED the first', str(ctx.exception))
        self.assertEqual(self._entry().amount_paid, Decimal('250.00'))

    def test_a_reset_is_the_audited_way_out(self):
        self._replace_the_old_way()
        row = ledger.reset_payment(self.batch.id,
                                   reason='Two transfers: 400 and 250.')
        self.assertEqual((row['payment_status'], row['amount_paid'],
                          row['paid_on'], row['payment_reference']),
                         (models.LedgerPaymentStatus.PENDING, None, None, ''))
        self.assertIsNone(row['payment_blocked_reason'])
        self.assertEqual(row['balance_payable'], '1000.00')
        self.assertEqual(row['payment_transfers'], 0)
        self.assertEqual(row['history'][-1]['what'], 'Payment record reset')
        self.assertEqual(row['history'][-1]['detail'],
                         'Reset to pending: Two transfers: 400 and 250.')
        reset = models.AuditLog.objects.get(action=ledger.PAYMENT_RESET)
        self.assertEqual(reset.before_values['amount_paid'], '250.00')
        # Recorded again, transfer by transfer - the old references are
        # history now, not a refusal.
        self._part(ref='UTR-1')
        row = self._pay(models.LedgerPaymentStatus.PARTIAL, '250.00', 'UTR-2',
                        self.D2)
        self.assertEqual((row['amount_paid'], row['balance_payable']),
                         ('650.00', '350.00'))

    def test_a_reset_needs_a_reason_and_a_recorded_payment(self):
        with self.assertRaises(ValueError):
            ledger.reset_payment(self.batch.id, reason='No payment yet.')
        self._part()
        for bad in ('', '   ', 'x' * 501):
            with self.assertRaises(ValueError):
                ledger.reset_payment(self.batch.id, reason=bad)
        self.assertEqual(self._entry().amount_paid, Decimal('400.00'))

    def test_a_rehearsal_correction_shows_in_the_trail(self):
        """scripts/clear_rehearsal_ledger.py's action: without it the false
        claim it corrected read as a payment beside a pending row."""
        self._pay(models.LedgerPaymentStatus.PAID, '1000.00',
                  'E2E-REHEARSAL-001', self.D1)
        entry = self._entry()
        entry.payment_status = models.LedgerPaymentStatus.PENDING
        entry.amount_paid = None
        entry.paid_on = None
        entry.payment_reference = ''
        entry.save()
        models.AuditLog.objects.create(
            action=ledger.REHEARSAL_CORRECTED,
            entity_type='PaymentLedgerEntry', entity_id=str(entry.pk),
            before_values={}, after_values={'note': 'No partner was paid.'})
        row = next(r for r in ledger.index(JUL)['rows']
                   if r['batch_id'] == self.batch.id)
        self.assertEqual(row['history'][-1]['what'],
                         'Payment record reset (rehearsal)')
        self.assertEqual(row['history'][-1]['detail'],
                         'Reset to pending: No partner was paid.')
        self.assertEqual(row['payment_transfers'], 0)

    def test_audit_rows_older_than_the_entry_are_not_its_history(self):
        """An id reused after a table rebuild or a restore must not inherit
        the history - or the references - of the entry that had it before."""
        # AuditLog is append-only (its timestamp cannot be back-dated), so
        # the trail builder is fed the two rows directly: one written before
        # the entry existed, one after.
        from datetime import timedelta
        from types import SimpleNamespace
        self._part()
        entry = self._entry()
        own = models.AuditLog.objects.get(entity_id=str(entry.pk))

        def row(ts, ref):
            return SimpleNamespace(
                action=ledger.PAYMENT_RECORDED, timestamp=ts, actor_id=None,
                actor=None, before_values=None,
                after_values={'payment_status': 'PARTIAL',
                              'amount_paid': '9.00', 'paid_on': '2026-01-01',
                              'payment_reference': ref})

        trail = ledger._trail(entry, [
            row(entry.created_at - timedelta(days=30), 'OLD-UTR'), own])
        self.assertEqual(len(trail['events']), 1)
        self.assertEqual(trail['transfers'], 1)
        self.assertEqual(trail['ref_keys'], frozenset({'UTR1'}))
class LedgerUx2Tests(TestCase):
    """LEDGER-UX-2 (s110): a zero settlement demands no invented UTR/date
    (item 6); notes append and land on the audit row, never overwritten
    (item 4)."""

    def setUp(self):
        self.partner = make_partner('Ux2 Partner', gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)

    def _generated(self):
        return make_batch(self.partner, net='500.00', tds='50.00',
                          gross='500.00', gst='50.00')

    def _zero_batch(self):
        # Recovered in full: net 500.00, recoveries 500.00 -> payable 0.00.
        batch = self._generated()
        batch.total_recovered = batch.total_net_payable
        batch.save(update_fields=['total_recovered'])
        return batch

    def test_a_zero_settlement_needs_no_reference_and_no_date(self):
        batch = self._zero_batch()
        row = ledger.record_payment(
            batch.pk, models.LedgerPaymentStatus.PAID, '0.00', '', None)
        self.assertEqual(row['payment_status'],
                         models.LedgerPaymentStatus.PAID)
        entry = models.PaymentLedgerEntry.objects.get(batch=batch)
        self.assertEqual(entry.payment_reference,
                         'NIL - nothing transferred (settled by recovery)')
        self.assertEqual(entry.paid_on, timezone.localdate())

    def test_a_real_payment_still_requires_reference_and_date(self):
        batch = self._generated()
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(batch.pk, models.LedgerPaymentStatus.PAID,
                                  '500.00', '', date(2026, 7, 20))
        self.assertIn('payment reference', str(ctx.exception))
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(batch.pk, models.LedgerPaymentStatus.PAID,
                                  '500.00', 'UTR-9', None)
        self.assertIn('payment date', str(ctx.exception))

    def test_notes_append_and_land_on_the_audit_row(self):
        batch = self._generated()
        ledger.record_payment(batch.pk, models.LedgerPaymentStatus.PARTIAL,
                              '200.00', 'UTR-1', date(2026, 7, 20),
                              notes='first transfer, part of the month')
        ledger.record_payment(batch.pk, models.LedgerPaymentStatus.PAID,
                              '300.00', 'UTR-2', date(2026, 7, 25),
                              notes='balance settled')
        entry = models.PaymentLedgerEntry.objects.get(batch=batch)
        self.assertEqual(entry.notes,
                         'first transfer, part of the month\nbalance settled')
        last = (models.AuditLog.objects
                .filter(action=ledger.PAYMENT_ADDED,
                        entity_id=str(entry.pk)).latest('id'))
        self.assertEqual(last.after_values['notes'], entry.notes)

    def test_a_notes_overflow_is_refused_never_truncated(self):
        batch = self._generated()
        ledger.record_payment(batch.pk, models.LedgerPaymentStatus.PARTIAL,
                              '200.00', 'UTR-1', date(2026, 7, 20),
                              notes='x' * 490)
        with self.assertRaises(ValueError) as ctx:
            ledger.record_payment(batch.pk, models.LedgerPaymentStatus.PAID,
                                  '300.00', 'UTR-2', date(2026, 7, 25),
                                  notes='y' * 20)
        self.assertIn('capped at 500', str(ctx.exception))
        entry = models.PaymentLedgerEntry.objects.get(batch=batch)
        self.assertEqual(entry.notes, 'x' * 490)
