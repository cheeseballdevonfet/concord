"""U-8 notification behaviour tests (spec screen 11, M8). Runs in the preship
behaviour gate.

Proves the in-app feed / send log: emit STAGES rows (SEAM (b): no dispatch path
exists), the emit call-sites fire on the real domain events (approval routing,
reconciliation mismatch, hold release, business-closure success / failure), the
read API pages + filters + reports unread/staged facets, and the read/unread
acknowledgement. STAGED by construction throughout - no test can drive a SENT
row because no send path is wired. Money-neutral: nothing here computes a
figure (seam (a) untouched).

Fixtures are SYNTHETIC; reuse the recon / ingestion / approvals factories so the
notifications ride the genuine service events, never hand-inserted stand-ins.
"""
from datetime import date, timedelta
from decimal import Decimal

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APITestCase

from core import approvals, ingestion, models, notifications, recon
from core.tests_ingestion import row as ing_row, seed_insurer, seed_partner, stage
from core.tests_recon import (cell, make_calc_record, make_insurer,
                              make_partner, make_policy, make_run, stage_cells)


def make_user(username, role):
    return models.User.objects.create_user(username, password='x', role=role)


# ---------------------------------------------------------------------------
# Service: emit stages, read/unread, filters, facets
# ---------------------------------------------------------------------------

class NotificationServiceTests(TestCase):
    def test_emit_creates_a_staged_row(self):
        n = notifications.emit(
            models.NotificationKind.RECON_MISMATCH, 'A title',
            body='b', severity=models.NotificationSeverity.WARNING,
            entity_type='ReconciliationRun', entity_id=7,
            recipient_emails=['x@y.z'], recipient_hint='Finance')
        self.assertEqual(n.status, models.NotificationStatus.STAGED)
        self.assertEqual(n.kind, models.NotificationKind.RECON_MISMATCH)
        self.assertEqual(n.entity_id, '7')          # coerced to string
        self.assertEqual(n.recipient_emails, ['x@y.z'])
        self.assertIsNone(n.read_at)
        self.assertFalse(n.is_read)

    def test_emit_never_writes_a_sent_row(self):
        # No dispatch path exists; the ONLY status any emit produces is STAGED.
        for k in models.NotificationKind.values:
            notifications.emit(k, 't')
        self.assertEqual(
            models.Notification.objects.exclude(
                status=models.NotificationStatus.STAGED).count(), 0)

    def test_system_actor_when_none(self):
        n = notifications.emit(models.NotificationKind.INGEST_FAILED, 't',
                               actor=None)
        self.assertIsNone(n.actor)

    def test_mark_read_is_idempotent(self):
        n = notifications.emit(models.NotificationKind.RECON_MISMATCH, 't')
        notifications.mark_read(n, True)
        n.refresh_from_db()
        first = n.read_at
        self.assertIsNotNone(first)
        notifications.mark_read(n, True)         # re-mark keeps first timestamp
        n.refresh_from_db()
        self.assertEqual(n.read_at, first)
        notifications.mark_read(n, False)        # unread clears it
        n.refresh_from_db()
        self.assertIsNone(n.read_at)

    def test_mark_all_read(self):
        for _ in range(3):
            notifications.emit(models.NotificationKind.RECON_MISMATCH, 't')
        changed = notifications.mark_all_read()
        self.assertEqual(changed, 3)
        self.assertEqual(models.Notification.objects.filter(
            read_at__isnull=True).count(), 0)
        # A second sweep changes nothing (already read).
        self.assertEqual(notifications.mark_all_read(), 0)

    def test_facets_report_unread_and_staged(self):
        a = notifications.emit(models.NotificationKind.RECON_MISMATCH, 't',
                               severity=models.NotificationSeverity.CRITICAL)
        notifications.emit(models.NotificationKind.INGEST_CONSOLIDATED, 't')
        notifications.mark_read(a, True)
        f = notifications.facets()
        self.assertEqual(f['total'], 2)
        self.assertEqual(f['unread'], 1)
        self.assertEqual(f['staged'], 2)
        kinds = {k['value'] for k in f['kinds']}
        self.assertIn(models.NotificationKind.RECON_MISMATCH, kinds)

    def test_apply_filters_read_and_bad_date(self):
        a = notifications.emit(models.NotificationKind.RECON_MISMATCH, 't')
        notifications.emit(models.NotificationKind.INGEST_CONSOLIDATED, 't')
        notifications.mark_read(a, True)
        base = models.Notification.objects.all()
        self.assertEqual(
            notifications.apply_filters(base, {'read': 'unread'}).count(), 1)
        self.assertEqual(
            notifications.apply_filters(base, {'read': 'read'}).count(), 1)
        self.assertEqual(
            notifications.apply_filters(
                base, {'kind': models.NotificationKind.RECON_MISMATCH}
            ).count(), 1)
        with self.assertRaises(ValueError):
            notifications.apply_filters(base, {'since': 'not-a-date'})


