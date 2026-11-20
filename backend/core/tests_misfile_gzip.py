"""RECON-1 - a gzip-wrapped insurer statement is a statement, not a binary
blob. Runs in the preship gate.

MEASURED on the 17 REAL insurer statements in
`client_data/reincomingcommissionconcord/` (Rashi, 2026-08-26): running the
production `recon.parse_mis_workbook` over all of them, **13 parsed and 4
were refused**. Two of the four are HDFC files named `.zip` that are
actually GZIP (`1f 8b`): gzip is not ZIP, so `sniff_kind` fell through to
TEXT, the compressed bytes contain NULs, and the text reader refused them as
'unrecognised binary'. It refused CORRECTLY - it just could not see what it
had. Decompressed, both are the same TAB-SEPARATED text the HDFC-shaped
statements already import as. After this change: **15 of 17 parse**, the two
HDFC files yielding 33 and 28 rows.

THE TWO THEN STILL REFUSED WERE A DECISION, NOT AN OVERSIGHT: a real OLE2
`.xls` (Shriram) and an `.xlsb` (Go Digit) each need a third-party binary
parser, and two fewer binary parsers reading money was judged worth more than
two files.

RECALIBRATED 2026-11-20 (XLS-XLSB-1, Tanish's go): that decision is reversed.
The refusal stopped the client's reconciliation three times, so both formats
are read now, by core.misbinary, held to yielding the same rows as the .xlsx
save of the same workbook (tests_misbinary). What
`test_a_legacy_ole2_is_still_refused` still pins, unchanged, is the control:
a file that only LOOKS like one - the OLE2 signature and nothing readable
behind it - is refused loudly, never guessed at.

THE RULE: unwrap a container to see what is inside it, then judge the INSIDE
on its own bytes - but never unwrap unboundedly. A file somebody sends us
can expand almost without limit from a tiny input, so the cap is a LOUD
refusal rather than a truncated parse: a silently shortened statement would
reconcile against a partial book and hide a mismatch, which is precisely the
silent-wrong-payout shape.
"""
import gzip
import io

from django.test import SimpleTestCase

from core import misfile, models, recon

TAB_STATEMENT = (
    b'Policy_Num\tGross_Premium\tCommission\tMonth\n'
    b'POL-1\t10000\t1000\tJul-26\n'
    b'POL-2\t20000\t2000\tJul-26\n'
)
# RECALIBRATED (STMT-COLS-1, 2026-10-26): 'Policy_Num' is not a generic
# header, so with no layout the file is now refused (no policy number
# column). Read it as the real HDFC files are read - through a layout.
# Unsaved: these tests touch no database.
HDFC_STYLE = models.MisColumnMapping(
    name='hdfc-style', column_map={'policy_no': 'Policy_Num',
                                   'premium': 'Gross_Premium',
                                   'incoming_commission': 'Commission'})


def gz(payload):
    buf = io.BytesIO()
    with gzip.GzipFile(fileobj=buf, mode='wb') as fh:
        fh.write(payload)
    return buf.getvalue()


class SniffTests(SimpleTestCase):
    def test_gzip_is_recognised_as_its_own_kind(self):
        self.assertEqual(misfile.sniff_kind(gz(TAB_STATEMENT)),
                         misfile.KIND_GZIP)

    def test_plain_text_is_untouched(self):
        self.assertEqual(misfile.sniff_kind(TAB_STATEMENT),
                         misfile.KIND_TEXT)
        self.assertEqual(misfile.unwrap_compressed(TAB_STATEMENT),
                         TAB_STATEMENT)

    def test_unwrapping_returns_the_inner_bytes(self):
        self.assertEqual(misfile.unwrap_compressed(gz(TAB_STATEMENT)),
                         TAB_STATEMENT)

    def test_a_wrapper_inside_a_wrapper_is_peeled(self):
        self.assertEqual(misfile.unwrap_compressed(gz(gz(TAB_STATEMENT))),
                         TAB_STATEMENT)


class BoundsTests(SimpleTestCase):
    """A file somebody sends us is untrusted input."""

    def test_a_decompression_bomb_is_refused_not_truncated(self):
        bomb = gz(b'\x00' * (200 * 1024))
        with self.settings():
            original = misfile._MAX_UNWRAP_BYTES
            misfile._MAX_UNWRAP_BYTES = 1024
            try:
                with self.assertRaises(ValueError) as ctx:
                    misfile.unwrap_compressed(bomb)
            finally:
                misfile._MAX_UNWRAP_BYTES = original
        msg = str(ctx.exception)
        self.assertIn('expands past', msg)
        # It must say WHY refusing beats truncating - the reason is the rule.
        self.assertIn('hide a mismatch', msg)

    def test_endless_nesting_is_refused(self):
        payload = TAB_STATEMENT
        for _ in range(misfile._MAX_UNWRAP_DEPTH + 1):
            payload = gz(payload)
        with self.assertRaises(ValueError) as ctx:
            misfile.unwrap_compressed(payload)
        self.assertIn('refusing to keep unwrapping', str(ctx.exception))

    def test_corrupt_gzip_is_a_loud_refusal_with_a_way_forward(self):
        broken = gz(TAB_STATEMENT)[:20] + b'garbage-not-a-stream'
        with self.assertRaises(ValueError) as ctx:
            misfile.unwrap_compressed(broken)
        msg = str(ctx.exception)
        self.assertIn('could not be decompressed', msg)
        self.assertIn('re-export', msg)


class ParsePathTests(SimpleTestCase):
    """End to end through the production parser - the thing that was
    actually broken."""

    def test_a_gzipped_tab_statement_parses(self):
        rows = recon.parse_mis_workbook(gz(TAB_STATEMENT),
                                        mapping=HDFC_STYLE)
        self.assertEqual(len(rows), 2)
        self.assertEqual(rows[1][1]['policy_no'], 'POL-2')

    def test_it_parses_identically_to_the_uncompressed_file(self):
        """The wrapper must change nothing about the data - if it did, a
        compressed statement and its plain twin would reconcile
        differently."""
        self.assertEqual(
            recon.parse_mis_workbook(gz(TAB_STATEMENT), mapping=HDFC_STYLE),
            recon.parse_mis_workbook(TAB_STATEMENT, mapping=HDFC_STYLE))

    def test_a_legacy_ole2_is_still_refused(self):
        """THE CONTROL. Unwrapping gzip must not turn into guessing at
        every unknown container."""
        with self.assertRaises(ValueError) as ctx:
            recon.parse_mis_workbook(b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1rest')
        self.assertIn('legacy binary Excel', str(ctx.exception))
