"""STMT-ROWS-VIEW-1: the month's statement uploads and their rows.

Each row's result is derived from its STORED status (never re-decided) and
gets a plain sentence; the stored reason text is untouched. The list's
result: Failed, Nothing read, Some rows not read, Reconciled, No statement.

Fixtures are SYNTHETIC.
"""
import json
from datetime import datetime, timezone as dt_tz

from rest_framework.test import APITestCase

from core import models, recon, statement_rows
from core.tests_recon import build_mis_xlsx, make_calc_record, make_policy
from core.tests_recon_scope import JUL, stmt, two_insurer_book

R = models.StatementRowResult
HEAD = ('Policy Number', 'Premium', 'Incoming Commission')


class Base(APITestCase):

    def setUp(self):
        (self.ins_a, _b, self.rec, _rb, self.map_a, _mb) = two_insurer_book()
        self.ops = models.User.objects.create_user(
            'ops-r', password='x', role=models.Role.OPERATIONS)

    def upload(self, files):
        run = models.ReconciliationRun.objects.create(
            cycle_month=JUL, original_filename='; '.join(f for f, _w in files),
            uploaded_by=self.ops)
        recon.reconcile_statement_sources(
            run, [(f, w, self.map_a) for f, w in files],
            recon.scope_for_run(JUL, self.map_a))
        return run


class RowsTests(Base):

    def setUp(self):
        super().setUp()
        # A second record of the insurer, so two differing rows naming it
        # conflict (rows only conflict over a real record).
        make_calc_record(make_policy(
            self.rec.policy.partner, self.ins_a, policy_no='POL-Z9',
            net_premium='700.00', batch=self.rec.policy.ingestion_batch))
        self.run = self.upload([
            ('w1.xlsx', build_mis_xlsx([
                ('POL-A1', 10000, 2500),        # matched
                ('POL-X1', 500, 50),            # no record
                ('', 14500, 2550),              # total line
                ('POL-X2', 'N/A', 10),          # unreadable premium
                ('POL-X1', 500, 50),            # repeat of row 3
            ], headers=HEAD)),
            ('w2.xlsx', build_mis_xlsx([
                ('POL-Z9', 700, 70),            # conflicting pair
                ('POL-Z9', 800, 80),
            ], headers=HEAD)),
        ])
        self.rows = {(r['file'], r['row']): r for r in statement_rows.rows_for(self.run)}

    def test_each_row_gets_its_result_and_sentence(self):
        r = self.rows[('w1.xlsx', 2)]
        self.assertEqual(r['result'], R.MATCHED)
        self.assertEqual(r['reason'], 'Paired with policy POL-A1.')
        self.assertEqual(r['record_id'], self.rec.pk)
        self.assertEqual(self.rows[('w1.xlsx', 3)]['result'], R.NO_RECORD)
        self.assertIn('No priced record for July 2026 has policy POL-X1 with '
                      'Acme General Insurance Ltd.', self.rows[('w1.xlsx', 3)]['reason'])
        self.assertEqual(self.rows[('w1.xlsx', 4)]['result'], R.TOTAL_LINE)
        self.assertEqual(self.rows[('w1.xlsx', 5)]['result'], R.UNREAD)
        self.assertEqual(self.rows[('w1.xlsx', 5)]['reason'],
                         "The premium in this row ('N/A') could not be read as an amount.")
        self.assertEqual(self.rows[('w1.xlsx', 6)]['result'], R.REPEATED)
        self.assertEqual(self.rows[('w1.xlsx', 6)]['reason'],
                         'The same as row 3 of w1.xlsx of this upload - counted once.')
        z = self.rows[('w2.xlsx', 2)]
        self.assertEqual(z['result'], R.CONFLICTING)
        self.assertTrue(z['reason'].startswith(
            'Row 2 of w2.xlsx and row 3 of w2.xlsx both name policy POL-Z9'), z['reason'])

    def test_the_stored_reasons_are_not_rewritten(self):
        stored = set(self.run.mis_rows.values_list('reason', flat=True))
        self.assertIn(recon.NO_POLICY_REASON, stored)
        self.assertTrue(any(s.startswith('Unparseable amount(s)') for s in stored))

    def test_the_list_counts_and_result(self):
        s = statement_rows.summary(self.run)
        self.assertEqual(s['result'], 'SOME_NOT_READ')
        self.assertEqual(s['files'], ['w1.xlsx', 'w2.xlsx'])
        self.assertEqual(s['insurers'], ['Acme General Insurance Ltd'])
        self.assertEqual(s['uploaded_by'], 'ops-r')
        self.assertEqual(s['row_counts'][R.MATCHED], 1)
        self.assertEqual(s['row_counts'][R.CONFLICTING], 2)
        self.assertEqual(s['records']['matched'], 1)


