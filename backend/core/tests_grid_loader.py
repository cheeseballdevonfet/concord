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


def build_book(sheets, hidden=(), formats=None):
    """{sheet: {coord: value}} -> BytesIO workbook. `formats` optionally
    maps {sheet: {coord: number_format}} so tests can mirror the real
    books' percent display formats ('0%' / '0.0%' / '0.00%')."""
    wb = openpyxl.Workbook()
    wb.remove(wb.active)
    for name, cells in sheets.items():
        ws = wb.create_sheet(name)
        for coord, value in cells.items():
            ws[coord] = value
        for coord, fmt in ((formats or {}).get(name) or {}).items():
            ws[coord].number_format = fmt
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

    def _unaudited_version_lint_codes(self):
        """The lint's RED state, produced the only way the platform allows.
        AuditLog refuses delete() ("append-only"), so the unaudited write is
        MADE rather than faked: a version and a cell created straight
        through the ORM, bypassing persist_draft - which is precisely the
        write the lint exists to catch."""
        naked = models.RateGridVersion.objects.create(
            product=models.ProductLine.HEALTH,
            partner_slab=self.slab, effective_month=MONTH,
            status=models.GridVersionStatus.DRAFT)
        models.RateGridCell.objects.create(
            version=naked, key={'rate_row': 'ACME'}, rate=Decimal('11'))
        self.assertFalse(
            models.AuditLog.objects.filter(
                entity_type='RateGridVersion',
                entity_id=str(naked.pk)).exists(),
            'the premise: this version was written with no audit row')
        return [f.code for f in grid_loader.lint_grid_write_audit(naked)]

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
        # ... AND THE LINT CAN ACTUALLY FIRE. s107 follow-on 48
        # (AUD-A2-005 site 12): this assertion was the lint's only call
        # site repo-wide, and a lint that has never been seen RED is a
        # claim, not a check - an empty list is what a function returning
        # [] unconditionally also gives.
        codes = self._unaudited_version_lint_codes()
        self.assertIn('version_write_unaudited', codes)
        self.assertIn('cell_write_unaudited', codes)
        # The audited version is still green - the lint discriminates.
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


# --------------------------------------------------------------------------
# OQ-15(d) DISPLAYED representation (BLESS step 3) - the displayed percent
# is the CELL'S OWN rendering (its number format), verified first-hand
# against the July books + the client's printed PDF cards (0.75 / 11.5 /
# 21.5 render as such - NOT blanket-integer). See BLESS-signoff-ANSWER-LOG.
# --------------------------------------------------------------------------

DISPLAY_FMTS = {'SynthHealth': {'C7': '0%', 'C8': '0.0%', 'D8': '0.00%'}}

DISPLAY_SHEET = {
    'B2': 'Partner Health Grid',
    'B7': 'Acme General', 'C7': 0.29142857142857137, 'D7': 0,
    # Formats mirror the real books: 0.0% renders one decimal (11.5%),
    # 0.00% two (0.75% - the Life renewal column).
    'B8': 'Zenith Insurance', 'C8': 0.11499999999999999, 'D8': 0.0075,
}


def parse_display_book():
    buf = build_book({'SynthHealth': DISPLAY_SHEET,
                      'SynthMotor': MOTOR_SHEET},
                     formats=DISPLAY_FMTS)
    return grid_loader.parse_book(buf, BOOK_SPEC)


class DisplayCaptureTests(SimpleTestCase):

    def test_parse_captures_display_decimals_per_cell(self):
        book = parse_display_book()
        health = book.blocks[0]
        by_coord = {c.source_cell.split('!')[1]: c for c in health.cells}
        self.assertEqual(by_coord['C7'].display_decimals, 0)
        self.assertEqual(by_coord['C8'].display_decimals, 1)
        self.assertEqual(by_coord['D8'].display_decimals, 2)
        # General-format numeric (openpyxl default): decimals UNKNOWN.
        self.assertIsNone(by_coord['D7'].display_decimals)

    def test_text_rate_has_no_format_decimals(self):
        book = parse_synth()
        motor = book.blocks[1]
        bike = next(c for c in motor.cells if c.from_text)
        self.assertIsNone(bike.display_decimals)


