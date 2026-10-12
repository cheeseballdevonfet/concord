"""S-4 (pre-bless groundwork sprint): transaction-type normaliser tests.

GAP-S1h ingestion side. Pinned in writing: finance 2.9 (2026-07-11, approved
2026-07-13) - 'code change' is its own transaction type and appears ONLY in
the first (NIL) year; the Lead Sheet marks later years plain 'renewal'. The
grid columns pin Fresh / Portability ('Port') / Renewal as the other members.

Contract proven BOTH WAYS (the red-green pair per rule):
  GREEN - every pinned variant maps to its canonical token;
  RED   - anything else (incl. 'Top Up', seen in real data but not pinned)
          returns None: unrecognised types STAY DISTINCT and route to HOLD
          downstream, never collapsed into a guessed member.

The ENGINE wiring (FORCE_NIL / is_renewal changes) is deliberately NOT here -
that is seam (a) and lands in the finance-gated bless sprint.
"""
from django.test import SimpleTestCase

from core import normalize


class TransactionTypeNormaliserTests(SimpleTestCase):

    def test_canonical_set_members(self):
        # The single-source canonical vocabulary: exactly the four pinned
        # members, CODE_CHANGE distinct (finance 2.9).
        self.assertEqual(
            normalize.TRANSACTION_TYPES,
            ('FRESH', 'PORTABILITY', 'RENEWAL', 'CODE_CHANGE'))

    def test_pinned_variants_map(self):
        cases = {
            'Fresh': 'FRESH',
            ' fresh ': 'FRESH',
            'FRESH': 'FRESH',
            'Renewal': 'RENEWAL',
            'renewal': 'RENEWAL',
            '  RENEWAL  ': 'RENEWAL',
            'Portability': 'PORTABILITY',
            'portability': 'PORTABILITY',
            # The grids' own column abbreviation of Portability (85-book
            # Health_Regular!P6 'Port' in the same position as 'Portability').
            'Port': 'PORTABILITY',
            # Finance 2.9 / grid note 1: code-change is ITS OWN value.
            'Code Change': 'CODE_CHANGE',
            'code change': 'CODE_CHANGE',
            'code  change': 'CODE_CHANGE',
            'Code-Change': 'CODE_CHANGE',
            'code-change': 'CODE_CHANGE',
        }
        for raw, want in cases.items():
            self.assertEqual(
                normalize.normalize_transaction_type(raw), want,
                'variant %r must map to %s' % (raw, want))

    def test_unrecognised_stays_distinct(self):
        # RED side: never guess a member. A plan type finance has not pinned
        # must stay unrecognised (-> HOLD downstream), not be folded into
        # FRESH/RENEWAL. TOPUP-APPLY-1 (s112): the BARE 'Top Up' token is
        # now pinned (see test_bare_top_up_is_fresh); a cell that says MORE
        # than that is not - her own next answer sends a Super Top-up to
        # Renewal rates - so those two take the bare token's old place here.
        for raw in ('Super Top Up', 'Top Up Renewal', 'Ported', 'Renewed',
                    'code changed', 'fresh business', 'X', '1', 'None'):
            self.assertIsNone(
                normalize.normalize_transaction_type(raw),
                'unrecognised %r must return None, never a guess' % raw)

    def test_bare_top_up_is_fresh(self):
        # TOPUP-APPLY-1 / D-78 (Pooja 2026-08-07, verbatim: "If the cell
        # contains the word 'Top-up', the payout should be considered under
        # the Fresh category."). The trivial-noise variants of the bare
        # token only.
        for raw in ('Top Up', 'top up', ' TOP  UP ', 'Top-up', 'TOP-UP',
                    'TOPUP', 'Topup'):
            self.assertEqual(
                normalize.normalize_transaction_type(raw), 'FRESH',
                'the bare top-up token %r prices as Fresh' % raw)
            self.assertTrue(normalize.is_top_up(raw), raw)

    def test_is_top_up_is_only_the_bare_token(self):
        # The predicate the hold composition and the release measure read:
        # a genuine Fresh policy is not a top-up, and neither is a longer
        # cell that merely mentions one.
        for raw in ('Fresh', 'Renewal', 'Portability', 'Fresh Multi-Year',
                    'Super Top Up', 'Top Up Renewal', '', None):
            self.assertFalse(normalize.is_top_up(raw), raw)

    def test_blank_is_none(self):
        for raw in (None, '', '   '):
            self.assertIsNone(normalize.normalize_transaction_type(raw))

    def test_fresh_multi_year_is_fresh(self):
        # s101 / D-25 (Pooja 2026-08-11 item 21 verbatim "will come under
        # Fresh"; 2026-08-25 "as per the fresh grid rate"). The client's own
        # token plus the hyphen/space trivial-noise forms. The premium BASE
        # is NOT decided here (C-04) - see tests_multi_year_guard.
        for raw in ('Fresh Multi-Year', 'fresh multi-year', ' FRESH MULTI-YEAR ',
                    'Fresh Multi Year', 'Fresh MultiYear'):
            self.assertEqual(normalize.normalize_transaction_type(raw),
                             'FRESH', raw)

    def test_the_bare_multi_year_word_is_fresh(self):
        # 2026-10-12 (D-87): the August book writes the type as the bare
        # word - 'MultiYear' on `3005/404471821/01/000`, which finance calls
        # a new policy. D-25's rule (a multi-year policy "will come under
        # Fresh"), the same trivial-noise forms. It is still flagged
        # multi-year, so the run site holds it until finance confirms.
        for raw in ('MultiYear', 'multiyear', ' MULTIYEAR ', 'Multi-Year',
                    'Multi Year'):
            self.assertEqual(normalize.normalize_transaction_type(raw),
                             'FRESH', raw)
            self.assertTrue(normalize.is_multi_year(raw), raw)

    def test_multi_year_neighbours_stay_unrecognised(self):
        # RECALIBRATED 2026-10-12 (D-87): 'Multi-Year' alone left this list
        # - the bare word is the August book's own token and reads as FRESH
        # (the test above). What stays unrecognised is anything that says
        # MORE: a RENEWAL multi-year, a long-term spelling, a suffix - they
        # hold upstream, never guessed into a member.
        for raw in ('Renewal Multi-Year', 'Fresh Long Term',
                    'Fresh Multi-Year 3', 'Multi-Year Fresh',
                    'MultiYear Renewal', 'Multi Year (3 Yrs)'):
            self.assertIsNone(normalize.normalize_transaction_type(raw), raw)

    def test_is_multi_year_reads_plan_type_or_sub_type(self):
        # The SINGLE predicate for the multi-year FLAG: plan type OR the
        # 'Plan Sub Type' column ('MULTI- YEAR ' on 7700057776, D-24).
        self.assertTrue(normalize.is_multi_year('Fresh Multi-Year', None))
        self.assertTrue(normalize.is_multi_year('Fresh', 'MULTI- YEAR '))
        self.assertTrue(normalize.is_multi_year('Fresh', 'multi-year'))
        self.assertTrue(normalize.is_multi_year('Renewal', 'Multi Year'))
        self.assertFalse(normalize.is_multi_year('Fresh', 'Annually'))
        self.assertFalse(normalize.is_multi_year('Fresh', None))
        self.assertFalse(normalize.is_multi_year('Fresh', ''))
        self.assertFalse(normalize.is_multi_year(None, None))
        self.assertFalse(normalize.is_multi_year('Renewal', 'Single Year'))

    def test_the_flag_fails_safe_on_unlisted_spellings(self):
        # s101 review: the flag gates a HOLD, so an unlisted spelling that
        # still says 'multi' must flag - an over-hold is recoverable, a
        # full-premium payout on a divided base is not. The transaction
        # TYPE stays exact-match (it decides a rate), so these spellings as
        # a PLAN TYPE hold upstream as unrecognised anyway.
        for sub in ('Multi Year (3 Yrs)', 'MULTI' + chr(0x2013) + 'YEAR',
                    'MultiYear', 'multi year policy', 'Multi'):
            self.assertTrue(normalize.is_multi_year('Fresh', sub), sub)
        for unlisted in ('Multi Year (3 Yrs)', 'MULTI' + chr(0x2013) + 'YEAR',
                         'multi year policy'):
            self.assertIsNone(
                normalize.normalize_transaction_type('Fresh ' + unlisted),
                unlisted)
        self.assertTrue(normalize.is_multi_year('Fresh Multi Year (3)', None))

    def test_normalize_token(self):
        # S-1: trivial noise only - case + whitespace. Content is never
        # rewritten (no underscore-ing, no guessed class merges).
        self.assertEqual(normalize.normalize_token(' Pvt  Car '), 'PVT CAR')
        self.assertEqual(normalize.normalize_token('two wheeler'),
                         'TWO WHEELER')
        self.assertEqual(normalize.normalize_token('MISD / PCV'),
                         'MISD / PCV')
        self.assertEqual(normalize.normalize_token(None), '')
        self.assertEqual(normalize.normalize_token('  '), '')

    def test_no_django_import(self):
        # normalize.py stays pure (models.py imports it - no cycle).
        import core.normalize as mod
        source = open(mod.__file__, encoding='ascii').read()
        self.assertNotIn('import django', source)
        self.assertNotIn('from django', source)
