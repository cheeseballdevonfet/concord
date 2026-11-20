"""DR-1c - on-disk MIS file-format sniffing + delimited-text reading.

The real insurer statements arrive in three on-disk containers
(docs/INSURER_MIS_FORMATS.md section 3.3, byte-probed s40):
  - real XLSX (a ZIP container):       Care, Go Digit, TATA AIG
  - TAB-SEPARATED TEXT named ".xls":   HDFC Ergo (both health + motor)
  - CSV:                               ICICI Lombard
and, since XLS-XLSB-1 (2026-11-20), two more that core.misbinary reads:
  - a GENUINE legacy binary .xls (OLE2): Shriram, Manipal Cigna
  - .xlsb (a ZIP of binary parts):       Go Digit
The FILENAME therefore proves nothing - the HDFC files are the standing
counter-example - so the reader sniffs the leading BYTES and never trusts
the extension. Anything that is not recognisably one of the supported
containers (UTF-16 text, NUL-bearing binaries, undelimited prose) raises a
LOUD ValueError naming the remedy; it is never fed to a guessed parser (NO
SILENT WRONG PAYOUT applied to file reading).

PURE module in the normalize.py mold: no Django imports, no openpyxl, no
DB. recon.parse_mis_workbook routes on sniff_kind() and turns a text
container into sheet-like rows via rows_from_delimited_text(); the XLSX
branch stays with openpyxl in recon.py, the two binary ones with
core.misbinary.
"""
import csv
import gzip
import io
import zipfile

KIND_XLSX = 'xlsx'   # ZIP container - the OOXML .xlsx family
KIND_XLSB = 'xlsb'   # ZIP container holding a BINARY workbook (.xlsb)
KIND_OLE2 = 'ole2'   # OLE2 compound file - a GENUINE legacy binary .xls
KIND_TEXT = 'text'   # anything else - treated as candidate delimited text
_XLSB_WORKBOOK_PART = 'xl/workbook.bin'

_ZIP_MAGIC = b'PK\x03\x04'
_OLE2_MAGIC = b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
_UTF16_BOMS = (b'\xff\xfe', b'\xfe\xff')


# RECON-1 (s106): gzip is a real container in the wild - two of the
# seventeen real insurer statements are gzip named `.zip`. It is NOT a
# terminal kind: unwrap_compressed() decompresses and the INNER bytes are
# re-sniffed, so nothing downstream has to know about it.
_GZIP_MAGIC = b'\x1f\x8b'
KIND_GZIP = 'gzip'
_MAX_UNWRAP_BYTES = 64 * 1024 * 1024
_MAX_UNWRAP_DEPTH = 3
_UNWRAP_CHUNK = 1024 * 1024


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
    """Classify the container by its leading bytes - never by filename.
    A ZIP is an .xlsb when it carries the binary workbook part; openpyxl
    cannot open one, so it must not be taken for an .xlsx."""
    if raw[:4] == _ZIP_MAGIC:
        try:
            with zipfile.ZipFile(io.BytesIO(raw)) as zf:
                if _XLSB_WORKBOOK_PART in zf.namelist():
                    return KIND_XLSB
        except zipfile.BadZipFile:
            pass        # a broken ZIP: let the .xlsx reader say so
        return KIND_XLSX
    if raw[:8] == _OLE2_MAGIC:
        return KIND_OLE2
    if raw[:2] == _GZIP_MAGIC:
        return KIND_GZIP
    return KIND_TEXT


def unwrap_compressed(raw, _depth=0):
    """Return the bytes INSIDE a gzip wrapper, re-checked for a further
    wrapper; anything else is returned untouched.

    RECON-1 (s106). Two of the seventeen real insurer statements - both
    HDFC, named `.zip` but actually gzip (`1f 8b`) - were refused by the
    text reader because gzip is not ZIP and fell through to KIND_TEXT,
    where the compressed bytes contain NULs. Decompressed they are the
    same TAB-SEPARATED text the HDFC-shaped statements already import as,
    so re-sniffing lands them in the existing path with NO new dependency
    and no new parser on the money path. (The other two refusals, a real
    OLE2 .xls and an .xlsb, each need a third-party binary parser and were
    deliberately still refused then. XLS-XLSB-1, 2026-11-20: they are read
    now, by core.misbinary - the refusal had stopped the client three
    times, and the parsers are held to yielding the same rows as the .xlsx
    save of the same workbook.)

    BOUNDED, because this reads a file somebody sends us. A gzip stream
    can expand almost without limit from a tiny input, so the output is
    capped and the cap is a LOUD refusal, never a truncated parse - a
    silently shortened statement would reconcile against a partial book
    and under-report a mismatch. Nesting is capped too: a wrapper inside a
    wrapper is decompressed a bounded number of times, then refused.
    """
    if raw[:2] != _GZIP_MAGIC:
        return raw
    if _depth >= _MAX_UNWRAP_DEPTH:
        raise ValueError(
            'this file is gzip-compressed more than %d times over - that is '
            'not a statement, refusing to keep unwrapping it.'
            % _MAX_UNWRAP_DEPTH)
    out = bytearray()
    try:
        with gzip.GzipFile(fileobj=io.BytesIO(raw)) as fh:
            while True:
                chunk = fh.read(_UNWRAP_CHUNK)
                if not chunk:
                    break
                out.extend(chunk)
                if len(out) > _MAX_UNWRAP_BYTES:
                    raise ValueError(
                        'this gzip file expands past the %d MB limit - '
                        'refusing to read it rather than truncating a '
                        'statement (a shortened statement would reconcile '
                        'against a partial book and hide a mismatch).'
                        % (_MAX_UNWRAP_BYTES // (1024 * 1024)))
    except ValueError:
        raise
    except (OSError, EOFError) as exc:
        raise ValueError(
            'this file starts like gzip but could not be decompressed (%s) '
            '- re-export the statement as .xlsx, or as CSV / '
            'tab-separated text.' % exc)
    return unwrap_compressed(bytes(out), _depth + 1)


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
