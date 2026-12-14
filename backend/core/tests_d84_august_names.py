"""D-84 (2026-10-07) - the two SME names the August file is the first to
carry are DECLARED, so `map_grid_names` applies them and a book re-load
keeps them.

Both are answers already on record, not new questions:
  * Shriram on SME is Category A (Pooja 2026-08-11, answer 23, "Cat A.
    added in new grid attached." - the sentence D-18 applied for IndusInd);
  * ICICI Lombard "Burglary Insurance" takes the BURGLARY row (her
    2026-08-12 rule: the sub-line is what the Type of policy column says).

Declaration only - no rate, no money.

RECALIBRATED 2026-10-08 (D-86): the two tests that pinned what was NOT yet
declared - no Shriram SME sub-line, no Shriram motor category - asserted
questions that were open on 2026-10-07 and that finance answered the next
day ("Fire row? yes"; "Cat A (added in new grids)"). They now assert the
answers; tests_d86_august_answers carries the full set.
"""
from django.test import TestCase

from core import grid_membership, grid_name_maps, models

S = models.ProductLine.SME
M = models.ProductLine.MOTOR
SHRIRAM = 'Shriram General Insurance Company Limited'
ICICI = 'ICICI Lombard General Insurance Company Limited'


def declared_key(product, table, source_key, member_value, attrs=None):
    return ((str(product), table, source_key)
            + grid_membership.alias_signature(
                source_key, member_value, (), attrs or {}))


class DeclaredD84PairsTests(TestCase):
    def setUp(self):
        self.declared = grid_membership.declared_signatures(
            grid_name_maps.PAIRS)

    def test_shriram_is_sme_category_a(self):
        self.assertIn(
            declared_key(S, 'sme_insurer_category', SHRIRAM, 'CAT_A'),
            self.declared)

    def test_icici_burglary_takes_the_burglary_row(self):
        self.assertIn(
            declared_key(S, 'sme_sub_line_map', ICICI, 'BURGLARY',
                         {'type_of_policy': 'Burglary Insurance'}),
            self.declared)

    def test_the_icici_pairs_already_declared_are_untouched(self):
        rows = {p.match_attrs.get('type_of_policy'): p.member_value
                for p in grid_name_maps.pairs_for(S)
                if p.table == 'sme_sub_line_map' and p.source_key == ICICI}
        self.assertEqual(rows, {
            'Fire Insurance': 'FIRE_PREFERRED_REFERRED',
            'Professional Indemnity': 'LIABILITY_ALL',
            'Group Mediclaim': 'GMC_GPA_GTLI',
            'Burglary Insurance': 'BURGLARY'})

    def test_shriram_sub_line_is_only_the_one_finance_named(self):
        """RECALIBRATED 2026-10-08 (D-86). Its one August policy reads 'Fire
        and burglary Insurance'; that held until finance named the row
        (Fire), and nothing else of Shriram's is paired."""
        self.assertEqual(
            [(p.match_attrs, p.member_value)
             for p in grid_name_maps.pairs_for(S)
             if p.table == 'sme_sub_line_map' and p.source_key == SHRIRAM],
            [({'type_of_policy': 'Fire and burglary Insurance'},
              'FIRE_PREFERRED_REFERRED')])

    def test_shriram_motor_is_paired_only_by_its_own_answer(self):
        """RECALIBRATED 2026-10-08 (D-86). The SME answer said nothing about
        motor, so motor stayed unpaired until finance answered it for the
        Regular book too: exactly one pair, Cat A, carrying her words."""
        pairs = [p for p in grid_name_maps.pairs_for(M)
                 if p.source_key == SHRIRAM]
        # RECALIBRATED 2026-12-15 (VOLUME-GRIDS-1): the volume motor
        # sheet lists Shriram in its OWN Cat A list, so the volume grid's
        # own table carries a second pair - on the sheet's word, not on
        # the SME answer. The standard grid still has exactly the one.
        self.assertEqual([(p.table, p.member_value) for p in pairs],
                         [('motor_insurer_category', 'CAT_A'),
                          ('motor_volume_category', 'CAT_A')])
        self.assertIn('Cat A (added in new grids)', pairs[0].provenance)
        self.assertIn('volume motor sheet lists', pairs[1].provenance)
