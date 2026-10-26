"""PARTNER-CODE-NAME-1: "<name> (<code>)" resolves to the partner both
halves name.

The client's September file wrote partners the way Concord's own picker
shows them - the name, then the partner code in brackets ("Prithvi Money
IMF Pvt. Ltd (Prithvi)") - and every such row held as an unknown name.
The rule: when neither the whole spelling nor an alias matches, the bracket
must be a partner's own code AND the name before it that same partner's
name or alias. Anything less stays unresolved.

Fixtures are SYNTHETIC.
"""
from django.test import TestCase

from core import ingestion, models
from core.tests_ingestion import row, seed_insurer, seed_partner, stage


class NameCodeTests(TestCase):

    def setUp(self):
        self.prithvi = seed_partner('Prithvi Money IMF Pvt. Ltd',
                                    aliases=('Prithvi Money',),
                                    partner_code='Prithvi')
        self.jito = seed_partner('Insurance JITO', partner_code='VICTRY')

    def r(self, raw):
        return ingestion.resolve_partner_detail(raw)

    def test_name_and_its_own_code_resolve(self):
        self.assertEqual(self.r('Prithvi Money IMF Pvt. Ltd (Prithvi)'),
                         (self.prithvi, 'name_code'))
        self.assertEqual(self.r('Insurance JITO (VICTRY)'), (self.jito, 'name_code'))

    def test_case_and_spacing_do_not_matter(self):
        self.assertEqual(self.r('  insurance jito   (victry) '), (self.jito, 'name_code'))
        self.assertEqual(self.r('Insurance JITO(VICTRY)'), (self.jito, 'name_code'))

    def test_an_alias_with_the_partners_own_code_resolves(self):
        self.assertEqual(self.r('Prithvi Money (Prithvi)'), (self.prithvi, 'name_code'))

    def test_one_partners_name_beside_anothers_code_stays_unresolved(self):
        self.assertEqual(self.r('Insurance JITO (Prithvi)'), (None, ''))

    def test_an_unknown_code_or_an_unknown_name_stays_unresolved(self):
        self.assertEqual(self.r('Insurance JITO (JITO)'), (None, ''))
        self.assertEqual(self.r('Shubham Investments (Shubham)'), (None, ''))
        self.assertEqual(self.r('(VICTRY)'), (None, ''))

    def test_a_partner_with_no_code_is_not_matched_by_a_bracket(self):
        seed_partner('Plain Partner')
        self.assertEqual(self.r('Plain Partner (PLAIN)'), (None, ''))

    def test_an_exact_name_or_alias_still_wins_first(self):
        self.assertEqual(self.r('Prithvi Money IMF Pvt. Ltd'), (self.prithvi, 'name'))
        models.PartnerAlias.objects.create(partner=self.jito,
                                           raw_name='Insurance JITO (VICTRY)')
        self.assertEqual(self.r('Insurance JITO (VICTRY)'), (self.jito, 'alias'))

    def test_a_staged_row_resolves_and_is_valid(self):
        seed_insurer('Acme General Insurance Ltd')
        batch = stage([row('POL-9', partner='Prithvi Money IMF Pvt. Ltd (Prithvi)'),
                       row('POL-8', partner='Insurance JITO (Prithvi)')])
        good = batch.rows.get(policy_no='POL-9')
        bad = batch.rows.get(policy_no='POL-8')
        self.assertEqual(good.status, models.IngestionRowStatus.VALID)
        self.assertEqual(good.resolved_partner, self.prithvi)
        self.assertEqual(bad.status, models.IngestionRowStatus.HELD)
        self.assertIn('Unresolved partner', bad.reason)
