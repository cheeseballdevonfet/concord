"""HIER-1: the team, the split rules and the split itself. Runs in the
preship gate.

Fixtures are SYNTHETIC. Nothing here imports engine.py (seam (a)): the split
reads a stored CommissionRecord and never prices anything. Nothing is sent.
"""
import io
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import hier_rules, hier_split, hier_team, ingestion, models
from core.tests_recon import (make_calc_record, make_hold_record,
                              make_insurer, make_partner, make_policy)

JAN1 = date(2026, 1, 1)
JUL = date(2026, 7, 1)
AUG = date(2026, 8, 1)
D = Decimal


def user(name, role, partner=None):
    u = models.User.objects.create_user(name, password='x', role=role)
    if partner is not None:
        u.partner = partner
        u.save(update_fields=['partner'])
    return u


class HierBase(TestCase):
    def setUp(self):
        self.partner = make_partner('Split Partner')
        self.other = make_partner('Other Partner')
        self.ins = make_insurer('Insurer A General Insurance Ltd')
        self.ins_b = make_insurer('Insurer B Health Ltd')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD)
        self.admin = user('admin.one', models.Role.ADMIN)
        self.admin2 = user('admin.two', models.Role.ADMIN)
        self.ops = user('ops.one', models.Role.OPERATIONS)
        self.viewer = user('viewer.one', models.Role.VIEWER)
        self.finance = user('finance.one', models.Role.FINANCE)
        self.p_user = user('partner.login', models.Role.PARTNER, self.partner)
        self.o_user = user('other.login', models.Role.PARTNER, self.other)
        hier_team.set_model(self.partner, models.SplitModel.GENERIC,
                            self.admin)

    def team(self):
        """M1 (level 1) > M2 (level 2) > M3 (level 3), and M9 beside M2."""
        self.m1 = hier_team.add_member(self.partner, self.ops, 'M1', 'One',
                                       '', 1, JAN1)
        self.m2 = hier_team.add_member(self.partner, self.ops, 'M2', 'Two',
                                       'M1', 2, JAN1)
        self.m3 = hier_team.add_member(self.partner, self.ops, 'M3', 'Three',
                                       'M2', 3, JAN1)
        self.m9 = hier_team.add_member(self.partner, self.ops, 'M9', 'Nine',
                                       'M1', 2, JAN1)

    def rule(self, lines=None, unfilled=models.SplitUnfilledTo.PARTNER,
             start=JAN1, partner=None, insurer_id=None, product=''):
        """An APPROVED rule: 30 / 10 / 20 / 40 by default."""
        lines = lines or [(0, '30'), (1, '10'), (2, '20'), (3, '40')]
        rule = hier_rules.create_draft(
            partner or self.partner, self.ops, start,
            [{'level': lv, 'share_pct': pct} for lv, pct in lines], unfilled,
            insurer_id=insurer_id, product=product)
        hier_rules.submit(rule.pk, self.ops)
        return hier_rules.decide(rule.pk, self.admin, True)

    def sold(self, policy_no, seller, gross='1000.00', issue=date(2026, 7, 5),
             insurer=None, product=None, partner=None):
        policy = make_policy(partner or self.partner, insurer or self.ins,
                             policy_no=policy_no, issue_date=issue,
                             product=product, batch=self.batch)
        if seller is not None:
            policy.product_attributes = {hier_split.SELLER_ATTRIBUTE: seller}
            policy.save()
        return make_calc_record(policy, net_payable=gross,
                                gross_referral=gross)

    def split_of(self, record):
        return models.PolicySplit.objects.get(commission_record=record)

    def amounts(self, record):
        return sorted(
            ((ln.member.code if ln.member_id else 'PARTNER'), ln.level,
             ln.kind, ln.amount)
            for ln in self.split_of(record).lines.all())


# ===================================================================== team

