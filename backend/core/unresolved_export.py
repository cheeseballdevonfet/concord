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
from openpyxl.utils import get_column_letter

from core import unresolved_names

# Local styles rather than an import from reports_export: this workbook goes
# to a CLIENT, so its look is allowed to diverge from the internal exports
# without dragging one to follow the other.
_HEADER_FILL = PatternFill('solid', fgColor='1F2A37')
_HEADER_FONT = Font(bold=True, color='FFFFFF')
_FILLIN_FILL = PatternFill('solid', fgColor='FFF7CC')
_MASKED_FILL = PatternFill('solid', fgColor='FDE8E8')
# W-7: the client's OWN entities. Deliberately a CALM grey, not the
# alarm tint the fill-in columns use - it is not a problem for them to
# solve, it is a row they should skip.
_IN_HOUSE_FILL = PatternFill('solid', fgColor='EEF1F5')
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
    # get_column_letter, NOT cell(row=1).column_letter: row 1 now carries a
    # merged banner on the name sheets, and a MergedCell has no
    # column_letter (it raises AttributeError).
    for i, w in enumerate(widths, start=1):
        ws.column_dimensions[get_column_letter(i)].width = w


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

    # The source filename ONLY - never our folder path, and never the
    # internal batch id / staging status. They are engineering breadcrumbs
    # on a document someone else has to fill in (s72 pre-send review).
    filename = batch['original_filename'] or ''
    filename = filename.replace('\\', '/').rsplit('/', 1)[-1]

    rows = [
        ('File you sent', filename or '(not recorded)'),
        ('Cycle', batch['cycle_month']),
        ('', ''),
        ('Company names to confirm', head['distinct_insurers']),
        ('Partner names to confirm', head['distinct_partners']),
        ('  of which entirely hidden behind a company name',
         head['masked_partners']),
        ('Rows these names are blocking', head['blocked_rows']),
        ('Net premium on those rows', head['net_premium']),
        ('  of which blocked on BOTH a company and a partner name',
         head['both_columns_rows']),
        ('Rows blocked with no premium in the file',
         head['rows_without_premium']),
        ('Rows that are a file problem, not a name', head['defect_rows']),
        # W-7: stated on the Summary so the count the client sees on the
        # partner sheet is explained before they reach it.
        ('  of the partner names, your own in-house entities (skip these)',
         head['in_house_partners']),
    ]
    r = 6
    for label, value in rows:
        ws.cell(row=r, column=1, value=label).font = Font(bold=bool(label))
        cell = ws.cell(row=r, column=2, value=value)
        if isinstance(value, Decimal):
            cell.value = _num(value)
            cell.number_format = _MONEY_FMT
        r += 1

    for text in (
            ('HIDDEN NAMES: a row reports only the FIRST thing it could not '
             'match. Where the company name failed, we never got as far as '
             'looking at the partner name - so those partner names appear on '
             'no screen today and will surface only once the company names '
             'are fixed. They are listed here so the work is not discovered '
             'late. A name is marked "Yes" when EVERY row carrying it is '
             'hidden, and "Some rows" when only part of it is.'),
            ('WHY THE TWO NAME SHEETS ADD UP TO MORE THAN THE TOTAL ABOVE: '
             'a policy blocked on both a company name and a partner name is '
             'counted once here, but appears on BOTH sheets - once under '
             'each name, because both have to be answered before that policy '
             'can be paid. The figure above is the unduplicated one.')):
        note = ws.cell(row=r + 1, column=1, value=text)
        note.font = _NOTE_FONT
        note.alignment = _WRAP
        ws.merge_cells(start_row=r + 1, start_column=1, end_row=r + 4,
                       end_column=6)
        r += 5
    _widths(ws, [52, 22, 14, 14, 14, 14])
    return ws


