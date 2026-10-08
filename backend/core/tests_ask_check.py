"""scripts/ask_check.py - the file-fault tripwire (FAILURE_MODES WR-3).

The scar (2026-10-07, found 2026-10-08): the client was told a statement
"has no column headings" and asked to send it again; the headings were on
its fourth row, under a summary. A line of a client message that calls one
of THEIR files wrong must now carry a FILE-CHECK stamp, the command opens
the stamped file itself, and a "no headings" line is refused while the file
has a row that reads as headings.

Synthetic workbooks only, built in a temp directory. Nothing here reads a
client file, runs a subprocess or touches a database.
"""

import contextlib
import hashlib
import importlib.util
import io
import os
import tempfile
from pathlib import Path

import openpyxl
from django.test import SimpleTestCase

ROOT = Path(__file__).resolve().parents[2]

SCAR_LINE = ('**2. Zuno.** The policy rows in the Zuno file have no column '
             'headings. Please send it with the headings.')
SECRET = 'ABCDE1234F'


def _load():
    path = ROOT / 'scripts' / 'ask_check.py'
    spec = importlib.util.spec_from_file_location('ask_check_probe',
                                                  str(path))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()


class Tripwire(SimpleTestCase):

    def setUp(self):
        self.ac = _load()
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = self.tmp.name

    def book(self, name, rows):
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = 'Sheet1'
        for row in rows:
            ws.append(row)
        wb.save(os.path.join(self.root, name))
        return name

    def summary_then_headings(self):
        """The scar's shape: a two-row summary, a gap, headings on row 4."""
        return self.book('statement.xlsx', [
            ['Payment advice', SECRET],
            ['Total paid', 123456.78],
            [],
            ['Policy_Number', 'Insured', 'Premium_Before_GST', 'IRDA', 'Bank'],
            ['P-0001', 'Synthetic One', 1000.00, 150.00, SECRET],
            ['P-0002', 'Synthetic Two', 2000.00, 300.00, SECRET],
        ])

    def draft(self, message, stamp=''):
        return ('# A draft\n\n> Notes for us.\n%s\n\n## The message (copy '
                'from the next line)\n\n%s\n' % (stamp, message))

    def run_check(self, text):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            problems = self.ac.check_file_faults(text, root=self.root)
        return problems, out.getvalue()

    def stamp(self, name, tail=''):
        return '> FILE-CHECK: %s md5=%s%s' % (
            name, _md5(os.path.join(self.root, name)), tail)

    # -- what counts as calling a file wrong -------------------------------

    def test_the_scars_own_words_are_a_file_fault(self):
        self.assertEqual(self.ac.file_faults(self.draft(SCAR_LINE)),
                         [SCAR_LINE])

    def test_ordinary_asks_and_told_lines_are_not(self):
        message = '\n\n'.join([
            'Zuno: our mistake, the file is fine. Please ignore point 2.',
            '**1. August grids.** We used July\'s. Please send them.',
            '**3. 261975643400.** Net premium is still 0 in the new file. '
            'What is the net premium?',
            '**5. Not on the partner API.** Can they be added there?',
        ])
        self.assertEqual(self.ac.file_faults(self.draft(message)), [])
        self.assertEqual(self.run_check(self.draft(message)), (0, ''))

    def test_our_own_notes_are_not_the_message(self):
        text = self.draft('**1. Grids.** Please send the August grids.',
                          stamp='> Her file has no column headings - not '
                                'said to her.')
        self.assertEqual(self.ac.file_faults(text), [])

    def test_other_ways_of_calling_a_file_wrong(self):
        for line in ('The Care statement is blank.',
                     'The second sheet is missing.',
                     'This file cannot be opened.',
                     'It looks like the wrong sheet.',
                     'The rows came without headers.'):
            self.assertEqual(self.ac.file_faults(self.draft(line)), [line],
                             line)

    # -- the stamp ---------------------------------------------------------

    def test_a_file_fault_with_no_stamp_is_refused(self):
        self.summary_then_headings()
        problems, said = self.run_check(self.draft(SCAR_LINE))
        self.assertEqual(problems, 1)
        self.assertIn('NO FILE-CHECK STAMP', said)
        self.assertIn(SCAR_LINE[:60], said)

    def test_a_stamp_for_other_bytes_is_refused(self):
        name = self.summary_then_headings()
        stamp = '> FILE-CHECK: %s md5=%s' % (name, '0' * 32)
        problems, said = self.run_check(self.draft(SCAR_LINE, stamp))
        self.assertEqual(problems, 1)
        self.assertIn('the stamp is for other bytes', said)

    def test_a_stamp_for_a_file_that_is_not_there_is_refused(self):
        stamp = '> FILE-CHECK: nowhere.xlsx md5=%s' % ('0' * 32)
        problems, said = self.run_check(self.draft(SCAR_LINE, stamp))
        self.assertEqual(problems, 1)
        self.assertIn('no such file', said)

    # -- the scar itself ---------------------------------------------------

    def test_no_headings_is_refused_when_row_four_reads_as_headings(self):
        name = self.summary_then_headings()
        problems, said = self.run_check(
            self.draft(SCAR_LINE, self.stamp(name)))
        self.assertEqual(problems, 1)
        self.assertIn('row   4:   5 filled,   5 text   <- reads as a '
                      'HEADING row', said)
        self.assertIn('REFUSED: the message says there are no headings, '
                      'and row 4 of "Sheet1" reads as headings.', said)
        self.assertIn('not-headings=4', said)

    def test_it_prints_counts_and_never_a_cell(self):
        name = self.summary_then_headings()
        _, said = self.run_check(self.draft(SCAR_LINE, self.stamp(name)))
        for value in (SECRET, 'Policy_Number', 'Synthetic One', '123456.78',
                      'P-0001'):
            self.assertNotIn(value, said)

    def test_a_file_that_really_has_no_headings_passes(self):
        name = self.book('bare.xlsx', [
            ['P-0001', 'Synthetic One', 1000.00, 150.00, 'x'],
            ['P-0002', 'Synthetic Two', 2000.00, 300.00, 'y'],
        ])
        problems, said = self.run_check(
            self.draft(SCAR_LINE, self.stamp(name)))
        self.assertEqual(problems, 0)
        self.assertIn('md5 ok', said)
        self.assertNotIn('REFUSED', said)

    def test_a_row_read_and_named_as_not_headings_passes(self):
        name = self.summary_then_headings()
        problems, said = self.run_check(
            self.draft(SCAR_LINE, self.stamp(name, ' not-headings=4')))
        self.assertEqual(problems, 0)
        self.assertNotIn('REFUSED', said)

    def test_naming_another_row_does_not_clear_row_four(self):
        name = self.summary_then_headings()
        problems, _ = self.run_check(
            self.draft(SCAR_LINE, self.stamp(name, ' not-headings=1,2')))
        self.assertEqual(problems, 1)

    def test_a_fault_that_is_not_about_headings_needs_only_the_stamp(self):
        name = self.summary_then_headings()
        problems, said = self.run_check(self.draft(
            'The second sheet is missing.', self.stamp(name)))
        self.assertEqual(problems, 0)
        self.assertIn('reads as a HEADING row', said)

    def test_numbers_typed_as_text_are_still_figures(self):
        name = self.book('typed.xlsx', [
            ['Policy', 'Insured', 'Premium', 'Commission'],
            ['P-0001', 'Synthetic One', '1,000.00', '15%'],
        ])
        shape = self.ac.probe(os.path.join(self.root, name))
        self.assertEqual(shape['Sheet1'],
                         [(1, 4, 4, True), (2, 4, 2, False)])

    def test_a_title_line_is_not_headings(self):
        name = self.book('titled.xlsx', [
            ['Statement', 'August 2026'],
            ['P-0001', 'Synthetic One', 1000.00, 150.00],
        ])
        shape = self.ac.probe(os.path.join(self.root, name))
        self.assertFalse(any(row[3] for row in shape['Sheet1']))

    def test_a_type_it_cannot_open_says_so_and_does_not_pass_silently(self):
        Path(self.root, 'scan.pdf').write_bytes(b'%PDF-1.4 synthetic')
        problems, said = self.run_check(self.draft(
            'The second sheet is missing.', self.stamp('scan.pdf')))
        self.assertEqual(problems, 0)
        self.assertIn('read every row or page of it yourself', said)