class TeamTests(HierBase):
    def test_a_team_is_built_top_down_and_reads_back(self):
        self.team()
        rows = {r['code']: r for r in hier_team.team_rows(self.partner, JUL)}
        self.assertEqual(rows['M1']['level'], 1)
        self.assertIsNone(rows['M1']['parent_code'])
        self.assertEqual(rows['M3']['parent_code'], 'M2')
        self.assertEqual(rows['M1']['reports'], 2)
        self.assertTrue(all(r['active'] for r in rows.values()))

    def test_a_code_is_unique_whatever_its_case_or_spacing(self):
        self.team()
        for code in ('m1', ' M1 ', 'M1'):
            with self.assertRaisesMessage(hier_team.TeamError, 'already'):
                hier_team.add_member(self.partner, self.ops, code, 'Again',
                                     '', 1, JAN1)
        # the same code on ANOTHER partner is a different person
        hier_team.set_model(self.other, models.SplitModel.GENERIC, self.admin)
        hier_team.add_member(self.other, self.ops, 'M1', 'Elsewhere', '', 1,
                             JAN1)

    def test_a_child_must_sit_below_a_parent_that_exists(self):
        self.team()
        with self.assertRaisesMessage(hier_team.TeamError, 'not on the team'):
            hier_team.add_member(self.partner, self.ops, 'X1', 'X', 'NOPE', 2,
                                 JAN1)
        for level in (1, 2):
            with self.assertRaisesMessage(hier_team.TeamError, 'not below'):
                hier_team.add_member(self.partner, self.ops, 'X%d' % level,
                                     'X', 'M2', level, JAN1)
        with self.assertRaisesMessage(hier_team.TeamError, 'not active'):
            hier_team.add_member(self.partner, self.ops, 'X3', 'X', 'M2', 3,
                                 date(2025, 12, 1))

    def test_a_level_is_a_whole_number_in_range(self):
        for bad in (0, -1, 41, '2', 2.0, True, None):
            with self.assertRaises(hier_team.TeamError):
                hier_team.add_member(self.partner, self.ops, 'B', 'B', '',
                                     bad, JAN1)

    def test_a_move_is_dated_and_the_old_chain_still_reads(self):
        self.team()
        hier_team.move_member(self.m3, self.ops, 'M9', 3, date(2026, 6, 1))
        index = hier_team.PlacementIndex(self.partner)
        before = [m.code for m, _l in index.chain(self.m3.pk,
                                                  date(2026, 5, 31))]
        after = [m.code for m, _l in index.chain(self.m3.pk,
                                                 date(2026, 6, 1))]
        self.assertEqual(before, ['M1', 'M2', 'M3'])
        self.assertEqual(after, ['M1', 'M9', 'M3'])
        log = models.AuditLog.objects.filter(
            action=hier_team.MEMBER_MOVED).last()
        self.assertEqual(log.before_values['placement']['parent'], 'M2')
        self.assertEqual(log.after_values['placement']['parent'], 'M9')

    def test_a_change_cannot_start_before_the_current_one(self):
        self.team()
        hier_team.move_member(self.m3, self.ops, 'M9', 3, date(2026, 6, 1))
        with self.assertRaisesMessage(hier_team.TeamError, 'cannot start'):
            hier_team.move_member(self.m3, self.ops, 'M2', 3,
                                  date(2026, 5, 1))

    def test_a_same_day_correction_rewrites_that_days_placement(self):
        self.team()
        hier_team.move_member(self.m3, self.ops, 'M9', 3, date(2026, 6, 1))
        hier_team.move_member(self.m3, self.ops, 'M2', 3, date(2026, 6, 1))
        self.assertEqual(self.m3.placements.count(), 2)
        index = hier_team.PlacementIndex(self.partner)
        self.assertEqual(
            [m.code for m, _l in index.chain(self.m3.pk, date(2026, 6, 2))],
            ['M1', 'M2', 'M3'])

    def test_no_loops_and_no_child_left_above_its_parent(self):
        self.team()
        with self.assertRaisesMessage(hier_team.TeamError, 'themself'):
            hier_team.move_member(self.m2, self.ops, 'M2', 2, JUL)
        with self.assertRaises(hier_team.TeamError):
            hier_team.move_member(self.m1, self.ops, 'M3', 4, JUL)
        # dropping M2 to level 3 would leave M3 (level 3) not below it
        with self.assertRaisesMessage(hier_team.TeamError, 'M3 reports'):
            hier_team.move_member(self.m2, self.ops, 'M1', 3, JUL)

    def test_nobody_is_orphaned_by_a_switch_off(self):
        self.team()
        with self.assertRaisesMessage(hier_team.TeamError, 'Move them first'):
            hier_team.deactivate_member(self.m2, self.ops, JUL)
        hier_team.deactivate_member(self.m3, self.ops, JUL)
        index = hier_team.PlacementIndex(self.partner)
        self.assertIsNotNone(index.on(self.m3.pk, date(2026, 6, 30)))
        self.assertIsNone(index.on(self.m3.pk, JUL))
        with self.assertRaises(hier_team.ChainError) as ctx:
            index.chain(self.m3.pk, JUL)
        self.assertEqual(ctx.exception.code,
                         models.SplitHoldCode.SELLER_INACTIVE)
        # and comes back by a dated move
        hier_team.move_member(self.m3, self.ops, 'M2', 3, AUG)
        self.assertIsNotNone(
            hier_team.PlacementIndex(self.partner).on(self.m3.pk, AUG))

    def test_who_may_change_a_team(self):
        for actor in (self.viewer, self.finance, self.o_user):
            with self.assertRaises(PermissionError):
                hier_team.add_member(self.partner, actor, 'Z', 'Z', '', 1,
                                     JAN1)
        hier_team.add_member(self.partner, self.p_user, 'Z1', 'Z', '', 1,
                             JAN1)
        hier_team.add_member(self.partner, self.admin, 'Z2', 'Z', '', 1, JAN1)

    def test_a_partner_linked_staff_role_is_not_staff(self):
        linked = user('linked.ops', models.Role.OPERATIONS, self.other)
        self.assertFalse(hier_team.can_edit(linked))
        with self.assertRaises(PermissionError):
            hier_team.add_member(self.partner, linked, 'Z', 'Z', '', 1, JAN1)

    def test_only_an_admin_assigns_the_model_and_it_is_audited(self):
        for actor in (self.ops, self.p_user, self.viewer):
            with self.assertRaises(PermissionError):
                hier_team.set_model(self.other, models.SplitModel.XLNC, actor)
        setup = hier_team.set_model(self.other, models.SplitModel.XLNC,
                                    self.admin)
        self.assertEqual(setup.default_partner_share_pct, D('30'))
        self.assertTrue(models.AuditLog.objects.filter(
            action=hier_team.MODEL_SET,
            entity_id=str(setup.pk)).exists())
        with self.assertRaises(hier_team.TeamError):
            hier_team.set_model(self.other, 'POOL', self.admin)

    def test_a_code_from_excel_as_a_float_reads_as_the_whole_number(self):
        self.assertEqual(hier_team.code_key(1001.0), '1001')
        self.assertEqual(hier_team.code_key('  ab  12 '), 'AB 12')
        self.assertEqual(hier_team.code_key(None), '')


def workbook(rows):
    import openpyxl
    book = openpyxl.Workbook()
    sheet = book.active
    for row in rows:
        sheet.append(row)
    out = io.BytesIO()
    book.save(out)
    out.seek(0)
    return out


def up(code, name, parent=None, level=None, row_no=2):
    return {'row_no': row_no, 'code': code, 'name': name,
            'parent_code': parent, 'level': level}


