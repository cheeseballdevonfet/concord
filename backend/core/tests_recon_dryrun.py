"""RECON-1 stage 1 - dry-run + declared-layout tests. Runs in the preship
gate.

Two claims are proven here, both RED without the stage-1 code:

1. THE DECLARATIONS ARE WELL-FORMED AND COMPLETE: every declared layout maps
   only canonical MIS columns and always maps policy_no; every real drop file
   is either declared or a recorded refusal DECISION - 17 files, 15 mapped,
   2 refused (the census the ledger corrected twice, now pinned).

2. THE DRY RUN IS PRODUCTION SEMANTICS MINUS PERSISTENCE: its verdicts equal
   the real reconcile_run's on the same fixture (the CONTROL), and it writes
   NOTHING - table counts asserted unchanged, no audit rows, no
   notifications, no ReconciliationRun.

Fixtures are SYNTHETIC; no client data. Seam (a) untouched - nothing here
computes a payout.
"""
import io
from datetime import date
from decimal import Decimal
from unittest import mock

import openpyxl
from django.test import SimpleTestCase, TestCase

from core import models, recon, recon_dryrun, recon_statement_maps

JUL = date(2026, 7, 1)

TEST_LAYOUT = {
    'insurer': 'Acme General Insurance Ltd',
    'sheet_name': '',
    'header_row_index': 0,
    'column_map': {
        'policy_no': 'Pol Ref',
        'premium': 'Prem Base',
        'incoming_commission': 'Comm Recd',
    },
}

TAB_STATEMENT = (
    b'Pol Ref\tPrem Base\tComm Recd\tExtra\n'
    b'POL-MATCH\t10000.00\t2500.00\tx\n'
    b'POL-VARY\t5100.00\t2000.00\tx\n'
    b'POL-HELD\t7000.00\t700.00\tx\n'
    b'POL-GHOST\t1234.00\t99.00\tx\n'
)


