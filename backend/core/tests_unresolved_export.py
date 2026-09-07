"""W-2 (BUILDABLE-NOW sprint) - the UNRESOLVED-NAME EXPORT, incl. the MASKED
layer.

THE HOLE THIS CLOSES: nothing in the product produces the artifact the client
has to answer. `ingestion.unresolved_masters` feeds the Closure screen with
names and row counts only - no export, and NO MONEY, while the fallback plan
depends on telling the client "the row count AND THE RUPEE VALUE your sheet is
blocking".

AND THE PART THAT IS GENUINELY NEW: a staged row records ONE reason. Where the
insurer fails first, the partner name is NEVER EVALUATED, so it appears in no
list anywhere. Measured on the real hosted batch, the visible list is 42 names
/ 148 rows while a FURTHER 192 rows are held on an insurer whose partner would
ALSO fail. An export reporting only the surfaced reason understates the work by
about half.

Proven here:
  - a row failing on BOTH names reports the partner too, flagged MASKED;
  - names are re-resolved against the master AS IT IS NOW (a stored reason
    goes stale the moment an alias is added);
  - each name carries its row count and its summed net premium;
  - file defects (blank product, missing policy number) are separated from
    name problems - a different person fixes them;
  - the headline counts each blocked row ONCE even when both names fail;
  - the workbook loads back with the masked names present;
  - the command REFUSES to write inside the repository (the artifact carries
    real partner and insurer identities - scripts/db_backup.py precedent);
  - the service does NOT import engine.py (seam (a) untouched).

Fixtures are SYNTHETIC.
"""
import io
from datetime import date
from decimal import Decimal

import openpyxl
from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase

from core import ingestion, models, unresolved_export, unresolved_names
from core.tests_ingestion import (build_xlsx, make_template, row, seed_insurer,
                                  seed_partner)

JUL = date(2026, 7, 1)


from core.tests_seam_imports import assert_no_engine_import


class UnresolvedNamesBase(TestCase):
    """A staged batch with one of each shape: clean, insurer-only unknown,
    partner-only unknown, BOTH unknown (the masked case), and a file defect."""

    def setUp(self):
        self.template = make_template()
        seed_insurer('Acme General Insurance Ltd')
        seed_partner('Bright Referrals')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            source_template=self.template, original_filename='july.xlsx')
        ingestion.ingest_workbook(self.batch, build_xlsx([
            row(policy_no='OK-1', net='10000'),
            row(policy_no='INS-1', insurer='Zurich Kotak', net='20000'),
            row(policy_no='PAR-1', partner='XLNC', net='30000'),
            # BOTH unknown: today only the insurer is ever reported.
            row(policy_no='BOTH-1', insurer='Manipal Cigna',
                partner='Tirupati', net='40000'),
            row(policy_no='BOTH-2', insurer='Manipal Cigna',
                partner='Tirupati', net='5000'),
            # A file defect, not a name problem.
            row(policy_no='', insurer='Acme General Insurance Ltd',
                net='1000'),
        ]))


class MaskedLayerTests(UnresolvedNamesBase):

    def test_todays_rollup_cannot_see_the_masked_partner(self):
        """The baseline this slice exists to beat - NOT a defect in
        unresolved_masters, which reports the reason the row actually
        carries. Pinned so the gap is visible in the suite."""
        rollup = ingestion.unresolved_masters(self.batch)
        self.assertNotIn('Tirupati', [p['name'] for p in rollup['partners']])

    def test_export_names_the_masked_partner(self):
        """THE PIN. BOTH-1/BOTH-2 fail on the insurer first, so their partner
        spelling is never evaluated - but fixing the insurer UNCOVERS it."""
        analysis = unresolved_names.analyse(self.batch)
        partners = {p['name']: p for p in analysis['partners']}

        self.assertIn('Tirupati', partners)
        self.assertTrue(partners['Tirupati']['masked'])
        self.assertEqual(partners['Tirupati']['rows'], 2)
        self.assertEqual(partners['Tirupati']['net_premium'],
                         Decimal('45000.00'))
        # The surfaced one is present too, and is NOT masked.
        self.assertFalse(partners['XLNC']['masked'])

    def test_insurer_side_carries_rows_and_money(self):
        analysis = unresolved_names.analyse(self.batch)
        insurers = {i['name']: i for i in analysis['insurers']}
        self.assertEqual(sorted(insurers), ['Manipal Cigna', 'Zurich Kotak'])
        self.assertEqual(insurers['Manipal Cigna']['rows'], 2)
        self.assertEqual(insurers['Manipal Cigna']['net_premium'],
                         Decimal('45000.00'))
        self.assertEqual(insurers['Zurich Kotak']['net_premium'],
                         Decimal('20000.00'))

    def test_headline_counts_a_both_ways_blocked_row_once(self):
        head = unresolved_names.analyse(self.batch)['headline']
        # 4 blocked rows: INS-1, PAR-1, BOTH-1, BOTH-2 (each counted once).
        self.assertEqual(head['blocked_rows'], 4)
        self.assertEqual(head['net_premium'], Decimal('95000.00'))
        # 2 insurer spellings + 2 partner spellings.
        self.assertEqual(head['distinct_names'], 4)

    def test_file_defects_are_separated_from_names(self):
        analysis = unresolved_names.analyse(self.batch)
        self.assertEqual(len(analysis['defects']), 1)
        self.assertIn('policy_no', analysis['defects'][0]['reason'])
        # ...and the defect row is NOT counted as a name problem.
        self.assertEqual(analysis['headline']['blocked_rows'], 4)


