"""U-10 Partner MIS & Invoice exports (spec UI_STRUCTURE screen 8) - openpyxl
.xlsx builders.

Two workbooks, each rendered straight from the invoices.py document payload:
  (1) build_partner_mis_xlsx(doc)     - the Partner Payout MIS (paid-out
      policies; a held policy exports the HOLD marker in its computed-money
      columns, never a number - NO SILENT WRONG PAYOUT). The TOTALS row carries
      the payload's Python-summed Decimals (foot-to-the-paise), never a
      spreadsheet re-sum.
  (2) build_payout_advice_xlsx(doc)   - the Partner Payout Advice (the
      instrument finance confirmed 2026-07-22). The net payable RECONCILES to
      the MIS net; a non-GST-registered partner shows 'GST not applicable' with
      no GST lines; the CGST+SGST vs IGST lines follow the payload's resolved
      place of supply, and an UNKNOWN place of supply exports the withheld
      marker + the reason rather than a guessed split.

K-2 (omnibus kickoff, user-confirmed): a user-initiated download of SYNTHETIC /
dev data is an INTERNAL artifact, not a seam-(b) send - nothing leaves the
platform for a partner. This module computes NO money and does NOT import
engine.py (seam (a) untouched); it only formats already-computed figures.
"""
from decimal import Decimal

from openpyxl import Workbook
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter

# A held policy's computed-money cells: the record carries NULL money + a HOLD
# status, so the cell states HOLD rather than a fabricated 0.
HOLD_MARKER = 'HOLD'

# A document field finance has not supplied yet (partner GSTIN / state, HSN-SAC,
# payment terms). Stated plainly rather than left blank or invented.
_NOT_ON_RECORD = 'Not on record'

# ADVICE FOOT (Pooja 2026-08-03): the explicit signed paisa line that makes
# the printed arithmetic foot. One label, both workbooks (and the on-screen
# DocumentModal mirrors the wording).
ADJUSTMENT_LABEL = 'Rounding adjustment'

# E7 (s66): the 50/50 renewal-hold labels - one wording, both workbooks (the
# on-screen DocumentModal mirrors it). The hold is printed LOUDLY: the gross
# before the hold, the withheld amount, and the per-policy list on the MIS.
HOLD_BLOCK_TITLE = '50/50 renewal hold - withheld from this cycle'
# GAP-S5a R2: the recoveries lines. Both documents print the deduction
# under the members' net and the amount payable after it; the MIS also
# lists the cancelled policies in their own block.
RECOVERY_LABEL = 'Less: recoveries - cancelled policies'
AMOUNT_PAYABLE_LABEL = 'Amount payable (after recoveries)'
RECOVERY_BLOCK_TITLE = 'RECOVERIES - cancelled policies deducted from this payout'
# ADJ-1 build note 4: the adjustment lines. On the MIS each RELEASED partner
# adjustment is a ROW of its own in doc['rows'] (the generic writer below
# prints it - the server's label where a policy number would be, its own
# gross / GST / TDS / net in the money columns) and the totals row foots it
# with the policy rows. On the advice the taxable value's composition prints
# above it - the policy rows' referral fees, then each line - and the GST,
# TDS and net payable are the whole document's. Both workbooks carry the
# block below with every line's reason. The on-screen DocumentModal mirrors
# REFERRAL_FEES_LABEL word for word.
REFERRAL_FEES_LABEL = 'Referral fees - policy rows'
ADJUSTMENT_BLOCK_TITLE = ('ADJUSTMENTS - amounts owed outside any policy row, '
                          'footed with the policy rows above')
HOLD_GROSS_LABEL = 'Gross referral (before renewal hold)'
# LATE-RELEASE-1: the policies paid on this document for an EARLIER cycle -
# released after that month's payout closed. One title, both workbooks; the
# MIS lists each one, the advice states the count and the amount. Their
# figures are INSIDE the totals above, never added again.
CARRIED_BLOCK_TITLE = ('CARRIED FROM AN EARLIER MONTH - paid here, inside '
                       'the totals above')

