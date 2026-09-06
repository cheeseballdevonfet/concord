"""GAP-S5a R1 (D-61): cancellations and recoveries - the data home, the two
rules (D-46 next month; the paid figures, never re-priced), the run-site
hold, the report, the dashboard tile, the API gates. All fixtures SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase, TestCase
from rest_framework.test import APIClient

from core import (calc_runs, cancellation_guard, models, recoveries,
                  reports, users)
from core.tests_payout_holds import RenewalOnlyPartnerBase, _seed_config
from core.tests_recon import make_calc_record, make_partner, make_policy

JUL = date(2026, 7, 1)
ACME = 'Acme Health Insurance Company Ltd'


def make_insurer(name=ACME):
    return models.Insurer.objects.create(canonical_name=name)


def make_batch(cycle=JUL):
    return models.IngestionBatch.objects.create(
        cycle_month=cycle, source=models.PolicySource.UPLOAD,
        status=models.IngestionBatchStatus.CONSOLIDATED)


def make_user(username, role):
    return models.User.objects.create_user(username=username,
                                           password='x', role=role)


def paid_batch(partner, cycle=JUL, status=models.PayoutBatchStatus.GENERATED):
    return models.PayoutBatch.objects.create(
        month=cycle, partner=partner, status=status,
        total_gross_referral=Decimal('1000.00'), total_gst=Decimal('180.00'),
        total_tds=Decimal('20.00'), total_net_payable=Decimal('1160.00'))


class RecoveryCycleTests(SimpleTestCase):
    def test_the_month_after_including_year_end(self):
        self.assertEqual(recoveries.recovery_cycle_for(date(2026, 7, 14)),
                         date(2026, 8, 1))
        self.assertEqual(recoveries.recovery_cycle_for(date(2026, 8, 31)),
                         date(2026, 9, 1))
        self.assertEqual(recoveries.recovery_cycle_for(date(2026, 12, 3)),
                         date(2027, 1, 1))
        self.assertEqual(recoveries.recovery_cycle_for(date(2026, 1, 1)),
                         date(2026, 2, 1))

    def test_roles_are_imported_not_restated(self):
        from core import ingestion, ledger
        self.assertIs(recoveries.RECOVERY_RECORD_ROLES, ingestion.CLOSURE_ROLES)
        self.assertIs(recoveries.RECOVERY_SETTLE_ROLES, ledger.LEDGER_EDIT_ROLES)
        self.assertEqual(recoveries.RECOVERY_AUDIT_ACTIONS,
                         ('CANCELLATION_RECORDED', 'RECOVERY_SETTLED_DIRECT',
                          'RECOVERY_WRITTEN_OFF',
                          # R2: generate_batch's two writes.
                          'RECOVERY_APPLIED', 'RECOVERY_UNAPPLIED'))


class RecordCancellationTests(TestCase):
    def setUp(self):
        self.partner = make_partner('Recovery Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        self.ops = make_user('ops1', models.Role.OPERATIONS)
        self.n = 0

    def _policy(self, **kw):
        self.n += 1
        return make_policy(self.partner, self.insurer,
                           policy_no='REC-%d' % self.n, batch=self.batch, **kw)

    def _record(self, policy, status=models.CommissionStatus.CALCULATED):
        return make_calc_record(policy, net_payable='1160.00',
                                gross_referral='1000.00', status=status)

    def test_unpaid_record_is_held_and_nothing_is_recovered(self):
        policy = self._policy()
        record = self._record(policy)
        out = recoveries.record_cancellation(
            policy.pk, cancelled_on='2026-07-20',
            source=models.CancellationSource.INSURER_STATEMENT,
            reference='CANC/778', actor=self.ops)
        self.assertEqual(out['status'], models.RecoveryStatus.NOTHING_PAID)
        self.assertIsNone(out['net_payable'])
        self.assertFalse(out['paid_at_recording'])
        self.assertEqual(out['recovery_cycle'], '2026-08-01')
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertTrue(record.hold_reason.startswith(
            cancellation_guard.HOLD_PREFIX))
        self.assertIn('2026-07-20', record.hold_reason)
        self.assertIn('Insurer statement', record.hold_reason)
        self.assertIn('CANC/778', record.hold_reason)
        self.assertIsNone(record.net_payable)
        self.assertIsNone(record.rate_used)
        audit = models.AuditLog.objects.get(action='CANCELLATION_RECORDED')
        self.assertEqual(audit.actor, self.ops)
        self.assertEqual(audit.after_values['recovery_status'], 'NOTHING_PAID')
        self.assertIn('held', audit.after_values['outcome'])

    def test_paid_record_opens_a_recovery_of_the_paid_figures(self):
        policy = self._policy()
        record = self._record(policy, status=models.CommissionStatus.APPROVED)
        record.payout_batch = paid_batch(self.partner)
        record.save(update_fields=['payout_batch'])
        out = recoveries.record_cancellation(
            policy.pk, cancelled_on='2026-07-20',
            source=models.CancellationSource.CLOSURE_SHEET,
            note='cancelled by the customer within free-look',
            insurer_recovered_amount='850.00', actor=self.ops)
        self.assertEqual(out['status'], models.RecoveryStatus.OPEN)
        self.assertTrue(out['paid_at_recording'])
        # Copied as stored - never re-priced, never pro-rated.
        self.assertEqual(out['net_payable'], '1160.00')
        self.assertEqual(out['gross_referral'], '1000.00')
        self.assertEqual(out['insurer_recovered_amount'], '850.00')
        # The paid record itself is UNTOUCHED: the money left, the figures
        # are the evidence.
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.APPROVED)
        self.assertEqual(record.net_payable, Decimal('1160.00'))

    def test_a_draft_batch_is_not_paid(self):
        policy = self._policy()
        record = self._record(policy)
        record.payout_batch = paid_batch(
            self.partner, status=models.PayoutBatchStatus.DRAFT)
        record.save(update_fields=['payout_batch'])
        self.assertFalse(recoveries.is_paid(record))

    def test_second_cancellation_is_refused(self):
        policy = self._policy()
        self._record(policy)
        recoveries.record_cancellation(policy.pk, cancelled_on='2026-07-20',
                                       source='PARTNER', note='first')
        with self.assertRaises(ValueError) as ctx:
            recoveries.record_cancellation(
                policy.pk, cancelled_on='2026-07-21', source='PARTNER',
                note='second')
        self.assertIn('already carries a cancellation', str(ctx.exception))
        self.assertEqual(models.PolicyCancellation.objects.count(), 1)

    def test_refusals_are_loud_and_write_nothing(self):
        policy = self._policy()
        self._record(policy)
        cases = (
            dict(cancelled_on='2099-01-01', source='PARTNER', note='x'),
            dict(cancelled_on='not-a-date', source='PARTNER', note='x'),
            dict(cancelled_on='2026-07-20', source='TELEPATHY', note='x'),
            dict(cancelled_on='2026-07-20', source='PARTNER'),
            dict(cancelled_on='2026-07-20', source='PARTNER', note='x',
                 insurer_recovered_amount='-1'),
            dict(cancelled_on='2026-07-20', source='PARTNER', note='x',
                 insurer_recovered_amount='NaN'),
            dict(cancelled_on='2026-07-20', source='PARTNER', note='x',
                 insurer_recovered_amount='1.005'),
        )
        for kw in cases:
            with self.subTest(kw=kw):
                with self.assertRaises(ValueError):
                    recoveries.record_cancellation(policy.pk, **kw)
        self.assertEqual(models.PolicyCancellation.objects.count(), 0)
        self.assertEqual(models.Recovery.objects.count(), 0)
        self.assertEqual(models.AuditLog.objects.filter(
            action='CANCELLATION_RECORDED').count(), 0)

    def test_unknown_policy_is_keyerror(self):
        with self.assertRaises(KeyError):
            recoveries.record_cancellation(999999, cancelled_on='2026-07-20',
                                           source='PARTNER', note='x')

    def test_a_policy_with_no_record_yet_still_records_the_fact(self):
        policy = self._policy()
        out = recoveries.record_cancellation(
            policy.pk, cancelled_on='2026-07-20', source='OTHER',
            note='cancelled before any calc run')
        self.assertEqual(out['status'], models.RecoveryStatus.NOTHING_PAID)
        self.assertEqual(out['record_status_at_recording'], '')


class RunSiteCancelledHoldTests(TestCase):
    """calc_runs re-asserts the cancellation hold on every run, so a
    recompute can never quietly price a cancelled policy back in."""

    def setUp(self):
        from core.tests_engine import seed_d2_cell, seed_full_config
        seed_full_config()
        self.partner = make_partner('Cancel Run Partner',
                                    partner_type=models.PartnerType.TYPE_1,
                                    gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        slab, _ = models.PartnerSlab.objects.get_or_create(
            code='TYPE_1', defaults=dict(label='Slab TYPE_1'))
        self.partner.partner_slab = slab
        self.partner.save(update_fields=['partner_slab'])
        seed_d2_cell(models.ProductLine.HEALTH, 'TYPE_1', 'S', ACME, '12')
        self.insurer = make_insurer()
        self.batch = make_batch()

    def _policy(self, no):
        policy = make_policy(self.partner, self.insurer, policy_no=no,
                             net_premium='30000.00', batch=self.batch)
        policy.plan_type = 'Fresh'
        policy.segment = 'S'
        policy.save(update_fields=['plan_type', 'segment'])
        return policy

    def test_a_cancelled_policy_holds_on_every_run(self):
        cancelled = self._policy('CANC-RUN-1')
        ordinary = self._policy('CANC-RUN-2')
        recoveries.record_cancellation(cancelled.pk, cancelled_on='2026-07-10',
                                       source='PARTNER', note='cancelled')
        summary = calc_runs.run_cycle(JUL)
        rec = cancelled.commission_record
        rec.refresh_from_db()
        self.assertEqual(rec.status, models.CommissionStatus.HOLD)
        self.assertTrue(rec.hold_reason.startswith(
            calc_runs.CANCELLED_HOLD_PREFIX))
        self.assertIsNone(rec.net_payable)
        self.assertEqual(summary.cancelled_held, 1)
        self.assertEqual(summary.cancelled_held_ids, [rec.pk])
        self.assertEqual(summary.as_dict()['cancelled_held'], 1)
        other = ordinary.commission_record
        other.refresh_from_db()
        self.assertEqual(other.status, models.CommissionStatus.CALCULATED)
        # And again. The run RE-PRICES a held record (the engine knows
        # nothing of cancellations - it computes a figure), and the guard
        # takes it straight back to HOLD: that IS the re-assert, and it is
        # counted each run, exactly as the PA and multi-year guards count
        # theirs. The cancellation can never quietly price back in.
        summary2 = calc_runs.run_cycle(JUL)
        rec.refresh_from_db()
        self.assertEqual(rec.status, models.CommissionStatus.HOLD)
        self.assertTrue(rec.hold_reason.startswith(
            calc_runs.CANCELLED_HOLD_PREFIX))
        self.assertIsNone(rec.net_payable)
        self.assertEqual(summary2.cancelled_held, 1)

    def test_a_record_in_the_approval_chain_is_refused_at_approve_not_forced(self):
        """FM-12 / the approvals belt: a policy cancelled AFTER its record
        entered the chain. Recording does NOT force-hold it (that would
        strand current_step, which is why calc_runs skips in-chain records
        too); the belt refuses the APPROVE naming the cancellation, and
        SEND BACK returns it to the run, which holds it."""
        from core import approvals
        ops = make_user('ops_chain', models.Role.OPERATIONS)
        policy = self._policy('CANC-CHAIN-1')
        record = make_calc_record(policy)
        approvals.enqueue(record, actor=ops)
        record.refresh_from_db()
        step_before = record.current_step
        self.assertTrue(step_before)
        out = recoveries.record_cancellation(
            policy.pk, cancelled_on='2026-07-10', source='PARTNER',
            note='cancelled mid-chain', actor=ops)
        self.assertEqual(out['status'], models.RecoveryStatus.NOTHING_PAID)
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.current_step, step_before)
        audit = models.AuditLog.objects.get(action='CANCELLATION_RECORDED')
        self.assertIn('approval chain', audit.after_values['outcome'])
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(record, ops, models.ApprovalDecision.APPROVE)
        self.assertIn('cancelled on 2026-07-10', str(ctx.exception))
        self.assertIn('SEND BACK', str(ctx.exception))

    def test_a_paid_record_is_never_touched_by_the_guard(self):
        policy = self._policy('CANC-RUN-3')
        record = make_calc_record(policy, status=models.CommissionStatus.APPROVED)
        record.payout_batch = paid_batch(self.partner)
        record.save(update_fields=['payout_batch'])
        recoveries.record_cancellation(policy.pk, cancelled_on='2026-07-10',
                                       source='PARTNER', note='cancelled')
        self.assertIsNone(cancellation_guard.flag_for(record))


class SettleTests(TestCase):
    def setUp(self):
        self.partner = make_partner('Settle Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        self.fin = make_user('fin1', models.Role.FINANCE)
        policy = make_policy(self.partner, self.insurer, policy_no='SET-1',
                             batch=self.batch)
        record = make_calc_record(policy, net_payable='500.00',
                                  status=models.CommissionStatus.APPROVED)
        record.payout_batch = paid_batch(self.partner)
        record.save(update_fields=['payout_batch'])
        self.open_id = recoveries.record_cancellation(
            policy.pk, cancelled_on='2026-07-05', source='PARTNER',
            note='n')['id']
        unpaid = make_policy(self.partner, self.insurer, policy_no='SET-2',
                             batch=self.batch)
        make_calc_record(unpaid)
        self.nothing_id = recoveries.record_cancellation(
            unpaid.pk, cancelled_on='2026-07-05', source='PARTNER',
            note='n')['id']

    def test_settle_direct_needs_reference_and_date(self):
        with self.assertRaises(ValueError):
            recoveries.settle_direct(self.open_id, settled_on='2026-08-02',
                                     reference='', actor=self.fin)
        with self.assertRaises(ValueError):
            recoveries.settle_direct(self.open_id, settled_on='2099-01-01',
                                     reference='NEFT/1', actor=self.fin)
        out = recoveries.settle_direct(self.open_id, settled_on='2026-08-02',
                                       reference='NEFT/1', note='paid back',
                                       actor=self.fin)
        self.assertEqual(out['status'], models.RecoveryStatus.RECOVERED_DIRECT)
        self.assertEqual(out['settled_reference'], 'NEFT/1')
        self.assertEqual(out['net_payable'], '500.00')
        self.assertTrue(models.AuditLog.objects.filter(
            action='RECOVERY_SETTLED_DIRECT').exists())

    def test_write_off_needs_a_note(self):
        with self.assertRaises(ValueError):
            recoveries.write_off(self.open_id, note='', actor=self.fin)
        out = recoveries.write_off(self.open_id, note='below threshold',
                                   actor=self.fin)
        self.assertEqual(out['status'], models.RecoveryStatus.WRITTEN_OFF)
        self.assertTrue(models.AuditLog.objects.filter(
            action='RECOVERY_WRITTEN_OFF').exists())

    def test_only_an_open_recovery_can_be_settled(self):
        with self.assertRaises(ValueError) as ctx:
            recoveries.settle_direct(self.nothing_id, settled_on='2026-08-02',
                                     reference='X', actor=self.fin)
        self.assertIn('not OPEN', str(ctx.exception))
        recoveries.write_off(self.open_id, note='done', actor=self.fin)
        with self.assertRaises(ValueError):
            recoveries.write_off(self.open_id, note='again', actor=self.fin)

    def test_missing_recovery_is_keyerror(self):
        with self.assertRaises(KeyError):
            recoveries.write_off(999999, note='x')


class ReportAndDashboardTests(TestCase):
    def setUp(self):
        self.partner = make_partner('Report Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        p1 = make_policy(self.partner, self.insurer, policy_no='RPT-1',
                         batch=self.batch)
        r1 = make_calc_record(p1, net_payable='700.00',
                              status=models.CommissionStatus.APPROVED)
        r1.payout_batch = paid_batch(self.partner)
        r1.save(update_fields=['payout_batch'])
        recoveries.record_cancellation(p1.pk, cancelled_on='2026-07-09',
                                       source='INSURER_STATEMENT',
                                       reference='ST/9',
                                       insurer_recovered_amount='650.00')
        p2 = make_policy(self.partner, self.insurer, policy_no='RPT-2',
                         batch=self.batch)
        make_calc_record(p2)
        recoveries.record_cancellation(p2.pk, cancelled_on='2026-07-11',
                                       source='PARTNER', note='free look')
        # A cancellation in ANOTHER month nets in another cycle - not here.
        p3 = make_policy(self.partner, self.insurer, policy_no='RPT-3',
                         batch=self.batch)
        make_calc_record(p3)
        recoveries.record_cancellation(p3.pk, cancelled_on='2026-08-02',
                                       source='PARTNER', note='later')

    def test_the_report_is_no_longer_blocked_and_shows_both_legs(self):
        payload = reports.build_report(reports.RECOVERY, date(2026, 8, 1))
        self.assertIsNone(payload['blocked'])
        self.assertEqual(len(payload['rows']), 2)
        by_no = {r['cells']['policy_no']: r for r in payload['rows']}
        self.assertEqual(by_no['RPT-1']['cells']['paid_net'], '700.00')
        self.assertEqual(by_no['RPT-1']['cells']['insurer_recovered'], '650.00')
        self.assertEqual(by_no['RPT-1']['status'], 'OPEN')
        self.assertIsNone(by_no['RPT-2']['cells']['paid_net'])
        self.assertEqual(by_no['RPT-2']['status'], 'NOTHING_PAID')
        self.assertEqual(payload['totals']['paid_net'], '700.00')
        self.assertEqual(payload['totals']['insurer_recovered'], '650.00')
        self.assertIn('never re-priced', payload['note'])
        # R2 landed: the note states the netting rule and the D-35 flag,
        # not the old "separate, gated step" caveat.
        self.assertIn('DUE FOR DIRECT RECOVERY', payload['note'])
        self.assertIn('oldest first, whole only if it fits', payload['note'])
        self.assertIn('paid_net', {c['key'] for c in payload['columns']})
        self.assertIn('carried', {c['key'] for c in payload['columns']})
        self.assertEqual(by_no['RPT-1']['cells']['carried'], 0)

    def test_an_empty_cycle_is_an_empty_table_not_blocked(self):
        payload = reports.build_report(reports.RECOVERY, date(2026, 5, 1))
        self.assertIsNone(payload['blocked'])
        self.assertEqual(payload['rows'], [])
        self.assertIsNone(payload['totals']['paid_net'])

    def test_a_written_off_recovery_leaves_the_owed_total(self):
        open_id = models.Recovery.objects.get(
            status=models.RecoveryStatus.OPEN).pk
        recoveries.write_off(open_id, note='waived')
        t = recoveries.totals(recoveries._scope(date(2026, 8, 1)))
        self.assertEqual(t['open_count'], 0)
        self.assertIsNone(t['open_net'])
        self.assertEqual(t['written_off_count'], 1)
        self.assertEqual(t['nothing_paid_count'], 1)

    def test_filters_apply(self):
        payload = reports.build_report(reports.RECOVERY, date(2026, 8, 1),
                                       {'product': 'MOTOR'})
        self.assertEqual(payload['rows'], [])

    def test_the_dashboard_carries_the_recovery_tile(self):
        from core import dashboard
        payload = dashboard.build_dashboard(date(2026, 8, 1))
        tile = payload['kpis']['recovery']
        self.assertEqual(tile['count'], 2)
        self.assertEqual(tile['open_count'], 1)
        self.assertEqual(tile['open_net'], '700.00')
        self.assertEqual(tile['nothing_paid_count'], 1)
        self.assertEqual(tile['insurer_recovered'], '650.00')

    def test_index_ships_the_vocabularies(self):
        payload = recoveries.index(date(2026, 8, 1))
        self.assertEqual({s['value'] for s in payload['statuses']},
                         set(models.RecoveryStatus.values))
        self.assertEqual({s['value'] for s in payload['sources']},
                         set(models.CancellationSource.values))
        self.assertEqual(payload['totals']['count'], 2)


class RecoveryApiTests(TestCase):
    def setUp(self):
        self.partner = make_partner('API Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        self.policy = make_policy(self.partner, self.insurer, policy_no='API-1',
                                  batch=self.batch)
        make_calc_record(self.policy)
        self.client = APIClient()

    def _as(self, role):
        user = make_user('u_%s' % role.lower(), role)
        self.client.force_authenticate(user)
        return user

    def test_viewer_may_read_but_not_write(self):
        self._as(models.Role.VIEWER)
        r = self.client.get('/api/recoveries/?cycle=2026-08')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(r.data['can_record'])
        self.assertFalse(r.data['can_settle'])
        r = self.client.post('/api/recoveries/cancellations/', {
            'policy_id': self.policy.pk, 'cancelled_on': '2026-07-20',
            'source': 'PARTNER', 'note': 'x'}, format='json')
        self.assertEqual(r.status_code, 403)
        self.assertEqual(models.PolicyCancellation.objects.count(), 0)

    def test_operations_records_finance_settles(self):
        self._as(models.Role.OPERATIONS)
        r = self.client.post('/api/recoveries/cancellations/', {
            'policy_id': self.policy.pk, 'cancelled_on': '2026-07-20',
            'source': 'PARTNER', 'note': 'x'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        self.assertEqual(r.data['status'], 'NOTHING_PAID')
        rid = r.data['id']
        # Operations may not settle.
        r = self.client.post('/api/recoveries/%d/write-off/' % rid,
                             {'note': 'n'}, format='json')
        self.assertEqual(r.status_code, 403)
        self._as(models.Role.FINANCE)
        # ...and a NOTHING_PAID recovery cannot be written off (not OPEN).
        r = self.client.post('/api/recoveries/%d/write-off/' % rid,
                             {'note': 'n'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('not OPEN', r.data['detail'])

    def test_bad_input_is_a_loud_400_and_missing_is_404(self):
        self._as(models.Role.ADMIN)
        r = self.client.post('/api/recoveries/cancellations/', {
            'policy_id': self.policy.pk, 'cancelled_on': '2026-07-20',
            'source': 'PARTNER'}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('reference or a note', r.data['detail'])
        r = self.client.post('/api/recoveries/cancellations/', {
            'policy_id': 999999, 'cancelled_on': '2026-07-20',
            'source': 'PARTNER', 'note': 'x'}, format='json')
        self.assertEqual(r.status_code, 404)
        r = self.client.post('/api/recoveries/999999/settle-direct/', {
            'settled_on': '2026-08-01', 'reference': 'X'}, format='json')
        self.assertEqual(r.status_code, 404)

    def test_the_permission_matrix_carries_both_rows(self):
        matrix = users.permission_matrix()
        keys = {c['key']: c for g in matrix['groups']
                for c in g['capabilities']}
        for role in models.Role.values:
            self.assertEqual(keys['recovery_record']['allow'][role],
                             role in recoveries.RECOVERY_RECORD_ROLES, role)
            self.assertEqual(keys['recovery_settle']['allow'][role],
                             role in recoveries.RECOVERY_SETTLE_ROLES, role)


class PaidFiguresTests(RenewalOnlyPartnerBase):
    """GAP-S5a R2: a recovery claims what was PAID. A renewal-only partner's
    half-held record was paid its paid-half figures; R1 copied the full
    engine figures and overstated the claim by the held half."""

    def test_a_half_held_record_recovers_the_paid_half(self):
        from unittest import mock
        from core import invoices
        _seed_config(hold_pct='50', hold_from=JUL)
        # The reconcile-before-generate gate is a sequence rule about the
        # cycle, not the subject here (tests_payout_holds switches it off
        # module-wide; this one test does the same, scoped).
        with mock.patch.object(invoices, 'REQUIRE_RECONCILED_TO_GENERATE',
                               False):
            invoices.generate_batch(JUL, self.partner.id)
        self.r1.refresh_from_db()
        self.assertEqual(self.r1.net_payable, Decimal('11600.00'))
        out = recoveries.record_cancellation(
            self.r1.policy_id, cancelled_on='2026-07-20', source='PARTNER',
            note='cancelled')
        self.assertEqual(out['status'], models.RecoveryStatus.OPEN)
        # The PAID half: 5000 gross, 900 GST, 100 TDS, 5800 net - never the
        # 11600 the engine computed and the batch withheld half of.
        self.assertEqual(out['gross_referral'], '5000.00')
        self.assertEqual(out['gst_amount'], '900.00')
        self.assertEqual(out['tds_amount'], '100.00')
        self.assertEqual(out['net_payable'], '5800.00')

    def test_a_record_paid_in_full_recovers_its_stored_figures(self):
        partner = make_partner('Full Partner')
        insurer = make_insurer()
        batch = make_batch()
        policy = make_policy(partner, insurer, policy_no='FULL-1', batch=batch)
        record = make_calc_record(policy, net_payable='900.00',
                                  gross_referral='1000.00',
                                  status=models.CommissionStatus.APPROVED)
        record.payout_batch = paid_batch(partner)
        record.save(update_fields=['payout_batch'])
        figures = recoveries.paid_figures_for(record)
        self.assertEqual(figures, {'gross': Decimal('1000.00'),
                                   'gst': Decimal('0.00'),
                                   'tds': Decimal('100.00'),
                                   'net': Decimal('900.00')})


class CarryRuleTests(SimpleTestCase):
    def test_months_between(self):
        self.assertEqual(recoveries.months_between(date(2026, 8, 1),
                                                   date(2026, 8, 1)), 0)
        self.assertEqual(recoveries.months_between(date(2026, 8, 1),
                                                   date(2026, 10, 1)), 2)
        self.assertEqual(recoveries.months_between(date(2026, 11, 1),
                                                   date(2027, 2, 1)), 3)
        # Never negative: a recovery read before its own cycle is not
        # "carried minus one".
        self.assertEqual(recoveries.months_between(date(2026, 9, 1),
                                                   date(2026, 8, 1)), 0)

    def test_the_direct_threshold_is_two_cycles(self):
        self.assertEqual(recoveries.DIRECT_RECOVERY_AFTER_CYCLES, 2)


class CarriedRecoveryTests(TestCase):
    """D-35 as a READ: an OPEN recovery carried two cycles past its own is
    flagged DUE FOR DIRECT RECOVERY on the index, the report and the
    dashboard - and settled by Finance by hand, never automatically."""

    def setUp(self):
        self.partner = make_partner('Carry Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        policy = make_policy(self.partner, self.insurer, policy_no='CARRY-1',
                             batch=self.batch)
        record = make_calc_record(policy, net_payable='400.00',
                                  status=models.CommissionStatus.APPROVED)
        record.payout_batch = paid_batch(self.partner)
        record.save(update_fields=['payout_batch'])
        # Cancelled in July -> nets in August (the recovery's own cycle).
        self.rid = recoveries.record_cancellation(
            policy.pk, cancelled_on='2026-07-14', source='PARTNER',
            note='n')['id']

    def _row(self, cycle):
        return next(r for r in recoveries.index(cycle)['recoveries']
                    if r['id'] == self.rid)

    def test_carried_count_and_direct_due_are_live_reads(self):
        aug, sep, octo = date(2026, 8, 1), date(2026, 9, 1), date(2026, 10, 1)
        self.assertEqual(self._row(aug)['cycles_carried'], 0)
        self.assertFalse(self._row(aug)['direct_due'])
        self.assertEqual(self._row(sep)['cycles_carried'], 1)
        self.assertFalse(self._row(sep)['direct_due'])
        self.assertEqual(self._row(octo)['cycles_carried'], 2)
        self.assertTrue(self._row(octo)['direct_due'])
        # Nothing was written to reach that flag.
        rec = models.Recovery.objects.get(pk=self.rid)
        self.assertEqual(rec.status, models.RecoveryStatus.OPEN)
        self.assertEqual(rec.cycles_carried, 0)

    def test_an_open_recovery_carries_into_later_cycles_scopes(self):
        # July (before its own cycle): not live yet.
        self.assertEqual(recoveries.index(JUL)['recoveries'], [])
        # September: carried in, still owed here.
        sep = recoveries.index(date(2026, 9, 1))
        self.assertEqual([r['id'] for r in sep['recoveries']], [self.rid])
        self.assertEqual(sep['totals']['carried_count'], 1)
        self.assertEqual(sep['totals']['direct_due_count'], 0)
        octo = recoveries.index(date(2026, 10, 1))
        self.assertEqual(octo['totals']['direct_due_count'], 1)
        self.assertEqual(octo['totals']['direct_due_net'], '400.00')
        self.assertEqual(octo['direct_recovery_after_cycles'], 2)

    def test_the_report_and_dashboard_say_due_for_direct_recovery(self):
        octo = date(2026, 10, 1)
        payload = reports.build_report(reports.RECOVERY, octo)
        row = next(r for r in payload['rows'] if r['id'] == self.rid)
        self.assertEqual(row['cells']['carried'], 2)
        self.assertIn('DUE FOR DIRECT RECOVERY', row['cells']['status'])
        self.assertIn('D-35', row['cells']['status'])
        self.assertEqual(payload['summary']['direct_due_count'], 1)
        from core import dashboard
        kp = dashboard.build_dashboard(octo)['kpis']['recovery']
        self.assertEqual(kp['direct_due_count'], 1)
        self.assertEqual(kp['direct_due_net'], '400.00')

    def test_settling_direct_freezes_the_carry_and_leaves_the_flag(self):
        fin = make_user('fin-carry', models.Role.FINANCE)
        out = recoveries.settle_direct(self.rid, settled_on='2026-09-05',
                                       reference='NEFT/77', actor=fin)
        self.assertEqual(out['status'], models.RecoveryStatus.RECOVERED_DIRECT)
        octo = recoveries.index(date(2026, 10, 1))
        self.assertEqual(octo['totals']['direct_due_count'], 0)
        # Settled in October: no longer carried into October's scope as
        # OPEN; it stays in its own cycle's (August's) report as recovered.
        aug = recoveries.index(date(2026, 8, 1))
        self.assertEqual(aug['totals']['recovered_count'], 1)


class SelectForTests(TestCase):
    """The netting rule as a pure read: oldest first, whole ones that fit."""

    def setUp(self):
        self.partner = make_partner('Select Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        self.ids = {}
        for run, (no, cancelled_on, net) in enumerate((
                ('A', '2026-06-10', '300.00'),
                ('B', '2026-07-03', '500.00'),
                ('C', '2026-07-04', '900.00'),
                ('D', '2026-08-02', '10.00')), start=1):
            policy = make_policy(self.partner, self.insurer,
                                 policy_no='SEL-%s' % no, batch=self.batch)
            record = make_calc_record(policy, net_payable=net,
                                      status=models.CommissionStatus.APPROVED)
            # One paid batch per record (month/partner/run is unique).
            record.payout_batch = models.PayoutBatch.objects.create(
                month=JUL, partner=self.partner, run_no=run,
                status=models.PayoutBatchStatus.GENERATED,
                total_gross_referral=Decimal(net), total_gst=Decimal('0.00'),
                total_tds=Decimal('0.00'), total_net_payable=Decimal(net))
            record.save(update_fields=['payout_batch'])
            self.ids[no] = recoveries.record_cancellation(
                policy.pk, cancelled_on=cancelled_on, source='PARTNER',
                note='n')['id']

    def _names(self, chosen):
        return [r.cancellation.policy.policy_no[-1] for r in chosen]

    def test_oldest_first_whole_only_within_the_net(self):
        # August: A (Jul cycle, 300), B (Aug, 500), C (Aug, 900) are due;
        # D nets in September and is NOT considered.
        aug = date(2026, 8, 1)
        self.assertEqual(self._names(recoveries.select_for(
            self.partner.id, aug, Decimal('1000.00'))), ['A', 'B'])
        # C (900) would fit alone but not after A and B - it is never split.
        self.assertEqual(self._names(recoveries.select_for(
            self.partner.id, aug, Decimal('1700.00'))), ['A', 'B', 'C'])
        self.assertEqual(self._names(recoveries.select_for(
            self.partner.id, aug, Decimal('299.99'))), [])
        self.assertEqual(recoveries.select_for(self.partner.id, aug,
                                               Decimal('0.00')), [])
        self.assertEqual(recoveries.select_for(self.partner.id, aug, None),
                         [])
        # September: D joins, oldest still first.
        self.assertEqual(self._names(recoveries.select_for(
            self.partner.id, date(2026, 9, 1), Decimal('320.00'))),
            ['A', 'D'])

    def test_another_partners_recoveries_are_never_selected(self):
        other = make_partner('Other Partner')
        self.assertEqual(recoveries.select_for(other.id, date(2026, 8, 1),
                                               Decimal('99999.00')), [])

    def test_open_by_partner_is_one_query_grouped(self):
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        with CaptureQueriesContext(connection) as q:
            grouped = recoveries.open_by_partner(date(2026, 8, 1))
        self.assertEqual(len(q), 1)
        self.assertEqual(self._names(grouped[self.partner.id]), ['A', 'B', 'C'])
        # The prefetched list feeds the same selection.
        self.assertEqual(self._names(recoveries.select_for(
            self.partner.id, date(2026, 8, 1), Decimal('1000.00'),
            grouped[self.partner.id])), ['A', 'B'])


class ReportSurfaceTests(TestCase):
    """REC-1: the Recovery report is a STATUS-column table with the server's
    own cell text, a `loud` row flag for D-35, and can_settle on the API."""

    def setUp(self):
        self.partner = make_partner('Surface Partner')
        self.insurer = make_insurer()
        self.batch = make_batch()
        policy = make_policy(self.partner, self.insurer, policy_no='SURF-1',
                             batch=self.batch)
        record = make_calc_record(policy, net_payable='400.00',
                                  status=models.CommissionStatus.APPROVED)
        record.payout_batch = paid_batch(self.partner)
        record.save(update_fields=['payout_batch'])
        self.rid = recoveries.record_cancellation(
            policy.pk, cancelled_on='2026-07-14', source='PARTNER',
            note='n')['id']

    def test_status_column_carries_text_and_the_loud_flag(self):
        aug = reports.build_report(reports.RECOVERY, date(2026, 8, 1))
        col = next(c for c in aug['columns'] if c['key'] == 'status')
        self.assertEqual(col['kind'], 'status')
        row = next(r for r in aug['rows'] if r['id'] == self.rid)
        self.assertEqual(row['status'], 'OPEN')
        self.assertFalse(row['loud'])
        self.assertEqual(row['cells']['status'],
                         'Open - nets against the next payout')
        octo = reports.build_report(reports.RECOVERY, date(2026, 10, 1))
        row = next(r for r in octo['rows'] if r['id'] == self.rid)
        self.assertTrue(row['loud'])
        self.assertIn('DUE FOR DIRECT RECOVERY', row['cells']['status'])
        carried = next(c for c in octo['columns'] if c['key'] == 'carried')
        self.assertEqual(carried['kind'], 'int')

    def test_the_export_writes_the_status_text(self):
        # RECALIBRATED the same hour it was written: the first cut matched
        # the D-35 words ANYWHERE in the sheet - and the report's own NOTE
        # carries them, so the test passed with the export change reverted
        # (fix_proof caught it). The assertion is now the status CELL of the
        # data row, in the 'Recovery' column, which the old exporter wrote
        # as '' (no payout label exists for a RecoveryStatus).
        from core import reports_export

        def status_cell(cycle):
            payload = reports.build_report(reports.RECOVERY, cycle)
            ws = reports_export.build_report_xlsx(payload).active
            rows = [[c.value for c in r] for r in ws.iter_rows()]
            header = next(r for r in rows if 'Recovery' in r and 'Policy' in r)
            col = header.index('Recovery')
            data = next(r for r in rows[rows.index(header) + 1:]
                        if r[header.index('Policy')] == 'SURF-1')
            return data[col]

        self.assertEqual(status_cell(date(2026, 8, 1)),
                         'Open - nets against the next payout')
        self.assertEqual(status_cell(date(2026, 10, 1)),
                         'DUE FOR DIRECT RECOVERY - carried 2 cycles (D-35)')

    def test_the_api_ships_can_settle_on_the_recovery_report_only(self):
        fin = make_user('surf-fin', models.Role.FINANCE)
        ops = make_user('surf-ops', models.Role.OPERATIONS)
        client = APIClient()
        client.force_authenticate(fin)
        data = client.get('/api/reports/recovery/?cycle=2026-08').data
        self.assertTrue(data['can_settle'])
        other = client.get('/api/reports/partner-payout/?cycle=2026-08').data
        self.assertNotIn('can_settle', other)
        client.force_authenticate(ops)
        data = client.get('/api/reports/recovery/?cycle=2026-08').data
        self.assertFalse(data['can_settle'])
