"""OPERABILITY-1 slice C (s107 follow-on 22) - the month load as a STAGED,
audited surface. Proven on the SYNTHETIC displayed-format health book the
loader's own tests use (no client data): the shape is patched into
grid_parse_specs.DECLARED_SHAPES so the real views and gates are exercised.

What each test pins:
- STAGE lints and writes NOTHING to the grid tables; a wrong or unreadable
  book is a REFUSED batch, never a 500; the gate is a LOUD 403 before any
  parse.
- DRAFT re-parses the batch's own pinned bytes (a moved md5 refuses), the
  loader persists DRAFT only, every version's source_ref names the batch;
  a key that already holds a version is warned at stage and skipped at
  draft, and a batch with nothing left to load refuses.
- ACTIVATE is Finance/Admin only; MOTOR needs the second explicit key.
- ABANDON needs a reason and archives only the batch's own DRAFTs, freeing
  the key.
- The carry check names the prior table's entries the book does not carry.
- The permission matrix derives the two new rows from the imported tuples.
"""
import hashlib
from datetime import date
from unittest import mock

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from core import grid_loader, grid_month_load, grid_parse_specs, models, users
from core.management.commands.grid_load_books import blocking_version_for
from core.tests_grid_loader import (DISPLAY_FMTS, DISPLAY_SHEET, HEALTH_BLOCK,
                                    build_book)

SEP = date(2026, 9, 1)
AUG = date(2026, 8, 1)

SYNTH_SHAPE = {
    'label': 'synthetic health book',
    'slab_code': 'SYN_L',
    'expect_sheets': ['SynthHealth'],
    'blocks': [HEALTH_BLOCK],
}
SYNTH_SHAPES = (('SYNTH_HEALTH', 'Synthetic health book (test shape)',
                 SYNTH_SHAPE),)


def synth_book_bytes(sheet=None):
    return build_book({'SynthHealth': sheet or DISPLAY_SHEET},
                      formats=DISPLAY_FMTS).getvalue()


class _Base(APITestCase):
    def setUp(self):
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.viewer = models.User.objects.create_user(
            'view', password='x', role=models.Role.VIEWER)
        self.slab = models.PartnerSlab.objects.create(code='SYN_L',
                                                      label='Synthetic L')
        self.book = synth_book_bytes()
        patcher = mock.patch.object(grid_parse_specs, 'DECLARED_SHAPES',
                                    SYNTH_SHAPES)
        patcher.start()
        self.addCleanup(patcher.stop)
        # The volume grid type's shapes have their own file
        # (tests_grid_volume_load); here only the synthetic shape is offered.
        volume = mock.patch.object(grid_month_load, 'VOLUME_SHAPES', ())
        volume.start()
        self.addCleanup(volume.stop)

    def stage(self, user=None, data=None, shape='SYNTH_HEALTH',
              month='2026-09', note='September book from finance',
              name='book.xlsx'):
        self.client.force_authenticate(user or self.ops)
        upload = SimpleUploadedFile(name, data if data is not None else self.book)
        return self.client.post('/api/grids/loads/', {
            'file': upload, 'shape': shape, 'effective_month': month,
            'note': note}, format='multipart')

    def draft(self, pk, user=None):
        self.client.force_authenticate(user or self.ops)
        return self.client.post('/api/grids/loads/%d/draft/' % pk)

    def activate(self, pk, user=None, **body):
        self.client.force_authenticate(user or self.fin)
        return self.client.post('/api/grids/loads/%d/activate/' % pk, body,
                                format='json')

    def abandon(self, pk, reason, user=None):
        self.client.force_authenticate(user or self.ops)
        return self.client.post('/api/grids/loads/%d/abandon/' % pk,
                                {'reason': reason}, format='json')


