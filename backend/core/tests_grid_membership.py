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
from django.test import TestCase

from core import models, rate_resolver
from core.tests_rate_resolver import (
    PRIOR, make_cell, make_dim, make_partner, make_policy, make_slab,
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
