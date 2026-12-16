"""Master Payout HTTP surface tests (M3 output, spec screen 5). Runs in the
preship gate.

Proves the read-only payout list/detail endpoints: they stay behind the
IsAuthenticated default, scope to a cycle, derive the COMPOSITE display status
(calc HOLD x reconciliation MatchResult x payout-hold), keep counts stable under
a filter, and NEVER fabricate money - a HELD record's money is served as null
with a reason (NO SILENT WRONG PAYOUT). Fixtures are SYNTHETIC; no client data
and no blessed figure is recomputed (engine.py untouched, seam (a)).
"""
from datetime import date
from decimal import Decimal

from rest_framework.test import APITestCase

from core import models, payouts, recon
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy)

JUL = date(2026, 7, 1)
JUN = date(2026, 6, 1)


def make_hold_record(policy, reason='Motor OD/TP basis awaiting sign-off.'):
    return models.CommissionRecord.objects.create(
        policy=policy, status=models.CommissionStatus.HOLD, hold_reason=reason)


def make_item(record, run, match_result, hold_state='', payout_hold=False,
              incoming='5000.00'):
    """A ReconciliationItem carrying the fields the composite status reads."""
    return models.ReconciliationItem.objects.create(
        commission_record=record, run=run, cycle_month=run.cycle_month,
        match_result=match_result, hold_state=hold_state,
        payout_hold=payout_hold, outgoing_basis='net_payable',
        outgoing_commission=record.net_payable,
        incoming_commission=Decimal(incoming))


