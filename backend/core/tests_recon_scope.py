"""RECON-1 stage 2 - per-insurer run scoping. Runs in the preship gate.

REFUTER-HARDENED (s107, three REAL defects found before ship): (1) the
pay-point now checks coverage PER RECORD (invoices.unreconciled_note) -
a cycle-level "some run exists" check was satisfied by any one insurer's
run and would have paid every no-statement insurer's records silently;
(2) one insurer's MULTIPLE files reconcile as ONE merged run
(recon.reconcile_statement_sources) - per-file runs destroyed each
other's MATCHED verdicts; (3) the scope keys on the RENAME-PROOF
insurer_ref FK, not the insurer string snapshot.

THE DEFECT THIS PINS DEAD (measured on the stage-1 dry run, s107): real
insurer statements arrive one insurer per file, but a reconciliation run
evaluated the FULL cycle scope - so uploading insurer A's statement marked
every other insurer's record NOT_FOUND and held it, and uploading insurer
B's statement next SUPERSEDED all of A's verdicts. Fifteen sequential
uploads would leave only the last file's verdicts standing.

THE RULE: a run whose mapping pins an insurer evaluates ONLY that
insurer's slice (fresh records + that insurer's carried OPEN holds);
another insurer's records are not touched at all. No mapping, or a
mapping pinning no insurer, keeps the full-cycle scope - byte-identical
to the old behaviour.

Fixtures are SYNTHETIC; no client data. Seam (a) untouched.
"""
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase
from django.test import TestCase

from core import models, recon
from core.tests_recon import (build_mis_xlsx, make_calc_record, make_insurer,
                              make_partner, make_policy)

JUL = date(2026, 7, 1)
AUG = date(2026, 8, 1)

XLSX_CT = ('application/vnd.openxmlformats-officedocument.'
           'spreadsheetml.sheet')


def two_insurer_book():
    """Two insurers, one July record each, plus a mapping pinned to each."""
    partner = make_partner()
    batch = models.IngestionBatch.objects.create(
        cycle_month=JUL, source=models.PolicySource.UPLOAD)
    ins_a = make_insurer('Acme General Insurance Ltd')
    ins_b = make_insurer('Beta Assurance Company Ltd')
    rec_a = make_calc_record(make_policy(
        partner, ins_a, policy_no='POL-A1', net_premium='10000.00',
        batch=batch), net_payable='1960.00')
    rec_b = make_calc_record(make_policy(
        partner, ins_b, policy_no='POL-B1', net_premium='5000.00',
        batch=batch), net_payable='900.00')
    map_a = models.MisColumnMapping.objects.create(
        name='map-a', insurer=ins_a,
        column_map={'policy_no': 'Policy Number', 'premium': 'Premium',
                    'incoming_commission': 'Incoming Commission'})
    map_b = models.MisColumnMapping.objects.create(
        name='map-b', insurer=ins_b,
        column_map={'policy_no': 'Policy Number', 'premium': 'Premium',
                    'incoming_commission': 'Incoming Commission'})
    return ins_a, ins_b, rec_a, rec_b, map_a, map_b


def stmt(policy_no, premium, incoming):
    """A one-row statement carrying NO insurer column (the real shape)."""
    return build_mis_xlsx([(policy_no, premium, incoming)],
                          headers=('Policy Number', 'Premium',
                                   'Incoming Commission'))


class ScopeForRunTests(TestCase):
    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()

    def test_a_pinned_mapping_scopes_to_its_insurer(self):
        scoped = recon.scope_for_run(JUL, self.map_a)
        self.assertEqual([r.id for r in scoped], [self.rec_a.id])

    def test_no_mapping_keeps_the_full_cycle_scope(self):
        self.assertEqual(
            {r.id for r in recon.scope_for_run(JUL, None)},
            {r.id for r in recon.default_scope_for_cycle(JUL)})

    def test_an_unpinned_mapping_keeps_the_full_cycle_scope(self):
        generic = models.MisColumnMapping.objects.create(
            name='generic', insurer=None,
            column_map={'policy_no': 'Policy Number'})
        self.assertEqual(
            {r.id for r in recon.scope_for_run(JUL, generic)},
            {r.id for r in recon.default_scope_for_cycle(JUL)})

    def test_a_trivial_spelling_difference_cannot_drop_a_record(self):
        # The policy stores the insurer string; scope matching must use the
        # match key's own normalisation, not exact equality.
        pol = self.rec_a.policy
        pol.insurer = '  ACME   GENERAL insurance ltd '
        pol.save(update_fields=['insurer'])
        scoped = recon.scope_for_run(JUL, self.map_a)
        self.assertEqual([r.id for r in scoped], [self.rec_a.id])

    def test_only_the_pinned_insurers_carried_hold_returns(self):
        """August scope with no fresh August records: both insurers carry a
        July OPEN hold, but insurer A's run must see only A's."""
        for rec, mapping in ((self.rec_a, self.map_a),
                             (self.rec_b, self.map_b)):
            run = models.ReconciliationRun.objects.create(cycle_month=JUL)
            recon.reconcile_workbook(
                run, stmt('NO-SUCH-POLICY', 1, 1),
                recon.scope_for_run(JUL, mapping), mapping=mapping)
        self.assertEqual(models.ReconciliationItem.objects.filter(
            payout_hold=True, hold_state=models.HoldState.OPEN).count(), 2)
        carried = recon.scope_for_run(AUG, self.map_a)
        self.assertEqual([r.id for r in carried], [self.rec_a.id])


