"""W-1 (BUILDABLE-NOW sprint) - the ZERO-PAYOUT SWEEP.

THE HOLE THIS CLOSES: every other failure shape routes to HOLD and is LOUD.
A resolved rate of ZERO pays nothing and looks FINISHED - status CALCULATED,
a full money set, no hold reason, nothing red on any screen. It is the one
shape that violates NO SILENT WRONG PAYOUT without tripping anything. The
June pass found exactly that: a Care portability cell resolving to an
explicit 0.0000 where the client actually pays 10%.

Proven here:
  - a CALCULATED record with a zero rate and a non-zero premium is SURFACED;
  - the deliberate NIL (a code-change first-year renewal, engine FORCE_NIL
    provenance) is surfaced too but marked EXPLAINED, so finance triages the
    unexplained ones first and the explained ones are never silently hidden;
  - a normal payable record and a HOLD record are NOT surfaced (a HOLD is
    already loud - the sweep is not a second hold list);
  - a zero PREMIUM row is not a zero-rate finding (nothing to pay on);
  - totals are summed in PYTHON (GAP-S1d), never a DB Sum();
  - the sweep is the seventh REPORT, so the screen and its .xlsx come free;
  - the service does NOT import engine.py (seam (a) untouched).

Fixtures are SYNTHETIC. The sweep READS already-computed records; it
recomputes nothing.
"""
import io
from datetime import date
from decimal import Decimal
from io import StringIO

import openpyxl
from django.core.management import call_command
from django.core.management.base import CommandError
from rest_framework.test import APITestCase

from core import models, reports, reports_export, zero_sweep
from core.tests_recon import (make_hold_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)


from core.tests_seam_imports import assert_no_engine_import


def zero_record(policy, rate='0.0000', explained=False):
    """A CALCULATED record that pays NOTHING: rate 0 -> gross/GST/TDS/net all
    0. The GAP-S1c constraint is satisfied (every money field present), which
    is exactly why this shape is invisible today."""
    applied = None
    if explained:
        applied = {'transaction_gate': {'transaction_type': 'CODE_CHANGE',
                                        'outcome': 'FORCE_NIL',
                                        'authority': 'finance C6'}}
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.CALCULATED,
        rate_used=Decimal(rate), gross_referral=Decimal('0.00'),
        gst_amount=Decimal('0.00'), final_referral=Decimal('0.00'),
        tds_pct=Decimal('2.00'), tds_amount=Decimal('0.00'),
        net_payable=Decimal('0.00'), applied_rules=applied)


def paid_record(policy):
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.CALCULATED,
        rate_used=Decimal('10.0000'), gross_referral=Decimal('1000.00'),
        gst_amount=Decimal('0.00'), final_referral=Decimal('1000.00'),
        tds_pct=Decimal('2.00'), tds_amount=Decimal('20.00'),
        net_payable=Decimal('980.00'))


class ZeroSweepBase(APITestCase):

    def setUp(self):
        self.user = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.user)
        self.ins = make_insurer('Care Health Insurance Ltd')
        self.partner = make_partner('Acme Partners')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def _policy(self, no, premium='50000.00'):
        return make_policy(self.partner, self.ins, policy_no=no,
                           net_premium=premium, batch=self.batch)