class DeclarationTests(SimpleTestCase):
    """The declared layouts are data - prove their shape, not their vibes."""

    def test_every_layout_maps_only_canonical_columns(self):
        for name, decl in recon_statement_maps.STATEMENT_LAYOUTS.items():
            bad = [k for k in decl['column_map'] if k not in recon.MIS_COLUMNS]
            self.assertEqual(bad, [], 'layout %s maps unknown column(s) %s'
                             % (name, bad))

    def test_every_layout_maps_policy_no_and_pins_an_insurer(self):
        for name, decl in recon_statement_maps.STATEMENT_LAYOUTS.items():
            # The LABEL must be non-empty, not just the key present:
            # parse_mis_workbook silently skips falsy labels, so
            # policy_no='' would pass a key-presence check while matching
            # nothing (refuter finding, s107).
            self.assertTrue(decl['column_map'].get('policy_no'),
                            'layout %s cannot match without a non-empty '
                            'policy_no label' % name)
            self.assertTrue(decl['insurer'],
                            'layout %s pins no insurer' % name)

    def test_no_layout_expects_a_per_row_insurer_column(self):
        """No real statement carries one; the pinned insurer covers every
        row. A layout mapping 'insurer' would be declaring a column that
        does not exist."""
        for name, decl in recon_statement_maps.STATEMENT_LAYOUTS.items():
            self.assertNotIn('insurer', decl['column_map'],
                             'layout %s maps a per-row insurer' % name)

    def test_every_file_references_a_declared_layout(self):
        for fname, layout in recon_statement_maps.FILE_LAYOUTS.items():
            self.assertIn(layout, recon_statement_maps.STATEMENT_LAYOUTS,
                          '%s references undeclared layout %s'
                          % (fname, layout))

    def test_the_census_is_20_files_18_mapped_2_refused(self):
        """Pins the exact NAMES, not just counts - a rename, typo, or
        compensated swap must fail here, not surface at run time (refuter
        finding, s107: a count-only census was name-blind)."""
        mapped = set(recon_statement_maps.FILE_LAYOUTS)
        refused = set(recon_statement_maps.REFUSED_FILES)
        self.assertEqual(mapped & refused, set(),
                         'a file cannot be both mapped and refused')
        self.assertEqual(sorted(mapped | refused), [
            'ABHI july Shrigoda@2027.xlsx',
            'ICICI CYLE 1.csv',
            'ICICI CYLE 2.csv',
            'IFFCO TOKIO.xlsx',
            'MAGMA.xlsx',
            'MANIPAL 01-15 Jul 26_1686979 (converted).xlsx',
            'NIVA BUPA.xlsx',
            'SHRIRAM_2026088_12_2026 4_45_09 PM.xls',
            'TATA_Jul26_1st_Cycle_1st_to_31st_2126380000.xlsx',
            'care july.xlsx',
            'go digit (converted).xlsx',
            'go digit.xlsb',
            'hdfc 1_193_BC100104_EXM.zip',
            'hdfc _193_BC100104.zip',
            'kotak.csv',
            'raheja july.xlsx',
            'reliance july.csv',
            'roal july week 3.xls',
            'roal july week 4.xls',
            'royal july week 2.xls',
        ])
        # RECALIBRATED 2026-09-14 (s109 follow-on 5, same day): 17 -> 18 -
        # 'raheja july.xlsx' declared as RAHEJA_QBE with the policy-number
        # wrap (4 of 5 rows match the book; the online policy does not).
        # RECALIBRATED 2026-09-14 (s109 follow-on 5): 16 -> 17 - the Manipal
        # Cigna 01-15 Jul statement (Excel-converted from a genuine .xls),
        # declared as MANIPAL_CIGNA and measured (4 of 8 July policies).
        # RECALIBRATED 2026-09-10 (s109): 15 -> 16 - 'go digit (converted)
        # .xlsx', the Excel conversion of the refused .xlsb, declared as
        # GO_DIGIT and measured against the July book (22 of 27 policies).
        self.assertEqual(len(mapped), 18)
        self.assertEqual(len(refused), 2)

    def test_the_go_digit_layout_pins_its_three_columns(self):
        """s109: the census test registers the file NAME; this pins the
        layout's CONTENTS, because a refuter showed that swapping the
        commission column (TOTAL_AMT -> IRDA_AMT) left the suite green.
        Measured against the converted file and the July book (s109).
        D-80 (Pooja 2026-10-06, "Go Digit IRDA"): finance DECIDED that
        swap - the margin check reads the IRDA amount only."""
        decl = recon_statement_maps.STATEMENT_LAYOUTS['GO_DIGIT']
        self.assertEqual(decl['insurer'], 'Go Digit General Insurance Limited')
        self.assertEqual(decl['column_map'], {
            'policy_no': 'policy_number',
            'premium': 'net_premium',
            'incoming_commission': 'IRDA_AMT',
        })
        self.assertEqual(decl['header_row_index'], 0)
        self.assertEqual(recon_statement_maps.FILE_LAYOUTS[
            'go digit (converted).xlsx'], 'GO_DIGIT')

    def test_the_manipal_layout_pins_its_three_columns(self):
        """s109 follow-on 5: the contents, not just the name (the GO_DIGIT
        lesson). Measured against the converted 01-15 Jul statement."""
        decl = recon_statement_maps.STATEMENT_LAYOUTS['MANIPAL_CIGNA']
        self.assertEqual(decl['insurer'],
                         'Manipal Cigna Health Insurance Company Limited')
        self.assertEqual(decl['sheet_name'], 'Sheet3')
        self.assertEqual(decl['header_row_index'], 0)
        self.assertEqual(decl['column_map'], {
            'policy_no': 'Policy Number',
            'premium': 'Net Premium',
            'incoming_commission': 'Commission',
        })
        self.assertEqual(recon_statement_maps.FILE_LAYOUTS[
            'MANIPAL 01-15 Jul 26_1686979 (converted).xlsx'], 'MANIPAL_CIGNA')

    def test_the_raheja_layout_pins_its_columns_and_its_wrap(self):
        """s109 follow-on 5: contents pinned, wrap included - measured on
        the real statement (4 of 5 book numbers = '010' + core + '00000')."""
        decl = recon_statement_maps.STATEMENT_LAYOUTS['RAHEJA_QBE']
        self.assertEqual(decl['insurer'], 'Raheja QBE General Insurance Co Ltd')
        self.assertEqual(decl['sheet_name'], 'Data')
        self.assertEqual(decl['header_row_index'], 0)
        self.assertEqual((decl['policy_no_prefix'], decl['policy_no_suffix']),
                         ('010', '00000'))
        self.assertEqual(decl['column_map'], {
            'policy_no': 'POLICY NUMBER',
            'premium': 'PREMIUM',
            'incoming_commission': 'Paid Reward',
        })
        self.assertEqual(recon_statement_maps.FILE_LAYOUTS['raheja july.xlsx'],
                         'RAHEJA_QBE')

    def test_a_wrap_is_short_and_declared_only_where_measured(self):
        for name, decl in recon_statement_maps.STATEMENT_LAYOUTS.items():
            for key in ('policy_no_prefix', 'policy_no_suffix'):
                value = decl.get(key, '')
                self.assertIsInstance(value, str, '%s.%s' % (name, key))
                self.assertLessEqual(len(value), 20, '%s.%s' % (name, key))
                self.assertNotIn(' ', value, '%s.%s' % (name, key))
            if name != 'RAHEJA_QBE':
                self.assertEqual((decl.get('policy_no_prefix', ''),
                                  decl.get('policy_no_suffix', '')), ('', ''),
                                 '%s declares a wrap nobody measured' % name)

    def test_a_refusal_records_its_reason(self):
        for fname, reason in recon_statement_maps.REFUSED_FILES.items():
            self.assertTrue(reason.strip(),
                            'refusal of %s has no recorded reason' % fname)


