"""M7 report exports (spec UI_STRUCTURE screen 9) - openpyxl .xlsx builders.

Two families of workbook:
  (1) build_report_xlsx(payload) - ANY of the six reports, rendered straight
      from its self-describing column/row/totals payload (core.reports). The
      exported TOTALS row carries the payload's Python-summed Decimals (GAP-S1d
      / OQ-12b - foot-to-the-paise), NEVER a spreadsheet re-sum of the cells.
  (2) build_master_payout_xlsx(cycle) - the Master Payout A1b OUTPUT CONTRACT
      (s21 finance reply A1: "show all fields ... as given in the attached
      Excel"): 36 columns A..AJ, one row per record on the cycle's sheet. A
      computed-money column for a HELD / motor record exports the HOLD marker,
      never a number (NO SILENT WRONG PAYOUT); a source field with no typed
      home stays blank, never fabricated.

K-2 (omnibus kickoff, user-confirmed): a user-initiated download of SYNTHETIC /
dev data is an INTERNAL artifact, not a seam-(b) send - nothing leaves the
platform for a partner / insurer. This module computes NO money and does NOT
import engine.py (seam (a) untouched); it only formats already-computed figures.
"""
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

from core import approvals, models, payouts, rate_rules, reports

# What a computed-money column shows when the figure is HELD (e.g. a motor
# OD/TP basis is unresolved, or no rate resolved): the record carries NULL money
# + a HOLD status, so the cell states HOLD rather than a fabricated 0.
HOLD_MARKER = 'HOLD'

_HEADER_FILL = PatternFill('solid', fgColor='1F2A37')
_HEADER_FONT = Font(bold=True, color='FFFFFF')
_TITLE_FONT = Font(bold=True, size=14)
_TOTAL_FONT = Font(bold=True)
_MONEY_FMT = '#,##0.00'
_RIGHT = Alignment(horizontal='right')


def _num(value):
    """A money / decimal string (or Decimal, or None) -> float for a numeric
    Excel cell, or None for a blank cell. 2dp currency values round-trip
    exactly at the sheet's 2dp number format; the authoritative foot-to-the-
    paise total is the payload's Python sum, written verbatim in the totals
    row."""
    if value is None or value == '':
        return None
    return round(float(Decimal(str(value))), 2)


# ---------------------------------------------------------------------------
# (1) Generic report workbook - from a core.reports payload
# ---------------------------------------------------------------------------

def build_report_xlsx(payload):
    """A Workbook for one report payload (core.reports.build_report). The BLOCKED
    Recovery report has no table - the caller refuses to export it before
    reaching here."""
    wb = Workbook()
    ws = wb.active
    ws.title = 'Report'

    columns = payload['columns']
    ncols = max(1, len(columns))

    # Title block.
    ws.cell(row=1, column=1, value=payload['title']).font = _TITLE_FONT
    # PAY-5: an INTERNAL report, but the same unconditional-literal class -
    # it was equally untrue of the real July book.
    ws.cell(row=2, column=1,
            value='Cycle %s  |  Concord - internal report' % payload['cycle'])
    header_row = 4

    # Header row.
    for c, col in enumerate(columns, start=1):
        cell = ws.cell(row=header_row, column=c, value=col['label'])
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        if col['align'] == 'right':
            cell.alignment = _RIGHT

    # Data rows.
    r = header_row + 1
    for row in payload['rows']:
        _write_report_row(ws, r, columns, row)
        r += 1

    # Totals row (the payload's Python-summed Decimals - never a sheet re-sum).
    if payload.get('totals'):
        for c, col in enumerate(columns, start=1):
            cell = ws.cell(row=r, column=c,
                           value=_report_cell_value(col, payload['totals'], None))
            cell.font = _TOTAL_FONT
            _apply_kind_format(cell, col)
        r += 1

    # Scope-honesty note.
    if payload.get('note'):
        note = ws.cell(row=r + 1, column=1, value=payload['note'])
        note.font = Font(italic=True, size=9, color='6B7280')

    _size_columns(ws, columns)
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)

    # GAP-XLSX-1: a report may carry a second, per-policy table (the Insurer
    # report's gap analysis). It gets its own sheet, written by the same
    # row and format helpers as the first.
    detail = payload.get('detail')
    if detail:
        _write_detail_sheet(wb, payload, detail)
    return wb