class PayoutApiTests(APITestCase):
    def setUp(self):
        self.user = models.User.objects.create_user(
            'finance', password='x', role=models.Role.FINANCE)
        self.client.force_authenticate(self.user)
        self.ins = make_insurer()
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.run = models.ReconciliationRun.objects.create(cycle_month=JUL)

    def _policy(self, no, product=None):
        return make_policy(self.partner, self.ins, policy_no=no,
                           net_premium='100000.00', product=product,
                           batch=self.batch)

    # -- auth ------------------------------------------------------------
    def test_list_requires_auth(self):
        self.client.force_authenticate(None)
        resp = self.client.get('/api/payouts/?cycle=2026-07')
        self.assertIn(resp.status_code, (401, 403))

    def test_detail_requires_auth(self):
        rec = make_calc_record(self._policy('POL-1'))
        self.client.force_authenticate(None)
        resp = self.client.get('/api/payouts/%d/' % rec.id)
        self.assertIn(resp.status_code, (401, 403))

    # -- composite display status ---------------------------------------
    def test_calc_hold_record_is_hold_with_null_money_and_reason(self):
        make_hold_record(self._policy('POL-HOLD', product=models.ProductLine.MOTOR))
        resp = self.client.get('/api/payouts/?cycle=2026-07')
        self.assertEqual(resp.status_code, 200)
        row = resp.data['results'][0]
        self.assertEqual(row['display_status'], 'hold')
        # NO SILENT WRONG PAYOUT: money is null, never a fabricated 0.
        self.assertIsNone(row['net_payable'])
        self.assertIsNone(row['rate_used'])
        self.assertTrue(row['hold_reason'])

    def test_matched_record_is_reconciled(self):
        rec = make_calc_record(self._policy('POL-OK'), net_payable='1960.00')
        make_item(rec, self.run, models.MatchResult.MATCHED)
        row = self.client.get('/api/payouts/?cycle=2026-07').data['results'][0]
        self.assertEqual(row['display_status'], 'reconciled')

    def test_mismatch_open_hold_is_mismatch(self):
        rec = make_calc_record(self._policy('POL-MM'))
        make_item(rec, self.run, models.MatchResult.MISMATCH,
                  hold_state=models.HoldState.OPEN, payout_hold=True)
        row = self.client.get('/api/payouts/?cycle=2026-07').data['results'][0]
        self.assertEqual(row['display_status'], 'mismatch')

    def test_not_found_open_hold_is_pending(self):
        # DR-1 (RECON-PENDING): a NOT_FOUND OPEN hold (no insurer MIS row yet) is
        # the softer 'pending' (awaiting-insurer) state, split out of 'hold'.
        rec = make_calc_record(self._policy('POL-NF'))
        make_item(rec, self.run, models.MatchResult.NOT_FOUND,
                  hold_state=models.HoldState.OPEN, payout_hold=True)
        row = self.client.get('/api/payouts/?cycle=2026-07').data['results'][0]
        self.assertEqual(row['display_status'], 'pending')

    def test_calculated_but_unreconciled_is_calculated(self):
        make_calc_record(self._policy('POL-CALC'))
        row = self.client.get('/api/payouts/?cycle=2026-07').data['results'][0]
        self.assertEqual(row['display_status'], 'calculated')

    # -- scope + counts + filter ----------------------------------------
    def test_counts_are_over_full_scope_and_stable_under_filter(self):
        make_item(make_calc_record(self._policy('R1'), net_payable='1000.00'),
                  self.run, models.MatchResult.MATCHED)
        make_item(make_calc_record(self._policy('R2'), net_payable='1000.00'),
                  self.run, models.MatchResult.MATCHED)
        make_item(make_calc_record(self._policy('M1')), self.run,
                  models.MatchResult.MISMATCH,
                  hold_state=models.HoldState.OPEN, payout_hold=True)
        make_hold_record(self._policy('H1'))

        resp = self.client.get('/api/payouts/?cycle=2026-07')
        self.assertEqual(resp.data['counts'],
                         {'all': 4, 'reconciled': 2, 'hold': 1,
                          'mismatch': 1, 'pending': 0, 'calculated': 0})
        # Filtering returns fewer ROWS but the counts still describe the whole.
        filt = self.client.get('/api/payouts/?cycle=2026-07&status=reconciled')
        self.assertEqual(len(filt.data['results']), 2)
        self.assertEqual(filt.data['counts']['all'], 4)

    def test_bad_status_filter_is_400(self):
        resp = self.client.get('/api/payouts/?cycle=2026-07&status=bogus')
        self.assertEqual(resp.status_code, 400)

    def test_rejected_record_is_excluded_from_scope(self):
        rec = make_calc_record(self._policy('POL-REJ'))
        rec.status = models.CommissionStatus.REJECTED
        rec.save(update_fields=['status'])
        resp = self.client.get('/api/payouts/?cycle=2026-07')
        self.assertEqual(resp.data['counts']['all'], 0)

    def test_other_cycle_record_not_listed(self):
        other = models.IngestionBatch.objects.create(
            cycle_month=JUN, source=models.PolicySource.UPLOAD)
        make_calc_record(make_policy(self.partner, self.ins, policy_no='OLD',
                                     net_premium='100000.00', batch=other))
        make_calc_record(self._policy('NEW'))
        resp = self.client.get('/api/payouts/?cycle=2026-07')
        nos = [r['policy_no'] for r in resp.data['results']]
        self.assertEqual(nos, ['NEW'])

    # -- detail (drawer payload) ----------------------------------------
    def test_detail_reconciled_has_chain_reconciliation_and_audit(self):
        rec = make_calc_record(self._policy('POL-D'), net_payable='1960.00',
                               gross_referral='2000.00')
        make_item(rec, self.run, models.MatchResult.MATCHED, incoming='6000.00')
        d = self.client.get('/api/payouts/%d/' % rec.id).data
        self.assertEqual(d['display_status'], 'reconciled')
        self.assertEqual(Decimal(d['gross_referral']), Decimal('2000.00'))
        self.assertEqual(Decimal(d['net_payable']), Decimal('1960.00'))
        self.assertEqual(d['calc_basis'], 'Net premium')
        self.assertEqual(d['reconciliation']['match_result'], 'MATCHED')
        self.assertEqual(Decimal(d['reconciliation']['incoming_commission']),
                         Decimal('6000.00'))
        # A real audit event exists (the engine calc), never fabricated.
        self.assertTrue(any(e['kind'] == 'calc' for e in d['audit']))
        self.assertTrue(any(e['kind'] == 'recon' for e in d['audit']))

    def test_detail_held_record_has_null_money_and_no_reconciliation(self):
        rec = make_hold_record(
            self._policy('POL-HD', product=models.ProductLine.MOTOR))
        d = self.client.get('/api/payouts/%d/' % rec.id).data
        self.assertEqual(d['display_status'], 'hold')
        self.assertIsNone(d['net_payable'])
        self.assertIsNone(d['gross_referral'])
        self.assertIsNone(d['reconciliation'])
        self.assertEqual(d['calc_basis'], 'Unresolved (OD vs TP)')
        self.assertTrue(d['hold_reason'])

    def test_detail_missing_record_is_404(self):
        resp = self.client.get('/api/payouts/999999/')
        self.assertEqual(resp.status_code, 404)

    # -- regression: the composite status must follow the CURRENT (newest-
    # created) reconciliation item, not the highest cycle_month --------------
    def test_display_follows_newest_created_item_not_highest_cycle(self):
        """Backfill / out-of-order reconciliation: a record's CURRENT item is
        the newest-created one (recon.py maintains the at-most-one-OPEN
        invariant by creation order). If a later run reconciles an EARLIER
        cycle_month, that OPEN item - not the older run's now-SUPERSEDED
        higher-cycle item - drives the status. Ordering by cycle_month would
        wrongly show the held record as 'reconciled' with a payable figure (a
        silent wrong payout). Post-DR-1 the NOT_FOUND OPEN item reads as
        'pending' (awaiting insurer) - still not 'reconciled'."""
        rec = make_calc_record(self._policy('POL-BF'), net_payable='5000.00')
        # A created FIRST (id lower): higher cycle_month, later SUPERSEDED.
        a = make_item(rec, self.run, models.MatchResult.NOT_FOUND,
                      hold_state=models.HoldState.SUPERSEDED, payout_hold=True)
        # B created SECOND (id higher): an EARLIER cycle, still OPEN (current).
        older_run = models.ReconciliationRun.objects.create(cycle_month=JUN)
        b = models.ReconciliationItem.objects.create(
            commission_record=rec, run=older_run, cycle_month=JUN,
            match_result=models.MatchResult.NOT_FOUND,
            hold_state=models.HoldState.OPEN, payout_hold=True,
            outgoing_basis='net_payable', outgoing_commission=rec.net_payable)
        self.assertGreater(b.id, a.id)          # B is the newer-created item
        self.assertLess(b.cycle_month, a.cycle_month)  # ... with an earlier cycle

        # display_status must follow B/OPEN (NOT_FOUND -> 'pending'), never
        # 'reconciled' (the SUPERSEDED higher-cycle item must not win).
        self.assertEqual(payouts.display_status(rec), 'pending')
        row = self.client.get('/api/payouts/?cycle=2026-07').data['results'][0]
        self.assertEqual(row['policy_no'], 'POL-BF')
        self.assertEqual(row['display_status'], 'pending')

    def test_released_hold_is_reconciled_and_reports_released_state(self):
        """A reviewer-released item flips hold_state to RELEASED but the sticky
        payout_hold flag stays True. display_status must read the record as
        cleared ('reconciled'), and the detail must report hold_state=RELEASED
        so the drawer keys its (absent) reason banner on the OPEN state, not the
        stale payout_hold flag."""
        rec = make_calc_record(self._policy('POL-REL'))
        item = make_item(rec, self.run, models.MatchResult.MISMATCH,
                         hold_state=models.HoldState.OPEN, payout_hold=True)
        item.hold_reason = 'Reconciliation mismatch: premium differs.'
        item.save(update_fields=['hold_reason'])
        recon.release_hold(item, self.user, note='confirmed with insurer')

        self.assertEqual(payouts.display_status(rec), 'reconciled')
        d = self.client.get('/api/payouts/%d/' % rec.id).data
        self.assertEqual(d['display_status'], 'reconciled')
        self.assertEqual(d['reconciliation']['hold_state'],
                         models.HoldState.RELEASED)
        self.assertTrue(d['reconciliation']['payout_hold'])  # sticky, unchanged


