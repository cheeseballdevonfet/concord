"""GRID-1 (s104): the MAY-JUNE book specs, and the two properties that
make loading a second grid month safe.

WHY THIS FILE EXISTS. Before it, `REAL_BOOKS` had NO test coverage of any
kind - the tuple appeared in exactly three non-test places
(`grid_dryrun_lint`, `grid_load_books`, an audit probe), so a wrong book
entry, a wrong effective month, a wrong slab, or a stale md5 pin would
have reached a load with nothing between it and the database. Every book
spec steers real rates; this is the gate that reads them.

The two load-bearing properties:

  1. THE MAY-JUNE ENTRIES NEVER PARSE MOTOR. The 85% May-June book carries
     five LIVE FORMULAS in the Cat B column that the July book deleted -
     `=V*(85/70)` over the "70 % grid" comparison strip. Four gross a Cat
     A rate into the Cat B column; the fifth multiplies a BLANK and caches
     0, which the loader would store as an EXPLICIT 0.00 payout rate
     instead of the HOLD an absent cell earns. `test_the_omitted_motor_
     block_would_store_a_zero_rate` PARSES that block on purpose to prove
     the hazard is real rather than asserted.

  2. LOADING MAY CANNOT RETROACTIVELY CHANGE HOW JULY RESOLVES.
     `RateDimension` has no `effective_month` - the same rows govern every
     month - and `grid_loader.persist_draft` re-syncs `token_vocabulary`,
     `match_kind` and `source_ref` IN PLACE on the live row. The May-June
     entries are therefore built from the SAME block builders as July, so
     every shared declaration is identical and the re-sync writes nothing.
     `test_mayjun_dimension_declarations_are_identical_to_july` is that
     proof, and it fails the moment someone hand-copies a declaration.

These read the REAL client books off disk (read-only, the sanctioned
openpyxl probe) and skip cleanly where the books are not present, so the
suite still runs on a checkout without `client_data/`.
"""
import hashlib
import os
from datetime import date

from django.conf import settings
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, TestCase

import openpyxl

from core import grid_loader, grid_parse_specs, models

JULY = date(2026, 7, 1)
MAYJUN = date(2026, 5, 1)
APRIL = date(2026, 4, 1)
ROOT = os.path.dirname(settings.BASE_DIR)


def book_path(spec):
    return os.path.join(ROOT, spec['path_rel'])


def mayjun_specs():
    return [s for s in grid_parse_specs.REAL_BOOKS
            if s['effective_month'] == MAYJUN]


def july_specs():
    return [s for s in grid_parse_specs.REAL_BOOKS
            if s['effective_month'] == JULY]


def parsed_blocks(spec):
    return [b for b in spec['blocks'] if b.get('parse', True)]


def declared_dimensions(spec):
    """{(product, dimension name): the declaration} over PARSED blocks."""
    out = {}
    for block in parsed_blocks(spec):
        for name, dspec in (block.get('dimensions') or {}).items():
            out[(str(block['product']), name)] = dspec
    return out


