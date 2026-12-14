"""HIER-1 end to end: the seller code travels from a policy FILE to a split.

The other HIER tests put the seller code on the policy by hand. These go the
way production goes: a team list uploaded as Excel, a policy file whose own
column carries the seller code, an upload layout that maps that column, the
front door's stage + consolidate, then the split run - and the amounts are
checked by hand. Fixtures are SYNTHETIC; nothing imports engine.py.
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import (hier_rules, hier_split, hier_team, ingestion, models,
                  source_templates)
from core.tests_hier import JAN1, JUL, user, workbook
from core.tests_ingestion import build_xlsx
from core.tests_recon import make_calc_record, make_insurer, make_partner

D = Decimal

HEADERS = ['Segment', 'Partner Name', 'Policy No.', 'Company Name',
           'Net Premium Paid', 'Policy Issue Date', 'Type Of Policy']
SELLER_COLUMN = 'RM Code'          # whatever the partner's file calls it


def policy_row(policy_no, seller):
    return ['Sme', 'Split Partner', policy_no,
            'Insurer A General Insurance Ltd', '2500', '2026-07-15',
            'Fire Insurance', seller]


class SellerCodeFromTheFileTests(TestCase):
    def setUp(self):
        self.partner = make_partner('Split Partner')
        self.insurer = make_insurer('Insurer A General Insurance Ltd')
        self.admin = user('admin.one', models.Role.ADMIN)
        self.ops = user('ops.one', models.Role.OPERATIONS)
        hier_team.set_model(self.partner, models.SplitModel.GENERIC,
                            self.admin)
        # The team list as XLNC would send it: numeric codes, the way Excel
        # hands them over.
        parsed = hier_team.parse_team_workbook(workbook([
            ['Member Code', 'Member Name', 'Parent Code'],
            [1001.0, 'Asha', None],
            [1002.0, 'Bina', 1001.0],
            [1003.0, 'Chetan', 1002.0],
        ]))
        check = hier_team.check_upload(self.partner, parsed['rows'], JAN1)
        self.assertTrue(check['ok'], check)
        hier_team.apply_upload(self.partner, self.ops, parsed['rows'], JAN1,
                               file_name='team.xlsx')
        rule = hier_rules.create_draft(
            self.partner, self.ops, JAN1,
            [{'level': lv, 'share_pct': pct}
             for lv, pct in ((0, '30'), (1, '10'), (2, '20'), (3, '40'))],
            models.SplitUnfilledTo.PARTNER)
        hier_rules.submit(rule.pk, self.ops)
        hier_rules.decide(rule.pk, self.admin, True)

    def ingest(self, rows, map_seller=True):
        column_map = dict(source_templates.JULY_HEADERS)
        if map_seller:
            column_map[hier_split.SELLER_ATTRIBUTE] = SELLER_COLUMN
        template = models.SourceTemplate.objects.create(
            name='Split layout %d' % models.SourceTemplate.objects.count(),
            source=models.PolicySource.UPLOAD, sheet_name='',
            header_row_index=0, column_map=column_map)
        batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            source_template=template)
        ingestion.ingest_workbook(
            batch, build_xlsx(rows, headers=HEADERS + [SELLER_COLUMN]))
        ingestion.consolidate_batch(batch)
        return {row.policy.policy_no: row.policy
                for row in batch.rows.select_related('policy')
                if row.policy_id}

    def lines(self, record):
        split = models.PolicySplit.objects.get(commission_record=record)
        return split, sorted(
            ((ln.member.code if ln.member_id else 'PARTNER'), ln.amount)
            for ln in split.lines.all())

    def test_a_mapped_column_carries_the_seller_into_the_split(self):
        policies = self.ingest([policy_row('E2E-1', 1003.0),
                                policy_row('E2E-2', ' 1002 '),
                                policy_row('E2E-3', None),
                                policy_row('E2E-4', '9999')])
        self.assertEqual(sorted(policies),
                         ['E2E-1', 'E2E-2', 'E2E-3', 'E2E-4'])
        self.assertEqual(
            policies['E2E-1'].product_attributes[hier_split.SELLER_ATTRIBUTE],
            '1003')
        records = {no: make_calc_record(p, net_payable='1000.00',
                                        gross_referral='1000.00')
                   for no, p in policies.items()}
        counts = hier_split.run(self.partner, JUL, self.ops)
        self.assertEqual((counts['estimated'], counts['hold']), (2, 2))

        split, lines = self.lines(records['E2E-1'])
        self.assertEqual(split.status, models.SplitStatus.ESTIMATED)
        self.assertEqual(lines, [('1001', D('100.00')), ('1002', D('200.00')),
                                 ('1003', D('400.00')),
                                 ('PARTNER', D('300.00'))])
        # Sold by level 2: nobody at level 3, the rule sends it to the
        # partner (her answer of 2026-12-14, D-100).
        split, lines = self.lines(records['E2E-2'])
        self.assertEqual(lines, [('1001', D('100.00')), ('1002', D('200.00')),
                                 ('PARTNER', D('300.00')),
                                 ('PARTNER', D('400.00'))])
        self.assertEqual(sum(a for _c, a in lines), D('1000.00'))

        split, _lines = self.lines(records['E2E-3'])
        self.assertEqual((split.status, split.hold_code),
                         (models.SplitStatus.HOLD,
                          models.SplitHoldCode.NO_SELLER))
        split, _lines = self.lines(records['E2E-4'])
        self.assertEqual((split.status, split.hold_code),
                         (models.SplitStatus.HOLD,
                          models.SplitHoldCode.SELLER_UNKNOWN))
        # The partner's own payout is untouched by a held split.
        for record in records.values():
            record.refresh_from_db()
            self.assertEqual(record.gross_referral, D('1000.00'))

    def test_an_unmapped_column_holds_every_split_with_the_reason(self):
        """The file carries the column but the layout does not map it: no
        guess from a header that merely looks right."""
        policies = self.ingest([policy_row('E2E-9', 1003.0)],
                               map_seller=False)
        policy = policies['E2E-9']
        self.assertNotIn(hier_split.SELLER_ATTRIBUTE,
                         policy.product_attributes or {})
        record = make_calc_record(policy, net_payable='1000.00',
                                  gross_referral='1000.00')
        counts = hier_split.run(self.partner, JUL, self.ops)
        self.assertEqual((counts['estimated'], counts['hold']), (0, 1))
        split, _lines = self.lines(record)
        self.assertEqual(split.hold_code, models.SplitHoldCode.NO_SELLER)

    def test_mapping_the_column_later_releases_the_held_split(self):
        """Fix the layout, upload the file again, run again: the hold goes."""
        policies = self.ingest([policy_row('E2E-9', 1003.0)],
                               map_seller=False)
        record = make_calc_record(policies['E2E-9'], net_payable='1000.00',
                                  gross_referral='1000.00')
        hier_split.run(self.partner, JUL, self.ops)
        policy = policies['E2E-9']
        policy.product_attributes = dict(
            policy.product_attributes or {},
            **{hier_split.SELLER_ATTRIBUTE: '1003'})
        policy.save()
        counts = hier_split.run(self.partner, JUL, self.ops)
        self.assertEqual((counts['estimated'], counts['hold']), (1, 0))
        split, lines = self.lines(record)
        self.assertEqual(split.status, models.SplitStatus.ESTIMATED)
        self.assertEqual(lines[-1], ('PARTNER', D('300.00')))
        self.assertEqual(date(2026, 7, 15), policy.issue_date)
