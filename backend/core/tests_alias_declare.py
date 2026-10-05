"""ALIAS-DECLARE-1 (s106): an applied client answer may not exist ONLY as
audit history.

WHAT SHIPPED THIS FILE. Membership entries reach a table two ways - the
book load creates them, or a human applies one as a one-off audited act to
encode an answer the client gave. `manage.py map_grid_names` replays ONLY
what `core/grid_name_maps.py` PAIRS declares, so an alias applied and never
declared is deleted by the next book load and nothing restores it.

MEASURED on a sandbox copy of the real database, 2026-08-28
(`docs/probes/s106/book_load_loss_probe.py`, committed and re-runnable):
nine such entries existed, all of them Pooja's own answers (D-15 Fire
Preferred/Referred, D-16 Tata AIG GMC, D-18 Care Health + IndusInd are Cat
A, D-37 group PA). After a next month book load PLUS the per-month table
create the operator actually performs, all nine were gone, map_grid_names
did not bring them back, and Rs 45,162.46 of equivalent SME business
stopped pricing. Nothing pays a wrong number - the records HOLD - but a
paid-for answer leaves the platform silently, and the likeliest way anyone
notices is by re-asking a question already answered.

ALL FIXTURES HERE ARE SYNTHETIC (fake insurers, fake tokens, fake rates) -
seam (c) discipline - EXCEPT DeclaredRealPairsTests, which asserts facts
about the tracked declaration module itself and touches no rate.
"""
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from core import grid_membership, grid_name_maps, models
from core.tests_rate_resolver import MONTH, PRIOR, make_table, seed_config

H = models.ProductLine.HEALTH
S = models.ProductLine.SME


def pair(source_key='Acme Ltd', member_value='ROW_ACME',
         table='health_rate_row', product=H, attrs=None, alts=()):
    return grid_name_maps.NamePair(
        product=product, table=table, source_key=source_key,
        member_value=member_value, provenance='synthetic test pair',
        match_attrs=attrs or {}, alternatives=tuple(alts))


class AliasSignatureTests(TestCase):
    """The identity of an alias. Every part is load-bearing: a signature
    that drops one of them turns the whole gate into a funnel."""

    def test_the_value_set_is_part_of_the_identity(self):
        one = grid_membership.alias_signature('Acme', 'ROW_A', (), {})
        two = grid_membership.alias_signature('Acme', 'ROW_B', (), {})
        self.assertNotEqual(
            one, two,
            'two different tokens for one name must not share a signature - '
            'declaring one would silently cover the other')

    def test_match_attrs_are_part_of_the_identity(self):
        plain = grid_membership.alias_signature('Acme', 'ROW_A', (), {})
        attrs = grid_membership.alias_signature('Acme', 'ROW_A', (),
                                                {'type_of_policy': 'Fire'})
        self.assertNotEqual(
            plain, attrs,
            'an attr-discriminated entry is a DIFFERENT declaration from the '
            'plain one - Tata AIG maps to three SME sub-lines this way')

    def test_a_candidate_set_is_identified_by_its_whole_set(self):
        """add_alias stores a set as member_value (the smallest) plus
        alternatives, so order of declaration must not matter."""
        one = grid_membership.alias_signature('Acme', 'ROW_A', ('ROW_B',), {})
        two = grid_membership.alias_signature('Acme', 'ROW_B', ('ROW_A',), {})
        self.assertEqual(one, two)
        self.assertNotEqual(
            one, grid_membership.alias_signature('Acme', 'ROW_A', (), {}),
            'a two-row candidate set is not the same declaration as a '
            'single-row pin - the resolver prices them differently')