# ---------------------------------------------------------------------------
# S-0 PIN (launch-blockers sprint, slice C): SEND FOR APPROVAL.
# The server route + service already existed; NOTHING called them, so after a
# calculation run every approver queue was empty. These pin the surface: the
# sheet payload must carry the role-aware `can_submit` capability (derived by
# CALLING approvals.can_act - never a redeclared role list), and the submit
# endpoint must stay the enforcement point.
# ---------------------------------------------------------------------------

class PayoutSubmitCapabilityTests(APITestCase):
    """RED on HEAD: `can_submit` is absent from the /api/payouts/ payload."""

    def setUp(self):
        self.ins = make_insurer()
        self.partner = make_partner()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def _as(self, role, username=None):
        user = models.User.objects.create_user(
            username or role.lower(), password='x', role=role)
        self.client.force_authenticate(user)
        return user

    def _record(self, no='POL-SUB'):
        policy = make_policy(self.partner, self.ins, policy_no=no,
                             net_premium='100000.00', batch=self.batch)
        return make_calc_record(policy)

    def test_payload_carries_can_submit_for_the_first_step_owner(self):
        self._as(models.Role.OPERATIONS)
        data = self.client.get('/api/payouts/?cycle=2026-07').data
        self.assertIn('can_submit', data)
        self.assertTrue(data['can_submit'])

    def test_finance_cannot_submit_because_the_first_step_is_operations(self):
        # APPROVAL_CHAIN[0] is the Operations check; STEP_ROLE_POLICY gives it
        # to Operations (and ADMIN universally). Finance owns the LATER steps -
        # the flag must say so rather than assuming "Finance can do anything".
        self._as(models.Role.FINANCE)
        data = self.client.get('/api/payouts/?cycle=2026-07').data
        self.assertIn('can_submit', data)
        self.assertFalse(data['can_submit'])

    def test_admin_can_submit_and_viewer_cannot(self):
        self._as(models.Role.ADMIN)
        self.assertTrue(
            self.client.get('/api/payouts/?cycle=2026-07').data['can_submit'])
        self._as(models.Role.VIEWER)
        self.assertFalse(
            self.client.get('/api/payouts/?cycle=2026-07').data['can_submit'])

    def test_viewer_submit_is_403_and_nothing_is_enqueued(self):
        rec = self._record()
        self._as(models.Role.VIEWER)
        resp = self.client.post(
            '/api/approvals/records/%d/submit/' % rec.id, {}, format='json')
        self.assertEqual(resp.status_code, 403)
        rec.refresh_from_db()
        self.assertEqual(rec.current_step, '')
        self.assertEqual(rec.status, models.CommissionStatus.CALCULATED)

    def test_operations_submit_enqueues_at_the_first_step(self):
        rec = self._record()
        self._as(models.Role.OPERATIONS)
        resp = self.client.post(
            '/api/approvals/records/%d/submit/' % rec.id, {}, format='json')
        self.assertEqual(resp.status_code, 200)
        rec.refresh_from_db()
        self.assertEqual(rec.current_step, models.APPROVAL_CHAIN[0])