class TeamUploadTests(HierBase):
    def test_the_sheet_is_read_by_its_header_names(self):
        book = workbook([
            ['XLNC team list'], [],
            ['Member Code', 'Member Name', 'Reports To', 'Level', 'E-Mail'],
            [1001.0, 'Asha', None, 1, 'a@example.test'],
            ['1002', 'Bina', 1001.0, 'L2', None],
            [None, None, None, None, None],
        ])
        parsed = hier_team.parse_team_workbook(book)
        self.assertEqual([r['row_no'] for r in parsed['rows']], [4, 5])
        result = hier_team.check_upload(self.partner, parsed['rows'], JAN1)
        self.assertTrue(result['ok'], result)
        self.assertEqual([(r['code'], r['parent_code'], r['level'])
                          for r in result['rows']],
                         [('1001', None, 1), ('1002', '1001', 2)])

    def test_a_sheet_without_the_columns_is_refused_in_words(self):
        with self.assertRaisesMessage(hier_team.TeamError, 'header'):
            hier_team.parse_team_workbook(workbook([['a', 'b'], [1, 2]]))
        with self.assertRaisesMessage(hier_team.TeamError, 'Parent Code'):
            hier_team.parse_team_workbook(
                workbook([['Code', 'Name'], ['A', 'B']]))
        with self.assertRaisesMessage(hier_team.TeamError, 'Excel'):
            hier_team.parse_team_workbook(io.BytesIO(b'not a workbook'))

    def test_a_blank_level_is_worked_out_from_the_parent(self):
        rows = [up('A', 'A', None, None, 2), up('C', 'C', 'B', None, 3),
                up('B', 'B', 'A', None, 4)]
        result = hier_team.check_upload(self.partner, rows, JAN1)
        self.assertTrue(result['ok'], result)
        self.assertEqual({r['code']: r['level'] for r in result['rows']},
                         {'A': 1, 'B': 2, 'C': 3})

    def test_every_bad_row_is_named_and_nothing_is_saved(self):
        rows = [up('A', 'A', None, 1, 2), up('A', 'Twin', None, 1, 3),
                up('B', '', 'A', 2, 4), up('C', 'C', 'GHOST', 2, 5),
                up('D', 'D', 'A', 1, 6), up('E', 'E', 'E', 2, 7),
                up('F', 'F', 'G', None, 8), up('G', 'G', 'F', None, 9),
                up('', 'Nameless', None, 1, 10), up('H', 'H', 'A', 'x', 11)]
        result = hier_team.check_upload(self.partner, rows, JAN1)
        by_row = {r['row_no']: ' '.join(r['errors']) for r in result['rows']}
        self.assertFalse(result['ok'])
        self.assertEqual(by_row[2], '')
        self.assertIn('also on row 2', by_row[3])
        self.assertIn('No name', by_row[4])
        self.assertIn('GHOST', by_row[5])
        self.assertIn('not below', by_row[6])
        self.assertIn('themself', by_row[7])
        self.assertIn('loops', by_row[8] + by_row[9])
        self.assertIn('No member code', by_row[10])
        self.assertIn('not a number', by_row[11])
        with self.assertRaisesMessage(hier_team.TeamError, 'Nothing was'):
            hier_team.apply_upload(self.partner, self.ops, rows, JAN1)
        self.assertEqual(models.HierarchyMember.objects.count(), 0)

    def test_an_upload_adds_moves_and_leaves_the_rest_alone(self):
        self.team()
        rows = [up('M3', 'Three', 'M9', 3, 2),      # moved under M9
                up('M4', 'Four', 'M3', None, 3),    # new, level worked out
                up('M1', 'One', None, 1, 4)]        # unchanged
        day = date(2026, 6, 1)
        check = hier_team.check_upload(self.partner, rows, day)
        self.assertEqual({r['code']: r['action'] for r in check['rows']},
                         {'M3': 'MOVED', 'M4': 'NEW', 'M1': 'SAME'})
        self.assertEqual(check['not_in_file'], 2)        # M2 and M9
        hier_team.apply_upload(self.partner, self.ops, rows, day, 'team.xlsx')
        index = hier_team.PlacementIndex(self.partner)
        m4 = index.by_key['M4']
        self.assertEqual([m.code for m, _l in index.chain(m4.pk, day)],
                         ['M1', 'M9', 'M3', 'M4'])
        self.assertIsNotNone(index.on(self.m2.pk, day))   # not in file: kept
        self.assertTrue(models.AuditLog.objects.filter(
            action=hier_team.TEAM_UPLOADED).exists())
        moved = models.AuditLog.objects.filter(
            action=hier_team.MEMBER_MOVED).last()
        self.assertEqual(moved.after_values['by'], 'upload')
        # the same file again changes nothing
        again = hier_team.check_upload(self.partner, rows, day)
        self.assertEqual(again['counts']['SAME'], 3)

    def test_an_upload_cannot_put_a_kept_child_above_its_parent(self):
        self.team()
        rows = [up('M2', 'Two', 'M1', 3, 2)]       # M3 (not in file) is at 3
        result = hier_team.check_upload(self.partner, rows, JUL)
        self.assertFalse(result['ok'])
        self.assertIn('M3', ' '.join(result['rows'][0]['errors']))

    def test_an_upload_cannot_start_before_a_later_dated_change(self):
        self.team()
        hier_team.move_member(self.m3, self.ops, 'M9', 3, date(2026, 6, 1))
        result = hier_team.check_upload(
            self.partner, [up('M3', 'Three', 'M2', 3, 2)], date(2026, 5, 1))
        self.assertIn('cannot start', ' '.join(result['rows'][0]['errors']))

    def test_the_template_is_empty_and_its_example_reads_clean(self):
        import openpyxl
        data = hier_team.template_workbook_bytes()
        parsed = hier_team.parse_team_workbook(io.BytesIO(data))
        # uploaded unfilled it adds nobody
        self.assertEqual(parsed['rows'], [])
        self.assertEqual(parsed['columns'],
                         sorted(hier_team.HEADER_ALIASES))
        self.assertFalse(hier_team.check_upload(self.partner, [], JAN1)['ok'])
        # the Example sheet, read as an upload, is a clean two-person team
        book = openpyxl.load_workbook(io.BytesIO(data))
        book.move_sheet('Example', offset=-1)
        out = io.BytesIO()
        book.save(out)
        out.seek(0)
        rows = hier_team.parse_team_workbook(out)['rows']
        result = hier_team.check_upload(self.partner, rows, JAN1)
        self.assertTrue(result['ok'], result)
        self.assertEqual(result['counts']['NEW'], 2)

    def test_another_partners_login_cannot_upload_here(self):
        with self.assertRaises(PermissionError):
            hier_team.apply_upload(self.partner, self.o_user,
                                   [up('A', 'A', None, 1)], JAN1)


# ==================================================================== rules

def L(*pairs):
    return [{'level': lv, 'share_pct': pct} for lv, pct in pairs]


