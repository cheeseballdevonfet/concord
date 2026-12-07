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

RECALIBRATED (UPLOAD-WITHDRAW-2, 2026-12-07): a payout the calculation
made and nobody has acted on no longer refuses - it goes with its policy
(Pooja could not replace October's file once it was calculated). A payout
a person acted on, a cancellation, a confirmed fact and a statement check
still refuse; the statement refusal names the upload to withdraw first.

(The command's own contract stays pinned by tests_retire_batch.)
Fixtures are SYNTHETIC.
"""
from datetime import date
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.test import TestCase
from rest_framework.test import APITestCase

from core import (batch_retire, models, policy_facts, recon, serializers,
                  statement_withdraw, users)
from core.tests_recon import (make_calc_record, make_hold_record,
                              make_insurer, make_partner, make_policy)
from core.tests_recon_scope import stmt, two_insurer_book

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

    def test_a_payout_a_person_acted_on_refuses_the_whole_upload(self):
        # RECALIBRATED (UPLOAD-WITHDRAW-2): was "money computed on one
        # policy refuses"; a computed payout alone now goes. One SENT FOR
        # APPROVAL is a person's act and still keeps the whole upload.
        rec = make_calc_record(self.policies[0])
        rec.current_step = models.APPROVAL_CHAIN[0]
        rec.save()
        with self.assertRaises(batch_retire.RetireRefused) as ctx:
            batch_retire.retire(self.batch, actor=self.fin, reason='x')
        self.assertEqual(len(ctx.exception.blockers), 1)
        self.assertIn('worked on by a person', ctx.exception.blockers[0])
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
        # UPLOAD-WITHDRAW-2: the note says the calculated payouts go too.
        self.assertIn('their calculated payouts', text)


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
        # RECALIBRATED (UPLOAD-WITHDRAW-2, 2026-12-07): and how many
        # calculated payouts go with the policies.
        self.assertEqual(self._detail(models.Role.FINANCE), {
            'can': True, 'uploaded_by': '', 'by_you': False,
            'policies': 3, 'staged_rows': 3, 'payouts': 0, 'blockers': []})

    def test_operations_sees_it_cannot(self):
        self.assertFalse(self._detail(models.Role.OPERATIONS)['can'])

    def test_the_blockers_reach_the_screen_in_words(self):
        # RECALIBRATED (UPLOAD-WITHDRAW-2): an APPROVED payout, since a
        # merely calculated one is no longer a blocker.
        make_calc_record(self.policies[1],
                         status=models.CommissionStatus.APPROVED)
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
        # RECALIBRATED (UPLOAD-WITHDRAW-2): the payout is on a payout
        # advice - a person's act; a calculated payout alone now goes.
        rec = make_calc_record(self.policies[0])
        rec.payout_batch = models.PayoutBatch.objects.create(
            month=JUL, partner=self.policies[0].partner)
        rec.save()
        self._as(models.Role.ADMIN)
        resp = self.client.post(self.url, {'reason': 'x'}, format='json')
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(len(resp.data['blockers']), 1)
        self.assertIn('payout advice', resp.data['blockers'][0])
        self.assertEqual(models.Policy.objects.count(), 3)

    def test_a_calculated_upload_is_withdrawn_from_the_screen(self):
        for pol in self.policies:
            make_calc_record(pol)
        self._as(models.Role.FINANCE)
        resp = self.client.post(self.url, {'reason': 'updated file'},
                                format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['payouts'], 3)
        self.assertEqual(models.CommissionRecord.objects.count(), 0)
        self.assertEqual(models.Policy.objects.count(), 0)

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


class MachineWorkGoesWithTheUpload(TestCase):
    """UPLOAD-WITHDRAW-2 (2026-12-07). Pooja calculated and reconciled
    October, then had an updated file: the withdraw refused because payouts
    existed, and nothing on the screen could remove them. THE RULE: while
    only the machine has worked on an upload's policies it may be
    withdrawn; any act of a person keeps it. Fixtures are SYNTHETIC."""

    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin-m', password='x', role=models.Role.FINANCE)
        self.batch, self.policies = build_upload()

    def assertKept(self, needle):
        with self.assertRaises(batch_retire.RetireRefused) as ctx:
            batch_retire.retire(self.batch, actor=self.fin, reason='x')
        self.assertTrue(any(needle in b for b in ctx.exception.blockers),
                        ctx.exception.blockers)
        self.assertEqual(models.Policy.objects.count(), 3)
        self.assertTrue(models.IngestionBatch.objects.filter(
            pk=self.batch.pk).exists())
        self.assertFalse(models.AuditLog.objects.filter(
            action=batch_retire.AUDIT_ACTION).exists())

    def test_calculated_and_held_payouts_go_with_their_policies(self):
        make_calc_record(self.policies[0], net_payable='1960.00')
        make_calc_record(self.policies[1], net_payable='900.50')
        make_hold_record(self.policies[2])
        self.assertEqual(batch_retire.blockers(self.policies), [])
        before = batch_retire.retire(self.batch, actor=self.fin,
                                     reason='updated file')
        self.assertEqual(models.CommissionRecord.objects.count(), 0)
        self.assertEqual(models.Policy.objects.count(), 0)
        self.assertEqual(before['payouts'], 3)
        row = models.AuditLog.objects.get(action=batch_retire.AUDIT_ACTION)
        self.assertEqual(row.before_values['payouts_removed'], [
            {'policy_no': 'W-1', 'status': 'CALCULATED',
             'net_payable': '1960.00'},
            {'policy_no': 'W-2', 'status': 'CALCULATED',
             'net_payable': '900.50'},
            {'policy_no': 'W-3', 'status': 'HOLD', 'net_payable': None}])

    def test_the_outlook_counts_the_payouts_that_go(self):
        make_calc_record(self.policies[0])
        make_hold_record(self.policies[1])
        out = batch_retire.outlook(self.batch, self.fin)
        self.assertEqual((out['payouts'], out['blockers']), (2, []))

    def test_each_act_of_a_person_on_a_payout_keeps_the_upload(self):
        partner = self.policies[0].partner
        cases = {
            'sent for approval': {'current_step': models.APPROVAL_CHAIN[0]},
            'approved': {'status': models.CommissionStatus.APPROVED},
            'rejected': {'status': models.CommissionStatus.REJECTED},
        }
        for label, fields in cases.items():
            with self.subTest(label):
                rec = make_calc_record(self.policies[0])
                for k, v in fields.items():
                    setattr(rec, k, v)
                rec.save()
                self.assertKept('worked on by a person')
                rec.delete()
        with self.subTest('on a payout advice'):
            rec = make_calc_record(self.policies[0])
            rec.payout_batch = models.PayoutBatch.objects.create(
                month=JUL, partner=partner)
            rec.save()
            self.assertKept('worked on by a person')

    def test_a_held_part_on_a_payout_keeps_the_upload(self):
        rec = make_calc_record(self.policies[0])
        batch = models.PayoutBatch.objects.create(
            month=JUL, partner=self.policies[0].partner)
        models.CommissionHold.objects.create(
            record=rec, kind=models.HoldKind.RENEWAL_5050,
            status=models.HoldStatus.HELD, held_amount='100.00',
            hold_pct='50.00', batch=batch)
        self.assertKept('worked on by a person')

    def test_a_cancellation_keeps_the_upload(self):
        rec = make_calc_record(self.policies[1])
        models.PolicyCancellation.objects.create(
            policy=self.policies[1], commission_record=rec,
            cancelled_on=JUL,
            source=models.CancellationSource.CLOSURE_SHEET,
            recorded_by=self.fin)
        self.assertKept('cancellation is recorded on W-2')

    def test_a_fact_finance_confirmed_keeps_the_upload(self):
        make_calc_record(self.policies[2])
        pol = self.policies[2]
        pol.product_attributes = {policy_facts.ZERO_CONFIRMED: 'Pooja 1 Jul'}
        pol.save()
        self.policies = batch_retire.policies_of(self.batch)
        self.assertKept('Finance confirmed something on W-3')

    def test_a_platform_note_that_is_not_a_confirmed_fact_does_not(self):
        pol = self.policies[0]
        pol.product_attributes = {'Plan': 'Gold', 'concord:other': 'x'}
        pol.save()
        self.assertEqual(batch_retire.blockers(
            batch_retire.policies_of(self.batch)), [])

    def test_many_names_are_cut_to_five_and_counted(self):
        self.assertEqual(batch_retire._names(['A', 'B', 'A', 'C']), 'A, B, C')
        self.assertEqual(batch_retire._names(list('ABCDEFG')),
                         'A, B, C, D, E and 2 more')


class StatementsFirstThenTheUpload(TestCase):
    """A statement is checked only when it is uploaded and it covers every
    policy of its insurer in the month, so the upload never withdraws one.
    The refusal names it; withdrawing it on Reconcile opens the way."""

    def setUp(self):
        self.fin = models.User.objects.create_user(
            'fin-s', password='x', role=models.Role.FINANCE)
        (self.ins_a, _b, self.rec_a, self.rec_b, self.map_a,
         _mb) = two_insurer_book()
        self.batch = self.rec_a.policy.ingestion_batch
        self.run = models.ReconciliationRun.objects.create(
            cycle_month=JUL, original_filename='acme oct.xlsx',
            uploaded_by=self.fin)
        recon.reconcile_statement_sources(
            self.run, [('acme oct.xlsx', stmt('POL-A1', 10000, 2500),
                        self.map_a)],
            recon.scope_for_run(JUL, self.map_a))

    def test_the_refusal_names_the_statement_upload_to_withdraw_first(self):
        found = batch_retire.blockers(batch_retire.policies_of(self.batch))
        self.assertEqual(len(found), 1, found)
        self.assertIn('"acme oct.xlsx" (July 2026)', found[0])
        self.assertIn('Reconcile > Statement uploads', found[0])

    def test_a_matched_statement_row_alone_is_named_too(self):
        models.ReconciliationItem.objects.filter(run=self.run).delete()
        self.assertTrue(models.InsurerMisRow.objects.filter(
            run=self.run, matched_policy__isnull=False).exists())
        found = batch_retire.blockers(batch_retire.policies_of(self.batch))
        self.assertEqual(len(found), 1, found)
        self.assertIn('"acme oct.xlsx"', found[0])

    def test_after_the_statement_is_withdrawn_the_upload_goes(self):
        statement_withdraw.withdraw(self.run, actor=self.fin,
                                    reason='new policy file coming')
        before = batch_retire.retire(self.batch, actor=self.fin,
                                     reason='updated file')
        self.assertEqual(before['payouts'], 2)
        self.assertEqual(models.CommissionRecord.objects.count(), 0)
        self.assertEqual(models.Policy.objects.count(), 0)
