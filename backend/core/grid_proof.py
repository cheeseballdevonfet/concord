"""S-3 (pre-bless groundwork): the cell-by-cell red-green PROOF HARNESS.

This module is the INDEPENDENT money oracle for the bless sprint: it
derives the expected payout figures for a grid rate from the FINANCE-
WRITTEN formula alone, so comparing engine output against it is a real
proof, not engine-vs-engine. It therefore deliberately does NOT import
core.engine (a test enforces that); the arithmetic below restates, from
the written record, exactly:

  - the session-20 candidate chain (grid rate GST-INCLUSIVE on net
    premium -> ex-GST base divides by (1 + gst%); GST re-added only for
    GST-registered partners; TDS on the ex-GST gross);
  - rounding option (b) - finance 1.4, approved 2026-07-13: EVERY figure
    is quantized to paise HALF_UP, so each row a partner sees re-sums
    exactly.

RATE REPRESENTATION (OQ-15(d), still open in writing): the real books
store formula-derived EXACT FRACTIONS (e.g. 0.2914285714... -> 29.1429%)
while the PDFs display integer percents (29%). Which one is blessed is
finance's call - so it is a CONFIG SWITCH here (RATE_REPR_*), not
rework: the bless proof runs under the answered representation.

Computes NOTHING for production and writes NO rows; seam (a) untouched.
"""
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

PAISE = Decimal('0.01')
HUNDRED = Decimal(100)
ONE = Decimal(1)

# OQ-15(d) switch: how the source rate enters the money math.
RATE_REPR_EXACT = 'EXACT'          # the full-precision workbook fraction
RATE_REPR_DISPLAYED = 'DISPLAYED'  # the display-rounded integer percent
RATE_REPRESENTATIONS = (RATE_REPR_EXACT, RATE_REPR_DISPLAYED)

MONEY_FIELDS = ('gross_referral', 'gst_amount', 'final_referral',
                'tds_amount', 'net_payable')


def _q(value):
    """Quantize to paise HALF_UP - rounding option (b), applied to EVERY
    stored figure (finance 1.4 approved)."""
    return value.quantize(PAISE, rounding=ROUND_HALF_UP)


def _decimal(name, value):
    if isinstance(value, Decimal):
        return value
    if isinstance(value, int) and not isinstance(value, bool):
        return Decimal(value)
    if isinstance(value, str):
        try:
            return Decimal(value)
        except InvalidOperation:
            pass
    raise ValueError('%s must be a Decimal (got %r) - the oracle refuses '
                     'lossy float inputs' % (name, value))


def represent_rate(rate_pct, rate_repr):
    """The rate (PERCENT units) as it enters the money math under the
    chosen representation. DISPLAYED = integer percent HALF_UP - verified
    against the books' display convention (29.142857 -> 29; 14.571 -> 15;
    12.143 -> 12)."""
    rate_pct = _decimal('rate_pct', rate_pct)
    if rate_repr == RATE_REPR_EXACT:
        return rate_pct
    if rate_repr == RATE_REPR_DISPLAYED:
        return rate_pct.quantize(Decimal('1'), rounding=ROUND_HALF_UP)
    raise ValueError('unknown rate representation %r (legal: %s)'
                     % (rate_repr, list(RATE_REPRESENTATIONS)))


def expected_money_from_gross(gross_referral, gst_pct, tds_pct,
                              gst_registered):
    """Back-half oracle: GST / final / TDS / net from a given (already
    exact) gross referral. GST %% is required only when GST is actually
    re-added; TDS is ALWAYS taken on the ex-GST gross."""
    gross_referral = _decimal('gross_referral', gross_referral)
    tds_pct = _decimal('tds_pct', tds_pct)
    if tds_pct < 0:
        raise ValueError('negative tds_pct %s - refusing' % tds_pct)
    if gst_registered:
        gst_pct = _decimal('gst_pct', gst_pct)
        if gst_pct < 0:
            raise ValueError('negative gst_pct %s - refusing' % gst_pct)
        gst_amount = _q(gross_referral * (gst_pct / HUNDRED))
    else:
        gst_amount = Decimal('0.00')
    final_referral = gross_referral + gst_amount
    tds_amount = _q(gross_referral * (tds_pct / HUNDRED))
    net_payable = final_referral - tds_amount
    return {'gross_referral': gross_referral, 'gst_amount': gst_amount,
            'final_referral': final_referral, 'tds_amount': tds_amount,
            'net_payable': net_payable}


def expected_money(rate_pct, base_amount, gst_pct, tds_pct, gst_registered,
                   rate_repr=RATE_REPR_EXACT):
    """The full-chain oracle for ONE grid cell rate applied to ONE base
    amount (net premium, or the OD component once motor activates - the
    BASIS choice is upstream data, not money math).

    Chain (finance-written): base x rate% / (1 + gst%) -> gross (rounded
    to paise), then the back-half on that rounded gross. gst_pct is
    required for EVERY partner (the grid rate is GST-inclusive - G1)."""
    base_amount = _decimal('base_amount', base_amount)
    gst_pct = _decimal('gst_pct', gst_pct)
    rate = represent_rate(rate_pct, rate_repr)
    if rate < 0 or base_amount < 0 or gst_pct < 0:
        raise ValueError('negative rate/base/gst (%s/%s/%s) - the oracle '
                         'refuses to derive a payout from corrupt inputs'
                         % (rate, base_amount, gst_pct))
    gross = _q(base_amount * (rate / HUNDRED) / (ONE + gst_pct / HUNDRED))
    out = expected_money_from_gross(gross, gst_pct, tds_pct,
                                    gst_registered)
    out['rate_pct_used'] = rate
    out['rate_repr'] = rate_repr
    return out


def compare_money(expected, actual, tolerance=Decimal('0.00')):
    """The red-green comparator: -> list of (field, expected, actual)
    mismatches beyond `tolerance` (empty list = GREEN). `actual` may be
    any mapping carrying the MONEY_FIELDS (an engine CalcResult turned
    into a dict, a CommissionRecord snapshot, a sheet row). A missing
    actual field IS a mismatch - silence never passes a proof."""
    diffs = []
    for field in MONEY_FIELDS:
        want = expected.get(field)
        got = actual.get(field)
        if got is None:
            diffs.append((field, want, None))
            continue
        got = _decimal(field, got)
        if (want - got).copy_abs() > tolerance:
            diffs.append((field, want, got))
    return diffs


def cell_proof_rows(labelled_rates, base_amount, gst_pct, tds_pct,
                    gst_registered, rate_repr=RATE_REPR_EXACT):
    """Cell-by-cell expected rows for a parsed/persisted grid: takes
    [(label, rate_pct), ...] and returns {label: expected_money(...)}.
    The bless sprint feeds each cell's engine-computed figures to
    compare_money against these."""
    return {
        label: expected_money(rate_pct, base_amount, gst_pct, tds_pct,
                              gst_registered, rate_repr=rate_repr)
        for label, rate_pct in labelled_rates
    }
