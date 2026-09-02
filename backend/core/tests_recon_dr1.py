"""DR-1 reconciliation-hardening behavior tests (runs in the preship gate).

Covers the four DR-1 recon workstreams, all no-seam, all against SYNTHETIC
fixtures (fake values, real headers - NO client row loaded, seam (c)):
  RECON-TOL     - configurable premium-match tolerance (default 0 = exact).
  RECON-PENDING - NOT_FOUND -> the softer 'pending' composite status.
  RECON-SLA     - hold-aging first_held_at anchor + the escalate_aged_holds
                  sweep (RECON_HOLD_AGED, STAGED-only, seam (b)).
  RECON-MIS-MAP - per-insurer MisColumnMapping resolution incl. the pinned-
                  insurer default for single-insurer statements, exercised
                  against every real schema's headers.
Plus the recon_config resolver (defaults / append / supersede / validation).
"""
import io
from datetime import date, timedelta

from decimal import Decimal

import openpyxl
from django.core.management import call_command
from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from core import dashboard, models, payouts, recon, recon_config
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy, make_run)

JUL = date(2026, 7, 1)
AUG = date(2026, 8, 1)
JUN = date(2026, 6, 1)


def _reconcile(records, cells, cycle=JUL):
    """Stage `cells` (canonical dicts) into a fresh run and reconcile `records`.
    Returns (run, report)."""
    run = make_run(cycle)
    if cells:
        recon.stage_mis_run(run, [(i + 2, c) for i, c in enumerate(cells)])
    return run, recon.reconcile_run(run, records)


def _cell(policy_no, insurer, premium, incoming):
    return dict(policy_no=policy_no, insurer=insurer, premium=premium,
                incoming_commission=incoming)


# ---------------------------------------------------------------------------
# RECON-TOL - configurable premium-match tolerance
# ---------------------------------------------------------------------------

class ReconToleranceTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()

    def _record(self, policy_no='POL-T', net_premium='10000.00',
                net_payable='1960.00'):
        policy = make_policy(self.partner, self.ins, policy_no=policy_no,
                             net_premium=net_premium)
        return make_calc_record(policy, net_payable=net_payable)

    def test_default_tolerance_zero_is_exact_mismatch(self):
        # No config row -> tolerance 0 -> a 1.00 premium difference is a MISMATCH
        # (byte-identical to pre-DR-1).
        rec = self._record()
        _run, report = _reconcile([rec], [_cell('POL-T', self.ins.canonical_name,
                                                '10001.00', '5000.00')])
        self.assertEqual(report['mismatch'], 1)
        item = rec.reconciliations.get()
        self.assertFalse(item.premium_matched)
        self.assertEqual(item.premium_variance, Decimal('1.00'))

    def test_within_tolerance_matches_and_still_records_variance(self):
        recon_config.append_config(models.ReconConfigKey.PREMIUM_TOLERANCE,
                                   Decimal('5.00'), JUL)
        rec = self._record()
        _run, report = _reconcile([rec], [_cell('POL-T', self.ins.canonical_name,
                                                '10003.00', '5000.00')])
        self.assertEqual(report['matched'], 1)
        item = rec.reconciliations.get()
        self.assertTrue(item.premium_matched)
        # The variance is STILL recorded + surfaced - tolerance never hides it.
        self.assertEqual(item.premium_variance, Decimal('3.00'))

    def test_negative_variance_within_tolerance_matches(self):
        recon_config.append_config(models.ReconConfigKey.PREMIUM_TOLERANCE,
                                   Decimal('5.00'), JUL)
        rec = self._record()
        # MIS premium LOWER by 3 -> variance -3 -> abs within tolerance.
        _run, report = _reconcile([rec], [_cell('POL-T', self.ins.canonical_name,
                                                '9997.00', '5000.00')])
        self.assertEqual(report['matched'], 1)

    def test_beyond_tolerance_flags_mismatch(self):
        recon_config.append_config(models.ReconConfigKey.PREMIUM_TOLERANCE,
                                   Decimal('5.00'), JUL)
        rec = self._record()
        _run, report = _reconcile([rec], [_cell('POL-T', self.ins.canonical_name,
                                                '10010.00', '5000.00')])
        self.assertEqual(report['mismatch'], 1)
        self.assertFalse(rec.reconciliations.get().premium_matched)


# ---------------------------------------------------------------------------
# RECON-PENDING - NOT_FOUND -> the softer 'pending' composite status
# ---------------------------------------------------------------------------

class ReconPendingTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def _record(self, policy_no):
        policy = make_policy(self.partner, self.ins, policy_no=policy_no,
                             batch=self.batch)
        return make_calc_record(policy)

    def test_not_found_composite_status_is_pending(self):
        rec = self._record('POL-NF')
        _reconcile([rec], [])   # no MIS rows -> NOT_FOUND hold
        self.assertEqual(payouts.display_status(rec), payouts.PENDING)

    def test_mismatch_stays_mismatch_not_pending(self):
        rec = self._record('POL-MM')
        _reconcile([rec], [_cell('POL-MM', self.ins.canonical_name,
                                 '99999.00', '1.00')])
        self.assertEqual(payouts.display_status(rec), payouts.MISMATCH)

    def test_dashboard_pending_is_its_own_bucket_not_on_hold(self):
        pend = self._record('POL-P')
        mism = self._record('POL-M')
        _reconcile([pend], [])   # pending
        _reconcile([mism], [_cell('POL-M', self.ins.canonical_name,
                                  '99999.00', '1.00')])   # mismatch
        kpis = dashboard.build_dashboard(JUL)['kpis']
        self.assertEqual(kpis['pending']['count'], 1)
        # The pending record is NOT counted in the on-hold discrepancy rollup.
        self.assertEqual(kpis['on_hold']['count'], 1)   # just the mismatch
        self.assertEqual(kpis['on_hold']['mismatch_count'], 1)
        # A pending record carries a computed (withheld) figure - it is summed.
        self.assertEqual(Decimal(kpis['pending']['amount']), Decimal('1960.00'))


# ---------------------------------------------------------------------------
# RECON-SLA - hold-aging anchor + the escalate_aged_holds sweep
# ---------------------------------------------------------------------------

class ReconSlaTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()

    def _held_record(self, policy_no='POL-H', cycle=JUL):
        policy = make_policy(self.partner, self.ins, policy_no=policy_no)
        rec = make_calc_record(policy)
        _reconcile([rec], [], cycle=cycle)   # NOT_FOUND -> OPEN hold
        return rec

    def test_fresh_hold_stamps_first_held_at(self):
        rec = self._held_record()
        item = rec.reconciliations.get()
        self.assertIsNotNone(item.first_held_at)
        self.assertIsNone(item.sla_escalated_at)

    def test_escalate_emits_once_and_is_idempotent(self):
        rec = self._held_record()
        future = timezone.now() + timedelta(days=10)   # past the 7-day SLA
        staged = recon.escalate_aged_holds(as_of=future)
        self.assertEqual(staged, 1)
        item = rec.reconciliations.get()
        self.assertIsNotNone(item.sla_escalated_at)
        self.assertEqual(models.Notification.objects.filter(
            kind=models.NotificationKind.RECON_HOLD_AGED).count(), 1)
        # A second sweep must NOT re-emit (first-escalation guard).
        self.assertEqual(recon.escalate_aged_holds(as_of=future), 0)
        self.assertEqual(models.Notification.objects.filter(
            kind=models.NotificationKind.RECON_HOLD_AGED).count(), 1)

    def test_not_yet_aged_hold_is_not_escalated(self):
        self._held_record()
        soon = timezone.now() + timedelta(days=2)   # within the 7-day SLA
        self.assertEqual(recon.escalate_aged_holds(as_of=soon), 0)

    def test_sla_days_config_overrides_default(self):
        self._held_record()
        recon_config.append_config(models.ReconConfigKey.HOLD_SLA_DAYS,
                                   Decimal('30'), JUL)
        # 10 days old but the SLA is now 30 -> not yet aged.
        self.assertEqual(recon.escalate_aged_holds(
            as_of=timezone.now() + timedelta(days=10)), 0)

    def test_rejected_record_hold_is_not_escalated(self):
        rec = self._held_record()
        rec.status = models.CommissionStatus.REJECTED
        rec.save(update_fields=['status'])
        self.assertEqual(recon.escalate_aged_holds(
            as_of=timezone.now() + timedelta(days=10)), 0)

    def test_carry_forward_preserves_anchor_and_escalation_guard(self):
        rec = self._held_record(cycle=JUL)
        item1 = rec.reconciliations.get()
        recon.escalate_aged_holds(as_of=timezone.now() + timedelta(days=10))
        item1.refresh_from_db()
        self.assertIsNotNone(item1.sla_escalated_at)
        # A later cycle still NOT_FOUND -> the hold carries; the anchor + the
        # escalation guard must survive so it never re-escalates.
        _reconcile([rec], [], cycle=AUG)
        item2 = rec.reconciliations.order_by('-created_at', '-id').first()
        self.assertEqual(item2.hold_state, models.HoldState.OPEN)
        self.assertEqual(item2.first_held_cycle, JUL)
        self.assertEqual(item2.first_held_at, item1.first_held_at)
        self.assertEqual(item2.sla_escalated_at, item1.sla_escalated_at)
        self.assertEqual(item2.cycles_carried, 1)
        # No fresh escalation for the carried, already-escalated hold.
        self.assertEqual(recon.escalate_aged_holds(
            as_of=timezone.now() + timedelta(days=20)), 0)


