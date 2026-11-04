"""M4 reconciliation behavior tests (Sprint 3). Runs in the preship gate.

Proves PROPOSAL section 6: insurer MIS is matched against the Master Payout on
policy number, premium, and incoming>outgoing; anything not cleanly MATCHED is
SURFACED and routed to a payout HOLD that CARRIES to the next cycle - NO SILENT
WRONG PAYOUT applied to reconciliation. Also proves the confirmed out>in basis
(net_payable), the typed hold lifecycle (GAP-S3c), and that a matched record's
insurer-reported incoming_commission is mirrored back.

Fixtures are SYNTHETIC; no client data. CommissionRecords are built directly
with a full, internally-consistent money set (so the GAP-S1c constraint holds)
- recon reads them, it never recomputes a payout (seam (a) untouched).
"""
import io
from datetime import date
from decimal import Decimal

import openpyxl
from django.test import TestCase
from django.utils import timezone

from core import models, recon


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

def make_partner(name='Acme Partners', partner_type=None, gst=False,
                 tds_basis=None):
    return models.Partner.objects.create(
        name=name,
        partner_type=partner_type or models.PartnerType.TYPE_1,
        gst_registered=gst,
        tds_basis=tds_basis or models.TdsBasis.INDIVIDUAL)


def make_insurer(canonical='Acme General Insurance Ltd', aliases=()):
    ins = models.Insurer.objects.create(canonical_name=canonical)
    for a in aliases:
        models.InsurerAlias.objects.create(insurer=ins, raw_name=a)
    return ins


def make_policy(partner, insurer, policy_no='POL-1', net_premium='10000.00',
                issue_date=date(2026, 7, 1), product=None, batch=None):
    return models.Policy.objects.create(
        policy_no=policy_no, partner=partner,
        insurer=insurer.canonical_name, insurer_ref=insurer,
        ingestion_batch=batch,
        product=product or models.ProductLine.HEALTH, segment='',
        net_premium=Decimal(net_premium), issue_date=issue_date,
        source=models.PolicySource.UPLOAD)


def make_calc_record(policy, net_payable='1960.00', gross_referral=None,
                     status=None):
    """A CALCULATED CommissionRecord with a full, consistent money set (net =
    final - tds, gst 0). gross_referral defaults to net_payable; pass a bigger
    gross to make net_payable and gross DIFFER (used to prove the out>in basis
    is net_payable, not gross)."""
    np = Decimal(net_payable)
    gross = Decimal(gross_referral) if gross_referral is not None else np
    return models.CommissionRecord.objects.create(
        policy=policy, status=status or models.CommissionStatus.CALCULATED,
        rate_used=Decimal('20'),
        gross_referral=gross, gst_amount=Decimal('0.00'), final_referral=gross,
        tds_pct=Decimal('10'), tds_amount=(gross - np), net_payable=np)


def make_hold_record(policy):
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.HOLD,
        hold_reason='calc hold (no rate)')


def make_run(cycle=date(2026, 7, 1)):
    return models.ReconciliationRun.objects.create(cycle_month=cycle)


def stage_cells(run, cells):
    """Stage canonical MIS cells directly (bypassing xlsx). `cells` is a list
    of dicts keyed by policy_no/insurer/premium/incoming_commission."""
    parsed = [(i + 2, c) for i, c in enumerate(cells)]
    return recon.stage_mis_run(run, parsed)


def cell(policy_no, insurer, premium='10000.00', incoming='2500.00'):
    return dict(policy_no=policy_no, insurer=insurer, premium=premium,
                incoming_commission=incoming)


def build_mis_xlsx(rows, headers=('Policy Number', 'Insurer Company',
                                  'Premium', 'Incoming Commission'),
                   header_row_index=0):
    wb = openpyxl.Workbook()
    ws = wb.active
    for i in range(header_row_index):
        ws.append(['(banner row %d)' % (i + 1)])
    ws.append(list(headers))
    for r in rows:
        ws.append(list(r))
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


