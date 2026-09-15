"""RECON-NOSTMT-1 (s109 follow-on 12) - an insurer that sends no statement.
Runs in the preship gate.

THE DEFECT (measured on a sandbox payout rehearsal of the real July cycle):
a record whose insurer sent no statement has no reconciliation item, and
the pay point refuses its partner's WHOLE payout until every member was
evaluated. Nothing could clear it - there was no hold to release. 17 July
records sat there and blocked five partners' payouts outright, XLNC's 90
records on 14 of them.

THE RULE: Operations records that the statement did not arrive; the
insurer's waiting records go NOT_FOUND and HELD, worded as what happened;
Finance releases each (or keeps it held). Recording pays nothing. Refused
when the note is blank, when the insurer DID send a statement this cycle,
or when nothing of it is waiting.

Fixtures are SYNTHETIC; no client data. Seam (a) untouched.
"""
from unittest import mock

from rest_framework.test import APITestCase
from django.test import TestCase

from core import invoices, models, recon
from core.tests_recon_scope import JUL, stmt, two_insurer_book


def _user(name, role):
    return models.User.objects.create_user(name, password='x', role=role,
                                           first_name='Ops', last_name='Person')


class RecordNoStatementTests(TestCase):

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(
            run, stmt('POL-A1', 10000, 2500),
            recon.scope_for_run(JUL, self.map_a), mapping=self.map_a)
        self.ops = _user('ops1', models.Role.OPERATIONS)
        self.fin = _user('fin1', models.Role.FINANCE)

    def test_the_waiting_insurer_is_listed_and_the_covered_one_is_not(self):
        rows = recon.uncovered_by_insurer(JUL)
        self.assertEqual([(r['insurer'], r['records'], str(r['net_payable']),
                           r['has_statement']) for r in rows],
                         [('Beta Assurance Company Ltd', 1, '900.00', False)])

    def test_recording_holds_every_waiting_record_with_the_reason(self):
        run, report = recon.record_no_statement(
            JUL, self.ins_b, self.ops, 'Chased Beta on 12 Aug, no reply.')
        self.assertEqual(run.original_filename,
                         'NO STATEMENT RECEIVED - Beta Assurance Company Ltd')
        self.assertEqual(run.status, models.ReconciliationRunStatus.RECONCILED)
        self.assertEqual((report['total'], report['not_found'],
                          report['on_hold'], report['matched']), (1, 1, 1, 0))
        item = self.rec_b.reconciliations.get()
        self.assertEqual(item.match_result, models.MatchResult.NOT_FOUND)
        self.assertEqual(item.hold_state, models.HoldState.OPEN)
        self.assertIn('No statement received from Beta Assurance Company Ltd',
                      item.hold_reason)
        self.assertIn('"Chased Beta on 12 Aug, no reply". Release',
                      item.hold_reason)
        self.assertIn('Ops Person', item.hold_reason)
        audit = models.AuditLog.objects.get(action=recon.RUN_AUDIT_ACTION,
                                            entity_id=str(run.pk))
        self.assertEqual(audit.after_values['notes'],
                         'Chased Beta on 12 Aug, no reply.')
        self.assertEqual(audit.actor, self.ops)
        # Insurer A's verdict is not touched.
        self.assertEqual(self.rec_a.reconciliations.count(), 1)
        self.assertEqual(recon.uncovered_by_insurer(JUL), [])

    def test_recording_pays_nothing_until_finance_releases(self):
        partner = self.rec_a.policy.partner
        with mock.patch.object(invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                               False):
            with self.assertRaises(ValueError) as before:
                invoices.generate_batch(JUL, partner.id)
            self.assertIn('never evaluated', str(before.exception))
            recon.record_no_statement(JUL, self.ins_b, self.ops, 'No file.')
            self.assertIsNone(invoices.unreconciled_note(
                JUL, records=[self.rec_a, self.rec_b]))
            payable, held = invoices._split(
                invoices._partner_records(JUL, partner.id))
            self.assertNotIn(self.rec_b.pk, {r.pk for r in payable})
            recon.release_hold(self.rec_b.reconciliations.get(), self.fin,
                               note='Paying without the Beta statement.')
            detail = invoices.generate_batch(JUL, partner.id)
        self.assertIsNotNone(detail['batch_id'])
        members = set(models.CommissionRecord.objects.filter(
            payout_batch_id=detail['batch_id']).values_list('pk', flat=True))
        self.assertEqual(members, {self.rec_a.pk, self.rec_b.pk})

    def test_a_blank_or_long_note_is_refused(self):
        for note in ('', '   ', 'x' * 301):
            with self.assertRaises(ValueError):
                recon.record_no_statement(JUL, self.ins_b, self.ops, note)
        self.assertFalse(models.ReconciliationRun.objects.filter(
            original_filename__startswith='NO STATEMENT').exists())

    def test_an_insurer_that_sent_a_statement_is_refused(self):
        with self.assertRaises(ValueError) as ctx:
            recon.record_no_statement(JUL, self.ins_a, self.ops, 'No file.')
        self.assertIn('did send a statement', str(ctx.exception))

    def test_nothing_waiting_is_refused(self):
        recon.record_no_statement(JUL, self.ins_b, self.ops, 'No file.')
        with self.assertRaises(ValueError) as ctx:
            recon.record_no_statement(JUL, self.ins_b, self.ops, 'Again.')
        self.assertIn('Nothing of', str(ctx.exception))

    def test_a_viewer_may_not_record(self):
        viewer = _user('viewer1', models.Role.VIEWER)
        with self.assertRaises(PermissionError):
            recon.record_no_statement(JUL, self.ins_b, viewer, 'No file.')

    def test_a_statement_arriving_later_supersedes_the_hold(self):
        recon.record_no_statement(JUL, self.ins_b, self.ops, 'No file.')
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(
            run, stmt('POL-B1', 5000, 1200),
            recon.scope_for_run(JUL, self.map_b), mapping=self.map_b)
        latest = self.rec_b.reconciliations.order_by('-id').first()
        self.assertEqual(latest.match_result, models.MatchResult.MATCHED)
        self.assertEqual(self.rec_b.reconciliations.filter(
            hold_state=models.HoldState.OPEN).count(), 0)