def _write_detail_sheet(wb, payload, detail):
    ws = wb.create_sheet(detail['title'])
    columns = detail['columns']
    ws.cell(row=1, column=1,
            value='%s - %s' % (payload['title'], detail['title'])
            ).font = _TITLE_FONT
    ws.cell(row=2, column=1,
            value='Cycle %s  |  Concord - internal report' % payload['cycle'])
    header_row = 4
    for c, col in enumerate(columns, start=1):
        cell = ws.cell(row=header_row, column=c, value=col['label'])
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        if col['align'] == 'right':
            cell.alignment = _RIGHT
    r = header_row + 1
    for row in detail['rows']:
        _write_report_row(ws, r, columns, row)
        r += 1
    if detail.get('note'):
        note = ws.cell(row=r + 1, column=1, value=detail['note'])
        note.font = Font(italic=True, size=9, color='6B7280')
    _size_columns(ws, columns)
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)


def _write_report_row(ws, r, columns, row):
    for c, col in enumerate(columns, start=1):
        cell = ws.cell(row=r, column=c,
                       value=_report_cell_value(col, row['cells'], row))
        _apply_kind_format(cell, col)


def _report_cell_value(col, cells, row):
    """The value written for one column. A STATUS column reads the row's
    composite display status (never a cell); a money column becomes a number or
    blank; everything else is the raw cell text/int."""
    kind = col['kind']
    if kind == reports.STATUS:
        # REC-1: a report may put the status TEXT in the cell (the Recovery
        # report does - "Applied in the Aug 2026 payout", the D-35 flag);
        # the composite payout label is the fallback for the reports that
        # carry only the status code.
        text = cells.get(col['key']) if cells else None
        if text:
            return text
        status = row.get('status') if row else None
        return payouts.DISPLAY_LABELS.get(status, '') if status else ''
    value = cells.get(col['key'])
    if kind in (reports.MONEY, reports.PERCENT):
        return _num(value)
    if kind == reports.INT:
        return value if value is not None else None
    return value if value is not None else ''


def _apply_kind_format(cell, col):
    if col['kind'] == reports.MONEY:
        cell.number_format = _MONEY_FMT
        cell.alignment = _RIGHT
    elif col['kind'] == reports.PERCENT:
        cell.number_format = '0.00'
        cell.alignment = _RIGHT
    elif col['kind'] == reports.INT:
        cell.alignment = _RIGHT


def _size_columns(ws, columns):
    for c, col in enumerate(columns, start=1):
        width = min(46, max(12, len(str(col['label'])) + 4))
        if col['kind'] == reports.TEXT and col['key'] in (
                'reason', 'detail', 'partner', 'insurer', 'policy_no'):
            width = max(width, 22)
        ws.column_dimensions[get_column_letter(c)].width = width


# ---------------------------------------------------------------------------
# (2) Master Payout A1b workbook - the 36-column output contract (A..AJ)
# ---------------------------------------------------------------------------
# Column order follows the anchored letters verified first-hand in the s21
# finance reply / answer-log (Customer Name=C, Login Date=D, Vehicle Type=N,
# NCB=P, PT=Q, PPT=R, Lead Status=Y, Remark=AA); the remaining slots lay out the
# known Policy / CommissionRecord / Partner fields in a logical Master-Payout
# order. The client's live workbook (client_data/, read-only) stays the visual
# source of truth; a field with no typed home on our schema exports blank.
#
# Each column: (header, kind, resolver). kind drives formatting + the HOLD
# marker; resolver(ctx) returns the raw value. ctx = {index, record, policy,
# partner, item}.
#   kinds: 'text' | 'int' | 'money_src' | 'money_calc' | 'money_recon' | 'pct'
#   money_calc  -> a computed figure: HOLD marker when the record is held
#                  (net_payable is None), else the number.
#   money_recon -> an insurer-MIS figure: blank when not received, never assumed.
#   money_src   -> a source-reported figure: the number if supplied, else blank.

def _attr(name, default=''):
    def get(ctx):
        value = getattr(ctx['policy'], name, None)
        return default if value is None or value == '' else value
    return get


