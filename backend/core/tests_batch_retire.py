"""UPLOAD-WITHDRAW-1 (2026-10-06) - an upload can be withdrawn from the
screen while nothing has been done on it.

FOUND the day finance loaded a month's file under the wrong month and
consolidated it: the only way back was the `retire_ingestion_batch`
command - a developer and a shell. The belts were right; the door was in
the wrong place.

THE RULE. `batch_retire.retire` is the ONE body - the command and the
Closure screen both call it. It deletes the batch, its staged rows and its
policies and writes one audit row with the whole before-snapshot and the
reason. It refuses, in full, when any of its policies carries a commission
record, an approval, a released-hold trigger or an insurer-statement
match. From the screen it is Finance / Admin only and a reason is required.

(The command's own contract stays pinned by tests_retire_batch.)
Fixtures are SYNTHETIC.
"""
from datetime import date
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APITestCase

from core import batch_retire, models, serializers, users
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)
FILENAME = 'wrong file 6 oct.xlsx'


def build_upload(n=3, status=models.IngestionBatchStatus.CONSOLIDATED):
    ins = make_insurer('Acme General Insurance Ltd')
    partner = make_partner('Acme Partners')
    batch = models.IngestionBatch.objects.create(
        cycle_month=JUL, source=models.PolicySource.UPLOAD,
        original_filename=FILENAME, status=status)
    policies = [make_policy(partner, ins, policy_no='W-%d' % i, batch=batch)
                for i in range(1, n + 1)]
    for i, pol in enumerate(policies, start=1):
        models.IngestionRow.objects.create(
            batch=batch, source_row_number=i,
            status=models.IngestionRowStatus.CONSOLIDATED, policy=pol,
            policy_no=pol.policy_no, product=pol.product,
            net_premium=pol.net_premium)
    return batch, policies


class TheService(TestCase):
    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin-w', password='x', role=models.Role.FINANCE)
        self.batch, self.policies = build_upload()

    def test_it_removes_the_batch_its_rows_and_its_policies(self):
        pk = self.batch.pk
        before = batch_retire.retire(self.batch, actor=self.fin,
                                     reason='the wrong file was loaded')
        self.assertFalse(models.IngestionBatch.objects.filter(pk=pk).exists())
        self.assertEqual(models.Policy.objects.count(), 0)
        self.assertEqual(models.IngestionRow.objects.count(), 0)
        self.assertEqual(before['policies'], 3)
        self.assertEqual(before['staged_rows'], 3)

    def test_the_audit_row_is_the_whole_record_with_who_and_why(self):
        pk = self.batch.pk
        batch_retire.retire(self.batch, actor=self.fin,
                            reason='the wrong file was loaded')
        row = models.AuditLog.objects.get(action=batch_retire.AUDIT_ACTION)
        self.assertEqual(row.actor, self.fin)
        self.assertEqual(row.entity_id, str(pk))
        self.assertEqual(row.before_values['original_filename'], FILENAME)
        self.assertEqual(row.before_values['cycle_month'], '2026-07-01')
        self.assertEqual(row.before_values['policy_numbers'],
                         ['W-1', 'W-2', 'W-3'])
        self.assertEqual(row.before_values['reason'],
                         'the wrong file was loaded')

    def test_money_computed_on_one_policy_refuses_the_whole_upload(self):
        make_calc_record(self.policies[0])
        with self.assertRaises(batch_retire.RetireRefused) as ctx:
            batch_retire.retire(self.batch, actor=self.fin, reason='x')
        self.assertEqual(len(ctx.exception.blockers), 1)
        self.assertIn('commission record', ctx.exception.blockers[0])
        self.assertIn('W-1', ctx.exception.blockers[0])
        # nothing written - not even the two clean policies
        self.assertEqual(models.Policy.objects.count(), 3)
        self.assertTrue(models.IngestionBatch.objects.filter(
            pk=self.batch.pk).exists())
        self.assertFalse(models.AuditLog.objects.filter(
            action=batch_retire.AUDIT_ACTION).exists())

    def test_a_staged_upload_with_no_policies_goes_too(self):
        staged = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            original_filename='held whole.xlsx',
            status=models.IngestionBatchStatus.VALIDATED)
        models.IngestionRow.objects.create(
            batch=staged, source_row_number=1,
            status=models.IngestionRowStatus.HELD, policy_no='H-1')
        before = batch_retire.retire(staged, actor=self.fin, reason='misfiled')
        self.assertEqual((before['policies'], before['staged_rows']), (0, 1))
        self.assertEqual(models.Policy.objects.count(), 3)   # the other upload