class RuleTests(HierBase):
    def draft(self, lines=None, **kw):
        return hier_rules.create_draft(
            self.partner, kw.pop('actor', self.ops), kw.pop('start', JAN1),
            L((0, '30'), (1, '70')) if lines is None else lines,
            kw.pop('unfilled', models.SplitUnfilledTo.PARTNER), **kw)

    def test_a_partner_needs_a_model_before_a_rule(self):
        with self.assertRaisesMessage(hier_rules.RuleError, 'no split model'):
            hier_rules.create_draft(
                self.other, self.ops, JAN1, L((0, '100')),
                models.SplitUnfilledTo.PARTNER)

    def test_the_lines_are_checked_one_by_one(self):
        bad = [
            [], L((1, '100')), L((0, '50'), (0, '50')),
            L((0, '50.00001'), (1, '49.99999')), L((0, '-1'), (1, '101')),
            L((0, 'abc')), L((0, '30'), (41, '70')), [{'level': '1'}],
            L((0, 'NaN')),
        ]
        for lines in bad:
            with self.assertRaises(hier_rules.RuleError, msg=lines):
                self.draft(lines)

    def test_a_rule_must_say_who_takes_an_empty_level(self):
        for unfilled in ('', None, 'NOBODY'):
            with self.assertRaisesMessage(hier_rules.RuleError, 'Say who'):
                self.draft(unfilled=unfilled)

    def test_shares_must_add_to_exactly_100_to_be_submitted(self):
        for lines in (L((0, '30'), (1, '69.9999')), L((0, '30'), (1, '70.01')),
                      L((0, '30'))):
            rule = self.draft(lines)
            with self.assertRaisesMessage(hier_rules.RuleError, 'not 100'):
                hier_rules.submit(rule.pk, self.ops)
        rule = self.draft(L((0, '33.3333'), (1, '33.3333'), (2, '33.3334')))
        self.assertEqual(hier_rules.submit(rule.pk, self.ops).status,
                         models.SplitRuleStatus.SUBMITTED)

    def test_the_writer_never_approves_their_own_rule(self):
        rule = self.draft(actor=self.admin)
        hier_rules.submit(rule.pk, self.admin2)
        for actor in (self.admin, self.admin2):
            with self.assertRaisesMessage(hier_rules.RuleError, 'different'):
                hier_rules.decide(rule.pk, actor, True)
        for actor in (self.ops, self.p_user, self.finance):
            with self.assertRaises(PermissionError):
                hier_rules.decide(rule.pk, actor, True)
        third = user('admin.three', models.Role.ADMIN)
        done = hier_rules.decide(rule.pk, third, True)
        self.assertEqual(done.status, models.SplitRuleStatus.APPROVED)

    def test_the_partners_own_login_writes_and_an_admin_approves(self):
        rule = self.draft(actor=self.p_user)
        hier_rules.submit(rule.pk, self.p_user)
        with self.assertRaises(PermissionError):
            hier_rules.decide(rule.pk, self.p_user, True)
        with self.assertRaises(PermissionError):
            self.draft(actor=self.o_user)
        self.assertEqual(hier_rules.decide(rule.pk, self.admin, True).status,
                         models.SplitRuleStatus.APPROVED)

    def test_a_rejection_needs_a_reason_and_can_be_reworked(self):
        rule = self.draft()
        hier_rules.submit(rule.pk, self.ops)
        with self.assertRaisesMessage(hier_rules.RuleError, 'why'):
            hier_rules.decide(rule.pk, self.admin, False, '')
        hier_rules.decide(rule.pk, self.admin, False, 'Level 1 is too high')
        rule = hier_rules.update_draft(rule.pk, self.ops,
                                       lines=L((0, '40'), (1, '60')))
        self.assertEqual(rule.status, models.SplitRuleStatus.DRAFT)

    def test_an_approved_rule_is_never_edited_or_discarded(self):
        rule = self.rule()
        with self.assertRaisesMessage(hier_rules.RuleError, 'new version'):
            hier_rules.update_draft(rule.pk, self.ops, note='x')
        with self.assertRaises(hier_rules.RuleError):
            hier_rules.discard(rule.pk, self.ops)
        with self.assertRaises(hier_rules.RuleError):
            hier_rules.decide(rule.pk, self.admin2, True)

    def test_a_newer_approval_for_the_same_date_replaces_the_old(self):
        first = self.rule()
        second = self.rule(lines=[(0, '50'), (1, '50')])
        first.refresh_from_db()
        self.assertEqual(first.status, models.SplitRuleStatus.SUPERSEDED)
        self.assertEqual(second.version_no, first.version_no + 1)
        book = hier_rules.RuleBook(self.partner)
        self.assertEqual(book.rule_for(self.ins.pk, 'HEALTH', JUL).pk,
                         second.pk)

    def test_the_rule_in_force_is_the_latest_one_started_by_the_day(self):
        old = self.rule(start=JAN1)
        new = self.rule(lines=[(0, '50'), (1, '50')], start=JUL)
        book = hier_rules.RuleBook(self.partner)
        self.assertEqual(book.rule_for(None, '', date(2026, 6, 30)).pk, old.pk)
        self.assertEqual(book.rule_for(None, '', JUL).pk, new.pk)
        self.assertIsNone(book.rule_for(None, '', date(2025, 12, 31)))
        self.assertIsNone(book.rule_for(None, '', None))

    def test_a_draft_or_submitted_rule_is_not_in_force(self):
        rule = self.draft()
        self.assertIsNone(hier_rules.RuleBook(self.partner)
                          .rule_for(None, '', JUL))
        hier_rules.submit(rule.pk, self.ops)
        self.assertIsNone(hier_rules.RuleBook(self.partner)
                          .rule_for(None, '', JUL))

    def test_generic_takes_no_insurer_rule_and_xlnc_needs_both(self):
        with self.assertRaisesMessage(hier_rules.RuleError, 'one rule'):
            self.draft(insurer_id=self.ins.pk, product='HEALTH')
        hier_team.set_model(self.partner, models.SplitModel.XLNC, self.admin)
        for kw in ({'insurer_id': self.ins.pk}, {'product': 'HEALTH'},
                   {'insurer_id': self.ins.pk, 'product': 'BOAT'},
                   {'insurer_id': 999999, 'product': 'HEALTH'}):
            with self.assertRaises(hier_rules.RuleError, msg=kw):
                self.draft(**kw)
        self.draft(insurer_id=self.ins.pk, product='health')

    def test_xlnc_reads_the_insurer_product_rule_first(self):
        hier_team.set_model(self.partner, models.SplitModel.XLNC, self.admin)
        wide = self.rule()
        health_a = self.rule(lines=[(0, '20'), (1, '80')],
                             insurer_id=self.ins.pk, product='HEALTH')
        book = hier_rules.RuleBook(self.partner)
        self.assertEqual(book.rule_for(self.ins.pk, 'HEALTH', JUL).pk,
                         health_a.pk)
        # another product, another insurer: only because a partner-wide
        # rule was written do they get one
        self.assertEqual(book.rule_for(self.ins.pk, 'MOTOR', JUL).pk, wide.pk)
        self.assertEqual(book.rule_for(self.ins_b.pk, 'HEALTH', JUL).pk,
                         wide.pk)
        self.assertEqual(book.rule_for(None, 'HEALTH', JUL).pk, wide.pk)

    def test_xlnc_with_no_partner_wide_rule_covers_only_what_is_written(self):
        hier_team.set_model(self.partner, models.SplitModel.XLNC, self.admin)
        self.rule(insurer_id=self.ins.pk, product='HEALTH')
        book = hier_rules.RuleBook(self.partner)
        self.assertIsNotNone(book.rule_for(self.ins.pk, 'HEALTH', JUL))
        self.assertIsNone(book.rule_for(self.ins.pk, 'MOTOR', JUL))
        self.assertIsNone(book.rule_for(self.ins_b.pk, 'HEALTH', JUL))

    def test_a_switched_off_setup_has_no_rule_in_force(self):
        self.rule()
        hier_team.set_model(self.partner, models.SplitModel.GENERIC,
                            self.admin, is_active=False)
        self.assertIsNone(hier_rules.RuleBook(self.partner)
                          .rule_for(None, '', JUL))

    def test_a_copy_is_its_own_draft(self):
        hier_team.set_model(self.partner, models.SplitModel.XLNC, self.admin)
        source = self.rule(insurer_id=self.ins.pk, product='HEALTH')
        copy = hier_rules.clone(source.pk, self.ops, insurer_id=self.ins_b.pk,
                                product='HEALTH')
        self.assertEqual(copy.status, models.SplitRuleStatus.DRAFT)
        self.assertEqual(copy.insurer_id, self.ins_b.pk)
        self.assertEqual(hier_rules.rule_dict(copy)['lines'],
                         hier_rules.rule_dict(source)['lines'])
        nxt = hier_rules.clone(source.pk, self.ops, effective_from=JUL)
        self.assertEqual((nxt.insurer_id, nxt.version_no),
                         (self.ins.pk, source.version_no + 1))

    def test_a_first_draft_starts_on_the_partners_stated_share(self):
        self.assertEqual(hier_rules.starting_lines(self.partner),
                         [{'level': 0, 'share_pct': '30.0000'}])
        self.assertEqual(hier_rules.starting_lines(self.other), [])

    def test_every_step_is_audited(self):
        rule = self.rule()
        actions = list(models.AuditLog.objects
                       .filter(entity_type='SplitRule',
                               entity_id=str(rule.pk))
                       .values_list('action', flat=True))
        self.assertEqual(actions, [hier_rules.RULE_DRAFTED,
                                   hier_rules.RULE_SUBMITTED,
                                   hier_rules.RULE_APPROVED])