def _prod_attr(key):
    def get(ctx):
        return ctx['policy'].product_attributes.get(key, '') or ''
    return get


def _record(name):
    def get(ctx):
        return getattr(ctx['record'], name, None)
    return get


def _item(name):
    def get(ctx):
        item = ctx['item']
        return getattr(item, name, None) if item is not None else None
    return get


def _pct_text(value):
    # '20.0000' -> '20', '12.5000' -> '12.5': the displayed grid value (D-08),
    # no rounding of any kind - normalize() drops trailing zeros only.
    return format(Decimal(str(value)).normalize(), 'f')


def _master_grid_ref(ctx):
    """Column AJ - the grid that rated the record, AND the two facts a
    reader of 'Rate %' (X) beside it would otherwise miss: a figure a
    terminal RateRule set (no cell) and an audited maker-checker EDIT (the
    cell stands; the figure is not its value). The drawer, the sheet and the
    approval pane have said both since s102; this export said only the
    label, so an EDITed 4% read here as the grid's own 4% (s102 follow-on 3,
    2026-08-26). The SAME server verdicts (rate_rules.flag_for,
    approvals.money_edit_for) and the same words as ChainView's rate row; no
    column is added - the A1b contract stays 36 wide."""
    record = ctx['record']
    ref = payouts.rate_grid_ref(record)
    parts = [ref['label']] if ref else []
    rule = rate_rules.flag_for(record)
    if rule:
        parts.append('by rule %s' % rule['code'])
    edit = approvals.money_edit_for(record)
    if edit:
        was = edit['before'].get('rate_used')
        parts.append('EDITED at %s%s' % (
            edit['step'],
            (', was %s%%' % _pct_text(was)) if was is not None else ''))
    return ' - '.join(parts)


MASTER_PAYOUT_COLUMNS = [
    ('Sr. No.', 'int', lambda ctx: ctx['index']),                     # A
    ('Partner', 'text', lambda ctx: ctx['partner'].name),             # B
    ('Customer Name', 'text', _attr('customer_name')),                # C (anchor)
    ('Login Date', 'text', _attr('login_date')),                      # D (anchor)
    ('Policy No.', 'text', _attr('policy_no')),                       # E
    ('Insurer', 'text', _attr('insurer')),                            # F
    ('Product', 'text',
     lambda ctx: models.ProductLine(ctx['policy'].product).label),    # G
    ('Segment', 'text', _attr('segment')),                            # H
    ('Plan Name', 'text', _prod_attr('plan_name')),                   # I
    ('Plan Sub Type', 'text', _prod_attr('plan_sub_type')),           # J
    ('Net Premium', 'money_src', _attr('net_premium', None)),         # K
    ('OD Premium', 'money_src', _attr('od_amount', None)),            # L
    ('TP Premium', 'money_src', _attr('tp_amount', None)),            # M
    ('Vehicle Type', 'text', _attr('vehicle_type')),                  # N (anchor)
    ('Vehicle No.', 'text', _prod_attr('vehicle_no')),                # O
    ('NCB', 'text', _attr('ncb')),                                    # P (anchor)
    ('PT', 'int', _attr('pt', None)),                                 # Q (anchor)
    ('PPT', 'int', _attr('ppt', None)),                               # R (anchor)
    ('Sum Insured', 'money_src', _attr('sum_insured', None)),         # S
    ('Source GST', 'money_src', _attr('gst_amount', None)),           # T
    ('Partner Type', 'text',
     lambda ctx: models.PartnerType(ctx['partner'].partner_type).label),  # U
    ('GST Status', 'text',
     lambda ctx: 'GST' if ctx['partner'].gst_registered else 'Non-GST'),  # V
    ('TDS Basis', 'text',
     lambda ctx: models.TdsBasis(ctx['partner'].tds_basis).label),    # W
    ('Rate %', 'pct', _record('rate_used')),                          # X
    ('Lead Status', 'text', _attr('lead_status')),                    # Y (anchor)
    ('Gross Referral', 'money_calc', _record('gross_referral')),      # Z
    ('Remark', 'text', _attr('remark')),                              # AA (anchor)
    ('GST Amount', 'money_calc', _record('gst_amount')),              # AB
    ('Referral Fees', 'money_calc', _record('final_referral')),       # AC
    ('TDS %', 'pct', _record('tds_pct')),                             # AD
    ('TDS Amount', 'money_calc', _record('tds_amount')),              # AE
    ('Net Payable', 'money_calc', _record('net_payable')),            # AF
    ('Incoming Commission', 'money_recon', _item('incoming_commission')),  # AG
    ('Commission Margin', 'money_recon', _item('commission_margin')),  # AH
    ('Status', 'text',
     lambda ctx: payouts.DISPLAY_LABELS[payouts.display_status(ctx['record'])]),  # AI
    ('Rate Grid', 'text', _master_grid_ref),                          # AJ
]