class MappingPinResolutionTests(TestCase):
    """The declared pin must resolve like an inbound insurer cell does:
    exact canonical, then alias - hosted's Royal Sundaram canonical is the
    short spelling with the long form as an alias (AUD-F1-004), and the
    same declaration must pin each instance's OWN master row."""

    def test_the_pin_resolves_through_an_alias(self):
        short = models.Insurer.objects.create(canonical_name='Shortco')
        models.InsurerAlias.objects.create(
            insurer=short, raw_name='Shortco General Insurance Ltd')
        decl = {'insurer': 'Shortco General Insurance Ltd',
                'sheet_name': '', 'header_row_index': 0,
                'column_map': {'policy_no': 'P'}}
        mapping, insurer = recon_statement_maps.build_mapping_from_decl(decl)
        self.assertEqual(insurer, short)
        self.assertEqual(mapping.insurer, short)

    def test_an_unknown_pin_still_surfaces_as_none(self):
        decl = {'insurer': 'No Such Insurance Company Ltd',
                'sheet_name': '', 'header_row_index': 0,
                'column_map': {'policy_no': 'P'}}
        _mapping, insurer = recon_statement_maps.build_mapping_from_decl(decl)
        self.assertIsNone(insurer)


def make_fixture():
    """A tiny July book: 3 reconcilable records + 1 calc-HOLD policy."""
    insurer = models.Insurer.objects.create(
        canonical_name='Acme General Insurance Ltd')
    partner = models.Partner.objects.create(
        name='Acme Partners', partner_type=models.PartnerType.TYPE_1,
        gst_registered=False, tds_basis=models.TdsBasis.INDIVIDUAL)
    batch = models.IngestionBatch.objects.create(
        cycle_month=JUL, source=models.PolicySource.UPLOAD)

    def policy(no, net):
        return models.Policy.objects.create(
            policy_no=no, partner=partner,
            insurer=insurer.canonical_name, insurer_ref=insurer,
            ingestion_batch=batch, product=models.ProductLine.HEALTH,
            segment='', net_premium=Decimal(net), issue_date=JUL,
            source=models.PolicySource.UPLOAD)

    def record(pol, net_payable):
        np = Decimal(net_payable)
        return models.CommissionRecord.objects.create(
            policy=pol, status=models.CommissionStatus.CALCULATED,
            rate_used=Decimal('20'), gross_referral=np,
            gst_amount=Decimal('0.00'), final_referral=np,
            tds_pct=Decimal('10'), tds_amount=Decimal('0.00'),
            net_payable=np)

    record(policy('POL-MATCH', '10000.00'), '1960.00')
    record(policy('POL-VARY', '5000.00'), '1500.00')
    record(policy('POL-NOMIS', '8000.00'), '900.00')
    models.CommissionRecord.objects.create(
        policy=policy('POL-HELD', '7000.00'),
        status=models.CommissionStatus.HOLD,
        hold_reason='calc hold (no rate)')
    return insurer


def run_dry(sources=None):
    return recon_dryrun.dry_run(JUL, sources if sources is not None else [
        {'filename': 'acme.txt', 'data': TAB_STATEMENT,
         'layout': TEST_LAYOUT}])