class ZeroSweepServiceTests(ZeroSweepBase):

    def test_zero_rate_calculated_record_is_surfaced(self):
        """THE PIN. A zero rate on a real premium pays nothing and raises no
        hold. Nothing in the product surfaces it before this sweep."""
        zero_record(self._policy('Z-1'))
        paid_record(self._policy('OK-1'))

        result = zero_sweep.sweep_cycle(JUL)

        self.assertEqual([r['policy_no'] for r in result['rows']], ['Z-1'])
        row = result['rows'][0]
        self.assertEqual(row['partner'], 'Acme Partners')
        self.assertEqual(row['insurer'], 'Care Health Insurance Ltd')
        self.assertEqual(row['net_premium'], Decimal('50000.00'))
        self.assertEqual(row['rate_used'], Decimal('0.0000'))
        self.assertEqual(row['net_payable'], Decimal('0.00'))
        self.assertFalse(row['explained'])

    def test_explicit_nil_is_surfaced_but_marked_explained(self):
        """A code-change first-year renewal pays NIL BY RULE (engine
        FORCE_NIL). It still appears - finance confirms every zero - but it
        is not mixed in with the unexplained ones."""
        zero_record(self._policy('NIL-1'), explained=True)
        zero_record(self._policy('Z-1'))

        result = zero_sweep.sweep_cycle(JUL)
        by_no = {r['policy_no']: r for r in result['rows']}

        self.assertEqual(sorted(by_no), ['NIL-1', 'Z-1'])
        self.assertTrue(by_no['NIL-1']['explained'])
        self.assertIn('FORCE_NIL', by_no['NIL-1']['provenance'])
        self.assertFalse(by_no['Z-1']['explained'])
        self.assertEqual(result['totals']['unexplained'], 1)
        self.assertEqual(result['totals']['explained'], 1)

    def test_hold_record_is_not_a_zero_finding(self):
        """A HOLD is ALREADY loud (NULL money + a reason). The sweep exists
        for the silent shape only - duplicating the hold list would bury it."""
        make_hold_record(self._policy('H-1'))
        self.assertEqual(zero_sweep.sweep_cycle(JUL)['rows'], [])

    def test_zero_premium_row_is_not_a_finding(self):
        """No premium, nothing to pay on - a zero payout is arithmetically
        right, not a missing rate."""
        zero_record(self._policy('ZP-1', premium='0.00'))
        self.assertEqual(zero_sweep.sweep_cycle(JUL)['rows'], [])

    def test_approved_zero_is_swept_too(self):
        """A zero that four humans already signed is WORSE, not out of
        scope: the sweep covers every record asserting a payable figure
        (models.MONEY_REQUIRED_STATUSES - the same single source the DB
        money constraint uses)."""
        rec = zero_record(self._policy('A-1'))
        rec.status = models.CommissionStatus.APPROVED
        rec.save(update_fields=['status'])
        self.assertEqual([r['policy_no']
                          for r in zero_sweep.sweep_cycle(JUL)['rows']],
                         ['A-1'])

    def test_totals_are_python_sums_of_premium_at_risk(self):
        zero_record(self._policy('Z-1', premium='50000.00'))
        zero_record(self._policy('Z-2', premium='25000.50'))
        totals = zero_sweep.sweep_cycle(JUL)['totals']
        self.assertEqual(totals['policies'], 2)
        self.assertEqual(totals['net_premium'], Decimal('75000.50'))

    def test_other_cycle_is_out_of_scope(self):
        other = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 6, 1), source=models.PolicySource.UPLOAD)
        zero_record(make_policy(self.partner, self.ins, policy_no='JUN-1',
                                net_premium='50000.00', batch=other))
        self.assertEqual(zero_sweep.sweep_cycle(JUL)['rows'], [])

    def test_service_does_not_import_engine(self):
        # Reads already-computed figures; recomputes no blessed number.
        # RECALIBRATED s107 follow-on 48 (AUD-A2-003 / AUD-A2-006).
        # This body used to be `assertNotIn('engine', vars(...))`, which
        # by Python import semantics catches ONLY the `from core import
        # engine` spelling - `from core.engine import X`, `import
        # core.engine`, an `as` alias and any function-local import all
        # load engine.py and left it green. NO ASSERTION WAS DROPPED: the
        # count fell because both moved into assert_no_engine_import,
        # which makes the SAME name-binding assertion AND an AST walk over
        # every import statement at any depth. The helper's own behaviour
        # - that it catches all five spellings, flags calc_runs (which
        # imports the engine by design), and does not fire on innocent
        # imports - is pinned in tests_seam_imports.
        assert_no_engine_import(self, zero_sweep)


