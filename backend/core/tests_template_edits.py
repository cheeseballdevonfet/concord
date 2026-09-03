"""OPERABILITY-1 slice D (s107 follow-on 24) - editing an inbound column
layout as PROPOSE -> REVIEW -> APPLY.

The product here IS the refusal shape, so that is what these pin:
- PROPOSE writes NOTHING to the template, whatever it finds;
- a label the real file does not carry is BLOCKING (matching is byte-exact,
  so such a field would read nothing on every row) and BLOCKS the apply;
- so is a duplicate header the map points at, two fields on one column, a
  required field unmapped or dropped, a missing sheet, a header row past the
  end of the sheet, and an unreadable/oversized archive;
- a re-point is a WARN that SAYS what the new column holds - the whole
  point of the diff (the s101 'Partner Name' fork);
- APPLY is Finance/Admin, guarded (a row that moved refuses), atomic, and
  audited with the SAME action the CLI writes;
- the vocabulary comes from ingestion.CANONICAL_FIELDS - an unknown key is
  a LOUD 400, never a stored key that reads nothing.
"""
import io
import json
from datetime import date

import openpyxl
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from core import ingestion, models, template_edits, users

SHEET = 'Master Final Sheet'

# A miniature of the client's real export: the trap included - the column
# LABELLED 'insurer' holds customer names, the insurer is 'Company Names',
# and the partner's CLEANED name sits beside its RAW spelling.
BOOK_ROWS = [
    ['policy_no', 'insurer', 'Partner Name', 'Partner Name raw',
     'Company Names', 'net_premium', 'Product'],
    ['P-1', 'ADITYA GOKHALE', 'Tirupati', 'SIBL Insurance Brokers',
     'Care Health Insurance Ltd', 1000, 'Health'],
    ['P-2', 'MATA DIN', 'Tirupati', 'SIBL Insurance Brokers',
     'HDFC ERGO', 2000, 'Health'],
]

GOOD_MAP = {
    'policy_no': 'policy_no',
    'insurer': 'Company Names',
    'partner': 'Partner Name',
    'net_premium': 'net_premium',
    'product': 'Product',
}


def build_book(rows=None, sheet=SHEET, extra_sheets=()):
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    ws = wb.create_sheet(sheet)
    for row in (rows if rows is not None else BOOK_ROWS):
        ws.append(row)
    for name in extra_sheets:
        wb.create_sheet(name)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


class _Base(APITestCase):
    def setUp(self):
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.viewer = models.User.objects.create_user(
            'view', password='x', role=models.Role.VIEWER)
        self.book = build_book()
        self.template = models.SourceTemplate.objects.create(
            name='Client closure export (test)', source='UPLOAD',
            sheet_name=SHEET, header_row_index=0,
            column_map=dict(GOOD_MAP), is_active=True)

    # -- helpers ---------------------------------------------------------
    def propose(self, user=None, column_map=None, with_book=True, **over):
        self.client.force_authenticate(user or self.ops)
        body = {
            'template_id': over.pop('template_id', self.template.pk),
            'name': over.pop('name', self.template.name),
            'source': over.pop('source', 'UPLOAD'),
            'sheet_name': over.pop('sheet_name', SHEET),
            'header_row_index': over.pop('header_row_index', 0),
            'column_map': json.dumps(
                GOOD_MAP if column_map is None else column_map),
            'note': over.pop('note', 'the July layout, from Pooja'),
        }
        data = over.pop('data', None)
        body = {k: v for k, v in body.items() if v is not None}
        body.update(over)
        if with_book:
            body['file'] = SimpleUploadedFile('closure.xlsx',
                                              data if data is not None
                                              else self.book)
        return self.client.post('/api/ingestion/templates/proposals/', body,
                                format='multipart')

    def apply(self, pk, user=None):
        self.client.force_authenticate(user or self.fin)
        return self.client.post(
            '/api/ingestion/templates/proposals/%d/apply/' % pk)

    def discard(self, pk, reason, user=None):
        self.client.force_authenticate(user or self.ops)
        return self.client.post(
            '/api/ingestion/templates/proposals/%d/discard/' % pk,
            {'reason': reason}, format='json')

    def codes(self, data):
        return {f['code'] for f in data['report']['findings']}

    def finding(self, data, code):
        return next(f for f in data['report']['findings'] if f['code'] == code)