class WhoMay(TestCase):
    def test_finance_and_admin_only(self):
        allowed = {r for r in models.Role.values
                   if batch_retire.can_retire(
                       models.User(username='u', role=r, is_active=True))}
        self.assertEqual(allowed, {models.Role.FINANCE, models.Role.ADMIN})

    def test_the_permission_matrix_mirrors_the_gate(self):
        matrix = users.permission_matrix()
        text = repr(matrix)
        self.assertIn('closure_withdraw', text)
        self.assertIn('Withdraw an upload', text)


class TheScreenIsTold(TestCase):
    def setUp(self):
        self.batch, self.policies = build_upload()

    def _detail(self, role):
        class Req:
            pass
        req = Req()
        req.user = models.User.objects.create_user(
            'u-%s' % role, password='x', role=role)
        return serializers.IngestionBatchDetailSerializer(
            self.batch, context={'request': req}).data['retire']

    def test_finance_sees_it_can_and_how_much_goes(self):
        # RECALIBRATED (STMT-WITHDRAW-1, 2026-10-26): the outlook also says
        # who uploaded it and whether that is the viewer; same exact match.
        self.assertEqual(self._detail(models.Role.FINANCE), {
            'can': True, 'uploaded_by': '', 'by_you': False,
            'policies': 3, 'staged_rows': 3, 'blockers': []})

    def test_operations_sees_it_cannot(self):
        self.assertFalse(self._detail(models.Role.OPERATIONS)['can'])

    def test_the_blockers_reach_the_screen_in_words(self):
        make_calc_record(self.policies[1])
        told = self._detail(models.Role.FINANCE)
        self.assertEqual(len(told['blockers']), 1)
        self.assertIn('W-2', told['blockers'][0])


class TheEndpoint(APITestCase):
    def setUp(self):
        self.batch, self.policies = build_upload()
        self.url = '/api/ingestion/batches/%d/retire/' % self.batch.pk

    def _as(self, role):
        user = models.User.objects.create_user(
            'api-%s' % role, password='x', role=role)
        self.client.force_authenticate(user)
        return user

    def test_finance_withdraws_with_a_reason(self):
        fin = self._as(models.Role.FINANCE)
        resp = self.client.post(self.url, {'reason': 'wrong file'},
                                format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['policies'], 3)
        self.assertEqual(resp.data['original_filename'], FILENAME)
        self.assertEqual(models.Policy.objects.count(), 0)
        row = models.AuditLog.objects.get(action=batch_retire.AUDIT_ACTION)
        self.assertEqual(row.actor, fin)
        self.assertEqual(row.before_values['reason'], 'wrong file')

    def test_operations_and_viewer_are_refused_before_any_write(self):
        for role in (models.Role.OPERATIONS, models.Role.VIEWER):
            self._as(role)
            resp = self.client.post(self.url, {'reason': 'x'}, format='json')
            self.assertEqual(resp.status_code, 403, role)
        self.assertEqual(models.Policy.objects.count(), 3)

    def test_no_reason_no_withdrawal(self):
        self._as(models.Role.ADMIN)
        for body in ({}, {'reason': '   '}):
            resp = self.client.post(self.url, body, format='json')
            self.assertEqual(resp.status_code, 400)
            self.assertIn('why', resp.data['detail'])
        self.assertEqual(models.Policy.objects.count(), 3)

    def test_work_done_on_it_answers_409_with_every_blocker(self):
        make_calc_record(self.policies[0])
        self._as(models.Role.ADMIN)
        resp = self.client.post(self.url, {'reason': 'x'}, format='json')
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(len(resp.data['blockers']), 1)
        self.assertIn('commission record', resp.data['blockers'][0])
        self.assertEqual(models.Policy.objects.count(), 3)

    def test_an_unknown_batch_is_404(self):
        self._as(models.Role.ADMIN)
        resp = self.client.post('/api/ingestion/batches/999999/retire/',
                                {'reason': 'x'}, format='json')
        self.assertEqual(resp.status_code, 404)


class OneBodyTwoCallers(TestCase):
    """The belts were moved out of the command so the screen and the shell
    cannot drift. That only holds while the command RUNS the service - a
    copy of it left behind in the command would pass every other test."""

    def test_the_command_reads_the_services_belts(self):
        from core.management.commands import retire_ingestion_batch as cmd
        self.assertIs(cmd._blockers, batch_retire.blockers)
        self.assertEqual(cmd.AUDIT_ACTION, batch_retire.AUDIT_ACTION)

    def test_the_command_deletes_through_the_service(self):
        batch, _policies = build_upload()
        pk = batch.pk
        with mock.patch.object(batch_retire, 'retire',
                               wraps=batch_retire.retire) as spy:
            call_command('retire_ingestion_batch', str(pk), '--apply',
                         '--confirm-filename', FILENAME, stdout=StringIO())
        spy.assert_called_once()
        self.assertFalse(models.IngestionBatch.objects.filter(pk=pk).exists())
        self.assertEqual(models.Policy.objects.count(), 0)