# ---------------------------------------------------------------------------
# MIS row staging
# ---------------------------------------------------------------------------

class MisStagingTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()

    def test_valid_row_is_unmatched_pending(self):
        run = make_run()
        rows = stage_cells(run, [cell('POL-1', self.ins.canonical_name)])
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.UNMATCHED)
        self.assertEqual(rows[0].resolved_insurer, self.ins)
        self.assertTrue(rows[0].match_key)

    def test_missing_policy_no_is_error(self):
        run = make_run()
        rows = stage_cells(run, [cell('', self.ins.canonical_name)])
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.ERROR)
        self.assertIn('policy_no', rows[0].reason)

    def test_unresolved_insurer_is_error(self):
        run = make_run()
        rows = stage_cells(run, [cell('POL-1', 'Totally Unknown Insurer XYZ')])
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.ERROR)
        self.assertIn('insurer', rows[0].reason.lower())

    def test_present_but_unparseable_amount_is_error(self):
        run = make_run()
        rows = stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                                      premium='not-a-number')])
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.ERROR)

    def test_blank_amounts_are_optional_not_error(self):
        run = make_run()
        rows = stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                                      premium='', incoming='')])
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.UNMATCHED)
        self.assertIsNone(rows[0].insurer_premium)
        self.assertIsNone(rows[0].incoming_commission)

    def test_exact_duplicate_within_run(self):
        run = make_run()
        c = cell('POL-1', self.ins.canonical_name)
        rows = stage_cells(run, [c, dict(c)])
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.UNMATCHED)
        self.assertEqual(rows[1].status, models.InsurerMisRowStatus.DUPLICATE)

    def test_insurer_alias_resolves(self):
        ins = make_insurer('ICICI Lombard General Insurance Company Limited',
                           aliases=['ICICI (Kolkata)'])
        run = make_run()
        rows = stage_cells(run, [cell('POL-9', 'ICICI (Kolkata)')])
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.UNMATCHED)
        self.assertEqual(rows[0].resolved_insurer, ins)


# ---------------------------------------------------------------------------
# The three checks
# ---------------------------------------------------------------------------

class ReconcileChecksTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()

    def _reconcile(self, record, cells, cycle=date(2026, 7, 1)):
        run = make_run(cycle)
        stage_cells(run, cells)
        report = recon.reconcile_run(run, [record])
        return run, record.reconciliations.get(run=run), report

    def test_clean_match(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        _run, item, report = self._reconcile(
            rec, [cell('POL-1', self.ins.canonical_name,
                       premium='10000.00', incoming='2500.00')])
        self.assertEqual(item.match_result, models.MatchResult.MATCHED)
        self.assertFalse(item.payout_hold)
        self.assertEqual(item.hold_state, '')
        self.assertTrue(item.premium_matched)
        self.assertTrue(item.incoming_exceeds_outgoing)
        self.assertEqual(item.premium_variance, Decimal('0.00'))
        self.assertEqual(report['matched'], 1)

    def test_a_half_paisa_premium_matches_itself_on_both_sides(self):
        """s107 follow-on 45 (refuter round 2): the policy side is stored
        ROUND_HALF_UP at staging; the statement side must round the same
        way or 100.005 on both sheets is a 0.01 mismatch at tolerance 0."""
        pol = make_policy(self.partner, self.ins, net_premium='100.01')
        rec = make_calc_record(pol, net_payable='19.60')
        _run, item, _report = self._reconcile(
            rec, [cell('POL-1', self.ins.canonical_name,
                       premium='100.005', incoming='25.00')])
        self.assertEqual(item.match_result, models.MatchResult.MATCHED)
        self.assertTrue(item.premium_matched)
        self.assertEqual(item.premium_variance, Decimal('0.00'))

    def test_excel_text_marker_still_matches_a_clean_mis_number(self):
        """PAY-2 / AUD-P1-001, the belt behind the ingestion fix and the
        migration: the client's book marked the number, the insurer's MIS
        never does. Before the strip landed in normalize_policy_no this was
        NOT_FOUND - 20 of 35 payable July records, Rs 60,349.68 held."""
        pol = make_policy(self.partner, self.ins, net_premium='10000.00',
                          policy_no='`POL-1')
        rec = make_calc_record(pol, net_payable='1960.00')
        _run, item, report = self._reconcile(
            rec, [cell('POL-1', self.ins.canonical_name,
                       premium='10000.00', incoming='2500.00')])
        self.assertEqual(item.match_result, models.MatchResult.MATCHED)
        self.assertEqual(report['not_found'], 0)

    def test_premium_mismatch_holds(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        _run, item, _r = self._reconcile(
            rec, [cell('POL-1', self.ins.canonical_name,
                       premium='9999.00', incoming='2500.00')])
        self.assertEqual(item.match_result, models.MatchResult.MISMATCH)
        self.assertTrue(item.payout_hold)
        self.assertEqual(item.hold_state, models.HoldState.OPEN)
        self.assertFalse(item.premium_matched)
        self.assertEqual(item.premium_variance, Decimal('-1.00'))
        self.assertIn('premium', item.hold_reason.lower())

    def test_one_paise_premium_difference_is_mismatch(self):
        """Exact match: a single paise difference is surfaced, never rounded
        into a MATCH (NO SILENT WRONG PAYOUT)."""
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        _run, item, _r = self._reconcile(
            rec, [cell('POL-1', self.ins.canonical_name,
                       premium='10000.01', incoming='2500.00')])
        self.assertEqual(item.match_result, models.MatchResult.MISMATCH)
        self.assertEqual(item.premium_variance, Decimal('0.01'))

    def test_out_ge_in_holds(self):
        """incoming <= net_payable (a loss / zero-margin) is flagged."""
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='2600.00')
        _run, item, _r = self._reconcile(
            rec, [cell('POL-1', self.ins.canonical_name,
                       premium='10000.00', incoming='2500.00')])
        self.assertEqual(item.match_result, models.MatchResult.MISMATCH)
        self.assertFalse(item.incoming_exceeds_outgoing)
        self.assertEqual(item.commission_margin, Decimal('-100.00'))
        self.assertIn('out>=in', item.hold_reason)

    def test_equal_incoming_and_outgoing_is_flagged(self):
        """Strict '>': zero margin (incoming == outgoing) does not pass."""
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='2500.00')
        _run, item, _r = self._reconcile(
            rec, [cell('POL-1', self.ins.canonical_name,
                       premium='10000.00', incoming='2500.00')])
        self.assertEqual(item.match_result, models.MatchResult.MISMATCH)
        self.assertFalse(item.incoming_exceeds_outgoing)
        self.assertEqual(item.commission_margin, Decimal('0.00'))

    def test_not_found_when_no_mis_row(self):
        pol = make_policy(self.partner, self.ins)
        rec = make_calc_record(pol)
        # MIS carries an unrelated policy only.
        _run, item, report = self._reconcile(
            rec, [cell('OTHER-POL', self.ins.canonical_name)])
        self.assertEqual(item.match_result, models.MatchResult.NOT_FOUND)
        self.assertTrue(item.payout_hold)
        self.assertIsNone(item.insurer_premium)
        self.assertIsNone(item.incoming_commission)
        self.assertIsNone(item.incoming_exceeds_outgoing)
        self.assertEqual(report['not_found'], 1)

    def test_missing_incoming_cannot_confirm_out_in(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        _run, item, _r = self._reconcile(
            rec, [cell('POL-1', self.ins.canonical_name,
                       premium='10000.00', incoming='')])
        self.assertEqual(item.match_result, models.MatchResult.MISMATCH)
        self.assertIsNone(item.incoming_exceeds_outgoing)
        self.assertIn('incoming commission missing', item.hold_reason)

    def test_ambiguous_conflicting_mis_rows(self):
        pol = make_policy(self.partner, self.ins)
        rec = make_calc_record(pol)
        run = make_run()
        rows = stage_cells(run, [
            cell('POL-1', self.ins.canonical_name, incoming='2500.00'),
            cell('POL-1', self.ins.canonical_name, incoming='2600.00')])
        recon.reconcile_run(run, [rec])
        item = rec.reconciliations.get(run=run)
        self.assertEqual(item.match_result, models.MatchResult.MISMATCH)
        self.assertIn('ambiguous', item.hold_reason.lower())
        self.assertIsNone(item.insurer_mis_row)
        for r in rows:
            r.refresh_from_db()
            self.assertEqual(r.status, models.InsurerMisRowStatus.AMBIGUOUS)

    def test_matched_row_flips_and_mirrors_incoming(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        run = make_run()
        rows = stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                                      premium='10000.00', incoming='2500.00')])
        recon.reconcile_run(run, [rec])
        rows[0].refresh_from_db()
        rec.refresh_from_db()
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.MATCHED)
        self.assertEqual(rows[0].matched_policy, pol)
        # incoming mirrored onto the CommissionRecord (the field exists for it).
        self.assertEqual(rec.incoming_commission, Decimal('2500.00'))

    def test_unmatched_mis_row_is_surfaced(self):
        """An insurer MIS row for a policy we do not have stays UNMATCHED."""
        pol = make_policy(self.partner, self.ins, policy_no='POL-1')
        rec = make_calc_record(pol)
        run = make_run()
        stage_cells(run, [cell('POL-1', self.ins.canonical_name),
                          cell('GHOST-POL', self.ins.canonical_name)])
        recon.reconcile_run(run, [rec])
        ghost = run.mis_rows.get(policy_no='GHOST-POL')
        self.assertEqual(ghost.status, models.InsurerMisRowStatus.UNMATCHED)


