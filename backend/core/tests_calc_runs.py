"""s64 RUN-SITE S-4: the production calc-run site (the DR-2 requirement).

THE POINT OF THIS SUITE is the CLOBBER MATRIX. engine.record_commission is a
bare update_or_create that rewrites status + every money field, so a naive
sweep would silently destroy an approval sign-off, resurrect a rejected
record, overwrite an audited money override, or move money under a footed
payout batch. Every one of those states is built here and asserted
BYTE-IDENTICAL after a run.

Also covers: the write-time (locked) re-check, cycle scoping, the run audit
row, the role gate, the derived permission-matrix row, the command's
engine-free dry-run, and the import-surface rule (calc_runs may take
record_commission from engine and nothing else - seam (a)).

All fixtures SYNTHETIC.
"""
import ast
import inspect
from datetime import date
from decimal import Decimal
from io import StringIO

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from rest_framework.test import APITestCase

from core import calc_runs, models, users
from core.tests_recon import (make_calc_record, make_hold_record,
                              make_partner, make_policy)

JUL = date(2026, 7, 1)


def make_batch(cycle=JUL, status=None):
    return models.IngestionBatch.objects.create(
        cycle_month=cycle, source=models.PolicySource.UPLOAD,
        status=status or models.IngestionBatchStatus.CONSOLIDATED)


def make_insurer(name='Acme General Insurance Company Ltd'):
    return models.Insurer.objects.create(canonical_name=name)


