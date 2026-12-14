"""RUN-SITE mapping-layer tests (docs/SPRINT_RUN_SITE_PLAN.md).

S-0 PINS (GREEN-AT-BIRTH, deliberately NOT a RED - see the brief): the
canonical-name -> grid-token gap the s62 BLESS scoped out, as executable
evidence. The resolver matches str(policy value) BYTE-EXACT against
MembershipEntry.source_key (rate_resolver._membership_lookup), and the
book-loaded entries carry the books' own short spellings - so a policy
carrying the insurer master's CANONICAL name (or a real-world plan
spelling) holds in each family. S-2 adds alias entries in-fixture and
flips these same shapes to RESOLVED.

ALL FIXTURES ARE SYNTHETIC: fake insurers ('Acme ...'), fake tokens
(ROW_ACME), fake rates. No real name, no real rate (seam (c) discipline).
"""
from datetime import date
from decimal import Decimal
from io import StringIO
from unittest import mock

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from core import models, rate_resolver
from core.tests_rate_resolver import (
    MONTH, PRIOR, make_cell, make_dim, make_partner, make_policy, make_slab,
    make_table, make_version, seed_config)

H = models.ProductLine.HEALTH
L = models.ProductLine.LIFE
S = models.ProductLine.SME
T = models.ProductLine.TRAVEL
HC = models.ResolveHoldCategory
MEMBER = models.DimensionMatchKind.MEMBERSHIP
SCOPE = models.DimensionMatchKind.SCOPE


