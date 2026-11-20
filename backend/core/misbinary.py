"""Old binary Excel statements as sheet-like rows (XLS-XLSB-1).

Two containers insurers really send that openpyxl cannot open:

  - the legacy binary .xls (an OLE2 compound file): Shriram, Manipal Cigna
  - .xlsb (a ZIP of binary parts):                  Go Digit

Until 2026-11-20 both were refused and the sender told to save the file as
.xlsx. That stopped the client's reconciliation three times, so they are
read here instead - by xlrd and pyxlsb, each reading only the format it was
written for.

THE RULE THIS MODULE HOLDS: a statement read here yields the SAME rows, cell
for cell, as the same workbook saved as .xlsx and read by openpyxl. The
shared header/row pipeline in recon.parse_mis_workbook must not be able to
tell which container a row came from. So each value is brought to the form
openpyxl gives:

  - a whole number below 1e16 is an int, anything else numeric a float.
    MEASURED on Excel 2026-11-20, not assumed: Excel writes a whole number
    into .xlsx as plain digits up to 9999999999999990 (openpyxl reads those
    as int) and as "1E+16" from there on (a float). The old formats hold
    every number as a double, so without this a policy number typed as a
    number would read 9876543210.0 here and 9876543210 from the .xlsx.
  - a date cell is a datetime (a time-only cell a time)
  - a boolean is a bool, an error cell its text ('#N/A'), an empty cell None

One difference is NOT closed, and it cannot change a reconciliation: .xlsb
carries no cell format this reader can see, so a DATE cell in an .xlsb comes
through as Excel's serial number. A statement's reconciled columns are the
policy number and two amounts - none is a date.

Anything that cannot be read is a LOUD ValueError naming the remedy; a
partly read sheet is never returned (NO SILENT WRONG PAYOUT applied to file
reading). Pure module: no Django, no DB.
"""
import io
import os
import zipfile

# An .xlsb is a ZIP: refuse one that would expand past this rather than
# read it (the same bound misfile puts on gzip).
MAX_EXPANDED_BYTES = 64 * 1024 * 1024
_INT_LIMIT = 1e16

REMEDY = ('Open it in Excel, save it as an Excel Workbook (.xlsx), and '
          'upload that.')

# BIFF12 error codes (the byte a BrtCellError / BrtFmlaError record holds).
_XLSB_ERRORS = {0x00: '#NULL!', 0x07: '#DIV/0!', 0x0F: '#VALUE!',
                0x17: '#REF!', 0x1D: '#NAME?', 0x24: '#NUM!', 0x2A: '#N/A',
                0x2B: '#GETTING_DATA'}


def _number(value):
    """A numeric cell in the form openpyxl gives for the same workbook."""
    if isinstance(value, bool):
        return value
    if isinstance(value, float) and value.is_integer() \
            and abs(value) < _INT_LIMIT:
        return int(value)
    return value


def _pick(names, sheet_name):
    """Index of the sheet to read: the named one, else the first."""
    if not names:
        raise ValueError('the workbook has no sheets.')
    if not sheet_name:
        return 0
    if sheet_name not in names:
        raise ValueError('sheet %r not found (sheets: %s)'
                         % (sheet_name, ', '.join(names)))
    return names.index(sheet_name)