class RenameProofScopeTests(TestCase):
    """Refuter s107 REAL_DEFECT: a string-keyed scope emptied SILENTLY on a
    canonical rename (run RECONCILED over zero records, holds stranded).
    The FK is the identity; the string is only a fallback for a policy
    with no FK."""

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()

    def test_a_canonical_rename_cannot_empty_the_scope(self):
        self.ins_a.canonical_name = 'Acme General Insurance Company Limited'
        self.ins_a.save(update_fields=['canonical_name'])
        # policy.insurer still carries the OLD spelling snapshot.
        scoped = recon.scope_for_run(JUL, self.map_a)
        self.assertEqual([r.id for r in scoped], [self.rec_a.id])

    def test_a_policy_with_no_fk_falls_back_to_the_string(self):
        pol = self.rec_a.policy
        pol.insurer_ref = None
        pol.save(update_fields=['insurer_ref'])
        scoped = recon.scope_for_run(JUL, self.map_a)
        self.assertEqual([r.id for r in scoped], [self.rec_a.id])

    def test_a_zero_scope_pinned_run_is_loud(self):
        """Legit (all the insurer's records on calc HOLD) and pathological
        (an emptied scope) look identical here - so the run must WARN,
        never complete as a quiet RECONCILED."""
        ins_c = make_insurer('Gamma General Insurance Ltd')
        map_c = models.MisColumnMapping.objects.create(
            name='map-c', insurer=ins_c,
            column_map={'policy_no': 'Policy Number', 'premium': 'Premium',
                        'incoming_commission': 'Incoming Commission'})
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        report = recon.reconcile_workbook(
            run, stmt('POL-C1', 100, 10),
            recon.scope_for_run(JUL, map_c), mapping=map_c)
        self.assertEqual(report['total'], 0)
        note = models.Notification.objects.filter(
            title__icontains='ZERO records')
        self.assertEqual(note.count(), 1)


class MergedStatementSourcesTests(TestCase):
    """Refuter s107 REAL_DEFECT: ICICI/HDFC/Royal Sundaram ship 2-3 files
    per cycle, and per-FILE runs NOT_FOUND-held every policy absent from
    the later file - destroying the earlier file's MATCHED verdicts. One
    insurer's files must reconcile as ONE run."""

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()
        partner = self.rec_a.policy.partner
        batch = self.rec_a.policy.ingestion_batch
        self.rec_a2 = make_calc_record(make_policy(
            partner, self.ins_a, policy_no='POL-A2', net_premium='7000.00',
            batch=batch), net_payable='1200.00')

    def test_two_files_of_one_insurer_form_one_verdict_universe(self):
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        report = recon.reconcile_statement_sources(run, [
            ('week1.xlsx', stmt('POL-A1', 10000, 2500), self.map_a),
            ('week2.xlsx', stmt('POL-A2', 7000, 1500), self.map_a),
        ], recon.scope_for_run(JUL, self.map_a))
        self.assertEqual(report['total'], 2)
        self.assertEqual(report['matched'], 2)
        self.assertEqual(report['not_found'], 0)
        # ONE item per record, both MATCHED, nothing superseded - the
        # week-2-destroys-week-1 shape is dead.
        for rec in (self.rec_a, self.rec_a2):
            item = rec.reconciliations.get()
            self.assertEqual(item.match_result, models.MatchResult.MATCHED)

    def test_each_staged_row_names_its_source_file(self):
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_statement_sources(run, [
            ('week1.xlsx', stmt('POL-A1', 10000, 2500), self.map_a),
            ('week2.xlsx', stmt('POL-A2', 7000, 1500), self.map_a),
        ], recon.scope_for_run(JUL, self.map_a))
        files = {row.raw.get('_source_file') for row in run.mis_rows.all()}
        self.assertEqual(files, {'week1.xlsx', 'week2.xlsx'})

    def test_a_mixed_insurer_file_set_is_refused(self):
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        with self.assertRaises(ValueError) as ctx:
            recon.reconcile_statement_sources(run, [
                ('a.xlsx', stmt('POL-A1', 10000, 2500), self.map_a),
                ('b.xlsx', stmt('POL-B1', 5000, 1200), self.map_b),
            ], recon.scope_for_run(JUL, self.map_a))
        self.assertIn('SAME insurer', str(ctx.exception))
        self.assertEqual(models.InsurerMisRow.objects.count(), 0)

    def test_an_unpinned_mapping_in_the_set_is_refused(self):
        generic = models.MisColumnMapping.objects.create(
            name='generic-2', insurer=None,
            column_map={'policy_no': 'Policy Number'})
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        with self.assertRaises(ValueError):
            recon.reconcile_statement_sources(run, [
                ('a.xlsx', stmt('POL-A1', 10000, 2500), generic),
            ], recon.scope_for_run(JUL, None))