class MappingGapPins(TestCase):
    """S-0: one pin per mapping family. Each mirrors the REAL loaded shape
    (dimension kinds, source_refs, table names - grid_parse_specs.py) with
    synthetic values: the membership table carries the BOOK spelling, the
    policy carries the CANONICAL master spelling, and the resolve HOLDs
    with the exact category the brief names."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.slab = make_slab()
        self.partner = make_partner(slab=self.slab)

    def _hold(self, policy):
        res = rate_resolver.resolve_rate(policy)
        self.assertTrue(res.is_hold,
                        'expected the mapping-gap HOLD, got %s' % (res,))
        self.assertIsNone(res.rate, 'a HOLD never carries a rate')
        return res

    def test_health_canonical_name_misses_book_row_spelling(self):
        version = make_version(product=H, slab=self.slab)
        make_dim(product=H, name='rate_row', kind=MEMBER,
                 source_ref='health_rate_row', weight=4)
        make_dim(product=H, name='business_type',
                 source_ref='business_type', weight=1, required=True)
        make_table(product=H, name='health_rate_row',
                   source_field='insurer', entries=(('Acme', 'ROW_ACME'),))
        make_cell(version, {'rate_row': 'ROW_ACME',
                            'business_type': 'FRESH'}, '10')
        policy = make_policy(
            self.partner, product=H,
            insurer='Acme Health Insurance Company Ltd', plan_type='Fresh')
        res = self._hold(policy)
        self.assertEqual(res.hold_category, HC.MEMBERSHIP)
        self.assertIn('no membership entry', res.hold_reason)

    def test_travel_canonical_name_misses_allowlist_spelling(self):
        version = make_version(product=T, slab=self.slab)
        make_dim(product=T, name='insurer_allowed', kind=MEMBER,
                 source_ref='travel_insurer_allowlist', weight=1,
                 required=True)
        make_table(product=T, name='travel_insurer_allowlist',
                   source_field='insurer',
                   entries=(('Acme Trav', 'ALLOWED'),))
        make_cell(version, {'insurer_allowed': 'ALLOWED'}, '9')
        policy = make_policy(
            self.partner, product=T,
            insurer='Acme Travel Insurance Company Ltd', plan_type='Fresh')
        res = self._hold(policy)
        self.assertEqual(res.hold_category, HC.MEMBERSHIP)
        self.assertIn('required dimension insurer_allowed', res.hold_reason)

    def test_life_real_plan_spelling_misses_book_alias(self):
        version = make_version(product=L, slab=self.slab)
        make_dim(product=L, name='life_plan_key', kind=MEMBER,
                 source_ref='life_plan_alias', weight=4)
        make_dim(product=L, name='business_type',
                 source_ref='business_type', weight=1, required=True)
        make_table(product=L, name='life_plan_alias',
                   source_field='plan_name',
                   entries=(('Acme Term Plan', 'ACME_TERM'),))
        make_cell(version, {'life_plan_key': 'ACME_TERM',
                            'business_type': 'FRESH'}, '11')
        policy = make_policy(
            self.partner, product=L, insurer='Acme Life Insurance Ltd',
            plan_type='Fresh',
            attrs={'plan_name': 'Acme Smart Protect Gold'})
        res = self._hold(policy)
        self.assertEqual(res.hold_category, HC.MEMBERSHIP)
        self.assertIn('no membership entry', res.hold_reason)

    def test_sme_unmapped_segment_and_category_hold(self):
        version = make_version(product=S, slab=self.slab)
        make_dim(product=S, name='category', kind=SCOPE,
                 source_ref='sme_insurer_category', weight=3,
                 group_weight=1)
        make_dim(product=S, name='sub_line',
                 source_ref='sme_sub_line', weight=2)
        make_table(product=S, name='sme_insurer_category',
                   source_field='insurer',
                   entries=(('Acme Gen', 'CAT_A'),))
        make_cell(version, {'category': 'CAT_A', 'sub_line': 'FIRE_X'},
                  '7')
        policy = make_policy(
            self.partner, product=S,
            insurer='Acme General Insurance Company Ltd',
            plan_type='Fresh', segment='Fire')
        res = self._hold(policy)
        self.assertEqual(res.hold_category, HC.MEMBERSHIP)
        self.assertIn('no cell is fully derivable', res.hold_reason)


class AliasServiceTests(TestCase):
    """S-2: grid_membership.add_alias / create_mapping_table - the
    canonical-name -> grid-token mapping written as versioned+audited
    MembershipEntry DATA. Synthetic fixtures throughout."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.slab = make_slab()
        self.partner = make_partner(slab=self.slab)

    # -- the S-0 pins flip to RESOLVED once the alias lands --------------

    def _health_fixture(self):
        version = make_version(product=H, slab=self.slab)
        make_dim(product=H, name='rate_row', kind=MEMBER,
                 source_ref='health_rate_row', weight=4)
        make_dim(product=H, name='business_type',
                 source_ref='business_type', weight=1, required=True)
        make_table(product=H, name='health_rate_row',
                   source_field='insurer', entries=(('Acme', 'ROW_ACME'),))
        make_cell(version, {'rate_row': 'ROW_ACME',
                            'business_type': 'FRESH'}, '10')
        return make_policy(
            self.partner, product=H,
            insurer='Acme Health Insurance Company Ltd', plan_type='Fresh')

    def test_alias_flips_health_pin_to_resolved(self):
        from core import grid_membership
        policy = self._health_fixture()
        result = grid_membership.add_alias(
            H, 'health_rate_row', 'Acme Health Insurance Company Ltd',
            'ROW_ACME', as_of=MONTH, note='synthetic test alias')
        self.assertTrue(result.created)
        res = rate_resolver.resolve_rate(policy)
        self.assertFalse(res.is_hold, res.hold_reason)
        self.assertEqual(res.rate, Decimal('10'))

    def test_alias_flips_travel_required_dim_to_resolved(self):
        from core import grid_membership
        version = make_version(product=T, slab=self.slab)
        make_dim(product=T, name='insurer_allowed', kind=MEMBER,
                 source_ref='travel_insurer_allowlist', weight=1,
                 required=True)
        make_table(product=T, name='travel_insurer_allowlist',
                   source_field='insurer',
                   entries=(('Acme Trav', 'ALLOWED'),))
        make_cell(version, {'insurer_allowed': 'ALLOWED'}, '9')
        policy = make_policy(
            self.partner, product=T,
            insurer='Acme Travel Insurance Company Ltd', plan_type='Fresh')
        grid_membership.add_alias(
            T, 'travel_insurer_allowlist',
            'Acme Travel Insurance Company Ltd', 'ALLOWED', as_of=MONTH)
        res = rate_resolver.resolve_rate(policy)
        self.assertFalse(res.is_hold, res.hold_reason)
        self.assertEqual(res.rate, Decimal('9'))

    def test_alias_flips_life_plan_spelling_to_resolved(self):
        from core import grid_membership
        version = make_version(product=L, slab=self.slab)
        make_dim(product=L, name='life_plan_key', kind=MEMBER,
                 source_ref='life_plan_alias', weight=4)
        make_dim(product=L, name='business_type',
                 source_ref='business_type', weight=1, required=True)
        make_table(product=L, name='life_plan_alias',
                   source_field='plan_name',
                   entries=(('Acme Term Plan', 'ACME_TERM'),))
        make_cell(version, {'life_plan_key': 'ACME_TERM',
                            'business_type': 'FRESH'}, '11')
        policy = make_policy(
            self.partner, product=L, insurer='Acme Life Insurance Ltd',
            plan_type='Fresh',
            attrs={'plan_name': 'Acme Smart Protect Gold'})
        grid_membership.add_alias(
            L, 'life_plan_alias', 'Acme Smart Protect Gold', 'ACME_TERM',
            as_of=MONTH)
        res = rate_resolver.resolve_rate(policy)
        self.assertFalse(res.is_hold, res.hold_reason)
        self.assertEqual(res.rate, Decimal('11'))

    # -- refusal matrix (LOUD, never guessed) ----------------------------

    def test_no_active_table_refused(self):
        from core import grid_membership
        with self.assertRaisesMessage(ValueError, 'no active'):
            grid_membership.add_alias(
                H, 'health_rate_row', 'Acme Ltd', 'ROW_ACME', as_of=MONTH)

    def test_blank_inputs_refused(self):
        from core import grid_membership
        make_table(product=H, name='health_rate_row',
                   source_field='insurer', entries=(('Acme', 'ROW_ACME'),))
        for source_key, member_value in ((' ', 'ROW_ACME'), ('X', ' ')):
            with self.assertRaises(ValueError):
                grid_membership.add_alias(
                    H, 'health_rate_row', source_key, member_value,
                    as_of=MONTH)

    def test_alias_never_mints_a_new_token(self):
        from core import grid_membership
        make_table(product=H, name='health_rate_row',
                   source_field='insurer', entries=(('Acme', 'ROW_ACME'),))
        with self.assertRaisesMessage(ValueError, 'never mints'):
            grid_membership.add_alias(
                H, 'health_rate_row', 'Acme Ltd', 'ROW_UNKNOWN',
                as_of=MONTH)

    def test_alias_respects_dimension_vocab_when_present(self):
        from core import grid_membership
        dim = make_dim(product=H, name='rate_row', kind=MEMBER,
                       source_ref='health_rate_row', weight=4)
        dim.token_vocabulary = ['ROW_ACME', 'ROW_OTHER']
        dim.save(update_fields=['token_vocabulary'])
        make_table(product=H, name='health_rate_row',
                   source_field='insurer', entries=(('Acme', 'ROW_ACME'),))
        # ROW_OTHER has no entry yet but IS in the dimension vocabulary -
        # the dim is the authority when it carries one.
        result = grid_membership.add_alias(
            H, 'health_rate_row', 'Other Insurance Company Ltd',
            'ROW_OTHER', as_of=MONTH)
        self.assertTrue(result.created)

    def test_token_outside_dimension_vocab_refused(self):
        from core import grid_membership
        dim = make_dim(product=H, name='rate_row', kind=MEMBER,
                       source_ref='health_rate_row', weight=4)
        dim.token_vocabulary = ['ROW_ACME']
        dim.save(update_fields=['token_vocabulary'])
        make_table(product=H, name='health_rate_row',
                   source_field='insurer', entries=(('Acme', 'ROW_ACME'),))
        with self.assertRaisesMessage(ValueError, 'vocabulary'):
            grid_membership.add_alias(
                H, 'health_rate_row', 'Other Ltd', 'ROW_NOT_IN_VOCAB',
                as_of=MONTH)

    def test_source_key_equal_to_member_value_refused(self):
        from core import grid_membership
        make_table(product=H, name='health_rate_row',
                   source_field='insurer', entries=(('Acme', 'ROW_ACME'),))
        with self.assertRaisesMessage(ValueError, 'collision'):
            grid_membership.add_alias(
                H, 'health_rate_row', 'ROW_ACME', 'ROW_ACME', as_of=MONTH)

    def test_signature_twin_with_different_value_refused(self):
        from core import grid_membership
        make_table(product=H, name='health_rate_row',
                   source_field='insurer',
                   entries=(('Acme', 'ROW_ACME'), ('Zeta', 'ROW_ZETA')))
        grid_membership.add_alias(
            H, 'health_rate_row', 'Acme Ltd', 'ROW_ACME', as_of=MONTH)
        with self.assertRaisesMessage(ValueError, 'already maps'):
            grid_membership.add_alias(
                H, 'health_rate_row', 'Acme Ltd', 'ROW_ZETA', as_of=MONTH)

    def test_identical_pair_is_idempotent_no_op(self):
        from core import grid_membership
        make_table(product=H, name='health_rate_row',
                   source_field='insurer', entries=(('Acme', 'ROW_ACME'),))
        first = grid_membership.add_alias(
            H, 'health_rate_row', 'Acme Ltd', 'ROW_ACME', as_of=MONTH)
        audits_before = models.AuditLog.objects.filter(
            action='MEMBERSHIP_ALIAS_ADDED').count()
        again = grid_membership.add_alias(
            H, 'health_rate_row', 'Acme Ltd', 'ROW_ACME', as_of=MONTH)
        self.assertTrue(first.created)
        self.assertFalse(again.created)
        self.assertEqual(first.entry.pk, again.entry.pk)
        self.assertEqual(
            models.AuditLog.objects.filter(
                action='MEMBERSHIP_ALIAS_ADDED').count(), audits_before,
            'an idempotent no-op writes NO audit row (nothing changed)')

    def test_attr_discriminated_siblings_are_legal_and_noted(self):
        from core import grid_membership
        make_table(product=H, name='health_rate_row',
                   source_field='insurer',
                   entries=(('Acme', 'ROW_ACME'), ('Zeta', 'ROW_ZETA')))
        grid_membership.add_alias(
            H, 'health_rate_row', 'Acme Ltd', 'ROW_ACME', as_of=MONTH)
        sibling = grid_membership.add_alias(
            H, 'health_rate_row', 'Acme Ltd', 'ROW_ZETA', as_of=MONTH,
            match_attrs={'plan_family': 'special'})
        self.assertTrue(sibling.created)
        self.assertTrue(
            any('UNDECIDABLE' in n for n in sibling.notes),
            'an attr-discriminated sibling must carry the undecidable '
            'warning (attr-missing policies now hold) - got %r'
            % (sibling.notes,))

    def test_month_targeting_picks_the_in_force_table(self):
        from core import grid_membership
        old = make_table(product=H, name='health_rate_row',
                         source_field='insurer', month=PRIOR,
                         entries=(('Acme', 'ROW_ACME'),))
        new = make_table(product=H, name='health_rate_row',
                         source_field='insurer', month=MONTH,
                         entries=(('Acme', 'ROW_ACME'),))
        result = grid_membership.add_alias(
            H, 'health_rate_row', 'Acme Ltd', 'ROW_ACME', as_of=MONTH)
        self.assertEqual(result.entry.table_id, new.pk)
        earlier = grid_membership.add_alias(
            H, 'health_rate_row', 'Acme Ltd', 'ROW_ACME', as_of=PRIOR)
        self.assertEqual(earlier.entry.table_id, old.pk)

    def test_audit_row_shape(self):
        from core import grid_membership
        actor = models.User.objects.create_user('mapper', password='x')
        make_table(product=H, name='health_rate_row',
                   source_field='insurer', entries=(('Acme', 'ROW_ACME'),))
        result = grid_membership.add_alias(
            H, 'health_rate_row', 'Acme Ltd', 'ROW_ACME', as_of=MONTH,
            actor=actor, note='sign-off ref X')
        row = models.AuditLog.objects.get(action='MEMBERSHIP_ALIAS_ADDED')
        self.assertEqual(row.actor, actor)
        self.assertEqual(row.entity_type, 'MembershipEntry')
        self.assertEqual(row.entity_id, str(result.entry.pk))
        self.assertIsNone(row.before_values)
        after = row.after_values
        self.assertEqual(after['source_key'], 'Acme Ltd')
        self.assertEqual(after['member_value'], 'ROW_ACME')
        self.assertEqual(after['table'], 'health_rate_row')
        self.assertEqual(after['note'], 'sign-off ref X')

    # -- platform-authored mapping tables --------------------------------

    def test_create_mapping_table_creates_and_audits(self):
        from core import grid_membership
        table = grid_membership.create_mapping_table(
            S, 'sme_sub_line_map', 'segment', MONTH,
            note='S-3 platform table')
        self.assertEqual(table.source_field, 'segment')
        row = models.AuditLog.objects.get(
            action='MEMBERSHIP_TABLE_CREATED', entity_id=str(table.pk))
        self.assertEqual(row.after_values['name'], 'sme_sub_line_map')

    def test_create_mapping_table_duplicate_refused(self):
        from core import grid_membership
        grid_membership.create_mapping_table(
            S, 'sme_sub_line_map', 'segment', MONTH)
        with self.assertRaisesMessage(ValueError, 'already exists'):
            grid_membership.create_mapping_table(
                S, 'sme_sub_line_map', 'segment', MONTH)

    def test_create_mapping_table_first_of_month_enforced(self):
        from core import grid_membership
        with self.assertRaises(ValueError):
            grid_membership.create_mapping_table(
                S, 'sme_sub_line_map', 'segment', date(2026, 6, 15))

    # -- module discipline ------------------------------------------------

    def test_import_surface_models_only(self):
        import ast
        import inspect
        from core import grid_membership
        tree = ast.parse(inspect.getsource(grid_membership))
        banned = {'engine', 'rate_resolver'}
        for node in ast.walk(tree):
            names = []
            if isinstance(node, ast.Import):
                names = [a.name for a in node.names]
            elif isinstance(node, ast.ImportFrom):
                names = [a.name for a in node.names]
                if node.module:
                    names.append(node.module)
            hit = banned.intersection(
                part for n in names for part in n.split('.'))
            self.assertFalse(
                hit, 'grid_membership must never import %s' % sorted(hit))


