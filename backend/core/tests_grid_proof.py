"""S-3 proof-harness tests: the oracle is proven BOTH WAYS.

GREEN - the oracle independently reproduces every hand-computed golden
synthetic case AND the real de-identified back-half anchors (within the
documented one-paisa float tolerance, GAP-S1d).
RED   - a perturbed figure is caught; corrupt inputs are refused; the
EXACT-vs-DISPLAYED representation switch (OQ-15(d)) demonstrably changes
the expected money, so the blessed representation is a config choice,
not rework.

INDEPENDENCE: the oracle must not import the engine - engine-vs-oracle
is the bless sprint's proof, and an oracle that calls the engine proves
nothing. A test enforces this structurally.
"""
from decimal import Decimal

from django.test import SimpleTestCase

from core import grid_proof
from core.golden_commission_cases import (ANCHOR_TOLERANCE,
                                          REAL_BACKHALF_ANCHORS,
                                          SYNTHETIC_CASES)


class OracleGoldenTests(SimpleTestCase):

    def test_synthetic_golden_cases_reproduced(self):
        # GREEN: the oracle's independent arithmetic lands every golden
        # figure exactly (these were hand-computed, triple-checked).
        for case in SYNTHETIC_CASES:
            expected = grid_proof.expected_money(
                rate_pct=case['referral_rate'],
                base_amount=case['net_premium'],
                gst_pct=case['gst_pct'],
                tds_pct=case['tds_pct'],
                gst_registered=case['gst_registered'])
            diffs = grid_proof.compare_money(expected, case['expected'])
            self.assertEqual(diffs, [], case['label'])

    def test_real_backhalf_anchors_within_tolerance(self):
        # GREEN vs REALITY: the back-half oracle reproduces the client's
        # real May-2026 figures within one paisa (the source sheet keeps
        # full float precision; we round each figure - GAP-S1d).
        for anchor in REAL_BACKHALF_ANCHORS:
            out = grid_proof.expected_money_from_gross(
                anchor['gross_referral'],
                anchor['gst_pct'] if anchor['gst_registered'] else None,
                anchor['tds_pct'], anchor['gst_registered'])
            actual = {
                'gross_referral': anchor['gross_referral'],
                'gst_amount': anchor['real_gst'],
                'final_referral': (anchor['gross_referral']
                                   + anchor['real_gst']),
                'tds_amount': anchor['real_tds'],
                'net_payable': anchor['real_net'],
            }
            diffs = grid_proof.compare_money(out, actual,
                                             tolerance=ANCHOR_TOLERANCE)
            self.assertEqual(diffs, [],
                             'anchor gross=%s' % anchor['gross_referral'])

    def test_perturbation_is_caught(self):
        # RED: one paisa off on any figure fails the proof.
        case = SYNTHETIC_CASES[0]
        expected = grid_proof.expected_money(
            case['referral_rate'], case['net_premium'], case['gst_pct'],
            case['tds_pct'], case['gst_registered'])
        for field in grid_proof.MONEY_FIELDS:
            actual = dict(case['expected'])
            actual[field] = actual[field] + Decimal('0.01')
            diffs = grid_proof.compare_money(expected, actual)
            self.assertEqual([d[0] for d in diffs], [field])
        # A missing figure is a mismatch too - silence never passes.
        actual = dict(case['expected'])
        del actual['tds_amount']
        diffs = grid_proof.compare_money(expected, actual)
        self.assertIn('tds_amount', [d[0] for d in diffs])