class DisplayedRateTests(SimpleTestCase):
    """displayed_rate is the loader's OWN implementation - deliberately
    independent of grid_proof.represent_rate, so the cell-by-cell proof
    genuinely cross-checks the two."""

    def _cell(self, rate, decimals, from_text=False):
        return grid_loader.ParsedCell(
            key={}, rate_pct=Decimal(rate), basis='NET',
            source_cell='S!A1', raw_value=None, from_text=from_text,
            display_decimals=decimals)

    def test_renders_at_the_cells_own_precision(self):
        for rate, decimals, want in (
                ('29.142857142857137', 0, '29'),
                ('11.499999999999999', 1, '11.5'),
                ('2.7999999999999997', 1, '2.8'),
                ('22.500000000000003', 1, '22.5'),
                ('0.7500', 2, '0.75'),
                ('1.500', 2, '1.50'),
                ('21.249999999999997', 0, '21'),
                ('14.571', 0, '15'),
                ('12.143', 0, '12')):
            got = grid_loader.displayed_rate(self._cell(rate, decimals))
            self.assertEqual(got, Decimal(want), '%s @%sdp' % (rate,
                                                               decimals))

    def test_text_rate_is_its_own_display(self):
        cell = self._cell('27', None, from_text=True)
        self.assertEqual(grid_loader.displayed_rate(cell), Decimal('27'))

    def test_zero_is_identity_even_with_unknown_format(self):
        self.assertEqual(grid_loader.displayed_rate(self._cell('0', None)),
                         Decimal('0'))

    def test_unknown_format_nonzero_is_refused(self):
        with self.assertRaises(ValueError) as ctx:
            grid_loader.displayed_rate(self._cell('12.5', None))
        self.assertIn('display', str(ctx.exception).lower())


class PersistDisplayedTests(TestCase):

    def setUp(self):
        self.slab = models.PartnerSlab.objects.create(
            code='SYN_D', label='Synthetic D')

    def _block(self):
        book = parse_display_book()
        block = book.blocks[0]
        grid_loader.lint_parsed_block(block, HEALTH_BLOCK)
        return block

    def test_displayed_persist_stores_the_rendered_rate(self):
        block = self._block()
        version = grid_loader.persist_draft(
            block, HEALTH_BLOCK, self.slab, MONTH,
            rate_repr=grid_loader.RATE_REPR_DISPLAYED)
        self.assertEqual(version.status, models.GridVersionStatus.DRAFT)
        by_sig = {c.key_signature: c for c in version.cells.all()}
        self.assertEqual(
            by_sig['business_type=FRESH|rate_row=ACME'].rate,
            Decimal('29.0000'))
        self.assertEqual(
            by_sig['business_type=FRESH|rate_row=ZENITH'].rate,
            Decimal('11.5000'))
        self.assertEqual(
            by_sig['business_type=PORTABILITY|rate_row=ZENITH'].rate,
            Decimal('0.7500'))
        # The quantize is the BLESSED act - audited with full provenance.
        audit = models.AuditLog.objects.filter(
            action='RATE_GRID_CELL_LOADED').first()
        self.assertEqual(audit.after_values['rate_repr'],
                         grid_loader.RATE_REPR_DISPLAYED)
        self.assertIn('source_rate_pct', audit.after_values)
        version_audit = models.AuditLog.objects.get(
            action='RATE_GRID_VERSION_DRAFTED')
        self.assertEqual(version_audit.after_values['rate_repr'],
                         grid_loader.RATE_REPR_DISPLAYED)

    def test_displayed_refuses_unknown_format_nonzero(self):
        # A nonzero numeric cell with a non-percent format has NO known
        # displayed value - LOUD refusal, never a guessed quantize.
        sheet = dict(DISPLAY_SHEET, D7=0.115)   # General format, nonzero
        buf = build_book({'SynthHealth': sheet,
                          'SynthMotor': MOTOR_SHEET},
                         formats=DISPLAY_FMTS)
        book = grid_loader.parse_book(buf, BOOK_SPEC)
        block = book.blocks[0]
        grid_loader.lint_parsed_block(block, HEALTH_BLOCK)
        with self.assertRaises(ValueError) as ctx:
            grid_loader.persist_draft(
                block, HEALTH_BLOCK, self.slab, MONTH,
                rate_repr=grid_loader.RATE_REPR_DISPLAYED)
        self.assertIn('display', str(ctx.exception).lower())
        self.assertEqual(models.RateGridVersion.objects.count(), 0)

    def test_exact_default_still_refuses_lossy(self):
        block = self._block()   # 29.142857...% does not fit 4dp
        with self.assertRaises(ValueError):
            grid_loader.persist_draft(block, HEALTH_BLOCK, self.slab,
                                      MONTH)

    def test_unknown_representation_refused(self):
        block = self._block()
        with self.assertRaises(ValueError):
            grid_loader.persist_draft(block, HEALTH_BLOCK, self.slab,
                                      MONTH, rate_repr='ROUNDED_DOWN')


