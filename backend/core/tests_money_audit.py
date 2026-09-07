"""AUD-E2-003 / AUD-E2-005: the compliance timeline records WHICH
record's money moved, and a FAILURE leaves a trace.

TWO HALVES, both from the same finding.

(1) PER-RECORD MONEY AUDIT. Before this, `calc_runs.run_cycle` wrote ONE
audit row per run, carrying status COUNTS. A recompute that moved a figure
without moving a status - a rate correction, a slab change, a re-priced
base - was invisible: the trail said "200 records, 12 held" and nothing
about which figure became what. It is written at the run site, not inside
the engine, because engine.py is seam (a) and its compute region is frozen.

(2) THE FAILURE BRANCHES. An ingestion parse failure, both reconciliation
import failures, the SLA escalation stamp and the vendor payload FAILED
branch each set a status and returned or re-raised with nothing on the
timeline. "A FAILED upload leaves no compliance trace" was literal.
"""
import io
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone

from core import calc_runs, ingestion, models, recon, vendor_sync
from core.tests_recon import make_calc_record
from core.tests_ingestion import build_xlsx, make_template, row, seed_insurer, seed_partner

JUL = date(2026, 7, 1)


class PerRecordMoneyAuditTests(TestCase):
    """Half one. The run site emits a before/after row for each record whose
    FIGURES moved - and stays silent for the ones that did not."""

    def _rows(self):
        return models.AuditLog.objects.filter(
            action=calc_runs.MONEY_AUDIT_ACTION)

    def test_the_snapshot_is_exact_decimal_strings_not_floats(self):
        """A money value re-read as a float is a different number. The
        snapshot is what a compliance reader gets back years later."""
        policy = _policy('SNAP-1')
        record = make_calc_record(policy, net_payable='1960.05')
        snap = calc_runs.money_snapshot(record)
        self.assertEqual(snap['net_payable'], '1960.05')
        self.assertIsInstance(snap['net_payable'], str)
        for field in calc_runs.MONEY_AUDIT_FIELDS:
            self.assertIn(field, snap)
        self.assertIsNone(calc_runs.money_snapshot(None))

    def test_a_figure_that_moves_is_audited_before_and_after(self):
        record = make_calc_record(_policy('MOVE-1'), net_payable='100.00')
        before = calc_runs.money_snapshot(record)
        record.net_payable = Decimal('250.00')
        record.save(update_fields=['net_payable'])
        record.refresh_from_db()

        wrote = calc_runs._audit_money_change(
            record, before, calc_runs.money_snapshot(record), None)

        self.assertTrue(wrote)
        entry = self._rows().get()
        self.assertEqual(entry.entity_type, 'CommissionRecord')
        self.assertEqual(entry.entity_id, str(record.pk))
        self.assertEqual(entry.before_values['net_payable'], '100.00')
        self.assertEqual(entry.after_values['net_payable'], '250.00')
        # The policy it belongs to, so a reader can get from a figure to a
        # policy number without joining through a deleted record.
        self.assertEqual(entry.after_values['policy_id'], record.policy_id)

    def test_a_recompute_that_changes_nothing_writes_nothing(self):
        """The trail this creates must not be the thing that buries it: a
        200-policy cycle recomputed to the same numbers writes 0 rows."""
        record = make_calc_record(_policy('SAME-1'), net_payable='100.00')
        snap = calc_runs.money_snapshot(record)
        self.assertFalse(
            calc_runs._audit_money_change(record, snap, dict(snap), None))
        self.assertEqual(self._rows().count(), 0)

    def test_a_first_computation_records_that_none_existed(self):
        record = make_calc_record(_policy('NEW-1'), net_payable='100.00')
        wrote = calc_runs._audit_money_change(
            record, None, calc_runs.money_snapshot(record), None)
        self.assertTrue(wrote)
        self.assertEqual(self._rows().get().before_values, {'existed': False})

    def test_a_hold_reason_is_part_of_the_money_set(self):
        """A record that stops paying has moved its money to nothing; the
        REASON is the whole content of that change."""
        self.assertIn('hold_reason', calc_runs.MONEY_AUDIT_FIELDS)
        self.assertIn('status', calc_runs.MONEY_AUDIT_FIELDS)
        record = make_calc_record(_policy('HOLD-1'), net_payable='100.00')
        before = calc_runs.money_snapshot(record)
        record.status = models.CommissionStatus.HOLD
        record.hold_reason = 'synthetic hold'
        record.net_payable = None
        record.save(update_fields=['status', 'hold_reason', 'net_payable'])
        record.refresh_from_db()
        calc_runs._audit_money_change(
            record, before, calc_runs.money_snapshot(record), None)
        entry = self._rows().get()
        self.assertFalse(entry.before_values['hold_reason'],
                         'a paying record carries no hold reason')
        self.assertEqual(entry.after_values['hold_reason'], 'synthetic hold')
        self.assertIsNone(entry.after_values['net_payable'])


class FailureBranchAuditTests(TestCase):
    """Half two. Each branch set a status and left the timeline empty."""

    def test_an_unreadable_upload_is_audited_not_only_notified(self):
        batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            source_template=make_template(), original_filename='broken.xlsx')
        with self.assertRaises(Exception):
            ingestion.ingest_workbook(batch, io.BytesIO(b'not a workbook'))
        batch.refresh_from_db()
        self.assertEqual(batch.status,
                         models.IngestionBatchStatus.FAILED)
        entry = models.AuditLog.objects.get(action='ingestion_batch_failed')
        self.assertEqual(entry.entity_id, str(batch.pk))
        self.assertEqual(entry.after_values['original_filename'],
                         'broken.xlsx')
        self.assertIn('Parse failed', entry.after_values['reason'])

    def test_a_failed_statement_import_is_audited(self):
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon._audit_run_failed(run)
        entry = models.AuditLog.objects.get(
            action='reconciliation_run_failed')
        self.assertEqual(entry.entity_type, 'ReconciliationRun')
        self.assertEqual(entry.entity_id, str(run.pk))

    def test_both_import_paths_call_the_same_writer(self):
        """Two entry points, one failure branch each, byte-identical - so
        they must not drift into auditing differently (or one of them not
        at all, which is how this one was missed the first time)."""
        import inspect
        source = inspect.getsource(recon)
        self.assertEqual(source.count('_audit_run_failed(run)'), 3,
                         'expected one definition and TWO call sites')

    def test_an_unreadable_vendor_payload_is_audited(self):
        batch = vendor_sync.stage_payload(
            'not a list at all', 'synthetic source', filename='v.json')
        self.assertEqual(batch.status,
                         models.VendorSyncBatchStatus.FAILED)
        entry = models.AuditLog.objects.get(action='vendor_batch_failed')
        self.assertEqual(entry.entity_id, str(batch.pk))
        self.assertEqual(entry.after_values['source_label'],
                         'synthetic source')
        self.assertTrue(entry.after_values['reason'])


def _policy(policy_no):
    partner = models.Partner.objects.filter(name='Bright Referrals').first()
    if partner is None:
        partner = seed_partner('Bright Referrals')
    batch = models.IngestionBatch.objects.create(
        cycle_month=JUL, source=models.PolicySource.UPLOAD,
        source_template=make_template())
    return models.Policy.objects.create(
        policy_no=policy_no, partner=partner,
        product=models.ProductLine.HEALTH, segment='Retail',
        insurer='Acme General Insurance Ltd', net_premium=Decimal('10000'),
        issue_date=date(2026, 7, 15), source=models.PolicySource.UPLOAD,
        ingestion_batch=batch)