class StageTests(_Base):

    def test_stage_lints_and_writes_nothing_to_the_grid_tables(self):
        resp = self.stage()
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['status'], 'LINTED')
        self.assertFalse(resp.data['blocking'])
        self.assertEqual(resp.data['parsed_blocks'], 1)
        self.assertEqual(resp.data['loadable_blocks'], 1)
        block = resp.data['lint_report']['blocks'][0]
        self.assertTrue(block['parsed'])
        self.assertEqual(block['product'], 'HEALTH')
        self.assertIsNone(block['existing_version'])
        self.assertEqual(resp.data['book_md5'], hashlib.md5(self.book).hexdigest())
        self.assertEqual(resp.data['actions'], {'draft': True, 'activate': False,
                                                'abandon': True})
        # Nothing touched the grid tables; the batch pins its bytes.
        self.assertEqual(models.RateGridVersion.objects.count(), 0)
        self.assertEqual(models.RateGridCell.objects.count(), 0)
        self.assertEqual(models.MembershipTable.objects.count(), 0)
        batch = models.GridLoadBatch.objects.get()
        self.assertEqual(bytes(batch.book_blob), self.book)
        self.assertEqual(batch.slab, self.slab)
        audit = models.AuditLog.objects.get(action='GRID_LOAD_STAGED')
        self.assertEqual(audit.after_values['md5'], batch.book_md5)
        self.assertEqual(audit.actor, self.ops)

    def test_the_gate_is_a_403_before_any_parse(self):
        resp = self.stage(user=self.viewer)
        self.assertEqual(resp.status_code, 403)
        self.assertEqual(models.GridLoadBatch.objects.count(), 0)
        self.assertEqual(models.AuditLog.objects.filter(
            action='GRID_LOAD_STAGED').count(), 0)

    def test_a_book_that_does_not_fit_its_shape_is_refused_not_loaded(self):
        wrong = build_book({'SomethingElse': {'A1': 'x'}}).getvalue()
        resp = self.stage(data=wrong)
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['status'], 'REFUSED')
        self.assertTrue(resp.data['blocking'])
        codes = {f['code'] for f in resp.data['lint_report']['book_findings']}
        self.assertIn('sheet_inventory_changed', codes)
        self.assertEqual(resp.data['actions'], {'draft': False, 'activate': False,
                                                'abandon': False})
        # And the DRAFT route refuses it too.
        self.assertEqual(self.draft(resp.data['id']).status_code, 400)

    def test_a_non_workbook_upload_is_refused_not_a_500(self):
        resp = self.stage(data=b'this is not a workbook', name='notes.txt')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['status'], 'REFUSED')
        self.assertEqual(resp.data['lint_report']['book_findings'][0]['code'],
                         'book_unreadable')

    def test_unknown_shape_bad_month_and_absurd_note_are_400s(self):
        self.assertEqual(self.stage(shape='NOPE').status_code, 400)
        self.assertEqual(self.stage(month='2026').status_code, 400)
        self.assertEqual(self.stage(note='n' * 501).status_code, 400)
        self.assertEqual(self.stage(note='bad\x00note').status_code, 400)
        self.assertEqual(models.GridLoadBatch.objects.count(), 0)

    def test_index_offers_shapes_flags_and_batches_newest_first(self):
        self.stage(note='first')
        self.stage(note='second')
        self.client.force_authenticate(self.viewer)
        data = self.client.get('/api/grids/loads/').data
        self.assertEqual([s['code'] for s in data['shapes']], ['SYNTH_HEALTH'])
        self.assertEqual(data['shapes'][0]['parsed_blocks'], ['health_main'])
        self.assertFalse(data['can_stage'])
        self.assertFalse(data['can_activate'])
        self.assertEqual([b['note'] for b in data['batches']],
                         ['second', 'first'])
        self.assertEqual(data['batches'][0]['actions']['draft'], False)
        self.client.force_authenticate(self.ops)
        mine = self.client.get('/api/grids/loads/').data
        self.assertTrue(mine['can_stage'])
        self.assertFalse(mine['can_activate'])
        self.assertTrue(mine['batches'][0]['actions']['draft'])
        self.assertEqual(self.client.get('/api/grids/loads/999/').status_code,
                         404)