class PerRecordUnreconciledGateTests(TestCase):
    """Refuter s107 REAL_DEFECT (the money one): after ONE insurer's pinned
    run, the cycle-level gate said 'reconciled' and every OTHER insurer's
    record - no item, no hold, no statement - was payable. Coverage is now
    per record at the single source every consumer reads."""

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(
            run, stmt('POL-A1', 10000, 2500),
            recon.scope_for_run(JUL, self.map_a), mapping=self.map_a)

    def test_a_covered_record_set_carries_no_note(self):
        from core import invoices
        self.assertIsNone(
            invoices.unreconciled_note(JUL, records=[self.rec_a]))

    def test_an_uncovered_record_is_named(self):
        from core import invoices
        note = invoices.unreconciled_note(JUL,
                                          records=[self.rec_a, self.rec_b])
        self.assertIsNotNone(note)
        self.assertIn('POL-B1', note)
        self.assertIn('never evaluated', note)

    def test_the_cycle_banner_keeps_its_old_meaning(self):
        from core import invoices
        self.assertIsNone(invoices.unreconciled_note(JUL))

    def test_the_gate_is_on_by_default(self):
        """RECONGATE-1 (s107 follow-on 12): the switch was born False with
        the stated trigger 'flip it the moment a real insurer MIS file
        exists'; the first real reconciliation ran 2026-08-31 and the flip
        landed the same day, D-20-measured (19 of 22 partners generate,
        3 refuse). This is the pin fix_proof reverts against."""
        from core import invoices
        self.assertIs(invoices.REQUIRE_RECONCILED_TO_GENERATE, True)

    def test_generate_refuses_an_uncovered_batch_unmocked(self):
        """RECALIBRATED s107 follow-on 12: this test used to mock the
        switch True; the flip made the default True, so it now runs the
        REAL gate - only the approval flag (someone else's machinery) is
        stubbed."""
        from unittest import mock

        from core import invoices
        partner = self.rec_a.policy.partner
        with mock.patch.object(invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                               False):
            with self.assertRaises(ValueError) as ctx:
                invoices.generate_batch(JUL, partner.id)
        self.assertIn('POL-B1', str(ctx.exception))
        self.assertFalse(models.PayoutBatch.objects.exists())

    def test_a_fully_covered_batch_generates_unmocked(self):
        """The other direction, same real gate: cover insurer B too and
        the SAME partner generates - the flip blocks only genuinely
        unreconciled money."""
        from unittest import mock

        from core import invoices
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(
            run, stmt('POL-B1', 5000, 1200),
            recon.scope_for_run(JUL, self.map_b), mapping=self.map_b)
        partner = self.rec_a.policy.partner
        with mock.patch.object(invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                               False):
            detail = invoices.generate_batch(JUL, partner.id)
        self.assertIsNotNone(detail['batch_id'])

    # --- LEDGER-UX-1 (s109 follow-on 9): the affordance mirrors this gate --
    # can_generate consulted the lifecycle, the hold plan and the approval
    # flag, but not this gate - so the Invoices drawer offered Generate for
    # a partner generate_batch refuses, and no screen said why before the
    # press. Every test below runs the REAL gate (default on).

    def _admin(self):
        return models.User.objects.create_user(
            'recon-gate-admin', password='x', role=models.Role.ADMIN)

    def _surfaces(self, partner):
        from core import invoices
        row = next(r for r in invoices.build_index(JUL)['rows']
                   if r['partner_id'] == partner.id)
        return row, invoices.build_detail(JUL, partner.id, self._admin())

    def test_an_uncovered_record_withholds_generate_with_the_refusal(self):
        from unittest import mock

        from core import invoices
        partner = self.rec_a.policy.partner
        with mock.patch.object(invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                               False):
            row, detail = self._surfaces(partner)
            with self.assertRaises(ValueError) as ctx:
                invoices.generate_batch(JUL, partner.id)
        self.assertFalse(row['can_generate'])
        self.assertFalse(detail['can_generate'])
        self.assertIn('POL-B1', row['reconcile_blocked_reason'])
        # ONE sentence: what the index and the drawer print is exactly what
        # generate raises - never a paraphrase that can drift from it.
        self.assertEqual(row['reconcile_blocked_reason'], str(ctx.exception))
        self.assertEqual(detail['generate_blocked_reason'], str(ctx.exception))

    def test_covering_the_record_restores_the_affordance(self):
        from unittest import mock

        from core import invoices
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(
            run, stmt('POL-B1', 5000, 1200),
            recon.scope_for_run(JUL, self.map_b), mapping=self.map_b)
        partner = self.rec_a.policy.partner
        with mock.patch.object(invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                               False):
            row, detail = self._surfaces(partner)
        self.assertTrue(row['can_generate'])
        self.assertIsNone(row['reconcile_blocked_reason'])
        self.assertTrue(detail['can_generate'])
        self.assertIsNone(detail['generate_blocked_reason'])

    def test_with_the_gate_off_the_warning_stays_and_nothing_is_withheld(self):
        from unittest import mock

        from core import invoices
        partner = self.rec_a.policy.partner
        with mock.patch.object(invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                               False), \
                mock.patch.object(invoices, 'REQUIRE_RECONCILED_TO_GENERATE',
                                  False):
            row, detail = self._surfaces(partner)
        self.assertTrue(row['can_generate'])
        self.assertIsNone(row['reconcile_blocked_reason'])
        self.assertTrue(detail['can_generate'])
        self.assertIsNone(detail['generate_blocked_reason'])
        # The warning is a fact about the records, not about the switch.
        self.assertIn('POL-B1', detail['unreconciled_reason'])

    def test_a_partner_with_nothing_payable_keeps_its_own_reason(self):
        """With no payable record the gate has nothing to refuse: the drawer
        says why nothing is payable, not that nothing was reconciled."""
        from unittest import mock

        from core import invoices
        for rec in (self.rec_a, self.rec_b):
            rec.status = models.CommissionStatus.HOLD
            rec.hold_reason = 'calc hold (no rate)'
            rec.net_payable = None
            rec.save(update_fields=['status', 'hold_reason', 'net_payable'])
        partner = self.rec_a.policy.partner
        with mock.patch.object(invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                               False):
            row, detail = self._surfaces(partner)
        self.assertFalse(row['can_generate'])
        self.assertIsNone(row['reconcile_blocked_reason'])
        self.assertIn('No payable policy', detail['generate_blocked_reason'])

    def test_a_batch_that_has_left_carries_no_reconcile_instruction(self):
        """Refuter (LEDGER-UX-1): a staged batch with an uncovered member
        showed 'locked' AND 'not reconciled' - an instruction to reconcile
        and generate that the lifecycle refusal makes impossible to follow.
        generate refuses on the lifecycle first; so do the row and drawer."""
        from unittest import mock

        from core import invoices
        partner = self.rec_a.policy.partner
        models.PayoutBatch.objects.create(
            month=JUL, partner=partner, run_no=1,
            status=models.PayoutBatchStatus.STAGED,
            total_gross_referral=Decimal('2860.00'),
            total_gst=Decimal('0.00'), total_tds=Decimal('0.00'),
            total_net_payable=Decimal('2860.00'))
        with mock.patch.object(invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                               False):
            row, detail = self._surfaces(partner)
            with self.assertRaises(ValueError) as ctx:
                invoices.generate_batch(JUL, partner.id)
        self.assertIsNone(row['reconcile_blocked_reason'])
        self.assertIsNotNone(row['generate_blocked_reason'])
        self.assertFalse(detail['can_generate'])
        self.assertEqual(detail['generate_blocked_reason'], str(ctx.exception))

    def test_a_non_payable_partner_is_refused_for_that_first(self):
        """generate refuses a non-payable partner before anything else (s91);
        the drawer used to lead with the softer reconciliation sentence."""
        from unittest import mock

        from core import invoices, partners
        partner = self.rec_a.policy.partner
        partners.set_payable(partner, False, reason='In-house book')
        with mock.patch.object(invoices, 'REQUIRE_APPROVAL_TO_GENERATE',
                               False):
            row, detail = self._surfaces(partner)
            with self.assertRaises(ValueError) as ctx:
                invoices.generate_batch(JUL, partner.id)
        self.assertIn('NON-PAYABLE', str(ctx.exception))
        self.assertFalse(row['can_generate'])
        self.assertIsNone(row['reconcile_blocked_reason'])
        self.assertFalse(detail['can_generate'])
        self.assertEqual(detail['generate_blocked_reason'], str(ctx.exception))