class LiveResolutionTests(UnresolvedNamesBase):

    def test_an_added_alias_drops_the_name_without_a_revalidate(self):
        """The stored reason text is frozen at upload time. The export must
        re-resolve against the master AS IT IS NOW, or the sheet sent to the
        client asks for names that are already mapped."""
        from core import insurers
        ins = models.Insurer.objects.get(canonical_name__startswith='Acme')
        insurers.add_alias(ins, 'Zurich Kotak')

        analysis = unresolved_names.analyse(self.batch)
        self.assertNotIn('Zurich Kotak',
                         [i['name'] for i in analysis['insurers']])
        # ...and the row it freed is no longer counted as blocked.
        self.assertEqual(analysis['headline']['blocked_rows'], 3)

    def test_service_does_not_import_engine(self):
        # RECALIBRATED s107 follow-on 48 (AUD-A2-003 / AUD-A2-006).
        # This body used to be `assertNotIn('engine', vars(...))`, which
        # by Python import semantics catches ONLY the `from core import
        # engine` spelling - `from core.engine import X`, `import
        # core.engine`, an `as` alias and any function-local import all
        # load engine.py and left it green. NO ASSERTION WAS DROPPED: the
        # count fell because both moved into assert_no_engine_import,
        # which makes the SAME name-binding assertion AND an AST walk over
        # every import statement at any depth. The helper's own behaviour
        # - that it catches all five spellings, flags calc_runs (which
        # imports the engine by design), and does not fire on innocent
        # imports - is pinned in tests_seam_imports.
        assert_no_engine_import(self, unresolved_names, unresolved_export)


class WorkbookTests(UnresolvedNamesBase):

    def test_workbook_has_the_four_sheets_and_the_masked_name(self):
        buf = io.BytesIO()
        unresolved_export.build_workbook(
            unresolved_names.analyse(self.batch)).save(buf)
        buf.seek(0)
        wb = openpyxl.load_workbook(buf)
        self.assertEqual(wb.sheetnames,
                         ['Summary', 'Company names', 'Partner names',
                          'Row defects'])
        values = [c.value for r in wb['Partner names'].iter_rows()
                  for c in r]
        self.assertIn('Tirupati', values)
        self.assertIn('XLNC', values)


