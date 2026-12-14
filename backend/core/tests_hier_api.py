"""HIER-1 over HTTP: the three surfaces and the fence between them. Runs in
the preship gate.

Staff reach any partner's team; a partner login reaches ITS OWN team and
cannot name another; a member login reaches its own lines and the lines
below it, and nothing else on the platform. Fixtures are SYNTHETIC.
"""
import io
import re
from datetime import date
from decimal import Decimal

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase

from core import (hier_reports, hier_rules, hier_split, hier_team, models,
                  users)
from core import urls as core_urls
from core.tests_recon import (make_calc_record, make_insurer, make_partner,
                              make_policy)

JAN1 = date(2026, 1, 1)
JUL = date(2026, 7, 1)
XLSX = 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
D = Decimal


def _user(name, role, partner=None, member=None):
    u = models.User.objects.create_user(name, password='x', role=role)
    u.partner = partner
    u.member = member
    u.save()
    return u


def _sheet(rows):
    import openpyxl
    book = openpyxl.Workbook()
    for row in rows:
        book.active.append(row)
    out = io.BytesIO()
    book.save(out)
    return SimpleUploadedFile('team.xlsx', out.getvalue(), content_type=XLSX)


class ApiBase(APITestCase):
    def setUp(self):
        self.partner = make_partner('Split Partner')
        self.other = make_partner('Other Partner')
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.admin = _user('admin.one', models.Role.ADMIN)
        self.admin2 = _user('admin.two', models.Role.ADMIN)
        self.ops = _user('ops.one', models.Role.OPERATIONS)
        self.viewer = _user('viewer.one', models.Role.VIEWER)
        self.p_user = _user('partner.login', models.Role.PARTNER,
                            self.partner)
        self.o_user = _user('other.login', models.Role.PARTNER, self.other)
        for p in (self.partner, self.other):
            hier_team.set_model(p, models.SplitModel.GENERIC, self.admin)
        self.m1 = hier_team.add_member(self.partner, self.ops, 'M1', 'One',
                                       '', 1, JAN1)
        self.m2 = hier_team.add_member(self.partner, self.ops, 'M2', 'Two',
                                       'M1', 2, JAN1)
        self.m9 = hier_team.add_member(self.partner, self.ops, 'M9', 'Nine',
                                       'M1', 2, JAN1)
        self.x1 = hier_team.add_member(self.other, self.ops, 'X1', 'Ex', '',
                                       1, JAN1)
        self.base = '/api/hierarchy/%d/' % self.partner.pk

    def as_(self, user):
        self.client.force_authenticate(user)

    def approved_rule(self, partner=None):
        rule = hier_rules.create_draft(
            partner or self.partner, self.ops, JAN1,
            [{'level': 0, 'share_pct': '30'}, {'level': 1, 'share_pct': '20'},
             {'level': 2, 'share_pct': '50'}],
            models.SplitUnfilledTo.PARTNER)
        hier_rules.submit(rule.pk, self.ops)
        return hier_rules.decide(rule.pk, self.admin, True)

    def sold(self, policy_no, seller, gross='1000.00', partner=None):
        policy = make_policy(partner or self.partner, self.ins,
                             policy_no=policy_no, issue_date=date(2026, 7, 5),
                             batch=self.batch)
        policy.product_attributes = {'seller_code': seller}
        policy.save()
        return make_calc_record(policy, net_payable=gross,
                                gross_referral=gross)