class DraftTests(_Base):

    def test_draft_persists_draft_versions_that_name_the_batch(self):
        pk = self.stage().data['id']
        resp = self.draft(pk)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'DRAFTED')
        self.assertEqual(len(resp.data['version_ids']), 1)
        version = models.RateGridVersion.objects.get()
        self.assertEqual(version.status, models.GridVersionStatus.DRAFT)
        self.assertEqual(version.partner_slab, self.slab)
        self.assertEqual(version.effective_month, SEP)
        self.assertIn('GridLoadBatch %d' % pk, version.source_ref)
        self.assertIn(hashlib.md5(self.book).hexdigest(), version.source_ref)
        self.assertIn('September book from finance', version.source_ref)
        self.assertIn('repr=DISPLAYED', version.source_ref)
        # DISPLAYED representation: 29.142857...% stored as its rendering.
        rates = sorted(str(c.rate) for c in version.cells.all())
        self.assertIn('29.0000', rates)
        self.assertEqual(resp.data['versions'][0]['status'], 'DRAFT')
        self.assertEqual(resp.data['actions'], {'draft': False, 'activate': False,
                                                'abandon': True})
        # Nothing resolves yet: the catalog flags no resolving version.
        cat = self.client.get('/api/grids/catalog/?cycle=2026-09').data
        self.assertEqual([v['resolving'] for v in cat['versions']], [False])
        audit = models.AuditLog.objects.get(action='GRID_LOAD_DRAFTED')
        self.assertEqual(audit.after_values['version_ids'], [version.pk])
        # A second DRAFT of the same batch refuses (state machine).
        self.assertEqual(self.draft(pk).status_code, 400)

    def test_viewer_cannot_draft(self):
        pk = self.stage().data['id']
        self.assertEqual(self.draft(pk, user=self.viewer).status_code, 403)
        self.assertEqual(models.RateGridVersion.objects.count(), 0)

    def test_a_key_already_loaded_is_warned_at_stage_and_refused_at_draft(self):
        models.RateGridVersion.objects.create(
            product=models.ProductLine.HEALTH, partner_slab=self.slab,
            effective_month=SEP, status=models.GridVersionStatus.DRAFT,
            source_ref='an earlier load')
        resp = self.stage()
        self.assertEqual(resp.data['status'], 'LINTED')
        block = resp.data['lint_report']['blocks'][0]
        self.assertEqual(block['existing_version']['status'], 'DRAFT')
        self.assertIn('key_already_loaded', {f['code'] for f in block['findings']})
        self.assertEqual(resp.data['loadable_blocks'], 0)
        draft = self.draft(resp.data['id'])
        self.assertEqual(draft.status_code, 400)
        self.assertIn('nothing to load', draft.data['detail'])
        self.assertEqual(models.RateGridVersion.objects.count(), 1)

    def test_the_pinned_bytes_are_re_verified_before_loading(self):
        pk = self.stage().data['id']
        batch = models.GridLoadBatch.objects.get(pk=pk)
        batch.book_blob = bytes(batch.book_blob) + b'\x00'
        batch.save(update_fields=['book_blob'])
        resp = self.draft(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('md5', resp.data['detail'])
        self.assertEqual(models.RateGridVersion.objects.count(), 0)


class ActivateTests(_Base):

    def _drafted(self):
        pk = self.stage().data['id']
        self.draft(pk)
        return pk

    def test_only_finance_or_admin_activate_and_the_versions_go_active(self):
        pk = self._drafted()
        self.assertEqual(self.activate(pk, user=self.viewer).status_code, 403)
        self.assertEqual(self.activate(pk, user=self.ops).status_code, 403)
        self.assertEqual(models.RateGridVersion.objects.get().status, 'DRAFT')
        resp = self.activate(pk)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'ACTIVATED')
        self.assertEqual(models.RateGridVersion.objects.get().status, 'ACTIVE')
        self.assertTrue(models.AuditLog.objects.filter(
            action='RATE_GRID_VERSION_ACTIVATED').exists())
        audit = models.AuditLog.objects.get(action='GRID_LOAD_ACTIVATED')
        self.assertEqual(audit.actor, self.fin)
        cat = self.client.get('/api/grids/catalog/?cycle=2026-09').data
        self.assertEqual([v['resolving'] for v in cat['versions']], [True])
        # Terminal: nothing further.
        self.assertEqual(self.activate(pk).status_code, 400)
        self.assertEqual(self.abandon(pk, 'too late').status_code, 400)

    def test_motor_needs_the_second_explicit_key(self):
        motor = models.RateGridVersion.objects.create(
            product=models.ProductLine.MOTOR, partner_slab=self.slab,
            effective_month=SEP, status=models.GridVersionStatus.DRAFT,
            source_ref='motor draft')
        batch = models.GridLoadBatch.objects.create(
            shape_code='SYNTH_HEALTH', shape_label='x', slab=self.slab,
            effective_month=SEP, original_filename='m.xlsx', book_md5='0' * 32,
            book_size=1, book_blob=b'x', status=models.GridLoadStatus.DRAFTED,
            lint_report={}, version_ids=[motor.pk], created_by=self.ops)
        resp = self.activate(batch.pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('MOTOR', resp.data['detail'])
        self.assertIn(str(motor.pk), resp.data['detail'])
        motor.refresh_from_db()
        self.assertEqual(motor.status, 'DRAFT')
        resp = self.activate(batch.pk, include_motor=True)
        self.assertEqual(resp.status_code, 200, resp.data)
        motor.refresh_from_db()
        self.assertEqual(motor.status, 'ACTIVE')
        audit = models.AuditLog.objects.get(action='GRID_LOAD_ACTIVATED')
        self.assertTrue(audit.after_values['include_motor'])


class AbandonTests(_Base):

    def test_abandon_needs_a_reason_and_archives_only_its_own_drafts(self):
        pk = self.stage().data['id']
        self.draft(pk)
        other = models.RateGridVersion.objects.create(
            product=models.ProductLine.LIFE, partner_slab=self.slab,
            effective_month=SEP, status=models.GridVersionStatus.DRAFT,
            source_ref='someone else\'s draft')
        self.assertEqual(self.abandon(pk, '   ').status_code, 400)
        self.assertEqual(self.abandon(pk, 'x', user=self.viewer).status_code, 403)
        resp = self.abandon(pk, 'wrong month picked')
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'ABANDONED')
        self.assertEqual(resp.data['close_reason'], 'wrong month picked')
        mine = models.RateGridVersion.objects.get(pk=resp.data['version_ids'][0])
        self.assertEqual(mine.status, 'ARCHIVED')
        other.refresh_from_db()
        self.assertEqual(other.status, 'DRAFT')
        # The key is free again for a corrected load.
        self.assertIsNone(blocking_version_for(models.ProductLine.HEALTH,
                                               self.slab, SEP))
        archived = models.AuditLog.objects.get(
            action='RATE_GRID_VERSION_ARCHIVED')
        self.assertIn('abandoned', archived.after_values['reason'])
        self.assertTrue(models.AuditLog.objects.filter(
            action='GRID_LOAD_ABANDONED').exists())

    def test_a_linted_batch_can_be_abandoned_without_touching_versions(self):
        pk = self.stage().data['id']
        resp = self.abandon(pk, 'superseded by a newer file')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(models.RateGridVersion.objects.count(), 0)
        self.assertEqual(self.draft(pk).status_code, 400)