# PAY-3 / AUD-P3-003: the zero verdict. The audit stored a Rs 0.00 advice + MIS
# for a real partner with NO marker on either - a row that pays nothing looked
# exactly like a row that paid. One title, both workbooks.
ZERO_BLOCK_TITLE = 'POLICIES THAT PAY NOTHING THIS CYCLE'
ZERO_ROW_MARKER = 'NIL'

_HEADER_FILL = PatternFill('solid', fgColor='1F2A37')
_HEADER_FONT = Font(bold=True, color='FFFFFF')
_TITLE_FONT = Font(bold=True, size=14)
_LABEL_FONT = Font(bold=True)
_TOTAL_FONT = Font(bold=True)
_MUTED_FONT = Font(italic=True, size=9, color='6B7280')
_MONEY_FMT = '#,##0.00'
_RIGHT = Alignment(horizontal='right')
_CENTER = Alignment(horizontal='center')

_MONEY_KINDS = ('money', 'percent')


def _num(value):
    """A money / decimal string (or None) -> float for a numeric Excel cell, or
    None for a blank cell. 2dp currency round-trips exactly at the sheet's 2dp
    number format; the authoritative foot-to-the-paise total is the payload's
    Python sum, written verbatim in the totals row."""
    if value is None or value == '':
        return None
    return round(float(Decimal(str(value))), 2)


# ---------------------------------------------------------------------------
# (1) Partner Payout MIS workbook
# ---------------------------------------------------------------------------