class CalcRunGuardTests(TestCase):
    """Every protected state is skipped with a counted reason and left
    BYTE-IDENTICAL - the clobber matrix."""

    def setUp(self):
        self.partner = make_partner('Run Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        self.seq = 0

    def _policy(self, **kwargs):
        self.seq += 1
        return make_policy(self.partner, self.insurer,
                           policy_no='RUN-%03d' % self.seq,
                           batch=self.batch, **kwargs)

    def _snapshot(self, record):
        record.refresh_from_db()
        return {f: getattr(record, f) for f in (
            'status', 'current_step', 'payout_batch_id', 'rate_used',
            'gross_referral', 'gst_amount', 'final_referral', 'tds_pct',
            'tds_amount', 'net_payable', 'hold_reason')}

    def _assert_untouched(self, record, before, label):
        self.assertEqual(self._snapshot(record), before,
                         '%s record must be left byte-identical' % label)

    def test_approved_record_is_never_touched(self):
        record = make_calc_record(self._policy(),
                                  status=models.CommissionStatus.APPROVED)
        before = self._snapshot(record)
        summary = calc_runs.run_cycle(JUL)
        self._assert_untouched(record, before, 'APPROVED')
        self.assertEqual(summary.skipped[calc_runs.SKIP_APPROVED], 1)

    def test_rejected_record_is_never_resurrected(self):
        record = make_calc_record(self._policy(),
                                  status=models.CommissionStatus.REJECTED)
        before = self._snapshot(record)
        calc_runs.run_cycle(JUL)
        self._assert_untouched(record, before, 'REJECTED')

    def test_in_chain_record_keeps_its_money_override(self):
        record = make_calc_record(self._policy(), net_payable='4321.00')
        record.current_step = models.APPROVAL_CHAIN[0]
        record.save(update_fields=['current_step'])
        before = self._snapshot(record)
        summary = calc_runs.run_cycle(JUL)
        self._assert_untouched(record, before, 'in-chain')
        self.assertEqual(summary.skipped[calc_runs.SKIP_IN_CHAIN], 1)

    def test_batched_record_is_never_touched(self):
        record = make_calc_record(self._policy())
        batch = models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner, run_no=1,
            status=models.PayoutBatchStatus.GENERATED,
            total_gross_referral=Decimal('100.00'),
            total_gst=Decimal('18.00'), total_tds=Decimal('2.00'),
            total_net_payable=Decimal('116.00'))
        record.payout_batch = batch
        record.save(update_fields=['payout_batch'])
        before = self._snapshot(record)
        summary = calc_runs.run_cycle(JUL)
        self._assert_untouched(record, before, 'batched')
        self.assertEqual(summary.skipped[calc_runs.SKIP_BATCHED], 1)

    def _recon_item(self, record, match_result, released=False):
        run = models.ReconciliationRun.objects.create(
            cycle_month=JUL, original_filename='synthetic.xlsx',
            status=models.ReconciliationRunStatus.RECONCILED)
        item = models.ReconciliationItem.objects.create(
            run=run, commission_record=record, cycle_month=JUL,
            match_result=match_result,
            outgoing_commission=record.net_payable,
            payout_hold=(match_result != models.MatchResult.MATCHED))
        if released:
            item.released_at = run.created_at
            item.save(update_fields=['released_at'])
        return item

    def test_matched_reconciliation_protects_the_record(self):
        record = make_calc_record(self._policy())
        self._recon_item(record, models.MatchResult.MATCHED)
        before = self._snapshot(record)
        summary = calc_runs.run_cycle(JUL)
        self._assert_untouched(record, before, 'matched-reconciled')
        self.assertEqual(summary.skipped[calc_runs.SKIP_RECON_VERIFIED], 1)

    def test_released_hold_protects_the_record(self):
        record = make_calc_record(self._policy())
        self._recon_item(record, models.MatchResult.MISMATCH, released=True)
        before = self._snapshot(record)
        summary = calc_runs.run_cycle(JUL)
        self._assert_untouched(record, before, 'released-hold')
        self.assertEqual(summary.skipped[calc_runs.SKIP_RECON_VERIFIED], 1)

    def test_unmatched_reconciliation_recomputes_and_counts_stale(self):
        # A MISMATCH / NOT_FOUND item is NOT human-verified evidence: the
        # record must stay fixable (mapping -> recompute -> re-reconcile),
        # with the superseded items surfaced LOUDLY.
        record = make_calc_record(self._policy())
        self._recon_item(record, models.MatchResult.NOT_FOUND)
        summary = calc_runs.run_cycle(JUL)
        self.assertEqual(summary.recon_stale, 1)
        self.assertNotIn(calc_runs.SKIP_RECON_VERIFIED, summary.skipped)
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD,
                         'no grid is loaded in this fixture, so the engine '
                         'HOLDs - the point is it RAN')

    def test_safe_states_are_recomputed(self):
        fresh = self._policy()                       # no record yet
        calculated = make_calc_record(self._policy())
        held = make_hold_record(self._policy())
        summary = calc_runs.run_cycle(JUL)
        self.assertEqual(summary.scope, 3)
        self.assertEqual(summary.computed, 3)
        self.assertEqual(summary.skipped_total, 0)
        self.assertTrue(
            models.CommissionRecord.objects.filter(policy=fresh).exists())
        self.assertEqual(summary.created, 1)
        calculated.refresh_from_db()
        held.refresh_from_db()
        self.assertEqual(summary.to_hold, 1,
                         'the CALCULATED fixture holds once recomputed '
                         '(no grid loaded)')
        self.assertEqual(summary.unchanged, 1, 'the HOLD stays a HOLD')

    def test_policies_outside_the_cycle_are_out_of_scope(self):
        other = make_batch(cycle=date(2026, 6, 1))
        self.seq += 1
        outside = make_policy(self.partner, self.insurer,
                              policy_no='OUT-1', batch=other)
        loose = make_policy(self.partner, self.insurer, policy_no='LOOSE-1')
        summary = calc_runs.run_cycle(JUL)
        self.assertEqual(summary.scope, 0)
        self.assertFalse(models.CommissionRecord.objects.filter(
            policy__in=[outside, loose]).exists(),
            'another cycle and a batch-less fixture policy are never run')

    def test_write_time_recheck_beats_a_scan_time_race(self):
        # Simulate the race the locked re-check exists for: the record is
        # SAFE at scan time and enters the approval chain before the write.
        record = make_calc_record(self._policy())
        # The premise of the race: the record is OUTSIDE the chain when the
        # scan sees it. s107 follow-on 48 (AUD-A2-005 site 1) - this used to
        # be `before = None`, never reassigned.
        before = record.current_step
        self.assertFalse(before,
                         'the fixture must start outside the approval chain '
                         'or there is no race for the locked re-check to win')

        original = calc_runs.classify
        state = {'calls': 0}

        def racing_classify(policy):
            state['calls'] += 1
            if state['calls'] == 2:
                # Second call = the locked re-check: by now a human has
                # submitted the record.
                models.CommissionRecord.objects.filter(pk=record.pk).update(
                    current_step=models.APPROVAL_CHAIN[0])
                policy.commission_record.refresh_from_db()
            return original(policy)

        calc_runs.classify = racing_classify
        try:
            summary = calc_runs.run_cycle(JUL)
        finally:
            calc_runs.classify = original

        record.refresh_from_db()
        self.assertEqual(record.current_step, models.APPROVAL_CHAIN[0])
        self.assertEqual(summary.skipped.get(calc_runs.SKIP_IN_CHAIN), 1,
                         'the locked re-check must catch the state that '
                         'landed after the scan')
        self.assertEqual(summary.computed, 0)
        # The state genuinely MOVED under the run. `assertIsNone(before)`
        # stood here against a variable nothing ever reassigned, so it could
        # not fail whatever the code did.
        self.assertNotEqual(
            record.current_step, before,
            'the record must have entered the chain between the scan and '
            'the locked re-check, or this test proves nothing')

    def test_first_of_month_enforced(self):
        with self.assertRaises(ValueError):
            calc_runs.run_cycle(date(2026, 7, 15))

    def test_preview_never_calls_the_engine(self):
        make_calc_record(self._policy())
        self._policy()
        from core import engine
        original = engine.record_commission
        engine.record_commission = lambda *a, **k: (_ for _ in ()).throw(
            AssertionError('preview must not compute'))
        try:
            summary, would_run = calc_runs.preview(JUL)
        finally:
            engine.record_commission = original
        self.assertEqual(summary.scope, 2)
        self.assertEqual(len(would_run), 2)