# ================================================================ the sum

PARTNER_TO = models.SplitUnfilledTo.PARTNER
SELLER_TO = models.SplitUnfilledTo.SELLER
SHARES = [(0, D('30')), (1, D('10')), (2, D('20')), (3, D('40'))]


def picture(lines):
    return [(ln['member_id'], ln['level'], str(ln['kind']), ln['amount'])
            for ln in lines]


class SplitAmountsTests(TestCase):
    def test_a_full_chain_gets_each_levels_share(self):
        lines = hier_split.split_amounts(
            D('1000.00'), SHARES, [(11, 1), (12, 2), (13, 3)], PARTNER_TO)
        self.assertEqual(picture(lines), [
            (None, 0, 'SHARE', D('300.00')), (11, 1, 'SHARE', D('100.00')),
            (12, 2, 'SHARE', D('200.00')), (13, 3, 'SHARE', D('400.00'))])

    def test_an_empty_level_goes_where_the_rule_says(self):
        chain = [(11, 1), (12, 2)]                  # nobody at level 3
        kept = hier_split.split_amounts(D('1000.00'), SHARES, chain,
                                        PARTNER_TO)
        self.assertEqual(picture(kept)[-1], (None, 3, 'UNFILLED', D('400.00')))
        passed = hier_split.split_amounts(D('1000.00'), SHARES, chain,
                                          SELLER_TO)
        self.assertEqual(picture(passed)[-1], (12, 3, 'UNFILLED', D('400.00')))

    def test_a_skipped_level_in_the_middle_is_an_empty_level_too(self):
        lines = hier_split.split_amounts(
            D('1000.00'), SHARES, [(11, 1), (13, 3)], SELLER_TO)
        self.assertEqual(picture(lines), [
            (None, 0, 'SHARE', D('300.00')), (11, 1, 'SHARE', D('100.00')),
            (13, 2, 'UNFILLED', D('200.00')), (13, 3, 'SHARE', D('400.00'))])

    def test_a_chain_level_the_rule_does_not_name_gets_nothing(self):
        lines = hier_split.split_amounts(
            D('1000.00'), [(0, D('60')), (2, D('40'))],
            [(11, 1), (12, 2)], PARTNER_TO)
        self.assertEqual([ln['member_id'] for ln in lines], [None, 12])

    def test_the_lines_always_add_up_to_the_commission(self):
        thirds = [(0, D('33.3333')), (1, D('33.3333')), (2, D('33.3334'))]
        for base in ('0.01', '0.02', '0.05', '100.00', '100.01', '99.99',
                     '2946.54', '0.00', '1234567.89'):
            lines = hier_split.split_amounts(D(base), thirds,
                                             [(11, 1), (12, 2)], PARTNER_TO)
            self.assertEqual(sum(ln['amount'] for ln in lines), D(base), base)

    def test_what_rounding_leaves_over_goes_to_the_partner(self):
        thirds = [(0, D('33.3333')), (1, D('33.3333')), (2, D('33.3334'))]
        lines = hier_split.split_amounts(D('0.05'), thirds,
                                         [(11, 1), (12, 2)], PARTNER_TO)
        self.assertEqual(picture(lines), [
            (None, 0, 'SHARE', D('0.02')), (11, 1, 'SHARE', D('0.02')),
            (12, 2, 'SHARE', D('0.02')), (None, 0, 'ROUNDING', D('-0.01'))])

    def test_a_half_paisa_rounds_up_never_to_even(self):
        lines = hier_split.split_amounts(
            D('0.25'), [(0, D('50')), (1, D('50'))], [(11, 1)], PARTNER_TO)
        self.assertEqual([ln['amount'] for ln in lines],
                         [D('0.13'), D('0.13'), D('-0.01')])

    def test_a_zero_share_level_makes_no_line_but_the_partner_always_does(
            self):
        lines = hier_split.split_amounts(
            D('500.00'), [(0, D('0')), (1, D('0')), (2, D('100'))],
            [(11, 1), (12, 2)], PARTNER_TO)
        self.assertEqual(picture(lines), [
            (None, 0, 'SHARE', D('0.00')), (12, 2, 'SHARE', D('500.00'))])

    def test_bad_inputs_raise_they_never_pay(self):
        chain = [(11, 1)]
        ok = [(0, D('50')), (1, D('50'))]
        cases = [
            (D('10.001'), ok, chain, PARTNER_TO),
            (10, ok, chain, PARTNER_TO),
            (D('10.00'), [(0, D('50')), (1, D('49'))], chain, PARTNER_TO),
            (D('10.00'), ok, [], PARTNER_TO),
            (D('10.00'), ok, chain, ''),
            (D('10.00'), ok, [(11, 1), (12, 1)], PARTNER_TO),
            (D('10.00'), [(0, D('50')), (0, D('50'))], chain, PARTNER_TO),
            (D('10.00'), [(0, D('150')), (1, D('-50'))], chain, PARTNER_TO),
        ]
        for case in cases:
            with self.assertRaises(ValueError, msg=case):
                hier_split.split_amounts(*case)


