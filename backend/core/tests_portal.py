"""PARTNER-PORTAL-1 (s110): the partner portal's fence, data scoping and
the adjustment-request flow. Runs in the preship gate.

THE FENCE IS THE POINT. A partner login must see its own data and nothing
else, so the first test class does not sample - it WALKS EVERY REGISTERED
API ROUTE as a partner account and proves the project-default refusal
(core.permissions.InternalSurface). A new internal view added tomorrow is
covered the day it lands, because opting out would take an explicit
permission override, not a forgotten gate.

Fixtures are SYNTHETIC; nothing here imports engine.py (seam (a)); nothing
is sent (seam (b))."""
import re
from datetime import date
from decimal import Decimal

from django.test import TestCase
from rest_framework.test import APITestCase

from core import documents, models, permissions, portal, users
from core import urls as core_urls
from core.tests_recon import make_insurer, make_partner, make_policy

JUL = date(2026, 7, 1)
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'

# Route prefixes a PORTAL account may reach: its own surface + the auth
# endpoints the SPA boots on + the liveness probe. Everything else must 403.
PORTAL_ALLOWED_PREFIXES = ('portal/', 'auth/', 'health/')


def _partner_user(name, partner, role=models.Role.PARTNER):
    user = models.User.objects.create_user(
        name, password='x', role=role)
    if partner is not None:
        user.partner = partner
        user.save(update_fields=['partner'])
    return user


def _built_batch(partner, net='500.00'):
    return models.PayoutBatch.objects.create(
        month=JUL, partner=partner, run_no=1,
        status=models.PayoutBatchStatus.GENERATED,
        total_gross_referral=Decimal('500.00'), total_gst=Decimal('90.00'),
        total_tds=Decimal('10.00'), total_net_payable=Decimal(net))


class PortalBase(APITestCase):
    def setUp(self):
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.partner_a = make_partner('Portal Partner A', gst=True)
        self.partner_b = make_partner('Portal Partner B')
        make_policy(self.partner_a, self.ins, policy_no='A-1',
                    net_premium='10000.00', batch=self.batch)
        make_policy(self.partner_a, self.ins, policy_no='A-2',
                    net_premium='5000.00', batch=self.batch,
                    product=models.ProductLine.MOTOR)
        make_policy(self.partner_b, self.ins, policy_no='B-1',
                    net_premium='7000.00', batch=self.batch)
        self.pa = _partner_user('portal.a', self.partner_a)
        self.ops = models.User.objects.create_user(
            'ops.user', password='x', role=models.Role.OPERATIONS)


class PortalRouteSweepTests(PortalBase):
    """EVERY registered API route refuses a portal account except the
    portal + auth + health surfaces - the one test that keeps tomorrow's
    endpoints inside the fence."""

    def _swept_paths(self):
        paths = []
        for pattern in core_urls.urlpatterns:
            raw = str(pattern.pattern)
            raw = re.sub(r'<int:[^>]+>', '1', raw)
            raw = re.sub(r'<slug:[^>]+>', 'mis', raw)
            raw = re.sub(r'<str:[^>]+>', 'x', raw)
            if '<' in raw:
                continue
            paths.append(raw)
        return paths

    def _sweep(self, user):
        self.client.force_authenticate(user)
        allowed, refused = [], []
        for raw in self._swept_paths():
            resp = self.client.get('/api/' + raw)
            (refused if resp.status_code == 403 else allowed).append(
                (raw, resp.status_code))
        return allowed, refused

    def test_a_partner_login_reaches_only_its_own_surface(self):
        allowed, refused = self._sweep(self.pa)
        self.assertGreater(len(refused), 40)   # the sweep is not vacuous
        leaks = [(p, code) for p, code in allowed
                 if not p.startswith(PORTAL_ALLOWED_PREFIXES)]
        self.assertEqual(leaks, [])

    def test_the_belt_a_partner_linked_staff_role_is_refused_too(self):
        # A mis-set role must not hand a linked outside login the internal
        # workspace: the InternalSurface default keys on the LINK as well.
        linked_ops = _partner_user('linked.ops', self.partner_a,
                                   role=models.Role.OPERATIONS)
        allowed, refused = self._sweep(linked_ops)
        leaks = [(p, code) for p, code in allowed
                 if not p.startswith(PORTAL_ALLOWED_PREFIXES)]
        self.assertEqual(leaks, [])
        self.assertGreater(len(refused), 40)

    def test_control_a_staff_login_still_reaches_the_workspace(self):
        self.client.force_authenticate(self.ops)
        self.assertEqual(
            self.client.get('/api/payouts/?cycle=2026-07').status_code, 200)

    def test_staff_and_unlinked_partners_are_refused_on_the_portal(self):
        self.client.force_authenticate(self.ops)
        self.assertEqual(
            self.client.get('/api/portal/summary/').status_code, 403)
        unlinked = _partner_user('portal.unlinked', None)
        self.client.force_authenticate(unlinked)
        self.assertEqual(
            self.client.get('/api/portal/summary/').status_code, 403)