class RateRepresentationTests(SimpleTestCase):
    # A real 85-book fraction: Health Manipal Fresh >=10L cell
    # 0.29142857142857137 -> 29.142857142857137 percent, displayed 29%.
    FRACTION_PCT = Decimal('29.142857142857137')

    def test_displayed_rounding_matches_book_convention(self):
        # Verified display pairs from the s24 vet: 14.571->15, 12.143->12.
        for raw, want in (('29.142857142857137', '29'),
                          ('14.571', '15'), ('12.143', '12'),
                          ('26.714285714285713', '27')):
            self.assertEqual(
                grid_proof.represent_rate(
                    Decimal(raw), grid_proof.RATE_REPR_DISPLAYED),
                Decimal(want))

    def test_exact_vs_displayed_changes_the_money(self):
        # OQ-15(d) is LIVE as a switch: same cell, same base, different
        # blessed representation -> different expected gross. The bless
        # proof must run under the finance-answered one.
        kw = dict(base_amount=Decimal('118000.00'),
                  gst_pct=Decimal('18'), tds_pct=Decimal('2'),
                  gst_registered=True)
        exact = grid_proof.expected_money(
            self.FRACTION_PCT, rate_repr=grid_proof.RATE_REPR_EXACT, **kw)
        displayed = grid_proof.expected_money(
            self.FRACTION_PCT, rate_repr=grid_proof.RATE_REPR_DISPLAYED,
            **kw)
        self.assertEqual(exact['rate_pct_used'], self.FRACTION_PCT)
        self.assertEqual(displayed['rate_pct_used'], Decimal('29'))
        self.assertNotEqual(exact['gross_referral'],
                            displayed['gross_referral'])
        # And the difference is exactly what compare_money would flag.
        diffs = grid_proof.compare_money(exact, displayed)
        self.assertTrue(any(d[0] == 'gross_referral' for d in diffs))

    def test_unknown_representation_refused(self):
        with self.assertRaises(ValueError):
            grid_proof.represent_rate(Decimal('10'), 'ROUNDED_DOWN')

    def test_displayed_respects_the_cells_own_precision(self):
        # OQ-15(d) executor finding (2026-08-03, BLESS-signoff-ANSWER-LOG):
        # the books format rate cells at 0/1/2 decimals and the printed PDF
        # cards carry exactly those renderings (0.75 / 1.50 / 11.5 / 21.5).
        # DISPLAYED therefore renders at the CELL's precision, HALF_UP.
        for raw, decimals, want in (
                ('29.142857142857137', 0, '29'),
                ('11.499999999999999', 1, '11.5'),
                ('2.7999999999999997', 1, '2.8'),
                ('22.500000000000003', 1, '22.5'),
                ('0.7500', 2, '0.75'),
                ('1.500', 2, '1.50'),
                ('21.249999999999997', 0, '21')):
            self.assertEqual(
                grid_proof.represent_rate(
                    Decimal(raw), grid_proof.RATE_REPR_DISPLAYED,
                    display_decimals=decimals),
                Decimal(want), '%s @%sdp' % (raw, decimals))

    def test_display_decimals_changes_the_expected_money(self):
        # A 0.0%-formatted cell (renders 11.5) derives DIFFERENT money
        # than a blanket-integer read (12) - the proof must run at the
        # cell's true display precision.
        kw = dict(base_amount=Decimal('118000.00'), gst_pct=Decimal('18'),
                  tds_pct=Decimal('2'), gst_registered=True,
                  rate_repr=grid_proof.RATE_REPR_DISPLAYED)
        one_dp = grid_proof.expected_money(
            Decimal('11.499999999999999'), display_decimals=1, **kw)
        integer = grid_proof.expected_money(
            Decimal('11.499999999999999'), display_decimals=0, **kw)
        self.assertEqual(one_dp['rate_pct_used'], Decimal('11.5'))
        self.assertEqual(integer['rate_pct_used'], Decimal('11'))
        self.assertNotEqual(one_dp['gross_referral'],
                            integer['gross_referral'])

    def test_display_decimals_out_of_column_refused(self):
        # >4dp could not be stored in the 4dp rate column - refuse, never
        # silently truncate the displayed value.
        with self.assertRaises(ValueError):
            grid_proof.represent_rate(
                Decimal('10'), grid_proof.RATE_REPR_DISPLAYED,
                display_decimals=5)


class OracleRefusalTests(SimpleTestCase):

    def test_negative_inputs_refused(self):
        good = dict(rate_pct=Decimal('10'), base_amount=Decimal('100'),
                    gst_pct=Decimal('18'), tds_pct=Decimal('2'),
                    gst_registered=True)
        for field, bad in (('rate_pct', Decimal('-1')),
                           ('base_amount', Decimal('-100')),
                           ('gst_pct', Decimal('-18')),
                           ('tds_pct', Decimal('-2'))):
            kw = dict(good, **{field: bad})
            with self.assertRaises(ValueError, msg=field):
                grid_proof.expected_money(**kw)

    def test_float_inputs_refused(self):
        # A float rate would smuggle representation error into the oracle.
        with self.assertRaises(ValueError):
            grid_proof.expected_money(0.29, Decimal('100'), Decimal('18'),
                                      Decimal('2'), True)

    def test_cell_proof_rows_shape(self):
        rows = grid_proof.cell_proof_rows(
            [('cell_a', Decimal('10')), ('cell_b', Decimal('0'))],
            base_amount=Decimal('118000.00'), gst_pct=Decimal('18'),
            tds_pct=Decimal('2'), gst_registered=False)
        self.assertEqual(set(rows), {'cell_a', 'cell_b'})
        self.assertEqual(rows['cell_a']['gross_referral'],
                         Decimal('10000.00'))
        # An explicit 0-rate cell is a REAL 0.00 payout, not an error.
        self.assertEqual(rows['cell_b']['gross_referral'],
                         Decimal('0.00'))
        self.assertEqual(rows['cell_b']['net_payable'], Decimal('0.00'))

    def test_oracle_does_not_import_engine(self):
        # Structural independence: engine-vs-oracle must be a real proof,
        # so the oracle may not import the engine module at all. Checked
        # over the AST (prose in docstrings does not count).
        import ast
        import core.grid_proof as mod
        tree = ast.parse(open(mod.__file__, encoding='ascii').read())
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                for alias in node.names:
                    self.assertNotIn('engine', alias.name)
            elif isinstance(node, ast.ImportFrom):
                self.assertNotIn('engine', node.module or '')
                for alias in node.names:
                    self.assertNotIn('engine', alias.name)