class ClientReadableTests(UnresolvedNamesBase):
    """s72: the 2026-08-10 pre-send review of the REAL workbook found six
    things a client would catch. Each is pinned here.

    The sheet was about to go to the client's finance lead. She adds
    columns for a living, so a total that does not tie is not cosmetic -
    it is the whole document's credibility."""

    def _wb(self):
        buf = io.BytesIO()
        unresolved_export.build_workbook(
            unresolved_names.analyse(self.batch)).save(buf)
        buf.seek(0)
        return openpyxl.load_workbook(buf)

    @staticmethod
    def _text(ws):
        return '\n'.join(str(c.value) for r in ws.iter_rows() for c in r
                         if c.value is not None)

    def test_headline_does_not_conflate_masked_names_with_masked_rows(self):
        """THE CONTRADICTION. The old sentence read '%d partner name(s)
        covering %d row(s) are MASKED' using the FULLY-masked name count
        against the ALL-names row sum. On the real book that printed
        '4 names covering 35 rows' while only 4 rows carried the flag, so
        filtering the sheet on the flag found 4 and the sheet read broken."""
        head = unresolved_names.analyse(self.batch)['headline']
        # Two populations, separately reported, never mixed in one clause.
        self.assertIn('fully_masked_rows', head)
        self.assertIn('partly_masked_partners', head)
        # The rows attributable to fully-masked NAMES cannot exceed the
        # total masked rows, and the sentence must quote the matching pair.
        self.assertLessEqual(head['fully_masked_rows'], head['masked_rows'])

        line = unresolved_names.headline_line(
            unresolved_names.analyse(self.batch))
        # s107 follow-on 48 (AUD-A2-004 site 5): the two assertions sat
        # under `if head['masked_partners']:` with no else, so a headline
        # that stopped counting masked partners at all skipped the check
        # that the sentence quotes the MATCHING pair - which is the whole
        # point of this test. The fixture's masked name is Tirupati, on
        # BOTH-1 and BOTH-2.
        self.assertEqual(head['masked_partners'], 1)
        self.assertEqual(head['fully_masked_rows'], 2)
        self.assertIn('%d partner name(s)' % head['masked_partners'], line)
        self.assertIn('%d row(s)' % head['fully_masked_rows'], line)

    def test_both_sheets_declare_the_rows_they_share(self):
        """THE CROSS-FOOT. A row blocked on BOTH names is counted once in
        the headline and once on EACH sheet, so the two sheets sum higher
        than the headline (on the real book: 312 rows vs 277). That is
        correct behaviour and was stated nowhere."""
        analysis = unresolved_names.analyse(self.batch)
        head = analysis['headline']
        self.assertIn('both_columns_rows', head)
        # BOTH-1 and BOTH-2 fail on the company AND the partner name.
        self.assertEqual(head['both_columns_rows'], 2)
        # The per-sheet totals are published, so the workbook never has to
        # re-derive them and disagree.
        self.assertEqual(head['insurer_rows'] + head['partner_rows']
                         - head['both_columns_rows'], head['blocked_rows'])

        wb = self._wb()
        for sheet in ('Company names', 'Partner names'):
            self.assertIn('also appear', self._text(wb[sheet]).lower(),
                          '%s must say the two sheets overlap' % sheet)

    def test_partly_masked_name_is_visible_on_the_sheet(self):
        # s107 follow-on 48 (AUD-A2-005 site 9): this opened NO sheet, and
        # the shared fixture holds no partly-masked partner at all - both
        # partly_masked assertions were assertFalse, so the three-state
        # rendering the name is about was never exercised. A partner needs
        # rows on BOTH sides to be partly masked: one behind an unknown
        # insurer, one visible. Built here rather than in the shared
        # fixture, so no other test's counts move.
        batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            source_template=self.template, original_filename='partly.xlsx')
        ingestion.ingest_workbook(batch, build_xlsx([
            # HIDDEN: the insurer fails first, so this partner is never
            # evaluated on this row.
            row(policy_no='PM-1', insurer='Manipal Cigna',
                partner='Halfway Referrals', net='11000'),
            # VISIBLE: known insurer, so the same partner IS reported here.
            row(policy_no='PM-2', partner='Halfway Referrals', net='22000'),
        ]))
        analysis = unresolved_names.analyse(batch)
        by_name = {p['name']: p for p in analysis['partners']}
        entry = by_name['Halfway Referrals']
        self.assertEqual(entry['rows'], 2)
        self.assertEqual(entry['masked_rows'], 1)
        self.assertFalse(entry['masked'], 'not fully hidden - one row shows')
        self.assertTrue(entry['partly_masked'])
        self.assertEqual(analysis['headline']['partly_masked_partners'], 1)

        # AND IT IS ON THE SHEET, which is what the name promises: the
        # third state renders as 'Some rows', distinct from 'Yes'.
        buf = io.BytesIO()
        unresolved_export.build_workbook(analysis).save(buf)
        buf.seek(0)
        ws = openpyxl.load_workbook(buf)['Partner names']
        rows = [[c.value for c in r] for r in ws.iter_rows()]
        line = [r for r in rows if r and r[0] == 'Halfway Referrals']
        self.assertEqual(len(line), 1, 'the partly-masked name must appear')
        self.assertIn('Some rows', [str(v) for v in line[0]])
        self.assertNotIn('Yes', [str(v) for v in line[0]])

        # The shared fixture's two other states still read as before.
        base = {p['name']: p for p in
                unresolved_names.analyse(self.batch)['partners']}
        self.assertTrue(base['Tirupati']['masked'])
        self.assertFalse(base['Tirupati']['partly_masked'])
        self.assertFalse(base['XLNC']['masked'])
        self.assertFalse(base['XLNC']['partly_masked'])

    def test_summary_carries_no_internal_reference(self):
        """'batch 6 (CONSOLIDATED)' and our own folder path are engineering
        breadcrumbs on a document a client fills in."""
        text = self._text(self._wb()['Summary'])
        self.assertNotIn('batch %s' % self.batch.pk, text)
        self.assertNotIn('CONSOLIDATED', text)
        self.assertNotIn('VALIDATED', text)
        self.assertNotIn('client_data/', text)
        self.assertNotIn('client_data\\', text)

    def test_defect_reasons_carry_no_internal_field_names(self):
        """The real sheet showed 'Missing/invalid required field(s):
        policy_no.' on 7 of 9 rows - our snake_case column name."""
        analysis = unresolved_names.analyse(self.batch)
        self.assertTrue(analysis['defects'])
        for d in analysis['defects']:
            self.assertIn('plain_reason', d)
            self.assertNotIn('policy_no', d['plain_reason'])
            self.assertNotIn('_', d['plain_reason'])
        text = self._text(self._wb()['Row defects'])
        self.assertNotIn('policy_no', text)
        self.assertIn('Policy number', text)

    def test_money_columns_name_the_currency(self):
        wb = self._wb()
        for sheet in ('Company names', 'Partner names'):
            self.assertIn('(Rs)', self._text(wb[sheet]))

    def test_company_sheet_does_not_call_the_client_spelling_wrong(self):
        """12 of the 14 real company names were correctly-spelled legal
        insurer names absent from OUR master. A column headed 'Correct
        name' tells the client her file is wrong when the gap is ours."""
        text = self._text(self._wb()['Company names'])
        self.assertNotIn('Correct name', text)
        # ...and it says whose gap it is.
        self.assertIn('our records', text.lower())

    def test_headline_groups_digits_for_an_indian_reader(self):
        self.assertEqual(unresolved_names.fmt_inr(Decimal('6804785.49')),
                         '68,04,785.49')
        self.assertEqual(unresolved_names.fmt_inr(Decimal('95000.00')),
                         '95,000.00')
        self.assertEqual(unresolved_names.fmt_inr(Decimal('0')), '0.00')
        self.assertIn('95,000.00', unresolved_names.headline_line(
            unresolved_names.analyse(self.batch)))