class RecoveryDrawerPayloadTests(APITestCase):
    """REC-1: the drawer payload carries what the Record-cancellation act
    needs (policy_id, the payout batch, the user's right to record) and,
    once recorded, the cancellation chip."""

    def setUp(self):
        self.partner = make_partner('Drawer Partner')
        self.ins = make_insurer()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.admin = models.User.objects.create_user(
            username='rec-admin', password='x', role=models.Role.ADMIN)
        self.viewer = models.User.objects.create_user(
            username='rec-viewer', password='x', role=models.Role.VIEWER)
        self.client.force_authenticate(self.admin)

    def _policy(self, no):
        return make_policy(self.partner, self.ins, policy_no=no,
                           net_premium='100000.00', batch=self.batch)

    def test_unpaid_record_carries_ids_no_batch_no_cancellation(self):
        rec = make_calc_record(self._policy('DRW-1'))
        d = self.client.get('/api/payouts/%d/' % rec.id).data
        self.assertEqual(d['policy_id'], rec.policy_id)
        self.assertIsNone(d['payout_batch'])
        self.assertIsNone(d['cancellation'])
        self.assertTrue(d['can_record_cancellation'])

    def test_a_viewer_may_not_record(self):
        rec = make_calc_record(self._policy('DRW-2'))
        self.client.force_authenticate(self.viewer)
        d = self.client.get('/api/payouts/%d/' % rec.id).data
        self.assertFalse(d['can_record_cancellation'])

    def test_a_paid_record_names_its_batch(self):
        rec = make_calc_record(self._policy('DRW-3'),
                               status=models.CommissionStatus.APPROVED)
        rec.payout_batch = models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner,
            status=models.PayoutBatchStatus.GENERATED,
            total_gross_referral=Decimal('1.00'), total_gst=Decimal('0.00'),
            total_tds=Decimal('0.00'), total_net_payable=Decimal('1.00'))
        rec.save(update_fields=['payout_batch'])
        d = self.client.get('/api/payouts/%d/' % rec.id).data
        self.assertEqual(d['payout_batch']['month'], '2026-07-01')
        self.assertEqual(d['payout_batch']['run_no'], 1)
        self.assertEqual(d['payout_batch']['status'], 'GENERATED')
        self.assertTrue(d['payout_batch']['paid'])

    def test_a_recorded_cancellation_rides_the_drawer(self):
        from core import recoveries
        rec = make_calc_record(self._policy('DRW-4'))
        recoveries.record_cancellation(
            rec.policy_id, cancelled_on='2026-07-20',
            source='INSURER_STATEMENT', reference='CANC/778',
            actor=self.admin)
        d = self.client.get('/api/payouts/%d/' % rec.id).data
        c = d['cancellation']
        self.assertEqual(c['cancelled_on'], '2026-07-20')
        self.assertEqual(c['source_label'], 'Insurer statement')
        self.assertEqual(c['reference'], 'CANC/778')
        self.assertEqual(c['recovery']['status'], 'NOTHING_PAID')
        self.assertEqual(c['recovery']['recovery_cycle'], '2026-08-01')
        # The record itself now reads HOLD with the cancellation as reason.
        self.assertEqual(d['display_status'], 'hold')
        self.assertIn('CANCELLED', d['hold_reason'])


