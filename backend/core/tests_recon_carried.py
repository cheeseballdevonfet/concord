"""CARRY-VERDICT-1 (2026-10-06) - a later month's run does not rewrite what
an earlier month's statement showed.

FOUND by loading the August testing file as the real users would (sandbox
copy of the real book). July had 77 policies on a reconciliation hold, 31
of them on EVIDENCE from an insurer's own July statement (19 "we pay as
much or more than the insurer paid", 11 "premium differs", 1 both).
Recording "no statement received" for August - one click per insurer on the
Reconciliation screen - re-evaluated every one of those carried holds
against a run with no rows, and their standing verdict became "No statement
received from <insurer> for August 2026", with the insurer's figures gone.
Finance releases "no statement" holds per partner on trust (D-74); released
that way, a policy the July statement had FLAGGED would have been paid
against the insurer's own numbers.

THE RULE. A run changes a carried record's verdict only when it has new
evidence about that policy - a row of its own statement. A run that has
nothing about it RESTATES the earlier verdict (result, figures, reason);
only the cycle and the carry count move. And a "no statement received"
record speaks for its OWN month's policies, never for holds carried in.

Fixtures are SYNTHETIC (tests_recon_scope.two_insurer_book).
"""
from decimal import Decimal

from django.test import TestCase

from core import models, recon
from core.tests_recon import make_calc_record, make_policy
from core.tests_recon_scope import AUG, JUL, stmt, two_insurer_book


def _user(name, role):
    return models.User.objects.create_user(name, password='x', role=role,
                                           first_name='Ops', last_name='Person')


class CarriedBase(TestCase):
    def setUp(self):
        (self.ins_a, self.ins_b, self.rec_a, self.rec_b,
         self.map_a, self.map_b) = two_insurer_book()
        self.ops = _user('ops1', models.Role.OPERATIONS)
        # JULY, insurer A: its statement shows 1,500 came in against the
        # 1,960 we would pay - a hold on the insurer's own figures.
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_workbook(
            run, stmt('POL-A1', 10000, 1500),
            recon.scope_for_run(JUL, self.map_a), mapping=self.map_a)
        self.july_a = self.rec_a.reconciliations.get()
        # JULY, insurer B: no statement came, and that is recorded.
        recon.record_no_statement(JUL, self.ins_b, self.ops, 'No July file.')
        self.july_b = self.rec_b.reconciliations.get()

    def _standing(self, record):
        return record.reconciliations.order_by('-created_at', '-id').first()

    def _august_record(self, insurer, policy_no, premium='8000.00',
                       net='700.00'):
        batch, _made = models.IngestionBatch.objects.get_or_create(
            cycle_month=AUG, source=models.PolicySource.UPLOAD)
        return make_calc_record(make_policy(
            self.rec_a.policy.partner, insurer, policy_no=policy_no,
            net_premium=premium, batch=batch), net_payable=net)


class TheFixtureIsWhatItClaims(CarriedBase):
    def test_july_holds_one_on_evidence_and_one_on_no_statement(self):
        self.assertEqual(self.july_a.match_result, models.MatchResult.MISMATCH)
        self.assertEqual(self.july_a.incoming_commission, Decimal('1500.00'))
        self.assertIn('outgoing', self.july_a.hold_reason)
        self.assertEqual(self.july_a.hold_state, models.HoldState.OPEN)
        self.assertEqual(self.july_b.match_result,
                         models.MatchResult.NOT_FOUND)
        self.assertIn('No statement received', self.july_b.hold_reason)
        self.assertIn('July 2026', self.july_b.hold_reason)


class NoStatementSpeaksForItsOwnMonth(CarriedBase):
    def test_a_later_month_does_not_list_carried_holds_as_unchecked(self):
        # Nothing was loaded for August. The two July holds are carried
        # into August's scope, but they are not "August records with no
        # statement behind them" and the screen must not offer the act.
        self.assertEqual(recon.uncovered_by_insurer(AUG), [])

    def test_recording_it_for_a_month_with_only_carried_holds_refuses(self):
        with self.assertRaises(ValueError) as ctx:
            recon.record_no_statement(AUG, self.ins_a, self.ops,
                                      'No August file.')
        self.assertIn('Nothing of', str(ctx.exception))
        self.assertIn('August 2026', str(ctx.exception))
        # Nothing was written, and July's verdict stands as it was.
        self.assertEqual(self.rec_a.reconciliations.count(), 1)
        self.july_a.refresh_from_db()
        self.assertEqual(self.july_a.hold_state, models.HoldState.OPEN)
        self.assertEqual(self.july_a.match_result, models.MatchResult.MISMATCH)

    def test_it_covers_that_months_policies_and_leaves_carried_ones_alone(self):
        new = self._august_record(self.ins_a, 'POL-A2')
        rows = recon.uncovered_by_insurer(AUG)
        self.assertEqual([(r['insurer'], r['records'], str(r['net_payable']))
                          for r in rows],
                         [('Acme General Insurance Ltd', 1, '700.00')])
        run, report = recon.record_no_statement(
            AUG, self.ins_a, self.ops, 'No August file.')
        self.assertEqual((report['total'], report['not_found'],
                          report['on_hold']), (1, 1, 1))
        item = new.reconciliations.get()
        self.assertIn('No statement received', item.hold_reason)
        self.assertIn('August 2026', item.hold_reason)
        # The July policy was not part of that run at all: its standing
        # verdict is still the July statement's, word for word.
        standing = self._standing(self.rec_a)
        self.assertEqual(standing.pk, self.july_a.pk)
        self.assertEqual(standing.hold_state, models.HoldState.OPEN)
        self.assertEqual(standing.incoming_commission, Decimal('1500.00'))
        self.assertIn('outgoing', standing.hold_reason)
        self.assertNotIn('No statement received', standing.hold_reason)