# ---------------------------------------------------------------------------
# recon_config resolver
# ---------------------------------------------------------------------------

class ReconConfigTests(TestCase):
    def test_defaults_when_unset(self):
        self.assertEqual(recon_config.premium_tolerance(JUL), Decimal('0'))
        self.assertEqual(recon_config.hold_sla_days(JUL), 7)

    def test_append_resolves_and_respects_effective_month(self):
        recon_config.append_config(models.ReconConfigKey.PREMIUM_TOLERANCE,
                                   Decimal('5.00'), JUL)
        self.assertEqual(recon_config.premium_tolerance(JUL), Decimal('5.00'))
        # Before the effective month the default still applies.
        self.assertEqual(recon_config.premium_tolerance(JUN), Decimal('0'))

    def test_latest_effective_supersedes(self):
        recon_config.append_config(models.ReconConfigKey.PREMIUM_TOLERANCE,
                                   Decimal('5.00'), JUN)
        recon_config.append_config(models.ReconConfigKey.PREMIUM_TOLERANCE,
                                   Decimal('8.00'), JUL)
        self.assertEqual(recon_config.premium_tolerance(JUL), Decimal('8.00'))
        self.assertEqual(recon_config.premium_tolerance(JUN), Decimal('5.00'))

    def test_hold_sla_days_is_int(self):
        recon_config.append_config(models.ReconConfigKey.HOLD_SLA_DAYS,
                                   Decimal('14'), JUL)
        value = recon_config.hold_sla_days(JUL)
        self.assertEqual(value, 14)
        self.assertIsInstance(value, int)

    def test_append_is_audited(self):
        recon_config.append_config(models.ReconConfigKey.PREMIUM_TOLERANCE,
                                   Decimal('5.00'), JUL)
        self.assertTrue(models.AuditLog.objects.filter(
            action='recon_config_created', entity_type='ReconConfig').exists())

    def test_negative_value_rejected(self):
        with self.assertRaises(ValueError):
            recon_config.append_config(models.ReconConfigKey.PREMIUM_TOLERANCE,
                                       Decimal('-1'), JUL)

    def test_unknown_key_rejected(self):
        with self.assertRaises(ValueError):
            recon_config.append_config('BOGUS_KEY', Decimal('1'), JUL)


# ---------------------------------------------------------------------------
# RECON-MIS-MAP - per-insurer mapping resolution incl. the pinned-insurer
# default for single-insurer statements
# ---------------------------------------------------------------------------

def _build_single_insurer_xlsx(headers, rows, sheet_name='', decoy_sheet=None,
                               sheet_title=''):
    """A synthetic insurer MIS with NO per-row insurer column (the real single-
    insurer statement). `headers` = (policy_no_label, premium_label,
    incoming_label). `decoy_sheet`, if given, is a wrong first sheet the mapping
    must skip via sheet_name. `sheet_title` names the data sheet when the
    mapping does NOT pin one (the Go Digit case: the real sheet is named by a
    broker code, so the mapping reads the first sheet whatever its title)."""
    wb = openpyxl.Workbook()
    ws = wb.active
    if decoy_sheet:
        ws.title = decoy_sheet
        ws.append(['(bill-level rollup - not per policy)'])
        data_ws = wb.create_sheet(sheet_name or 'Data')
    else:
        ws.title = sheet_name or sheet_title or 'Sheet1'
        data_ws = ws
    data_ws.append(list(headers))
    for r in rows:
        data_ws.append(list(r))
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


def _build_single_insurer_text(headers, rows, delimiter):
    """The same synthetic statement as delimited TEXT bytes - the real HDFC
    (tab-separated-despite-.xls) and ICICI (CSV) on-disk shapes (DR-1c)."""
    lines = [delimiter.join(headers)]
    lines += [delimiter.join(str(c) for c in r) for r in rows]
    return io.BytesIO(('\n'.join(lines) + '\n').encode('utf-8'))