# ================================================================ the run

class SplitRunTests(HierBase):
    def setUp(self):
        super().setUp()
        self.team()

    def run_jul(self, **kw):
        return hier_split.run(self.partner, JUL, self.ops, **kw)

    def test_a_sold_policy_is_split_down_the_sellers_chain(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        counts = self.run_jul()
        self.assertEqual(counts['estimated'], 1)
        self.assertEqual(self.amounts(record), [
            ('M1', 1, 'SHARE', D('100.00')), ('M2', 2, 'SHARE', D('200.00')),
            ('M3', 3, 'SHARE', D('400.00')),
            ('PARTNER', 0, 'SHARE', D('300.00'))])
        split = self.split_of(record)
        self.assertEqual(split.status, models.SplitStatus.ESTIMATED)
        self.assertEqual(split.base_amount, D('1000.00'))
        self.assertEqual([c.member.code for c in split.chain.all()],
                         ['M1', 'M2', 'M3'])

    def test_the_seller_code_matches_whatever_its_case_or_spacing(self):
        self.rule()
        for i, code in enumerate(('m3', ' M3 ', 'M3', 'm 3')):
            self.sold('P-%d' % i, code)
        counts = self.run_jul()
        self.assertEqual((counts['estimated'], counts['hold']), (3, 1))
        held = models.PolicySplit.objects.get(
            status=models.SplitStatus.HOLD)
        self.assertEqual(held.hold_code,
                         models.SplitHoldCode.SELLER_UNKNOWN)
        self.assertIn('M 3', held.hold_detail)

    def test_the_split_reads_the_attribute_ingestion_captures(self):
        self.assertIn(hier_split.SELLER_ATTRIBUTE, ingestion.ATTRIBUTE_FIELDS)
        self.assertIn(hier_split.SELLER_ATTRIBUTE, ingestion.CANONICAL_FIELDS)

    def test_a_shorter_chain_leaves_the_deeper_levels_to_the_rule(self):
        self.rule(unfilled=SELLER_TO)
        record = self.sold('P-1', 'M9')              # M1 > M9, no level 3
        self.run_jul()
        self.assertEqual(self.amounts(record), [
            ('M1', 1, 'SHARE', D('100.00')), ('M9', 2, 'SHARE', D('200.00')),
            ('M9', 3, 'UNFILLED', D('400.00')),
            ('PARTNER', 0, 'SHARE', D('300.00'))])

    def test_each_reason_holds_the_split_and_never_the_partner(self):
        self.rule(start=date(2026, 3, 1))
        cases = {
            'NO_SELLER': self.sold('H-1', None),
            'NO_SELLER2': self.sold('H-2', '   '),
            'SELLER_UNKNOWN': self.sold('H-3', 'ZZ'),
            'SELLER_INACTIVE': self.sold('H-4', 'M3',
                                         issue=date(2025, 12, 31)),
            'NO_RULE': self.sold('H-5', 'M3', issue=date(2026, 2, 1)),
            'NO_DATE': self.sold('H-6', 'M3', issue=None),
        }
        before = {r.pk: (r.status, r.gross_referral, r.net_payable,
                         r.hold_reason) for r in cases.values()}
        counts = self.run_jul()
        self.assertEqual(counts['hold'], 6)
        for name, record in cases.items():
            split = self.split_of(record)
            self.assertEqual(split.status, models.SplitStatus.HOLD, name)
            self.assertEqual(split.hold_code, name.rstrip('2'), name)
            self.assertEqual(split.lines.count(), 0, name)
            self.assertEqual(split.chain.count(), 0, name)
            record.refresh_from_db()
            self.assertEqual((record.status, record.gross_referral,
                              record.net_payable, record.hold_reason),
                             before[record.pk], name)

    def test_someone_missing_above_the_seller_holds_as_a_broken_chain(self):
        self.rule()
        # bad data no screen can make: M2's placement starts after M3's
        models.MemberPlacement.objects.filter(member=self.m2).update(
            effective_from=date(2026, 9, 1))
        record = self.sold('P-1', 'M3')
        self.run_jul()
        split = self.split_of(record)
        self.assertEqual(split.hold_code, models.SplitHoldCode.BROKEN_CHAIN)
        self.assertIn('M2', split.hold_detail)

    def test_a_record_the_engine_held_or_left_unpriced_has_no_split(self):
        self.rule()
        policy = make_policy(self.partner, self.ins, policy_no='U-1',
                             batch=self.batch)
        policy.product_attributes = {'seller_code': 'M3'}
        policy.save()
        held = make_hold_record(policy)
        rejected = self.sold('U-2', 'M3')
        models.CommissionRecord.objects.filter(pk=rejected.pk).update(
            status=models.CommissionStatus.REJECTED)
        counts = self.run_jul()
        self.assertEqual(counts['not_priced'], 2)
        self.assertFalse(models.PolicySplit.objects.filter(
            commission_record__in=[held, rejected]).exists())

    def test_an_estimate_follows_the_record_and_the_rule_until_final(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        self.run_jul()
        models.CommissionRecord.objects.filter(pk=record.pk).update(
            gross_referral=D('2000.00'))
        self.rule(lines=[(0, '50'), (3, '50')])
        self.run_jul()
        self.assertEqual(self.amounts(record), [
            ('M3', 3, 'SHARE', D('1000.00')),
            ('PARTNER', 0, 'SHARE', D('1000.00'))])
        self.assertEqual(models.PolicySplit.objects.count(), 1)

    def test_a_record_that_loses_its_price_loses_its_estimate(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        self.run_jul()
        models.CommissionRecord.objects.filter(pk=record.pk).update(
            status=models.CommissionStatus.HOLD, gross_referral=None,
            gst_amount=None, final_referral=None, tds_amount=None,
            net_payable=None, rate_used=None, hold_reason='held later')
        self.run_jul()
        self.assertFalse(models.PolicySplit.objects.exists())
        self.assertFalse(models.SplitLine.objects.exists())

    def test_the_chain_is_kept_from_the_first_read(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        self.run_jul()
        # the team list is corrected BACK to the policy date afterwards
        models.MemberPlacement.objects.filter(member=self.m3).update(
            parent=self.m9)
        self.run_jul()
        self.assertEqual([c.member.code
                          for c in self.split_of(record).chain.all()],
                         ['M1', 'M2', 'M3'])
        counts = self.run_jul(reread_team=True)
        self.assertEqual(counts['estimated'], 1)
        self.assertEqual([c.member.code
                          for c in self.split_of(record).chain.all()],
                         ['M1', 'M9', 'M3'])
        self.assertEqual(self.amounts(record)[1][0], 'M3')
        self.assertEqual(self.amounts(record)[2][0], 'M9')

    def test_a_changed_seller_code_on_the_policy_reads_a_new_chain(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        self.run_jul()
        policy = record.policy
        policy.product_attributes = {'seller_code': 'M9'}
        policy.save()
        self.run_jul()
        split = self.split_of(record)
        self.assertEqual(split.seller.code, 'M9')
        self.assertEqual([c.member.code for c in split.chain.all()],
                         ['M1', 'M9'])

    def test_a_hold_clears_once_the_reason_is_fixed(self):
        self.rule()
        record = self.sold('P-1', 'NEW1')
        self.assertEqual(self.run_jul()['hold'], 1)
        hier_team.add_member(self.partner, self.ops, 'NEW1', 'New', 'M2', 3,
                             JAN1)
        self.assertEqual(self.run_jul()['estimated'], 1)
        self.assertEqual(self.split_of(record).hold_code, '')

    def batch_it(self, record, status=models.PayoutBatchStatus.GENERATED):
        batch = models.PayoutBatch.objects.create(
            month=JUL, partner=self.partner, run_no=1, status=status,
            total_gross_referral=record.gross_referral,
            total_gst=D('0.00'), total_tds=D('0.00'),
            total_net_payable=record.net_payable)
        models.CommissionRecord.objects.filter(pk=record.pk).update(
            payout_batch=batch)
        return batch

    def test_a_generated_payout_makes_the_split_final_for_good(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        self.run_jul()
        self.batch_it(record)
        self.assertEqual(self.run_jul()['final_now'], 1)
        final = self.amounts(record)
        self.assertEqual(self.split_of(record).status,
                         models.SplitStatus.FINAL)
        # a new rule, a team change and a re-read: nothing moves
        self.rule(lines=[(0, '100')])
        hier_team.move_member(self.m3, self.ops, 'M9', 3, JAN1)
        counts = self.run_jul(reread_team=True)
        self.assertEqual(counts['final_kept'], 1)
        self.assertEqual(self.amounts(record), final)

    def test_a_draft_payout_batch_does_not_make_it_final(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        self.batch_it(record, models.PayoutBatchStatus.DRAFT)
        self.assertEqual(self.run_jul()['estimated'], 1)

    def cancel(self, record, status, gross):
        cancellation = models.PolicyCancellation.objects.create(
            policy=record.policy, commission_record=record,
            cancelled_on=date(2026, 7, 20),
            source=models.CancellationSource.INSURER_STATEMENT,
            reference='stmt-1')
        return models.Recovery.objects.create(
            cancellation=cancellation, partner=self.partner,
            recovery_cycle=AUG, status=status,
            gross_referral=gross, gst_amount=None if gross is None else D('0'),
            tds_amount=None if gross is None else D('0'),
            net_payable=gross)

    def test_a_cancelled_estimate_is_dropped(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        self.run_jul()
        self.cancel(record, models.RecoveryStatus.NOTHING_PAID, None)
        self.assertEqual(self.run_jul()['cancelled'], 1)
        split = self.split_of(record)
        self.assertEqual(split.status, models.SplitStatus.CANCELLED)
        self.assertEqual(split.lines.count(), 0)

    def test_a_cancelled_final_split_is_reversed_line_for_line(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        self.batch_it(record)
        self.run_jul()
        self.cancel(record, models.RecoveryStatus.OPEN, D('1000.00'))
        self.assertEqual(self.run_jul()['reversed'], 1)
        split = self.split_of(record)
        self.assertEqual(split.status, models.SplitStatus.REVERSED)
        lines = list(split.lines.all())
        self.assertEqual(sum(ln.amount for ln in lines), D('0.00'))
        reversals = [ln for ln in lines
                     if ln.kind == models.SplitLineKind.REVERSAL]
        self.assertEqual(len(reversals), 4)
        for ln in reversals:
            self.assertEqual(ln.cycle_month, AUG)
            self.assertEqual(ln.amount, -ln.reverses.amount)
            self.assertEqual(ln.member_id, ln.reverses.member_id)
        # a second run adds nothing
        self.assertEqual(self.run_jul()['final_kept'], 1)
        self.assertEqual(split.lines.count(), 8)
        # the take-back counts in the month of the recovery, in the tiles
        # and in the statement alike; the month of the sale is untouched
        aug = hier_split.cycle_summary(self.partner, AUG)
        self.assertEqual((aug['taken_back_policies'], aug['taken_back']),
                         (1, '-1000.00'))
        self.assertEqual((aug['to_partner'], aug['to_team']),
                         ('-300.00', '-700.00'))
        self.assertEqual((aug['shared'], aug['less_taken_back']),
                         ('-1000.00', '1000.00'))
        statement = hier_split.partner_statement(self.partner, AUG)
        self.assertEqual(
            D(statement['partner_keeps']['total'])
            + sum(D(m['total']) for m in statement['members']),
            D(aug['to_partner']) + D(aug['to_team']))
        jul = hier_split.cycle_summary(self.partner, JUL)
        self.assertEqual((jul['shared'], jul['less_taken_back']),
                         ('1000.00', '0.00'))
        self.assertEqual((jul['to_partner'], jul['to_team'],
                          jul['taken_back_policies']),
                         ('300.00', '700.00', 0))

    def test_a_recovery_that_is_not_the_full_commission_is_flagged(self):
        self.rule()
        record = self.sold('P-1', 'M3')
        self.batch_it(record)
        self.run_jul()
        self.cancel(record, models.RecoveryStatus.OPEN, D('500.00'))
        self.assertEqual(self.run_jul()['reversal_flagged'], 1)
        split = self.split_of(record)
        self.assertEqual(split.status, models.SplitStatus.FINAL)
        self.assertEqual(split.hold_code,
                         models.SplitHoldCode.REVERSAL_MISMATCH)
        self.assertEqual(split.lines.count(), 4)

    def test_only_this_partners_cycle_is_touched(self):
        self.rule()
        mine = self.sold('P-1', 'M3')
        hier_team.set_model(self.other, models.SplitModel.GENERIC, self.admin)
        theirs = self.sold('O-1', 'M3', partner=self.other)
        aug_batch = models.IngestionBatch.objects.create(
            cycle_month=AUG, source=models.PolicySource.UPLOAD)
        later = make_policy(self.partner, self.ins, policy_no='P-AUG',
                            batch=aug_batch)
        later.product_attributes = {'seller_code': 'M3'}
        later.save()
        later_record = make_calc_record(later)
        self.assertEqual(self.run_jul()['records'], 1)
        self.assertTrue(models.PolicySplit.objects.filter(
            commission_record=mine).exists())
        self.assertFalse(models.PolicySplit.objects.filter(
            commission_record__in=[theirs, later_record]).exists())

    def test_who_may_run_and_that_a_run_is_audited(self):
        self.rule()
        self.sold('P-1', 'M3')
        for actor in (self.viewer, self.finance, self.p_user):
            with self.assertRaises(PermissionError):
                hier_split.run(self.partner, JUL, actor)
        with self.assertRaisesMessage(hier_split.SplitError, 'no active'):
            hier_split.run(self.other, JUL, self.ops)
        self.run_jul()
        log = models.AuditLog.objects.filter(
            action=hier_split.SPLIT_RUN).last()
        self.assertEqual(log.after_values['counts']['estimated'], 1)
        self.assertEqual(log.after_values['cycle'], '2026-07-01')

    def test_the_summary_adds_up(self):
        self.rule()
        self.sold('P-1', 'M3', gross='1000.00')
        self.sold('P-2', 'M9', gross='333.33')
        self.sold('P-3', 'ZZ', gross='50.00')
        before = hier_split.cycle_summary(self.partner, JUL)
        self.assertEqual(before['not_yet_split'], 3)
        self.run_jul()
        s = hier_split.cycle_summary(self.partner, JUL)
        self.assertEqual(s['not_yet_split'], 0)
        self.assertEqual(s['commission_split'], '1333.33')
        self.assertEqual(D(s['to_partner']) + D(s['to_team']), D('1333.33'))
        self.assertEqual(s['holds'], [{
            'code': 'SELLER_UNKNOWN',
            'label': 'Seller code is not on the team list', 'count': 1}])
        statement = hier_split.partner_statement(self.partner, JUL)
        team_total = sum(D(r['total']) for r in statement['members'])
        self.assertEqual(team_total + D(statement['partner_keeps']['total']),
                         D('1333.33'))


class MemberFenceTests(HierBase):
    def setUp(self):
        super().setUp()
        self.team()
        self.rule()
        self.sold('P-3', 'M3')          # chain M1 > M2 > M3
        self.sold('P-9', 'M9')          # chain M1 > M9
        hier_split.run(self.partner, JUL, self.ops)

    def who(self, member, scope):
        rows = hier_split.member_statement(member, scope=scope)['rows']
        return sorted((r['policy_no'], r['member']['code'], r['amount'])
                      for r in rows)

    def test_a_member_sees_their_own_lines(self):
        self.assertEqual(self.who(self.m2, 'own'),
                         [('P-3', 'M2', '200.00')])
        self.assertEqual(self.who(self.m1, 'own'),
                         [('P-3', 'M1', '100.00'), ('P-9', 'M1', '100.00')])

    def test_a_member_sees_the_lines_below_them_and_no_one_elses(self):
        self.assertEqual(self.who(self.m2, 'team'),
                         [('P-3', 'M3', '400.00')])
        # M9 is M2's sibling: nothing of M2's or M3's, and never M1's
        self.assertEqual(self.who(self.m9, 'team'), [])
        self.assertEqual(self.who(self.m9, 'own'), [('P-9', 'M9', '200.00')])
        self.assertEqual(self.who(self.m3, 'team'), [])

    def test_the_partners_own_line_is_never_in_a_members_statement(self):
        every = (self.who(self.m1, 'own') + self.who(self.m1, 'team'))
        self.assertEqual(sum(D(a) for _p, _c, a in every), D('1000.00'))
        self.assertNotIn('PARTNER', [c for _p, c, _a in every])

    def test_a_held_or_cancelled_split_shows_no_line(self):
        models.PolicySplit.objects.update(status=models.SplitStatus.HOLD)
        self.assertEqual(self.who(self.m1, 'own'), [])

    def test_the_totals_and_the_cycle_filter(self):
        out = hier_split.member_statement(self.m1, cycle=JUL)
        self.assertEqual(out['totals']['estimated'], '200.00')
        self.assertEqual(out['totals']['policies'], 2)
        self.assertEqual(out['cycles'], ['2026-07-01'])
        self.assertEqual(
            hier_split.member_statement(self.m1, cycle=AUG)['rows'], [])
        with self.assertRaises(hier_split.SplitError):
            hier_split.member_statement(self.m1, scope='all')