# ---------------------------------------------------------------------------
# Emit site: approvals.decide (routing decisions)
# ---------------------------------------------------------------------------

class ApprovalNotificationTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.pol = make_policy(self.partner, self.ins)
        self.rec = make_calc_record(self.pol)
        self.ops = make_user('ops', models.Role.OPERATIONS)
        self.fin = make_user('finance', models.Role.FINANCE)
        approvals.enqueue(self.rec, actor=self.ops)

    def _last(self):
        return models.Notification.objects.order_by('-id').first()

    def test_enqueue_alone_stages_nothing(self):
        # Only a DECISION notifies; entering the chain does not.
        self.assertEqual(models.Notification.objects.count(), 0)

    def test_approve_advance_stages_advanced(self):
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.APPROVE)
        n = self._last()
        self.assertEqual(n.kind, models.NotificationKind.APPROVAL_ADVANCED)
        self.assertEqual(n.commission_record_id, self.rec.pk)
        self.assertTrue(n.recipient_hint.startswith('Next:'))

    def test_final_approve_stages_approved(self):
        # OPERATIONS -> REVIEW -> APPROVE -> RELEASE -> terminal APPROVED
        # (DR-5: a distinct human per consecutive stage).
        ops2 = make_user('ops2', models.Role.OPERATIONS)
        fin2 = make_user('finance2', models.Role.FINANCE)
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.APPROVE)
        approvals.decide(self.rec, ops2, models.ApprovalDecision.APPROVE)
        approvals.decide(self.rec, self.fin, models.ApprovalDecision.APPROVE)
        approvals.decide(self.rec, fin2, models.ApprovalDecision.APPROVE)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.status, models.CommissionStatus.APPROVED)
        n = self._last()
        self.assertEqual(n.kind, models.NotificationKind.APPROVAL_APPROVED)

    def test_reject_stages_rejected_warning(self):
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.REJECT)
        n = self._last()
        self.assertEqual(n.kind, models.NotificationKind.APPROVAL_REJECTED)
        self.assertEqual(n.severity, models.NotificationSeverity.WARNING)

    def test_same_actor_reject_still_stages(self):
        # DR-5 scopes the same-actor guard to APPROVE: the prior-stage signer
        # may still REJECT at the next stage, and that decision stages its
        # notification exactly like any other reject.
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.APPROVE)
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.REJECT)
        n = self._last()
        self.assertEqual(n.kind, models.NotificationKind.APPROVAL_REJECTED)

    def test_send_back_stages_sent_back(self):
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.APPROVE)
        approvals.decide(self.rec, self.ops, models.ApprovalDecision.SEND_BACK)
        n = self._last()
        self.assertEqual(n.kind, models.NotificationKind.APPROVAL_SENT_BACK)

    def test_edit_stages_nothing(self):
        # An EDIT is a data correction, not routing - it stages no notification
        # (its AuditLog row is its record).
        approvals.decide(
            self.rec, self.ops, models.ApprovalDecision.EDIT,
            comment='correction',
            edits={'tds_amount': '50.00', 'net_payable': '1910.00'})
        self.assertEqual(models.Notification.objects.count(), 0)
        self.assertEqual(models.Approval.objects.filter(
            decision=models.ApprovalDecision.EDIT).count(), 1)