class UndeclaredLiveAliasTests(TestCase):
    """grid_membership.undeclared_live_aliases: what a rollover would
    silently drop."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.table = make_table(product=H, name='health_rate_row',
                                source_field='insurer',
                                entries=(('Acme', 'ROW_ACME'),))

    def _apply(self, source_key='Acme Ltd', member_value='ROW_ACME',
               attrs=None):
        return grid_membership.add_alias(
            H, 'health_rate_row', source_key, member_value, as_of=MONTH,
            note='synthetic', match_attrs=attrs)

    def test_an_applied_alias_with_no_declaration_is_reported(self):
        self._apply()
        found = grid_membership.undeclared_live_aliases(set())
        self.assertEqual(len(found), 1, found)
        self.assertEqual(found[0][0], 'health_rate_row')
        self.assertEqual(found[0][2], 'Acme Ltd')
        self.assertEqual(found[0][3], 'ROW_ACME')

    def test_a_declared_alias_is_not_reported(self):
        self._apply()
        declared = grid_membership.declared_signatures([pair()])
        self.assertEqual(grid_membership.undeclared_live_aliases(declared),
                         [])

    def test_a_book_created_entry_is_never_reported(self):
        """The book brings its own rows back next month, so they need no
        declaration. Only what a HUMAN applied has no other way home."""
        self.assertEqual(self.table.entries.count(), 1)
        self.assertEqual(grid_membership.undeclared_live_aliases(set()), [],
                         'the book row "Acme" was created by the loader, not '
                         'applied by a human - flagging it would drown the '
                         'real finding in every book row there is')

    def test_an_alias_in_an_archived_table_is_not_reported(self):
        """History that is already superseded cannot be lost again."""
        self._apply()
        self.table.is_archived = True
        self.table.save(update_fields=['is_archived'])
        self.assertEqual(grid_membership.undeclared_live_aliases(set()), [])

    def test_declaring_one_token_does_not_cover_a_second_for_one_name(self):
        """THE FUNNEL THIS GATE MUST NOT BE. One source_key legitimately
        maps to several tokens by match_attrs - Tata AIG maps to three SME
        sub-lines. A check keyed on the name alone would call all three
        declared as soon as ONE was, which is exactly the shape of the
        defect being fixed."""
        self._apply(member_value='ROW_ACME',
                    attrs={'type_of_policy': 'Fire'})
        models.MembershipEntry.objects.create(table=self.table,
                                              source_key='Other',
                                              member_value='ROW_OTHER')
        self._apply(source_key='Acme Ltd', member_value='ROW_OTHER',
                    attrs={'type_of_policy': 'Burglary'})
        declared = grid_membership.declared_signatures(
            [pair(member_value='ROW_ACME',
                  attrs={'type_of_policy': 'Fire'})])
        found = grid_membership.undeclared_live_aliases(declared)
        self.assertEqual([r[3] for r in found], ['ROW_OTHER'],
                         'declaring the Fire row must NOT silently cover the '
                         'Burglary row for the same insurer')


class CheckAliasDeclarationsCommandTests(TestCase):
    """The gate command's verdicts. Exit codes are the contract - preship
    reads them."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.table = make_table(product=H, name='health_rate_row',
                                source_field='insurer',
                                entries=(('Acme', 'ROW_ACME'),))

    def _run(self, pairs):
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS', pairs):
            try:
                call_command('check_alias_declarations', stdout=out,
                             stderr=out)
            except SystemExit as exc:
                return int(exc.code or 0), out.getvalue()
        return 0, out.getvalue()

    def test_no_alias_acts_at_all_is_exit_2_not_a_pass(self):
        """0 undeclared out of 0 is not evidence. GATE-TRUTH-1's lesson,
        applied to this gate at birth rather than after it lies once."""
        code, text = self._run([])
        self.assertEqual(code, 2, text)
        self.assertIn('nothing to check', text)

    def test_an_undeclared_alias_fails_and_names_it(self):
        grid_membership.add_alias(H, 'health_rate_row', 'Acme Ltd',
                                  'ROW_ACME', as_of=MONTH)
        code, text = self._run([])
        self.assertEqual(code, 1, text)
        self.assertIn('Acme Ltd', text)
        self.assertIn('grid_name_maps', text)

    def test_a_declared_alias_passes(self):
        grid_membership.add_alias(H, 'health_rate_row', 'Acme Ltd',
                                  'ROW_ACME', as_of=MONTH)
        code, text = self._run([pair()])
        self.assertEqual(code, 0, text)