class StaffApiTests(ApiBase):
    def test_the_whole_flow_from_model_to_split_to_download(self):
        self.as_(self.admin)
        fresh = make_partner('Fresh Partner')
        url = '/api/hierarchy/%d/' % fresh.pk
        r = self.client.post(url + 'model/', {'split_model': 'GENERIC'},
                             format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['setup']['default_partner_share_pct'],
                         '30.0000')
        self.assertEqual(r.data['starting_lines'],
                         [{'level': 0, 'share_pct': '30.0000'}])
        self.as_(self.ops)
        r = self.client.post(url + 'team/', {
            'code': 'A1', 'name': 'Asha', 'parent_code': '', 'level': 1,
            'effective_from': '2026-01-01'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post(url + 'rules/', {
            'effective_from': '2026-01-01', 'unfilled_to': 'PARTNER',
            'lines': [{'level': 0, 'share_pct': '30'},
                      {'level': 1, 'share_pct': '70'}]}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        rule_id = r.data['id']
        r = self.client.post('/api/hierarchy/rules/%d/' % rule_id,
                             {'action': 'submit'}, format='json')
        self.assertEqual(r.data['status'], 'SUBMITTED')
        # Operations cannot approve; the Admin can
        r = self.client.post('/api/hierarchy/rules/%d/decide/' % rule_id,
                             {'approve': True}, format='json')
        self.assertEqual(r.status_code, 403)
        self.as_(self.admin)
        r = self.client.post('/api/hierarchy/rules/%d/decide/' % rule_id,
                             {'approve': True}, format='json')
        self.assertEqual(r.data['status'], 'APPROVED')
        self.sold('F-1', 'a1', partner=fresh)
        self.as_(self.ops)
        r = self.client.post(url + 'splits/run/', {'cycle': '2026-07'},
                             format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(r.data['counts']['estimated'], 1)
        r = self.client.get(url + 'splits/?cycle=2026-07')
        self.assertEqual(r.data['summary']['to_team'], '700.00')
        self.assertEqual(r.data['rows'][0]['seller']['code'], 'A1')
        self.assertEqual(r.data['statement']['members'][0]['total'],
                         '700.00')
        for slug in ('splits', 'statement', 'team', 'changes'):
            r = self.client.get(url + 'export/%s/?cycle=2026-07' % slug)
            self.assertEqual(r.status_code, 200, slug)
            self.assertEqual(r['Content-Type'], XLSX)
            self.assertTrue(r.content.startswith(b'PK'), slug)
        self.assertEqual(
            self.client.get(url + 'export/nope/').status_code, 404)

    def test_the_index_lists_partners_and_the_approval_queue(self):
        rule = hier_rules.create_draft(
            self.partner, self.ops, JAN1, [{'level': 0, 'share_pct': '100'}],
            models.SplitUnfilledTo.PARTNER)
        hier_rules.submit(rule.pk, self.ops)
        self.as_(self.viewer)
        r = self.client.get('/api/hierarchy/')
        self.assertEqual(r.status_code, 200)
        row = [p for p in r.data['partners']
               if p['partner_id'] == self.partner.pk][0]
        self.assertEqual((row['members'], row['rules_waiting']), (3, 1))
        self.assertEqual(r.data['waiting'][0]['partner'], 'Split Partner')
        self.assertFalse(r.data['flags']['can_edit'])

    def test_a_viewer_reads_and_changes_nothing(self):
        self.as_(self.viewer)
        self.assertEqual(self.client.get(self.base).status_code, 200)
        self.assertEqual(self.client.get(self.base + 'team/').status_code,
                         200)
        writes = [
            (self.base + 'model/', {'split_model': 'XLNC'}),
            (self.base + 'team/', {'code': 'V', 'name': 'V', 'level': 1,
                                   'effective_from': '2026-01-01'}),
            (self.base + 'team/%d/' % self.m2.pk,
             {'action': 'deactivate', 'effective_from': '2026-07-01'}),
            (self.base + 'rules/', {
                'effective_from': '2026-01-01', 'unfilled_to': 'PARTNER',
                'lines': [{'level': 0, 'share_pct': '100'}]}),
            (self.base + 'splits/run/', {'cycle': '2026-07'}),
            (self.base + 'logins/', {}),
        ]
        for url, body in writes:
            r = self.client.post(url, body, format='json')
            self.assertEqual(r.status_code, 403, url)
        r = self.client.post(self.base + 'team/upload/', {
            'file': _sheet([['Code', 'Name', 'Parent Code'], ['V', 'V', '']]),
            'effective_from': '2026-01-01', 'apply': '1'}, format='multipart')
        self.assertEqual(r.status_code, 403)
        self.assertEqual(models.HierarchyMember.objects.count(), 4)

    def test_bad_input_is_a_400_in_words_never_a_500(self):
        self.as_(self.ops)
        cases = [
            (self.base + 'team/', {'code': 'A', 'name': 'A', 'level': 'two',
                                   'effective_from': '2026-01-01'}),
            (self.base + 'team/', {'code': 'A', 'name': 'A', 'level': 1,
                                   'effective_from': 'soon'}),
            (self.base + 'team/%d/' % self.m2.pk, {'action': 'fly'}),
            (self.base + 'rules/', {'effective_from': '2026-01-01',
                                    'unfilled_to': 'PARTNER',
                                    'lines': 'thirty'}),
            (self.base + 'rules/', {'effective_from': '2026-01-01',
                                    'unfilled_to': 'PARTNER',
                                    'insurer_id': 'x',
                                    'lines': [{'level': 0,
                                               'share_pct': '100'}]}),
            (self.base + 'splits/run/', {'cycle': 'July'}),
            (self.base + 'splits/run/', {'cycle': '2026-07',
                                         'reread_team': 'yes'}),
        ]
        for url, body in cases:
            r = self.client.post(url, body, format='json')
            self.assertEqual(r.status_code, 400, (url, body, r.data))
            self.assertTrue(r.data['detail'])
        self.assertEqual(self.client.get(
            self.base + 'splits/?cycle=x').status_code, 400)
        self.assertEqual(self.client.get(
            self.base + 'splits/?cycle=2026-07&status=NOPE').status_code, 400)
        self.assertEqual(self.client.get(
            '/api/hierarchy/999999/').status_code, 404)
        self.assertEqual(self.client.post(
            '/api/hierarchy/rules/999999/', {'action': 'submit'},
            format='json').status_code, 404)

    def test_an_upload_is_checked_then_saved(self):
        self.as_(self.ops)
        rows = [['Code', 'Name', 'Parent Code', 'Level'],
                ['M3', 'Three', 'M2', None], ['M1', 'One', None, 1]]
        r = self.client.post(self.base + 'team/upload/', {
            'file': _sheet(rows), 'effective_from': '2026-06-01'},
            format='multipart')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertFalse(r.data['applied'])
        self.assertEqual(r.data['counts']['NEW'], 1)
        self.assertEqual(models.HierarchyMember.objects.count(), 4)
        r = self.client.post(self.base + 'team/upload/', {
            'file': _sheet(rows), 'effective_from': '2026-06-01',
            'apply': '1'}, format='multipart')
        self.assertTrue(r.data['applied'])
        self.assertEqual(models.HierarchyMember.objects.count(), 5)
        bad = [['Code', 'Name', 'Parent Code'], ['Q1', 'Q', 'GHOST']]
        r = self.client.post(self.base + 'team/upload/', {
            'file': _sheet(bad), 'effective_from': '2026-06-01',
            'apply': '1'}, format='multipart')
        self.assertEqual(r.status_code, 400)
        r = self.client.post(self.base + 'team/upload/', {
            'file': _sheet(bad), 'effective_from': '2026-06-01'},
            format='multipart')
        self.assertFalse(r.data['ok'])
        self.assertIn('GHOST', r.data['rows'][0]['errors'][0])
        self.assertNotIn('key', r.data['rows'][0])
        r = self.client.get('/api/hierarchy/team-template/')
        self.assertTrue(r.content.startswith(b'PK'))

    def test_a_member_of_another_partner_is_not_found_under_this_one(self):
        self.as_(self.ops)
        r = self.client.post(self.base + 'team/%d/' % self.x1.pk,
                             {'action': 'deactivate',
                              'effective_from': '2026-07-01'}, format='json')
        self.assertEqual(r.status_code, 404)

    def test_the_history_reads_back_every_change(self):
        self.approved_rule()
        self.as_(self.viewer)
        r = self.client.get(self.base + 'history/')
        labels = [h['action_label'] for h in r.data['rows']]
        self.assertIn('Rule approved', labels)
        self.assertIn('Member added', labels)
        self.assertIn('Split model set', labels)
        # nothing of the other partner's
        other = self.client.get(
            '/api/hierarchy/%d/history/' % self.other.pk).data['rows']
        self.assertEqual([h['action_label'] for h in other
                          if h['action_label'].startswith('Rule')], [])
        self.assertEqual(len([h for h in other
                              if h['action_label'] == 'Member added']), 1)


class PortalApiTests(ApiBase):
    def test_the_partners_own_login_sets_up_its_own_team(self):
        self.as_(self.p_user)
        r = self.client.get('/api/portal/team/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['partner']['name'], 'Split Partner')
        self.assertEqual(r.data['team_count'], 3)
        self.assertEqual(r.data['flags'], {
            'can_manage': True, 'can_admin': False, 'can_approve': False,
            'can_run': False})
        r = self.client.post('/api/portal/team/members/', {
            'code': 'P4', 'name': 'Four', 'parent_code': 'M2', 'level': 3,
            'effective_from': '2026-01-01'}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post('/api/portal/team/rules/', {
            'effective_from': '2026-01-01', 'unfilled_to': 'SELLER',
            'lines': [{'level': 0, 'share_pct': '30'},
                      {'level': 1, 'share_pct': '70'}]}, format='json')
        self.assertEqual(r.status_code, 201, r.data)
        r = self.client.post('/api/portal/team/rules/%d/' % r.data['id'],
                             {'action': 'submit'}, format='json')
        self.assertEqual(r.data['status'], 'SUBMITTED')
        self.assertEqual(r.data['submitted_by'], 'partner.login')

    def test_a_partner_login_cannot_reach_another_partners_team(self):
        other_rule = self.approved_rule(self.other)
        self.as_(self.p_user)
        r = self.client.post('/api/portal/team/members/%d/' % self.x1.pk,
                             {'action': 'edit', 'name': 'Mine now'},
                             format='json')
        self.assertEqual(r.status_code, 404)
        r = self.client.post('/api/portal/team/rules/%d/' % other_rule.pk,
                             {'action': 'copy'}, format='json')
        self.assertEqual(r.status_code, 404)
        codes = [m['code'] for m in
                 self.client.get('/api/portal/team/members/').data['rows']]
        self.assertEqual(sorted(codes), ['M1', 'M2', 'M9'])
        # the staff routes, which DO take a partner id, refuse it outright
        for url in ('/api/hierarchy/', self.base,
                    '/api/hierarchy/%d/team/' % self.other.pk):
            self.assertEqual(self.client.get(url).status_code, 403, url)

    def test_a_partner_login_cannot_approve_run_or_make_logins(self):
        self.approved_rule()
        self.sold('P-1', 'M2')
        self.as_(self.p_user)
        for url, body in (
                ('/api/hierarchy/%d/splits/run/' % self.partner.pk,
                 {'cycle': '2026-07'}),
                ('/api/hierarchy/%d/logins/' % self.partner.pk, {}),
                ('/api/hierarchy/%d/model/' % self.partner.pk,
                 {'split_model': 'XLNC'})):
            self.assertEqual(self.client.post(url, body, format='json')
                             .status_code, 403, url)

    def test_the_partner_sees_its_own_split_and_downloads_it(self):
        self.approved_rule()
        self.sold('P-1', 'M2')
        self.sold('O-1', 'X1', partner=self.other)
        self.approved_rule(self.other)
        for p in (self.partner, self.other):
            hier_split.run(p, JUL, self.ops)
        self.as_(self.p_user)
        r = self.client.get('/api/portal/team/splits/?cycle=2026-07')
        self.assertEqual([row['policy_no'] for row in r.data['rows']],
                         ['P-1'])
        self.assertFalse(r.data['can_run'])
        r = self.client.get('/api/portal/team/export/splits/?cycle=2026-07')
        self.assertTrue(r.content.startswith(b'PK'))
        self.assertTrue(self.client.get('/api/portal/team/template/')
                        .content.startswith(b'PK'))

    def test_a_partner_with_no_model_is_told_so(self):
        plain = make_partner('Plain Partner')
        login = _user('plain.login', models.Role.PARTNER, plain)
        self.as_(login)
        r = self.client.get('/api/portal/team/')
        self.assertIsNone(r.data['setup'])
        r = self.client.post('/api/portal/team/rules/', {
            'effective_from': '2026-01-01', 'unfilled_to': 'PARTNER',
            'lines': [{'level': 0, 'share_pct': '100'}]}, format='json')
        self.assertEqual(r.status_code, 400)
        self.assertIn('no split model', r.data['detail'])


class MemberApiTests(ApiBase):
    def setUp(self):
        super().setUp()
        self.approved_rule()
        self.sold('P-2', 'M2')          # M1 > M2
        self.sold('P-9', 'M9')          # M1 > M9
        hier_split.run(self.partner, JUL, self.ops)
        self.u1 = _user('m1.login', models.Role.MEMBER, self.partner, self.m1)
        self.u2 = _user('m2.login', models.Role.MEMBER, self.partner, self.m2)

    def test_a_member_sees_who_they_are_and_who_is_under_them(self):
        self.as_(self.u1)
        r = self.client.get('/api/member/')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['member']['code'], 'M1')
        self.assertEqual(r.data['member']['reports_to'], 'Split Partner')
        self.assertEqual([t['code'] for t in r.data['team']], ['M2', 'M9'])
        self.assertEqual(r.data['own_totals']['estimated'], '400.00')
        self.assertEqual(r.data['team_totals']['estimated'], '1000.00')
        self.as_(self.u2)
        r = self.client.get('/api/member/')
        self.assertEqual(r.data['member']['reports_to'], 'One')
        self.assertEqual(r.data['team'], [])

    def test_a_member_reads_their_own_lines_and_never_a_siblings(self):
        self.as_(self.u2)
        own = self.client.get('/api/member/statement/?cycle=2026-07').data
        self.assertEqual([(r['policy_no'], r['amount']) for r in own['rows']],
                         [('P-2', '500.00')])
        team = self.client.get('/api/member/statement/?scope=team').data
        self.assertEqual(team['rows'], [])
        self.assertEqual(self.client.get(
            '/api/member/statement/?scope=all').status_code, 400)
        self.assertEqual(self.client.get(
            '/api/member/statement/?cycle=x').status_code, 400)
        r = self.client.get('/api/member/statement/export/?scope=own')
        self.assertTrue(r.content.startswith(b'PK'))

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

    def test_a_member_login_reaches_only_the_member_surface(self):
        self.as_(self.u2)
        allowed, refused = [], []
        for raw in self._swept_paths():
            code = self.client.get('/api/' + raw).status_code
            (refused if code == 403 else allowed).append((raw, code))
        self.assertGreater(len(refused), 60)
        leaks = [p for p in allowed
                 if not p[0].startswith(('member/', 'auth/', 'health/'))]
        self.assertEqual(leaks, [])
        self.assertTrue(any(p[0].startswith('portal/') for p in refused))
        self.assertTrue(any(p[0].startswith('hierarchy/') for p in refused))

    def test_a_partner_or_staff_login_is_refused_on_the_member_surface(self):
        for login in (self.p_user, self.ops, self.admin):
            self.as_(login)
            for url in ('/api/member/', '/api/member/statement/',
                        '/api/member/statement/export/'):
                self.assertEqual(self.client.get(url).status_code, 403,
                                 (login.username, url))

    def test_a_half_linked_member_login_reaches_nothing(self):
        no_member = _user('half.one', models.Role.MEMBER, self.partner)
        wrong_partner = _user('half.two', models.Role.MEMBER, self.other,
                              self.m1)
        no_partner = _user('half.three', models.Role.MEMBER, None, self.m1)
        staff_role = _user('half.four', models.Role.OPERATIONS, self.partner,
                           self.m1)
        for login in (no_member, wrong_partner, no_partner, staff_role):
            self.as_(login)
            self.assertEqual(self.client.get('/api/member/').status_code,
                             403, login.username)
            self.assertEqual(self.client.get('/api/hierarchy/').status_code,
                             403, login.username)

    def test_the_sign_in_payload_names_the_member(self):
        self.as_(self.u2)
        me = self.client.get('/api/auth/me/').data
        user = me.get('user', me)
        self.assertEqual(user['role'], 'MEMBER')
        self.assertEqual(user['member_code'], 'M2')


class LoginTests(ApiBase):
    def test_an_admin_makes_logins_from_the_team_list(self):
        self.as_(self.ops)
        self.assertEqual(self.client.post(self.base + 'logins/', {},
                                          format='json').status_code, 403)
        self.as_(self.admin)
        r = self.client.post(self.base + 'logins/', {}, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        self.assertEqual(len(r.data['made']), 3)
        account = models.User.objects.get(member=self.m2)
        self.assertEqual((account.role, account.partner_id),
                         (models.Role.MEMBER, self.partner.pk))
        # the one-time password works, is unique, and is kept nowhere
        made = {m['code']: m for m in r.data['made']}
        self.assertEqual(len({m['password'] for m in made.values()}), 3)
        self.assertTrue(account.check_password(made['M2']['password']))
        self.assertEqual(len(made['M2']['password']), 12)
        log = models.AuditLog.objects.get(action=hier_reports.LOGINS_MADE)
        self.assertNotIn(made['M2']['password'], str(log.after_values))
        self.assertTrue(self.client.login(
            username=account.username, password=made['M2']['password']))
        self.client.logout()
        self.as_(self.admin)
        # again: nothing new, nobody doubled
        r = self.client.post(self.base + 'logins/', {}, format='json')
        self.assertEqual(r.data['made'], [])
        self.assertEqual(models.User.objects.filter(
            role=models.Role.MEMBER).count(), 3)
        rows = self.client.get(self.base + 'logins/').data['rows']
        self.assertTrue(all(row['username'] for row in rows))

    def test_an_admin_replaces_a_password_and_switches_a_login_off(self):
        made = hier_reports.make_logins(self.partner, self.admin)['made']
        old = [m for m in made if m['code'] == 'M2'][0]['password']
        account = models.User.objects.get(member=self.m2)
        body = {'action': 'new_password', 'member_id': self.m2.pk}
        self.as_(self.ops)
        self.assertEqual(self.client.post(self.base + 'logins/', body,
                                          format='json').status_code, 403)
        self.as_(self.admin)
        r = self.client.post(self.base + 'logins/', body, format='json')
        self.assertEqual(r.status_code, 200, r.data)
        new = r.data['made'][0]['password']
        account.refresh_from_db()
        self.assertNotEqual(new, old)
        self.assertTrue(account.check_password(new))
        self.assertFalse(account.check_password(old))
        r = self.client.post(self.base + 'logins/', {
            'action': 'switch', 'member_id': self.m2.pk, 'is_active': False},
            format='json')
        row = [x for x in r.data['rows'] if x['code'] == 'M2'][0]
        self.assertIs(row['login_active'], False)
        self.assertFalse(self.client.login(username=account.username,
                                           password=new))
        # another partner's member is not found here; bad input is a 400
        for bad, code in (({'action': 'new_password',
                            'member_id': self.x1.pk}, 404),
                          ({'action': 'switch', 'member_id': self.m2.pk,
                            'is_active': 'no'}, 400),
                          ({'action': 'sing'}, 400)):
            self.as_(self.admin)
            self.assertEqual(self.client.post(
                self.base + 'logins/', bad, format='json').status_code,
                code, bad)
        logged = str(list(models.AuditLog.objects.filter(
            action__startswith='hier_login').values_list('after_values',
                                                         flat=True)))
        self.assertNotIn(new, logged)

    def test_only_an_active_member_of_this_team_gets_a_login(self):
        hier_team.deactivate_member(self.m9, self.ops, date(2026, 2, 1))
        result = hier_reports.make_logins(
            self.partner, self.admin, [self.m9.pk, self.x1.pk, self.m2.pk])
        self.assertEqual([m['code'] for m in result['made']], ['M2'])
        reasons = sorted(s['reason'] for s in result['skipped'])
        self.assertEqual(reasons, ['Not active today.', 'Not on this team.'])
        for bad in ('all', [True], ['1']):
            with self.assertRaises(hier_team.TeamError):
                hier_reports.make_logins(self.partner, self.admin, bad)

    def test_a_member_login_keeps_its_role_and_its_link(self):
        hier_reports.make_logins(self.partner, self.admin)
        account = models.User.objects.get(member=self.m2)
        for role in (models.Role.ADMIN, models.Role.PARTNER,
                     models.Role.VIEWER):
            with self.assertRaisesMessage(ValueError, 'team list'):
                users.set_role(account, role, actor=self.admin)
        with self.assertRaisesMessage(ValueError, 'team list'):
            users.set_role(self.viewer, models.Role.MEMBER, actor=self.admin)
        for partner_id in (None, self.other.pk):
            with self.assertRaisesMessage(ValueError, 'cannot be re-linked'):
                users.set_partner_link(account, partner_id, actor=self.admin)
        account.refresh_from_db()
        self.assertEqual((account.role, account.partner_id, account.member_id),
                         (models.Role.MEMBER, self.partner.pk, self.m2.pk))

    def test_the_matrix_names_the_new_gates_for_every_role(self):
        matrix = users.permission_matrix()
        self.assertIn('MEMBER', [r['value'] for r in matrix['roles']])
        caps = {c['key']: c['allow'] for g in matrix['groups']
                for c in g['capabilities']}
        self.assertEqual(
            [r for r, ok in caps['hier_edit'].items() if ok],
            ['ADMIN', 'OPERATIONS'])
        self.assertEqual([r for r, ok in caps['hier_admin'].items() if ok],
                         ['ADMIN'])
        self.assertEqual([r for r, ok in caps['member_access'].items() if ok],
                         ['MEMBER'])
        self.assertEqual([r for r, ok in caps['portal_access'].items() if ok],
                         ['PARTNER'])
        # a MEMBER login holds no staff capability at all
        staff = [k for k, allow in caps.items()
                 if allow['MEMBER'] and k != 'member_access']
        self.assertEqual(staff, [])