# ---------------------------------------------------------------------------
# Emit site: recon (mismatch summary, hold release)
# ---------------------------------------------------------------------------

class ReconNotificationTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.uploader = make_user('ops', models.Role.OPERATIONS)
        self.fin = make_user('finance', models.Role.FINANCE)

    def _payable(self, policy_no):
        pol = make_policy(self.partner, self.ins, policy_no=policy_no)
        return make_calc_record(pol)               # net_payable 1960 (outgoing)

    def test_clean_run_stages_nothing(self):
        rec = self._payable('POL-CLEAN')
        run = make_run()
        run.uploaded_by = self.uploader
        run.save(update_fields=['uploaded_by'])
        stage_cells(run, [cell('POL-CLEAN', self.ins.canonical_name,
                               premium='10000.00', incoming='2500.00')])
        recon.reconcile_run(run, [rec])
        self.assertEqual(models.Notification.objects.count(), 0)

    def test_mismatch_run_stages_critical(self):
        rec = self._payable('POL-LOSS')
        run = make_run()
        run.uploaded_by = self.uploader
        run.save(update_fields=['uploaded_by'])
        # incoming (1000) < outgoing (1960) -> out>in MISMATCH -> payout hold.
        stage_cells(run, [cell('POL-LOSS', self.ins.canonical_name,
                               premium='10000.00', incoming='1000.00')])
        report = recon.reconcile_run(run, [rec])
        self.assertGreaterEqual(report['on_hold'], 1)
        n = models.Notification.objects.get()
        self.assertEqual(n.kind, models.NotificationKind.RECON_MISMATCH)
        self.assertEqual(n.severity, models.NotificationSeverity.CRITICAL)
        self.assertEqual(n.entity_type, 'ReconciliationRun')
        self.assertEqual(n.actor, self.uploader)

    def test_release_hold_stages_released(self):
        rec = self._payable('POL-HOLD')
        run = make_run()
        run.uploaded_by = self.uploader
        run.save(update_fields=['uploaded_by'])
        stage_cells(run, [cell('POL-HOLD', self.ins.canonical_name,
                               premium='10000.00', incoming='1000.00')])
        recon.reconcile_run(run, [rec])
        item = models.ReconciliationItem.objects.get(
            payout_hold=True, hold_state=models.HoldState.OPEN)
        before = models.Notification.objects.count()
        recon.release_hold(item, self.fin, note='ok to pay')
        n = models.Notification.objects.order_by('-id').first()
        self.assertEqual(models.Notification.objects.count(), before + 1)
        self.assertEqual(n.kind, models.NotificationKind.RECON_HOLD_RELEASED)
        self.assertEqual(n.commission_record_id, rec.pk)
        self.assertEqual(n.actor, self.fin)


# ---------------------------------------------------------------------------
# Emit site: ingestion (batch success / failure)
# ---------------------------------------------------------------------------

class IngestionNotificationTests(TestCase):
    def setUp(self):
        self.insurer = seed_insurer()
        self.partner = seed_partner()

    def test_consolidate_stages_success(self):
        batch = stage([ing_row(policy_no='OK-1')])
        n_before = models.Notification.objects.count()
        ingestion.consolidate_batch(batch)
        n = models.Notification.objects.order_by('-id').first()
        self.assertEqual(models.Notification.objects.count(), n_before + 1)
        self.assertEqual(n.kind, models.NotificationKind.INGEST_CONSOLIDATED)
        self.assertEqual(n.severity, models.NotificationSeverity.INFO)
        self.assertEqual(n.entity_type, 'IngestionBatch')

    def test_failed_parse_stages_failure(self):
        template = models.SourceTemplate.objects.create(
            name='BadT', source=models.PolicySource.UPLOAD,
            sheet_name='', header_row_index=0,
            column_map={'policy_no': 'Policy Number'})
        batch = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 5, 1), source=models.PolicySource.UPLOAD,
            source_template=template, original_filename='junk.xlsx')
        import io
        with self.assertRaises(Exception):
            ingestion.ingest_workbook(batch, io.BytesIO(b'not a workbook'))
        n = models.Notification.objects.get()
        self.assertEqual(n.kind, models.NotificationKind.INGEST_FAILED)
        self.assertEqual(n.severity, models.NotificationSeverity.WARNING)