class RepeatedHeaderRowTests(TestCase):
    """The real book carries its own SECOND header block at sheet row 311.
    It stages as an ERROR row (fail-safe - it can never mint money), but the
    client sheet printed it as a broken data row reading
    'Policy number = Policy No.', which looks like our parser is confused
    rather than like something she should fix."""

    def setUp(self):
        self.template = make_template()
        seed_insurer('Acme General Insurance Ltd')
        seed_partner('Bright Referrals')
        self.batch = models.IngestionBatch.objects.create(
            cycle_month=JUL, source=models.PolicySource.UPLOAD,
            source_template=self.template, original_filename='july.xlsx')
        labels = self.template.column_map
        ingestion.ingest_workbook(self.batch, build_xlsx([
            row(policy_no='OK-1', net='10000'),
            # The file's own header row, repeated mid-sheet.
            # The canonical keys are 'insurer'/'partner' (ingestion.
            # CANONICAL_FIELDS), so these are the file's OWN header labels
            # appearing again as if they were data - exactly the real
            # book's row 311.
            row(policy_no=labels['policy_no'], product=labels['product'],
                insurer=labels['insurer'], partner=labels['partner'],
                net=''),
        ]))

    def test_a_repeated_header_row_is_named_as_one(self):
        analysis = unresolved_names.analyse(self.batch)
        repeats = [d for d in analysis['defects'] if d.get('repeated_header')]
        self.assertEqual(len(repeats), 1)
        self.assertIn('header', repeats[0]['plain_reason'].lower())
        self.assertNotIn('unrecognised', repeats[0]['plain_reason'].lower())