class DrawerReleaseAndSendTests(APITestCase):
    """REL-DRAWER-1 (2026-12-16): a record held at reconciliation for
    out>=in showed the hold in the drawer with no way out - Pooja (Admin)
    found no release and no approve. The drawer payload now says which
    reconciliation item THIS user may release, and whether THIS user may
    send the record for approval. Fixtures are SYNTHETIC."""

    def setUp(self):
        self.partner = make_partner('Release Partner')
        self.ins = make_insurer()
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        self.admin = models.User.objects.create_user(
            username='rel-admin', password='x', role=models.Role.ADMIN)
        self.fin = models.User.objects.create_user(
            username='rel-fin', password='x', role=models.Role.FINANCE)
        self.ops = models.User.objects.create_user(
            username='rel-ops', password='x', role=models.Role.OPERATIONS)
        self.viewer = models.User.objects.create_user(
            username='rel-viewer', password='x', role=models.Role.VIEWER)

    def _held(self, no):
        rec = make_calc_record(make_policy(
            self.partner, self.ins, policy_no=no, net_premium='3636.00',
            batch=self.batch), net_payable='1286.77')
        item = make_item(rec, self.run, models.MatchResult.MISMATCH,
                         hold_state=models.HoldState.OPEN, payout_hold=True,
                         incoming='727.20')
        return rec, item

    def _get(self, user, rec):
        self.client.force_authenticate(user)
        return self.client.get('/api/payouts/%d/' % rec.id).data

    def test_an_open_hold_names_the_item_admin_and_finance_may_release(self):
        rec, item = self._held('REL-1')
        self.assertEqual(self._get(self.admin, rec)['recon_release'],
                         {'item_id': item.pk})
        self.assertEqual(self._get(self.fin, rec)['recon_release'],
                         {'item_id': item.pk})

    def test_operations_and_viewer_are_not_offered_the_release(self):
        rec, _item = self._held('REL-2')
        self.assertIsNone(self._get(self.ops, rec)['recon_release'])
        self.assertIsNone(self._get(self.viewer, rec)['recon_release'])

    def test_a_released_or_unreconciled_record_offers_no_release(self):
        rec, item = self._held('REL-3')
        recon.release_hold(item, self.admin, 'margin accepted')
        self.assertIsNone(self._get(self.admin, rec)['recon_release'])
        plain = make_calc_record(make_policy(
            self.partner, self.ins, policy_no='REL-4',
            net_premium='1000.00', batch=self.batch))
        self.assertIsNone(self._get(self.admin, plain)['recon_release'])

    def test_the_release_then_send_flow_works_from_the_drawer_payload(self):
        rec, _item = self._held('REL-5')
        d = self._get(self.admin, rec)
        self.assertTrue(d['can_send_for_approval'])
        resp = self.client.post(
            '/api/recon/items/%d/release/' % d['recon_release']['item_id'],
            {'note': 'margin accepted'}, format='json')
        self.assertEqual(resp.status_code, 200)
        d = self._get(self.admin, rec)
        self.assertEqual(d['display_status'], 'reconciled')
        self.assertIsNone(d['recon_release'])
        resp = self.client.post('/api/approvals/records/%d/submit/' % rec.id)
        self.assertEqual(resp.status_code, 200)
        self.assertFalse(self._get(self.admin, rec)['can_send_for_approval'])

    def test_send_for_approval_follows_the_first_step_role(self):
        rec, _item = self._held('REL-6')
        self.assertTrue(self._get(self.ops, rec)['can_send_for_approval'])
        self.assertFalse(self._get(self.fin, rec)['can_send_for_approval'])
        self.assertFalse(self._get(self.viewer, rec)['can_send_for_approval'])
        held = make_hold_record(make_policy(
            self.partner, self.ins, policy_no='REL-7',
            net_premium='1000.00', batch=self.batch))
        self.assertFalse(self._get(self.admin, held)['can_send_for_approval'])