def _name_sheet(wb, title, entries, side, show_masked, intro, fillin_label,
                total_rows, total_premium, shared_rows):
    ws = wb.create_sheet(title)

    # The intro sits ABOVE the header so it cannot be scrolled past or
    # missed by a reader who goes straight to the numbers.
    banner = ws.cell(row=1, column=1, value=intro)
    banner.font = _NOTE_FONT
    banner.alignment = _WRAP
    ws.merge_cells(start_row=1, start_column=1, end_row=3, end_column=7)

    labels = ['%s name in your file' % side, 'Rows blocked',
              'Net premium on those rows (Rs)']
    if show_masked:
        labels.append('Hidden behind a company name?')
    labels += ['Example row numbers', fillin_label, 'Notes (please fill in)']
    _header(ws, labels, row=4)

    r = 5
    for entry in entries:
        ws.cell(row=r, column=1, value=entry['name'])
        ws.cell(row=r, column=2, value=entry['rows'])
        premium = ws.cell(row=r, column=3, value=_num(entry['net_premium']))
        premium.number_format = _MONEY_FMT
        c = 4
        if show_masked:
            # Three states, not two: a partly-hidden name is already
            # visible but still carries hidden rows, and filtering on
            # "Yes" alone used to miss them entirely.
            flag = ('Yes' if entry['masked']
                    else ('Some rows' if entry['partly_masked'] else ''))
            cell = ws.cell(row=r, column=c, value=flag)
            if flag:
                cell.fill = _MASKED_FILL
            c += 1
        ws.cell(row=r, column=c,
                value=', '.join(str(n) for n in entry['examples']))
        # W-7: an IN-HOUSE name is the client's own business. It stays on
        # the sheet and in every total (it IS blocked), but the ask is
        # withdrawn: the fill-in cell answers itself and is not tinted for
        # input, so nobody maps BeyondSure's own direct business onto a
        # payable partner - a refusal they would only meet later.
        if entry.get('in_house'):
            answer = ws.cell(row=r, column=c + 1,
                             value=unresolved_names.IN_HOUSE_FILLIN)
            answer.font = _NOTE_FONT
            for col in (1, c + 1, c + 2):
                ws.cell(row=r, column=col).fill = _IN_HOUSE_FILL
        else:
            # The two fill-in columns, tinted so it is obvious what is wanted.
            ws.cell(row=r, column=c + 1).fill = _FILLIN_FILL
            ws.cell(row=r, column=c + 2).fill = _FILLIN_FILL
        r += 1

    if r == 5:
        ws.cell(row=5, column=1,
                value='Nothing outstanding on this side.').font = _NOTE_FONT
    else:
        # The sheet's OWN total, stated where a reader would otherwise sum
        # the column themselves and find it disagreeing with the Summary.
        total = ('Total on this sheet: %d row(s), Rs %s.'
                 % (total_rows, unresolved_names.fmt_inr(total_premium)))
        if shared_rows:
            total += (' %d of these row(s) also appear on the other name '
                      'sheet, because they are blocked on both a company and '
                      'a partner name - so the two sheets deliberately add '
                      'up to more than the Summary total.' % shared_rows)
        cell = ws.cell(row=r + 1, column=1, value=total)
        cell.font = _NOTE_FONT
        cell.alignment = _WRAP
        ws.merge_cells(start_row=r + 1, start_column=1, end_row=r + 3,
                       end_column=7)

    widths = [40, 13, 26]
    if show_masked:
        widths.append(28)
    _widths(ws, widths + [20, 38, 34])
    return ws


def _defect_sheet(wb, defects):
    ws = wb.create_sheet('Row defects')
    _header(ws, ['Row in your file', 'Policy number', 'Product',
                 'Company name', 'Partner name', 'Net premium (Rs)',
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
        # The PLAIN reason: the raw one carries our own snake_case field
        # names. unresolved_names returns the raw text unchanged for any
        # shape it does not recognise, so nothing is ever swallowed.
        reason = ws.cell(row=r, column=7,
                         value=d.get('plain_reason') or d['reason'])
        reason.alignment = _WRAP
        r += 1
    if r == 2:
        ws.cell(row=2, column=1,
                value='No file defects - every row parsed.').font = _NOTE_FONT
    _widths(ws, [16, 24, 12, 28, 28, 18, 70])
    return ws


_COMPANY_INTRO = (
    'These are company names in your file that our records do not hold yet. '
    'Your spelling is not in question - in most cases we simply do not have '
    'that company on our list, and we will add it. Please fill in the last '
    'two columns only where a company here is one you know under a different '
    'name, or where the entry is not a company at all. Note: a policy '
    'blocked on both a company name and a partner name also appears on the '
    'Partner names sheet, so the two sheets add up to more than the total on '
    'Summary.')

_PARTNER_INTRO = (
    'These are partner names in your file we could not match to a partner on '
    'our list. Please fill in the name as it should read, so the policies '
    'against it can be paid to the right partner. Note: a policy blocked on '
    'both a company name and a partner name also appears on the Company '
    'names sheet, so the two sheets add up to more than the total on '
    'Summary. '
    # W-7: said in the intro as well as on the row, because the row is easy
    # to skim past on a sheet whose whole purpose is filling cells in.
    'Rows shaded grey are your OWN business booked directly - there is '
    'nothing to fill in against those, and they are listed only so the row '
    'and premium counts on this sheet still tie back to your file.')


def build_workbook(analysis):
    """The client-facing workbook for one core.unresolved_names analysis."""
    head = analysis['headline']
    wb = Workbook()
    _summary_sheet(wb, analysis)
    _name_sheet(wb, 'Company names', analysis['insurers'], 'Company',
                show_masked=False, intro=_COMPANY_INTRO,
                fillin_label='Company you know this as (please fill in)',
                total_rows=head['insurer_rows'],
                total_premium=head['insurer_premium'],
                shared_rows=head['both_columns_rows'])
    _name_sheet(wb, 'Partner names', analysis['partners'], 'Partner',
                show_masked=True, intro=_PARTNER_INTRO,
                fillin_label='Name as it should read (please fill in)',
                total_rows=head['partner_rows'],
                total_premium=head['partner_premium'],
                shared_rows=head['both_columns_rows'])
    _defect_sheet(wb, analysis['defects'])
    return wb