def _held(record):
    """A record whose computed money is platform-held (NULL net payable): a
    calc HOLD (motor OD/TP unresolved, or no rate). Its computed-money columns
    export the HOLD marker, never a number."""
    return record.net_payable is None


def build_master_payout_xlsx(cycle):
    """The cycle's Master Payout sheet to the A1b 36-column contract. One row per
    record on payouts.scope_for_cycle (REJECTED already excluded); computed-money
    columns for a held record carry the HOLD marker."""
    if len(MASTER_PAYOUT_COLUMNS) != 36:      # A..AJ - the contract width
        raise AssertionError('Master Payout contract must be 36 columns (A..AJ);'
                             ' got %d.' % len(MASTER_PAYOUT_COLUMNS))
    wb = Workbook()
    ws = wb.active
    ws.title = 'Master Payout'

    ws.cell(row=1, column=1, value='Master Payout - %s' % cycle.strftime('%Y-%m')
            ).font = _TITLE_FONT
    ws.cell(row=2, column=1,
            value='A1b output contract (36 cols A..AJ)  |  Concord - '
                  'internal report. Held money = "HOLD".')
    header_row = 4

    for c, (header, _kind, _res) in enumerate(MASTER_PAYOUT_COLUMNS, start=1):
        cell = ws.cell(row=header_row, column=c, value=header)
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT

    records = list(payouts.scope_for_cycle(cycle))
    r = header_row + 1
    for i, record in enumerate(records, start=1):
        ctx = {
            'index': i,
            'record': record,
            'policy': record.policy,
            'partner': record.policy.partner,
            'item': payouts.latest_reconciliation(record),
        }
        held = _held(record)
        for c, (_header, kind, resolver) in enumerate(MASTER_PAYOUT_COLUMNS,
                                                       start=1):
            _write_master_cell(ws, r, c, kind, resolver(ctx), held)
        r += 1

    _size_master_columns(ws)
    ws.freeze_panes = ws.cell(row=header_row + 1, column=3)   # keep name columns
    return wb


def _write_master_cell(ws, r, c, kind, value, held):
    cell = ws.cell(row=r, column=c)
    if kind == 'money_calc':
        # Computed money: the HOLD marker for a held record, else the number.
        if held or value is None:
            cell.value = HOLD_MARKER if held else None
        else:
            cell.value = _num(value)
            cell.number_format = _MONEY_FMT
            cell.alignment = _RIGHT
    elif kind == 'money_recon':
        cell.value = _num(value)      # blank when not received (never assumed)
        if cell.value is not None:
            cell.number_format = _MONEY_FMT
            cell.alignment = _RIGHT
    elif kind == 'money_src':
        cell.value = _num(value)
        if cell.value is not None:
            cell.number_format = _MONEY_FMT
            cell.alignment = _RIGHT
    elif kind == 'pct':
        cell.value = None if value is None else round(float(Decimal(str(value))), 4)
        if cell.value is not None:
            cell.number_format = '0.00'
            cell.alignment = _RIGHT
    elif kind == 'int':
        cell.value = value if value not in (None, '') else None
        cell.alignment = _RIGHT
    else:
        cell.value = '' if value is None else str(value)


def _size_master_columns(ws):
    for c, (header, _kind, _res) in enumerate(MASTER_PAYOUT_COLUMNS, start=1):
        ws.column_dimensions[get_column_letter(c)].width = max(12, len(header) + 3)