class ZeroSweepReportTests(ZeroSweepBase):
    """The sweep is the SEVENTH report, so the picker, the screen and the
    Excel export come from the machinery that already exists."""

    def test_report_key_is_in_the_registry(self):
        self.assertIn(reports.ZERO_PAYOUT, reports.REPORT_KEYS)

    def test_report_lists_the_zero_row_and_not_the_paid_one(self):
        zero_record(self._policy('Z-1'))
        paid_record(self._policy('OK-1'))
        payload = reports.build_report(reports.ZERO_PAYOUT, JUL)
        self.assertEqual([r['cells']['policy_no'] for r in payload['rows']],
                         ['Z-1'])
        self.assertIsNone(payload['blocked'])

    def test_report_endpoint_serves_it(self):
        zero_record(self._policy('Z-1'))
        resp = self.client.get('/api/reports/%s/?cycle=2026-07'
                               % reports.ZERO_PAYOUT)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(len(resp.data['rows']), 1)

    def test_export_loads_back(self):
        zero_record(self._policy('Z-1'))
        payload = reports.build_report(reports.ZERO_PAYOUT, JUL)
        buf = io.BytesIO()
        reports_export.build_report_xlsx(payload).save(buf)
        buf.seek(0)
        ws = openpyxl.load_workbook(buf).active
        self.assertIn('Z-1', [c.value for row in ws.iter_rows()
                              for c in row])

    def test_report_has_no_money_totals_row(self):
        """A totals row over an all-zero payout column would read '0.00' and
        imply nothing is wrong. The number that matters (premium at risk) is
        in the note, where a human reads it."""
        zero_record(self._policy('Z-1'))
        payload = reports.build_report(reports.ZERO_PAYOUT, JUL)
        self.assertIsNone(payload['totals'])
        self.assertIn('50000.00', payload['note'])


class ZeroSweepCommandTests(ZeroSweepBase):
    """The run week may be driven from the command line, off the SAME
    service - the two surfaces cannot disagree about what a zero is."""

    def _run(self, *args):
        out = StringIO()
        call_command('zero_sweep', '2026-07', *args, stdout=out)
        return out.getvalue()

    def test_lists_the_finding_and_the_premium_at_risk(self):
        zero_record(self._policy('Z-1'))
        out = self._run()
        self.assertIn('Z-1', out)
        self.assertIn('50000.00', out)
        self.assertIn('UNEXPLAINED', out)

    def test_unexplained_flag_hides_the_deliberate_nil(self):
        zero_record(self._policy('NIL-1'), explained=True)
        zero_record(self._policy('Z-1'))
        self.assertIn('NIL-1', self._run())
        self.assertNotIn('NIL-1', self._run('--unexplained'))

    def test_clean_cycle_says_so(self):
        paid_record(self._policy('OK-1'))
        self.assertIn('No zero-payout policies', self._run())

    def test_a_bad_cycle_is_loud(self):
        with self.assertRaises(CommandError):
            call_command('zero_sweep', 'July')