class StandingVerdictTests(APITestCase):
    """RECON-VIEW-1: the cycle's standing verdicts span every run. The
    screen showed only the LATEST run - with per-insurer runs that is one
    insurer's slice (Magma's empty run, for the whole of July)."""

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()
        self.ops = _user('ops3', models.Role.OPERATIONS)
        first = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(
            first, stmt('POL-A1', 10000, 2500),
            recon.scope_for_run(JUL, self.map_a), mapping=self.map_a)
        # A later run for the OTHER insurer, then a re-run of the first.
        recon.record_no_statement(JUL, self.ins_b, self.ops, 'No file')
        again = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(
            again, stmt('POL-A1', 10001, 2500),
            recon.scope_for_run(JUL, self.map_a), mapping=self.map_a)

    def test_every_record_appears_once_with_its_latest_verdict(self):
        items, counts = recon.standing_items(JUL)
        self.assertEqual(
            [(i.commission_record_id, i.match_result) for i in items],
            [(self.rec_a.pk, models.MatchResult.MISMATCH),
             (self.rec_b.pk, models.MatchResult.NOT_FOUND)])
        self.assertEqual(counts, {'MATCHED': 0, 'MISMATCH': 1, 'NOT_FOUND': 1,
                                  'total': 2, 'on_hold': 2})

    def test_the_api_returns_the_standing_view(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.get('/api/recon/standing/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['runs'], 3)
        self.assertEqual(resp.data['item_counts']['total'], 2)
        self.assertEqual(sorted(i['policy_no'] for i in resp.data['items']),
                         ['POL-A1', 'POL-B1'])
        # The run list's newest run alone carries ONE of the two records.
        latest = models.ReconciliationRun.objects.order_by('-id').first()
        self.assertEqual(latest.item_counts()['total'], 1)
        self.assertEqual(self.client.get(
            '/api/recon/standing/').status_code, 400)


class NoStatementApiTests(APITestCase):

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()
        self.ops = _user('ops2', models.Role.OPERATIONS)

    def test_get_lists_waiting_insurers_and_the_gate(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.get('/api/recon/no-statement/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        self.assertTrue(resp.data['can_record'])
        self.assertEqual(sorted(r['insurer'] for r in resp.data['results']),
                         ['Acme General Insurance Ltd',
                          'Beta Assurance Company Ltd'])
        self.assertEqual(resp.data['results'][0]['net_payable'], '1960.00')

    def test_post_records_and_a_viewer_is_forbidden(self):
        viewer = _user('viewer2', models.Role.VIEWER)
        self.client.force_authenticate(viewer)
        body = {'cycle_month': '2026-07', 'insurer_id': self.ins_b.pk,
                'note': 'No file.'}
        self.assertEqual(self.client.get(
            '/api/recon/no-statement/?cycle=2026-07').data['can_record'],
            False)
        self.assertEqual(self.client.post('/api/recon/no-statement/', body,
                                          format='json').status_code, 403)
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/recon/no-statement/', body,
                                format='json')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['report']['on_hold'], 1)
        again = self.client.post('/api/recon/no-statement/', body,
                                 format='json')
        self.assertEqual(again.status_code, 400)
        self.assertIn('Nothing of', again.data['detail'])
        blank = self.client.post('/api/recon/no-statement/', dict(
            body, insurer_id=self.ins_a.pk, note=''), format='json')
        self.assertEqual(blank.status_code, 400)
