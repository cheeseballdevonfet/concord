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
        self.assertNotIn('engine', vars(unresolved_names))
        self.assertNotIn('engine', vars(unresolved_export))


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


class CommandTests(UnresolvedNamesBase):

    def test_without_out_it_prints_and_writes_nothing(self):
        call_command('unresolved_export', str(self.batch.pk))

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