class CommandTests(UnresolvedNamesBase):

    def test_without_out_it_prints_and_writes_nothing(self):
        # s107 follow-on 48 (AUD-A2-005 site 2): the body was one bare
        # call_command - it asserted NEITHER half of its own name. Both are
        # asserted now: what reaches stdout, and that the workbook builder
        # is never entered.
        calls = []
        original = unresolved_export.build_workbook

        def refuse(analysis):
            calls.append(analysis)
            raise AssertionError('build_workbook must not run without --out')

        buf = io.StringIO()
        unresolved_export.build_workbook = refuse
        try:
            call_command('unresolved_export', str(self.batch.pk), stdout=buf)
        finally:
            unresolved_export.build_workbook = original
        printed = buf.getvalue()

        # PRINTS: the analysis itself, not just a banner.
        self.assertIn('UNRESOLVED NAMES', printed)
        self.assertIn('PARTNER NAMES', printed)
        self.assertIn('Tirupati', printed)
        self.assertIn('Printed only - no file written', printed)
        # WRITES NOTHING: the only writer in the command was never called.
        self.assertEqual(calls, [])

    def test_refuses_to_write_inside_the_repository(self):
        """The artifact carries real partner + insurer identities and real
        money (scripts/db_backup.py precedent - a real dump is not a repo
        artifact)."""
        from pathlib import Path
        inside = Path(__file__).resolve().parent / 'temp_unresolved.xlsx'
        with self.assertRaises(CommandError) as ctx:
            call_command('unresolved_export', str(self.batch.pk),
                         '--out', str(inside))
        self.assertIn('inside the repository', str(ctx.exception))
        self.assertFalse(inside.exists())

    def test_unknown_batch_is_loud(self):
        with self.assertRaises(CommandError):
            call_command('unresolved_export', '99999')


# ---------------------------------------------------------------------------
# W-7 (opened s71, CLOSED s97) - the client is not asked to map their OWN book
# ---------------------------------------------------------------------------
# `unresolved_export` never consulted `inhouse_entities`, so the workbook we
# hand the client listed Tirupati at the top of the partner sheet - the
# largest single name - with a blank "Name as it should read" cell next to
# it, inviting them to map BeyondSure's own direct business onto a payable
# partner. The money hole is already closed downstream (the create, the alias
# and the vendor-sync commit all refuse); this is the wasted client effort and
# the confusing later refusal.

class InHouseNamesOnTheSheetTests(UnresolvedNamesBase):

    def test_the_analysis_flags_an_in_house_partner(self):
        analysis = unresolved_names.analyse(self.batch)
        partners = {p['name']: p for p in analysis['partners']}
        self.assertTrue(partners['Tirupati']['in_house'])
        self.assertEqual(partners['Tirupati']['in_house_entity'], 'Tirupati')
        # A real partner spelling is NOT flagged.
        self.assertFalse(partners['XLNC']['in_house'])

    def test_the_in_house_rows_stay_in_every_total(self):
        # The figures are what is BLOCKED, and an in-house name genuinely is
        # blocked. Only the ASK is withdrawn - if the rows left the totals,
        # the sheet would stop tying back to the client's own file.
        analysis = unresolved_names.analyse(self.batch)
        head = analysis['headline']
        self.assertEqual(head['in_house_partners'], 1)
        self.assertEqual(head['in_house_rows'], 2)
        self.assertEqual(head['in_house_premium'], Decimal('45000.00'))
        self.assertIn('Tirupati',
                      [p['name'] for p in analysis['partners']])
        self.assertEqual(head['partner_rows'], 3)      # 2 in-house + XLNC

    def test_the_headline_says_so(self):
        line = unresolved_names.headline_line(
            unresolved_names.analyse(self.batch))
        self.assertIn('in-house', line)
        self.assertIn('45,000.00', line)

    def test_the_workbook_answers_the_cell_instead_of_asking(self):
        analysis = unresolved_names.analyse(self.batch)
        buf = io.BytesIO()
        unresolved_export.build_workbook(analysis).save(buf)
        buf.seek(0)
        ws = openpyxl.load_workbook(buf)['Partner names']
        flat = {}
        for row in ws.iter_rows(min_row=5):
            name = row[0].value
            if name:
                flat[name] = [c.value for c in row]
        self.assertIn('Tirupati', flat)
        self.assertIn(unresolved_names.IN_HOUSE_FILLIN,
                      [v for v in flat['Tirupati'] if v])
        # The real partner spelling still has an EMPTY cell to fill in.
        self.assertNotIn(unresolved_names.IN_HOUSE_FILLIN,
                         [v for v in flat['XLNC'] if v])