class ZeroPayoutFlagOnTheRowTests(ZeroSweepBase):
    """s92 (AUD-B4-001, the LAST clause of it): the finding's sting was never
    the detection - `sweep` above already detects correctly. It was that the
    ONLY surfacing was a report someone had to choose to open, while the row
    itself sat in the payout list and the approval queue looking finished.

    The first real July run made it concrete: three Portability rows priced at
    Rs 0.00 on Rs 94,409 of premium, status CALCULATED, hold_reason ''.

    These pin the verdict travelling to where the decision is made - and pin
    that it is the SAME verdict, never a second copy of the rule."""

    def test_flag_is_none_for_an_ordinary_paying_record(self):
        record = paid_record(self._policy('OK-1'))
        self.assertIsNone(zero_sweep.flag_for(record))

    def test_flag_marks_an_unexplained_zero_and_names_the_grid_cell(self):
        record = zero_record(self._policy('Z-1'))
        record.applied_rules = {
            'cell': {'id': 1141, 'signature': 'business_type=PORTABILITY',
                     'rate': '0.0000'},
            'version': {'effective_month': '2026-07-01'}}
        record.save(update_fields=['applied_rules'])

        flag = zero_sweep.flag_for(record)

        self.assertEqual(flag['kind'], 'zero_rate')
        self.assertFalse(flag['explained'])
        self.assertIn('1141', flag['provenance'])
        # The note must say the two things an approver needs: that it pays
        # nothing, and that nothing explains it.
        self.assertIn('pays nothing', flag['note'])
        self.assertIn('NO rule explains it', flag['note'])
        self.assertIn('BEFORE approving', flag['note'])

    def test_flag_marks_an_explained_zero_differently(self):
        record = zero_record(self._policy('Z-2'), explained=True)
        flag = zero_sweep.flag_for(record)
        self.assertTrue(flag['explained'])
        self.assertIn('FORCE_NIL', flag['provenance'])
        self.assertNotIn('NO rule explains it', flag['note'])

    def test_flag_agrees_with_the_sweep_exactly(self):
        """THE ANTI-DRIFT PIN. The chip and the report must never be able to
        disagree about what a zero is - so the per-record projection is
        asserted against the sweep's own verdict for every record."""
        zero_record(self._policy('Z-1'))
        zero_record(self._policy('Z-2'), explained=True)
        paid_record(self._policy('OK-1'))

        swept = {r['policy_no']: r for r in zero_sweep.sweep_cycle(JUL)['rows']}
        for record in models.CommissionRecord.objects.select_related('policy'):
            flag = zero_sweep.flag_for(record)
            row = swept.get(record.policy.policy_no)
            if row is None:
                self.assertIsNone(flag, record.policy.policy_no)
                continue
            self.assertIsNotNone(flag, record.policy.policy_no)
            self.assertEqual(flag['kind'], row['kind'])
            self.assertEqual(flag['explained'], row['explained'])
            self.assertEqual(flag['provenance'], row['provenance'])

    def test_a_hold_is_not_flagged_it_is_already_loud(self):
        held = make_hold_record(self._policy('H-1'))
        self.assertIsNone(zero_sweep.flag_for(held))

    def test_the_payout_row_api_carries_the_flag(self):
        zero_record(self._policy('Z-1'))
        paid_record(self._policy('OK-1'))

        resp = self.client.get('/api/payouts/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        rows = {r['policy_no']: r for r in resp.json()['results']}
        self.assertIsNone(rows['OK-1']['zero_payout'])
        self.assertIsNotNone(rows['Z-1']['zero_payout'])
        self.assertFalse(rows['Z-1']['zero_payout']['explained'])
        self.assertIn('pays nothing', rows['Z-1']['zero_payout']['note'])

    def test_the_approval_queue_carries_the_flag(self):
        """The approval gate is where a silent zero actually costs money."""
        from core import approvals
        record = zero_record(self._policy('Z-1'))
        approvals.enqueue(record)

        resp = self.client.get('/api/approvals/queue/?step=OPERATIONS')
        self.assertEqual(resp.status_code, 200)
        payload = resp.json()
        rows = payload['results'] if isinstance(payload, dict) else payload
        row = [r for r in rows if r['policy_no'] == 'Z-1'][0]
        self.assertIsNotNone(row['zero_payout'])
        self.assertIn('pays nothing', row['zero_payout']['note'])

    def test_the_flag_reclassifies_nothing(self):
        """It ADDS a warning. display_status, the money and the record status
        are untouched, so no total moves and no filter changes meaning."""
        from core import payouts
        record = zero_record(self._policy('Z-1'))
        self.assertEqual(payouts.display_status(record), payouts.CALCULATED)
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.net_payable, Decimal('0.00'))


# ---------------------------------------------------------------------------
# PAY-3 / AUD-P1-003 - the answered rule APPLIED: an unexplained zero HOLDS
# ---------------------------------------------------------------------------
# Pooja, 2026-08-12: "Hold policy for review for now, in future, we can make
# it zero if management confirms". Until s97 the platform only WARNED - the
# audit watched a Rs 0.00 record on Rs 34,489 of premium walk all four
# approval steps to APPROVED with four distinct actors, after which the run
# SKIPS it and the answer can no longer reach it.