# Each real schema's headers (docs/INSURER_MIS_FORMATS.md section 2), matching
# the seed_mis_mappings column_map, in each file's TRUE on-disk container
# (fmt; section 3.3, byte-probed s40): HDFC ships tab-separated text under a
# .xls name, ICICI ships CSV, Go Digit's only sheet is named by a broker code
# (sheet_title stands in with a fake PAN-shaped name). Care has a decoy
# Summary sheet to prove sheet selection.
INSURER_SPECS = [
    dict(code='CARE', insurer='Care Health Insurance Ltd',
         mapping='Care Health - PolicyWise',
         headers=('Policy No', 'Premium', 'Commission'),
         sheet='PolicyWise', decoy='Summary', fmt='xlsx'),
    dict(code='HDFC', insurer='HDFC ERGO General Insurance Company Limited',
         mapping='HDFC Ergo - Commission statement',
         headers=('Policy_Num', 'Premium_For_Commission', 'TOTAL_COMM'),
         sheet='', decoy=None, fmt='tsv'),
    dict(code='ICICI', insurer='ICICI Lombard General Insurance Company Limited',
         mapping='ICICI Lombard - Cycle statement',
         headers=('POLICY_NUMBER', 'PREMIUM_FOR_PAYOUTS', 'ACTUAL_COMMISSION'),
         sheet='', decoy=None, fmt='csv'),
    dict(code='DIGIT', insurer='Go Digit General Insurance Limited',
         mapping='Go Digit - Payout statement',
         headers=('policy_number', 'net_premium', 'IRDA_AMT'),
         sheet='', decoy=None, fmt='xlsx', sheet_title='FAKEP1234X'),
    # TATA AIG (s37): one schema, two data sheets -> two mappings. The Health
    # spec puts 'Non Health' FIRST (as in the real workbook) to prove the
    # mapping selects its own sheet, never the first one.
    dict(code='TATA-NH', insurer='Tata AIG General Insurance Company Limited',
         mapping='TATA AIG - Non Health',
         headers=('Policy_No', 'Total_Premium', 'Total_commission'),
         sheet='Non Health', decoy=None, fmt='xlsx'),
    dict(code='TATA-H', insurer='Tata AIG General Insurance Company Limited',
         mapping='TATA AIG - Health',
         headers=('Policy_No', 'Total_Premium', 'Total_commission'),
         sheet='Health', decoy='Non Health', fmt='xlsx'),
]


class PerInsurerMappingTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command('seed_reference_data')
        call_command('seed_mis_mappings')

    def _match_one(self, spec):
        insurer = models.Insurer.objects.get(canonical_name=spec['insurer'])
        mapping = models.MisColumnMapping.objects.get(name=spec['mapping'])
        partner = make_partner(name='P-%s' % spec['code'])
        policy_no = 'POL-%s' % spec['code']
        policy = make_policy(partner, insurer, policy_no=policy_no,
                             net_premium='10000.00')
        rec = make_calc_record(policy, net_payable='1960.00')
        # The MIS carries NO insurer column - only policy_no/premium/incoming.
        # Built in the insurer's TRUE on-disk container (fmt) so this test
        # exercises the byte-sniffed reader, not just the header mapping.
        data_rows = [(policy_no, '10000.00', '5000.00')]
        if spec['fmt'] == 'xlsx':
            fileobj = _build_single_insurer_xlsx(
                spec['headers'], data_rows,
                sheet_name=spec['sheet'], decoy_sheet=spec['decoy'],
                sheet_title=spec.get('sheet_title', ''))
        else:
            fileobj = _build_single_insurer_text(
                spec['headers'], data_rows,
                '\t' if spec['fmt'] == 'tsv' else ',')
        run = make_run()
        report = recon.reconcile_workbook(run, fileobj, [rec], mapping=mapping)
        return rec, report

    def test_each_real_schema_matches_via_its_mapping(self):
        for spec in INSURER_SPECS:
            with self.subTest(insurer=spec['code']):
                rec, report = self._match_one(spec)
                self.assertEqual(report['matched'], 1, spec['insurer'])
                item = rec.reconciliations.order_by('-id').first()
                self.assertEqual(item.match_result, models.MatchResult.MATCHED)
                # The insurer was defaulted from the mapping FK (no row column).
                self.assertEqual(item.insurer_premium, Decimal('10000.00'))

    def test_seeded_mappings_pin_the_right_insurer(self):
        for spec in INSURER_SPECS:
            mapping = models.MisColumnMapping.objects.get(name=spec['mapping'])
            self.assertEqual(mapping.insurer.canonical_name, spec['insurer'])
            # 'insurer' is NEVER mapped - it comes from the FK default.
            self.assertNotIn('insurer', mapping.column_map)