class CarryCheckTests(_Base):

    def test_prior_table_entries_the_book_does_not_carry_are_named(self):
        # The book declares (Acme General -> ACME, Zenith Insurance -> ZENITH).
        prior = models.MembershipTable.objects.create(
            product=models.ProductLine.HEALTH, name='synth_rate_row',
            source_field='insurer', effective_month=AUG)
        models.MembershipEntry.objects.create(
            table=prior, source_key='Acme General', member_value='ACME')
        models.MembershipEntry.objects.create(
            table=prior, source_key='Acme General', member_value='ACME',
            match_attrs={'plan_family': 'PA'})               # a refinement
        models.MembershipEntry.objects.create(
            table=prior, source_key='Zenith Insurance Company Limited',
            member_value='ZENITH')                            # a human alias
        resp = self.stage()
        self.assertEqual(resp.status_code, 201, resp.data)
        block = resp.data['lint_report']['blocks'][0]
        check = block['carry_check'][0]
        self.assertEqual(check['table'], 'synth_rate_row')
        self.assertEqual(check['prior_month'], '2026-08-01')
        self.assertEqual(check['prior_entries'], 3)
        self.assertEqual(check['not_carried'], 2)
        keys = {(s['source_key'], tuple(sorted(s['match_attrs'].items())))
                for s in check['samples']}
        self.assertEqual(keys, {
            ('Acme General', (('plan_family', 'PA'),)),
            ('Zenith Insurance Company Limited', ()),
        })
        codes = [f['code'] for f in block['findings']]
        self.assertIn('membership_not_carried', codes)
        # Still LINTED: this is a WARN to review, not a refusal.
        self.assertEqual(resp.data['status'], 'LINTED')

    def test_no_prior_table_means_no_carry_check(self):
        resp = self.stage()
        self.assertEqual(resp.data['lint_report']['blocks'][0]['carry_check'], [])