def build_partner_mis_xlsx(doc):
    """A Workbook for a partner_mis_document payload."""
    wb = Workbook()
    ws = wb.active
    ws.title = 'Partner MIS'

    partner = doc['partner']
    ws.cell(row=1, column=1, value='%s - Partner Payout MIS' % doc['brand']['company']
            ).font = _TITLE_FONT
    # PAY-5 / AUD-P3-001: the sub-title used to end in an UNCONDITIONAL
    # 'synthetic/dev export (internal)' - printed verbatim on documents built
    # from the real client book. Provenance now comes from the DATA (the
    # cycle and the entity that raised it), which is true whatever the data is.
    ws.cell(row=2, column=1, value='Partner: %s  |  Cycle %s  |  Raised by %s'
            % (partner['name'], doc['cycle_label'], doc['brand']['company']))
    header_row = 4

    columns = doc['columns']
    for c, col in enumerate(columns, start=1):
        cell = ws.cell(row=header_row, column=c, value=col['label'])
        cell.fill = _HEADER_FILL
        cell.font = _HEADER_FONT
        if col['align'] == 'right':
            cell.alignment = _RIGHT
        elif col['align'] == 'center':
            cell.alignment = _CENTER

    r = header_row + 1
    for row in doc['rows']:
        paid = row.get('paid', True)
        for c, col in enumerate(columns, start=1):
            cell = ws.cell(row=r, column=c)
            value = row['cells'].get(col['key'])
            kind = col['kind']
            if kind in _MONEY_KINDS:
                # A held row's COMPUTED money cell = the HOLD marker, never a
                # 0. A policy FACT (premiums, sum assured - MIS-FORMAT-1)
                # prints on held rows too: the fact exists either way.
                if not paid and not col.get('policy_fact'):
                    cell.value = HOLD_MARKER
                else:
                    cell.value = _num(value)
                    if cell.value is not None:
                        cell.number_format = ('0.00' if kind == 'percent'
                                              else _MONEY_FMT)
                        cell.alignment = _RIGHT
            elif kind == 'int':
                cell.value = value if value not in (None, '') else None
                cell.alignment = _RIGHT
            else:
                _text(cell, '' if value is None else str(value))
                if col['align'] == 'center':
                    cell.alignment = _CENTER
        r += 1

    if doc.get('totals'):
        for c, col in enumerate(columns, start=1):
            cell = ws.cell(row=r, column=c)
            value = doc['totals'].get(col['key'])
            if col['kind'] in _MONEY_KINDS:
                cell.value = _num(value)
                if cell.value is not None:
                    cell.number_format = _MONEY_FMT
                    cell.alignment = _RIGHT
            else:
                cell.value = '' if value is None else str(value)
            cell.font = _TOTAL_FONT
        r += 1
        # ADVICE FOOT: the explicit signed paisa line under the totals row so
        # the row cross-foots (gross + GST - TDS + adjustment = net). Zero /
        # clean = line absent.
        if doc.get('rounding_adjustment') is not None:
            ws.cell(row=r, column=1,
                    value=ADJUSTMENT_LABEL).font = _LABEL_FONT
            net_col = next((i for i, col in enumerate(columns, start=1)
                            if col['key'] == 'net'), len(columns))
            cell = ws.cell(row=r, column=net_col,
                           value=_num(doc['rounding_adjustment']))
            cell.number_format = _MONEY_FMT
            cell.alignment = _RIGHT
            r += 1
        # GAP-S5a R2: the recoveries deduction + the amount payable, in the
        # net column under the totals row. Absent when nothing nets - the
        # totals row IS the amount payable then.
        if doc.get('recoveries'):
            rec = doc['recoveries']
            net_col = next((i for i, col in enumerate(columns, start=1)
                            if col['key'] == 'net'), len(columns))
            ws.cell(row=r, column=1,
                    value='%s (%d)' % (RECOVERY_LABEL, rec['count'])
                    ).font = _LABEL_FONT
            cell = ws.cell(row=r, column=net_col, value=_num(rec['total']))
            cell.number_format = _MONEY_FMT
            cell.alignment = _RIGHT
            r += 1
            ws.cell(row=r, column=1, value=AMOUNT_PAYABLE_LABEL).font = _TOTAL_FONT
            cell = ws.cell(row=r, column=net_col,
                           value=_num(rec['amount_payable']))
            cell.number_format = _MONEY_FMT
            cell.alignment = _RIGHT
            cell.font = _TOTAL_FONT
            r += 1

    # MOTOR-MIS-1: the provenance footnote sits DIRECTLY under the table
    # (before the general note and every footer block), as the signed-off
    # mockup places it. Absent when the payload carries none.
    if doc.get('footnote'):
        ws.cell(row=r, column=1, value=doc['footnote']).font = _MUTED_FONT
        r += 1
    note = ws.cell(row=r + 1, column=1, value=doc['note'])
    note.font = _MUTED_FONT
    r += 2

    # E7: the 50/50 renewal-hold block - the withheld money is stated per
    # policy (the row cells above carry the PAID-half figures; the held
    # gross is never folded into a money column).
    if doc.get('renewal_hold'):
        rh = doc['renewal_hold']
        r += 1
        ws.cell(row=r, column=1, value=HOLD_BLOCK_TITLE).font = _LABEL_FONT
        r += 1
        for row in doc['rows']:
            hold = row.get('hold')
            if not hold:
                continue
            ws.cell(row=r, column=1,
                    value='%s - held %s (%s%% of gross)'
                    % (row['cells']['policy_no'], hold['held_amount'],
                       hold['hold_pct']))
            r += 1
        ws.cell(row=r, column=1,
                value='Total withheld: %s of %s gross'
                % (rh['held_total'], rh['full_gross'])).font = _LABEL_FONT
        r += 1
        ws.cell(row=r, column=1, value=rh['note']).font = _MUTED_FONT

    # LATE-RELEASE-1: the carried block - each policy paid here for an
    # earlier cycle, with the month it belongs to and what it adds.
    carried = doc.get('carried_in')
    if carried and carried.get('count'):
        r += 1
        ws.cell(row=r, column=1, value=CARRIED_BLOCK_TITLE).font = _LABEL_FONT
        r += 1
        for line in carried.get('rows') or []:
            ws.cell(row=r, column=1,
                    value='%s - %s - net %s'
                    % (line['policy_no'], line['label'], line['net']))
            r += 1
        ws.cell(row=r, column=1, value=carried['note']).font = _MUTED_FONT
        r += 1

    # GAP-S5a R2: the recoveries block - each cancelled policy whose paid
    # referral fee is deducted from this payout, with the figures paid.
    if doc.get('recoveries'):
        rec = doc['recoveries']
        r += 1
        ws.cell(row=r, column=1, value=RECOVERY_BLOCK_TITLE).font = _LABEL_FONT
        r += 1
        for line in rec['rows']:
            ws.cell(row=r, column=1,
                    value='%s - cancelled %s - net paid %s (gross %s, GST %s, '
                          'TDS %s)'
                    % (line['policy_no'], line['cancelled_on'], line['net'],
                       line['gross'], line['gst'], line['tds']))
            r += 1
        ws.cell(row=r, column=1,
                value='Total recovered %s; net payable %s; amount payable %s'
                % (rec['total'], rec['net_payable'], rec['amount_payable'])
                ).font = _TOTAL_FONT
        r += 1
        ws.cell(row=r, column=1, value=rec['note']).font = _MUTED_FONT
        r += 1

    # ADJ-1 build note 4: the adjustments block - each released line with
    # its reason and its own figures (the rows above carry them and the
    # totals row foots them).
    if doc.get('adjustments'):
        adj = doc['adjustments']
        r += 1
        ws.cell(row=r, column=1, value=ADJUSTMENT_BLOCK_TITLE).font = _LABEL_FONT
        r += 1
        for line in adj['rows']:
            ws.cell(row=r, column=1,
                    value='%s - %s - gross %s, GST %s, TDS %s, net %s'
                    % (line['label'], line['reason'], line['gross'],
                       line['gst'], line['tds'], line['net']))
            r += 1
        ws.cell(row=r, column=1,
                value='Adjustment lines: gross %s, GST %s, TDS %s, net %s - '
                      'inside the totals row above'
                % (adj['gross_total'], adj['gst_total'], adj['tds_total'],
                   adj['total'])).font = _TOTAL_FONT
        r += 1
        ws.cell(row=r, column=1, value=adj['note']).font = _MUTED_FONT
        r += 1

    # PAY-3: the zero block - which policies paid nothing, and whether each
    # is a nil BY RULE or one still being confirmed with finance.
    if doc.get('zero_payout'):
        z = doc['zero_payout']
        r += 2
        ws.cell(row=r, column=1, value=ZERO_BLOCK_TITLE).font = _LABEL_FONT
        r += 1
        for row in doc['rows']:
            zero = row.get('zero')
            if not zero:
                continue
            ws.cell(row=r, column=1,
                    value='%s - %s: %s' % (row['cells']['policy_no'],
                                           zero['label'], zero['note']))
            r += 1
        ws.cell(row=r, column=1, value=z['note']).font = _MUTED_FONT
        r += 1

    # s71: the UNAPPROVED-MEMBERS marker. The figures on this sheet are
    # correct as calculated; what is missing is a human signature. Printed on
    # the artifact itself so the gap travels with the document, and absent
    # entirely once every payable member is signed.
    if doc.get('unapproved'):
        un = doc['unapproved']
        r += 2
        ws.cell(row=r, column=1,
                value='NOT YET APPROVED - %d of %d paid policies'
                % (un['count'], un['total'])).font = _LABEL_FONT
        r += 1
        ws.cell(row=r, column=1,
                value=', '.join(un['policy_nos'])).font = _MUTED_FONT
        r += 1
        ws.cell(row=r, column=1, value=un['note']).font = _MUTED_FONT

    for c, col in enumerate(columns, start=1):
        width = min(42, max(12, len(str(col['label'])) + 4))
        if col['key'] in ('customer', 'company', 'partner_name', 'plan_name'):
            width = max(width, 26)
        ws.column_dimensions[get_column_letter(c)].width = width
    ws.freeze_panes = ws.cell(row=header_row + 1, column=1)
    return wb