class MembershipRepersistTests(TestCase):
    """Loading BOTH real books lands the same (product, name, month)
    MembershipTable twice: identical entries must be idempotent (no
    duplicate row, no duplicate audit), a cross-book member_value
    conflict must refuse LOUDLY (never silently merged into ambiguity)."""

    def setUp(self):
        self.slab_a = models.PartnerSlab.objects.create(
            code='SYN_MA', label='Synth A')
        self.slab_b = models.PartnerSlab.objects.create(
            code='SYN_MB', label='Synth B')

    def _clean_block(self, c7=0.24):
        sheet = dict(HEALTH_SHEET, C7=c7)
        book = grid_loader.parse_book(
            build_book({'SynthHealth': sheet, 'SynthMotor': MOTOR_SHEET}),
            BOOK_SPEC)
        block = book.blocks[0]
        grid_loader.lint_parsed_block(block, HEALTH_BLOCK)
        return block

    def test_identical_repersist_is_idempotent(self):
        grid_loader.persist_draft(self._clean_block(), HEALTH_BLOCK,
                                  self.slab_a, MONTH)
        grid_loader.persist_draft(self._clean_block(), HEALTH_BLOCK,
                                  self.slab_b, MONTH)
        table = models.MembershipTable.objects.get(
            product='HEALTH', name='synth_rate_row',
            effective_month=MONTH)
        self.assertEqual(table.entries.count(), 2)   # not 4
        self.assertEqual(models.AuditLog.objects.filter(
            action='MEMBERSHIP_ENTRY_CREATED').count(), 2)

    def test_conflicting_member_value_refuses_loudly(self):
        grid_loader.persist_draft(self._clean_block(), HEALTH_BLOCK,
                                  self.slab_a, MONTH)
        # "Second book" maps the same source spelling to the OTHER group.
        conflicted = dict(HEALTH_BLOCK, memberships=[{
            'name': 'synth_rate_row', 'source_field': 'insurer',
            'cells': {'B7': 'ZENITH', 'B8': 'ACME'},   # swapped groups
        }])
        sheet = dict(HEALTH_SHEET, C7=0.24)
        book = grid_loader.parse_book(
            build_book({'SynthHealth': sheet, 'SynthMotor': MOTOR_SHEET}),
            dict(BOOK_SPEC, blocks=[conflicted, MOTOR_BLOCK]))
        block = book.blocks[0]
        grid_loader.lint_parsed_block(block, conflicted)
        with self.assertRaises(ValueError) as ctx:
            grid_loader.persist_draft(block, conflicted, self.slab_b,
                                      MONTH)
        self.assertIn('conflict', str(ctx.exception).lower())