class RealBooksTupleTests(SimpleTestCase):
    """The shape of REAL_BOOKS itself - no DB, no file reads."""

    def test_three_months_are_declared_one_entry_per_slab(self):
        """RECALIBRATED 2026-09-10 (s109): 4 -> 5 books, a third month.
        April carries ONE entry, TYPE_1, by the client's own word - Pooja
        2026-09-03 "at that time we had only regular partners(70%) grid"
        and 2026-09-09 "April Alone" (D-64) - so a TYPE_2 April policy
        HOLDs for want of a version, which is the designed outcome, not
        half a month silently loaded."""
        self.assertEqual(len(grid_parse_specs.REAL_BOOKS), 5)
        by_month = {}
        for spec in grid_parse_specs.REAL_BOOKS:
            by_month.setdefault(spec['effective_month'], []).append(
                spec['slab_code'])
        self.assertEqual(sorted(by_month), [APRIL, MAYJUN, JULY])
        for month, slabs in by_month.items():
            if month == APRIL:
                self.assertEqual(slabs, ['TYPE_1'])
                continue
            self.assertEqual(sorted(slabs), ['TYPE_1', 'TYPE_2'],
                             'month %s must carry exactly one entry per '
                             'slab - a missing slab loads half a month and '
                             'the other half silently keeps holding' % month)

    def test_every_key_is_unique(self):
        """(product, slab, month) is what grid_load_books skips on. Two
        specs colliding on it would make the second one a silent no-op."""
        keys = [(s['slab_code'], s['effective_month'])
                for s in grid_parse_specs.REAL_BOOKS]
        self.assertEqual(len(keys), len(set(keys)))
        paths = [s['path_rel'] for s in grid_parse_specs.REAL_BOOKS]
        self.assertEqual(len(paths), len(set(paths)))
        md5s = [s['md5'] for s in grid_parse_specs.REAL_BOOKS]
        self.assertEqual(len(md5s), len(set(md5s)),
                         'two specs pinned to the same md5 means one of '
                         'them names the wrong file')

    def test_every_spec_names_the_act_that_loads_it(self):
        """The stored RateGridVersion.source_ref must name the ACT, and a
        second month must not inherit the first's provenance."""
        for spec in grid_parse_specs.REAL_BOOKS:
            self.assertTrue(spec.get('load_ref'),
                            '%s carries no load_ref' % spec['label'])
        refs = {s['effective_month']: {t['load_ref']
                                       for t in grid_parse_specs.REAL_BOOKS
                                       if t['effective_month']
                                       == s['effective_month']}
                for s in grid_parse_specs.REAL_BOOKS}
        for month, values in refs.items():
            self.assertEqual(len(values), 1,
                             'the two books of %s disagree on load_ref'
                             % month)
        self.assertNotEqual(refs[JULY], refs[MAYJUN],
                            'the May-June load must not be recorded as the '
                            'July BLESS act')

    def test_mayjun_declares_no_parsed_motor_block(self):
        for spec in mayjun_specs():
            products = {str(b['product']) for b in parsed_blocks(spec)}
            self.assertNotIn(str(models.ProductLine.MOTOR), products,
                             '%s parses motor - the May-June Cat B column '
                             'is formula-derived (see _MAYJUN_MOTOR_SKIP)'
                             % spec['label'])
            self.assertEqual(
                sorted(products),
                sorted({str(models.ProductLine.HEALTH),
                        str(models.ProductLine.TRAVEL),
                        str(models.ProductLine.LIFE),
                        str(models.ProductLine.SME)}))

    def test_mayjun_motor_is_enumerated_unparsed_with_a_reason(self):
        """Omitting the block silently would leave no record of WHY. The
        motor sheet stays enumerated so the lint artifact says it."""
        for spec in mayjun_specs():
            motor = [b for b in spec['blocks']
                     if b['block_id'] == 'motor_main']
            self.assertEqual(len(motor), 1, spec['label'])
            block = motor[0]
            self.assertFalse(block.get('parse', True))
            self.assertIn('Motor', block['sheet'])
            reason = block.get('skip_reason') or ''
            self.assertIn('V18', reason)
            self.assertIn('85/70', reason)

    def test_july_still_parses_motor(self):
        """The July entries are untouched by GRID-1: their motor block is
        still PARSED (and still never activated - that is D-03's job, not
        this spec's)."""
        for spec in july_specs():
            ids = {b['block_id'] for b in parsed_blocks(spec)}
            self.assertIn('motor_main', ids, spec['label'])