class ProposeTests(_Base):

    def test_a_clean_proposal_writes_nothing_and_reports_no_change(self):
        resp = self.propose()
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['status'], 'PROPOSED')
        self.assertFalse(resp.data['blocking'])
        self.assertEqual(resp.data['change_counts'],
                         {'added': 0, 'repointed': 0, 'unmapped': 0,
                          'settings': 0})
        # The template is untouched: PROPOSE never writes.
        self.template.refresh_from_db()
        self.assertEqual(self.template.column_map, GOOD_MAP)
        self.assertEqual(resp.data['sample_md5'],
                         __import__('hashlib').md5(self.book).hexdigest())
        audit = models.AuditLog.objects.get(action='source_template_proposed')
        self.assertEqual(audit.entity_type, 'TemplateProposal')

    def test_a_repoint_says_what_the_new_column_actually_holds(self):
        # THE s101 FORK: 'Partner Name' holds the cleaned name, 'Partner
        # Name raw' the spelling that resolves onto a PAYABLE partner. A
        # diff of two strings does not show that; the sample's values do.
        moved = dict(GOOD_MAP, partner='Partner Name raw')
        resp = self.propose(column_map=moved)
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertFalse(resp.data['blocking'])
        self.assertEqual(resp.data['change_counts']['repointed'], 1)
        self.assertEqual(resp.data['report']['diff']['repointed'],
                         {'partner': ['Partner Name', 'Partner Name raw']})
        finding = self.finding(resp.data, 'field_repointed')
        self.assertEqual(finding['severity'], 'WARN')
        self.assertIn('SIBL Insurance Brokers', finding['message'])
        self.assertIn('every FUTURE upload', finding['message'])
        # The values ride the finding STRUCTURALLY: the screen shows them
        # beside the diff, and nothing parses the sentence back apart.
        self.assertEqual(finding['values'], ['SIBL Insurance Brokers'])

    def test_a_label_the_file_does_not_carry_is_blocking(self):
        resp = self.propose(column_map=dict(GOOD_MAP, insurer='Insurer Name'))
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['blocking'])
        finding = self.finding(resp.data, 'label_not_in_sample')
        self.assertEqual(finding['severity'], 'BLOCKING')
        self.assertIn('byte-exact', finding['message'])
        self.assertIn('cannot become a policy', finding['message'])
        self.assertFalse(resp.data['actions']['apply'])

    def test_a_missing_label_refuses_only_when_the_field_is_REQUIRED(self):
        # Found by staging the REAL July book against its own tracked
        # layout: it maps six MOTOR-PARAMS-1 columns ('GVW', 'Vehicle CC'
        # ...) the July file does not carry. Those fields simply read
        # nothing - refusing them would make that layout unchangeable for
        # ever, while a missing REQUIRED column really does refuse.
        resp = self.propose(column_map=dict(GOOD_MAP, gvw='GVW'))
        self.assertEqual(resp.status_code, 201, resp.data)
        finding = self.finding(resp.data, 'label_not_in_sample')
        self.assertEqual(finding['severity'], 'WARN')
        self.assertEqual(finding['where'], 'gvw')
        self.assertIn('not required', finding['message'])
        self.assertFalse(resp.data['blocking'])
        self.assertTrue(resp.data['actions']['discard'])
        # ...and it can still be applied, because nothing is refused.
        self.assertEqual(self.apply(resp.data['id']).status_code, 200)

    def test_a_tidied_label_is_refused_like_any_other_missing_one(self):
        # 'net_premium ' with a trailing space is a DIFFERENT string; the
        # file's own header is what must be picked.
        resp = self.propose(column_map=dict(GOOD_MAP,
                                            net_premium='Net Premium'))
        self.assertTrue(resp.data['blocking'])
        self.assertIn('label_not_in_sample', self.codes(resp.data))

    def test_two_fields_on_one_column_is_blocking(self):
        resp = self.propose(column_map=dict(GOOD_MAP, partner='Company Names'))
        self.assertTrue(resp.data['blocking'])
        finding = self.finding(resp.data, 'two_fields_one_column')
        self.assertIn('insurer', finding['where'])
        self.assertIn('partner', finding['where'])

    def test_a_duplicate_header_the_map_points_at_is_blocking(self):
        rows = [list(BOOK_ROWS[0]) + ['net_premium']] + [
            list(r) + [0] for r in BOOK_ROWS[1:]]
        resp = self.propose(data=build_book(rows))
        self.assertTrue(resp.data['blocking'])
        finding = self.finding(resp.data, 'duplicate_label_in_sample')
        self.assertIn('ambiguous', finding['message'])

    def test_a_required_field_left_unmapped_is_blocking(self):
        thin = {k: v for k, v in GOOD_MAP.items() if k != 'partner'}
        resp = self.propose(column_map=thin)
        self.assertTrue(resp.data['blocking'])
        codes = self.codes(resp.data)
        self.assertIn('required_field_unmapped', codes)
        # Dropping a live key is stated as its own act, at BLOCKING for a
        # required field.
        self.assertIn('field_unmapped', codes)
        self.assertEqual(self.finding(resp.data, 'field_unmapped')['severity'],
                         'BLOCKING')

    def test_dropping_an_optional_field_is_a_warn_not_a_refusal(self):
        self.template.column_map = dict(GOOD_MAP, remark='Remark')
        self.template.save(update_fields=['column_map'])
        resp = self.propose(column_map=GOOD_MAP)
        self.assertFalse(resp.data['blocking'])
        self.assertEqual(resp.data['report']['diff']['unmapped'],
                         {'remark': 'Remark'})
        self.assertEqual(self.finding(resp.data, 'field_unmapped')['severity'],
                         'WARN')

    def test_a_missing_sheet_and_a_header_row_past_the_end_are_blocking(self):
        resp = self.propose(sheet_name='Sheet42')
        self.assertTrue(resp.data['blocking'])
        self.assertIn('sheet_not_in_sample', self.codes(resp.data))
        self.assertIn('pinned by NAME',
                      self.finding(resp.data, 'sheet_not_in_sample')['message'])
        resp = self.propose(header_row_index=40)
        self.assertTrue(resp.data['blocking'])
        self.assertIn('header_row_past_end', self.codes(resp.data))

    def test_a_proposal_without_a_file_is_allowed_but_says_it_was_unchecked(self):
        resp = self.propose(with_book=False)
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertFalse(resp.data['blocking'])
        finding = self.finding(resp.data, 'no_sample_attached')
        self.assertEqual(finding['severity'], 'WARN')
        self.assertIsNone(resp.data['report']['sample'])
        # The response is rendered for the PROPOSER: Operations never sees an
        # apply control. Finance reading the same proposal does.
        self.assertFalse(resp.data['actions']['apply'])
        self.client.force_authenticate(self.fin)
        seen = self.client.get('/api/ingestion/templates/proposals/%d/'
                               % resp.data['id']).data
        self.assertTrue(seen['actions']['apply'])

    def test_an_unreadable_book_is_a_blocking_finding_not_a_500(self):
        resp = self.propose(data=b'this is not a workbook')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['blocking'])
        self.assertIn('book_unreadable', self.codes(resp.data))

    def test_an_archive_that_unpacks_past_the_cap_is_refused_unopened(self):
        import zipfile
        from unittest import mock
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('xl/worksheets/sheet1.xml', b'0' * 300_000)
        with mock.patch.object(template_edits.xlsx_safe,
                               'MAX_UNCOMPRESSED_BYTES', 200_000), \
                mock.patch.object(openpyxl, 'load_workbook',
                                  side_effect=AssertionError('opened!')):
            resp = self.propose(data=buf.getvalue())
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['blocking'])
        self.assertIn('book_too_large', self.codes(resp.data))

    def test_the_sample_is_refused_by_size_before_it_is_read(self):
        self.client.force_authenticate(self.ops)
        big = SimpleUploadedFile(
            'big.xlsx', b'x' * (template_edits.MAX_SAMPLE_BYTES + 1))
        resp = self.client.post('/api/ingestion/templates/proposals/', {
            'template_id': self.template.pk, 'name': self.template.name,
            'source': 'UPLOAD', 'sheet_name': SHEET, 'header_row_index': 0,
            'column_map': json.dumps(GOOD_MAP), 'file': big},
            format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('limit', resp.data['detail'])
        self.assertEqual(models.TemplateProposal.objects.count(), 0)

    def test_an_unknown_canonical_key_is_a_loud_400_never_a_stored_key(self):
        resp = self.propose(column_map=dict(GOOD_MAP, premium_net='x'))
        self.assertEqual(resp.status_code, 400)
        self.assertIn('canonical field', resp.data['detail'])
        self.assertEqual(models.TemplateProposal.objects.count(), 0)

    def test_the_vocabulary_the_screen_offers_is_ingestion_s_own(self):
        self.client.force_authenticate(self.ops)
        data = self.client.get('/api/ingestion/templates/proposals/').data
        self.assertEqual(data['canonical_fields'],
                         list(ingestion.CANONICAL_FIELDS))
        self.assertEqual(data['required_fields'],
                         list(ingestion.REQUIRED_FIELDS))
        self.assertEqual([s['code'] for s in data['sources']],
                         list(models.PolicySource.values))
        # The attribute split is the server's too - the screen marks those
        # rows, it never re-derives which names they are.
        self.assertEqual(data['attribute_fields'],
                         sorted(ingestion.ATTRIBUTE_FIELDS))
        self.assertTrue(set(data['attribute_fields'])
                        <= set(data['canonical_fields']))

    def test_a_rename_is_refused_it_is_a_different_act(self):
        resp = self.propose(name='Something else')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('cannot rename', resp.data['detail'])

    def test_a_new_template_collides_loudly_on_the_name(self):
        resp = self.propose(template_id=None, name=self.template.name)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('already exists', resp.data['detail'])

    def test_a_control_character_and_an_over_long_label_are_refused(self):
        resp = self.propose(column_map=dict(GOOD_MAP, product='a\tb'))
        self.assertEqual(resp.status_code, 400)
        self.assertIn('control characters', resp.data['detail'])
        resp = self.propose(column_map=dict(GOOD_MAP, product='x' * 201))
        self.assertEqual(resp.status_code, 400)
        self.assertIn('at most', resp.data['detail'])

    def test_a_bad_header_row_or_source_is_refused_by_name(self):
        resp = self.propose(header_row_index='first')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('header_row_index', resp.data['detail'])
        resp = self.propose(source='EMAIL')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('source must be one of', resp.data['detail'])

    def test_a_non_json_column_map_is_a_400_not_a_500(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/ingestion/templates/proposals/', {
            'template_id': self.template.pk, 'name': self.template.name,
            'source': 'UPLOAD', 'sheet_name': SHEET, 'header_row_index': 0,
            'column_map': 'policy_no=policy_no'}, format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('valid JSON', resp.data['detail'])

    def test_a_non_object_body_is_a_loud_400_not_a_500(self):
        self.client.force_authenticate(self.ops)
        for body in ([{'name': 'x'}], 'just a string'):
            resp = self.client.post('/api/ingestion/templates/proposals/',
                                    body, format='json')
            self.assertEqual(resp.status_code, 400, body)
            self.assertIn('Send an object', resp.data['detail'])
        self.assertEqual(models.TemplateProposal.objects.count(), 0)

    def test_a_json_body_proposes_exactly_like_a_multipart_one(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/ingestion/templates/proposals/', {
            'template_id': self.template.pk, 'name': self.template.name,
            'source': 'UPLOAD', 'sheet_name': SHEET, 'header_row_index': 0,
            'column_map': dict(GOOD_MAP, partner='Partner Name raw'),
            'note': 'no file to hand'}, format='json')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['report']['diff']['repointed'],
                         {'partner': ['Partner Name', 'Partner Name raw']})
        # No sample: the screen is told the map was never checked.
        self.assertIn('no_sample_attached', self.codes(resp.data))

    def test_a_loaded_template_says_the_past_is_not_rewritten(self):
        models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source='UPLOAD',
            source_template=self.template,
            status=models.IngestionBatchStatus.CONSOLIDATED)
        resp = self.propose(column_map=dict(GOOD_MAP,
                                            partner='Partner Name raw'))
        finding = self.finding(resp.data, 'repoints_a_loaded_template')
        self.assertIn('keep the values they were loaded with',
                      finding['message'])
        self.assertEqual(resp.data['report']['consolidated_batches'], 1)


