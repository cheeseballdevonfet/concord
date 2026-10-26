"""STMT-WITHDRAW-1: withdraw your own upload.

A statement upload (a ReconciliationRun) is undone record by record: its
item goes; a hold it superseded is reopened; a later upload of the month
stands; with nothing earlier the record is unchecked again; the insurer's
figure goes back to the standing result's. Refused in full when Finance
released one of its holds, a record is on a payout advice, a later month
checked a record again, or an approval was recorded after it. The person
who uploaded it may withdraw it; Finance / Admin may withdraw anyone's.
The same uploader rule now covers a policy file (batch_retire).

Fixtures are SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APITestCase

from core import batch_retire, models, recon, statement_withdraw
from core.tests_recon import make_calc_record, make_policy
from core.tests_recon_scope import JUL, stmt, two_insurer_book

AUG = date(2026, 8, 1)
H = models.HoldState


def user(name, role):
    return models.User.objects.create_user(name, password='x', role=role)


class Base(APITestCase):

    def setUp(self):
        (self.ins_a, _b, self.rec, _rb, self.map_a, _mb) = two_insurer_book()
        self.ops = user('ops-w', models.Role.OPERATIONS)
        self.ops2 = user('ops2-w', models.Role.OPERATIONS)
        self.fin = user('fin-w', models.Role.FINANCE)

    def upload(self, wb, cycle=JUL, by=None, name='acme.xlsx'):
        run = models.ReconciliationRun.objects.create(
            cycle_month=cycle, original_filename=name, uploaded_by=by or self.ops)
        recon.reconcile_statement_sources(
            run, [(name, wb, self.map_a)], recon.scope_for_run(cycle, self.map_a))
        return run

    def items(self):
        return list(self.rec.reconciliations.order_by('created_at', 'id'))


class UndoTests(Base):

    def test_the_only_upload_leaves_the_record_unchecked(self):
        run = self.upload(stmt('POL-A1', 10000, 2500))
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.incoming_commission, Decimal('2500.00'))
        self.assertEqual(statement_withdraw.outlook(run, self.ops)['back_to_unchecked'], 1)
        before = statement_withdraw.withdraw(run, actor=self.ops, reason='wrong insurer')
        self.rec.refresh_from_db()
        self.assertEqual(self.items(), [])
        self.assertIsNone(self.rec.incoming_commission)
        self.assertFalse(models.ReconciliationRun.objects.filter(pk=run.pk).exists())
        self.assertFalse(models.InsurerMisRow.objects.filter(run_id=run.pk).exists())
        self.assertTrue(before['by_uploader'])
        log = models.AuditLog.objects.get(action=statement_withdraw.AUDIT_ACTION)
        self.assertEqual(log.before_values['reason'], 'wrong insurer')
        self.assertEqual(log.before_values['touched'][0]['went_back_to'],
                         'back_to_unchecked')
        self.assertEqual(log.before_values['touched'][0]['incoming_before'], '2500.00')

    def test_a_hold_it_superseded_is_reopened(self):
        first = self.upload(stmt('OTHER', 1, 1), name='w1.xlsx')     # A1 not found
        second = self.upload(stmt('POL-A1', 10000, 2500), name='w2.xlsx')
        held, matched = self.items()
        self.assertEqual(held.hold_state, H.SUPERSEDED)
        self.assertEqual(statement_withdraw.outlook(second, self.ops)['back_to_earlier_hold'], 1)
        statement_withdraw.withdraw(second, actor=self.ops, reason='duplicate')
        held.refresh_from_db()
        self.assertEqual(held.hold_state, H.OPEN)
        self.assertEqual(self.items(), [held])
        self.rec.refresh_from_db()
        self.assertIsNone(self.rec.incoming_commission)
        self.assertTrue(models.ReconciliationRun.objects.filter(pk=first.pk).exists())

    def test_a_later_upload_of_the_month_stands(self):
        first = self.upload(stmt('POL-A1', 10000, 2500), name='w1.xlsx')
        self.upload(stmt('POL-A1', 10000, 2600), name='w2.xlsx')
        self.assertEqual(statement_withdraw.outlook(first, self.ops)['later_upload_stands'], 1)
        statement_withdraw.withdraw(first, actor=self.ops, reason='superseded file')
        self.assertEqual(len(self.items()), 1)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.incoming_commission, Decimal('2600.00'))

    def test_an_earlier_match_stands_again(self):
        self.upload(stmt('POL-A1', 10000, 2500), name='w1.xlsx')
        second = self.upload(stmt('OTHER', 1, 1), name='w2.xlsx')   # A1 not found
        self.assertEqual(statement_withdraw.outlook(second, self.ops)['back_to_earlier_match'], 1)
        statement_withdraw.withdraw(second, actor=self.ops, reason='wrong file')
        (only,) = self.items()
        self.assertEqual(only.match_result, models.MatchResult.MATCHED)
        self.rec.refresh_from_db()
        self.assertEqual(self.rec.incoming_commission, Decimal('2500.00'))

    def test_a_no_statement_record_is_withdrawn_the_same_way(self):
        run, _ = recon.record_no_statement(JUL, self.ins_a, self.ops, 'not sent')
        out = statement_withdraw.outlook(run, self.ops)
        self.assertEqual((out['kind'], out['records'], out['files']), ('no_statement', 1, 0))
        statement_withdraw.withdraw(run, actor=self.ops, reason='it came after all')
        self.assertEqual(self.items(), [])

    def test_a_failed_upload_just_goes(self):
        run = models.ReconciliationRun.objects.create(
            cycle_month=JUL, original_filename='bad.xlsx', uploaded_by=self.ops,
            status=models.ReconciliationRunStatus.FAILED)
        self.assertEqual(statement_withdraw.outlook(run, self.ops)['records'], 0)
        statement_withdraw.withdraw(run, actor=self.ops, reason='failed')
        self.assertFalse(models.ReconciliationRun.objects.filter(pk=run.pk).exists())


class RefusalTests(Base):

    def assertRefusedUnchanged(self, run, phrase):
        n_items = models.ReconciliationItem.objects.count()
        with self.assertRaises(statement_withdraw.WithdrawRefused) as cm:
            statement_withdraw.withdraw(run, actor=self.fin, reason='x')
        self.assertTrue(any(phrase in b for b in cm.exception.blockers), cm.exception.blockers)
        self.assertTrue(models.ReconciliationRun.objects.filter(pk=run.pk).exists())
        self.assertEqual(models.ReconciliationItem.objects.count(), n_items)

    def test_a_released_hold_refuses(self):
        run = self.upload(stmt('OTHER', 1, 1))
        recon.release_hold(self.items()[0], self.fin, note='pay anyway')
        self.assertRefusedUnchanged(run, 'Finance released the hold')

    def test_a_record_on_a_payout_advice_refuses(self):
        run = self.upload(stmt('POL-A1', 10000, 2500))
        self.rec.payout_batch = models.PayoutBatch.objects.create(
            month=JUL, partner=self.rec.policy.partner,
            status=models.PayoutBatchStatus.GENERATED,
            total_gross_referral=Decimal('1.00'), total_gst=Decimal('0.00'),
            total_tds=Decimal('0.00'), total_net_payable=Decimal('1.00'))
        self.rec.save(update_fields=['payout_batch'])
        self.assertRefusedUnchanged(run, 'on a payout advice')

    def test_a_later_month_checking_it_again_refuses(self):
        run = self.upload(stmt('OTHER', 1, 1))            # A1 held in July
        self.upload(stmt('OTHER', 1, 1), cycle=AUG)       # carried, checked again
        self.assertRefusedUnchanged(run, 'later month')

    def test_an_approval_after_the_upload_refuses(self):
        run = self.upload(stmt('POL-A1', 10000, 2500))
        models.Approval.objects.create(
            policy=self.rec.policy, step=models.ApprovalStep.OPERATIONS,
            actor=self.ops2, decision=models.ApprovalDecision.APPROVE)
        self.assertRefusedUnchanged(run, 'approval decision')

    def test_every_blocker_is_listed(self):
        run = self.upload(stmt('OTHER', 1, 1))
        recon.release_hold(self.items()[0], self.fin, note='pay')
        models.Approval.objects.create(
            policy=self.rec.policy, step=models.ApprovalStep.OPERATIONS,
            actor=self.ops2, decision=models.ApprovalDecision.APPROVE)
        self.assertEqual(len(statement_withdraw.outlook(run, self.fin)['blockers']), 2)


class RouteTests(Base):

    def test_the_uploader_withdraws_their_own(self):
        run = self.upload(stmt('POL-A1', 10000, 2500), by=self.ops)
        self.client.force_authenticate(self.ops)
        out = self.client.get('/api/recon/runs/%d/withdraw/' % run.pk).data
        self.assertTrue(out['can'] and out['by_you'])
        resp = self.client.post('/api/recon/runs/%d/withdraw/' % run.pk,
                                {'reason': 'wrong file'}, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['records']['back_to_unchecked'], 1)

    def test_another_operations_user_may_not(self):
        run = self.upload(stmt('POL-A1', 10000, 2500), by=self.ops)
        self.client.force_authenticate(self.ops2)
        self.assertFalse(self.client.get('/api/recon/runs/%d/withdraw/' % run.pk).data['can'])
        resp = self.client.post('/api/recon/runs/%d/withdraw/' % run.pk,
                                {'reason': 'x'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(models.ReconciliationRun.objects.filter(pk=run.pk).exists())

    def test_finance_withdraws_anyones_and_a_reason_is_required(self):
        run = self.upload(stmt('POL-A1', 10000, 2500), by=self.ops)
        self.client.force_authenticate(self.fin)
        self.assertEqual(self.client.post('/api/recon/runs/%d/withdraw/' % run.pk,
                                          {'reason': ' '}, format='json').status_code, 400)
        self.assertEqual(self.client.post('/api/recon/runs/%d/withdraw/' % run.pk,
                                          {'reason': 'wrong'}, format='json').status_code, 200)

    def test_a_refusal_is_a_409_with_every_blocker(self):
        run = self.upload(stmt('OTHER', 1, 1), by=self.ops)
        recon.release_hold(self.items()[0], self.fin, note='pay')
        self.client.force_authenticate(self.fin)
        resp = self.client.post('/api/recon/runs/%d/withdraw/' % run.pk,
                                {'reason': 'x'}, format='json')
        self.assertEqual(resp.status_code, 409)
        self.assertEqual(len(resp.data['blockers']), 1)


class PolicyFileUploaderTests(APITestCase):

    def setUp(self):
        self.ops = user('ops-pf', models.Role.OPERATIONS)
        self.ops2 = user('ops2-pf', models.Role.OPERATIONS)
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            original_filename='sept.xlsx', uploaded_by=self.ops,
            status=models.IngestionBatchStatus.VALIDATED)

    def test_the_uploader_may_withdraw_their_own_policy_file(self):
        self.assertTrue(batch_retire.can_retire(self.ops, self.batch))
        self.assertFalse(batch_retire.can_retire(self.ops2, self.batch))
        self.assertFalse(batch_retire.can_retire(self.ops))      # role level
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/ingestion/batches/%d/retire/' % self.batch.pk,
                                {'reason': 'wrong month'}, format='json')
        self.assertEqual(resp.status_code, 200, resp.data)
        log = models.AuditLog.objects.get(action=batch_retire.AUDIT_ACTION)
        self.assertTrue(log.before_values['by_uploader'])
        self.assertEqual(log.before_values['uploaded_by'], 'ops-pf')

    def test_someone_else_in_operations_may_not(self):
        self.client.force_authenticate(self.ops2)
        resp = self.client.post('/api/ingestion/batches/%d/retire/' % self.batch.pk,
                                {'reason': 'x'}, format='json')
        self.assertEqual(resp.status_code, 403)
        self.assertTrue(models.IngestionBatch.objects.filter(pk=self.batch.pk).exists())

    def test_the_users_screen_says_the_uploader_may_withdraw_their_own(self):
        from core import users
        caps = {c['key']: c for g in users.permission_matrix()['groups']
                for c in g['capabilities']}
        self.assertIn('the person who uploaded it may also withdraw their own',
                      caps['closure_withdraw']['note'])

    def test_the_outlook_says_who_uploaded_it(self):
        out = batch_retire.outlook(self.batch, self.ops)
        self.assertTrue(out['can'] and out['by_you'])
        self.assertEqual(out['uploaded_by'], 'ops-pf')
        self.assertFalse(batch_retire.outlook(self.batch, self.ops2)['can'])