class DryRunVerdictTests(TestCase):
    def setUp(self):
        make_fixture()
        self.report = run_dry()
        self.entry = self.report['files'][0]

    def test_scope_is_the_three_reconcilable_records(self):
        self.assertEqual(self.report['scope_records'], 3)

    def test_the_matched_record_matches(self):
        self.assertEqual(
            self.entry['record_verdicts'].get(models.MatchResult.MATCHED), 1)

    def test_the_premium_variance_is_measured_not_hidden(self):
        self.assertEqual(
            self.entry['verdict_flags'].get('premium_differs'), 1)
        self.assertEqual(
            self.entry['premium_variance']['max_abs'], '100.00')

    def test_the_variance_census_counts_are_pinned(self):
        """These counters are the decision-driving numbers the stage-1
        report quotes (compared/exact/within-Re-1) - a swapped or off-by-
        strictness counter would ship wrong numbers with green tests
        (refuter finding, s107). Exact rows also count as within-1."""
        self.assertEqual(self.entry['premium_variance'], {
            'compared': '2', 'exact': '1', 'within_1_rupee': '1',
            'max_abs': '100.00'})

    def test_amounts_compare_as_the_database_would_store_them(self):
        """A >2dp statement amount must reconcile as production would see
        it AFTER the DB round trip quantizes to 2dp - raw-precision
        comparison flipped nothing on the July book only by luck
        (refuter finding, s107). 10000.004 quantizes to 10000.00 ->
        premium matches; 2500.004 stays > outgoing -> MATCHED."""
        stmt = (b'Pol Ref\tPrem Base\tComm Recd\n'
                b'POL-MATCH\t10000.004\t2500.004\n')
        report = run_dry([{'filename': 'raw.txt', 'data': stmt,
                           'layout': TEST_LAYOUT}])
        entry = report['files'][0]
        self.assertEqual(
            entry['record_verdicts'].get(models.MatchResult.MATCHED), 1)
        self.assertEqual(entry['premium_variance']['exact'], '1')

    def test_the_statementless_record_is_not_found(self):
        self.assertEqual(
            self.entry['record_verdicts'].get(models.MatchResult.NOT_FOUND),
            1)
        self.assertEqual(
            self.entry['verdict_flags'].get('no_mis_row_for_policy'), 1)

    def test_a_held_books_row_is_in_book_not_reconcilable(self):
        """The motor-deferral shape: the statement reports a policy whose
        record is on calc HOLD - NOT unknown, NOT reconcilable, and the
        report must say which."""
        self.assertEqual(
            self.entry['mis_row_fate'].get('in_book_not_reconcilable'), 1)
        detail = self.entry['in_book_not_reconcilable_detail']
        self.assertEqual(sum(detail.values()), 1)
        self.assertIn('%s %s' % (JUL, models.CommissionStatus.HOLD), detail)

    def test_a_ghost_row_is_unknown_to_the_book(self):
        self.assertEqual(self.entry['mis_row_fate'].get('unknown_to_book'), 1)

    def test_an_unknown_insurer_layout_surfaces_every_row(self):
        ghost_layout = dict(TEST_LAYOUT,
                            insurer='No Such Insurance Company Ltd')
        report = run_dry([{'filename': 'ghost.txt', 'data': TAB_STATEMENT,
                           'layout': ghost_layout}])
        entry = report['files'][0]
        self.assertFalse(entry['insurer_in_master'])
        self.assertEqual(
            entry['row_status'].get(models.InsurerMisRowStatus.ERROR), 4)
        reasons = ' '.join(entry['error_reasons'])
        self.assertIn('Unresolved insurer', reasons)

    def test_an_xlsx_layout_with_banner_and_named_sheet_parses(self):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Stmt'
        ws.append(['A banner the layout must skip'])
        ws.append(['Pol Ref', 'Prem Base', 'Comm Recd'])
        ws.append(['POL-MATCH', 10000, 2500])
        buf = io.BytesIO()
        wb.save(buf)
        layout = dict(TEST_LAYOUT, sheet_name='Stmt', header_row_index=1)
        report = run_dry([{'filename': 'acme.xlsx',
                           'data': buf.getvalue(), 'layout': layout}])
        entry = report['files'][0]
        self.assertEqual(entry['rows_parsed'], 1)
        self.assertEqual(
            entry['record_verdicts'].get(models.MatchResult.MATCHED), 1)