# ---------------------------------------------------------------------------
# API: GET /api/notifications/ + read/read-all
# ---------------------------------------------------------------------------

class NotificationApiTests(APITestCase):
    def setUp(self):
        self.user = make_user('ops', models.Role.OPERATIONS)
        # Oldest -> newest; newest-first means id desc.
        self.a = notifications.emit(models.NotificationKind.INGEST_CONSOLIDATED,
                                    'oldest')
        self.b = notifications.emit(models.NotificationKind.RECON_MISMATCH,
                                    'middle',
                                    severity=models.NotificationSeverity.WARNING)
        self.c = notifications.emit(models.NotificationKind.APPROVAL_REJECTED,
                                    'newest')

    def test_requires_auth(self):
        self.client.force_authenticate(None)
        self.assertEqual(self.client.get('/api/notifications/').status_code, 403)

    def test_list_newest_first_with_facets(self):
        self.client.force_authenticate(self.user)
        resp = self.client.get('/api/notifications/')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertEqual(body['total'], 3)
        self.assertEqual(body['results'][0]['id'], self.c.id)     # newest first
        self.assertEqual(body['facets']['unread'], 3)
        self.assertEqual(body['facets']['staged'], 3)
        # Every serialised row is STAGED + carries a humanised kind label.
        for r in body['results']:
            self.assertEqual(r['status'], 'STAGED')
            self.assertTrue(r['kind_label'])

    def test_pagination(self):
        self.client.force_authenticate(self.user)
        resp = self.client.get('/api/notifications/?page_size=2')
        body = resp.json()
        self.assertEqual(len(body['results']), 2)
        self.assertTrue(body['has_next'])
        page2 = self.client.get('/api/notifications/?page_size=2&page=2').json()
        self.assertEqual(len(page2['results']), 1)
        self.assertFalse(page2['has_next'])

    def test_filter_unread(self):
        self.client.force_authenticate(self.user)
        notifications.mark_read(self.b, True)
        resp = self.client.get('/api/notifications/?read=unread')
        self.assertEqual(resp.json()['total'], 2)

    def test_bad_date_is_400(self):
        self.client.force_authenticate(self.user)
        resp = self.client.get('/api/notifications/?since=nope')
        self.assertEqual(resp.status_code, 400)

    def test_mark_read_updates_facets(self):
        self.client.force_authenticate(self.user)
        resp = self.client.post(
            '/api/notifications/%d/read/' % self.b.id, {'read': True},
            format='json')
        self.assertEqual(resp.status_code, 200)
        body = resp.json()
        self.assertTrue(body['notification']['is_read'])
        self.assertEqual(body['facets']['unread'], 2)

    def test_mark_read_requires_boolean(self):
        self.client.force_authenticate(self.user)
        resp = self.client.post(
            '/api/notifications/%d/read/' % self.b.id, {'read': 'yes'},
            format='json')
        self.assertEqual(resp.status_code, 400)

    def test_mark_read_missing_is_404(self):
        self.client.force_authenticate(self.user)
        resp = self.client.post('/api/notifications/999999/read/', {},
                                format='json')
        self.assertEqual(resp.status_code, 404)

    def test_mark_all_read(self):
        self.client.force_authenticate(self.user)
        resp = self.client.post('/api/notifications/read-all/', {},
                                format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['changed'], 3)
        self.assertEqual(resp.json()['facets']['unread'], 0)