class MayJuneDimensionParityTests(SimpleTestCase):
    """THE RETROACTIVITY PROOF. RateDimension is keyed on (product, name,
    is_active) with NO effective_month, and persist_draft updates
    token_vocabulary / match_kind / source_ref IN PLACE. Identical
    declarations therefore mean the May-June load writes nothing, so July
    resolution cannot move."""

    def test_mayjun_dimension_declarations_are_identical_to_july(self):
        for slab in ('TYPE_1', 'TYPE_2'):
            july = declared_dimensions(
                [s for s in july_specs() if s['slab_code'] == slab][0])
            mayjun = declared_dimensions(
                [s for s in mayjun_specs() if s['slab_code'] == slab][0])
            shared = sorted(set(july) & set(mayjun))
            self.assertTrue(shared)
            for key in shared:
                self.assertEqual(
                    july[key], mayjun[key],
                    '%s %s differs between the July and May-June specs - '
                    'the loader would WRITE the live RateDimension row and '
                    'change how JULY resolves. Build the May-June blocks '
                    'from the same builders; never hand-copy them.'
                    % (slab, key))

    def test_only_motor_dimensions_are_absent_from_mayjun(self):
        for slab in ('TYPE_1', 'TYPE_2'):
            july = declared_dimensions(
                [s for s in july_specs() if s['slab_code'] == slab][0])
            mayjun = declared_dimensions(
                [s for s in mayjun_specs() if s['slab_code'] == slab][0])
            self.assertEqual(set(mayjun) - set(july), set())
            missing = set(july) - set(mayjun)
            self.assertTrue(missing)
            self.assertEqual({product for product, _name in missing},
                             {str(models.ProductLine.MOTOR)})

    def test_no_mayjun_dimension_carries_a_book_specific_source_ref(self):
        """A source_ref naming a file/label/md5 would differ per book and
        so WOULD write on the live row. They must all be field or table
        names."""
        for spec in mayjun_specs():
            for (_product, name), dspec in declared_dimensions(spec).items():
                ref = dspec.get('source_ref', '')
                for token in ('.xlsx', 'md5', 'May', 'July', '2026'):
                    self.assertNotIn(token, ref,
                                     'dimension %s source_ref %r is book- '
                                     'or month-specific' % (name, ref))


class AprilBookTupleTests(SimpleTestCase):
    """The April spec's shape - no DB, no file reads (D-64, s109)."""

    def april(self):
        specs = [s for s in grid_parse_specs.REAL_BOOKS
                 if s['effective_month'] == APRIL]
        self.assertEqual(len(specs), 1)
        return specs[0]

    def test_april_parses_travel_life_sme_and_enumerates_health_motor(self):
        spec = self.april()
        self.assertEqual(spec['slab_code'], 'TYPE_1')
        self.assertIn('D-64', spec['load_ref'])
        parsed = {str(b['product']) for b in parsed_blocks(spec)}
        self.assertEqual(parsed, {str(models.ProductLine.TRAVEL),
                                  str(models.ProductLine.LIFE),
                                  str(models.ProductLine.SME)})
        skipped = {b['block_id']: b['skip_reason'] for b in spec['blocks']
                   if not b.get('parse', True)}
        for block_id in ('health_main', 'motor_main'):
            self.assertIn(block_id, skipped)
            self.assertIn('NOT parsed', skipped[block_id])

    def test_april_dimensions_are_the_shared_declarations(self):
        """Same builders as July/May-June -> identical dimension
        declarations -> zero writes on the live RateDimension rows."""
        april = declared_dimensions(self.april())
        mayjun = declared_dimensions(grid_parse_specs.BOOK_70_MAYJUN)
        for key, dspec in april.items():
            self.assertEqual(dspec, mayjun[key], key)

    def test_april_is_a_declared_operator_shape(self):
        codes = [c for c, _l, _b in grid_parse_specs.DECLARED_SHAPES]
        self.assertIn('APRIL_70', codes)