class MapGridNamesRefusesUndeclaredTests(TestCase):
    """--apply is the moment this database is meant to be brought up to
    what is declared. If something live is still undeclared afterwards,
    the command must say so rather than print a clean 'Applied: N'."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.table = make_table(product=H, name='health_rate_row',
                                source_field='insurer',
                                entries=(('Acme', 'ROW_ACME'),
                                         ('Other', 'ROW_OTHER')))

    def test_apply_fails_when_a_live_alias_is_undeclared(self):
        grid_membership.add_alias(H, 'health_rate_row', 'Undeclared Ltd',
                                  'ROW_OTHER', as_of=MONTH)
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS', [pair()]):
            with self.assertRaises(CommandError) as caught:
                call_command('map_grid_names', month=MONTH.isoformat(),
                             apply=True, stdout=out, stderr=out)
        message = str(caught.exception)
        self.assertIn('NOT declared', message)
        # The operator must be told WHICH answer is at risk, not just that
        # one is - a count alone sends them hunting through the database.
        self.assertIn('Undeclared Ltd', message)
        self.assertIn('ROW_OTHER', message)
        # The pairs that DID apply still applied: the write was correct,
        # only the operator's confidence in it was not.
        self.assertIn('Applied: 1 added', out.getvalue())

    def test_apply_succeeds_when_everything_live_is_declared(self):
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS', [pair()]):
            call_command('map_grid_names', month=MONTH.isoformat(),
                         apply=True, stdout=out, stderr=out)
        self.assertIn('Applied: 1 added', out.getvalue())

    def test_a_dry_run_stays_a_pure_read_even_with_undeclared_aliases(self):
        grid_membership.add_alias(H, 'health_rate_row', 'Undeclared Ltd',
                                  'ROW_OTHER', as_of=MONTH)
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS', [pair()]):
            call_command('map_grid_names', month=MONTH.isoformat(),
                         stdout=out, stderr=out)
        self.assertIn('would add', out.getvalue())


class DeclaredRealPairsTests(TestCase):
    """The nine pairs this sprint declared, asserted against the tracked
    module. These are the client's OWN answers; if any drops out of PAIRS
    it stops surviving a book load, which is how the answer disappears.

    No rate, no money, no real premium here - only that the declaration
    exists and carries the shape the live table actually uses."""

    NINE = (
        ('sme_insurer_category', 'Care Health Insurance Ltd', 'CAT_A', {}),
        ('sme_insurer_category', 'IndusInd General Insurance', 'CAT_A', {}),
        ('sme_sub_line_map',
         'ICICI Lombard General Insurance Company Limited',
         'FIRE_PREFERRED_REFERRED', {'type_of_policy': 'Fire Insurance'}),
        ('sme_sub_line_map',
         'ICICI Lombard General Insurance Company Limited', 'LIABILITY_ALL',
         {'type_of_policy': 'Professional Indemnity'}),
        ('sme_sub_line_map', 'IndusInd General Insurance', 'BURGLARY',
         {'type_of_policy': 'Burglary Insurance'}),
        ('sme_sub_line_map', 'IndusInd General Insurance',
         'FIRE_PREFERRED_REFERRED', {'type_of_policy': 'Fire Insurance'}),
        ('sme_sub_line_map',
         'Tata AIG General Insurance Company Limited',
         'FIRE_PREFERRED_REFERRED', {'type_of_policy': 'Fire Insurance'}),
        ('sme_sub_line_map',
         'Tata AIG General Insurance Company Limited', 'GMC_GPA_GTLI',
         {'type_of_policy': 'Group Personal Accident'}),
        ('sme_sub_line_map',
         'Tata AIG General Insurance Company Limited', 'TATA_AIG_GMC',
         {'type_of_policy': 'Group Mediclaim'}),
    )

    def test_all_nine_client_answers_are_declared(self):
        declared = grid_membership.declared_signatures(grid_name_maps.PAIRS)
        missing = []
        for table, source_key, member_value, attrs in self.NINE:
            # PRODUCT is part of the key (s106 follow-on 5): all nine are
            # SME. Without it a declaration for another product would
            # silently vouch for these.
            key = ((str(S), table, source_key)
                   + grid_membership.alias_signature(source_key,
                                                     member_value, (),
                                                     attrs))
            if key not in declared:
                missing.append('%s: %s -> %s %s'
                               % (table, source_key, member_value, attrs))
        self.assertEqual(
            missing, [],
            'these client answers are applied to the live tables but not '
            'declared, so the next book load deletes them and '
            'map_grid_names does not restore them:\n  '
            + '\n  '.join(missing))

    def test_every_declared_sme_sub_line_pair_carries_its_discriminator(self):
        """The live table keys on 'insurer' and decides the row by the
        typed type_of_policy. A sub-line pair without that attribute would
        map one insurer to one row for ALL its business."""
        for p in grid_name_maps.pairs_for(S):
            if p.table != 'sme_sub_line_map':
                continue
            self.assertIn(
                'type_of_policy', p.match_attrs,
                '%s -> %s has no type_of_policy discriminator; it would '
                'claim every policy from that insurer'
                % (p.source_key, p.member_value))

    def test_every_declared_pair_states_why_it_exists(self):
        for p in grid_name_maps.PAIRS:
            self.assertTrue(
                (p.provenance or '').strip(),
                '%s / %s: %s -> %s carries no provenance - the human '
                'reviewing the dry-run must see WHY without opening the '
                'module' % (p.product, p.table, p.source_key,
                            p.member_value))


class GateFalseGreenTests(TestCase):
    """Two false-GREEN axes found by an independent adversarial sweep of
    this session's own work (s106 follow-on 5), each reproduced here before
    it was fixed. A gate is only worth its green if it can go red for the
    right reasons - and these are the reasons it could not."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.health = make_table(product=H, name='health_rate_row',
                                 source_field='insurer',
                                 entries=(('Acme', 'ROW_ACME'),))

    def test_a_pair_for_one_product_does_not_cover_another_product(self):
        """MembershipTable is unique per (product, name, month), so two
        products may legitimately hold a table of the SAME name. The alias
        identity therefore has to include the product - without it, a
        HEALTH declaration silently vouches for a LIFE alias nobody
        declared, and the gate reports green while a client answer is one
        book load from vanishing."""
        life = make_table(product=models.ProductLine.LIFE,
                          name='health_rate_row', source_field='insurer',
                          entries=(('Acme', 'ROW_ACME'),))
        grid_membership.add_alias(models.ProductLine.LIFE,
                                  'health_rate_row', 'Acme Ltd', 'ROW_ACME',
                                  as_of=MONTH, note='synthetic LIFE alias')
        self.assertEqual(life.entries.count(), 2)
        declared = grid_membership.declared_signatures([pair(product=H)])
        found = grid_membership.undeclared_live_aliases(declared)
        self.assertEqual(
            [r[2] for r in found], ['Acme Ltd'],
            'the LIFE alias is undeclared - a HEALTH pair for the same '
            'table name and key must not cover it')

    def test_apply_still_refuses_when_the_product_has_no_declared_pairs(self):
        """The check used to sit after the apply, and the command returns
        EARLY when the chosen product has no pairs at all. So the one
        command an operator runs to bring a database up to date reported
        success, exit 0, with an undeclared client answer live - precisely
        where scope was narrowed to an unmapped product (MOTOR, LIFE)."""
        grid_membership.add_alias(H, 'health_rate_row', 'Undeclared Ltd',
                                  'ROW_ACME', as_of=MONTH)
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS', [pair()]):
            with self.assertRaises(CommandError) as caught:
                call_command('map_grid_names', month=MONTH.isoformat(),
                             product=models.ProductLine.MOTOR, apply=True,
                             stdout=out, stderr=out)
        self.assertIn('Undeclared Ltd', str(caught.exception))


