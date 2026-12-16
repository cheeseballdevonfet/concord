"""VOLUME-GRIDS-1: the volume grid type loaded from the Grid Loads screen.

  * SYNTHETIC, always run: a shape that reads ONE grid from TWO files goes
    through the real endpoints - stage (both files pinned), draft (one
    version, the declared names applied), activate - and a policy under the
    master's name prices. Every refusal is exercised: a missing file, the
    files the wrong way round, a moved md5, a refused name.
  * THE REAL FILES, skipped where `client_data/` is absent: the three
    volume shapes (health from two files, motor, life) are staged, drafted
    and activated on the TEST database, and policies price at the rates the
    sheets show.
"""
import io
import os
from datetime import date
from decimal import Decimal
from unittest import mock

import openpyxl
from django.conf import settings
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.core.management.base import CommandError
from rest_framework.test import APITestCase

from core import (grid_membership, grid_month_load, grid_name_maps,
                  grid_parse_specs,
                  grid_slab_specs, models, motor_basis, partner_slabs,
                  rate_resolver, volume_slabs)
from core.tests_grid_join import _FRESH_SPEC, _RENEWAL_SPEC
from core.tests_rate_resolver import seed_config
from core.tests_volume_slabs import H, M, NOV, OCT, make_batch, set_config

ROOT = os.path.dirname(str(settings.BASE_DIR))
ACME = 'Acme Health Insurance Company Limited'

SYNTH_JOINED = {
    'slab_code': 'VOL_SYN',
    'join_block_id': 'synth_joined',
    'parts': [
        {'key': 'slab', 'label': 'Slab file (fresh)',
         'book': {'label': 'slab', 'md5': 'never-checked-on-the-screen',
                  'path_rel': 'nowhere', 'expect_sheets': ['Slab'],
                  'blocks': [_FRESH_SPEC]},
         'block_id': 'fresh_half'},
        {'key': 'renewal', 'label': 'Renewal file',
         'book': {'label': 'renewal', 'expect_sheets': ['Renewal'],
                  'blocks': [_RENEWAL_SPEC]},
         'block_id': 'renewal_half'},
    ],
    'expect_sheets': [],
    'blocks': [{'block_id': 'synth_joined', 'product': H}],
}
SYNTH_SHAPES = (('SYNTH_VOLUME', 'Synthetic volume health (two files)',
                 SYNTH_JOINED),)
SYNTH_SEED = {'VOL_SYN': {'code': 'VOL_SYN', 'label': 'Synthetic volume',
                          'slab_pct': '85', 'is_volume': True}}
SYNTH_PAIRS = [grid_name_maps.NamePair(
    product=H, table='health_volume_row', source_key=ACME,
    member_value='VROW_ONE', provenance='synthetic pair')]


def _book(sheet_name, fill):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = sheet_name
    ws['B2'] = 'Partner Health Grid'
    fill(ws)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()


def slab_file():
    def fill(ws):
        ws['B6'] = 'Acme Health, Beta Health'
        ws['B7'] = 'Gamma Health'
        for row, values in ((6, (0.29, 0.33354, 0.376975, 0.420495)),
                            (7, (0.18, 0.206975, 0.234005, 0.261035))):
            for col, value in zip('DEFG', values):
                ws['%s%d' % (col, row)] = value
                ws['%s%d' % (col, row)].number_format = '0.0%'
    return _book('Slab', fill)


def renewal_file(row_8='Gamma Health'):
    def fill(ws):
        ws['B7'] = 'Acme Health,Beta Health'
        ws['B8'] = row_8
        for row, (port, ren) in ((7, (0, 0.1214285)), (8, (0, 0.1275))):
            ws['D%d' % row] = port
            ws['E%d' % row] = ren
            for col in 'DE':
                ws['%s%d' % (col, row)].number_format = '0%'
    return _book('Renewal', fill)


