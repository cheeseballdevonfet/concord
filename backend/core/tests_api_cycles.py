"""OPEN-ON-MONTH-1: the month the app opens on. Runs in the preship gate.

The shell used to open on a pinned July 2026 (AUD-E2E-008 kept the pin so
the app would never open on an EMPTY month). GET /api/cycles/ reports the
cycles that hold a book; the shell opens on `latest`. These tests pin both
halves: the app follows the data, and the old reason still holds - a book
still mid-ingest, or a mis-keyed future month, never becomes the opening
month.

Fixtures are SYNTHETIC; nothing imports engine.py (seam (a)); nothing is
sent (seam (b)).
"""
from datetime import date

from django.test import TestCase
from rest_framework.test import APITestCase

from core import dashboard, models
from core.tests_recon import make_insurer, make_partner, make_policy

JUL = date(2026, 7, 1)
OCT = date(2026, 10, 1)
NOV = date(2026, 11, 1)
TODAY = date(2026, 12, 7)


def _batch(month, status=models.IngestionBatchStatus.CONSOLIDATED):
    return models.IngestionBatch.objects.create(
        cycle_month=month, source=models.PolicySource.UPLOAD, status=status)


class DataCyclesTests(TestCase):
    def setUp(self):
        self.partner = make_partner()
        self.ins = make_insurer()
        self.n = 0

    def _book(self, month):
        """A consolidated book for `month`: a batch with one policy in it."""
        self.n += 1
        make_policy(self.partner, self.ins, policy_no='P-%d' % self.n,
                    batch=_batch(month))

    def test_no_book_means_no_latest(self):
        self.assertEqual(dashboard.data_cycles(TODAY),
                         {'latest': None, 'months': []})

    def test_opens_on_the_newest_book(self):
        # Production's case: July and October are in; the app must open on
        # October, not the old pinned July.
        self._book(JUL)
        self._book(OCT)
        self.assertEqual(dashboard.data_cycles(TODAY),
                         {'latest': '2026-10', 'months': ['2026-10', '2026-07']})

    def test_a_book_mid_ingest_does_not_move_the_opening_month(self):
        # AUD-E2E-008's reason for the pin: never open on an empty month.
        # November is uploaded and validated but not consolidated - it has
        # no policies yet, so it is not a book and opens nothing.
        self._book(OCT)
        _batch(NOV, status=models.IngestionBatchStatus.UPLOADED)
        _batch(NOV, status=models.IngestionBatchStatus.VALIDATED)
        _batch(NOV, status=models.IngestionBatchStatus.FAILED)
        self.assertEqual(dashboard.data_cycles(TODAY),
                         {'latest': '2026-10', 'months': ['2026-10']})

    def test_a_future_month_is_listed_but_never_opened(self):
        # A book keyed to a month that has not started (a typo) stays
        # reachable, so it can be found and withdrawn, but everyone keeps
        # opening on the newest real month.
        self._book(OCT)
        self._book(date(2027, 3, 1))
        self.assertEqual(dashboard.data_cycles(TODAY),
                         {'latest': '2026-10',
                          'months': ['2027-03', '2026-10']})

    def test_this_month_counts(self):
        self._book(date(2026, 12, 1))
        self.assertEqual(dashboard.data_cycles(TODAY)['latest'], '2026-12')

    def test_one_month_is_listed_once(self):
        self._book(OCT)
        self._book(OCT)
        self.assertEqual(dashboard.data_cycles(TODAY)['months'], ['2026-10'])

    def test_a_policy_with_no_batch_is_ignored(self):
        make_policy(self.partner, self.ins, policy_no='MANUAL-1', batch=None)
        self.assertEqual(dashboard.data_cycles(TODAY),
                         {'latest': None, 'months': []})


class CyclesApiTests(APITestCase):
    def setUp(self):
        make_policy(make_partner(), make_insurer(), policy_no='P-1',
                    batch=_batch(OCT))

    def test_internal_login_gets_the_cycles(self):
        user = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.client.force_authenticate(user)
        resp = self.client.get('/api/cycles/')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['months'], ['2026-10'])
        self.assertEqual(resp.data['latest'], '2026-10')

    def test_signed_out_is_refused(self):
        resp = self.client.get('/api/cycles/')
        self.assertIn(resp.status_code, (401, 403))

    def test_partner_login_is_refused(self):
        partner = models.User.objects.create_user(
            'plogin', password='x', role=models.Role.PARTNER)
        self.client.force_authenticate(partner)
        resp = self.client.get('/api/cycles/')
        self.assertEqual(resp.status_code, 403)