class CalcRunAuditTests(TestCase):
    """The DR-2 requirement: a run records ONE audit row describing it."""

    def setUp(self):
        self.partner = make_partner('Audit Run Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()

    def test_run_writes_one_audit_row_with_counts(self):
        actor = models.User.objects.create_user('runner', password='x')
        make_calc_record(make_policy(self.partner, self.insurer,
                                     policy_no='AUD-1', batch=self.batch),
                         status=models.CommissionStatus.APPROVED)
        make_policy(self.partner, self.insurer, policy_no='AUD-2',
                    batch=self.batch)
        summary = calc_runs.run_cycle(JUL, actor=actor, note='ref Z')
        row = models.AuditLog.objects.get(
            action=calc_runs.CALC_RUN_AUDIT_ACTION)
        self.assertEqual(row.actor, actor)
        self.assertEqual(row.entity_type, 'CommissionCycle')
        self.assertEqual(row.entity_id, '2026-07')
        self.assertIn('status_counts', row.before_values)
        after = row.after_values
        self.assertEqual(after['cycle'], '2026-07')
        self.assertEqual(after['scope'], 2)
        self.assertEqual(after['note'], 'ref Z')
        self.assertEqual(after['skipped'][calc_runs.SKIP_APPROVED], 1)
        self.assertEqual(after['computed'], summary.computed)

    def test_system_run_records_a_null_actor(self):
        make_policy(self.partner, self.insurer, policy_no='AUD-3',
                    batch=self.batch)
        calc_runs.run_cycle(JUL)
        row = models.AuditLog.objects.get(
            action=calc_runs.CALC_RUN_AUDIT_ACTION)
        self.assertIsNone(row.actor)


class CalcRunApiTests(APITestCase):

    def setUp(self):
        self.partner = make_partner('API Run Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        make_policy(self.partner, self.insurer, policy_no='API-1',
                    batch=self.batch)
        for username, role in (('fin', models.Role.FINANCE),
                               ('view', models.Role.VIEWER)):
            models.User.objects.create_user(username, password='x',
                                            role=role)

    def test_anonymous_is_refused_and_writes_nothing(self):
        resp = self.client.post('/api/payouts/run/?cycle=2026-07')
        self.assertIn(resp.status_code, (401, 403))
        self.assertEqual(models.CommissionRecord.objects.count(), 0)

    def test_viewer_is_403_and_writes_nothing(self):
        self.client.login(username='view', password='x')
        resp = self.client.post('/api/payouts/run/?cycle=2026-07')
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.CommissionRecord.objects.count(), 0)
        self.assertFalse(models.AuditLog.objects.filter(
            action=calc_runs.CALC_RUN_AUDIT_ACTION).exists())

    def test_finance_runs_and_gets_the_summary(self):
        self.client.login(username='fin', password='x')
        resp = self.client.post('/api/payouts/run/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['cycle'], '2026-07')
        self.assertEqual(body['scope'], 1)
        self.assertEqual(body['computed'], 1)
        self.assertIn('skipped', body)
        self.assertEqual(models.AuditLog.objects.filter(
            action=calc_runs.CALC_RUN_AUDIT_ACTION).count(), 1)

    def test_missing_cycle_is_a_loud_400(self):
        self.client.login(username='fin', password='x')
        resp = self.client.post('/api/payouts/run/')
        self.assertEqual(resp.status_code, 400)

    def test_note_rides_the_body_onto_the_audit_row(self):
        self.client.login(username='fin', password='x')
        resp = self.client.post('/api/payouts/run/?cycle=2026-07',
                                {'note': 'ref via API'}, format='json')
        self.assertEqual(resp.status_code, 200)
        row = models.AuditLog.objects.get(
            action=calc_runs.CALC_RUN_AUDIT_ACTION)
        self.assertEqual(row.after_values['note'], 'ref via API')

    def test_non_object_body_is_a_loud_400_not_a_500(self):
        # A bare JSON string body (the shape a double-stringify produces -
        # found first-hand in the s64 browser check) must never 500.
        self.client.login(username='fin', password='x')
        resp = self.client.post('/api/payouts/run/?cycle=2026-07',
                                '"just a string"',
                                content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        self.assertFalse(models.AuditLog.objects.filter(
            action=calc_runs.CALC_RUN_AUDIT_ACTION).exists())

    def test_payout_list_sends_the_capability_flag(self):
        self.client.login(username='fin', password='x')
        self.assertTrue(
            self.client.get('/api/payouts/?cycle=2026-07').json()
            ['can_run_calc'])
        self.client.logout()
        self.client.login(username='view', password='x')
        self.assertFalse(
            self.client.get('/api/payouts/?cycle=2026-07').json()
            ['can_run_calc'])

    def test_permission_matrix_has_the_calc_run_row(self):
        matrix = users.permission_matrix()
        rows = [c for g in matrix['groups'] for c in g['capabilities']
                if c['key'] == 'calc_run']
        self.assertEqual(len(rows), 1)
        allow = rows[0]['allow']
        for role in models.Role.values:
            self.assertEqual(allow[role], role in calc_runs.CALC_RUN_ROLES)


class CalcRunCommandTests(TestCase):

    def setUp(self):
        self.partner = make_partner('Cmd Run Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        make_policy(self.partner, self.insurer, policy_no='CMD-1',
                    batch=self.batch)

    def test_dry_run_is_default_and_computes_nothing(self):
        out = StringIO()
        call_command('run_calc_cycle', cycle='2026-07-01', stdout=out)
        text = out.getvalue()
        self.assertIn('DRY-RUN', text)
        self.assertIn('engine was NOT called', text)
        self.assertEqual(models.CommissionRecord.objects.count(), 0)
        self.assertFalse(models.AuditLog.objects.filter(
            action=calc_runs.CALC_RUN_AUDIT_ACTION).exists())

    def test_apply_computes_and_audits(self):
        out = StringIO()
        call_command('run_calc_cycle', cycle='2026-07-01', apply=True,
                     stdout=out)
        self.assertIn('APPLIED', out.getvalue())
        self.assertEqual(models.CommissionRecord.objects.count(), 1)
        self.assertEqual(models.AuditLog.objects.filter(
            action=calc_runs.CALC_RUN_AUDIT_ACTION).count(), 1)

    def test_non_first_of_month_refused(self):
        with self.assertRaisesMessage(CommandError, 'FIRST day'):
            call_command('run_calc_cycle', cycle='2026-07-15',
                         stdout=StringIO())

    def test_unknown_actor_refused(self):
        with self.assertRaisesMessage(CommandError, 'no such user'):
            call_command('run_calc_cycle', cycle='2026-07-01', apply=True,
                         actor='ghost', stdout=StringIO())


class CalcRunImportSurfaceTests(TestCase):
    """Seam (a): calc_runs may take EXACTLY three names from engine and
    nothing else. record_commission (the cycle run) since s64; resolve_config
    and compute_from_gross since ADJ-1 (s109 follow-on 4), because an
    adjustment's GST / TDS / net must be the blessed back-half on the gross
    finance enters, derived at the production run site rather than copied
    into a second module (calc_runs.adjustment_figures is the only caller).
    RECALIBRATED from record_commission-only on that day; widening it again
    is a seam-(a) decision, not a convenience."""

    SURFACE = {'record_commission', 'resolve_config', 'compute_from_gross'}

    def test_engine_import_surface_is_exactly_the_three_names(self):
        """Refuter s109 follow-on 4: the first version went RED only for the
        honest spellings (engine.X / from core.engine import X) and stayed
        GREEN for an aliased binding, importlib, or getattr(engine, ...).
        Now every binding of the engine module is collected and every
        dynamic access is refused."""
        source = inspect.getsource(calc_runs)
        tree = ast.parse(source)
        bindings = set()
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if 'engine' in node.module.split('.'):
                    names = set(a.name for a in node.names)
                    self.assertTrue(names <= self.SURFACE, sorted(names))
                    self.assertTrue(all(a.asname is None for a in node.names),
                                    'an engine name may not be aliased')
                for a in node.names:
                    if a.name == 'engine':
                        bindings.add(a.asname or 'engine')
            elif isinstance(node, ast.Import):
                for a in node.names:
                    self.assertNotIn(a.name.split('.')[0], ('importlib',),
                                     'importlib defeats the surface pin')
                    if a.name.split('.')[-1] == 'engine':
                        bindings.add(a.asname or a.name.split('.')[0])
            elif isinstance(node, ast.Call):
                fn = node.func
                if isinstance(fn, ast.Name) and fn.id in ('getattr', '__import__',
                                                          'eval', 'exec'):
                    args = [x.id for x in node.args if isinstance(x, ast.Name)]
                    self.assertFalse(
                        set(args) & (bindings | {'engine'}),
                        'dynamic access to the engine defeats the surface pin')
        used = {n.attr for n in ast.walk(tree)
                if isinstance(n, ast.Attribute)
                and isinstance(n.value, ast.Name)
                and n.value.id in (bindings | {'engine'})}
        self.assertEqual(used, self.SURFACE,
                         'calc_runs touches engine.%s - the pinned surface is '
                         'exactly %s (seam (a))'
                         % (sorted(used), sorted(self.SURFACE)))


class RunSummaryShapeTests(TestCase):
    """s102 review: nothing pinned the as_dict key set - a guard that adds a
    dataclass counter and forgets the as_dict line passes every test."""

    def test_as_dict_carries_every_counter_field(self):
        import dataclasses
        summary = calc_runs.RunSummary(cycle='2026-07-01')
        keys = set(summary.as_dict())
        for f in dataclasses.fields(calc_runs.RunSummary):
            self.assertIn(f.name, keys, f.name)
        for guard_key in ('zero_held', 'zero_premium_held',
                          'twin_premium_held', 'remark_held',
                          'multi_year_held', 'cancelled_held',
                          'pa_row_held'):
            self.assertIn(guard_key, keys)
            self.assertIn(guard_key + '_ids', keys)
