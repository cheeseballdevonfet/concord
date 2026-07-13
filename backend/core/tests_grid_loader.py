"""S-3 loader + lint tests, on SYNTHETIC workbooks that mirror the real
books' verified quirks (fractions-of-1, text-rates in labels, dashes as
ABSENT, '#REF!' artifacts, hidden sheets, category-list header cells).
No client data, no committed binaries.

Every lint rule is proven BOTH WAYS (bad data -> finding; clean data ->
silence), and the persist path is proven to: refuse BLOCKING findings,
create DRAFT only (never ACTIVE), audit EVERY grid-table write
(GAP-S2i(e)/(f)), and refuse lossy rate quantization.
"""
import io
from datetime import date
from decimal import Decimal

import openpyxl
from django.test import SimpleTestCase, TestCase

from core import grid_loader, models

MONTH = date(2026, 7, 1)


def build_book(sheets, hidden=()):
    """{sheet: {coord: value}} -> BytesIO workbook."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, cells in sheets.items():
        ws = wb.create_sheet(name)
        for coord, value in cells.items():
            ws[coord] = value
        if name in hidden:
            ws.sheet_state = 'hidden'
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return buf


HEALTH_DIMS = {
    'rate_row': {'vocab': ['ACME', 'ZENITH'],
                 'match_kind': models.DimensionMatchKind.MEMBERSHIP,
                 'source_ref': 'synth_rate_row', 'weight': 2},
    'business_type': {'vocab': ['FRESH', 'PORTABILITY', 'RENEWAL'],
                      'weight': 1},
}

HEALTH_SHEET = {
    'B2': 'Partner Health Grid',
    'B7': 'Acme General', 'C7': 0.29142857142857137, 'D7': 0,
    'B8': 'Zenith Insurance', 'C8': 0.24, 'D8': '-',
    # E column deliberately blank for row 7/8 (absent cells).
}

HEALTH_BLOCK = {
    'block_id': 'health_main', 'sheet': 'SynthHealth',
    'product': models.ProductLine.HEALTH,
    'title_cell': 'B2', 'expect_title': 'Partner Health Grid',
    'dimensions': HEALTH_DIMS,
    'tables': [{
        'kind': 'row_matrix',
        'rows': {7: {'rate_row': 'ACME'}, 8: {'rate_row': 'ZENITH'}},
        'columns': {'C': {'business_type': 'FRESH'},
                    'D': {'business_type': 'PORTABILITY'},
                    'E': {'business_type': 'RENEWAL'}},
    }],
    'memberships': [{
        'name': 'synth_rate_row', 'source_field': 'insurer',
        'cells': {'B7': 'ACME', 'B8': 'ZENITH'},
    }],
}

MOTOR_SHEET = {
    'B2': 'Partner Motor Grid',
    'C4': 'Go Digit, Tata,Kotak',
    'D4': 'Iffco Tokio,New India',
    'B6': '4W-PVT(OD/Bundle/Comprehensive)', 'C6': 0.15, 'D6': 0.09,
    'B11': "2W-PVT(only TP 'Motor Bike' - GO Digit)",
    'C11': 'Go Digit - 27%', 'D11': 0,
    'B13': 'PVT-Misc broken', 'C13': '#REF!', 'D13': 20,
}

MOTOR_DIMS = {
    'vehicle_row': {'vocab': ['PVT_OD_PKG', 'TP_BIKE_GODIGIT', 'MISC'],
                    'weight': 2},
    'category': {'vocab': ['CAT_A', 'CAT_B'], 'weight': 1},
}

MOTOR_BLOCK = {
    'block_id': 'motor_main', 'sheet': 'SynthMotor',
    'product': models.ProductLine.MOTOR,
    'title_cell': 'B2', 'expect_title': 'Partner Motor Grid',
    'dimensions': MOTOR_DIMS,
    'tables': [{
        'kind': 'row_matrix',
        'rows': {
            6: {'vehicle_row': 'PVT_OD_PKG', '_basis': 'OD',
                '_matrix': [('PVT_CAR', 'BUNDLE'), ('PVT_CAR', 'OD'),
                            ('PVT_CAR', 'PACKAGE_COMPREHENSIVE')]},
            11: {'vehicle_row': 'TP_BIKE_GODIGIT',
                 '_matrix': [('TWO_WHEELER', 'TP')]},
            13: {'vehicle_row': 'MISC'},
        },
        'columns': {'C': {'category': 'CAT_A'},
                    'D': {'category': 'CAT_B'}},
    }],
    'memberships': [{
        'name': 'motor_insurer_category', 'source_field': 'insurer',
        'cells': {'C4': 'CAT_A', 'D4': 'CAT_B'},
    }],
}

BOOK_SPEC = {
    'label': 'synthetic book',
    'expect_sheets': ['SynthHealth', 'SynthMotor'],
    'blocks': [HEALTH_BLOCK, MOTOR_BLOCK],
}


def parse_synth(hidden=('SynthMotor',)):
    buf = build_book({'SynthHealth': HEALTH_SHEET,
                      'SynthMotor': MOTOR_SHEET}, hidden=hidden)
    return grid_loader.parse_book(buf, BOOK_SPEC)


class RateValueParseTests(SimpleTestCase):

    def test_fraction_full_precision(self):
        kind, pct, _ = grid_loader.parse_rate_value(0.29142857142857137)
        self.assertEqual(kind, 'rate')
        self.assertEqual(pct, Decimal('29.142857142857137'))

    def test_explicit_zero_is_a_rate_not_absent(self):
        kind, pct, _ = grid_loader.parse_rate_value(0)
        self.assertEqual((kind, pct), ('rate', Decimal('0')))

    def test_dash_blank_none_are_absent(self):
        for raw in (None, '', '   ', '-'):
            kind, pct, _ = grid_loader.parse_rate_value(raw)
            self.assertEqual((kind, pct), ('absent', None), repr(raw))

    def test_text_rate_extracted(self):
        kind, pct, note = grid_loader.parse_rate_value('Go Digit - 27%')
        self.assertEqual((kind, pct), ('text_rate', Decimal('27')))
        self.assertIn('Go Digit', note)
        kind, pct, _ = grid_loader.parse_rate_value('Tata, Reliance - 22%')
        self.assertEqual((kind, pct), ('text_rate', Decimal('22')))

    def test_artifacts_and_magnitudes_error(self):
        for raw in ('#REF!', 'no rate here', 20, 1.5, -0.1, True):
            kind, _pct, _ = grid_loader.parse_rate_value(raw)
            self.assertEqual(kind, 'error', repr(raw))

    def test_full_fraction_one_is_hundred_percent(self):
        kind, pct, _ = grid_loader.parse_rate_value(1)
        self.assertEqual((kind, pct), ('rate', Decimal('100')))

    def test_split_insurer_list(self):
        self.assertEqual(
            grid_loader.split_insurer_list('Go Digit, Tata,Kotak\nZuno'),
            ['Go Digit', 'Tata', 'Kotak', 'Zuno'])


class ParseBookTests(SimpleTestCase):

    def test_parse_quirks_end_to_end(self):
        book = parse_synth()
        health = book.blocks[0]
        motor = book.blocks[1]
        # Health: 3 real cells (fraction, explicit 0, 0.24); dash+blanks
        # are ABSENT (row7 E, row8 D dash, row8 E) - never 0-cells.
        self.assertTrue(health.parsed)
        self.assertEqual(health.stats['cells'], 3)
        self.assertEqual(health.stats['absent_cells'], 3)
        acme_fresh = next(c for c in health.cells
                          if c.key == {'rate_row': 'ACME',
                                       'business_type': 'FRESH'})
        # Full precision survives the pipeline (the synthetic openpyxl
        # write path shortens the float's last digit vs the real books'
        # 17-digit XML text - lossless parsing itself is proven in
        # RateValueParseTests directly on the raw value).
        self.assertTrue(str(acme_fresh.rate_pct)
                        .startswith('29.14285714285714'),
                        acme_fresh.rate_pct)
        self.assertNotEqual(acme_fresh.rate_pct,
                            acme_fresh.rate_pct.quantize(
                                grid_loader.RATE_QUANTUM))
        self.assertEqual(acme_fresh.basis, str(models.RateBasis.NET))
        # Motor: text-rate extracted; '#REF!' + magnitude-20 are BLOCKING.
        self.assertEqual(motor.stats['text_rate_cells'], 1)
        codes = [f.code for f in motor.blocking]
        self.assertEqual(codes.count('cell_unparseable'), 2)
        bike = next(c for c in motor.cells
                    if c.key.get('vehicle_row') == 'TP_BIKE_GODIGIT'
                    and c.key.get('category') == 'CAT_A')
        self.assertTrue(bike.from_text)
        self.assertEqual(bike.rate_pct, Decimal('27'))
        # OD basis rode the row fragment.
        pvt = next(c for c in motor.cells
                   if c.key.get('vehicle_row') == 'PVT_OD_PKG'
                   and c.key.get('category') == 'CAT_A')
        self.assertEqual(pvt.basis, str(models.RateBasis.OD))
        # Membership lists parsed from header cells.
        cat = motor.memberships[0]
        self.assertIn(('Go Digit', 'CAT_A', 'SynthMotor!C4'), cat.entries)
        self.assertIn(('New India', 'CAT_B', 'SynthMotor!D4'),
                      cat.entries)

    def test_hidden_sheet_parsed_and_flagged(self):
        book = parse_synth(hidden=('SynthMotor',))
        self.assertEqual(book.hidden_sheets, ['SynthMotor'])
        self.assertTrue(any(f.code == 'hidden_sheet'
                            for f in book.findings))
        self.assertTrue(book.blocks[1].cells)   # hidden != skipped

    def test_title_mismatch_blocks_block(self):
        sheets = {'SynthHealth': dict(HEALTH_SHEET, B2='Moved Title'),
                  'SynthMotor': MOTOR_SHEET}
        book = grid_loader.parse_book(build_book(sheets), BOOK_SPEC)
        health = book.blocks[0]
        self.assertFalse(health.parsed)
        self.assertEqual([f.code for f in health.blocking],
                         ['title_mismatch'])
        self.assertEqual(health.cells, [])

    def test_sheet_inventory_change_blocks_book(self):
        buf = build_book({'SynthHealth': HEALTH_SHEET,
                          'SynthMotor': MOTOR_SHEET,
                          'NewSheet': {'A1': 'surprise'}})
        book = grid_loader.parse_book(buf, BOOK_SPEC)
        self.assertEqual([f.code for f in book.findings],
                         ['sheet_inventory_changed'])
        self.assertEqual(book.blocks, [])

    def test_enumerated_unparsed_block(self):
        spec = dict(BOOK_SPEC, blocks=[
            dict(HEALTH_BLOCK, parse=False,
                 skip_reason='OQ-15: block not pinned in force')])
        book = grid_loader.parse_book(
            build_book({'SynthHealth': HEALTH_SHEET,
                        'SynthMotor': MOTOR_SHEET}), spec)
        block = book.blocks[0]
        self.assertFalse(block.parsed)
        self.assertEqual(block.cells, [])
        self.assertTrue(any(f.code == 'block_enumerated_unparsed'
                            for f in block.findings))


class DbFreeLintTests(SimpleTestCase):

    def test_vocab_lint_both_ways(self):
        book = parse_synth()
        health = book.blocks[0]
        self.assertEqual(
            grid_loader.lint_vocabulary(health, HEALTH_BLOCK), [])
        bad_block = dict(HEALTH_BLOCK, tables=[{
            'kind': 'row_matrix',
            'rows': {7: {'rate_row': 'NOT_IN_VOCAB'}},
            'columns': {'C': {'business_type': 'FRESH'}},
        }])
        book2 = grid_loader.parse_book(
            build_book({'SynthHealth': HEALTH_SHEET,
                        'SynthMotor': MOTOR_SHEET}),
            dict(BOOK_SPEC, blocks=[bad_block, MOTOR_BLOCK]))
        findings = grid_loader.lint_vocabulary(book2.blocks[0],
                                               bad_block)
        self.assertEqual([f.code for f in findings],
                         ['token_not_in_vocabulary'])
        # And an undeclared dimension is its own BLOCKING code.
        undeclared = dict(bad_block, dimensions={
            'business_type': HEALTH_DIMS['business_type']})
        findings = grid_loader.lint_vocabulary(book2.blocks[0],
                                               undeclared)
        self.assertIn('unknown_dimension', [f.code for f in findings])

    def test_membership_disjointness_both_ways(self):
        book = parse_synth()
        self.assertEqual(
            grid_loader.lint_membership_disjoint(book.blocks[1]), [])
        # An insurer literally named like a group token collides (the
        # casefolded compare catches 'Cat_A' vs 'CAT_A' too).
        collide = grid_loader.ParsedBlock(
            block_id='x', sheet='s', product='MOTOR')
        collide.memberships = [grid_loader.ParsedMembership(
            name='m', source_field='insurer',
            entries=[('Cat_A', 'CAT_A', 's!C4')])]
        codes = [f.code for f in
                 grid_loader.lint_membership_disjoint(collide)]
        self.assertEqual(codes, ['membership_vocab_collision'])
        # One source token -> two groups is ambiguous.
        ambiguous = grid_loader.ParsedBlock(
            block_id='x', sheet='s', product='MOTOR')
        ambiguous.memberships = [grid_loader.ParsedMembership(
            name='m', source_field='insurer',
            entries=[('Tata', 'CAT_A', 's!C4'), ('Tata', 'CAT_B',
                                                 's!D4')])]
        codes = [f.code for f in
                 grid_loader.lint_membership_disjoint(ambiguous)]
        self.assertEqual(codes, ['membership_ambiguous'])

    def test_motor_matrix_crosscheck_both_ways(self):
        book = parse_synth()
        motor = book.blocks[1]
        self.assertEqual(grid_loader.lint_motor_basis_matrix(motor), [])
        # Flip the annotated PVT row to NET -> contradiction with 1.3.
        bad = grid_loader.ParsedBlock(block_id='x', sheet='s',
                                      product='MOTOR')
        bad.cells = [grid_loader.ParsedCell(
            key={'vehicle_row': 'PVT_OD_PKG'}, rate_pct=Decimal('15'),
            basis=str(models.RateBasis.NET), source_cell='s!C6',
            raw_value=0.15,
            matrix_refs=(('PVT_CAR', 'BUNDLE'),))]
        codes = [f.code for f in grid_loader.lint_motor_basis_matrix(bad)]
        self.assertEqual(codes, ['basis_contradicts_matrix'])
        # An annotation outside the 1.3 matrix is a spec error.
        bad.cells[0].matrix_refs = (('PVT_CAR', 'NOT_A_TYPE'),)
        codes = [f.code for f in grid_loader.lint_motor_basis_matrix(bad)]
        self.assertEqual(codes, ['matrix_ref_unknown'])

    def test_rate_precision_warn(self):
        book = parse_synth()
        health = book.blocks[0]
        findings = grid_loader.lint_rate_precision(health)
        # Exactly the exact-fraction cell trips the 4dp warning.
        self.assertEqual([f.code for f in findings], ['rate_exceeds_4dp'])
        self.assertEqual(findings[0].severity, grid_loader.SEV_WARN)
        self.assertIn('SynthHealth!C7', findings[0].where)


class DbLintTests(TestCase):

    def _rule(self, code, priority, outcome, value=None, product='SME'):
        return models.RateRule.objects.create(
            product=product, code=code, priority=priority,
            condition={}, required_inputs=[], outcome_type=outcome,
            outcome_value=value,
            is_terminal=(outcome in models.TERMINAL_RULE_OUTCOMES),
            reason='synthetic', effective_month=MONTH)

    def test_delta_priority_lint_both_ways(self):
        delta = models.RateRuleOutcome.RATE_DELTA
        self._rule('LIFE_FRESH_ADD', 10, delta, Decimal('0.25'))
        self._rule('EMI_DISCOUNT', 90, delta, Decimal('-5'))
        self.assertEqual(
            grid_loader.lint_delta_priority('SME', MONTH), [])
        # EMI not last -> finding.
        models.RateRule.objects.filter(code='EMI_DISCOUNT').update(
            priority=5)
        codes = [f.code for f in
                 grid_loader.lint_delta_priority('SME', MONTH)]
        self.assertIn('absolute_delta_not_last', codes)
        # Tie between deltas -> finding.
        models.RateRule.objects.filter(code='EMI_DISCOUNT').update(
            priority=10)
        codes = [f.code for f in
                 grid_loader.lint_delta_priority('SME', MONTH)]
        self.assertIn('delta_priority_tie', codes)

    def test_rule_basis_guard_both_ways(self):
        self._rule('SME_PA_FLAT', 20, models.RateRuleOutcome.FORCE_RATE,
                   Decimal('5'))
        self.assertEqual(
            grid_loader.lint_rule_basis_guard('SME', MONTH,
                                              has_od_cells=False), [])
        codes = [f.code for f in grid_loader.lint_rule_basis_guard(
            'SME', MONTH, has_od_cells=True)]
        self.assertEqual(codes, ['force_rate_od_conflict'])

    def test_dimension_audit_lint_both_ways(self):
        models.RateDimension.objects.create(
            product='HEALTH', name='unaudited_dim',
            match_kind=models.DimensionMatchKind.EXACT,
            source_ref='plan_type', specificity_weight=1)
        codes = [f.code for f in
                 grid_loader.lint_dimension_audit('HEALTH')]
        self.assertEqual(codes, ['dimension_unaudited'])


class PersistDraftTests(TestCase):

    def setUp(self):
        self.slab = models.PartnerSlab.objects.create(
            code='SYN_A', label='Synthetic A')

    def _clean_health_block(self):
        # A lint-clean, 4dp-safe health block (no exact fraction).
        sheet = dict(HEALTH_SHEET, C7=0.24)
        book = grid_loader.parse_book(
            build_book({'SynthHealth': sheet, 'SynthMotor': MOTOR_SHEET}),
            BOOK_SPEC)
        block = book.blocks[0]
        grid_loader.lint_parsed_block(block, HEALTH_BLOCK)
        return block

    def test_persist_draft_full_audit_coverage(self):
        block = self._clean_health_block()
        self.assertEqual(block.blocking, [])
        version = grid_loader.persist_draft(
            block, HEALTH_BLOCK, self.slab, MONTH)
        # DRAFT only - activation is the finance-gated bless act.
        self.assertEqual(version.status, models.GridVersionStatus.DRAFT)
        self.assertEqual(
            models.RateGridVersion.objects.exclude(
                status=models.GridVersionStatus.DRAFT).count(), 0)
        self.assertEqual(version.cells.count(), 3)
        # (e): dimensions exist WITH audit coverage.
        self.assertEqual(grid_loader.lint_dimension_audit('HEALTH'), [])
        # (f): every grid write audited.
        self.assertEqual(grid_loader.lint_grid_write_audit(version), [])
        # Membership entries audited too.
        self.assertEqual(models.AuditLog.objects.filter(
            action='MEMBERSHIP_ENTRY_CREATED').count(), 2)
        # Cell provenance carries the source cell.
        cell = version.cells.get(key_signature='business_type=FRESH|'
                                               'rate_row=ACME')
        self.assertIn('SynthHealth!C7', cell.note)
        self.assertEqual(cell.rate, Decimal('24.0000'))

    def test_persist_refuses_blocking_findings(self):
        book = parse_synth()
        motor = book.blocks[1]     # carries cell_unparseable BLOCKINGs
        with self.assertRaises(ValueError) as ctx:
            grid_loader.persist_draft(motor, MOTOR_BLOCK, self.slab,
                                      MONTH)
        self.assertIn('cell_unparseable', str(ctx.exception))
        self.assertEqual(models.RateGridVersion.objects.count(), 0)
        self.assertEqual(models.RateGridCell.objects.count(), 0)

    def test_persist_refuses_lossy_rate(self):
        book = parse_synth()
        health = book.blocks[0]    # 29.142857...% does not fit 4dp
        grid_loader.lint_parsed_block(health, HEALTH_BLOCK)
        self.assertEqual(health.blocking, [])   # WARN only at lint...
        with self.assertRaises(ValueError) as ctx:
            grid_loader.persist_draft(health, HEALTH_BLOCK, self.slab,
                                      MONTH)
        self.assertIn('4dp', str(ctx.exception))   # ...hard stop here
        self.assertEqual(models.RateGridVersion.objects.count(), 0)

    def test_dimension_vocab_change_is_audited(self):
        block = self._clean_health_block()
        grid_loader.persist_draft(block, HEALTH_BLOCK, self.slab, MONTH)
        # Re-persist with a widened vocabulary -> audited UPDATE.
        widened = dict(HEALTH_BLOCK, dimensions=dict(
            HEALTH_DIMS, rate_row={'vocab': ['ACME', 'ZENITH', 'NOVA'],
                                   'weight': 2}))
        block2 = self._clean_health_block()
        grid_loader.persist_draft(block2, widened, self.slab,
                                  date(2026, 8, 1))
        entry = models.AuditLog.objects.get(
            action='RATE_DIMENSION_VOCAB_CHANGED')
        self.assertEqual(entry.before_values['vocabulary'],
                         ['ACME', 'ZENITH'])
        self.assertEqual(entry.after_values['vocabulary'],
                         ['ACME', 'NOVA', 'ZENITH'])