class ResultTests(Base):

    def test_reconciled_nothing_read_failed_and_no_statement(self):
        clean = self.upload([('ok.xlsx', stmt('POL-A1', 10000, 2500))])
        self.assertEqual(statement_rows.summary(clean)['result'], 'RECONCILED')
        blank = self.upload([('blank.xlsx', build_mis_xlsx(
            [('', 1, 1), ('', 2, 2)], headers=HEAD))])
        self.assertEqual(statement_rows.summary(blank)['result'], 'NOTHING_READ')
        failed = models.ReconciliationRun.objects.create(
            cycle_month=JUL, original_filename='bad.xlsx',
            status=models.ReconciliationRunStatus.FAILED,
            notes='Failed: no policy number column')
        self.assertEqual(statement_rows.summary(failed)['result'], 'FAILED')

    def test_a_no_statement_record_has_no_rows_and_its_sentence(self):
        run, _ = recon.record_no_statement(JUL, self.ins_a, self.ops, 'not sent')
        d = statement_rows.detail(run)
        self.assertEqual(d['upload']['result'], 'NO_STATEMENT')
        self.assertEqual(d['rows'], [])
        self.assertEqual(d['no_statement']['insurer'], 'Acme General Insurance Ltd')
        self.assertEqual((d['no_statement']['held'], d['no_statement']['note']),
                         (1, 'not sent'))

    def test_unread_wording_for_size_and_insurer(self):
        class Row:
            reason = 'Amount premium out of range (max 12 integer digits): 1234567890123.00.'
        self.assertEqual(statement_rows._unread_reason(Row),
                         'The premium (1234567890123.00) is larger than any real '
                         'policy - check the column.')
        Row.reason = "Unresolved insurer 'Chola MS' - add it to the insurer master or an alias, then re-run."
        self.assertEqual(statement_rows._unread_reason(Row),
                         "The insurer 'Chola MS' is not in the insurer master. Add it, "
                         'or map this spelling to an insurer, then upload again.')


class RouteTests(Base):

    def test_viewer_reads_the_list_and_an_upload(self):
        run = self.upload([('ok.xlsx', stmt('POL-A1', 10000, 2500))])
        self.client.force_authenticate(models.User.objects.create_user(
            'v-r', password='x', role=models.Role.VIEWER))
        lst = self.client.get('/api/recon/uploads/?month=2026-07')
        self.assertEqual(lst.status_code, 200)
        self.assertEqual([u['id'] for u in lst.data['uploads']], [run.pk])
        self.assertEqual(lst.data['rows'], 1)
        one = self.client.get('/api/recon/uploads/%d/' % run.pk)
        self.assertEqual(one.data['rows'][0]['result'], R.MATCHED)
        self.assertEqual(self.client.get('/api/recon/uploads/?month=x').status_code, 400)
        self.assertEqual(self.client.get('/api/recon/uploads/999999/').status_code, 404)


class IndiaTimeTests(Base):
    """UPLOAD-TIME-UTC-1: an upload's time goes out in India time, as the
    approvals / ledger / payouts timelines send theirs. Read from the JSON
    the screen gets: an upload at 08:17 UTC is 13:47 IST, and the list
    used to say 08:17."""

    def _at(self, run, utc):
        models.ReconciliationRun.objects.filter(pk=run.pk).update(created_at=utc)
        run.refresh_from_db()
        return run

    def _get(self, url):
        self.client.force_authenticate(self.ops)
        return json.loads(self.client.get(url).content)

    def test_the_list_and_the_drawer_send_india_time(self):
        run = self._at(self.upload([('ok.xlsx', stmt('POL-A1', 10000, 2500))]),
                       datetime(2026, 11, 20, 8, 17, 30, tzinfo=dt_tz.utc))
        lst = self._get('/api/recon/uploads/?month=2026-07')
        self.assertEqual(lst['uploads'][0]['uploaded_at'], '2026-11-20T13:47:30+05:30')
        one = self._get('/api/recon/uploads/%d/' % run.pk)
        self.assertEqual(one['upload']['uploaded_at'], '2026-11-20T13:47:30+05:30')

    def test_a_no_statement_record_sends_india_time_past_midnight(self):
        run, _ = recon.record_no_statement(JUL, self.ins_a, self.ops, 'not sent')
        # 20:00 UTC is 01:30 the NEXT day in India - the date moves too.
        run = self._at(run, datetime(2026, 11, 20, 20, 0, tzinfo=dt_tz.utc))
        d = self._get('/api/recon/uploads/%d/' % run.pk)
        self.assertEqual(d['no_statement']['at'], '2026-11-21T01:30:00+05:30')
        self.assertEqual(d['upload']['uploaded_at'], '2026-11-21T01:30:00+05:30')