class DeclaredS112PairsTests(TestCase):
    """D-73 (Pooja 2026-10-05): the two SME lines she confirmed are
    DECLARED, so a book re-load keeps them and map_grid_names applies them.
    Declaration only - no rate, no money."""

    TWO = (
        ('Tata AIG General Insurance Company Limited', 'LIABILITY_ALL',
         {'type_of_policy': 'Workman Insurance'}),
        ('ICICI Lombard General Insurance Company Limited', 'GMC_GPA_GTLI',
         {'type_of_policy': 'Group Mediclaim'}),
    )

    def test_both_answers_are_declared_on_the_sub_line_map(self):
        declared = grid_membership.declared_signatures(grid_name_maps.PAIRS)
        for source_key, member_value, attrs in self.TWO:
            key = ((str(S), 'sme_sub_line_map', source_key)
                   + grid_membership.alias_signature(
                       source_key, member_value, (), attrs))
            self.assertIn(key, declared, '%s %s' % (source_key, attrs))

    def test_tata_group_mediclaim_stays_on_its_own_line(self):
        # The exception she restated: Tata AIG's Group Mediclaim is NOT
        # moved onto the shared GMC / GPA / GTLI line by the new pair.
        rows = [p for p in grid_name_maps.pairs_for(S)
                if p.table == 'sme_sub_line_map'
                and p.match_attrs.get('type_of_policy') == 'Group Mediclaim']
        by_insurer = {p.source_key: p.member_value for p in rows}
        self.assertEqual(
            by_insurer.get('Tata AIG General Insurance Company Limited'),
            'TATA_AIG_GMC')
        self.assertEqual(
            by_insurer.get('ICICI Lombard General Insurance Company '
                           'Limited'), 'GMC_GPA_GTLI')