class SampleTests(_Base):
    """The read-only peek the propose form's column PICKER is built from."""

    def peek(self, user=None, data=None, **over):
        self.client.force_authenticate(user or self.ops)
        body = {'file': SimpleUploadedFile(
            'closure.xlsx', self.book if data is None else data)}
        body.update(over)
        return self.client.post('/api/ingestion/templates/sample/', body,
                                format='multipart')

    def test_the_peek_returns_the_file_s_own_headers_and_what_they_hold(self):
        resp = self.peek(sheet_name=SHEET, header_row_index=0)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['sheets'], [SHEET])
        self.assertEqual(resp.data['header'], BOOK_ROWS[0])
        self.assertTrue(resp.data['header_found'])
        self.assertTrue(resp.data['sheet_found'])
        # The two partner columns are told apart by what they HOLD - the
        # whole reason the picker exists.
        self.assertEqual(resp.data['values']['Partner Name'], ['Tirupati'])
        self.assertEqual(resp.data['values']['Partner Name raw'],
                         ['SIBL Insurance Brokers'])
        self.assertEqual(resp.data['values']['Company Names'],
                         ['Care Health Insurance Ltd', 'HDFC ERGO'])
        self.assertEqual(resp.data['duplicate_headers'], [])
        self.assertEqual(resp.data['md5'],
                         __import__('hashlib').md5(self.book).hexdigest())

    def test_the_peek_writes_nothing_at_all(self):
        before = models.AuditLog.objects.count()
        self.peek(sheet_name=SHEET)
        self.assertEqual(models.TemplateProposal.objects.count(), 0)
        self.assertEqual(models.AuditLog.objects.count(), before)
        self.template.refresh_from_db()
        self.assertEqual(self.template.column_map, GOOD_MAP)

    def test_the_peek_names_a_duplicate_header_the_front_door_would_refuse(self):
        rows = [list(BOOK_ROWS[0]) + ['Product']] + [
            list(r) + ['x'] for r in BOOK_ROWS[1:]]
        resp = self.peek(data=build_book(rows), sheet_name=SHEET)
        self.assertEqual(resp.data['duplicate_headers'], ['Product'])

    def test_an_unreadable_or_oversize_sample_is_a_400_not_a_500(self):
        resp = self.peek(data=b'not a workbook')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('.xlsx', resp.data['detail'])
        self.client.force_authenticate(self.ops)
        big = SimpleUploadedFile(
            'big.xlsx', b'x' * (template_edits.MAX_SAMPLE_BYTES + 1))
        resp = self.client.post('/api/ingestion/templates/sample/',
                                {'file': big}, format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('limit', resp.data['detail'])

    def test_a_missing_file_and_a_bad_header_row_are_named(self):
        self.client.force_authenticate(self.ops)
        resp = self.client.post('/api/ingestion/templates/sample/', {},
                                format='multipart')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('No file', resp.data['detail'])
        resp = self.peek(header_row_index='first')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('header_row_index', resp.data['detail'])

    def test_a_sheet_the_file_does_not_have_is_reported_not_guessed(self):
        resp = self.peek(sheet_name='Nope')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertFalse(resp.data['sheet_found'])
        self.assertFalse(resp.data['header_found'])
        self.assertEqual(resp.data['header'], [])

    def test_the_peek_is_gated_like_proposing(self):
        self.assertEqual(self.peek(user=self.viewer).status_code, 403)


class ApplyTests(_Base):

    def test_apply_writes_the_map_and_audits_it_like_the_command(self):
        moved = dict(GOOD_MAP, partner='Partner Name raw')
        pk = self.propose(column_map=moved).data['id']
        resp = self.apply(pk)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'APPLIED')
        self.template.refresh_from_db()
        self.assertEqual(self.template.column_map['partner'],
                         'Partner Name raw')
        audit = models.AuditLog.objects.get(
            action='source_template_map_updated')
        self.assertEqual(audit.entity_type, 'SourceTemplate')
        self.assertEqual(audit.before_values['column_map']['partner'],
                         'Partner Name')
        self.assertEqual(audit.after_values['changed'],
                         {'partner': ['Partner Name', 'Partner Name raw']})
        self.assertEqual(audit.after_values['proposal_id'], pk)

    def test_apply_creates_a_brand_new_template_when_there_is_none(self):
        resp = self.propose(template_id=None, name='September layout')
        pk = resp.data['id']
        self.assertTrue(resp.data['creates_template'])
        self.assertEqual(self.apply(pk).status_code, 200)
        created = models.SourceTemplate.objects.get(name='September layout')
        self.assertEqual(created.column_map, GOOD_MAP)
        self.assertTrue(created.is_active)
        audit = models.AuditLog.objects.get(action='source_template_created')
        self.assertEqual(audit.after_values['proposal_id'], pk)

    def test_a_blocking_proposal_cannot_be_applied(self):
        pk = self.propose(column_map=dict(GOOD_MAP,
                                          insurer='Insurer Name')).data['id']
        resp = self.apply(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('BLOCKING', resp.data['detail'])
        self.template.refresh_from_db()
        self.assertEqual(self.template.column_map, GOOD_MAP)

    def test_a_template_that_moved_since_the_review_refuses_the_apply(self):
        pk = self.propose(column_map=dict(GOOD_MAP,
                                          partner='Partner Name raw')).data['id']
        # Someone else edits the row between the review and the confirm.
        self.template.column_map = dict(GOOD_MAP, product='Product')
        self.template.header_row_index = 3
        self.template.save(update_fields=['column_map', 'header_row_index'])
        resp = self.apply(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('changed since the proposal was reviewed',
                      resp.data['detail'])
        self.template.refresh_from_db()
        self.assertEqual(self.template.header_row_index, 3)
        self.assertEqual(self.template.column_map['partner'], 'Partner Name')

    def test_a_sibling_proposal_goes_STALE_the_moment_one_applies(self):
        # Two proposals for the same layout. Applying the first moves the
        # row, so the second's diff no longer describes reality: the screen
        # is told BEFORE the confirm, and the apply refuses at it.
        first = self.propose(column_map=dict(GOOD_MAP,
                                             partner='Partner Name raw')).data
        second = self.propose(column_map=dict(GOOD_MAP,
                                              product='Product')).data
        self.assertFalse(second['stale'])
        self.assertEqual(self.apply(first['id']).status_code, 200)
        self.client.force_authenticate(self.fin)
        seen = self.client.get(
            '/api/ingestion/templates/proposals/%d/' % second['id']).data
        self.assertTrue(seen['stale'])
        self.assertFalse(seen['actions']['apply'])
        self.assertTrue(seen['actions']['discard'])
        resp = self.apply(second['id'])
        self.assertEqual(resp.status_code, 400)
        self.assertIn('changed since the proposal was reviewed',
                      resp.data['detail'])
        # The first proposal's write is intact; the second wrote nothing.
        self.template.refresh_from_db()
        self.assertEqual(self.template.column_map['partner'],
                         'Partner Name raw')

    def test_a_renamed_layout_is_a_moved_layout(self):
        # The reviewer reviewed a layout BY NAME; a rename (only possible
        # outside this screen) must not slip past the fingerprint.
        pk = self.propose(column_map=dict(GOOD_MAP,
                                          partner='Partner Name raw')).data['id']
        self.template.name = 'Client closure export (renamed elsewhere)'
        self.template.save(update_fields=['name'])
        resp = self.apply(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('changed since the proposal was reviewed',
                      resp.data['detail'])
        self.template.refresh_from_db()
        self.assertEqual(self.template.column_map['partner'], 'Partner Name')

    def test_a_proposal_applies_once(self):
        pk = self.propose().data['id']
        self.assertEqual(self.apply(pk).status_code, 200)
        resp = self.apply(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('APPLIED', resp.data['detail'])
        self.assertEqual(
            models.AuditLog.objects.filter(
                action='source_template_map_updated').count(), 1)

    def test_operations_may_propose_but_never_apply(self):
        pk = self.propose().data['id']
        detail = self.client.get(
            '/api/ingestion/templates/proposals/%d/' % pk).data
        self.assertFalse(detail['actions']['apply'])
        self.assertTrue(detail['actions']['discard'])
        resp = self.apply(pk, user=self.ops)
        self.assertEqual(resp.status_code, 403)
        self.assertIn('Finance and Admin', resp.data['detail'])
        self.template.refresh_from_db()
        self.assertEqual(self.template.column_map, GOOD_MAP)

    def test_a_viewer_may_read_and_nothing_else(self):
        pk = self.propose().data['id']
        self.client.force_authenticate(self.viewer)
        read = self.client.get('/api/ingestion/templates/proposals/')
        self.assertEqual(read.status_code, 200)
        self.assertFalse(read.data['can_propose'])
        self.assertFalse(read.data['can_apply'])
        self.assertEqual(self.propose(user=self.viewer).status_code, 403)
        self.assertEqual(self.apply(pk, user=self.viewer).status_code, 403)
        self.assertEqual(
            self.discard(pk, 'no', user=self.viewer).status_code, 403)
        self.assertEqual(models.TemplateProposal.objects.count(), 1)

    def test_an_unknown_proposal_is_a_404(self):
        self.client.force_authenticate(self.fin)
        self.assertEqual(self.apply(9999).status_code, 404)


class DiscardTests(_Base):

    def test_discard_needs_a_reason_and_closes_the_proposal(self):
        pk = self.propose().data['id']
        self.assertEqual(self.discard(pk, '   ').status_code, 400)
        resp = self.discard(pk, 'the wrong file, hers was v2')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'DISCARDED')
        self.assertEqual(resp.data['close_reason'], 'the wrong file, hers was v2')
        self.assertFalse(resp.data['actions']['apply'])
        audit = models.AuditLog.objects.get(
            action='source_template_proposal_discarded')
        self.assertEqual(audit.after_values['reason'],
                         'the wrong file, hers was v2')
        self.assertEqual(self.apply(pk).status_code, 400)

    def test_a_discarded_proposal_stays_discarded(self):
        pk = self.propose().data['id']
        self.discard(pk, 'first')
        resp = self.discard(pk, 'second')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('already', resp.data['detail'])


class SeamTests(_Base):

    def test_the_permission_matrix_derives_both_rows_from_the_tuples(self):
        matrix = users.permission_matrix()
        rows = {c['key']: c for g in matrix['groups']
                for c in g['capabilities']}
        for key, tuple_ in (
                ('template_propose', template_edits.TEMPLATE_PROPOSE_ROLES),
                ('template_apply', template_edits.TEMPLATE_APPLY_ROLES)):
            self.assertIn(key, rows)
            for role in models.Role.values:
                self.assertEqual(rows[key]['allow'][role], role in tuple_,
                                 '%s / %s' % (key, role))

    def test_the_propose_tier_is_ingestion_s_own_tuple(self):
        # One spelling of "who may write on the closure side".
        self.assertIs(template_edits.TEMPLATE_PROPOSE_ROLES,
                      ingestion.CLOSURE_ROLES)

    def test_the_audit_action_tuple_is_the_writer_set(self):
        self.assertEqual(set(template_edits.TEMPLATE_AUDIT_ACTIONS), {
            'source_template_proposed', 'source_template_proposal_discarded',
            'source_template_created', 'source_template_map_updated'})

    def test_the_module_never_imports_the_engine(self):
        import inspect
        src = inspect.getsource(template_edits)
        for banned in ('from core import engine', 'import engine',
                       'rate_resolver', 'calc_runs'):
            self.assertNotIn(banned, src)

    def test_the_admin_registration_is_read_only(self):
        from django.contrib import admin as dj_admin
        from django.test import RequestFactory
        ma = dj_admin.site._registry[models.TemplateProposal]
        request = RequestFactory().get('/admin/')
        request.user = models.User.objects.create_superuser(
            'root', 'root@example.com', 'x', role=models.Role.ADMIN)
        self.assertFalse(ma.has_add_permission(request))
        self.assertFalse(ma.has_change_permission(request))
        self.assertFalse(ma.has_delete_permission(request))

    def test_the_index_lists_live_templates_with_their_usage(self):
        models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source='UPLOAD',
            source_template=self.template,
            status=models.IngestionBatchStatus.CONSOLIDATED)
        self.client.force_authenticate(self.fin)
        data = self.client.get('/api/ingestion/templates/proposals/').data
        row = next(t for t in data['templates'] if t['id'] == self.template.pk)
        self.assertEqual(row['consolidated_batches'], 1)
        self.assertEqual(row['batches'], 1)
        self.assertFalse(row['tracked'])          # not in source_templates.py
        self.assertTrue(data['can_apply'])

    def test_act_times_are_sent_in_the_installation_s_timezone(self):
        from datetime import datetime
        from django.utils import timezone as dj_timezone
        pk = self.propose().data['id']
        detail = self.apply(pk).data
        proposal = models.TemplateProposal.objects.get(pk=pk)
        for field, sent in (('created_at', detail['created_at']),
                            ('closed_at', detail['closed_at'])):
            local = dj_timezone.localtime(getattr(proposal, field))
            self.assertEqual(datetime.fromisoformat(sent), local)
            self.assertEqual(sent[11:16], local.strftime('%H:%M'))


class RoundTests(_Base):
    """The s107 follow-on 24 review round's survivors, each pinned. Every
    one was a way to reach a 500 or to review a map against something other
    than the file the front door will actually read."""

    def test_a_structured_template_id_is_a_400_not_a_type_error(self):
        # A JSON body can put anything in this field; the ORM would raise
        # TypeError deep in get_prep_value and the view would 500.
        self.client.force_authenticate(self.ops)
        for bad in ({'a': 1}, [1, 2], True):
            resp = self.client.post('/api/ingestion/templates/proposals/', {
                'template_id': bad, 'name': 'x', 'source': 'UPLOAD',
                'sheet_name': SHEET, 'header_row_index': 0,
                'column_map': GOOD_MAP}, format='json')
            self.assertEqual(resp.status_code, 400, bad)
            self.assertIn('template_id', resp.data['detail'])
        self.assertEqual(models.TemplateProposal.objects.count(), 0)

    def test_discard_refuses_a_non_object_body_loudly(self):
        pk = self.propose().data['id']
        self.client.force_authenticate(self.ops)
        for body in ([], 'nope'):
            resp = self.client.post(
                '/api/ingestion/templates/proposals/%d/discard/' % pk,
                body, format='json')
            self.assertEqual(resp.status_code, 400, body)
            self.assertIn('Send an object', resp.data['detail'])
        self.assertEqual(models.TemplateProposal.objects.get(pk=pk).status,
                         'PROPOSED')

    def test_a_pk_past_64_bits_is_a_404_not_a_database_overflow(self):
        huge = 2 ** 63
        self.client.force_authenticate(self.fin)
        for url in ('/api/ingestion/templates/proposals/%d/' % huge,
                    '/api/ingestion/templates/proposals/%d/apply/' % huge,
                    '/api/ingestion/templates/proposals/%d/discard/' % huge):
            resp = (self.client.get(url) if url.endswith('%d/' % huge)
                    else self.client.post(url, {'reason': 'x'},
                                          format='json'))
            self.assertEqual(resp.status_code, 404, url)

    def test_an_empty_upload_is_named_not_read_as_no_file(self):
        resp = self.propose(data=b'')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertTrue(resp.data['blocking'])
        codes = self.codes(resp.data)
        self.assertIn('sample_empty', codes)
        self.assertNotIn('no_sample_attached', codes)
        # The file's own name survives for the audit trail.
        self.assertEqual(resp.data['sample_filename'], 'closure.xlsx')
        self.assertEqual(resp.data['sample_size'], 0)

    def test_a_header_row_below_the_old_read_cap_is_still_reviewable(self):
        # The front door reads the sheet WHOLE; a fixed 40-row read here
        # would have refused a header that legitimately sits lower (the
        # Customer Report export already puts its header on row index 3).
        rows = [['banner %d' % i] for i in range(60)] + BOOK_ROWS
        resp = self.propose(data=build_book(rows), header_row_index=60)
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertNotIn('header_row_past_end', self.codes(resp.data))
        self.assertFalse(resp.data['blocking'])
        self.assertEqual(resp.data['report']['sample']['header'][:2],
                         ['policy_no', 'insurer'])

    def test_a_header_row_past_the_end_still_says_how_far_it_read(self):
        resp = self.propose(header_row_index=200)
        self.assertTrue(resp.data['blocking'])
        finding = self.finding(resp.data, 'header_row_past_end')
        self.assertIn('read to row', finding['message'])

    def test_the_tracked_drift_check_covers_the_settings_too(self):
        from unittest import mock
        tracked = {'name': self.template.name, 'source': 'UPLOAD',
                   'sheet_name': 'A Different Sheet', 'header_row_index': 0,
                   'column_map': dict(GOOD_MAP)}
        with mock.patch.object(template_edits.source_templates, 'spec_for',
                               return_value=tracked):
            resp = self.propose()
        finding = self.finding(resp.data, 'differs_from_tracked_layout')
        self.assertIn('sheet_name', finding['message'])

    def test_a_new_layout_proposal_goes_stale_when_the_name_is_taken(self):
        first = self.propose(template_id=None, name='September layout').data
        second = self.propose(template_id=None, name='September layout').data
        self.assertFalse(second['stale'])
        self.assertEqual(self.apply(first['id']).status_code, 200)
        self.client.force_authenticate(self.fin)
        seen = self.client.get('/api/ingestion/templates/proposals/%d/'
                               % second['id']).data
        self.assertTrue(seen['stale'])
        self.assertFalse(seen['actions']['apply'])
        resp = self.apply(second['id'])
        self.assertEqual(resp.status_code, 400)
        self.assertIn('now exists', resp.data['detail'])
        self.assertEqual(models.SourceTemplate.objects.filter(
            name='September layout').count(), 1)

    def test_a_racing_create_degrades_to_the_same_refusal_not_a_500(self):
        from unittest import mock
        from django.db import IntegrityError
        pk = self.propose(template_id=None, name='September layout').data['id']

        def racing(*args, **kwargs):
            # The clash check passed; another transaction commits the same
            # name a moment before this INSERT.
            raise IntegrityError('UNIQUE constraint failed')

        with mock.patch.object(models.SourceTemplate.objects, 'create',
                               side_effect=racing):
            resp = self.apply(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('Nothing written', resp.data['detail'])
        self.assertEqual(models.TemplateProposal.objects.get(pk=pk).status,
                         'PROPOSED')
        # ...and the outer transaction rolled back cleanly: the next apply
        # still works once the name is free.
        self.assertEqual(models.SourceTemplate.objects.filter(
            name='September layout').count(), 0)
