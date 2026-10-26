"""UPLOAD-MONTH-GUARD-1 (2026-10-06) - a policy issued after the month
ended is not that month's business.

FOUND on hosted the day finance first loaded a second month. The Business
Closure screen opens on July 2026; the August testing file was uploaded with
the selector still on July and consolidated - 152 policies, every one
issued in August, inside the July cycle. Every payout surface scopes on the
month alone, so the next July calculation would have priced them as July
business; and de-dup is global, so the same file under August came back all
duplicates. It took a database act to undo.

THE RULE. A row whose issue date falls after the last day of the month the
upload is for is HELD at staging, naming the month it belongs to. An
earlier date is not judged (late business is real; RELIST-GUARD-1 owns a
policy listed again) and a blank date proves nothing. The hold sits after
master resolution and before the identity check; re-check cannot free it.

Fixtures are SYNTHETIC.
"""
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase
from rest_framework.test import APITestCase

from core import ingestion, models, serializers
from core.tests_ingestion import (build_xlsx, make_template, row,
                                  seed_insurer, seed_partner)

JUL, AUG = date(2026, 7, 1), date(2026, 8, 1)
S = models.IngestionRowStatus


class MonthBase(TestCase):
    def setUp(self):
        seed_insurer()
        seed_partner()
        self.template = make_template(name='month guard layout')

    def _stage(self, rows, cycle):
        batch = models.IngestionBatch.objects.create(
            cycle_month=cycle, source=models.PolicySource.UPLOAD,
            source_template=self.template)
        ingestion.ingest_workbook(batch, build_xlsx(rows))
        return batch


class IssuedAfterTheMonthEnded(MonthBase):
    def test_an_august_policy_uploaded_for_july_is_held(self):
        batch = self._stage([row(issue='2026-08-12')], JUL)
        r = batch.rows.get()
        self.assertEqual(r.status, S.HELD)
        self.assertTrue(r.reason.startswith('UPLOAD-MONTH-GUARD-1'), r.reason)
        self.assertIn('issued 12 August 2026', r.reason)
        self.assertIn('after July 2026 ended', r.reason)
        self.assertIn('not July 2026 business', r.reason)
        self.assertIn('load this row under August 2026', r.reason)
        self.assertIn('the month is chosen at the top of the screen',
                      r.reason)
        self.assertIn('If the date is wrong, correct it in the file',
                      r.reason)
        # right for one stray row as well as a whole misfiled file
        self.assertNotIn('this file', r.reason)
        self.assertTrue(r.reason.endswith('Nothing from this row is loaded.'))
        self.assertLessEqual(len(r.reason), 500)
        self.assertEqual(ingestion.consolidate_batch(batch), 0)
        self.assertEqual(models.Policy.objects.count(), 0)

    def test_the_line_is_the_last_day_of_the_month(self):
        batch = self._stage([row('IN', issue='2026-07-31'),
                             row('OUT', issue='2026-08-01')], JUL)
        by_no = {r.policy_no: r.status for r in batch.rows.all()}
        self.assertEqual(by_no, {'IN': S.VALID, 'OUT': S.HELD})

    def test_the_year_turns_over(self):
        dec = self._stage([row('A', issue='2027-01-01')], date(2026, 12, 1))
        self.assertEqual(dec.rows.get().status, S.HELD)
        self.assertIn('load this row under January 2027',
                      dec.rows.get().reason)
        jan = self._stage([row('B', issue='2026-12-31')], date(2027, 1, 1))
        self.assertEqual(jan.rows.get().status, S.VALID)

    def test_the_whole_misfiled_file_loads_nothing(self):
        """The 2026-10-06 shape: the right file under the wrong month."""
        rows = [row('P%d' % i, issue='2026-08-%02d' % (i + 1))
                for i in range(6)]
        batch = self._stage(rows, JUL)
        self.assertEqual(
            set(batch.rows.values_list('status', flat=True)), {S.HELD})
        self.assertEqual(ingestion.consolidate_batch(batch), 0)
        self.assertEqual(models.Policy.objects.count(), 0)
        # ... and the same file under its own month loads whole.
        right = self._stage(rows, AUG)
        self.assertEqual(ingestion.consolidate_batch(right), 6)

    def test_a_month_given_as_text_is_read_the_same_way(self):
        """The ingest_workbook command builds the batch with an ISO string;
        the guard must hold the row, not fail the upload."""
        batch = self._stage([row(issue='2026-08-12')], '2026-07-01')
        r = batch.rows.get()
        self.assertEqual(r.status, S.HELD)
        self.assertIn('after July 2026 ended', r.reason)


class WhatIsNotJudged(MonthBase):
    def test_a_policy_issued_in_the_month(self):
        batch = self._stage([row(issue='2026-07-07')], JUL)
        self.assertEqual(batch.rows.get().status, S.VALID)

    def test_business_reported_late_is_still_loaded(self):
        """21 of the real July book's 190 policies are dated before July."""
        batch = self._stage([row(issue='2026-05-30')], JUL)
        self.assertEqual(batch.rows.get().status, S.VALID)

    def test_a_blank_date_proves_nothing(self):
        batch = self._stage([row(issue='')], JUL)
        self.assertEqual(batch.rows.get().status, S.VALID)


