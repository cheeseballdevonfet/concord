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
                          'RECOVERY_WRITTEN_OFF'))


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
        self.assertIn('GAP-S5a R2', payload['note'])
        self.assertIn('paid_net', {c['key'] for c in payload['columns']})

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
