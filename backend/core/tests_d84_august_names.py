"""D-84 (2026-10-07) - the two SME names the August file is the first to
carry are DECLARED, so `map_grid_names` applies them and a book re-load
keeps them.

Both are answers already on record, not new questions:
  * Shriram on SME is Category A (Pooja 2026-08-11, answer 23, "Cat A.
    added in new grid attached." - the sentence D-18 applied for IndusInd);
  * ICICI Lombard "Burglary Insurance" takes the BURGLARY row (her
    2026-08-12 rule: the sub-line is what the Type of policy column says).

Declaration only - no rate, no money. What is NOT declared matters as much:
a Shriram SME policy still holds until its sub-line is named, and Shriram
MOTOR stays unpaired (the 70% book's own list omits it).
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

    def test_no_shriram_sub_line_is_guessed(self):
        """Its one August policy reads 'Fire and burglary Insurance' - no
        row carries that name, so it holds until finance names the row."""
        self.assertEqual(
            [p for p in grid_name_maps.pairs_for(S)
             if p.table == 'sme_sub_line_map' and p.source_key == SHRIRAM],
            [])

    def test_shriram_motor_stays_unpaired(self):
        """The SME answer says nothing about motor: the 70% motor book's own
        category list omits Shriram, and one table serves both slabs."""
        self.assertEqual(
            [p for p in grid_name_maps.pairs_for(M) if p.source_key == SHRIRAM],
            [])