class MayJuneBookFileTests(SimpleTestCase):
    """Against the REAL books on disk. Skipped where they are absent."""

    def setUp(self):
        for spec in grid_parse_specs.REAL_BOOKS:
            if not os.path.exists(book_path(spec)):
                self.skipTest('client_data book not present: %s'
                              % spec['path_rel'])

    def test_every_md5_pin_matches_the_file_on_disk(self):
        """The pin is what stops the wrong book loading - the May-June and
        July books sit side by side and their names differ by a few
        characters."""
        for spec in grid_parse_specs.REAL_BOOKS:
            with open(book_path(spec), 'rb') as fh:
                actual = hashlib.md5(fh.read()).hexdigest()
            self.assertEqual(actual, spec['md5'], spec['label'])

    def test_mayjun_paths_name_the_may_june_books(self):
        for spec in mayjun_specs():
            self.assertIn('May June', spec['path_rel'])
        for spec in july_specs():
            self.assertIn('July', spec['path_rel'])

    def test_all_five_books_parse_with_no_blocking_finding(self):
        for spec in grid_parse_specs.REAL_BOOKS:
            book = grid_loader.parse_book(book_path(spec), spec)
            blocking = [f for f in book.findings
                        if f.severity == grid_loader.SEV_BLOCKING]
            self.assertEqual(blocking, [], spec['label'])
            for block in book.blocks:
                if not block.parsed:
                    continue
                spec_block = [b for b in spec['blocks']
                              if b['block_id'] == block.block_id][0]
                grid_loader.lint_parsed_block(block, spec_block)
                self.assertEqual(
                    [f.code for f in block.blocking], [],
                    '%s / %s' % (spec['label'], block.block_id))

    def test_the_april_book_parses_identically_to_may_june_where_it_parses(
            self):
        """D-64's load rests on this: the April book's travel, life and SME
        cells equal the May-June 70% book's, cell for cell, on (key,
        displayed rate, basis). Measured by parsing BOTH files here, never
        asserted from the answer log."""
        april = grid_parse_specs.BOOK_70_APRIL
        mayjun = grid_parse_specs.BOOK_70_MAYJUN
        a_book = grid_loader.parse_book(book_path(april), april)
        m_book = grid_loader.parse_book(book_path(mayjun), mayjun)

        def cells_of(book):
            out = {}
            for block in book.blocks:
                if block.parsed:
                    out[block.block_id] = {
                        (tuple(sorted(c.key.items())),
                         str(grid_loader.displayed_rate(c)), c.basis)
                        for c in block.cells}
            return out
        a, m = cells_of(a_book), cells_of(m_book)
        self.assertEqual(sorted(a), ['life_main', 'sme_main', 'travel_main'])
        for block_id, cells in a.items():
            self.assertEqual(cells, m[block_id], block_id)
            self.assertTrue(cells, block_id)

    def test_the_omitted_motor_block_would_store_a_zero_rate(self):
        """THE HAZARD, DEMONSTRATED - not asserted. Parse the May-June 85%
        book's motor block WITH the July motor spec and show what the
        loader would have stored: a cell whose rate is an explicit 0.

        `grid_loader` documents that a dash/blank cell is an ABSENT cell
        (HOLD) and an explicit 0 is a real 0.00 payout. `D18` is
        `=V18*(85/70)` over a BLANK `V18`, and Excel cached the result, so
        `data_only=True` reads a genuine 0 - indistinguishable, by then,
        from a rate the client wrote."""
        spec = [s for s in mayjun_specs() if s['slab_code'] == 'TYPE_2'][0]
        july = [s for s in july_specs() if s['slab_code'] == 'TYPE_2'][0]
        motor_spec = [b for b in july['blocks']
                      if b['block_id'] == 'motor_main'][0]
        wb = openpyxl.load_workbook(book_path(spec), data_only=True)
        ws = wb[motor_spec['sheet']]

        # The cached values the loader would read, straight off the book.
        self.assertEqual(ws['V18'].value, None,
                         'V18 is the blank D18 multiplies')
        self.assertEqual(ws['D18'].value, 0,
                         'D18 caches 0 - a REAL zero to every reader '
                         'downstream, not an absent cell')
        for coord in ('D23', 'D24', 'D25', 'D26'):
            self.assertIsNotNone(ws[coord].value)
        # ... and the same five cells are EMPTY in the July book, which is
        # why July safely HOLDs on those rows.
        july_ws = openpyxl.load_workbook(
            book_path(july), data_only=True)[motor_spec['sheet']]
        for coord in ('D18', 'D23', 'D24', 'D25', 'D26'):
            self.assertIsNone(july_ws[coord].value,
                              'July %s is not empty any more - re-read the '
                              'May-June motor decision' % coord)

        block = grid_loader.parse_block(ws, motor_spec)
        zeros = [c for c in block.cells
                 if c.rate_pct == 0 and c.source_cell.endswith('!D18')]
        self.assertTrue(
            zeros,
            'the hazard this spec avoids no longer reproduces - if the '
            'book changed, re-read the five Cat B cells with finance '
            'before parsing motor from it')


