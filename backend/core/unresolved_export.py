"""W-2 (BUILDABLE-NOW sprint) - the unresolved-name workbook.

The .xlsx the client fills in, built from a core.unresolved_names analysis.
Four sheets:

  Summary        the headline sentence + the counts behind it, so the number
                 quoted in a planning meeting comes from the file itself.
  Company names  one row per unresolved insurer spelling.
  Partner names  one row per unresolved partner spelling, with the MASKED
                 ones marked and explained in the sheet (they are the half
                 of the work nothing else in the product shows).
  Row defects    the rows that are NOT a naming problem - one row each, so
                 whoever owns the source file can fix them directly.

NO SUGGESTED MATCH IS PRINTED. The 2026-08-08 build of the by-hand version
scored on shared tokens and proposed "Abchlor Investments -> Marfatia
Investments" - a match on the word "Investments" alone, i.e. a WRONG PARTNER
and a wrong payout had it been confirmed. A blank fill-in column is the
correct output: the client names it, we map it.

K-2 internal artifact - writing the file is not a send (seam (b) uncrossed);
the money it prints is summed, never computed (engine.py not imported).
"""
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill

from core import unresolved_names

# Local styles rather than an import from reports_export: this workbook goes
# to a CLIENT, so its look is allowed to diverge from the internal exports
# without dragging one to follow the other.
_HEADER_FILL = PatternFill('solid', fgColor='1F2A37')
_HEADER_FONT = Font(bold=True, color='FFFFFF')
_FILLIN_FILL = PatternFill('solid', fgColor='FFF7CC')
_MASKED_FILL = PatternFill('solid', fgColor='FDE8E8')
_TITLE_FONT = Font(bold=True, size=14)
_NOTE_FONT = Font(italic=True, size=9, color='6B7280')
_MONEY_FMT = '#,##0.00'
_WRAP = Alignment(wrap_text=True, vertical='top')


def _num(value):
    """A Decimal (or None) -> a numeric cell, or a BLANK cell. Never 0: a
    row whose premium the file did not carry is unknown, not free."""
    if value is None:
        return None
    return round(float(Decimal(str(value))), 2)


def _header(ws, labels, row=1):
    for c, label in enumerate(labels, start=1):
        cell = ws.cell(row=row, column=c, value=label)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
    ws.freeze_panes = ws.cell(row=row + 1, column=1)


def _widths(ws, widths):
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[ws.cell(row=1, column=i).column_letter].width = w


def _summary_sheet(wb, analysis):
    ws = wb.active
    ws.title = 'Summary'
    batch = analysis['batch']
    head = analysis['headline']

    ws.cell(row=1, column=1, value='Names we could not match').font = \
        _TITLE_FONT
    ws.cell(row=2, column=1,
            value=unresolved_names.headline_line(analysis)).alignment = _WRAP
    ws.merge_cells(start_row=2, start_column=1, end_row=4, end_column=6)

    rows = [
        ('File', batch['original_filename'] or '(not recorded)'),
        ('Cycle', batch['cycle_month']),
        ('Upload reference', 'batch %s (%s)' % (batch['id'], batch['status'])),
        ('', ''),
        ('Company names to confirm', head['distinct_insurers']),
        ('Partner names to confirm', head['distinct_partners']),
        ('  of which hidden behind a company name',
         head['masked_partners']),
        ('Rows these names are blocking', head['blocked_rows']),
        ('Net premium on those rows', head['net_premium']),
        ('Rows blocked with no premium in the file',
         head['rows_without_premium']),
        ('Rows that are a file problem, not a name', head['defect_rows']),
    ]
    r = 6
    for label, value in rows:
        ws.cell(row=r, column=1, value=label).font = Font(bold=bool(label))
        cell = ws.cell(row=r, column=2, value=value)
        if isinstance(value, Decimal):
            cell.value = _num(value)
            cell.number_format = _MONEY_FMT
        r += 1

    note = ws.cell(
        row=r + 1, column=1,
        value=('HIDDEN NAMES: a row reports only the FIRST thing it could '
               'not match. Where the company name failed, we never got as '
               'far as looking at the partner name - so those partner names '
               'appear on no screen today, and will surface only once the '
               'company names are fixed. They are included here, marked '
               'Hidden, so the work is not counted twice over.'))
    note.font = _NOTE_FONT
    note.alignment = _WRAP
    ws.merge_cells(start_row=r + 1, start_column=1, end_row=r + 4,
                   end_column=6)
    _widths(ws, [42, 22, 14, 14, 14, 14])
    return ws


def _name_sheet(wb, title, entries, side, show_masked):
    ws = wb.create_sheet(title)
    labels = ['%s name in your file' % side, 'Rows blocked',
              'Net premium on those rows']
    if show_masked:
        labels.append('Hidden behind a company name?')
    labels += ['Example row numbers',
               'Correct name (please fill in)', 'Notes (please fill in)']
    _header(ws, labels)

    r = 2
    for entry in entries:
        ws.cell(row=r, column=1, value=entry['name'])
        ws.cell(row=r, column=2, value=entry['rows'])
        premium = ws.cell(row=r, column=3, value=_num(entry['net_premium']))
        premium.number_format = _MONEY_FMT
        c = 4
        if show_masked:
            cell = ws.cell(row=r, column=c,
                           value='Yes' if entry['masked'] else '')
            if entry['masked']:
                cell.fill = _MASKED_FILL
            c += 1
        ws.cell(row=r, column=c,
                value=', '.join(str(n) for n in entry['examples']))
        # The two fill-in columns, tinted so it is obvious what is wanted.
        ws.cell(row=r, column=c + 1).fill = _FILLIN_FILL
        ws.cell(row=r, column=c + 2).fill = _FILLIN_FILL
        r += 1

    if r == 2:
        ws.cell(row=2, column=1,
                value='Nothing outstanding on this side.').font = _NOTE_FONT

    widths = [40, 13, 22]
    if show_masked:
        widths.append(28)
    _widths(ws, widths + [20, 34, 34])
    return ws


def _defect_sheet(wb, defects):
    ws = wb.create_sheet('Row defects')
    _header(ws, ['Row in your file', 'Policy number', 'Product',
                 'Company name', 'Partner name', 'Net premium',
                 'What is wrong'])
    r = 2
    for d in defects:
        ws.cell(row=r, column=1, value=d['source_row_number'])
        ws.cell(row=r, column=2, value=d['policy_no'])
        ws.cell(row=r, column=3, value=d['product'])
        ws.cell(row=r, column=4, value=d['insurer'])
        ws.cell(row=r, column=5, value=d['partner'])
        cell = ws.cell(row=r, column=6, value=_num(d['net_premium']))
        cell.number_format = _MONEY_FMT
        reason = ws.cell(row=r, column=7, value=d['reason'])
        reason.alignment = _WRAP
        r += 1
    if r == 2:
        ws.cell(row=2, column=1,
                value='No file defects - every row parsed.').font = _NOTE_FONT
    _widths(ws, [16, 24, 12, 28, 28, 16, 70])
    return ws


def build_workbook(analysis):
    """The client-facing workbook for one core.unresolved_names analysis."""
    wb = Workbook()
    _summary_sheet(wb, analysis)
    _name_sheet(wb, 'Company names', analysis['insurers'], 'Company',
                show_masked=False)
    _name_sheet(wb, 'Partner names', analysis['partners'], 'Partner',
                show_masked=True)
    _defect_sheet(wb, analysis['defects'])
    return wb