class ZeroWriteTests(TestCase):
    """The claim in the module's name: a DRY run."""

    def setUp(self):
        make_fixture()

    def counts(self):
        return {m.__name__: m.objects.count()
                for m in (models.ReconciliationRun, models.InsurerMisRow,
                          models.ReconciliationItem, models.AuditLog,
                          models.Notification, models.MisColumnMapping,
                          models.CommissionRecord, models.Policy)}

    def test_the_dry_run_writes_nothing(self):
        before = self.counts()
        report = run_dry()
        self.assertEqual(self.counts(), before)
        self.assertTrue(report['writes_check']['clean'])

    def test_the_dry_run_leaves_record_fields_untouched(self):
        """reconcile_run mirrors incoming_commission onto a matched record;
        the dry run must not."""
        report = run_dry()
        self.assertEqual(
            report['files'][0]['record_verdicts'].get(
                models.MatchResult.MATCHED), 1)
        values = models.CommissionRecord.objects.values_list(
            'incoming_commission', flat=True)
        self.assertEqual(set(values), {None})


class WriteInjectionTests(TestCase):
    """THE STRONGEST MISSING ASSERTIONS (refuter, s107): until these, the
    DryRunWriteError raise and the force-rollback were claims no test could
    falsify - deleting either left the whole suite green. Each test injects
    a forbidden write into a dry-run internal and proves both halves: the
    belt's reaction AND that nothing survives."""

    def setUp(self):
        make_fixture()

    def _patched_book_index(self, side_effect):
        original = recon_dryrun._book_index

        def wrapper(*args, **kwargs):
            side_effect()
            return original(*args, **kwargs)
        return mock.patch.object(recon_dryrun, '_book_index', wrapper)

    def test_an_injected_insert_raises_loudly_and_does_not_survive(self):
        def insert():
            models.AuditLog.objects.create(
                actor=None, action='forbidden', entity_type='X',
                entity_id='1')
        with self._patched_book_index(insert):
            with self.assertRaises(recon_dryrun.DryRunWriteError):
                run_dry()
        self.assertEqual(
            models.AuditLog.objects.filter(action='forbidden').count(), 0,
            'the injected row COMMITTED - the rollback belt is broken')

    def test_an_injected_update_cannot_persist(self):
        """The count belt is honestly blind to an in-place UPDATE (no row
        count moves, writes_check stays clean) - the ROLLBACK is what
        guarantees it cannot persist. This pins that guarantee."""
        def update():
            models.CommissionRecord.objects.filter(
                policy__policy_no='POL-MATCH').update(
                incoming_commission=Decimal('999.99'))
        with self._patched_book_index(update):
            report = run_dry()
        self.assertTrue(report['writes_check']['clean'])
        self.assertEqual(
            models.CommissionRecord.objects.filter(
                incoming_commission__isnull=False).count(), 0,
            'the injected UPDATE COMMITTED - the rollback belt is broken')


class ProductionParityTests(TestCase):
    """THE CONTROL: the dry run's verdicts ARE reconcile_run's verdicts on
    the same statement and the same scope - reuse proven by execution, not
    asserted by comment."""

    def setUp(self):
        self.insurer = make_fixture()

    def test_verdict_counts_equal_the_production_run(self):
        dry = run_dry()['combined']['record_verdicts']

        mapping = models.MisColumnMapping.objects.create(
            name='parity', insurer=self.insurer,
            column_map=dict(TEST_LAYOUT['column_map']),
            sheet_name='', header_row_index=0)
        run = models.ReconciliationRun.objects.create(cycle_month=JUL)
        records = recon.default_scope_for_cycle(JUL)
        prod = recon.reconcile_workbook(run, TAB_STATEMENT, records,
                                        mapping=mapping)
        # Guard against the empty-scope vacuity (refuter, s107): three
        # 0 == 0 comparisons would prove nothing.
        self.assertEqual(prod['total'], 3)
        self.assertEqual(dry.get(models.MatchResult.MATCHED, 0),
                         prod['matched'])
        self.assertEqual(dry.get(models.MatchResult.MISMATCH, 0),
                         prod['mismatch'])
        self.assertEqual(dry.get(models.MatchResult.NOT_FOUND, 0),
                         prod['not_found'])