# ---------------------------------------------------------------------------
# (2) Partner Payout Advice workbook
# ---------------------------------------------------------------------------

# What the GST rows say when the place of supply is not on record. The AMOUNT is
# still exported (it is certain); only the CGST/SGST-vs-IGST attribution is
# withheld - mirrors the on-screen document.
SPLIT_WITHHELD_MARKER = 'WITHHELD - place of supply not on record'


def _rate_suffix(pct):
    """' @18.00%' for a resolved rate, '' when the payload withheld it.

    s98: these labels used to carry the rate as a LITERAL ('GST total @18%',
    'CGST @9.00%'), so a versioned GST change would have printed the old rate
    beside the new amount. The rate now arrives already resolved on the
    payload (invoices._gst_rate) and is simply OMITTED when it could not be
    resolved for every row - never defaulted back to 18.
    """
    return (' @%s%%' % pct) if pct else ''


def _text(cell, value):
    """Write FREE TEXT so a spreadsheet can never read it as a formula: openpyxl
    types any string starting with '=' as a formula, and entity names, payment
    terms and partner names are text that reaches a partner's desk (refuter
    s107 follow-on 20). Forcing the string type is the export-side belt; the
    config write refuses leading formula characters at entry too."""
    cell.value = value
    if isinstance(value, str) and value.startswith('='):
        cell.data_type = 's'
    return cell