# ---------------------------------------------------------------------------
# The out>in basis is net_payable (confirmed by finance), not gross
# ---------------------------------------------------------------------------

class OutgoingBasisTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()

    def test_basis_is_net_payable_snapshotted(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        # net_payable 2000 differs from gross 2500 - the basis choice is
        # observable. incoming 2200 exceeds net_payable(2000) but NOT gross.
        rec = make_calc_record(pol, net_payable='2000.00',
                               gross_referral='2500.00')
        run = make_run()
        stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                               premium='10000.00', incoming='2200.00')])
        recon.reconcile_run(run, [rec])
        item = rec.reconciliations.get(run=run)
        # Under net_payable: 2200 > 2000 -> MATCHED. Under gross it would fail.
        self.assertEqual(item.match_result, models.MatchResult.MATCHED)
        self.assertEqual(item.outgoing_basis, 'net_payable')
        self.assertEqual(item.outgoing_commission, Decimal('2000.00'))
        self.assertEqual(item.commission_margin, Decimal('200.00'))

    def test_calc_hold_record_has_no_outgoing(self):
        """A record on calc HOLD has NULL net_payable -> out>in not computable
        -> never spuriously MATCHED."""
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_hold_record(pol)
        run = make_run()
        stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                               premium='10000.00', incoming='2500.00')])
        recon.reconcile_run(run, [rec])
        item = rec.reconciliations.get(run=run)
        self.assertEqual(item.match_result, models.MatchResult.MISMATCH)
        self.assertIsNone(item.outgoing_commission)
        self.assertIsNone(item.incoming_exceeds_outgoing)
        self.assertTrue(item.payout_hold)


# ---------------------------------------------------------------------------
# Carry-forward + hold lifecycle (GAP-S3c)
# ---------------------------------------------------------------------------

class CarryForwardTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()

    def test_first_hold_then_carry_increments(self):
        pol = make_policy(self.partner, self.ins)
        rec = make_calc_record(pol)
        # Cycle 1: no MIS row -> NOT_FOUND -> held.
        run1 = make_run(date(2026, 7, 1))
        recon.reconcile_run(run1, [rec])
        i1 = rec.reconciliations.get(run=run1)
        self.assertEqual(i1.first_held_cycle, date(2026, 7, 1))
        self.assertEqual(i1.cycles_carried, 0)
        self.assertEqual(i1.hold_state, models.HoldState.OPEN)

        # Cycle 2: still no MIS row -> carried, first_held_cycle preserved.
        run2 = make_run(date(2026, 8, 1))
        recon.reconcile_run(run2, [rec])
        i2 = rec.reconciliations.get(run=run2)
        self.assertEqual(i2.first_held_cycle, date(2026, 7, 1))
        self.assertEqual(i2.cycles_carried, 1)

        # Cycle 3: still held.
        run3 = make_run(date(2026, 9, 1))
        recon.reconcile_run(run3, [rec])
        i3 = rec.reconciliations.get(run=run3)
        self.assertEqual(i3.first_held_cycle, date(2026, 7, 1))
        self.assertEqual(i3.cycles_carried, 2)

    def test_resolved_next_cycle_clears_hold(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        run1 = make_run(date(2026, 7, 1))
        recon.reconcile_run(run1, [rec])   # NOT_FOUND -> held
        self.assertTrue(rec.reconciliations.get(run=run1).payout_hold)

        run2 = make_run(date(2026, 8, 1))
        stage_cells(run2, [cell('POL-1', self.ins.canonical_name,
                                premium='10000.00', incoming='2500.00')])
        recon.reconcile_run(run2, [rec])
        i2 = rec.reconciliations.get(run=run2)
        self.assertEqual(i2.match_result, models.MatchResult.MATCHED)
        self.assertFalse(i2.payout_hold)
        self.assertEqual(recon.open_hold_record_ids(), [])

    def test_open_hold_queue_is_latest_per_record(self):
        pol = make_policy(self.partner, self.ins)
        rec = make_calc_record(pol)
        recon.reconcile_run(make_run(date(2026, 7, 1)), [rec])
        recon.reconcile_run(make_run(date(2026, 8, 1)), [rec])
        # Two held items exist (history), but the queue shows one row.
        self.assertEqual(rec.reconciliations.count(), 2)
        self.assertEqual(len(recon.open_hold_item_ids()), 1)
        self.assertEqual(recon.open_hold_record_ids(), [rec.id])


# ---------------------------------------------------------------------------
# Release (GAP-S3c accountability)
# ---------------------------------------------------------------------------

class ReleaseTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.user = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)

    def _held_item(self):
        pol = make_policy(self.partner, self.ins)
        rec = make_calc_record(pol)
        run = make_run()
        recon.reconcile_run(run, [rec])
        return rec.reconciliations.get(run=run)

    def test_release_records_who_and_when(self):
        item = self._held_item()
        recon.release_hold(item, self.user, note='confirmed with insurer')
        item.refresh_from_db()
        self.assertEqual(item.hold_state, models.HoldState.RELEASED)
        self.assertEqual(item.released_by, self.user)
        self.assertIsNotNone(item.released_at)
        self.assertEqual(item.release_note, 'confirmed with insurer')

    def test_released_item_not_carried(self):
        item = self._held_item()
        recon.release_hold(item, self.user)
        self.assertEqual(recon.open_hold_record_ids(), [])
        # A released record is not in the next cycle's default scope.
        scope = recon.default_scope_for_cycle(date(2026, 8, 1))
        self.assertNotIn(item.commission_record, list(scope))

    def test_release_non_open_raises(self):
        item = self._held_item()
        recon.release_hold(item, self.user)
        with self.assertRaises(ValueError):
            recon.release_hold(item, self.user)


# ---------------------------------------------------------------------------
# Cycle scope + carry into default scope
# ---------------------------------------------------------------------------

class ScopeTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()

    def _batch(self, cycle):
        return models.IngestionBatch.objects.create(
            cycle_month=cycle, source=models.PolicySource.UPLOAD)

    def test_scope_is_cycle_records_plus_carried(self):
        b_jul = self._batch(date(2026, 7, 1))
        b_aug = self._batch(date(2026, 8, 1))
        # A July record that gets held.
        pol_j = make_policy(self.partner, self.ins, policy_no='JUL-1',
                            batch=b_jul)
        rec_j = make_calc_record(pol_j)
        recon.reconcile_run(make_run(date(2026, 7, 1)), [rec_j])  # held
        # A fresh August record.
        pol_a = make_policy(self.partner, self.ins, policy_no='AUG-1',
                            batch=b_aug)
        rec_a = make_calc_record(pol_a)

        scope = set(recon.default_scope_for_cycle(date(2026, 8, 1)))
        self.assertIn(rec_a, scope)   # fresh for the cycle
        self.assertIn(rec_j, scope)   # carried July hold

    def test_calc_hold_records_excluded_from_scope(self):
        b = self._batch(date(2026, 7, 1))
        pol = make_policy(self.partner, self.ins, batch=b)
        rec = make_hold_record(pol)
        self.assertNotIn(rec, list(
            recon.default_scope_for_cycle(date(2026, 7, 1))))


# ---------------------------------------------------------------------------
# End-to-end: parse an insurer-MIS workbook + reconcile; idempotency
# ---------------------------------------------------------------------------

class ReconcileWorkbookTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()

    def test_workbook_reconciles(self):
        pol = make_policy(self.partner, self.ins, policy_no='POL-1',
                          net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        run = make_run()
        buf = build_mis_xlsx([('POL-1', self.ins.canonical_name, 10000,
                               2500)])
        report = recon.reconcile_workbook(run, buf, [rec])
        run.refresh_from_db()
        self.assertEqual(run.status,
                         models.ReconciliationRunStatus.RECONCILED)
        self.assertEqual(report['matched'], 1)
        self.assertEqual(rec.reconciliations.get().match_result,
                         models.MatchResult.MATCHED)

    def test_unparseable_workbook_marks_run_failed(self):
        run = make_run()
        bad = io.BytesIO(b'this is not an xlsx file')
        with self.assertRaises(Exception):
            recon.reconcile_workbook(run, bad, [])
        run.refresh_from_db()
        self.assertEqual(run.status, models.ReconciliationRunStatus.FAILED)

    def test_reconcile_is_idempotent_per_run(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        run = make_run()
        stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                               premium='10000.00', incoming='2500.00')])
        recon.reconcile_run(run, [rec])
        recon.reconcile_run(run, [rec])   # re-run same run
        self.assertEqual(rec.reconciliations.filter(run=run).count(), 1)
        self.assertEqual(rec.reconciliations.get(run=run).match_result,
                         models.MatchResult.MATCHED)


# ---------------------------------------------------------------------------
# Review fix A: policy-side identity ambiguity (renewal shares a match_key)
# ---------------------------------------------------------------------------

class PolicyAmbiguityTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()

    def test_shared_match_key_holds_both_records_never_double_counts(self):
        """A renewal reuses insurer+policy_no (distinct issue_date -> distinct
        Policy); match_key excludes issue_date so both share a key. One insurer
        MIS row must NOT clear both payouts - both HOLD, the row is AMBIGUOUS,
        and neither record gets the receivable double-attributed."""
        p1 = make_policy(self.partner, self.ins, policy_no='POL-1',
                         issue_date=date(2026, 1, 15))
        p2 = make_policy(self.partner, self.ins, policy_no='POL-1',
                         issue_date=date(2026, 7, 10))   # renewal
        r1 = make_calc_record(p1, net_payable='1960.00')
        r2 = make_calc_record(p2, net_payable='1960.00')
        run = make_run()
        rows = stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                                      premium='10000.00', incoming='2500.00')])
        recon.reconcile_run(run, [r1, r2])
        i1 = r1.reconciliations.get(run=run)
        i2 = r2.reconciliations.get(run=run)
        self.assertEqual(i1.match_result, models.MatchResult.MISMATCH)
        self.assertEqual(i2.match_result, models.MatchResult.MISMATCH)
        self.assertTrue(i1.payout_hold and i2.payout_hold)
        self.assertIn('shared', i1.hold_reason.lower())
        rows[0].refresh_from_db()
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.AMBIGUOUS)
        r1.refresh_from_db()
        r2.refresh_from_db()
        self.assertIsNone(r1.incoming_commission)
        self.assertIsNone(r2.incoming_commission)

    def test_shared_key_with_no_mis_row_is_plain_not_found(self):
        """Two records sharing a key but with NO MIS row is not ambiguous -
        each is independently NOT_FOUND (no receivable to double-count)."""
        p1 = make_policy(self.partner, self.ins, policy_no='POL-1',
                         issue_date=date(2026, 1, 15))
        p2 = make_policy(self.partner, self.ins, policy_no='POL-1',
                         issue_date=date(2026, 7, 10))
        r1 = make_calc_record(p1)
        r2 = make_calc_record(p2)
        run = make_run()
        recon.reconcile_run(run, [r1, r2])
        self.assertEqual(r1.reconciliations.get(run=run).match_result,
                         models.MatchResult.NOT_FOUND)
        self.assertEqual(r2.reconciliations.get(run=run).match_result,
                         models.MatchResult.NOT_FOUND)