class BandSchemeSpecTests(TestCase):
    """Spec-declared band schemes load as audited versioned data (the
    grid's SA / PPT headers ARE part of the grid; the resolver needs the
    BandScheme rows or every banded cell blocks)."""

    def setUp(self):
        self.slab = models.PartnerSlab.objects.create(
            code='SYN_BS', label='Synth BS')
        self.spec = dict(HEALTH_BLOCK, band_schemes=[{
            'dimension_name': 'sa_band', 'source_field': 'sum_insured',
            'intervals': [
                {'label': 'SA_GTE_10L', 'lower': '1000000',
                 'lower_inclusive': True, 'upper': None,
                 'upper_inclusive': False},
                {'label': 'SA_LT_10L', 'lower': '0',
                 'lower_inclusive': True, 'upper': '1000000',
                 'upper_inclusive': False},
            ],
        }])

    def _clean_block(self):
        sheet = dict(HEALTH_SHEET, C7=0.24)
        book = grid_loader.parse_book(
            build_book({'SynthHealth': sheet, 'SynthMotor': MOTOR_SHEET}),
            BOOK_SPEC)
        block = book.blocks[0]
        grid_loader.lint_parsed_block(block, self.spec)
        return block

    def test_band_scheme_created_and_audited(self):
        grid_loader.persist_draft(self._clean_block(), self.spec,
                                  self.slab, MONTH)
        scheme = models.BandScheme.objects.get(
            product='HEALTH', dimension_name='sa_band',
            effective_month=MONTH, is_archived=False)
        self.assertEqual(scheme.source_field, 'sum_insured')
        intervals = {i.label: i for i in scheme.intervals.all()}
        self.assertEqual(set(intervals), {'SA_GTE_10L', 'SA_LT_10L'})
        # C1 (domain review 2026-07-15): exactly 10L falls GTE-side.
        self.assertTrue(intervals['SA_GTE_10L'].contains(
            Decimal('1000000')))
        self.assertFalse(intervals['SA_LT_10L'].contains(
            Decimal('1000000')))
        self.assertTrue(models.AuditLog.objects.filter(
            action='BAND_SCHEME_CREATED',
            entity_id=str(scheme.pk)).exists())

    def test_second_book_repersist_skips_existing_scheme(self):
        grid_loader.persist_draft(self._clean_block(), self.spec,
                                  self.slab, MONTH)
        slab_b = models.PartnerSlab.objects.create(
            code='SYN_BS2', label='Synth BS2')
        grid_loader.persist_draft(self._clean_block(), self.spec,
                                  slab_b, MONTH)
        self.assertEqual(models.BandScheme.objects.filter(
            product='HEALTH', dimension_name='sa_band').count(), 1)
        self.assertEqual(models.AuditLog.objects.filter(
            action='BAND_SCHEME_CREATED').count(), 1)

    def test_conflicting_scheme_source_refuses(self):
        grid_loader.persist_draft(self._clean_block(), self.spec,
                                  self.slab, MONTH)
        changed = dict(self.spec, band_schemes=[dict(
            self.spec['band_schemes'][0], source_field='net_premium')])
        slab_b = models.PartnerSlab.objects.create(
            code='SYN_BS3', label='Synth BS3')
        with self.assertRaises(ValueError):
            grid_loader.persist_draft(self._clean_block(), changed,
                                      slab_b, MONTH)


class ActivateVersionTests(TestCase):
    """BLESS step 5: DRAFT -> ACTIVE is an explicit, audited act that
    archives the superseded ACTIVE inside one transaction (the partial-
    unique key allows exactly one ACTIVE per product+slab+month)."""

    def setUp(self):
        self.slab = models.PartnerSlab.objects.create(
            code='SYN_ACT', label='Synth Act')

    def _draft(self, month=MONTH):
        return models.RateGridVersion.objects.create(
            product='HEALTH', partner_slab=self.slab,
            effective_month=month,
            status=models.GridVersionStatus.DRAFT,
            source_ref='synthetic')

    def test_activate_draft_becomes_active_and_audited(self):
        version = self._draft()
        grid_loader.activate_version(version)
        version.refresh_from_db()
        self.assertEqual(version.status, models.GridVersionStatus.ACTIVE)
        audit = models.AuditLog.objects.get(
            action='RATE_GRID_VERSION_ACTIVATED',
            entity_id=str(version.pk))
        self.assertIsNone(audit.after_values['superseded_version'])

    def test_activate_archives_the_superseded_active(self):
        first = self._draft()
        grid_loader.activate_version(first)
        second = self._draft()
        grid_loader.activate_version(second)
        first.refresh_from_db()
        second.refresh_from_db()
        self.assertEqual(first.status, models.GridVersionStatus.ARCHIVED)
        self.assertEqual(second.status, models.GridVersionStatus.ACTIVE)
        # Exactly one ACTIVE for the key survives.
        self.assertEqual(models.RateGridVersion.objects.filter(
            product='HEALTH', partner_slab=self.slab,
            effective_month=MONTH,
            status=models.GridVersionStatus.ACTIVE).count(), 1)
        archived_audit = models.AuditLog.objects.get(
            action='RATE_GRID_VERSION_ARCHIVED',
            entity_id=str(first.pk))
        self.assertEqual(archived_audit.after_values['superseded_by'],
                         second.pk)
        activated_audit = models.AuditLog.objects.get(
            action='RATE_GRID_VERSION_ACTIVATED',
            entity_id=str(second.pk))
        self.assertEqual(activated_audit.after_values['superseded_version'],
                         first.pk)

    def test_activate_refuses_non_draft(self):
        version = self._draft()
        grid_loader.activate_version(version)
        version.refresh_from_db()
        with self.assertRaises(ValueError):
            grid_loader.activate_version(version)   # already ACTIVE
        version.status = models.GridVersionStatus.ARCHIVED
        version.save(update_fields=['status'])
        with self.assertRaises(ValueError):
            grid_loader.activate_version(version)


