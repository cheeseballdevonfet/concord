"""UPLOAD-LAYOUT-DATE-1 (2026-10-06) - a layout made or edited on the
screen can declare which way round its dates are written.

FOUND by loading the August testing file as the real users would. Its issue
dates are TEXT ('05-08-2026'), a new layout for it could only be made on the
screen, and the screen had no control for the date order: 100 rows were
refused with "declare the layout's date_format ... and re-upload" - an
instruction with no door. `SourceTemplate.date_format` existed; the proposal
that creates or edits a layout did not carry it.

THE RULE. The proposal carries `date_format` ('' = undeclared, DAY_FIRST,
MONTH_FIRST); the diff shows a change to it like any other setting; apply
writes it; a proposal that does not mention it keeps the layout's own order
(an older screen must not blank a declared one); and the sample check says,
BEFORE the layout exists, how many dates it would refuse.

Fixtures are SYNTHETIC.
"""
import json
from datetime import date

from django.core.files.uploadedfile import SimpleUploadedFile

from core import ingestion, models, template_edits
from core.tests_template_edits import GOOD_MAP, SHEET, _Base, build_book

DATED_ROWS = [
    ['policy_no', 'Company Names', 'Partner Name', 'net_premium', 'Product',
     'Issue Date'],
    ['P-1', 'Care Health Insurance Ltd', 'Tirupati', 1000, 'Health',
     '05-08-2026'],      # reads two ways
    ['P-2', 'HDFC ERGO', 'Tirupati', 2000, 'Health', '25-08-2026'],  # day-first
    ['P-3', 'HDFC ERGO', 'Tirupati', 3000, 'Health', '07-08-2026'],  # two ways
]
DATED_MAP = dict(GOOD_MAP, issue_date='Issue Date')


class DatesBase(_Base):
    def setUp(self):
        super().setUp()
        self.dated = build_book(DATED_ROWS)

    def propose_new(self, name='August text-date layout', **over):
        return self.propose(template_id=None, name=name,
                            column_map=DATED_MAP, data=self.dated, **over)

    def propose_dated(self, **over):
        return self.propose(column_map=DATED_MAP, data=self.dated, **over)


class ANewLayoutDeclaresItsOrder(DatesBase):
    def test_the_proposal_carries_it_and_apply_writes_it(self):
        resp = self.propose_new(date_format='DAY_FIRST')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['date_format'], 'DAY_FIRST')
        applied = self.apply(resp.data['id'])
        self.assertEqual(applied.status_code, 200, applied.data)
        layout = models.SourceTemplate.objects.get(
            name='August text-date layout')
        self.assertEqual(layout.date_format, 'DAY_FIRST')
        # ... which is the whole point: the text date now reads
        self.assertEqual(ingestion.parse_date('05-08-2026', layout.date_format),
                         date(2026, 8, 5))

    def test_undeclared_is_still_allowed_and_stays_blank(self):
        resp = self.propose_new(date_format='')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.apply(resp.data['id'])
        layout = models.SourceTemplate.objects.get(
            name='August text-date layout')
        self.assertEqual(layout.date_format, '')
        self.assertIsNone(ingestion.parse_date('05-08-2026', layout.date_format))

    def test_a_made_up_order_is_refused(self):
        resp = self.propose_new(date_format='YEAR_FIRST')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('date_format', resp.data['detail'])
        self.assertFalse(models.TemplateProposal.objects.exists())


class AnEditChangesOrKeepsIt(DatesBase):
    def test_changing_it_is_a_setting_in_the_diff_and_is_written(self):
        resp = self.propose_dated(date_format='DAY_FIRST')
        self.assertEqual(resp.status_code, 201, resp.data)
        changed = resp.data['report']['diff']['settings_changed']
        self.assertEqual(changed['date_format'], ['', 'DAY_FIRST'])
        self.assertEqual(self.apply(resp.data['id']).status_code, 200)
        self.template.refresh_from_db()
        self.assertEqual(self.template.date_format, 'DAY_FIRST')
        row = models.AuditLog.objects.filter(
            action='source_template_map_updated').latest('timestamp')
        self.assertEqual(row.after_values['settings_changed']['date_format'],
                         ['', 'DAY_FIRST'])
        self.assertEqual(row.before_values['settings']['date_format'], '')

    def test_an_edit_that_does_not_mention_it_keeps_the_layouts_own(self):
        """The older screen sends no date_format: a declared order must
        survive an unrelated edit."""
        self.template.date_format = 'DAY_FIRST'
        self.template.save(update_fields=['date_format'])
        resp = self.propose_dated()                 # no date_format key
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['date_format'], 'DAY_FIRST')
        self.assertNotIn('date_format',
                         resp.data['report']['diff']['settings_changed'])
        self.assertEqual(self.apply(resp.data['id']).status_code, 200)
        self.template.refresh_from_db()
        self.assertEqual(self.template.date_format, 'DAY_FIRST')

    def test_the_order_moving_under_a_proposal_refuses_the_apply(self):
        resp = self.propose_dated(date_format='DAY_FIRST')
        self.template.date_format = 'MONTH_FIRST'
        self.template.save(update_fields=['date_format'])
        refused = self.apply(resp.data['id'])
        self.assertEqual(refused.status_code, 400)
        self.assertIn('changed since', refused.data['detail'])
        self.template.refresh_from_db()
        self.assertEqual(self.template.date_format, 'MONTH_FIRST')


class TheSampleSaysWhatWouldBeRefused(DatesBase):
    def test_two_way_dates_with_no_order_are_counted_before_it_exists(self):
        resp = self.propose_new(date_format='')
        self.assertIn('dates_need_an_order', self.codes(resp.data))
        finding = self.finding(resp.data, 'dates_need_an_order')
        self.assertEqual(finding['severity'], template_edits.SEV_WARN)
        self.assertEqual(finding['rows'], 2)
        self.assertEqual(finding['example'], '05-08-2026')
        self.assertIn('2 of the 3 dates checked', finding['message'])
        self.assertIn('Dates in this file', finding['message'])

    def test_declaring_the_order_clears_it(self):
        resp = self.propose_new(date_format='DAY_FIRST')
        self.assertNotIn('dates_need_an_order', self.codes(resp.data))
        self.assertNotIn('dates_contradict_the_order', self.codes(resp.data))

    def test_the_wrong_order_is_caught_by_the_date_that_proves_itself(self):
        """'25-08-2026' can only be day-first."""
        resp = self.propose_new(date_format='MONTH_FIRST')
        finding = self.finding(resp.data, 'dates_contradict_the_order')
        self.assertEqual(finding['rows'], 1)
        self.assertEqual(finding['example'], '25-08-2026')

    def test_no_issue_date_mapped_no_date_finding(self):
        resp = self.propose(template_id=None, name='no dates layout',
                            data=self.dated)          # GOOD_MAP: no issue_date
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertNotIn('dates_need_an_order', self.codes(resp.data))


class TheScreenAndTheUploadSayIt(DatesBase):
    def test_the_layout_list_carries_each_layouts_order(self):
        self.template.date_format = 'DAY_FIRST'
        self.template.save(update_fields=['date_format'])
        index = template_edits.index(self.ops)
        row = next(t for t in index['templates']
                   if t['id'] == self.template.pk)
        self.assertEqual(row['date_format'], 'DAY_FIRST')

    def test_the_upload_refusal_names_the_door(self):
        text = ingestion.date_problem('05-08-2026', '')
        self.assertIn('Upload layouts', text)
        self.assertIn('Dates in this file', text)
        self.assertLessEqual(len(text), 500)
