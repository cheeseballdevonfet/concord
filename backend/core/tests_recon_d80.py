"""D-80 (Pooja, 2026-10-06) - which statement column the margin check reads,
per insurer.

Her answer, item 9, verbatim per insurer: Care "all 3", Go Digit "IRDA",
Aditya Birla "Base", IFFCO "both", Magma "both", Raheja "both". Concord read
the TOTAL for all six, so two declarations change: Go Digit to the IRDA
amount and Aditya Birla Health to the base commission. The other four stay
on the column that already carries everything she listed.

The margin check flags a payout that is as much as, or more than, what the
insurer paid. Counting LESS as received can only add holds - it never
changes a payout figure (the engine prices from the grid).

The declarations are the single source; the database rows are written from
them (scripts/recon_apply_mappings.py, scripts/s112_d80_base_columns.py).
"""
from django.test import SimpleTestCase

from core import recon, recon_statement_maps

LAYOUTS = recon_statement_maps.STATEMENT_LAYOUTS


def _incoming(layout):
    return LAYOUTS[layout]['column_map']['incoming_commission']


class TheTwoThatMoveToTheBase(SimpleTestCase):
    def test_go_digit_reads_the_irda_amount_only(self):
        self.assertEqual(_incoming('GO_DIGIT'), 'IRDA_AMT')

    def test_aditya_birla_health_reads_the_base_commission_only(self):
        self.assertEqual(_incoming('ABHI_JULY'), 'Base Commission Amt')
        self.assertEqual(LAYOUTS['ABHI_JULY']['insurer'],
                         'Aditya Birla Health Insurance Company Limited')

    def test_nothing_else_about_the_two_layouts_moved(self):
        self.assertEqual(LAYOUTS['GO_DIGIT']['column_map'], {
            'policy_no': 'policy_number', 'premium': 'net_premium',
            'incoming_commission': 'IRDA_AMT'})
        self.assertEqual(LAYOUTS['ABHI_JULY']['column_map'], {
            'policy_no': 'Policy Number', 'premium': 'Gross Premium',
            'incoming_commission': 'Base Commission Amt'})


class TheFourThatStayOnTheTotal(SimpleTestCase):
    def test_each_still_reads_the_column_that_carries_all_she_listed(self):
        self.assertEqual(_incoming('CARE_HEALTH'), 'Total Amount')
        self.assertEqual(_incoming('IFFCO_TOKIO'), 'Total Eligible')
        self.assertEqual(_incoming('MAGMA_HDI'), 'Sum of Total Commission')
        # Raheja's 'Paid Reward' is the total paid, base included (measured
        # s109) - adding COMMISSION to it would count the base twice.
        self.assertEqual(_incoming('RAHEJA_QBE'), 'Paid Reward')


class TheDeclarationsStayWellFormed(SimpleTestCase):
    def test_every_key_is_a_canonical_statement_column(self):
        for name in ('GO_DIGIT', 'ABHI_JULY'):
            for key in LAYOUTS[name]['column_map']:
                self.assertIn(key, recon.MIS_COLUMNS, (name, key))