class WhereItSitsInTheOrder(MonthBase):
    def test_an_unknown_name_still_says_so_and_stays_in_the_rollup(self):
        batch = self._stage(
            [row(issue='2026-08-12', partner='Nobody Knows LLP')], JUL)
        r = batch.rows.get()
        self.assertEqual(r.status, S.HELD)
        self.assertIn('Unresolved partner', r.reason)
        self.assertEqual(ingestion.unresolved_masters(batch)['partners'],
                         [{'name': 'Nobody Knows LLP', 'rows': 1}])

    def test_resolving_the_name_does_not_free_the_row(self):
        batch = self._stage(
            [row(issue='2026-08-12', partner='Nobody Knows LLP')], JUL)
        seed_partner('Nobody Knows LLP')
        ingestion.revalidate_batch(batch)
        r = batch.rows.get()
        self.assertEqual(r.status, S.HELD)
        self.assertTrue(r.reason.startswith('UPLOAD-MONTH-GUARD-1'), r.reason)
        # held on the month, not on a name: out of the onboarding lists
        # RECALIBRATED (IN-HOUSE-TAG-1, 2026-10-26): the rollup gained an
        # 'in_house' list; empty here, so nothing else changes.
        self.assertEqual(ingestion.unresolved_masters(batch),
                         {'insurers': [], 'partners': [],
                          'in_house': []})

    def test_re_check_holds_it_again(self):
        batch = self._stage([row(issue='2026-08-12')], JUL)
        ingestion.revalidate_batch(batch)
        self.assertEqual(batch.rows.get().status, S.HELD)
        self.assertEqual(ingestion.consolidate_batch(batch), 0)

    def test_it_is_never_called_a_duplicate_of_itself(self):
        """Loaded rightly under August, then the same file under July: the
        July rows say WRONG MONTH, not 'duplicate' - the file is misfiled
        whether or not its policies are already in."""
        right = self._stage([row(issue='2026-08-12')], AUG)
        self.assertEqual(ingestion.consolidate_batch(right), 1)
        wrong = self._stage([row(issue='2026-08-12')], JUL)
        r = wrong.rows.get()
        self.assertEqual(r.status, S.HELD)
        self.assertTrue(r.reason.startswith('UPLOAD-MONTH-GUARD-1'), r.reason)


class TheScreenIsToldInNumbers(MonthBase):
    def test_month_check_counts_every_row_against_the_month(self):
        batch = self._stage([
            row('A', issue='2026-07-07'),
            row('B', issue='2026-06-30'),
            row('C', issue='2026-08-12'),
            row('D', issue='2026-08-20'),
            row('E', issue='2026-09-01'),
            row('F', issue=''),
            row('G', issue='2026-08-03', partner='Nobody Knows LLP'),
        ], JUL)
        self.assertEqual(ingestion.month_check(batch), {
            'in_month': 1, 'earlier': 1, 'later': 4, 'undated': 1,
            'later_months': [{'month': '2026-08-01', 'rows': 3},
                             {'month': '2026-09-01', 'rows': 1}]})

    def test_a_clean_month_reports_nothing_later(self):
        batch = self._stage([row('A', issue='2026-07-07'),
                             row('B', issue='2026-07-09')], JUL)
        check = ingestion.month_check(batch)
        self.assertEqual((check['in_month'], check['later']), (2, 0))
        self.assertEqual(check['later_months'], [])

    def test_the_batch_detail_carries_it(self):
        batch = self._stage([row(issue='2026-08-12')], JUL)
        data = serializers.IngestionBatchDetailSerializer(batch).data
        self.assertEqual(data['month_check']['later'], 1)
        self.assertEqual(data['month_check']['later_months'],
                         [{'month': '2026-08-01', 'rows': 1}])


class TheUploadAnswersWithIt(APITestCase):
    """The message at the top of the screen is built from the upload's own
    answer - it must carry the month check, not wait for the detail."""

    def test_the_upload_response_carries_the_month_check(self):
        seed_insurer()
        seed_partner()
        template = make_template(name='month guard api layout')
        ops = models.User.objects.create_user(
            'ops-month', password='x', role=models.Role.OPERATIONS)
        self.client.force_authenticate(ops)
        buf = build_xlsx([row('A', issue='2026-08-12'),
                          row('B', issue='2026-08-14'),
                          row('C', issue='2026-07-30')])
        upload = SimpleUploadedFile(
            'august.xlsx', buf.getvalue(),
            content_type='application/vnd.openxmlformats-officedocument.'
                         'spreadsheetml.sheet')
        resp = self.client.post('/api/ingestion/upload/', {
            'file': upload, 'template': template.name,
            'cycle_month': '2026-07'}, format='multipart')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['counts']['HELD'], 2)
        self.assertEqual(resp.data['counts']['VALID'], 1)
        self.assertEqual(resp.data['month_check'], {
            'in_month': 1, 'earlier': 0, 'later': 2, 'undated': 0,
            'later_months': [{'month': '2026-08-01', 'rows': 2}]})