def rows_from_xls(raw, sheet_name=''):
    """Rows of one sheet of a legacy binary .xls, as openpyxl would give
    them for the same workbook saved as .xlsx."""
    import xlrd
    try:
        book = xlrd.open_workbook(file_contents=raw, on_demand=True)
    except Exception as exc:
        raise ValueError(
            'this legacy binary Excel file (.xls) could not be read (%s). %s'
            % (str(exc)[:120] or type(exc).__name__, REMEDY))
    try:
        sheet = book.sheet_by_index(_pick(book.sheet_names(), sheet_name))
        rows = []
        for r in range(sheet.nrows):
            row = []
            for cell in sheet.row(r):
                ctype, value = cell.ctype, cell.value
                if ctype in (xlrd.XL_CELL_EMPTY, xlrd.XL_CELL_BLANK):
                    row.append(None)
                elif ctype == xlrd.XL_CELL_NUMBER:
                    row.append(_number(value))
                elif ctype == xlrd.XL_CELL_DATE:
                    row.append(_xls_date(value, book.datemode))
                elif ctype == xlrd.XL_CELL_BOOLEAN:
                    row.append(bool(value))
                elif ctype == xlrd.XL_CELL_ERROR:
                    row.append(xlrd.error_text_from_code.get(
                        value, '#ERROR'))
                else:
                    row.append(value if value != '' else None)
            rows.append(tuple(row))
        return rows
    finally:
        book.release_resources()


def _xls_date(value, datemode):
    import xlrd
    try:
        moment = xlrd.xldate.xldate_as_datetime(value, datemode)
    except Exception:
        return _number(value)       # not a real date: keep the number
    if 0 <= value < 1:
        return moment.time()
    return moment


def rows_from_xlsb(raw, sheet_name=''):
    """Rows of one sheet of an .xlsb workbook. Dates come through as
    Excel's serial numbers (see the module docstring)."""
    import pyxlsb
    try:
        with zipfile.ZipFile(io.BytesIO(raw)) as zf:
            expanded = sum(info.file_size for info in zf.infolist())
    except zipfile.BadZipFile as exc:
        raise ValueError('this .xlsb file could not be read (%s). %s'
                         % (exc, REMEDY))
    if expanded > MAX_EXPANDED_BYTES:
        raise ValueError(
            'this .xlsb file expands past the %d MB limit - refusing to '
            'read it rather than truncating a statement.'
            % (MAX_EXPANDED_BYTES // (1024 * 1024)))
    try:
        with pyxlsb.open_workbook(io.BytesIO(raw)) as book:
            index = _pick(list(book.sheets), sheet_name)
            with book.get_sheet(index + 1) as sheet:
                return _xlsb_rows(sheet)
    except ValueError:
        raise
    except Exception as exc:
        raise ValueError(
            'this .xlsb file could not be read (%s). %s'
            % (str(exc)[:120] or type(exc).__name__, REMEDY))


def _xlsb_rows(sheet):
    """The sheet's rows, read from pyxlsb's record stream.

    pyxlsb's own Worksheet.rows() gives a cell's value without its record
    type, so an error cell arrives as the text '0x2a' - the same thing a
    TEXT cell holding '0x2a' would give. This walks the same records with
    the type in hand (it mirrors rows(sparse=False), pyxlsb 1.0.10, which
    requirements.txt pins; tests_misbinary fails if an upgrade changes it).
    """
    from pyxlsb import biff12
    width = sheet.dimension.c + sheet.dimension.w
    reader = sheet._reader
    strings = sheet._stringtable
    reader.seek(sheet._data_offset, os.SEEK_SET)
    rows, row, row_num = [], None, -1
    for recid, rec in reader:
        if recid == biff12.ROW and rec.r != row_num:
            if row is not None:
                rows.append(tuple(row))
            while row_num < rec.r - 1:      # rows the file leaves out
                row_num += 1
                rows.append((None,) * width)
            row_num = rec.r
            row = [None] * width
        elif biff12.BLANK <= recid <= biff12.FORMULA_BOOLERR:
            value = rec.v
            if recid in (biff12.BOOLERR, biff12.FORMULA_BOOLERR):
                value = _XLSB_ERRORS.get(int(value, 16), '#ERROR')
            elif recid == biff12.STRING and strings is not None:
                value = strings[value]
            elif recid in (biff12.NUM, biff12.FLOAT, biff12.FORMULA_FLOAT):
                value = _number(value)
            if isinstance(value, str) and value == '':
                value = None
            row[rec.c] = value
        elif recid == biff12.SHEETDATA_END:
            break
    if row is not None:
        rows.append(tuple(row))
    return rows