class HoldQueueSlaContractTests(APITestCase):
    """The /api/recon/holds/ SLA-aging contract the frontend aged badge reads."""

    def setUp(self):
        self.user = models.User.objects.create_user(
            username='ops', password='x', role=models.Role.OPERATIONS)
        self.client.force_authenticate(self.user)
        self.ins = make_insurer()
        self.partner = make_partner()
        policy = make_policy(self.partner, self.ins, policy_no='POL-Q')
        self.rec = make_calc_record(policy)
        _reconcile([self.rec], [])   # NOT_FOUND -> OPEN hold

    def test_fresh_hold_row_exposes_sla_fields_and_is_not_aged(self):
        row = self.client.get('/api/recon/holds/').data[0]
        for key in ('first_held_at', 'sla_escalated_at', 'age_days', 'sla_aged'):
            self.assertIn(key, row)
        self.assertFalse(row['sla_aged'])       # fresh: 0 days < 7-day SLA
        self.assertIsNone(row['sla_escalated_at'])

    def test_escalated_hold_row_is_flagged_aged(self):
        recon.escalate_aged_holds(as_of=timezone.now() + timedelta(days=10))
        row = self.client.get('/api/recon/holds/').data[0]
        self.assertTrue(row['sla_aged'])
        self.assertIsNotNone(row['sla_escalated_at'])


class DefaultInsurerResolutionTests(TestCase):
    def test_no_mapping_and_no_insurer_column_errors(self):
        # Without a mapping (generic path) a row with no insurer column cannot
        # resolve an insurer -> ERROR (never silently guessed).
        run = make_run()
        recon.stage_mis_run(run, [(2, dict(policy_no='X', insurer='',
                                           premium='1', incoming_commission='1'))])
        row = run.mis_rows.get()
        self.assertEqual(row.status, models.InsurerMisRowStatus.ERROR)

    def test_mapping_insurer_default_resolves_missing_column(self):
        ins = make_insurer('Solo Insurer Ltd')
        run = make_run()
        recon.stage_mis_run(
            run,
            [(2, dict(policy_no='X', insurer='', premium='1',
                      incoming_commission='1'))],
            default_insurer=ins)
        row = run.mis_rows.get()
        self.assertEqual(row.status, models.InsurerMisRowStatus.UNMATCHED)
        self.assertEqual(row.resolved_insurer_id, ins.id)
        self.assertEqual(row.insurer_raw, ins.canonical_name)


class SeederNeverClobbersTests(TestCase):
    """SEEDCLOBBER-1 (refuter s107): re-running `seed_mis_mappings` used to
    pass instance=existing into save_mapping UNCONDITIONALLY - an operator's
    audited edit to any of its six named rows was silently reset to the
    seed. The seeder now refuses a row that differs and no-ops a row that
    matches; only a MISSING row is ever written."""

    def setUp(self):
        call_command('seed_reference_data')
        call_command('seed_mis_mappings')

    def test_an_operator_edit_survives_a_reseed(self):
        row = models.MisColumnMapping.objects.get(
            name='Care Health - PolicyWise')
        edited = dict(row.column_map)
        edited['premium'] = 'Operator Adjusted Premium'
        recon.save_mapping(None, {'column_map': edited}, instance=row)
        before_changed = models.AuditLog.objects.filter(
            action='mis_mapping_changed').count()

        call_command('seed_mis_mappings')

        row.refresh_from_db()
        self.assertEqual(row.column_map['premium'],
                         'Operator Adjusted Premium',
                         'the seeder clobbered an operator edit')
        self.assertEqual(models.AuditLog.objects.filter(
            action='mis_mapping_changed').count(), before_changed,
            'the seeder wrote a change-audit row over an operator edit')

    def test_an_unedited_reseed_is_a_pure_no_op(self):
        before = models.AuditLog.objects.filter(
            action__startswith='mis_mapping').count()
        call_command('seed_mis_mappings')
        self.assertEqual(models.AuditLog.objects.filter(
            action__startswith='mis_mapping').count(), before)

    def test_a_missing_row_is_still_created(self):
        models.MisColumnMapping.objects.get(
            name='Care Health - PolicyWise').delete()
        call_command('seed_mis_mappings')
        self.assertTrue(models.MisColumnMapping.objects.filter(
            name='Care Health - PolicyWise').exists())