class MatrixAndSeamTests(_Base):

    def test_the_permission_matrix_derives_the_two_rows(self):
        rows = {c['key']: c for g in users.permission_matrix()['groups']
                for c in g['capabilities']}
        self.assertEqual(rows['grid_load_stage']['allow'],
                         {'ADMIN': True, 'OPERATIONS': True, 'FINANCE': True,
                          'VIEWER': False, 'PARTNER': False,
                          'MEMBER': False})
        self.assertEqual(rows['grid_load_activate']['allow'],
                         {'ADMIN': True, 'OPERATIONS': False, 'FINANCE': True,
                          'VIEWER': False, 'PARTNER': False,
                          'MEMBER': False})

    def test_the_declared_shapes_are_the_pinned_books_minus_provenance(self):
        # Each real shape is its pinned book with the per-load provenance
        # (path, md5 pin, month, load_ref) stripped and nothing else changed.
        for code, _label, base in (
                ('JULY_85', None, grid_parse_specs.BOOK_85),
                ('JULY_70', None, grid_parse_specs.BOOK_70),
                ('MAYJUN_85', None, grid_parse_specs.BOOK_85_MAYJUN),
                ('MAYJUN_70', None, grid_parse_specs.BOOK_70_MAYJUN)):
            spec = grid_parse_specs.shape_spec(
                code, 'label', shapes=((code, 'l', base),))
            for gone in ('md5', 'path_rel', 'load_ref', 'effective_month'):
                self.assertNotIn(gone, spec, (code, gone))
            self.assertEqual(spec['blocks'], base['blocks'])
            self.assertEqual(spec['slab_code'], base['slab_code'])
            self.assertEqual(spec['label'], 'label')
        # The loader is surfaced, not changed: the DRAFT path uses the
        # loader's own persist and the blessed DISPLAYED representation.
        self.assertIs(grid_month_load.grid_loader.persist_draft,
                      grid_loader.persist_draft)
        self.assertIs(grid_month_load.grid_loader.activate_version,
                      grid_loader.activate_version)