class ALaterStatementNeedsEvidenceToChangeAVerdict(CarriedBase):
    def _august_statement(self, *rows):
        from core.tests_recon import build_mis_xlsx
        run = models.ReconciliationRun.objects.create(cycle_month=AUG)
        recon.reconcile_workbook(
            run, build_mis_xlsx(list(rows), headers=(
                'Policy Number', 'Premium', 'Incoming Commission')),
            recon.scope_for_run(AUG, self.map_a), mapping=self.map_a)
        return run

    def test_a_statement_without_the_policy_restates_the_july_verdict(self):
        new = self._august_record(self.ins_a, 'POL-A2')
        run = self._august_statement(('POL-A2', 8000, 1200))
        # The August policy is judged on the August statement.
        self.assertEqual(new.reconciliations.get().match_result,
                         models.MatchResult.MATCHED)
        # The July policy is not in it. Its verdict is RESTATED, not
        # replaced by "not found": same result, same figures, same words.
        standing = self._standing(self.rec_a)
        self.assertEqual(standing.run_id, run.pk)
        self.assertEqual(standing.cycle_month, AUG)
        self.assertEqual(standing.match_result, models.MatchResult.MISMATCH)
        self.assertEqual(standing.incoming_commission, Decimal('1500.00'))
        self.assertEqual(standing.outgoing_commission,
                         self.july_a.outgoing_commission)
        self.assertEqual(standing.insurer_premium, self.july_a.insurer_premium)
        self.assertEqual(standing.commission_margin,
                         self.july_a.commission_margin)
        self.assertEqual(standing.hold_reason, self.july_a.hold_reason)
        self.assertTrue(standing.payout_hold)
        self.assertEqual(standing.hold_state, models.HoldState.OPEN)
        # The lifecycle still moves: one OPEN item, aged by one cycle.
        self.assertEqual(standing.first_held_cycle, JUL)
        self.assertEqual(standing.cycles_carried, 1)
        self.july_a.refresh_from_db()
        self.assertEqual(self.july_a.hold_state, models.HoldState.SUPERSEDED)
        self.assertEqual(self.rec_a.reconciliations.filter(
            hold_state=models.HoldState.OPEN).count(), 1)
        # The record keeps the incoming the July statement mirrored onto it.
        self.rec_a.refresh_from_db()
        self.assertEqual(self.rec_a.incoming_commission, Decimal('1500.00'))

    def test_a_statement_that_carries_the_policy_does_replace_it(self):
        # New evidence wins: August's statement lists the July policy with
        # 2,500 in against 1,960 out - matched, and the hold is gone.
        self._august_record(self.ins_a, 'POL-A2')
        self._august_statement(('POL-A2', 8000, 1200),
                               ('POL-A1', 10000, 2500))
        standing = self._standing(self.rec_a)
        self.assertEqual(standing.match_result, models.MatchResult.MATCHED)
        self.assertEqual(standing.incoming_commission, Decimal('2500.00'))
        self.assertFalse(standing.payout_hold)
        self.assertEqual(self.rec_a.reconciliations.filter(
            hold_state=models.HoldState.OPEN).count(), 0)

    def test_a_restated_verdict_is_restated_again_the_month_after(self):
        from datetime import date
        self._august_record(self.ins_a, 'POL-A2')
        self._august_statement(('POL-A2', 8000, 1200))
        sep = date(2026, 9, 1)
        run = models.ReconciliationRun.objects.create(cycle_month=sep)
        recon.reconcile_run(run, [self.rec_a])
        standing = self._standing(self.rec_a)
        self.assertEqual(standing.cycle_month, sep)
        self.assertEqual(standing.match_result, models.MatchResult.MISMATCH)
        self.assertEqual(standing.incoming_commission, Decimal('1500.00'))
        self.assertEqual(standing.hold_reason, self.july_a.hold_reason)
        self.assertEqual(standing.cycles_carried, 2)

    def test_a_no_statement_hold_keeps_its_own_month_in_its_words(self):
        # Insurer B never sent July. A later run that has nothing about the
        # policy must not turn "no statement for July" into a bare
        # "not found in the August statement".
        run = models.ReconciliationRun.objects.create(cycle_month=AUG)
        recon.reconcile_run(run, [self.rec_b])
        standing = self._standing(self.rec_b)
        self.assertEqual(standing.cycle_month, AUG)
        self.assertEqual(standing.hold_reason, self.july_b.hold_reason)
        self.assertIn('July 2026', standing.hold_reason)
        self.assertEqual(standing.cycles_carried, 1)

    def test_a_same_month_re_run_is_untouched_by_this_rule(self):
        # The rule is about a LATER month. Re-running July itself without
        # the row is a correction of July and reads as it always did.
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        recon.reconcile_run(run, [self.rec_a])
        standing = self._standing(self.rec_a)
        self.assertEqual(standing.match_result, models.MatchResult.NOT_FOUND)
        self.assertNotEqual(standing.hold_reason, self.july_a.hold_reason)
        self.assertEqual(standing.cycles_carried, 0)