class CrossSupersessionTests(TestCase):
    """The stage-1 finding itself, as a regression test."""

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()

    def _run(self, mapping, workbook):
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        report = recon.reconcile_workbook(
            run, workbook, recon.scope_for_run(JUL, mapping),
            mapping=mapping)
        return run, report

    def test_sequential_per_insurer_uploads_compose(self):
        _run_a, rep_a = self._run(self.map_a, stmt('POL-A1', 10000, 2500))
        _run_b, rep_b = self._run(self.map_b, stmt('POL-B1', 5000, 1200))
        # Each run evaluated exactly ONE record - its own insurer's.
        self.assertEqual(rep_a['total'], 1)
        self.assertEqual(rep_b['total'], 1)
        self.assertEqual(rep_a['matched'], 1)
        self.assertEqual(rep_b['matched'], 1)
        # And insurer A's verdict SURVIVES insurer B's upload: one item per
        # record, none superseded - the fifteen-uploads-one-survivor shape
        # is dead.
        items_a = self.rec_a.reconciliations.all()
        self.assertEqual(items_a.count(), 1)
        self.assertEqual(items_a.get().match_result,
                         models.MatchResult.MATCHED)

    def test_another_insurers_record_is_not_touched_at_all(self):
        self._run(self.map_a, stmt('POL-A1', 10000, 2500))
        self.assertEqual(self.rec_b.reconciliations.count(), 0,
                         'insurer B\'s record grew a ReconciliationItem '
                         'from insurer A\'s upload')

    def test_a_held_verdict_survives_the_other_insurers_upload(self):
        # A's statement misses its policy -> NOT_FOUND + OPEN hold.
        self._run(self.map_a, stmt('NO-SUCH', 1, 1))
        item = self.rec_a.reconciliations.get()
        self.assertEqual(item.hold_state, models.HoldState.OPEN)
        # B uploads; A's OPEN hold must still stand un-superseded.
        self._run(self.map_b, stmt('POL-B1', 5000, 1200))
        item.refresh_from_db()
        self.assertEqual(item.hold_state, models.HoldState.OPEN)