class HardeningTests(_Base):
    """The refuter round's survivors, each pinned: guarded transitions,
    bounded uploads, purged bytes, pinned shape, no 500s, month tables
    named and undone, blob never listed, admin read-only."""

    def _two_handles(self, pk):
        return (models.GridLoadBatch.objects.get(pk=pk),
                models.GridLoadBatch.objects.get(pk=pk))

    def test_a_stale_handle_cannot_resurrect_an_abandoned_batch(self):
        pk = self.stage().data['id']
        a, b = self._two_handles(pk)
        grid_month_load.abandon(b, actor=self.ops, reason='changed my mind')
        with self.assertRaises(ValueError) as ctx:
            grid_month_load.load_draft(a, actor=self.ops)
        self.assertIn('no longer LINTED', str(ctx.exception))
        self.assertEqual(models.GridLoadBatch.objects.get(pk=pk).status,
                         'ABANDONED')
        self.assertEqual(models.RateGridVersion.objects.count(), 0)

    def test_a_stale_handle_cannot_abandon_an_activated_batch(self):
        pk = self.stage().data['id']
        self.draft(pk)
        a, b = self._two_handles(pk)
        grid_month_load.activate(a, actor=self.fin)
        with self.assertRaises(ValueError) as ctx:
            grid_month_load.abandon(b, actor=self.ops, reason='oops')
        self.assertIn('no longer open', str(ctx.exception))
        batch = models.GridLoadBatch.objects.get(pk=pk)
        self.assertEqual(batch.status, 'ACTIVATED')
        self.assertEqual(models.RateGridVersion.objects.get().status, 'ACTIVE')

    def test_the_upload_is_refused_by_size_before_it_is_read(self):
        big = b'x' * (grid_month_load.MAX_BOOK_BYTES + 1)
        resp = self.stage(data=big)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('limit', resp.data['detail'])
        self.assertEqual(models.GridLoadBatch.objects.count(), 0)

    def test_an_archive_that_unpacks_past_the_cap_is_refused_unopened(self):
        import io
        import zipfile
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as zf:
            zf.writestr('xl/worksheets/sheet1.xml', b'0' * 300_000)
        with mock.patch.object(grid_month_load, 'MAX_UNCOMPRESSED_BYTES',
                               200_000), \
                mock.patch.object(grid_loader, 'parse_book',
                                  side_effect=AssertionError('opened!')):
            resp = self.stage(data=buf.getvalue(), name='bomb.xlsx')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['status'], 'REFUSED')
        self.assertEqual(resp.data['lint_report']['book_findings'][0]['code'],
                         'book_too_large')

    def test_a_refused_batch_keeps_its_md5_but_not_its_bytes(self):
        resp = self.stage(data=b'not a workbook', name='n.txt')
        batch = models.GridLoadBatch.objects.get(pk=resp.data['id'])
        self.assertEqual(batch.status, 'REFUSED')
        self.assertEqual(bytes(batch.book_blob), b'')
        self.assertEqual(batch.book_md5,
                         hashlib.md5(b'not a workbook').hexdigest())
        self.assertEqual(batch.book_size, len(b'not a workbook'))
        audit = models.AuditLog.objects.get(action='GRID_LOAD_STAGED')
        self.assertFalse(audit.after_values['bytes_kept'])

    def test_abandon_drops_the_pinned_bytes(self):
        pk = self.stage().data['id']
        self.abandon(pk, 'superseded')
        self.assertEqual(
            bytes(models.GridLoadBatch.objects.get(pk=pk).book_blob), b'')

    def test_a_shape_that_moved_since_the_lint_refuses_the_draft(self):
        pk = self.stage().data['id']
        drifted = dict(SYNTH_SHAPE, expect_sheets=['SynthHealth', 'Extra'])
        with mock.patch.object(grid_parse_specs, 'DECLARED_SHAPES',
                               (('SYNTH_HEALTH', 'x', drifted),)):
            resp = self.draft(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('changed since this book was linted',
                      resp.data['detail'])
        self.assertEqual(models.RateGridVersion.objects.count(), 0)

    def test_a_retired_shape_is_a_400_not_a_500(self):
        pk = self.stage().data['id']
        with mock.patch.object(grid_parse_specs, 'DECLARED_SHAPES', ()):
            resp = self.draft(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('no longer declared', resp.data['detail'])

    def test_a_database_error_in_the_report_is_not_a_refusal(self):
        from django.db import DatabaseError
        with mock.patch.object(grid_month_load, '_carry_check',
                               side_effect=DatabaseError('db down')):
            with self.assertRaises(DatabaseError):
                grid_month_load.stage(self.book, 'b.xlsx', 'SYNTH_HEALTH',
                                      SEP, '', actor=self.ops)
        self.assertEqual(models.GridLoadBatch.objects.count(), 0)

    def test_month_tables_are_named_and_abandon_undoes_what_draft_created(self):
        resp = self.stage()
        block = resp.data['lint_report']['blocks'][0]
        self.assertEqual(block['month_tables'], [
            {'kind': 'membership_table', 'name': 'synth_rate_row',
             'entries': 2, 'exists': False}])
        self.assertIn('month_tables_go_live_at_draft',
                      [f['code'] for f in block['findings']])
        pk = resp.data['id']
        detail = self.draft(pk).data
        created = detail['lint_report']['draft']['created_tables']
        self.assertEqual(len(created), 1)
        table = models.MembershipTable.objects.get(pk=created[0])
        self.assertFalse(table.is_archived)
        self.assertEqual(table.entries.count(), 2)
        self.abandon(pk, 'wrong file')
        table.refresh_from_db()
        self.assertTrue(table.is_archived)
        archived = models.AuditLog.objects.get(
            action='MEMBERSHIP_TABLE_ARCHIVED')
        self.assertEqual(archived.entity_id, str(table.pk))
        closed = models.AuditLog.objects.get(action='GRID_LOAD_ABANDONED')
        self.assertEqual(closed.after_values['archived_tables'], [table.pk])
        # A second stage of the same book now sees no live table for the
        # month - the key and the tables are free for the corrected load.
        again = self.stage(note='second try')
        self.assertFalse(
            again.data['lint_report']['blocks'][0]['month_tables'][0]['exists'])

    def test_a_table_that_already_existed_is_left_and_named(self):
        # Another load already made the month's table: the draft JOINS it.
        prior = models.MembershipTable.objects.create(
            product=models.ProductLine.HEALTH, name='synth_rate_row',
            source_field='insurer', effective_month=SEP)
        pk = self.stage().data['id']
        detail = self.draft(pk).data
        draft = detail['lint_report']['draft']
        self.assertEqual(draft['created_tables'], [])
        self.assertEqual(len(draft['entries_added_to_existing_tables']), 2)
        self.abandon(pk, 'not mine to purge')
        prior.refresh_from_db()
        self.assertFalse(prior.is_archived)
        self.assertEqual(prior.entries.count(), 2)
        closed = models.AuditLog.objects.get(action='GRID_LOAD_ABANDONED')
        self.assertEqual(
            len(closed.after_values['entries_left_in_existing_tables']), 2)

    def test_activate_is_offered_only_while_a_draft_is_left_and_outside_activation_reconciles(self):
        pk = self.stage().data['id']
        self.draft(pk)
        version = models.RateGridVersion.objects.get()
        grid_loader.activate_version(version)          # the CLI got there first
        self.client.force_authenticate(self.fin)
        detail = self.client.get('/api/grids/loads/%d/' % pk).data
        self.assertEqual(detail['version_counts'],
                         {'draft': 0, 'active': 1, 'archived': 0})
        self.assertTrue(detail['actions']['activate'])   # reconcile is offered
        resp = self.activate(pk)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'ACTIVATED')
        audit = models.AuditLog.objects.get(action='GRID_LOAD_ACTIVATED')
        self.assertTrue(audit.after_values['activated_outside_batch'])

    def test_the_list_and_detail_reads_never_select_the_blob(self):
        from core import views
        pk = self.stage().data['id']
        self.assertNotIn('book_blob',
                         str(grid_month_load.index_queryset().query))
        instance = views._grid_load_or_404(pk)
        self.assertIn('book_blob', instance.get_deferred_fields())

    def test_admin_registration_is_read_only_and_hides_the_blob(self):
        from django.contrib import admin as dj_admin
        from django.test import RequestFactory
        ma = dj_admin.site._registry[models.GridLoadBatch]
        request = RequestFactory().get('/admin/')
        request.user = models.User.objects.create_superuser(
            'root', 'root@example.com', 'x', role=models.Role.ADMIN)
        self.assertFalse(ma.has_add_permission(request))
        self.assertFalse(ma.has_change_permission(request))
        self.assertFalse(ma.has_delete_permission(request))
        self.assertIn('book_blob', ma.exclude)

    def test_the_actor_rows_carry_the_person_s_name_not_the_login(self):
        # The screen's timeline and list rows say WHO acted; the directory
        # name, not the username (the first cut returned 'ops' for every
        # actor because it read a `name` attribute the User has never had).
        self.ops.first_name, self.ops.last_name = 'Pooja', 'Rao'
        self.ops.save(update_fields=['first_name', 'last_name'])
        resp = self.stage()
        self.assertEqual(resp.data['created_by'],
                         {'id': self.ops.pk, 'username': 'ops',
                          'name': 'Pooja Rao'})
        # No name on record -> the username, never an empty string.
        self.assertEqual(
            grid_month_load._user(self.fin)['name'], self.fin.username)

    def test_every_act_time_is_sent_in_the_installation_s_timezone(self):
        # The screen renders the clock digits it is given. Approvals,
        # Ledger and Payouts all localtime() before isoformat(); this
        # surface must agree with them or the same act reads 05:52 here
        # and 11:22 in the Audit Log (the s107 follow-on 23 review round).
        from datetime import datetime
        from django.utils import timezone as dj_timezone
        pk = self.stage().data['id']
        self.draft(pk)
        detail = self.activate(pk).data
        batch = models.GridLoadBatch.objects.get(pk=pk)
        for field, sent in (('created_at', detail['created_at']),
                            ('drafted_at', detail['drafted_at']),
                            ('activated_at', detail['activated_at'])):
            local = dj_timezone.localtime(getattr(batch, field))
            self.assertEqual(datetime.fromisoformat(sent), local)
            self.assertEqual(datetime.fromisoformat(sent).utcoffset(),
                             local.utcoffset())
            self.assertEqual(sent[11:16], local.strftime('%H:%M'))

    def test_a_block_whose_key_is_taken_names_no_month_tables(self):
        # The DRAFT step skips such a block whole, so it creates none of
        # the month's tables - naming them (and warning that they go live)
        # contradicted the key_already_loaded WARN beside it.
        models.RateGridVersion.objects.create(
            product=models.ProductLine.HEALTH, partner_slab=self.slab,
            effective_month=SEP, status=models.GridVersionStatus.ACTIVE,
            source_ref='an earlier load')
        block = self.stage().data['lint_report']['blocks'][0]
        codes = {f['code'] for f in block['findings']}
        self.assertIn('key_already_loaded', codes)
        self.assertEqual(block['month_tables'], [])
        self.assertNotIn('month_tables_go_live_at_draft', codes)

    def test_a_pk_past_64_bits_is_a_404_not_a_database_overflow(self):
        # A URL <int:pk> is an unbounded Python int; past 64 bits the driver
        # raises (OverflowError on sqlite, DataError on postgres) and DRF
        # turns neither into a response. Found by the slice D review round,
        # which reaches this surface too.
        huge = 2 ** 63
        self.client.force_authenticate(self.fin)
        self.assertEqual(
            self.client.get('/api/grids/loads/%d/' % huge).status_code, 404)
        self.assertEqual(
            self.client.post('/api/grids/loads/%d/draft/' % huge).status_code,
            404)

    def test_the_audit_action_tuple_is_the_writer_set(self):
        self.assertEqual(set(grid_month_load.GRID_LOAD_AUDIT_ACTIONS), {
            'GRID_LOAD_STAGED', 'GRID_LOAD_DRAFTED', 'GRID_LOAD_ACTIVATED',
            'GRID_LOAD_ABANDONED', 'MEMBERSHIP_TABLE_ARCHIVED'})


# ---------------------------------------------------------------------------
# GRIDSHAPE-1 (s109 follow-on 15): the slab-signature check
# ---------------------------------------------------------------------------
# The books carry no text naming their slab; the rates do - the 70% book
# prints clean two-decimal percents everywhere (measured: 322/294/234 cells,
# zero exceptions) and the 85% book prints base x 85/70, off the lattice on
# 76-93 cells. Before this check a wrong-slab stage LINTED with 0 blocking
# findings (the real 85% 11-Aug book under MAYJUN_70, measured 2026-09-16)
# and only the reviewer's cell preview stood before activation.

CLEAN_RATES = {'C7': 0.24, 'D7': 0.10, 'E7': 0,
               'C8': 0.115, 'D8': 0.0075, 'E8': 0.02}
GROSSED_RATES = {coord: value * 85 / 70
                 for coord, value in CLEAN_RATES.items()}
_SIG_TITLES = {'B2': 'Partner Health Grid',
               'B7': 'Acme General', 'B8': 'Zenith Insurance'}
_SIG_FMTS = {'SynthHealth': {c: '0.00%' for c in CLEAN_RATES}}

SLAB_SHAPES = (
    ('SIG_70', '70% synthetic shape', dict(SYNTH_SHAPE, slab_code='TYPE_1')),
    ('SIG_85', '85% synthetic shape', dict(SYNTH_SHAPE, slab_code='TYPE_2')),
)


def _sig_book(rates):
    return build_book({'SynthHealth': dict(_SIG_TITLES, **rates)},
                      formats=_SIG_FMTS).getvalue()


class SlabSignatureTests(_Base):

    def setUp(self):
        super().setUp()
        for code, pct in (('TYPE_1', 70), ('TYPE_2', 85)):
            models.PartnerSlab.objects.create(code=code, label=code,
                                              slab_pct=pct)
        patcher = mock.patch.object(grid_parse_specs, 'DECLARED_SHAPES',
                                    SLAB_SHAPES)
        patcher.start()
        self.addCleanup(patcher.stop)

    def _signature_findings(self, resp):
        return [f for f in resp.data['lint_report']['book_findings']
                if f['code'] == 'slab_rate_signature']

    def test_the_85_book_under_the_70_shape_is_refused(self):
        resp = self.stage(data=_sig_book(GROSSED_RATES), shape='SIG_70')
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['status'], 'REFUSED')
        self.assertTrue(resp.data['blocking'])
        finding = self._signature_findings(resp)[0]
        self.assertEqual(finding['severity'], grid_loader.SEV_BLOCKING)
        self.assertIn('not clean two-decimal percents', finding['message'])
        self.assertIn('x 17/14', finding['message'])
        self.assertEqual(models.RateGridVersion.objects.count(), 0)

    def test_the_70_book_under_the_85_shape_is_refused(self):
        resp = self.stage(data=_sig_book(CLEAN_RATES), shape='SIG_85')
        self.assertEqual(resp.data['status'], 'REFUSED')
        finding = self._signature_findings(resp)[0]
        self.assertEqual(finding['severity'], grid_loader.SEV_BLOCKING)
        self.assertIn('the 70% base book staged under a TYPE_2 shape',
                      finding['message'])

    def test_the_right_pairs_still_lint_with_no_signature_finding(self):
        for rates, shape in ((CLEAN_RATES, 'SIG_70'),
                             (GROSSED_RATES, 'SIG_85')):
            resp = self.stage(data=_sig_book(rates), shape=shape)
            self.assertEqual(resp.data['status'], 'LINTED', (shape, resp.data))
            self.assertEqual(self._signature_findings(resp), [], shape)

    def test_an_undeclared_slab_gets_an_info_and_the_check_stands_down(self):
        # _Base's SYN_L slab declares no signature; the synthetic display
        # book carries a grossed cell (29.142857%), and must still LINT.
        patcher = mock.patch.object(grid_parse_specs, 'DECLARED_SHAPES',
                                    SYNTH_SHAPES)
        patcher.start()
        self.addCleanup(patcher.stop)
        resp = self.stage()
        self.assertEqual(resp.data['status'], 'LINTED')
        finding = self._signature_findings(resp)[0]
        self.assertEqual(finding['severity'], grid_loader.SEV_INFO)
        self.assertIn('did not run', finding['message'])

    def test_the_declared_signatures_are_pinned(self):
        self.assertEqual(grid_loader.SLAB_RATE_SIGNATURES,
                         {'TYPE_1': (1, 1), 'TYPE_2': (17, 14)})