class PortalScopingTests(PortalBase):
    def test_summary_is_the_partners_own_book_and_nothing_of_bs(self):
        self.client.force_authenticate(self.pa)
        data = self.client.get('/api/portal/summary/').data
        self.assertEqual(data['partner']['name'], 'Portal Partner A')
        self.assertEqual(data['policies_total'], 2)
        self.assertEqual(len(data['cycles']), 1)
        c = data['cycles'][0]
        self.assertEqual(c['policies'], 2)
        self.assertEqual(c['net_premium_total'], '15000.00')
        self.assertEqual(c['by_product'], {'Health': 1, 'Motor': 1})
        # No payout batch yet: no figures a partner could mistake for a
        # promise - the statement block is absent, not zero.
        self.assertIsNone(c['statement'])

    def test_statement_appears_only_once_a_batch_is_built(self):
        batch = _built_batch(self.partner_a)
        documents.store(models.DocumentKind.PARTNER_MIS, 'mis.xlsx', XLSX,
                        b'frozen-mis-bytes', payout_batch=batch,
                        partner=self.partner_a)
        self.client.force_authenticate(self.pa)
        c = self.client.get('/api/portal/summary/').data['cycles'][0]
        st = c['statement']
        self.assertEqual(st['net_payable'], '500.00')
        self.assertEqual(st['paid_status'], 'PENDING')
        self.assertEqual(st['documents'],
                         {'mis': True, 'invoice': False, 'signed': False})
        # The download serves the FROZEN bytes, never a re-derivation.
        resp = self.client.get('/api/portal/document/?cycle=2026-07&doc=mis')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.content, b'frozen-mis-bytes')
        # A document that is not there yet is a LOUD 404, not a blank file.
        self.assertEqual(self.client.get(
            '/api/portal/document/?cycle=2026-07&doc=invoice').status_code,
            404)

    def test_another_partners_cycle_is_unreachable(self):
        # Only B has a built batch: A's download stays 404 - the lookup is
        # keyed on the LOGIN's own partner, there is no id to tamper with.
        _built_batch(self.partner_b)
        self.client.force_authenticate(self.pa)
        self.assertEqual(self.client.get(
            '/api/portal/document/?cycle=2026-07&doc=mis').status_code, 404)

    def test_released_adjustments_show_and_drafts_stay_internal(self):
        for status_, reason in (
                (models.AdjustmentStatus.RELEASED, 'reward agreed by mail'),
                (models.AdjustmentStatus.DRAFT, 'internal draft')):
            models.AdjustmentEntry.objects.create(
                cycle_month=JUL, partner=self.partner_a,
                kind=models.AdjustmentKind.REWARD,
                gross_amount=Decimal('100.00'), gst_registered=True,
                gst_pct=Decimal('18'), gst_amount=Decimal('18.00'),
                final_referral=Decimal('118.00'),
                tds_basis=models.TdsBasis.ORGANISATION,
                tds_pct=Decimal('2'), tds_amount=Decimal('2.00'),
                net_payable=Decimal('116.00'), reason=reason,
                status=status_)
        self.client.force_authenticate(self.pa)
        rows = self.client.get('/api/portal/adjustments/').data['adjustments']
        self.assertEqual([r['reason'] for r in rows],
                         ['reward agreed by mail'])
        self.assertEqual(rows[0]['net'], '116.00')