class UploadApiScopingTests(APITestCase):
    """views.py must pass the mapping into the scope - red-proofs the view
    change on its own."""

    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()
        self.user = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.user)

    def _upload(self, workbook, mapping_name):
        f = SimpleUploadedFile('mis.xlsx', workbook.getvalue(),
                               content_type=XLSX_CT)
        return self.client.post('/api/recon/upload/', {
            'file': f, 'cycle_month': '2026-07', 'mapping': mapping_name},
            format='multipart')

    def test_an_upload_with_a_pinned_mapping_scopes_the_run(self):
        resp = self._upload(stmt('POL-A1', 10000, 2500), 'map-a')
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['report']['total'], 1)
        self.assertEqual(resp.data['report']['matched'], 1)
        self.assertEqual(self.rec_b.reconciliations.count(), 0,
                         'the API upload evaluated another insurer\'s '
                         'record')

    def test_a_mapping_pinning_a_deactivated_insurer_is_refused(self):
        """Refuter s107: the mapping being active is not enough - a per-row
        insurer cell naming a deactivated insurer would ERROR as
        unresolved, and the pinned path must not be the one door left
        open."""
        self.ins_a.is_active = False
        self.ins_a.save(update_fields=['is_active'])
        resp = self._upload(stmt('POL-A1', 10000, 2500), 'map-a')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('deactivated insurer', resp.data['detail'])
        self.assertEqual(models.ReconciliationRun.objects.count(), 0)