class ParseBookMd5Tests(SimpleTestCase):

    def test_md5_pin_mismatch_blocks_book(self):
        buf = build_book({'SynthHealth': HEALTH_SHEET,
                          'SynthMotor': MOTOR_SHEET})
        spec = dict(BOOK_SPEC, md5='0' * 32)
        book = grid_loader.parse_book(buf, spec)
        self.assertEqual([f.code for f in book.findings],
                         ['book_md5_mismatch'])
        self.assertEqual(book.blocks, [])

    def test_md5_pin_match_parses(self):
        import hashlib
        buf = build_book({'SynthHealth': HEALTH_SHEET,
                          'SynthMotor': MOTOR_SHEET})
        digest = hashlib.md5(buf.getvalue()).hexdigest()
        buf.seek(0)
        book = grid_loader.parse_book(buf, dict(BOOK_SPEC, md5=digest))
        self.assertTrue(book.blocks)
        self.assertFalse(any(f.code == 'book_md5_mismatch'
                             for f in book.findings))


class DimensionKindChangeTests(TestCase):
    """S-3 (RUN-SITE s64): persist_draft had vocab + source_ref update
    branches but NO match_kind branch - a spec that RE-DECLARES a
    dimension's match kind (the SME sub_line EXACT -> MEMBERSHIP flip)
    would leave the live row stale, so the resolver would keep deriving
    the old way while the spec claimed otherwise. The change is audited:
    a dimension's KIND decides how every future policy resolves."""

    def setUp(self):
        self.slab = models.PartnerSlab.objects.create(
            code='SYN_K', label='Synthetic K')

    def _clean_health_block(self):
        sheet = dict(HEALTH_SHEET, C7=0.24)
        book = grid_loader.parse_book(
            build_book({'SynthHealth': sheet, 'SynthMotor': MOTOR_SHEET}),
            BOOK_SPEC)
        block = book.blocks[0]
        grid_loader.lint_parsed_block(block, HEALTH_BLOCK)
        return block

    def test_match_kind_change_is_applied_and_audited(self):
        grid_loader.persist_draft(self._clean_health_block(), HEALTH_BLOCK,
                                  self.slab, MONTH)
        # business_type declares no match_kind, so it lands EXACT - the
        # same starting shape as the real SME sub_line dimension.
        dim = models.RateDimension.objects.get(product='HEALTH',
                                               name='business_type')
        self.assertEqual(dim.match_kind, models.DimensionMatchKind.EXACT)

        # Re-declare the SAME dimension MEMBERSHIP (the SME sub_line flip).
        redeclared = dict(HEALTH_BLOCK, dimensions=dict(
            HEALTH_DIMS,
            business_type={'vocab': ['FRESH', 'PORTABILITY', 'RENEWAL'],
                           'weight': 1,
                           'match_kind':
                               models.DimensionMatchKind.MEMBERSHIP,
                           'source_ref': 'synth_business_type_map'}))
        grid_loader.persist_draft(self._clean_health_block(), redeclared,
                                  self.slab, date(2026, 8, 1))

        dim.refresh_from_db()
        self.assertEqual(dim.match_kind,
                         models.DimensionMatchKind.MEMBERSHIP,
                         'a re-declared match_kind must be APPLIED, not '
                         'silently ignored')
        row = models.AuditLog.objects.get(
            action='RATE_DIMENSION_KIND_CHANGED')
        self.assertEqual(row.entity_type, 'RateDimension')
        self.assertEqual(row.entity_id, str(dim.pk))
        self.assertEqual(row.before_values['match_kind'],
                         models.DimensionMatchKind.EXACT)
        self.assertEqual(row.after_values['match_kind'],
                         models.DimensionMatchKind.MEMBERSHIP)

    def test_unchanged_match_kind_writes_no_audit_row(self):
        grid_loader.persist_draft(self._clean_health_block(), HEALTH_BLOCK,
                                  self.slab, MONTH)
        grid_loader.persist_draft(self._clean_health_block(), HEALTH_BLOCK,
                                  self.slab, date(2026, 8, 1))
        self.assertFalse(models.AuditLog.objects.filter(
            action='RATE_DIMENSION_KIND_CHANGED').exists(),
            'no change means no audit row (noise, not provenance)')