class DryRunRoundsAsProductionStoresTests(SimpleTestCase):
    """s107 follow-on 45 (refuter round 2): production stores the statement
    premium 2dp ROUND_HALF_UP at staging (recon._classify_mis_cell through
    ingestion._store_money), so the dry run's mimic must round the same
    way - HALF_EVEN here would call 100.005 vs a stored 100.01 a mismatch
    production never sees. Pinned on the half-paisa the two modes split."""

    def test_the_mimic_rounds_half_up_like_the_store(self):
        from decimal import Decimal
        self.assertEqual(recon_dryrun._db_2dp(Decimal('100.005')),
                         Decimal('100.01'))
        self.assertEqual(recon_dryrun._db_2dp(Decimal('0.125')),
                         Decimal('0.13'))
        self.assertIsNone(recon_dryrun._db_2dp(None))


class PolicyNumberWrapTests(TestCase):
    """s109 follow-on 5 (Raheja QBE): a statement that prints only the CORE
    of the book's number matches ONLY through a declared wrap - and the
    wrap is applied to every row of that layout, never inferred. RED
    without the recon change: the core never equals the book's number."""

    CORE_STATEMENT = (
        b'Pol Ref\tPrem Base\tComm Recd\tExtra\n'
        b'MATCH\t10000.00\t2500.00\tx\n'
        b'VARY\t5100.00\t2000.00\tx\n'
    )

    def setUp(self):
        make_fixture()

    def _report(self, layout):
        return run_dry([{'filename': 'core.txt', 'data': self.CORE_STATEMENT,
                         'layout': layout}])['files'][0]

    def test_without_a_wrap_the_core_matches_nothing(self):
        entry = self._report(TEST_LAYOUT)
        self.assertEqual(entry['record_verdicts'].get(models.MatchResult.MATCHED, 0), 0)
        self.assertEqual(entry['record_verdicts'].get(models.MatchResult.NOT_FOUND, 0), 3)

    def test_with_the_declared_wrap_the_core_matches_the_book(self):
        layout = dict(TEST_LAYOUT, policy_no_prefix='POL-', policy_no_suffix='')
        entry = self._report(layout)
        self.assertEqual(entry['record_verdicts'].get(models.MatchResult.MATCHED), 1)
        self.assertEqual(entry['verdict_flags'].get('premium_differs'), 1)
        self.assertEqual(entry['record_verdicts'].get(models.MatchResult.NOT_FOUND), 1)

    def test_the_wrap_is_on_the_mapping_read_shape(self):
        # fix_proof: serializers.py changed, so a test must reach it - the
        # editor screen reads this shape and must SEE a declared wrap.
        from core import serializers
        mapping, _ins = recon_statement_maps.build_mapping_from_decl(
            dict(TEST_LAYOUT, policy_no_prefix='POL-', policy_no_suffix='X'))
        mapping.save()
        data = serializers.MisColumnMappingSerializer(mapping).data
        self.assertEqual(data['policy_no_prefix'], 'POL-')
        self.assertEqual(data['policy_no_suffix'], 'X')

    def test_the_wrap_survives_the_mapping_round_trip(self):
        mapping, _ins = recon_statement_maps.build_mapping_from_decl(
            dict(TEST_LAYOUT, policy_no_prefix='POL-', policy_no_suffix='X'))
        self.assertEqual(recon.policy_no_wrap_of(mapping), ('POL-', 'X'))
        self.assertIsNone(recon.policy_no_wrap_of(
            recon_statement_maps.build_mapping_from_decl(TEST_LAYOUT)[0]))
        saved = recon.save_mapping(None, {
            'name': 'wrap-test', 'insurer': mapping.insurer,
            'column_map': mapping.column_map, 'sheet_name': '',
            'header_row_index': 0, 'policy_no_prefix': ' POL- ',
            'policy_no_suffix': 'X', 'is_active': True})
        self.assertEqual((saved.policy_no_prefix, saved.policy_no_suffix), ('POL-', 'X'))
        with self.assertRaises(ValueError):
            recon.save_mapping(None, {
                'name': 'wrap-bad', 'insurer': mapping.insurer,
                'column_map': mapping.column_map,
                'policy_no_prefix': 'has space', 'is_active': True})