class GridLoadBooksProvenanceTests(TestCase):
    """The command must not stamp one act's provenance on another's load.

    These use a SYNTHETIC spec on purpose: the check is a property of the
    spec, not of any workbook, so the tests must run on a checkout with no
    `client_data/` (which is gitignored - and which is exactly the tree
    `scripts/fix_proof.py` builds when it reverts a file to prove the
    tests notice)."""

    def _spec(self, **over):
        spec = {'label': 'synthetic book', 'path_rel': 'client_data/nope.xlsx',
                'md5': '0' * 32, 'load_ref': 'a test',
                'slab_code': 'TYPE_1', 'effective_month': JULY,
                'expect_sheets': [], 'blocks': []}
        spec.update(over)
        return spec

    def _run(self, spec):
        from unittest import mock
        with mock.patch.object(grid_parse_specs, 'REAL_BOOKS', (spec,)):
            call_command('grid_load_books')

    def test_a_spec_with_no_load_ref_is_refused(self):
        spec = self._spec()
        spec.pop('load_ref')
        with self.assertRaises(CommandError) as caught:
            self._run(spec)
        self.assertIn('load_ref', str(caught.exception))

    def test_an_empty_load_ref_is_refused_too(self):
        with self.assertRaises(CommandError) as caught:
            self._run(self._spec(load_ref=''))
        self.assertIn('load_ref', str(caught.exception))

    def test_the_load_ref_is_checked_before_the_book_is_opened(self):
        """The refusal must not depend on the file being there - a spec
        that cannot name its act has no business opening a rate book."""
        spec = self._spec(path_rel='client_data/does-not-exist.xlsx')
        spec.pop('load_ref')
        with self.assertRaises(CommandError) as caught:
            self._run(spec)
        self.assertIn('load_ref', str(caught.exception))
        self.assertNotIn('book not found', str(caught.exception))

    def test_a_spec_with_a_load_ref_gets_past_the_provenance_check(self):
        """The guard must refuse ONLY the missing provenance - with one
        present the command proceeds to the next check (the file)."""
        with self.assertRaises(CommandError) as caught:
            self._run(self._spec())
        self.assertIn('book not found', str(caught.exception))