# ---------------------------------------------------------------------------
# Review fix B/D: same-cycle re-run aging + supersede lifecycle
# ---------------------------------------------------------------------------

class SameCycleRerunTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.user = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)

    def test_same_cycle_rerun_does_not_inflate_carry(self):
        pol = make_policy(self.partner, self.ins)
        rec = make_calc_record(pol)
        run_a = make_run(date(2026, 7, 1))
        recon.reconcile_run(run_a, [rec])   # NOT_FOUND -> held
        i_a = rec.reconciliations.get(run=run_a)
        self.assertEqual(i_a.cycles_carried, 0)

        # A corrected MIS re-upload = a NEW run for the SAME cycle.
        run_b = make_run(date(2026, 7, 1))
        recon.reconcile_run(run_b, [rec])
        i_b = rec.reconciliations.get(run=run_b)
        self.assertEqual(i_b.cycles_carried, 0)   # NOT 1 - same cycle
        self.assertEqual(i_b.first_held_cycle, date(2026, 7, 1))
        # The prior item is superseded; exactly one OPEN item remains.
        i_a.refresh_from_db()
        self.assertEqual(i_a.hold_state, models.HoldState.SUPERSEDED)
        self.assertEqual(len(recon.open_hold_item_ids()), 1)

        # A genuinely NEW cycle DOES age it.
        run_c = make_run(date(2026, 8, 1))
        recon.reconcile_run(run_c, [rec])
        self.assertEqual(rec.reconciliations.get(run=run_c).cycles_carried, 1)

    def test_superseded_item_cannot_be_released(self):
        pol = make_policy(self.partner, self.ins)
        rec = make_calc_record(pol)
        run1 = make_run(date(2026, 7, 1))
        recon.reconcile_run(run1, [rec])
        i1 = rec.reconciliations.get(run=run1)
        run2 = make_run(date(2026, 8, 1))
        recon.reconcile_run(run2, [rec])
        i2 = rec.reconciliations.get(run=run2)
        i1.refresh_from_db()
        self.assertEqual(i1.hold_state, models.HoldState.SUPERSEDED)
        # Releasing the stale (superseded) item is rejected...
        with self.assertRaises(ValueError):
            recon.release_hold(i1, self.user)
        # ...while the current OPEN hold is releasable and clears the carry.
        recon.release_hold(i2, self.user)
        self.assertEqual(recon.open_hold_record_ids(), [])


# ---------------------------------------------------------------------------
# Review fix E: an oversized amount is a surfaced ERROR (never a DB overflow)
# ---------------------------------------------------------------------------

class AmountRangeTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()

    def test_oversized_amount_is_error_not_a_crash(self):
        run = make_run()
        rows = stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                                      incoming='999999999999999.99')])
        self.assertEqual(rows[0].status, models.InsurerMisRowStatus.ERROR)
        self.assertIn('out of range', rows[0].reason)

    def test_an_oversized_amount_is_not_stored_in_its_column(self):
        # MYSQL-COPY-1. The column holds 14 digits, 2 after the point.
        # PostgreSQL and MySQL refuse a bigger value, so storing it made the
        # whole upload fail rather than show this one row as an ERROR; SQLite
        # stores anything, which is why no test saw it. The value is kept in
        # the reason and in the raw cells.
        run = make_run()
        rows = stage_cells(run, [
            cell('POL-1', self.ins.canonical_name,
                 incoming='999999999999999.99', premium='1000.00'),
            cell('POL-2', self.ins.canonical_name,
                 incoming='10.00', premium='-999999999999999.99'),
            cell('POL-3', self.ins.canonical_name,
                 incoming='1000000000000.00', premium='1000000000000.00'),
            cell('POL-4', self.ins.canonical_name,
                 incoming='999999999999.99', premium='-999999999999.99')])
        self.assertIsNone(rows[0].incoming_commission)
        self.assertEqual(rows[0].insurer_premium, Decimal('1000.00'))
        self.assertIn('999999999999999.99', rows[0].reason)
        self.assertIsNone(rows[1].insurer_premium)
        self.assertEqual(rows[1].incoming_commission, Decimal('10.00'))
        self.assertIn('-999999999999999.99', rows[1].reason)
        # Both too big: neither is stored, and the reason names the first.
        self.assertIsNone(rows[2].insurer_premium)
        self.assertIsNone(rows[2].incoming_commission)
        self.assertIn('premium', rows[2].reason)
        for row in rows[:3]:
            row.refresh_from_db()
            self.assertEqual(row.status, models.InsurerMisRowStatus.ERROR)
        # The largest amounts that fit are stored as they are.
        rows[3].refresh_from_db()
        self.assertNotEqual(rows[3].status, models.InsurerMisRowStatus.ERROR)
        self.assertEqual(rows[3].incoming_commission,
                         Decimal('999999999999.99'))
        self.assertEqual(rows[3].insurer_premium, Decimal('-999999999999.99'))


# ---------------------------------------------------------------------------
# PAY-6 / AUD-P4-001 - every reconciliation RUN leaves a trail
# ---------------------------------------------------------------------------
# A run that put 23 real records on payout hold wrote NO AuditLog row: the row
# existed only in reconcile_workbook, so a direct reconcile - the path the
# audit itself used - was silent. Opening a hold was untracked while releasing
# one was audited.

class ReconRunAuditTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()

    def _rows(self):
        return models.AuditLog.objects.filter(action=recon.RUN_AUDIT_ACTION)

    def test_a_direct_reconcile_writes_exactly_one_audited_row(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        run = make_run()
        stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                               premium='10000.00', incoming='2500.00')])
        recon.reconcile_run(run, [rec])

        self.assertEqual(self._rows().count(), 1)
        after = self._rows().get().after_values
        self.assertEqual(after['report']['matched'], 1)
        self.assertEqual(after['holds_opened'], 0)
        self.assertEqual(after['cycle_month'], '2026-07-01')

    def test_the_holds_a_run_opens_are_named_on_the_row(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        run = make_run()
        stage_cells(run, [cell('POL-1', self.ins.canonical_name,
                               premium='9999.00', incoming='2500.00')])
        report = recon.reconcile_run(run, [rec])

        self.assertEqual(report['on_hold'], 1)
        after = self._rows().get().after_values
        self.assertEqual(after['holds_opened'], 1)
        self.assertEqual(after['holds_opened_record_ids'], [rec.id])

    def test_the_workbook_path_does_not_double_count_the_run(self):
        pol = make_policy(self.partner, self.ins, net_premium='10000.00')
        rec = make_calc_record(pol, net_payable='1960.00')
        run = make_run()
        buf = build_mis_xlsx([('POL-1', self.ins.canonical_name, 10000, 2500)])
        recon.reconcile_workbook(run, buf, [rec])
        self.assertEqual(self._rows().count(), 1)