class PortalTicketTests(PortalBase):
    def _raise(self):
        self.client.force_authenticate(self.pa)
        return self.client.post('/api/portal/tickets/', {
            'subject': 'Missing reward for July',
            'body': 'We were promised a reward on the July motor book - '
                    'it is not on the statement.',
            'linked_policy_no': 'A-2',
        }, format='json')

    def test_a_partner_raises_a_request_and_it_is_audited(self):
        resp = self._raise()
        self.assertEqual(resp.status_code, 201)
        self.assertEqual(resp.data['status'], 'OPEN')
        self.assertTrue(models.AuditLog.objects.filter(
            action=portal.TICKET_RAISED,
            entity_id=str(resp.data['id'])).exists())
        mine = self.client.get('/api/portal/adjustments/').data['tickets']
        self.assertEqual([t['subject'] for t in mine],
                         ['Missing reward for July'])

    def test_a_thin_request_is_refused_with_words(self):
        self.client.force_authenticate(self.pa)
        resp = self.client.post('/api/portal/tickets/',
                                {'subject': 'x', 'body': 'short'},
                                format='json')
        self.assertEqual(resp.status_code, 400)

    def test_ops_answers_it_and_the_partner_reads_the_answer(self):
        ticket_id = self._raise().data['id']
        # The queue is internal: the partner cannot reach it.
        self.assertEqual(self.client.get(
            '/api/adjustments/tickets/').status_code, 403)
        self.client.force_authenticate(self.ops)
        queue = self.client.get('/api/adjustments/tickets/').data
        self.assertTrue(queue['can_resolve'])
        self.assertEqual([t['id'] for t in queue['rows']], [ticket_id])
        # No answer text -> refused; the partner never gets a bare no.
        self.assertEqual(self.client.post(
            '/api/adjustments/tickets/%d/resolve/' % ticket_id,
            {'action': 'decline', 'note': ''}, format='json').status_code,
            400)
        resp = self.client.post(
            '/api/adjustments/tickets/%d/resolve/' % ticket_id,
            {'action': 'resolve',
             'note': 'Reward raised as adjustment; prints on your next '
                     'payout.'}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.data['status'], 'RESOLVED')
        self.assertTrue(models.AuditLog.objects.filter(
            action=portal.TICKET_RESOLVED,
            entity_id=str(ticket_id)).exists())
        # Answered means answered: a second answer is refused.
        self.assertEqual(self.client.post(
            '/api/adjustments/tickets/%d/resolve/' % ticket_id,
            {'action': 'decline', 'note': 'no'}, format='json').status_code,
            400)
        # The partner reads the answer verbatim.
        self.client.force_authenticate(self.pa)
        mine = self.client.get('/api/portal/adjustments/').data['tickets']
        self.assertIn('prints on your next payout',
                      mine[0]['resolution_note'])

    def test_a_viewer_cannot_answer(self):
        ticket_id = self._raise().data['id']
        viewer = models.User.objects.create_user(
            'viewer', password='x', role=models.Role.VIEWER)
        self.client.force_authenticate(viewer)
        queue = self.client.get('/api/adjustments/tickets/').data
        self.assertFalse(queue['can_resolve'])
        self.assertEqual(self.client.post(
            '/api/adjustments/tickets/%d/resolve/' % ticket_id,
            {'action': 'resolve', 'note': 'done'}, format='json').status_code,
            403)


class UserLinkGuardTests(TestCase):
    def setUp(self):
        self.partner = make_partner('Linked Partner')
        self.admin = models.User.objects.create_user(
            'admin2', password='x', role=models.Role.ADMIN)

    def test_only_a_partner_role_may_carry_a_link(self):
        staff = models.User.objects.create_user(
            'staff', password='x', role=models.Role.OPERATIONS)
        with self.assertRaises(ValueError):
            users.set_partner_link(staff, self.partner.pk, self.admin)
        plogin = models.User.objects.create_user(
            'plogin', password='x', role=models.Role.PARTNER)
        users.set_partner_link(plogin, self.partner.pk, self.admin)
        self.assertEqual(plogin.partner_id, self.partner.pk)
        self.assertTrue(models.AuditLog.objects.filter(
            action='user_partner_linked', entity_id=str(plogin.pk)).exists())

    def test_a_linked_login_cannot_take_a_staff_role(self):
        plogin = models.User.objects.create_user(
            'plogin2', password='x', role=models.Role.PARTNER)
        users.set_partner_link(plogin, self.partner.pk, self.admin)
        with self.assertRaises(ValueError):
            users.set_role(plogin, models.Role.OPERATIONS, self.admin)
        users.set_partner_link(plogin, None, self.admin)
        self.assertTrue(models.AuditLog.objects.filter(
            action='user_partner_unlinked',
            entity_id=str(plogin.pk)).exists())
        users.set_role(plogin, models.Role.VIEWER, self.admin)

    def test_the_matrix_states_the_fence(self):
        matrix = users.permission_matrix()
        roles = [r['value'] for r in matrix['roles']]
        self.assertIn(models.Role.PARTNER, roles)
        caps = {c['key']: c for g in matrix['groups']
                for c in g['capabilities']}
        self.assertTrue(caps['portal_access']['allow'][models.Role.PARTNER])
        self.assertFalse(caps['portal_access']['allow'][models.Role.ADMIN])
        # Every OTHER capability is closed to the partner role.
        for key, cap in caps.items():
            if key in ('portal_access',):
                continue
            self.assertFalse(cap['allow'][models.Role.PARTNER], key)
        self.assertTrue(permissions.is_portal_account(
            models.User(role=models.Role.PARTNER)))