class MayJuneMotorBookTests(SimpleTestCase):
    """s109 follow-on 10: the May-June MOTOR block loads, minus the six Cat B
    cells the May-June 85% book computes over its own comparison strip.
    Against the REAL books on disk; skipped where they are absent."""

    def setUp(self):
        for spec in (grid_parse_specs.MAYJUN_MOTOR_BOOKS
                     + (grid_parse_specs.BOOK_85, grid_parse_specs.BOOK_70)):
            if not os.path.exists(book_path(spec)):
                self.skipTest('client_data book not present: %s'
                              % spec['path_rel'])

    @staticmethod
    def _motor_cells(spec):
        book = grid_loader.parse_book(book_path(spec), spec)
        blocking = [f for f in book.findings
                    if f.severity == grid_loader.SEV_BLOCKING]
        assert not blocking, (spec['label'], blocking)
        parsed = [b.block_id for b in book.blocks if b.parsed]
        assert 'motor_main' in parsed, (spec['label'], parsed)
        if spec in grid_parse_specs.MAYJUN_MOTOR_BOOKS:
            assert parsed == ['motor_main'], (spec['label'], parsed)
        block = [b for b in book.blocks if b.block_id == 'motor_main'][0]
        by_id = {b['block_id']: b for b in spec['blocks']}
        grid_loader.lint_parsed_block(block, by_id['motor_main'])
        assert not block.blocking, (spec['label'],
                                    [f.code for f in block.blocking])
        return {(tuple(sorted(c.key.items())),
                 str(grid_loader.displayed_rate(c)), c.basis)
                for c in block.cells}

    def test_the_specs_pin_the_may_june_files_and_parse_motor_only(self):
        for spec, whole in ((grid_parse_specs.BOOK_85_MAYJUN_MOTOR,
                             grid_parse_specs.BOOK_85_MAYJUN),
                            (grid_parse_specs.BOOK_70_MAYJUN_MOTOR,
                             grid_parse_specs.BOOK_70_MAYJUN)):
            self.assertEqual((spec['path_rel'], spec['md5'],
                              spec['slab_code'], spec['effective_month']),
                             (whole['path_rel'], whole['md5'],
                              whole['slab_code'], MAYJUN))
            self.assertIn('MAYJUN-MOTOR', spec['load_ref'])
            self.assertEqual({str(b['product']) for b in parsed_blocks(spec)},
                             {str(models.ProductLine.MOTOR)})

    def test_the_70_may_june_motor_block_equals_july_on_every_cell(self):
        mayjun = self._motor_cells(grid_parse_specs.BOOK_70_MAYJUN_MOTOR)
        july = self._motor_cells(grid_parse_specs.BOOK_70)
        self.assertTrue(mayjun)
        self.assertEqual(mayjun, july)

    def test_the_85_may_june_motor_block_equals_july_on_every_cell(self):
        """With the five hazard Cat B cells undeclared, what loads is exactly
        what July loads - the July book leaves those five cells blank."""
        mayjun = self._motor_cells(grid_parse_specs.BOOK_85_MAYJUN_MOTOR)
        july = self._motor_cells(grid_parse_specs.BOOK_85)
        self.assertTrue(mayjun)
        self.assertEqual(mayjun, july)

    def test_the_hazard_cells_are_the_formula_cells_july_left_blank(self):
        """Derived from the books, never from a list: every Cat B cell of
        the motor block that the May-June 85% book holds as a formula over
        the V column while the July 85% book holds nothing (or '-') is one
        of MAYJUN_85_CAT_B_HAZARD_ROWS - and every row listed is one."""
        mj = openpyxl.load_workbook(
            book_path(grid_parse_specs.BOOK_85_MAYJUN_MOTOR),
            data_only=False)['Motor_ Grids']
        jul = openpyxl.load_workbook(
            book_path(grid_parse_specs.BOOK_85), data_only=True)['Motor_ Grids']
        hazard = set()
        for row in grid_parse_specs._MOTOR_ROWS_85:
            formula = mj['D%d' % row].value
            july_value = jul['D%d' % row].value
            if (isinstance(formula, str) and formula.startswith('=V')
                    and july_value in (None, '', '-')):
                hazard.add(row)
        self.assertEqual(hazard, set(grid_parse_specs.MAYJUN_85_CAT_B_HAZARD_ROWS))

    def test_the_motor_dimensions_are_the_shared_declarations(self):
        """Loading May-June motor must write nothing to the live RateDimension
        rows July resolves through."""
        for mj, jul in ((grid_parse_specs.BOOK_85_MAYJUN_MOTOR,
                         grid_parse_specs.BOOK_85),
                        (grid_parse_specs.BOOK_70_MAYJUN_MOTOR,
                         grid_parse_specs.BOOK_70)):
            m = [b for b in parsed_blocks(mj)][0]['dimensions']
            j = [b for b in parsed_blocks(jul)
                 if b['block_id'] == 'motor_main'][0]['dimensions']
            self.assertEqual(m, j)
