"""U-2 (unblocked omnibus sprint): audit write-coverage broadening.

Before this slice, AuditLog writers were approvals + the s25 grid-loader /
motor-basis / slab-assignment paths ONLY (verified exhaustively in the
sprint brief). This proves the NEW writers:
  - ingestion: batch staged + batch consolidated;
  - recon: MIS import/reconcile + payout-hold release (release_hold
    previously recorded typed released_by/at/note fields but NO AuditLog
    row);
  - legacy (M2) grid upload;
  - CalcConfig admin writes (created / changed / deleted) - so no money-
    rule change is unaudited even through the admin back door.
The Audit screen's facets are whole-table dynamic, so the new actions
surface there without UI changes. Fixtures are SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from django.contrib.admin.sites import AdminSite
from django.test import RequestFactory, TestCase

from core import admin as core_admin
from core import grids, ingestion, models, recon
from core.tests_ingestion import (build_xlsx, make_template, row,
                                  seed_insurer, seed_partner)
from core.tests_recon import (build_mis_xlsx, make_calc_record, make_policy,
                              make_run, stage_cells)


def audit_rows(action):
    return models.AuditLog.objects.filter(action=action)


class IngestionAuditTests(TestCase):

    def setUp(self):
        self.user = models.User.objects.create_user('ops', password='x')
        seed_insurer()
        seed_partner()
        self.template = make_template()

    def _batch(self):
        return models.IngestionBatch.objects.create(
            cycle_month=date(2026, 7, 1), source=models.PolicySource.UPLOAD,
            source_template=self.template, uploaded_by=self.user,
            original_filename='july.xlsx')

    def test_stage_writes_audit_row(self):
        batch = self._batch()
        ingestion.ingest_workbook(batch, build_xlsx([row(policy_no='A-1')]))
        entry = audit_rows('ingestion_batch_staged').get(
            entity_id=str(batch.pk))
        self.assertEqual(entry.actor, self.user)
        self.assertEqual(entry.entity_type, 'IngestionBatch')
        self.assertEqual(entry.after_values['counts']['VALID'], 1)
        self.assertEqual(entry.after_values['original_filename'],
                         'july.xlsx')

    def test_consolidate_writes_audit_row_with_actor(self):
        batch = self._batch()
        ingestion.ingest_workbook(batch, build_xlsx([row(policy_no='A-2')]))
        ingestion.consolidate_batch(batch, actor=self.user)
        entry = audit_rows('ingestion_batch_consolidated').get(
            entity_id=str(batch.pk))
        self.assertEqual(entry.actor, self.user)
        self.assertEqual(entry.after_values['consolidated'], 1)

    def test_consolidate_without_actor_is_system(self):
        batch = self._batch()
        ingestion.ingest_workbook(batch, build_xlsx([row(policy_no='A-3')]))
        ingestion.consolidate_batch(batch)
        entry = audit_rows('ingestion_batch_consolidated').get(
            entity_id=str(batch.pk))
        self.assertIsNone(entry.actor)


class ReconAuditTests(TestCase):

    def setUp(self):
        self.user = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        self.ins = models.Insurer.objects.create(
            canonical_name='Acme General Insurance Ltd')
        self.partner = models.Partner.objects.create(
            name='Acme Partners', partner_type=models.PartnerType.TYPE_1,
            gst_registered=False, tds_basis=models.TdsBasis.INDIVIDUAL)

    def test_reconcile_workbook_writes_audit_row(self):
        policy = make_policy(self.partner, self.ins, policy_no='POL-9')
        make_calc_record(policy)
        run = models.ReconciliationRun.objects.create(
            cycle_month=date(2026, 7, 1), uploaded_by=self.user,
            original_filename='mis.xlsx')
        buf = build_mis_xlsx(
            [['POL-9', self.ins.canonical_name, '10000.00', '2500.00']])
        records = models.CommissionRecord.objects.filter(pk__isnull=False)
        recon.reconcile_workbook(run, buf, records)
        entry = audit_rows('recon_run_reconciled').get(
            entity_id=str(run.pk))
        self.assertEqual(entry.actor, self.user)
        self.assertEqual(entry.after_values['report']['total'], 1)

    def test_failed_import_writes_no_success_row(self):
        run = models.ReconciliationRun.objects.create(
            cycle_month=date(2026, 7, 1), uploaded_by=self.user)
        import io
        with self.assertRaises(Exception):
            recon.reconcile_workbook(
                run, io.BytesIO(b'not an xlsx'),
                models.CommissionRecord.objects.none())
        self.assertEqual(
            audit_rows('recon_run_reconciled')
            .filter(entity_id=str(run.pk)).count(), 0)

    def test_release_hold_writes_audit_row(self):
        policy = make_policy(self.partner, self.ins, policy_no='POL-8')
        record = make_calc_record(policy)
        run = make_run()
        stage_cells(run, [])
        item = models.ReconciliationItem.objects.create(
            commission_record=record, run=run, cycle_month=run.cycle_month,
            match_result=models.MatchResult.NOT_FOUND,
            payout_hold=True, hold_state=models.HoldState.OPEN,
            hold_reason='not found in MIS', outgoing_basis='net_payable',
            first_held_cycle=run.cycle_month)
        recon.release_hold(item, self.user, note='insurer confirmed offline')
        entry = audit_rows('recon_hold_released').get(
            entity_id=str(item.pk))
        self.assertEqual(entry.actor, self.user)
        self.assertEqual(entry.before_values['hold_state'],
                         models.HoldState.OPEN)
        self.assertEqual(entry.after_values['hold_state'],
                         models.HoldState.RELEASED)
        self.assertEqual(entry.after_values['release_note'],
                         'insurer confirmed offline')
        self.assertEqual(entry.after_values['commission_record'], record.pk)


class GridUploadAuditTests(TestCase):

    def setUp(self):
        self.user = models.User.objects.create_user('ops2', password='x')
        seed_insurer()

    def _cell(self, rate='15'):
        return dict(product='Health', segment='Retail',
                    insurer='Acme General Insurance Ltd',
                    partner_type='Type 1', sum_insured_band='', rate=rate)

    def test_upload_writes_one_audit_row(self):
        grids.upload_grid([self._cell()], date(2026, 7, 1),
                          actor=self.user)
        entry = audit_rows('rate_grid_uploaded').get()
        self.assertEqual(entry.actor, self.user)
        self.assertEqual(entry.after_values['inserted'], 1)
        self.assertEqual(entry.entity_id, str(date(2026, 7, 1)))

    def test_noop_upload_writes_no_row(self):
        grids.upload_grid([self._cell()], date(2026, 7, 1))
        audit_rows('rate_grid_uploaded').get()  # exactly one so far
        grids.upload_grid([self._cell()], date(2026, 7, 1))  # unchanged
        self.assertEqual(audit_rows('rate_grid_uploaded').count(), 1)

    def test_supersede_is_audited(self):
        grids.upload_grid([self._cell()], date(2026, 7, 1))
        grids.upload_grid([self._cell(rate='18')], date(2026, 7, 1),
                          actor=self.user)
        entry = audit_rows('rate_grid_uploaded').latest('id')
        self.assertEqual(entry.after_values['superseded'], 1)


class CalcConfigAdminAuditTests(TestCase):
    """Admin writes to money-rule rows land in AuditLog (U-2; the React
    Calc Config screen's own write endpoint is U-6)."""

    def setUp(self):
        self.admin_user = models.User.objects.create_superuser(
            'root', 'root@example.com', 'x')
        self.site = AdminSite()
        self.model_admin = core_admin.CalcConfigAdmin(
            models.CalcConfig, self.site)
        self.rf = RequestFactory()

    def _request(self):
        request = self.rf.post('/admin/core/calcconfig/')
        request.user = self.admin_user
        return request

    def _row(self):
        return models.CalcConfig(
            key=models.ConfigKey.GST_PCT, qualifier='',
            value=Decimal('18.0000'), effective_month=date(2026, 7, 1))

    def test_create_is_audited(self):
        obj = self._row()
        self.model_admin.save_model(self._request(), obj, None, change=False)
        entry = audit_rows('calc_config_created').get()
        self.assertEqual(entry.actor, self.admin_user)
        self.assertIsNone(entry.before_values)
        self.assertEqual(entry.after_values['value'], '18.0000')

    def test_change_is_audited_with_before(self):
        obj = self._row()
        obj.save()
        obj.value = Decimal('12.0000')
        self.model_admin.save_model(self._request(), obj, None, change=True)
        entry = audit_rows('calc_config_changed').get()
        self.assertEqual(entry.before_values['value'], '18.0000')
        self.assertEqual(entry.after_values['value'], '12.0000')

    def test_delete_is_audited(self):
        obj = self._row()
        obj.save()
        pk = str(obj.pk)
        self.model_admin.delete_model(self._request(), obj)
        entry = audit_rows('calc_config_deleted').get()
        self.assertEqual(entry.entity_id, pk)
        self.assertEqual(entry.before_values['value'], '18.0000')
        self.assertIsNone(entry.after_values)


class AuditScopeDocstringTests(TestCase):
    """S-1 (RUN-SITE s64): the audit.py SCOPE docstring is the AUTHORED map
    of production audit actions. The s62 loader gained four actions
    (dimension source change, band scheme, version archive/activate) that
    never joined it, and the docstring still claimed grid activation 'does
    not exist yet' - this pins the docstring against that drift."""

    LOADER_ACTIONS = (
        'RATE_DIMENSION_CREATED', 'RATE_DIMENSION_VOCAB_CHANGED',
        'RATE_DIMENSION_SOURCE_CHANGED', 'RATE_DIMENSION_KIND_CHANGED',
        'MEMBERSHIP_TABLE_CREATED', 'MEMBERSHIP_ENTRY_CREATED',
        'BAND_SCHEME_CREATED',
        'RATE_GRID_VERSION_DRAFTED', 'RATE_GRID_CELL_LOADED',
        'RATE_GRID_VERSION_ARCHIVED', 'RATE_GRID_VERSION_ACTIVATED',
    )

    def test_scope_docstring_lists_the_platform_alias_action(self):
        from core import audit, grid_membership
        self.assertIn(grid_membership.ALIAS_AUDIT_ACTION, audit.__doc__ or '')

    def test_scope_docstring_lists_every_loader_action(self):
        from core import audit
        doc = audit.__doc__ or ''
        missing = [a for a in self.LOADER_ACTIONS if a not in doc]
        self.assertEqual(
            missing, [],
            'audit.py SCOPE docstring is missing loader actions %s'
            % missing)

    def test_scope_docstring_activation_claim_not_stale(self):
        from core import audit
        self.assertNotIn(
            'ACTIVATION does not exist yet', audit.__doc__ or '',
            'grid activation EXISTS (s62 activate_version, audited) - the '
            'SCOPE docstring must not claim otherwise')

    def test_scope_docstring_lists_every_month_load_action(self):
        from core import audit, grid_month_load
        doc = audit.__doc__ or ''
        missing = [a for a in grid_month_load.GRID_LOAD_AUDIT_ACTIONS
                   if a not in doc]
        self.assertEqual(missing, [], 'audit.py SCOPE is missing %s' % missing)
        self.assertIn('BAND_SCHEME_SUPERSEDED', doc)

    def test_scope_docstring_lists_every_template_edit_action(self):
        # OPERABILITY-1 slice D: the reviewed screen route writes the SAME
        # two actions the CLI writes, plus its own staging pair. The tuple
        # is the single source; the docstring must name every member.
        from core import audit, template_edits
        doc = audit.__doc__ or ''
        for action in template_edits.TEMPLATE_AUDIT_ACTIONS:
            self.assertIn(action, doc, action)

    def test_scope_docstring_lists_every_adjustment_action(self):
        # ADJ-1 (build note 4 added the applied / unapplied pair): the
        # tuple is the single source; the docstring must name every member.
        from core import adjustments, audit
        doc = audit.__doc__ or ''
        for action in adjustments.ADJUSTMENT_AUDIT_ACTIONS:
            self.assertIn(action, doc, action)

    def test_scope_docstring_lists_every_ledger_action(self):
        # LEDGER-UX-1 added the added-transfer and reset actions; the tuple
        # is the single source; the docstring must name every member.
        from core import audit, ledger
        doc = audit.__doc__ or ''
        for action in ledger.LEDGER_AUDIT_ACTIONS:
            self.assertIn(action, doc, action)

    def test_scope_docstring_lists_every_recovery_action(self):
        # GAP-S5a R1 / D-61: the tuple is the single source; the docstring
        # must name every member.
        from core import audit, recoveries
        doc = audit.__doc__ or ''
        for action in recoveries.RECOVERY_AUDIT_ACTIONS:
            self.assertIn(action, doc, action)

    def test_scope_docstring_lists_the_calc_run_action(self):
        from core import audit, calc_runs
        self.assertIn(calc_runs.CALC_RUN_AUDIT_ACTION, audit.__doc__ or '')

    def test_scope_docstring_run_site_claim_not_stale(self):
        from core import audit
        self.assertNotIn('NO production run site yet', audit.__doc__ or '',
                         'the calc-run site EXISTS since s64 (calc_runs)')