class MapGridNamesCommandTests(TestCase):
    """S-2: the map_grid_names operator path. Dry-run is the DEFAULT and
    must write nothing; an --apply with any refusal aborts whole."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.table = make_table(
            product=H, name='health_rate_row', source_field='insurer',
            entries=(('Acme', 'ROW_ACME'),))

    def _pair(self, source_key='Acme Ltd', member_value='ROW_ACME',
              table='health_rate_row', product=H, attrs=None):
        from core import grid_name_maps
        return grid_name_maps.NamePair(
            product=product, table=table, source_key=source_key,
            member_value=member_value, provenance='synthetic test pair',
            match_attrs=attrs or {})

    def _run(self, pairs, **kwargs):
        from core import grid_name_maps
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS', pairs):
            call_command('map_grid_names', month='2026-06-01',
                         stdout=out, stderr=out, **kwargs)
        return out.getvalue()

    def test_dry_run_is_the_default_and_writes_nothing(self):
        before = models.MembershipEntry.objects.count()
        out = self._run([self._pair()])
        self.assertIn('would add', out)
        self.assertIn('Nothing written', out)
        self.assertEqual(models.MembershipEntry.objects.count(), before)
        self.assertFalse(models.AuditLog.objects.filter(
            action='MEMBERSHIP_ALIAS_ADDED').exists())

    def test_dry_run_prints_the_pair_provenance(self):
        out = self._run([self._pair()])
        self.assertIn('synthetic test pair', out)

    def test_apply_writes_and_audits(self):
        out = self._run([self._pair()], apply=True)
        self.assertIn('Applied: 1 added', out)
        entry = models.MembershipEntry.objects.get(source_key='Acme Ltd')
        self.assertEqual(entry.member_value, 'ROW_ACME')
        self.assertEqual(models.AuditLog.objects.filter(
            action='MEMBERSHIP_ALIAS_ADDED').count(), 1)

    def test_apply_is_idempotent(self):
        self._run([self._pair()], apply=True)
        out = self._run([self._pair()], apply=True)
        self.assertIn('already present', out)
        self.assertEqual(models.MembershipEntry.objects.filter(
            source_key='Acme Ltd').count(), 1)
        self.assertEqual(models.AuditLog.objects.filter(
            action='MEMBERSHIP_ALIAS_ADDED').count(), 1)

    def test_apply_aborts_whole_when_any_pair_refuses(self):
        good = self._pair()
        bad = self._pair(source_key='Other Ltd',
                         member_value='ROW_NOT_A_TOKEN')
        with self.assertRaises(CommandError) as ctx:
            self._run([good, bad], apply=True)
        self.assertIn('ABORTED before writing anything', str(ctx.exception))
        self.assertFalse(models.MembershipEntry.objects.filter(
            source_key='Acme Ltd').exists(),
            'a refusal anywhere leaves the WHOLE set unwritten')
        self.assertFalse(models.AuditLog.objects.filter(
            action='MEMBERSHIP_ALIAS_ADDED').exists())

    def test_dry_run_classification_leaves_no_rows_behind(self):
        # Pass 1 rolls back its probe writes; a later apply must still see
        # the pair as NEW (not as an already-present no-op).
        self._run([self._pair()])
        self.assertEqual(models.MembershipEntry.objects.filter(
            source_key='Acme Ltd').count(), 0)
        out = self._run([self._pair()], apply=True)
        self.assertIn('Applied: 1 added', out)

    def test_actor_must_exist(self):
        with self.assertRaisesMessage(CommandError, 'no such user'):
            self._run([self._pair()], apply=True, actor='ghost')

    def test_note_lands_on_the_audit_row(self):
        models.User.objects.create_user('finance2', password='x')
        self._run([self._pair()], apply=True, actor='finance2',
                  note='sign-off ref Y')
        row = models.AuditLog.objects.get(action='MEMBERSHIP_ALIAS_ADDED')
        self.assertEqual(row.actor.username, 'finance2')
        self.assertEqual(row.after_values['note'], 'sign-off ref Y')

    def test_month_must_be_first_of_month(self):
        from core import grid_name_maps
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS', [self._pair()]):
            with self.assertRaisesMessage(CommandError, 'FIRST day'):
                call_command('map_grid_names', month='2026-06-15',
                             stdout=out, stderr=out)

    def test_list_prints_loaded_entries_and_writes_nothing(self):
        from core import grid_name_maps
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS', [self._pair()]):
            call_command('map_grid_names', month='2026-06-01',
                         product=H, list=True, stdout=out, stderr=out)
        text = out.getvalue()
        self.assertIn('health_rate_row', text)
        self.assertIn('Acme -> ROW_ACME', text)
        self.assertEqual(models.MembershipEntry.objects.count(), 1)

    def test_declared_pairs_reference_only_known_tables(self):
        """The tracked pair module must never name a table/token the parse
        specs do not declare (a typo would silently never apply).

        BROADENED s90: this asserted the literal table 'health_rate_row'
        because HEALTH was the only product with declared pairs. That made
        it a scope assertion wearing a correctness assertion's clothes -
        adding the first TRAVEL pair failed it without anything being
        wrong. It now derives the legal (table -> tokens) universe from the
        parse specs THEMSELVES, across every product, which is what the
        comment always claimed it did - and is strictly STRONGER: a typo in
        a token is caught for TRAVEL/LIFE/SME/MOTOR too, not just HEALTH."""
        from core import grid_name_maps, grid_parse_specs, grid_slab_specs
        # Every MEMBERSHIP dimension any parse-spec block declares, as
        # source_ref (the membership table name) -> its closed vocabulary.
        legal = {}
        _BACKED = (models.DimensionMatchKind.MEMBERSHIP,
                   models.DimensionMatchKind.SCOPE)
        # BROADENED 2026-12-15 (VOLUME-GRIDS-1): the volume books declare
        # their own health table (health_volume_row) in grid_slab_specs;
        # same derivation, one more set of declared shapes.
        blocks = list(grid_parse_specs.BOOK_85['blocks'])
        for book in grid_slab_specs.VOLUME_BOOKS:
            blocks.extend(book['blocks'])
        for block in blocks:
            for spec in block.get('dimensions', {}).values():
                ref = spec.get('source_ref')
                # BROADENED AGAIN s97: this took MEMBERSHIP dimensions only,
                # while a SCOPE dimension carrying a source_ref is backed by
                # exactly the same MembershipTable and resolves through the
                # same entries - sme_insurer_category is one. The narrower
                # universe made the check reject a correct pair (the s97 SME
                # aliases) while claiming a typo, which is the worst failure
                # mode a gate has: right-looking, wrong, and it teaches the
                # next person to edit the gate instead of the code.
                if spec.get('match_kind') in _BACKED and ref:
                    legal.setdefault(ref, set()).update(spec.get('vocab', []))
        self.assertIn('health_rate_row', legal)          # the map is real
        self.assertIn('travel_insurer_allowlist', legal)
        self.assertIn('sme_insurer_category', legal)     # the SCOPE arm
        self.assertIn('health_volume_row', legal)        # the volume grid
        for pair in grid_name_maps.PAIRS:
            self.assertIn(pair.table, legal,
                          'unexpected table in the tracked pairs: %s'
                          % pair.table)
            self.assertIn(pair.member_value, legal[pair.table],
                          '%s is not a declared token of %s'
                          % (pair.member_value, pair.table))
            for alt in pair.alternatives:
                self.assertIn(alt, legal[pair.table],
                              'alternative %s is not a declared token of %s'
                              % (alt, pair.table))

    def test_the_tata_aig_travel_pair_is_declared(self):
        """s109 (D-64's load found it): the travel allowlist prints 'Tata
        AIG' and the master's one Tata AIG entity carries the long name;
        without this pair the two Tata AIG travel policies on the July
        cycle hold in every month. Named here so a re-load cannot drop it
        silently."""
        from core import grid_name_maps
        hits = [p for p in grid_name_maps.PAIRS
                if p.product == models.ProductLine.TRAVEL
                and p.table == 'travel_insurer_allowlist'
                and p.source_key == 'Tata AIG General Insurance Company '
                                    'Limited']
        self.assertEqual(len(hits), 1)
        self.assertEqual(hits[0].member_value, 'ALLOWED')
        self.assertIn('7103081561', hits[0].provenance)

    def test_declared_pairs_carry_provenance_and_no_duplicates(self):
        """s90: every pair states WHY it exists (map_grid_names prints it at
        the dry-run the human signs off on), and no (product, table,
        source_key, attrs) is declared twice - a twin would be an apply-time
        refusal discovered only after the earlier pairs had been written."""
        from core import grid_name_maps
        seen = set()
        for pair in grid_name_maps.PAIRS:
            self.assertTrue((pair.provenance or '').strip(),
                            'pair %r has no provenance' % (pair.source_key,))
            sig = (pair.product, pair.table, pair.source_key,
                   tuple(sorted((pair.match_attrs or {}).items())))
            self.assertNotIn(sig, seen, 'duplicate declared pair: %s' % (sig,))
            seen.add(sig)

    def test_declared_pairs_exclude_every_hdfc_row(self):
        # RECALIBRATED s101. The five HDFC rows split ONE insurer by plan
        # attributes, and a NAME-ONLY pair would pin every HDFC policy to
        # one row's rate - that is still refused here. What s101 allows is
        # the honest statement: a plain HDFC pair must name the WHOLE
        # five-row candidate set (the resolver then prices only where the
        # rows agree), and a single-row HDFC pair must carry a plan_name
        # condition. Tightened in what it checks, not relaxed.
        from core import grid_name_maps
        # RECALIBRATED 2026-12-15 (VOLUME-GRIDS-1): the volume grid has the
        # same five HDFC rows in its OWN table, under VROW_ tokens. Every
        # rule below now holds for each health table on its own tokens;
        # nothing is relaxed for either.
        prefixes = {'health_rate_row': 'ROW_', 'health_volume_row': 'VROW_'}
        suffixes = ('HDFC_NONPREF_DEDUCT', 'HDFC_NONPREF_NONDEDUCT_OS',
                    'HDFC_NONPREF_NONDEDUCT_OTHER', 'HDFC_OPTIMA_SECURE',
                    'HDFC_OTHER_THAN_OS')
        rows_of = {table: {prefix + s for s in suffixes}
                   for table, prefix in prefixes.items()}
        every_hdfc_row = set().union(*rows_of.values())
        seen_set = set()
        seen_d82 = set()
        refinements = {table: {} for table in prefixes}
        for pair in grid_name_maps.PAIRS:
            values = set((pair.member_value,) + tuple(pair.alternatives))
            # RECALIBRATED s107: the five-row rule is a HEALTH-grid fact
            # (the health book splits HDFC five ways); the motor pair
            # 'HDFC ERGO...' -> CAT_A points at a category token on a
            # different table and is checked by the non-HDFC arm instead.
            is_hdfc_key = ('HDFC' in pair.source_key.upper()
                           and pair.table in prefixes)
            if not is_hdfc_key:
                # Nothing that is not HDFC may point at an HDFC row, and
                # no HDFC row may be named by a non-HDFC pair (the old
                # assertion, kept).
                self.assertFalse(values & every_hdfc_row, pair.source_key)
                # RECALIBRATED 2026-10-08 (D-86): the LIFE grid has its own
                # HDFC Life rows (a different insurer, a different book),
                # and the first life plan alias points at one. The health
                # five-row rule above still covers it - it names none of
                # them - so only the bare substring check steps aside, and
                # only for the life plan table.
                if pair.table != 'life_plan_alias':
                    self.assertNotIn('HDFC', pair.member_value)
                continue
            # PA-1 / D-60 (2026-09-06): the ONE non-HDFC row an HDFC-keyed
            # pair may name is the grid's own Personal Accident block -
            # every declared health insurer carries that pair, keyed on the
            # total boolean, by the client's own rule. Exactly that, and
            # nothing wider.
            prefix = prefixes[pair.table]
            hdfc_rows = rows_of[pair.table]
            if pair.match_attrs == {'health_pa_segment': True}:
                self.assertEqual(values, {prefix + 'PA'}, pair.source_key)
                continue
            # An HDFC-keyed pair may point ONLY at its own table's HDFC rows.
            self.assertTrue(values <= hdfc_rows, (pair.source_key, values))
            # D-82 (2026-10-07, RECALIBRATED): the ONE conditioned HDFC pair
            # that is not a plan_name refinement - a RENEWAL not marked
            # deductible drops the Deductibles row and nothing else. Exactly
            # that condition and exactly those four rows; anything wider
            # still fails the plan_name assertion below.
            if pair.match_attrs == {'business_type': 'RENEWAL',
                                    'deductible_plan': False,
                                    'health_pa_segment': False}:
                self.assertEqual(
                    values, hdfc_rows - {prefix + 'HDFC_NONPREF_DEDUCT'})
                seen_d82.add(pair.table)
                continue
            if not pair.match_attrs:
                self.assertEqual(values, hdfc_rows,
                                 'a plain HDFC pair must be the full set')
                seen_set.add(pair.table)
            else:
                self.assertEqual(set(pair.match_attrs), {'plan_name'})
                self.assertLess(len(values), len(hdfc_rows))
                refinements[pair.table][
                    pair.match_attrs['plan_name']] = values
        self.assertEqual(seen_set, set(prefixes),
                         'the five-row HDFC candidate set is declared')
        self.assertEqual(seen_d82, set(prefixes),
                         'the D-82 renewal pair is declared')
        # The two refinements that move money are pinned to the rows the
        # record supports (s101 review: a wrong row here would price
        # 2800000046893900 000 on the 15% ANY cell and no test went red).
        # RECALIBRATED 2026-10-08 (D-86): a third plan_name refinement -
        # finance named the row for HDFC My-Health Medisure ("it will go
        # under other than OS(Optima Secure) for every case"). One row,
        # by plan name, exactly as the two before it.
        for table, prefix in prefixes.items():
            self.assertEqual(refinements[table], {
                'OPTIMA SECURE PLUS': {prefix + 'HDFC_OPTIMA_SECURE'},
                'Optima Secure': {prefix + 'HDFC_OPTIMA_SECURE',
                                  prefix + 'HDFC_NONPREF_NONDEDUCT_OS'},
                'My-Health Medisure': {prefix + 'HDFC_OTHER_THAN_OS'},
            }, table)

    def test_bajaj_allianz_health_row_is_declared(self):
        # s101: the 25-Aug book carries a Bajaj health renewal (D-34), so the
        # s78 'map it when a health row carries it' clause is now due.
        # SCOPED TO THE HEALTH TABLE 2026-09-03 (MOTORCAT-1 / D-56): the
        # same canonical name now also carries a MOTOR category pair, and
        # one insurer legitimately has a row on more than one grid. The
        # claim being pinned is unchanged - exactly one HEALTH row.
        from core import grid_name_maps
        # ...and to the ORDINARY (unconditioned) row 2026-09-06 (PA-1 /
        # D-60): every declared health insurer now also carries a
        # PA-conditioned ROW_PA pair. The claim is still one ordinary row.
        pairs = [p for p in grid_name_maps.PAIRS
                 if p.table == 'health_rate_row' and not p.match_attrs
                 and p.source_key == 'Bajaj Allianz General Insurance '
                                     'Company Limited']
        self.assertEqual(len(pairs), 1)
        self.assertEqual(pairs[0].member_value, 'ROW_BAJAJ_ALLIANZE')
        self.assertEqual(pairs[0].alternatives, ())
        self.assertEqual(pairs[0].match_attrs, {})

    def test_the_apply_pass_surfaces_the_sibling_note(self):
        # s101 review: the dry-run classification runs each pair in its own
        # rolled-back transaction, so a refinement declared in the SAME run
        # as its set never sees the set and never gets the
        # 'attr-discriminated sibling' note there; only the apply pass can
        # produce it - and it used to discard result.notes. AliasResult
        # says notes MUST surface.
        models.MembershipEntry.objects.create(
            table=self.table, source_key='Other', member_value='ROW_OTHER')
        pair_set = grid_name_maps_pair_with_alts(
            self._pair(source_key='Acme Group Ltd', member_value='ROW_OTHER'),
            ('ROW_ACME',))
        pair_ref = self._pair(source_key='Acme Group Ltd',
                              member_value='ROW_ACME',
                              attrs={'plan_name': 'Plan A'})
        out = self._run([pair_set, pair_ref], apply=True)
        self.assertIn('attr-discriminated sibling', out)
        self.assertIn('CANDIDATE SET', out)

    def test_admin_inline_shows_the_whole_set(self):
        # s101 review: the admin inline hid `alternatives`, so the HDFC set
        # read as a single-row pin - the exact shape grid_name_maps refuses.
        from core import admin as core_admin
        self.assertIn('alternatives', core_admin.MembershipEntryInline.fields)

    def test_a_pair_with_alternatives_lands_as_one_candidate_set_entry(self):
        # s101: the command passes alternatives through to the service, and
        # the database holds ONE entry denoting the set, sorted.
        models.MembershipEntry.objects.create(
            table=self.table, source_key='Other', member_value='ROW_OTHER')
        pair = self._pair(source_key='Acme Group Ltd',
                          member_value='ROW_OTHER')
        pair = grid_name_maps_pair_with_alts(pair, ('ROW_ACME',))
        out = self._run([pair], apply=True)
        self.assertIn('ROW_ACME/ROW_OTHER', out)
        entry = models.MembershipEntry.objects.get(source_key='Acme Group Ltd')
        self.assertEqual(entry.member_value, 'ROW_ACME')
        self.assertEqual(entry.alternatives, ['ROW_OTHER'])
        self.assertEqual(entry.member_values(), ('ROW_ACME', 'ROW_OTHER'))
        listed = self._run([], list=True)
        self.assertIn('Acme Group Ltd -> ROW_ACME/ROW_OTHER  [CANDIDATE SET]',
                      listed)


def grid_name_maps_pair_with_alts(pair, alternatives):
    from dataclasses import replace
    return replace(pair, alternatives=tuple(alternatives))


class SmeSubLineMappingTests(TestCase):
    """S-3: the SME sub-line mapping end-to-end over the RE-DECLARED
    dimension (MEMBERSHIP over the platform-authored sme_sub_line_map,
    source_field 'segment'). Synthetic tokens throughout - the real
    segment -> sub-line pairs are still owed by finance."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.slab = make_slab()
        self.partner = make_partner(slab=self.slab)
        self.version = make_version(product=S, slab=self.slab)
        sub_line = make_dim(product=S, name='sub_line', kind=MEMBER,
                            source_ref='sme_sub_line_map', weight=2)
        # The real dimension carries the book's closed sub-line vocabulary
        # (grid_parse_specs._SME_ROWS); it is what makes a token legal for
        # an alias into the otherwise-empty platform table.
        sub_line.token_vocabulary = ['FIRE_X', 'CAR_SMALL', 'CAR_LARGE',
                                     'JEWELLERS_BLOCK']
        sub_line.save(update_fields=['token_vocabulary'])
        make_dim(product=S, name='category', kind=SCOPE,
                 source_ref='sme_insurer_category', weight=3,
                 group_weight=1)
        make_table(product=S, name='sme_insurer_category',
                   source_field='insurer',
                   entries=(('Acme Gen', 'CAT_A'),))
        make_cell(self.version, {'category': 'CAT_A',
                                 'sub_line': 'FIRE_X'}, '7')
        make_cell(self.version, {'category': 'CAT_A',
                                 'sub_line': 'CAR_SMALL'}, '5')
        make_cell(self.version, {'category': 'CAT_A',
                                 'sub_line': 'CAR_LARGE'}, '3')

    def _sme_policy(self, segment, attrs=None):
        return make_policy(
            self.partner, product=S,
            insurer='Acme General Insurance Company Ltd',
            plan_type='Fresh', segment=segment, attrs=attrs)

    def _map_table(self):
        from core import grid_membership
        return grid_membership.create_mapping_table(
            S, 'sme_sub_line_map', 'segment', MONTH,
            note='S-3 platform-authored segment map')

    def test_segment_maps_to_sub_line_and_resolves(self):
        from core import grid_membership
        self._map_table()
        # The insurer alias is needed too - the category table carries the
        # book spelling, the policy the canonical name.
        grid_membership.add_alias(
            S, 'sme_insurer_category',
            'Acme General Insurance Company Ltd', 'CAT_A', as_of=MONTH)
        grid_membership.add_alias(
            S, 'sme_sub_line_map', 'Fire', 'FIRE_X', as_of=MONTH)
        res = rate_resolver.resolve_rate(self._sme_policy('Fire'))
        self.assertFalse(res.is_hold, res.hold_reason)
        self.assertEqual(res.rate, Decimal('7'))

    def test_unmapped_segment_still_holds(self):
        from core import grid_membership
        self._map_table()
        grid_membership.add_alias(
            S, 'sme_insurer_category',
            'Acme General Insurance Company Ltd', 'CAT_A', as_of=MONTH)
        res = rate_resolver.resolve_rate(self._sme_policy('Marine'))
        self.assertTrue(res.is_hold)
        self.assertEqual(res.hold_category, HC.MEMBERSHIP)

    def test_size_split_needs_a_discriminator_attribute(self):
        # One raw segment, two sub-lines (the real CAR/CPM size split):
        # match_attrs decides, and a policy MISSING the attribute HOLDs
        # UNDECIDABLE rather than picking a rate.
        from core import grid_membership
        self._map_table()
        grid_membership.add_alias(
            S, 'sme_insurer_category',
            'Acme General Insurance Company Ltd', 'CAT_A', as_of=MONTH)
        grid_membership.add_alias(
            S, 'sme_sub_line_map', 'Engineering', 'CAR_SMALL',
            as_of=MONTH, match_attrs={'size_band': 'small'})
        grid_membership.add_alias(
            S, 'sme_sub_line_map', 'Engineering', 'CAR_LARGE',
            as_of=MONTH, match_attrs={'size_band': 'large'})

        small = rate_resolver.resolve_rate(
            self._sme_policy('Engineering', attrs={'size_band': 'small'}))
        self.assertFalse(small.is_hold, small.hold_reason)
        self.assertEqual(small.rate, Decimal('5'))

        large = rate_resolver.resolve_rate(
            self._sme_policy('Engineering', attrs={'size_band': 'large'}))
        self.assertFalse(large.is_hold, large.hold_reason)
        self.assertEqual(large.rate, Decimal('3'))

        blind = rate_resolver.resolve_rate(self._sme_policy('Engineering'))
        self.assertTrue(blind.is_hold,
                        'a policy missing the discriminator must HOLD, '
                        'never pick one of the two rates')
        self.assertEqual(blind.hold_category, HC.MEMBERSHIP)

    def test_jewellers_row_stays_scoped_out(self):
        # The jewellers cells key on the EXACT `insurer` dim whose closed
        # vocabulary holds book tokens - a canonical-named policy can
        # never derive it, so those policies HOLD (documented scope-out).
        from core import grid_membership
        self._map_table()
        dim = make_dim(product=S, name='insurer', weight=4,
                       source_ref='insurer')
        dim.token_vocabulary = ['IFFCO_TOKIO', 'ICICI_LOMBARD']
        dim.save(update_fields=['token_vocabulary'])
        make_cell(self.version, {'insurer': 'IFFCO_TOKIO',
                                 'sub_line': 'JEWELLERS_BLOCK'}, '12')
        grid_membership.add_alias(
            S, 'sme_insurer_category',
            'Acme General Insurance Company Ltd', 'CAT_A', as_of=MONTH)
        grid_membership.add_alias(
            S, 'sme_sub_line_map', 'Jewellers', 'JEWELLERS_BLOCK',
            as_of=MONTH)
        res = rate_resolver.resolve_rate(self._sme_policy('Jewellers'))
        self.assertTrue(res.is_hold,
                        'jewellers-block policies stay HELD this sprint')

    def test_spec_declares_sub_line_as_membership(self):
        from core import grid_parse_specs
        spec = grid_parse_specs._SME_DIMENSIONS['sub_line']
        self.assertEqual(spec['match_kind'],
                         models.DimensionMatchKind.MEMBERSHIP)
        self.assertEqual(spec['source_ref'], 'sme_sub_line_map')


class CandidateSetAliasTests(TestCase):
    """s101: add_alias(..., alternatives=) writes ONE entry denoting a set,
    sorted and de-duplicated, every value legal, audited with the set."""

    def setUp(self):
        seed_config(month=PRIOR)
        self.slab = make_slab()
        self.partner = make_partner(slab=self.slab)
        self.table = make_table(
            product=H, name='health_rate_row', source_field='insurer',
            entries=(('Acme', 'ROW_ACME'), ('Beta', 'ROW_BETA'),
                     ('Gamma', 'ROW_GAMMA')))

    def _add(self, **kw):
        from core import grid_membership
        args = dict(product=H, table_name='health_rate_row',
                    source_key='Acme Group Ltd', member_value='ROW_GAMMA',
                    as_of=MONTH, alternatives=('ROW_ACME', 'ROW_BETA'))
        args.update(kw)
        return grid_membership.add_alias(**args)

    def test_writes_one_sorted_entry_and_notes_it(self):
        result = self._add()
        self.assertTrue(result.created)
        self.assertEqual(result.entry.member_value, 'ROW_ACME')
        self.assertEqual(result.entry.alternatives, ['ROW_BETA', 'ROW_GAMMA'])
        self.assertEqual(result.entry.member_values(),
                         ('ROW_ACME', 'ROW_BETA', 'ROW_GAMMA'))
        self.assertTrue(any('CANDIDATE SET' in n for n in result.notes))
        row = models.AuditLog.objects.get(
            action='MEMBERSHIP_ALIAS_ADDED')
        self.assertEqual(row.after_values['alternatives'],
                         ['ROW_BETA', 'ROW_GAMMA'])

    def test_the_same_set_in_any_order_is_a_no_op(self):
        self._add()
        again = self._add(member_value='ROW_BETA',
                          alternatives=('ROW_GAMMA', 'ROW_ACME', 'ROW_ACME'))
        self.assertFalse(again.created)
        self.assertEqual(models.MembershipEntry.objects.filter(
            source_key='Acme Group Ltd').count(), 1)

    def test_a_different_set_under_the_same_signature_is_refused(self):
        self._add()
        with self.assertRaises(ValueError):
            self._add(alternatives=('ROW_ACME',))

    def test_every_alternative_must_be_legal(self):
        with self.assertRaises(ValueError):
            self._add(alternatives=('ROW_ACME', 'ROW_MINTED'))
        self.assertFalse(models.MembershipEntry.objects.filter(
            source_key='Acme Group Ltd').exists())

    def test_a_second_plain_entry_is_still_refused(self):
        # A plain single-row entry after the set carries the SAME signature
        # (source_key + empty match_attrs), so the append-only refusal is
        # the ONE branch a second plain entry can reach - and its message
        # now carries the alternatives guidance (s101 review folded the
        # unreachable second branch into it).
        self._add()
        from core import grid_membership
        with self.assertRaises(ValueError) as ctx:
            grid_membership.add_alias(
                H, 'health_rate_row', 'Acme Group Ltd', 'ROW_BETA',
                as_of=MONTH)
        self.assertIn('APPEND-ONLY', str(ctx.exception))
        self.assertIn('alternatives', str(ctx.exception))
        self.assertEqual(models.MembershipEntry.objects.filter(
            source_key='Acme Group Ltd').count(), 1)

    def test_listing_survives_two_refinements_of_one_row(self):
        # s101 review: two entries sharing (source_key, member_value) and
        # differing only in match_attrs used to make list_entries compare
        # two dicts and raise TypeError - the operator listing went dark.
        from core import grid_membership
        for plan in ('Plan One', 'Plan Two'):
            grid_membership.add_alias(
                H, 'health_rate_row', 'Acme Group Ltd', 'ROW_ACME',
                as_of=MONTH, match_attrs={'plan_name': plan})
        rows = dict((name, entries) for name, _eff, entries
                    in grid_membership.list_entries(H, MONTH))
        acme = [r for r in rows['health_rate_row']
                if r[0] == 'Acme Group Ltd']
        self.assertEqual([r[2]['plan_name'] for r in acme],
                         ['Plan One', 'Plan Two'])

    def test_listing_carries_the_alternatives(self):
        from core import grid_membership
        self._add()
        rows = dict((name, entries) for name, _eff, entries
                    in grid_membership.list_entries(H, MONTH))
        entry = [r for r in rows['health_rate_row']
                 if r[0] == 'Acme Group Ltd'][0]
        self.assertEqual(entry[3], ('ROW_BETA', 'ROW_GAMMA'))