def _kv(ws, row, label, value, money=False):
    ws.cell(row=row, column=1, value=label).font = _LABEL_FONT
    cell = _text(ws.cell(row=row, column=2), value)
    if money and value is not None:
        cell.number_format = _MONEY_FMT
        cell.alignment = _RIGHT
    return row + 1


def build_payout_advice_xlsx(doc):
    """A Workbook for a partner_payout_advice payload. Renders the taxable
    value, the GST lines resolved by place of supply (CGST + SGST intra-state,
    IGST inter-state, the WITHHELD marker when the place of supply is not on
    record, or 'GST not applicable'), the HSN/SAC + payment terms (or 'not on
    record'), the TDS u/s 194H line, and the net payable that reconciles to the
    MIS net."""
    wb = Workbook()
    ws = wb.active
    ws.title = 'Payout Advice'

    ws.cell(row=1, column=1, value='%s - %s' % (doc['brand']['company'], doc['title'])
            ).font = _TITLE_FONT
    # PAY-5 / AUD-P3-001: see build_partner_mis_xlsx - no unconditional
    # 'synthetic/dev' literal on a partner-facing artifact.
    ws.cell(row=2, column=1, value='Referral payout advice  |  Raised by %s'
            % doc['brand']['company']).font = _MUTED_FONT

    supply = doc['place_of_supply']
    r = 4
    r = _kv(ws, r, 'Advice no.', doc['advice_no'])
    # INVOICE-DATE-1: when this advice was made (the frozen copy's store
    # moment once generated), beside the cycle it pays.
    r = _kv(ws, r, 'Advice date', doc['advice_date_label'])
    r = _kv(ws, r, 'Cycle', doc['cycle_label'])
    r = _kv(ws, r, 'Partner', doc['supplier']['name'])
    # PARTNER-DOC-FMT-1 (finance 2026-10-08): the partner's and the paying
    # entity's registered address, GSTIN and PAN on the advice. .get() so a
    # payload frozen before the fields existed still renders.
    r = _kv(ws, r, 'Partner address',
            doc['supplier'].get('address') or _NOT_ON_RECORD)
    r = _kv(ws, r, 'Partner GSTIN', doc['supplier']['gstin'] or _NOT_ON_RECORD)
    r = _kv(ws, r, 'Partner PAN', doc['supplier'].get('pan') or _NOT_ON_RECORD)
    r = _kv(ws, r, 'Partner state', supply['partner_state'] or _NOT_ON_RECORD)
    r = _kv(ws, r, 'Raised by', doc['recipient']['name'])
    r = _kv(ws, r, 'Our address',
            doc['recipient'].get('address') or _NOT_ON_RECORD)
    r = _kv(ws, r, 'Our GSTIN', doc['recipient'].get('gstin') or _NOT_ON_RECORD)
    r = _kv(ws, r, 'Our PAN', doc['recipient'].get('pan') or _NOT_ON_RECORD)
    r = _kv(ws, r, 'Place of supply', supply['home_state'] or _NOT_ON_RECORD)
    r = _kv(ws, r, 'HSN / SAC', doc['hsn_sac'] or _NOT_ON_RECORD)
    r = _kv(ws, r, 'Payment terms', doc['payment_terms'] or _NOT_ON_RECORD)
    r += 1

    # E7: when the 50/50 renewal hold fired, the provenance prints ABOVE the
    # taxable value: gross before hold - withheld = the taxable value the
    # GST/TDS below are computed on (Q3: statutory on the paid half).
    if doc.get('renewal_hold'):
        rh = doc['renewal_hold']
        r = _kv(ws, r, HOLD_GROSS_LABEL, _num(rh['full_gross']), money=True)
        r = _kv(ws, r, 'Less: withheld - renewal hold (%s%% of gross)'
                % rh['pct'], _num(rh['held_total']), money=True)

    # ADJ-1 build note 4: when adjustment lines are on the advice the
    # taxable value prints its composition first - the policy rows'
    # referral fees, then each line as ITS OWN line (the server's label).
    if doc.get('adjustments'):
        r = _kv(ws, r, REFERRAL_FEES_LABEL, _num(doc['referral_fees']),
                money=True)
        for line in doc['adjustments']['rows']:
            r = _kv(ws, r, line['label'], _num(line['gross']), money=True)
    r = _kv(ws, r, 'Taxable value (referral fees)', _num(doc['taxable_value']),
            money=True)

    gst = doc['gst']
    if gst['applicable'] and gst['split_withheld']:
        # The amount is certain; only its CGST/SGST-vs-IGST attribution is not.
        # The rate is the FULL one either way - that is the whole point of the
        # "unaffected either way" sentence this row sits above.
        r = _kv(ws, r, 'GST total%s' % _rate_suffix(gst['igst_pct']),
                _num(gst['total']), money=True)
        r = _kv(ws, r, 'GST split', SPLIT_WITHHELD_MARKER)
    elif gst['applicable'] and gst['intra_state']:
        r = _kv(ws, r, 'CGST%s' % _rate_suffix(gst['cgst_pct']),
                _num(gst['cgst']), money=True)
        r = _kv(ws, r, 'SGST%s' % _rate_suffix(gst['sgst_pct']),
                _num(gst['sgst']), money=True)
        r = _kv(ws, r, 'GST total', _num(gst['total']), money=True)
    elif gst['applicable']:
        r = _kv(ws, r, 'IGST%s' % _rate_suffix(gst['igst_pct']),
                _num(gst['igst']), money=True)
        r = _kv(ws, r, 'GST total', _num(gst['total']), money=True)
    else:
        r = _kv(ws, r, 'GST', 'Not applicable (partner not GST-registered)')

    tds = doc['tds']
    tds_label = 'TDS u/s %s%s' % (
        tds['section'],
        (' @%s%%' % tds['pct']) if tds['pct'] else '')
    r = _kv(ws, r, tds_label, _num(tds['amount']), money=True)
    # ADVICE FOOT: the explicit signed paisa line so the vertical arithmetic
    # foots (taxable + GST - TDS + adjustment = net). Clean = line absent.
    if doc.get('rounding_adjustment') is not None:
        r = _kv(ws, r, ADJUSTMENT_LABEL, _num(doc['rounding_adjustment']),
                money=True)
    r += 1
    r = _kv(ws, r, 'Net payable', _num(doc['net_payable']), money=True)
    ws.cell(row=r - 1, column=1).font = _TOTAL_FONT
    # GAP-S5a R2: the recoveries deduction and the amount payable. Absent
    # when nothing nets - the net payable IS the amount payable then.
    if doc.get('recoveries'):
        rec = doc['recoveries']
        r = _kv(ws, r, '%s (%d)' % (RECOVERY_LABEL, rec['count']),
                _num(rec['total']), money=True)
        r = _kv(ws, r, AMOUNT_PAYABLE_LABEL, _num(doc['amount_payable']),
                money=True)
        ws.cell(row=r - 1, column=1).font = _TOTAL_FONT
        ws.cell(row=r - 1, column=2).font = _TOTAL_FONT

    r += 1
    ws.cell(row=r, column=1,
            value='Reconciles to the Partner Payout MIS net: %s'
            % doc['reconciles_to_mis']).font = _MUTED_FONT
    r += 1
    ws.cell(row=r, column=1, value=supply['note']).font = _MUTED_FONT
    r += 1
    ws.cell(row=r, column=1, value=doc['legal_note']).font = _MUTED_FONT
    if doc.get('renewal_hold'):
        r += 1
        ws.cell(row=r, column=1,
                value=doc['renewal_hold']['note']).font = _MUTED_FONT
    # LATE-RELEASE-1: of the policies advised, the ones carried from an
    # earlier month - the count, the amount, and the sentence that says so.
    carried = doc.get('carried_in')
    if carried and carried.get('count'):
        r += 1
        ws.cell(row=r, column=1,
                value='%s: %d, net %s' % (CARRIED_BLOCK_TITLE,
                                          carried['count'], carried['net'])
                ).font = _LABEL_FONT
        r += 1
        ws.cell(row=r, column=1, value=carried['note']).font = _MUTED_FONT
    if doc.get('recoveries'):
        rec = doc['recoveries']
        r += 1
        ws.cell(row=r, column=1,
                value='Recovered: %s' % ', '.join(
                    '%s (%s)' % (x['policy_no'], x['net'])
                    for x in rec['rows'])).font = _MUTED_FONT
        r += 1
        ws.cell(row=r, column=1, value=rec['note']).font = _MUTED_FONT
    # ADJ-1 build note 4: the adjustments block on the advice too - every
    # line with its reason and its own GST / TDS.
    if doc.get('adjustments'):
        adj = doc['adjustments']
        r += 1
        ws.cell(row=r, column=1, value=ADJUSTMENT_BLOCK_TITLE).font = _LABEL_FONT
        r += 1
        for line in adj['rows']:
            ws.cell(row=r, column=1,
                    value='%s - %s - gross %s, GST %s, TDS %s, net %s'
                    % (line['label'], line['reason'], line['gross'],
                       line['gst'], line['tds'], line['net']))
            r += 1
        ws.cell(row=r, column=1, value=adj['note']).font = _MUTED_FONT

    # PAY-3: the zero verdict, on the advice as well as the MIS. A Rs 0.00
    # advice that does not SAY it is zero is the finding (AUD-P3-003).
    if doc.get('zero_payout'):
        z = doc['zero_payout']
        r += 2
        ws.cell(row=r, column=1, value=ZERO_BLOCK_TITLE).font = _LABEL_FONT
        r += 1
        ws.cell(row=r, column=1, value=z['note']).font = _MUTED_FONT

    # s71: the UNAPPROVED-MEMBERS marker (same words as the MIS's).
    if doc.get('unapproved'):
        un = doc['unapproved']
        r += 2
        ws.cell(row=r, column=1,
                value='NOT YET APPROVED - %d of %d advised policies'
                % (un['count'], un['total'])).font = _LABEL_FONT
        r += 1
        ws.cell(row=r, column=1,
                value=', '.join(un['policy_nos'])).font = _MUTED_FONT
        r += 1
        ws.cell(row=r, column=1, value=un['note']).font = _MUTED_FONT

    ws.column_dimensions['A'].width = 34
    ws.column_dimensions['B'].width = 26
    return wb