class UnexplainedZeroHoldsTests(APITestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def _policy(self, no):
        return make_policy(self.partner, self.ins, policy_no=no,
                           net_premium='34489.00', batch=self.batch)

    def test_the_run_routes_an_unexplained_zero_to_hold(self):
        from core import calc_runs
        record = zero_record(self._policy('Z-1'))
        self.assertTrue(calc_runs._hold_unexplained_zero(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertIn('ZERO PAYOUT HELD', record.hold_reason)
        self.assertIn('NO rule explains it', record.hold_reason)
        # The engine's HOLD shape: NULL money, never a fabricated zero.
        self.assertIsNone(record.net_payable)
        self.assertIsNone(record.rate_used)

    def test_an_explained_nil_is_left_alone(self):
        from core import calc_runs
        record = zero_record(self._policy('Z-2'), explained=True)
        self.assertFalse(calc_runs._hold_unexplained_zero(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.net_payable, Decimal('0.00'))

    def test_a_paying_record_is_untouched(self):
        from core import calc_runs
        record = paid_record(self._policy('OK-1'))
        self.assertFalse(calc_runs._hold_unexplained_zero(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)

    def test_approving_an_unexplained_zero_needs_the_token(self):
        from core import approvals
        record = zero_record(self._policy('Z-3'))
        ops = models.User.objects.create_user(
            'ops-zero', password='x', role=models.Role.OPERATIONS)
        approvals.enqueue(record, actor=ops)

        # The audit's shape: four ordinary sign-offs, nothing looking at what
        # the record is worth. The FIRST one is now refused.
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(record, ops, models.ApprovalDecision.APPROVE)
        self.assertIn('pays NOTHING', str(ctx.exception))
        self.assertIn(approvals.ZERO_ACK_TOKEN, str(ctx.exception))
        record.refresh_from_db()
        self.assertEqual(record.current_step, models.ApprovalStep.OPERATIONS)

        # A vague comment does NOT clear it.
        with self.assertRaises(approvals.ApprovalError):
            approvals.decide(record, ops, models.ApprovalDecision.APPROVE,
                             comment='ok fine')

        # The token does - and it is recorded verbatim.
        note = 'Finance confirmed on 2026-08-12. %s' % approvals.ZERO_ACK_TOKEN
        approvals.decide(record, ops, models.ApprovalDecision.APPROVE,
                         comment=note)
        record.refresh_from_db()
        self.assertEqual(record.current_step, models.ApprovalStep.REVIEW)
        self.assertTrue(models.Approval.objects.filter(
            policy=record.policy, comment=note).exists())

    def test_an_explained_nil_approves_normally(self):
        from core import approvals
        record = zero_record(self._policy('Z-4'), explained=True)
        ops = models.User.objects.create_user(
            'ops-nil', password='x', role=models.Role.OPERATIONS)
        approvals.enqueue(record, actor=ops)
        approvals.decide(record, ops, models.ApprovalDecision.APPROVE)
        record.refresh_from_db()
        self.assertEqual(record.current_step, models.ApprovalStep.REVIEW)

    def test_a_zero_finance_confirmed_on_the_policy_is_not_re_held(self):
        """ZERO-DISPOSE-1 (s112). Her disposition for this hold is 'we can
        make it zero if management confirms'; the confirmation is recorded
        on the policy by one audited act. The stage gate read it and the
        run did not, so every recompute put a confirmed zero back on hold.
        The run now leaves it CALCULATED at 0.00 - and nothing else moves:
        the sweep still calls it a zero no RULE explains, and the approval
        belt still asks for its token."""
        from core import approvals, calc_runs, policy_facts
        fin = models.User.objects.create_user(
            'fin-zero', password='x', role=models.Role.FINANCE)
        confirmed = self._policy('Z-6')
        policy_facts.confirm(confirmed, policy_facts.ZERO_CONFIRMED,
                             'Pooja 2026-08-25 item 4 (D-26 amended)', fin)
        record = zero_record(confirmed)
        self.assertFalse(calc_runs._hold_unexplained_zero(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.net_payable, Decimal('0.00'))
        self.assertEqual(record.hold_reason or '', '')

        # The control: the same zero on a policy nobody confirmed holds.
        plain = zero_record(self._policy('Z-7'))
        self.assertTrue(calc_runs._hold_unexplained_zero(plain))

        # Nothing else is loosened by the confirmation.
        self.assertFalse(zero_sweep.flag_for(record)['explained'])
        ops = models.User.objects.create_user(
            'ops-conf', password='x', role=models.Role.OPERATIONS)
        approvals.enqueue(record, actor=ops)
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(record, ops, models.ApprovalDecision.APPROVE)
        self.assertIn(approvals.ZERO_ACK_TOKEN, str(ctx.exception))

    def test_a_held_zero_can_no_longer_enter_the_chain_at_all(self):
        from core import approvals, calc_runs
        record = zero_record(self._policy('Z-5'))
        calc_runs._hold_unexplained_zero(record)
        ops = models.User.objects.create_user(
            'ops-held', password='x', role=models.Role.OPERATIONS)
        with self.assertRaises(approvals.ApprovalError):
            approvals.enqueue(record, actor=ops)


class AgreedReadingProvenanceTests(APITestCase):
    """s101: a zero that came from an AGREED candidate reading has no single
    cell; the sweep names the readings, never "no provenance"."""

    def test_agreed_readings_are_named(self):
        partner = make_partner('Agreed Partner')
        insurer = make_insurer()
        policy = make_policy(partner, insurer, policy_no='AGREED-1')
        record = zero_record(policy)
        record.applied_rules = {
            'version': {'id': 1, 'effective_month': '2026-07-01'},
            'cell': None,
            'membership_candidates': {'rate_row': {
                'source_token': 'HDFC X', 'agreed_rate': '0.0000',
                'agreed_basis': 'NET',
                'readings': {'ROW_A': {'rate': '0.0000'},
                             'ROW_B': {'rate': '0.0000'}}}}}
        record.save(update_fields=['applied_rules'])
        flag = zero_sweep.flag_for(record)
        self.assertFalse(flag['explained'])
        self.assertIn('Agreed candidate readings', flag['provenance'])
        self.assertIn('ROW_A, ROW_B', flag['provenance'])
        self.assertIn('2026-07-01', flag['provenance'])
        self.assertNotIn('No rate provenance', flag['provenance'])


class RulePricedZeroTests(APITestCase):
    """s101 review: a terminal RateRule that yields ZERO (FORCE_NIL, or
    FORCE_RATE at 0) is the second deliberate zero - EXPLAINED, naming the
    rule, never "no provenance ... predates the D2 resolver"."""

    def _rule_record(self, outcome, value):
        partner = make_partner('Rule Partner')
        insurer = make_insurer()
        policy = make_policy(partner, insurer, policy_no='RULE-0')
        record = zero_record(policy)
        record.applied_rules = {
            'version': {'id': 1, 'effective_month': '2026-07-01'},
            'rules': [{'id': 99, 'code': 'DECLINED_NIL', 'outcome': outcome,
                       'value': value, 'role': 'terminal'}],
            'cell': None}
        record.save(update_fields=['applied_rules'])
        return record

    def test_force_nil_rule_is_explained(self):
        flag = zero_sweep.flag_for(self._rule_record('FORCE_NIL', None))
        self.assertTrue(flag['explained'])
        self.assertIn('DECLINED_NIL', flag['provenance'])
        self.assertIn('FORCE_NIL', flag['provenance'])

    def test_force_rate_zero_rule_is_explained(self):
        flag = zero_sweep.flag_for(self._rule_record('FORCE_RATE', '0.0000'))
        self.assertTrue(flag['explained'])
        self.assertIn('DECLINED_NIL', flag['provenance'])

    def test_a_force_rate_rule_at_a_non_zero_rate_explains_nothing(self):
        # s107 follow-on 45 (refuter): a flat 10% rule explains the RATE. A
        # record that pays nothing under it is exactly as unexplained as one
        # priced off a zero cell.
        flag = zero_sweep.flag_for(self._rule_record('FORCE_RATE', '10.0000'))
        self.assertFalse(flag['explained'])
