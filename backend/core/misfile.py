"""DR-1c - on-disk MIS file-format sniffing + delimited-text reading.

The real insurer statements arrive in three on-disk containers
(docs/INSURER_MIS_FORMATS.md section 3.3, byte-probed s40):
  - real XLSX (a ZIP container):       Care, Go Digit, TATA AIG
  - TAB-SEPARATED TEXT named ".xls":   HDFC Ergo (both health + motor)
  - CSV:                               ICICI Lombard
The FILENAME therefore proves nothing - the HDFC files are the standing
counter-example - so the reader sniffs the leading BYTES and never trusts
the extension. Anything that is not recognisably one of the supported
containers (OLE2 legacy Excel binaries, UTF-16 text, NUL-bearing
binaries, undelimited prose) raises a LOUD ValueError naming the remedy;
it is never fed to a guessed parser (NO SILENT WRONG PAYOUT applied to
file reading).

PURE module in the normalize.py mold: no Django imports, no openpyxl, no
DB. recon.parse_mis_workbook routes on sniff_kind() and turns a text
container into sheet-like rows via rows_from_delimited_text(); the XLSX
branch stays with openpyxl in recon.py.
"""
import csv
import io

KIND_XLSX = 'xlsx'   # ZIP container - the OOXML .xlsx family
KIND_OLE2 = 'ole2'   # OLE2 compound file - a GENUINE legacy binary .xls
KIND_TEXT = 'text'   # anything else - treated as candidate delimited text

_ZIP_MAGIC = b'PK\x03\x04'
_OLE2_MAGIC = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
_UTF16_BOMS = (b'\xff\xfe', b'\xfe\xff')


def read_bytes(fileobj):
    """The whole file as bytes. Accepts bytes, a binary file-like (an upload
    object / BytesIO), or a filesystem path string. Insurer MIS statements are
    small (the largest real one is ~0.5 MB), so whole-file reads are fine."""
    if isinstance(fileobj, (bytes, bytearray)):
        return bytes(fileobj)
    read = getattr(fileobj, 'read', None)
    if read is not None:
        data = read()
        if not isinstance(data, bytes):
            raise ValueError('file object must be opened in BINARY mode '
                             '(got %s from read()).' % type(data).__name__)
        return data
    with open(fileobj, 'rb') as fh:
        return fh.read()


def sniff_kind(raw):
    """Classify the container by its leading bytes - never by filename."""
    if raw[:4] == _ZIP_MAGIC:
        return KIND_XLSX
    if raw[:8] == _OLE2_MAGIC:
        return KIND_OLE2
    return KIND_TEXT


def rows_from_delimited_text(raw):
    """Parse delimited-text bytes into a list of row TUPLES of strings,
    mirroring openpyxl's values_only rows so the shared header/row pipeline
    treats a text statement exactly like a sheet. Blank lines stay as empty
    rows (skipped downstream) so 1-based source row numbers keep matching the
    physical file line.

    Delimiter is a whole-file majority vote between TAB and comma (a
    delimiter-free banner line above the header must not blind the sniffer);
    tie goes to TAB, since a tab-separated header may legitimately contain
    commas but not vice versa. Everything unrecognisable is a LOUD
    ValueError - never a guessed parse.

    Known caveat: a QUOTED cell containing an embedded newline merges its
    physical lines into one csv record, so from that point on the 1-based
    row numbers refer to RECORDS, not file lines (cell VALUES stay correct;
    no real statement carries quoted newlines - probed s40).
    """
    if raw[:2] in _UTF16_BOMS:
        raise ValueError(
            'UTF-16 text is not supported - re-export the statement as '
            '.xlsx, or as UTF-8/ANSI CSV or tab-separated text.')
    if b'\x00' in raw:
        raise ValueError(
            'unrecognised binary file format - export the insurer MIS as '
            '.xlsx, or as CSV / tab-separated text.')
    try:
        text = raw.decode('utf-8-sig')
    except UnicodeDecodeError:
        try:
            text = raw.decode('cp1252')
        except UnicodeDecodeError:
            raise ValueError(
                'could not decode the file as UTF-8 or Windows-1252 text - '
                're-export the statement as .xlsx or as UTF-8 CSV / '
                'tab-separated text.')

    lines = [ln for ln in text.splitlines() if ln.strip()]
    if not lines:
        raise ValueError('the file is empty.')
    tab_lines = sum(1 for ln in lines if '\t' in ln)
    comma_lines = sum(1 for ln in lines if ',' in ln)
    if not tab_lines and not comma_lines:
        raise ValueError(
            'not a recognisable insurer MIS: neither an Excel workbook nor '
            'delimited text (no tab or comma separators found).')
    delimiter = '\t' if tab_lines >= comma_lines else ','
    return [tuple(row)
            for row in csv.reader(io.StringIO(text), delimiter=delimiter)]