class _Api(APITestCase):
    def users(self):
        self.ops = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.fin = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)

    def stage(self, shape, files, month='2026-11', note='November grid'):
        self.client.force_authenticate(self.ops)
        body = {'shape': shape, 'effective_month': month, 'note': note}
        for n, (name, data) in enumerate(files, start=1):
            body['file' if n == 1 else 'file_%d' % n] = SimpleUploadedFile(
                name, data)
        return self.client.post('/api/grids/loads/', body, format='multipart')

    def draft(self, pk):
        self.client.force_authenticate(self.ops)
        return self.client.post('/api/grids/loads/%d/draft/' % pk)

    def activate(self, pk, **body):
        self.client.force_authenticate(self.fin)
        return self.client.post('/api/grids/loads/%d/activate/' % pk, body,
                                format='json')

    def abandon(self, pk, reason='wrong file'):
        self.client.force_authenticate(self.ops)
        return self.client.post('/api/grids/loads/%d/abandon/' % pk,
                                {'reason': reason}, format='json')


class TwoFileLoadTests(_Api):
    def setUp(self):
        self.users()
        seed_config(month=OCT)
        set_config()
        for target, name, value in (
                (grid_parse_specs, 'DECLARED_SHAPES', ()),
                (grid_month_load, 'VOLUME_SHAPES', SYNTH_SHAPES),
                (grid_month_load, 'SLAB_SEEDS', SYNTH_SEED),
                (grid_name_maps, 'PAIRS', SYNTH_PAIRS)):
            patcher = mock.patch.object(target, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.files = [('slab.xlsx', slab_file()),
                      ('renewal.xlsx', renewal_file())]

    def loaded(self):
        pk = self.stage('SYNTH_VOLUME', self.files).data['id']
        self.assertEqual(self.draft(pk).status_code, 200)
        self.assertEqual(self.activate(pk).status_code, 200)
        return pk

    def test_the_screen_is_told_which_files_a_shape_takes(self):
        self.client.force_authenticate(self.ops)
        shape = self.client.get('/api/grids/loads/').data['shapes'][0]
        self.assertEqual(shape['code'], 'SYNTH_VOLUME')
        self.assertEqual(shape['slab_code'], 'VOL_SYN')
        self.assertEqual(shape['files'], [
            {'key': 'slab', 'label': 'Slab file (fresh)'},
            {'key': 'renewal', 'label': 'Renewal file'}])
        single = grid_month_load.shape_choices(
            (('ONE', 'one', {'slab_code': 'X', 'expect_sheets': [],
                             'blocks': []}),))
        self.assertEqual(single[0]['files'],
                         [{'key': 'book', 'label': 'Rate book'}])

    def test_one_file_for_a_two_file_shape_is_refused_by_name(self):
        resp = self.stage('SYNTH_VOLUME', self.files[:1])
        self.assertEqual(resp.status_code, 400)
        self.assertIn('takes 2 file(s)', resp.data['detail'])
        self.assertIn('Renewal file', resp.data['detail'])
        self.assertEqual(models.GridLoadBatch.objects.count(), 0)
        self.assertEqual(models.PartnerSlab.objects.filter(
            code='VOL_SYN').count(), 0)

    def test_stage_pins_both_files_and_makes_the_grid_type_once(self):
        resp = self.stage('SYNTH_VOLUME', self.files)
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['status'], 'LINTED')
        self.assertEqual([f['filename'] for f in resp.data['files']],
                         ['slab.xlsx', 'renewal.xlsx'])
        self.assertEqual([f['label'] for f in resp.data['files']],
                         ['Slab file (fresh)', 'Renewal file'])
        batch = models.GridLoadBatch.objects.get()
        extra = models.GridLoadBook.objects.get(batch=batch)
        self.assertEqual((extra.part, extra.part_key), (2, 'renewal'))
        self.assertEqual(bytes(extra.book_blob), self.files[1][1])
        self.assertEqual(extra.book_md5, resp.data['files'][1]['md5'])
        self.assertEqual(bytes(batch.book_blob), self.files[0][1])
        self.assertEqual(models.RateGridVersion.objects.count(), 0)
        slab = models.PartnerSlab.objects.get(code='VOL_SYN')
        self.assertTrue(slab.is_volume)
        audit = models.AuditLog.objects.get(action='GRID_LOAD_STAGED')
        self.assertEqual(audit.after_values['slab_created']['code'],
                         'VOL_SYN')
        self.assertEqual(len(audit.after_values['files']), 2)
        # A second stage reuses the grid type and says nothing about it.
        self.stage('SYNTH_VOLUME', self.files, note='again')
        self.assertEqual(models.PartnerSlab.objects.filter(
            code='VOL_SYN').count(), 1)
        latest = models.AuditLog.objects.filter(
            action='GRID_LOAD_STAGED').order_by('-pk').first()
        self.assertNotIn('slab_created', latest.after_values)

    def test_the_report_is_one_joined_block(self):
        report = self.stage('SYNTH_VOLUME', self.files).data['lint_report']
        self.assertEqual([b['block_id'] for b in report['blocks']],
                         ['synth_joined'])
        self.assertEqual(report['blocks'][0]['stats']['cells'], 12)
        self.assertEqual(report['sheets'],
                         ['File 1: Slab', 'File 2: Renewal'])
        self.assertEqual(report['loadable_blocks'], 1)

    def test_the_files_the_wrong_way_round_are_refused(self):
        resp = self.stage('SYNTH_VOLUME', self.files[::-1])
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['status'], 'REFUSED')
        self.assertFalse(models.GridLoadBook.objects.exists())
        self.assertEqual(bytes(models.GridLoadBatch.objects.get().book_blob),
                         b'')

    def test_halves_that_disagree_are_refused(self):
        files = [self.files[0], ('renewal.xlsx', renewal_file('Acme Health'))]
        resp = self.stage('SYNTH_VOLUME', files)
        self.assertEqual(resp.data['status'], 'REFUSED')
        codes = [f['code'] for b in resp.data['lint_report']['blocks']
                 for f in b['findings']]
        self.assertIn('join_membership_conflict', codes)

    def test_draft_loads_one_version_and_applies_the_declared_names(self):
        pk = self.stage('SYNTH_VOLUME', self.files).data['id']
        resp = self.draft(pk)
        self.assertEqual(resp.status_code, 200, resp.data)
        version = models.RateGridVersion.objects.get()
        self.assertEqual(version.cells.count(), 12)
        self.assertEqual(version.status, models.GridVersionStatus.DRAFT)
        files = resp.data['files']
        self.assertIn('md5=%s+%s' % (files[0]['md5'], files[1]['md5']),
                      version.source_ref)
        names = resp.data['lint_report']['draft']['names']
        self.assertEqual(names['tables'], ['%s.health_volume_row' % H])
        self.assertEqual((names['declared'], names['added'],
                          names['already_present'], names['refused']),
                         (1, 1, 0, []))
        entry = models.MembershipEntry.objects.get(source_key=ACME)
        self.assertEqual(entry.member_value, 'VROW_ONE')
        self.assertEqual(entry.table.effective_month, NOV)
        alias = models.AuditLog.objects.get(action='MEMBERSHIP_ALIAS_ADDED')
        self.assertEqual(alias.actor, self.ops)
        drafted = models.AuditLog.objects.get(action='GRID_LOAD_DRAFTED')
        self.assertEqual(drafted.after_values['names_added'], 1)
        self.assertEqual(drafted.after_values['names_refused'], 0)

    def test_a_policy_under_the_masters_name_prices_after_activation(self):
        self.loaded()
        slab = models.PartnerSlab.objects.get(code='VOL_SYN')
        partner = models.Partner.objects.create(
            name='Volume partner', partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)
        partner_slabs.assign_slab(partner, slab, OCT)
        batch = make_batch()

        def policy(no, plan_type, net, product=H, insurer=ACME):
            return models.Policy.objects.create(
                policy_no=no, partner=partner, product=product,
                insurer=insurer, net_premium=Decimal(net),
                plan_type=plan_type, issue_date=date(2026, 11, 10),
                ingestion_batch=batch, source=models.PolicySource.UPLOAD)
        fresh = policy('V-1', 'Fresh', '250000')
        renewal = policy('V-2', 'Renewal', '50000')
        policy('V-3', 'Fresh', '300000', product=M, insurer='Road Motor')
        got = rate_resolver.resolve_rate(fresh)
        self.assertFalse(got.is_hold, got.hold_reason)
        self.assertEqual(got.rate, Decimal('33.4'))      # Rs 2 lakh column
        got = rate_resolver.resolve_rate(renewal)
        self.assertFalse(got.is_hold, got.hold_reason)
        self.assertEqual(got.rate, Decimal('12'))

    def test_the_calculation_run_pays_from_the_grid_loaded_on_the_screen(
            self):
        """File -> screen -> the production calculation run: the record
        carries the rate the sheet shows for the slab the month earned,
        and a month that misses the book share is paid the No commitment
        column, with the reason."""
        # RECALIBRATED s117 (D-105, Pooja 2026-12-16: "we pay at the
        # no-commitment rate in the volume grids"): the lopsided partner
        # was asserted HELD while nobody had said what a missed share pays.
        from core import calc_runs
        self.loaded()
        slab = models.PartnerSlab.objects.get(code='VOL_SYN')
        batch = make_batch()

        def partner(name):
            made = models.Partner.objects.create(
                name=name, partner_type=models.PartnerType.TYPE_1,
                gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)
            partner_slabs.assign_slab(made, slab, OCT)
            return made

        def policy(owner, no, plan_type, net, product=H, insurer=ACME):
            return models.Policy.objects.create(
                policy_no=no, partner=owner, product=product,
                insurer=insurer, net_premium=Decimal(net),
                plan_type=plan_type, issue_date=date(2026, 11, 10),
                ingestion_batch=batch, source=models.PolicySource.UPLOAD)
        good = partner('Balanced volume partner')
        fresh = policy(good, 'C-1', 'Fresh', '250000')
        renewal = policy(good, 'C-2', 'Renewal', '50000')
        policy(good, 'C-3', 'Fresh', '300000', product=M,
               insurer='Road Motor')
        lopsided = partner('Health-only volume partner')
        alone = policy(lopsided, 'C-4', 'Fresh', '250000')
        calc_runs.run_cycle(NOV)

        def record(item):
            return models.CommissionRecord.objects.get(policy=item)
        paid = record(fresh)
        self.assertEqual(paid.status, models.CommissionStatus.CALCULATED,
                         paid.hold_reason)
        self.assertEqual(paid.rate_used, Decimal('33.4'))
        self.assertGreater(paid.net_payable, 0)
        self.assertIn('SLAB_2L', repr(paid.applied_rules))
        kept = record(renewal)
        self.assertEqual(kept.status, models.CommissionStatus.CALCULATED,
                         kept.hold_reason)
        self.assertEqual(kept.rate_used, Decimal('12'))
        held = record(alone)
        self.assertEqual(held.status, models.CommissionStatus.CALCULATED,
                         held.hold_reason)
        self.assertEqual(held.rate_used, Decimal('29'))  # No commitment
        self.assertIn('Motor share of the book', repr(held.applied_rules))
        self.assertGreater(held.net_payable, 0)
        self.assertLess(held.net_payable, paid.net_payable)

    def test_a_refused_name_applies_none_and_the_draft_stands(self):
        bad = SYNTH_PAIRS + [grid_name_maps.NamePair(
            product=H, table='health_volume_row', source_key='Other Ltd',
            member_value='VROW_NOWHERE', provenance='synthetic bad pair')]
        pk = self.stage('SYNTH_VOLUME', self.files).data['id']
        with mock.patch.object(grid_name_maps, 'PAIRS', bad):
            resp = self.draft(pk)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'DRAFTED')
        names = resp.data['lint_report']['draft']['names']
        self.assertEqual(names['added'], 0)
        self.assertEqual([r['source_key'] for r in names['refused']],
                         ['Other Ltd'])
        self.assertFalse(models.MembershipEntry.objects.filter(
            source_key=ACME).exists())
        self.assertFalse(models.AuditLog.objects.filter(
            action='MEMBERSHIP_ALIAS_ADDED').exists())

    def test_the_shell_command_and_the_draft_step_share_one_apply(self):
        """map_grid_names and the DRAFT step classify by ONE piece of code
        (grid_membership.classify_pairs): what it refuses stops the command
        before anything is written, and what the draft already put on is
        'already present' to the command - never added twice."""
        self.loaded()
        out = io.StringIO()
        call_command('map_grid_names', '--month', '2026-11-01', '--apply',
                     stdout=out)
        self.assertIn('Applied: 0 added (audited), 1 already present',
                      out.getvalue())
        self.assertEqual(models.MembershipEntry.objects.filter(
            source_key=ACME).count(), 1)
        refusal = [(SYNTH_PAIRS[0], 'refused by the shared pass')]
        with mock.patch.object(grid_membership, 'classify_pairs',
                               return_value=([], refusal, [])) as shared:
            with self.assertRaises(CommandError) as ctx:
                call_command('map_grid_names', '--month', '2026-11-01',
                             '--apply', stdout=io.StringIO())
        self.assertIn('ABORTED before writing anything', str(ctx.exception))
        self.assertEqual(shared.call_count, 1)
        self.assertEqual(shared.call_args.args[0], SYNTH_PAIRS)

    def _prior_list(self, *entries):
        table = models.MembershipTable.objects.create(
            product=H, name='health_volume_row', source_field='insurer',
            effective_month=OCT)
        for key, value in entries:
            models.MembershipEntry.objects.create(
                table=table, source_key=key, member_value=value)
        return table

    BOOK_LIST = (('Acme Health', 'VROW_ONE'), ('Beta Health', 'VROW_ONE'),
                 ('Gamma Health', 'VROW_TWO'), (ACME, 'VROW_ONE'))

    def _guarded(self):
        guarded = dict(SYNTH_JOINED, keeps_shared_tables=True)
        return mock.patch.object(
            grid_month_load, 'VOLUME_SHAPES',
            (('SYNTH_VOLUME', 'Synthetic volume health', guarded),))

    def test_a_volume_file_may_not_change_a_list_other_grids_read(self):
        """Insurer lists are picked by MONTH for every grid type. A layout
        marked keeps_shared_tables refuses a draft whose list differs from
        the month before - nothing is loaded and no name goes on."""
        self._prior_list(*self.BOOK_LIST, ('Zed Health', 'VROW_TWO'))
        with self._guarded():
            pk = self.stage('SYNTH_VOLUME', self.files).data['id']
            resp = self.draft(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('would change what the standard grids read from '
                      'Nov 2026', resp.data['detail'])
        self.assertIn('1 entry differ from Oct 2026', resp.data['detail'])
        self.assertEqual(models.RateGridVersion.objects.count(), 0)
        self.assertFalse(models.MembershipTable.objects.filter(
            effective_month=NOV).exists())
        self.assertFalse(models.AuditLog.objects.filter(
            action='MEMBERSHIP_ALIAS_ADDED').exists())
        self.assertEqual(models.GridLoadBatch.objects.get(pk=pk).status,
                         models.GridLoadStatus.LINTED)

    def test_the_same_list_as_the_month_before_loads(self):
        self._prior_list(*self.BOOK_LIST)
        with self._guarded():
            pk = self.stage('SYNTH_VOLUME', self.files).data['id']
            resp = self.draft(pk)
        self.assertEqual(resp.status_code, 200, resp.data)
        self.assertEqual(resp.data['status'], 'DRAFTED')

    def test_an_unmarked_layout_may_still_bring_a_new_list(self):
        """The standard layouts are unchanged: a month's book is the truth
        for its month, and the lint says what it does not carry."""
        self._prior_list(*self.BOOK_LIST, ('Zed Health', 'VROW_TWO'))
        pk = self.stage('SYNTH_VOLUME', self.files).data['id']
        self.assertEqual(self.draft(pk).status_code, 200)

    def test_a_moved_second_file_refuses_the_draft(self):
        pk = self.stage('SYNTH_VOLUME', self.files).data['id']
        models.GridLoadBook.objects.filter(batch_id=pk).update(
            book_blob=renewal_file('Delta Health'))
        resp = self.draft(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('file 2', resp.data['detail'])
        self.assertEqual(models.RateGridVersion.objects.count(), 0)

    def test_a_missing_second_file_refuses_the_draft(self):
        pk = self.stage('SYNTH_VOLUME', self.files).data['id']
        models.GridLoadBook.objects.filter(batch_id=pk).delete()
        resp = self.draft(pk)
        self.assertEqual(resp.status_code, 400)
        self.assertIn('holds 1 file(s)', resp.data['detail'])

    def test_abandon_drops_every_file_and_the_names_with_the_table(self):
        pk = self.stage('SYNTH_VOLUME', self.files).data['id']
        self.draft(pk)
        self.assertEqual(self.abandon(pk).status_code, 200)
        self.assertEqual(bytes(models.GridLoadBook.objects.get().book_blob),
                         b'')
        self.assertEqual(bytes(models.GridLoadBatch.objects.get().book_blob),
                         b'')
        table = models.MembershipTable.objects.get(name='health_volume_row')
        self.assertTrue(table.is_archived)
        # The key is free again and a corrected load brings the names back.
        again = self.stage('SYNTH_VOLUME', self.files, note='corrected')
        resp = self.draft(again.data['id'])
        self.assertEqual(resp.data['lint_report']['draft']['names']['added'],
                         1)

    def test_a_single_file_shape_still_takes_exactly_one(self):
        single = dict(SYNTH_JOINED['parts'][0]['book'], slab_code='VOL_SYN')
        shapes = (('SYNTH_ONE', 'one file', single),)
        with mock.patch.object(grid_month_load, 'VOLUME_SHAPES', shapes):
            two = self.stage('SYNTH_ONE', self.files)
            self.assertEqual(two.status_code, 400)
            self.assertIn('takes 1 file(s)', two.data['detail'])
            one = self.stage('SYNTH_ONE', self.files[:1])
            self.assertEqual(one.status_code, 201, one.data)
            self.assertEqual(one.data['status'], 'LINTED')
            self.assertEqual(len(one.data['files']), 1)
            self.assertFalse(models.GridLoadBook.objects.exists())


def _real(spec):
    return os.path.join(ROOT, *spec['path_rel'].split('/'))


REAL_FILES = (grid_slab_specs.SLAB_BOOK_HEALTH,
              grid_slab_specs.VOLUME_BOOK_HEALTH,
              grid_slab_specs.SLAB_BOOK_MOTOR,
              grid_slab_specs.VOLUME_BOOK_LINES)


class RealVolumeMonthFromTheScreenTests(_Api):
    """The client's four files through the real endpoints, TEST database."""

    def setUp(self):
        if not all(os.path.exists(_real(spec)) for spec in REAL_FILES):
            self.skipTest('client_data volume books not present')
        self.users()
        seed_config(month=OCT)
        set_config()
        motor_basis.load_motor_basis_matrix(OCT)
        self.data = {spec['md5']: open(_real(spec), 'rb').read()
                     for spec in REAL_FILES}

    def file(self, spec):
        return (os.path.basename(spec['path_rel']), self.data[spec['md5']])

    def load(self, shape, specs, **activate):
        resp = self.stage(shape, [self.file(s) for s in specs])
        self.assertEqual(resp.status_code, 201, resp.data)
        self.assertEqual(resp.data['status'], 'LINTED',
                         resp.data['lint_report'])
        pk = resp.data['id']
        drafted = self.draft(pk)
        self.assertEqual(drafted.status_code, 200, drafted.data)
        names = drafted.data['lint_report']['draft']['names']
        self.assertEqual(names['refused'], [], names)
        done = self.activate(pk, **activate)
        self.assertEqual(done.status_code, 200, done.data)
        self.assertEqual(done.data['status'], 'ACTIVATED')
        return drafted.data

    def test_the_screen_offers_the_three_volume_shapes(self):
        self.client.force_authenticate(self.ops)
        shapes = {s['code']: s
                  for s in self.client.get('/api/grids/loads/').data['shapes']}
        self.assertEqual(len(shapes['VOLUME_HEALTH']['files']), 2)
        self.assertEqual(len(shapes['VOLUME_MOTOR']['files']), 1)
        self.assertEqual(len(shapes['VOLUME_LIFE']['files']), 1)
        self.assertEqual(shapes['JULY_85']['files'],
                         [{'key': 'book', 'label': 'Rate book'}])
        for code in ('VOLUME_HEALTH', 'VOLUME_MOTOR', 'VOLUME_LIFE'):
            self.assertEqual(shapes[code]['slab_code'], 'VOL_85')

    def test_health_motor_and_life_load_and_price(self):
        health = self.load('VOLUME_HEALTH',
                           [grid_slab_specs.SLAB_BOOK_HEALTH,
                            grid_slab_specs.VOLUME_BOOK_HEALTH])
        motor = self.load('VOLUME_MOTOR', [grid_slab_specs.SLAB_BOOK_MOTOR],
                          include_motor=True)
        life = self.load('VOLUME_LIFE', [grid_slab_specs.VOLUME_BOOK_LINES])
        slab = models.PartnerSlab.objects.get(code='VOL_85')
        self.assertTrue(slab.is_volume)
        # The new grid type lists AFTER the standard ones in the drawer.
        for code, pct, order in (('TYPE_1', 70, 1), ('TYPE_2', 85, 2)):
            models.PartnerSlab.objects.create(code=code, label=code,
                                              slab_pct=pct, ordering=order)
        self.client.force_authenticate(self.fin)
        listed = [s['code']
                  for s in self.client.get('/api/partners/slabs/').data]
        self.assertEqual(listed, ['TYPE_1', 'TYPE_2', 'VOL_85'])
        cells = {v.product: v.cells.count()
                 for v in models.RateGridVersion.objects.filter(
                     partner_slab=slab,
                     status=models.GridVersionStatus.ACTIVE)}
        self.assertEqual(cells, {H: 140, M: 120,
                                 models.ProductLine.LIFE: 216})
        health_names = health['lint_report']['draft']['names']
        self.assertEqual(health_names['added'], len(
            [p for p in grid_name_maps.PAIRS
             if p.table == grid_name_maps.VOLUME_ROW_TABLE]))
        self.assertEqual(
            motor['lint_report']['draft']['names']['added'],
            len(grid_name_maps.VOLUME_MOTOR_LABELS))
        # Life reads the standard life tables, made for this month by this
        # load: every declared life name goes on them, none refused.
        life_names = life['lint_report']['draft']['names']
        self.assertEqual(life_names['added'], life_names['declared'])

        partner = models.Partner.objects.create(
            name='Volume partner', partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)
        partner_slabs.assign_slab(partner, slab, OCT)
        batch = make_batch()
        seq = [0]

        def policy(product, insurer, plan_type='Fresh', net='60000', **more):
            seq[0] += 1
            return models.Policy.objects.create(
                policy_no='VSC-%03d' % seq[0], partner=partner,
                product=product, insurer=insurer, net_premium=Decimal(net),
                plan_type=plan_type, issue_date=date(2026, 11, 10),
                ingestion_batch=batch, source=models.PolicySource.UPLOAD,
                **more)
        manipal = 'Manipal Cigna Health Insurance Company Limited'
        fresh = policy(H, manipal, sum_insured=Decimal('500000'))
        renewal = policy(H, 'Tata AIG General Insurance Company Limited',
                         plan_type='Renewal', sum_insured=Decimal('1500000'))
        car = policy(M, 'Tata AIG General Insurance Company Limited',
                     od_amount=Decimal('20000'), vehicle_type='PVT - 4W',
                     product_attributes={'type_of_policy': 'OD'})
        expected = ((fresh, '23.2'), (renewal, '12'), (car, '18.0'))
        for item, rate in expected:
            got = rate_resolver.resolve_rate(item)
            self.assertFalse(got.is_hold, got.hold_reason)
            self.assertEqual(got.rate, Decimal(rate), item.policy_no)
        present, token, why, _meta = volume_slabs.slab_for_policy(fresh)
        self.assertTrue(present, why)
        self.assertEqual(str(token), str(models.CommitmentSlab.NONE))

    def _standard_july(self):
        """The real July 85% book, loaded and activated for July."""
        models.PartnerSlab.objects.create(code='TYPE_2', label='TYPE_2',
                                          slab_pct=85, ordering=2)
        spec = grid_parse_specs.BOOK_85
        path = os.path.join(ROOT, *spec['path_rel'].split('/'))
        if not os.path.exists(path):
            self.skipTest('the July 85% book is not present')
        batch = grid_month_load.stage(
            open(path, 'rb').read(), 'july85.xlsx', 'JULY_85',
            date(2026, 7, 1), '', self.fin)
        batch = grid_month_load.load_draft(batch, self.fin)
        grid_month_load.activate(batch, self.fin, include_motor=True)

    def test_the_volume_files_change_nothing_the_standard_grids_read(self):
        """After the standard July book: the three volume layouts load for
        November, so the life plan list and the bands they bring are the
        July ones, entry for entry."""
        self._standard_july()
        self.load('VOLUME_HEALTH', [grid_slab_specs.SLAB_BOOK_HEALTH,
                                    grid_slab_specs.VOLUME_BOOK_HEALTH])
        self.load('VOLUME_MOTOR', [grid_slab_specs.SLAB_BOOK_MOTOR],
                  include_motor=True)
        self.load('VOLUME_LIFE', [grid_slab_specs.VOLUME_BOOK_LINES])
        for name in ('life_plan_alias',):
            rows = [grid_month_load._table_rows(t)
                    for t in models.MembershipTable.objects.filter(
                        name=name).order_by('effective_month')]
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0], rows[1])
        for name in ('sa_band', 'ppt_band'):
            rows = [grid_month_load._scheme_rows(s)
                    for s in models.BandScheme.objects.filter(
                        dimension_name=name).order_by('effective_month')]
            self.assertEqual(len(rows), 2)
            self.assertEqual(rows[0], rows[1])

    def test_a_volume_life_file_that_would_move_the_standard_list_refuses(
            self):
        self._standard_july()
        july = models.MembershipTable.objects.get(name='life_plan_alias')
        models.MembershipEntry.objects.create(
            table=july, source_key='A plan only the standard list has',
            member_value=july.entries.first().member_value)
        resp = self.stage('VOLUME_LIFE',
                          [self.file(grid_slab_specs.VOLUME_BOOK_LINES)])
        self.assertEqual(resp.data['status'], 'LINTED')
        drafted = self.draft(resp.data['id'])
        self.assertEqual(drafted.status_code, 400)
        self.assertIn('would change what the standard grids read',
                      drafted.data['detail'])
        self.assertIn('life_plan_alias', drafted.data['detail'])
        self.assertFalse(models.RateGridVersion.objects.filter(
            partner_slab__code='VOL_85').exists())

    def test_one_health_file_alone_is_refused(self):
        resp = self.stage('VOLUME_HEALTH',
                          [self.file(grid_slab_specs.SLAB_BOOK_HEALTH)])
        self.assertEqual(resp.status_code, 400)
        self.assertIn('takes 2 file(s)', resp.data['detail'])

    def test_the_standard_85_book_under_a_volume_shape_is_refused(self):
        path = os.path.join(ROOT, *grid_parse_specs.BOOK_85[
            'path_rel'].split('/'))
        if not os.path.exists(path):
            self.skipTest('the July 85% book is not present')
        resp = self.stage('VOLUME_MOTOR',
                          [('july85.xlsx', open(path, 'rb').read())])
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['status'], 'REFUSED')
        self.assertEqual(models.RateGridVersion.objects.count(), 0)
