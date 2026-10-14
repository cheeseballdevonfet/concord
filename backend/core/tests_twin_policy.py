"""AUD-H2-002 / AUD-C3-001 (s107 follow-on 45): the same policy number under
two partners - the June addendum block.

THE HOLE THIS CLOSES. Seven pairs consolidated as two policies each under
two partners; D-04 made the in-house copy non-payable, so a pair can no
longer pay twice - but four pairs carry DIFFERENT premiums between their
copies and nobody decided which copy's premium is the base. The payable
copy priced on whatever ITS row carried, with nothing to look at.

Proven here:
  - the guard flags a payable record whose cycle twin under another partner
    carries a different premium, and stays silent when the premiums agree,
    when the twin is in another cycle, under the same partner, or when the
    policy has no cycle at all;
  - the run site holds it with the prefix + the guard's sentence (NULL
    money, applied_rules kept) and counts it (twin_premium_held); the
    approval belt refuses an APPROVE on one computed earlier;
  - at the FRONT DOOR the same number under another partner within the
    window is NOTED on the VALID row (never a hold, never a merge), against
    an earlier row of the batch and against an already-consolidated policy;
    a renewal a year on is not noted; re-validation reproduces the note.

Fixtures SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import (approvals, calc_runs, ingestion, models, policy_facts,
                  twin_premium_guard)
from core.tests_ingestion import (build_xlsx, make_template, row,
                                  seed_insurer, seed_partner, stage)
from core.tests_recon import (make_calc_record, make_hold_record,
                              make_insurer, make_partner, make_policy)

JUL = date(2026, 7, 1)


class TwinPremiumGuardTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.payable = make_partner('Payable Partner')
        self.other = make_partner('Other Partner')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def _pair(self, no, premium_a, premium_b, other_batch=None,
              other_partner=None):
        a = make_policy(self.payable, self.ins, policy_no=no,
                        net_premium=premium_a, batch=self.batch,
                        issue_date=date(2026, 6, 2))
        b = make_policy(other_partner or self.other, self.ins, policy_no=no,
                        net_premium=premium_b,
                        batch=other_batch or self.batch,
                        issue_date=date(2026, 6, 1))
        return a, b

    def test_a_twin_with_a_different_premium_is_a_finding(self):
        a, b = self._pair('D272159039', '12760.00', '12446.44')
        record = make_calc_record(a)
        flag = twin_premium_guard.flag_for(record)
        self.assertIsNotNone(flag)
        self.assertEqual(flag['twins'], [b.pk])
        self.assertIn('D272159039', flag['note'])
        self.assertIn('Other Partner', flag['note'])
        self.assertIn('12446.44', flag['note'])
        self.assertIn('12760.00', flag['note'])
        self.assertIn('AUD-H2-002', flag['note'])

    def test_a_twin_with_the_same_premium_is_not(self):
        """RECALIBRATED 2026-10-14 (TWIN-PAYABLE-1). This pinned None for a
        same-premium twin under ANY partner: that was safe only while one
        copy of every pair was in-house and non-payable (D-04). It now pins
        the non-payable case; two PAYABLE partners are pinned below."""
        self.other.is_payable = False
        self.other.non_payable_reason = 'in-house - no payout (D-04)'
        self.other.save(update_fields=['is_payable', 'non_payable_reason'])
        a, _b = self._pair('B4002618', '28941.00', '28941.00')
        self.assertIsNone(twin_premium_guard.flag_for(make_calc_record(a)))

    def test_a_same_premium_twin_under_another_payable_partner_is(self):
        a, b = self._pair('B4002619', '28941.00', '28941.00')
        flag = twin_premium_guard.flag_for(make_calc_record(a))
        self.assertIsNotNone(flag)
        self.assertEqual(flag['twins'], [b.pk])
        self.assertIn('both partners are payable', flag['note'])
        self.assertIn('Pay this copy', flag['note'])
        self.assertIn('Other Partner', flag['note'])
        # And the other copy, from its side.
        self.assertIsNotNone(twin_premium_guard.flag_for(
            make_calc_record(b)))

    def test_confirming_one_copy_prices_it_and_keeps_the_other_held(self):
        a, b = self._pair('B4002620', '28941.00', '28941.00')
        fin = models.User.objects.create_user(
            'fin-twin', password='x', role=models.Role.FINANCE)
        policy_facts.confirm(a, policy_facts.TWIN_PREMIUM_BASE, '28941.00',
                             fin)
        a.refresh_from_db()
        self.assertIsNone(twin_premium_guard.flag_for(make_calc_record(a)))
        self.assertIsNotNone(twin_premium_guard.flag_for(
            make_calc_record(b)))

    def test_a_twin_in_another_cycle_is_not(self):
        aug = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 8, 1), source=models.PolicySource.UPLOAD)
        a, _b = self._pair('TW-C', '100.00', '200.00', other_batch=aug)
        self.assertIsNone(twin_premium_guard.flag_for(make_calc_record(a)))

    def test_the_same_partner_is_not_a_twin(self):
        a, _b = self._pair('TW-P', '100.00', '200.00',
                           other_partner=self.payable)
        self.assertIsNone(twin_premium_guard.flag_for(make_calc_record(a)))

    def test_a_policy_outside_any_cycle_has_no_twin(self):
        a = make_policy(self.payable, self.ins, policy_no='TW-N',
                        net_premium='100.00')
        make_policy(self.other, self.ins, policy_no='TW-N',
                    net_premium='200.00', batch=self.batch,
                    issue_date=date(2026, 6, 30))
        self.assertIsNone(twin_premium_guard.flag_for(make_calc_record(a)))

    def test_a_hold_is_not_a_finding(self):
        a, _b = self._pair('TW-H', '100.00', '200.00')
        self.assertIsNone(twin_premium_guard.flag_for(make_hold_record(a)))

    def test_a_twin_spelled_differently_is_still_a_twin(self):
        # The refuter's PAYS: the identity key folds case and spacing, so
        # the guard must too.
        a = make_policy(self.payable, self.ins, policy_no='tw-x  1',
                        net_premium='100.00', batch=self.batch,
                        issue_date=date(2026, 6, 2))
        make_policy(self.other, self.ins, policy_no='TW-X 1',
                    net_premium='200.00', batch=self.batch,
                    issue_date=date(2026, 6, 1))
        self.assertIsNotNone(twin_premium_guard.flag_for(make_calc_record(a)))

    def test_a_confirmed_base_on_this_copy_lifts_the_hold(self):
        a, b = self._pair('TW-CF', '12760.00', '12446.44')
        record = make_calc_record(a)
        self.assertIsNotNone(twin_premium_guard.flag_for(record))
        fin = models.User.objects.create_user(
            'fin-tw', password='x', role=models.Role.FINANCE)
        policy_facts.confirm(a, policy_facts.TWIN_PREMIUM_BASE, '12760.00',
                             actor=fin)
        record = models.CommissionRecord.objects.get(pk=record.pk)
        self.assertIsNone(twin_premium_guard.flag_for(record))
        # Confirming THIS copy says nothing about the other one.
        self.assertIsNotNone(twin_premium_guard.flag_for(make_calc_record(b)))


class TwinPremiumRunSiteTests(TestCase):
    def setUp(self):
        self.ins = make_insurer()
        self.payable = make_partner('Payable Partner')
        self.other = make_partner('Other Partner')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def test_the_run_site_holds_it_with_null_money(self):
        a = make_policy(self.payable, self.ins, policy_no='TW-R',
                        net_premium='12760.00', batch=self.batch)
        make_policy(self.other, self.ins, policy_no='TW-R',
                    net_premium='12446.44', batch=self.batch,
                    issue_date=date(2026, 6, 30))
        record = make_calc_record(a)
        record.applied_rules = {'rate_cell': 'cell-4'}
        record.save(update_fields=['applied_rules'])
        self.assertTrue(calc_runs._hold_twin_premium(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertTrue(record.hold_reason.startswith(
            calc_runs.TWIN_PREMIUM_HOLD_PREFIX))
        self.assertIn('Other Partner', record.hold_reason)
        self.assertIsNone(record.net_payable)
        self.assertIsNone(record.rate_used)
        self.assertEqual(record.applied_rules, {'rate_cell': 'cell-4'})

    def test_no_twin_leaves_the_record_alone(self):
        a = make_policy(self.payable, self.ins, policy_no='TW-S',
                        net_premium='100.00', batch=self.batch)
        record = make_calc_record(a)
        self.assertFalse(calc_runs._hold_twin_premium(record))
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)

    def test_the_summary_carries_the_counter(self):
        d = calc_runs.RunSummary(cycle='2026-07-01').as_dict()
        self.assertEqual(d['twin_premium_held'], 0)
        self.assertEqual(d['twin_premium_held_ids'], [])

    def test_the_run_holds_and_counts_both_copies(self):
        # Through the REAL run (the refuter's coverage gap): a priced grid,
        # two payable partners, one number, two premiums - both copies are
        # each other's twin, both hold, the counter says two.
        from core.tests_engine import seed_d2_cell, seed_full_config
        seed_full_config()
        slab, _ = models.PartnerSlab.objects.get_or_create(
            code='TYPE_1', defaults=dict(label='Slab TYPE_1'))
        for partner in (self.payable, self.other):
            partner.partner_type = models.PartnerType.TYPE_1
            partner.partner_slab = slab
            partner.save(update_fields=['partner_type', 'partner_slab'])
        ins = make_insurer('Acme Health Insurance Company Ltd')
        seed_d2_cell(models.ProductLine.HEALTH, 'TYPE_1', 'S',
                     'Acme Health Insurance Company Ltd', '12')
        self.batch.status = models.IngestionBatchStatus.CONSOLIDATED
        self.batch.save(update_fields=['status'])
        pair = []
        for partner, premium, day in ((self.payable, '12760.00', 2),
                                      (self.other, '12446.44', 1)):
            policy = make_policy(partner, ins, policy_no='TW-RUN',
                                 net_premium=premium, batch=self.batch,
                                 issue_date=date(2026, 6, day))
            policy.plan_type = 'Fresh'
            policy.segment = 'S'
            policy.save(update_fields=['plan_type', 'segment'])
            pair.append(policy)
        summary = calc_runs.run_cycle(JUL)
        records = [models.CommissionRecord.objects.get(policy=p) for p in pair]
        for record in records:
            self.assertEqual(record.status, models.CommissionStatus.HOLD)
            self.assertTrue(record.hold_reason.startswith(
                calc_runs.TWIN_PREMIUM_HOLD_PREFIX))
        self.assertEqual(summary.twin_premium_held, 2)
        self.assertEqual(sorted(summary.twin_premium_held_ids),
                         sorted(r.pk for r in records))
        self.assertEqual(summary.zero_premium_held, 0)

    def test_the_approval_belt_refuses_it(self):
        self.assertIn(twin_premium_guard, approvals.RUN_SITE_GUARDS)
        ops = models.User.objects.create_user(
            'ops-tw', password='x', role=models.Role.OPERATIONS)
        a = make_policy(self.payable, self.ins, policy_no='TW-B',
                        net_premium='12760.00', batch=self.batch)
        make_policy(self.other, self.ins, policy_no='TW-B',
                    net_premium='12446.44', batch=self.batch,
                    issue_date=date(2026, 6, 30))
        record = make_calc_record(a)
        approvals.enqueue(record, actor=ops)
        with self.assertRaises(approvals.ApprovalError) as ctx:
            approvals.decide(record, ops, models.ApprovalDecision.APPROVE)
        self.assertIn('Other Partner', str(ctx.exception))
        record.refresh_from_db()
        self.assertEqual(record.current_step, models.ApprovalStep.OPERATIONS)


class SameNumberNoteAtStagingTests(TestCase):
    """The front-door companion: suggest-only, on the VALID row."""

    def setUp(self):
        seed_insurer()
        seed_partner()                       # 'Bright Referrals'
        seed_partner('Other Partner')

    def _statuses(self, batch):
        return {r.source_row_number: (r.status, r.reason)
                for r in batch.rows.all()}

    def test_the_same_number_under_another_partner_is_noted_not_held(self):
        batch = stage([
            row(policy_no='TW-1', partner='Bright Referrals',
                issue='2026-05-15', net='12760'),
            row(policy_no='TW-1', partner='Other Partner',
                issue='2026-05-17', net='12446.44'),
        ])
        got = self._statuses(batch)
        self.assertEqual(got[2][0], models.IngestionRowStatus.VALID)
        self.assertEqual(got[3][0], models.IngestionRowStatus.VALID)
        # Symmetric: the earlier row learns of the later one in the second
        # pass, so both operators' views say the same thing.
        self.assertIn('row 3', got[2][1])
        self.assertIn('Other Partner', got[2][1])
        note = got[3][1]
        self.assertTrue(note.startswith('NOTE: policy TW-1 also appears'))
        self.assertIn('row 2', note)
        self.assertIn('Bright Referrals', note)
        self.assertIn('AUD-C3-001', note)
        # Both consolidate - the note never blocks.
        ingestion.consolidate_batch(batch)
        self.assertEqual(
            models.Policy.objects.filter(policy_no='TW-1').count(), 2)

    def test_the_same_number_a_year_apart_in_one_cycle_is_noted_too(self):
        # No date window (refuter round 2): the run-site guard has none, so
        # the note must say what the run will do - both copies are in this
        # cycle under two partners, and the run holds the payable copy if
        # the premiums differ. The way out is the confirmation act.
        batch = stage([
            row(policy_no='TW-2', partner='Bright Referrals',
                issue='2025-05-15'),
            row(policy_no='TW-2', partner='Other Partner',
                issue='2026-05-15'),
        ])
        got = self._statuses(batch)
        self.assertEqual(got[3][0], models.IngestionRowStatus.VALID)
        self.assertIn('NOTE:', got[3][1])
        self.assertIn('NOTE:', got[2][1])

    def test_the_same_partner_is_the_duplicate_path_not_a_note(self):
        batch = stage([row(policy_no='TW-3'), row(policy_no='TW-3')])
        statuses = sorted(r.status for r in batch.rows.all())
        self.assertEqual(statuses, [models.IngestionRowStatus.DUPLICATE,
                                    models.IngestionRowStatus.VALID])
        for r in batch.rows.all():
            self.assertNotIn('NOTE:', r.reason)

    def test_an_already_consolidated_policy_under_another_partner_is_noted(self):
        first = stage([row(policy_no='TW-4', partner='Bright Referrals',
                           issue='2026-05-15')])
        ingestion.consolidate_batch(first)
        existing = models.Policy.objects.get(policy_no='TW-4')
        second = stage([row(policy_no='TW-4', partner='Other Partner',
                            issue='2026-05-18')])
        r = second.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.VALID)
        self.assertIn('policy %d' % existing.pk, r.reason)
        self.assertIn('Bright Referrals', r.reason)

    def test_revalidation_reproduces_the_note(self):
        batch = stage([
            row(policy_no='TW-5', partner='Bright Referrals',
                issue='2026-05-15'),
            row(policy_no='TW-5', partner='Other Partner',
                issue='2026-05-16'),
        ])
        before = self._statuses(batch)
        self.assertEqual(ingestion.revalidate_batch(batch)['changed'], 0)
        self.assertEqual(self._statuses(batch), before)
        self.assertIn('NOTE:', before[2][1])
        self.assertIn('NOTE:', before[3][1])

    def test_three_copies_are_a_fixpoint(self):
        # The refuter's probe: with three partners, every row must name the
        # other two at staging, and re-validation must change nothing.
        seed_partner('Third Partner')
        batch = stage([
            row(policy_no='TW-3W', partner='Bright Referrals',
                issue='2026-05-15'),
            row(policy_no='TW-3W', partner='Other Partner',
                issue='2026-05-16'),
            row(policy_no='TW-3W', partner='Third Partner',
                issue='2026-05-17'),
        ])
        got = self._statuses(batch)
        self.assertIn('row 3', got[2][1])
        self.assertIn('row 4', got[2][1])
        self.assertIn('row 2', got[3][1])
        self.assertIn('row 4', got[3][1])
        self.assertIn('row 2', got[4][1])
        self.assertIn('row 3', got[4][1])
        self.assertEqual(ingestion.revalidate_batch(batch)['changed'], 0)
        self.assertEqual(self._statuses(batch), got)

    def test_a_partner_onboarded_after_staging_is_seen_by_its_twin(self):
        # The refuter's second probe: the twin was HELD (unknown partner) at
        # staging; onboarding it and re-validating must note BOTH rows in
        # one pass, and a second pass must change nothing.
        batch = stage([
            row(policy_no='TW-OB', partner='Bright Referrals',
                issue='2026-05-15'),
            row(policy_no='TW-OB', partner='Ghost Partner',
                issue='2026-05-16'),
        ])
        got = self._statuses(batch)
        self.assertEqual(got[2], (models.IngestionRowStatus.VALID, ''))
        self.assertEqual(got[3][0], models.IngestionRowStatus.HELD)
        seed_partner('Ghost Partner')
        first = ingestion.revalidate_batch(batch)
        self.assertEqual(first['transitions'], {'HELD->VALID': 1})
        # `changed` counts ROWS (refuter round 2): row 3 re-classified and
        # noted, row 2 noted - two rows, not three writes.
        self.assertEqual(first['changed'], 2)
        got = self._statuses(batch)
        self.assertIn('NOTE:', got[2][1])
        self.assertIn('NOTE:', got[3][1])
        self.assertEqual(ingestion.revalidate_batch(batch)['changed'], 0)

    def test_a_note_is_cleared_when_the_twin_stops_being_valid(self):
        # The clear path (refuter round 2 found it unpinned): the twin's
        # partner disappears from the master, the twin re-classifies HELD,
        # the survivor's note goes, and the second pass changes nothing.
        batch = stage([
            row(policy_no='TW-CL', partner='Bright Referrals',
                issue='2026-05-15'),
            row(policy_no='TW-CL', partner='Other Partner',
                issue='2026-05-16'),
        ])
        got = self._statuses(batch)
        self.assertIn('NOTE:', got[2][1])
        other = models.Partner.objects.get(name='Other Partner')
        other.name = 'Renamed Away'
        other.save()                       # save(): the resolution key moves
        first = ingestion.revalidate_batch(batch)
        self.assertEqual(first['transitions'], {'VALID->HELD': 1})
        self.assertEqual(first['changed'], 2)
        got = self._statuses(batch)
        self.assertEqual(got[2], (models.IngestionRowStatus.VALID, ''))
        self.assertEqual(got[3][0], models.IngestionRowStatus.HELD)
        self.assertIn('Unresolved partner', got[3][1])
        self.assertEqual(ingestion.revalidate_batch(batch)['changed'], 0)

    def test_a_twin_in_another_cycle_is_HELD_at_the_front_door(self):
        # RECALIBRATED 2026-10-07 (RELIST-GUARD-2) - this was
        # test_a_twin_in_another_cycle_is_neither_noted_nor_held. It pinned
        # that the SAME number under another partner in a LATER cycle loads
        # with no note and no run-site flag, because the twin guard is
        # scoped to one cycle. That scoping is unchanged - and it is why
        # the row must now be HELD here: nothing downstream would stop one
        # policy being priced for one partner in May and another in June.
        may = stage([row(policy_no='TW-XC', partner='Bright Referrals',
                         issue='2026-05-28')])
        ingestion.consolidate_batch(may)
        june = models.IngestionBatch.objects.create(
            cycle_month=date(2026, 6, 1), source=models.PolicySource.UPLOAD,
            source_template=make_template())
        ingestion.ingest_workbook(june, build_xlsx([
            row(policy_no='TW-XC', partner='Other Partner',
                issue='2026-05-30', net='12446.44')]))
        r = june.rows.get()
        self.assertEqual(r.status, models.IngestionRowStatus.HELD)
        self.assertTrue(r.reason.startswith('RELIST-GUARD-2'), r.reason)
        self.assertNotIn('NOTE:', r.reason)
        self.assertEqual(ingestion.consolidate_batch(june), 0)
        # Still one policy of that number, and the twin guard - scoped to
        # its cycle, as before - has nothing to flag on it.
        policies = list(models.Policy.objects.filter(policy_no='TW-XC'))
        self.assertEqual(len(policies), 1)
        for policy in policies:
            self.assertIsNone(
                twin_premium_guard.flag_for(make_calc_record(policy)))
