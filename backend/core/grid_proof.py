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
  - rounding option (a) round-at-END - finance D-1, 2026-07-24
    (correspondence/2026-07-24-rounding-decision-RECEIVED.md, "Concord Logic
    Validation and Spec - Domain Review" Section 15(B); this SUPERSEDES the
    2026-07-13 option (b) approval): ALL intermediate values carry FULL
    precision, and each STORED figure is quantized to paise HALF_UP
    INDEPENDENTLY from its own full-precision value (GST/TDS on the unrounded
    gross; final/net from the full-precision sums). A stored figure may
    differ by up to one paise from a re-sum of the parts - per-figure
    accuracy over exact re-sum.

RATE REPRESENTATION (OQ-15(d), CLOSED IN WRITING - domain review
2026-07-15 + Pooja 2026-07-28 "% which appears. e.g 29% not 29.4%" +
Deepak 2026-07-29; see correspondence/BLESS-signoff-ANSWER-LOG.md): the
blessed representation is DISPLAYED - the rate as the workbook cell
RENDERS it. Executor finding (2026-08-03, first-hand probe of the July
books + the printed PDF cards): the books format rate cells at 0, 1 or
2 decimals ('0%' / '0.0%' / '0.00%') and the PDF cards print exactly
those renderings (29 / 11.5 / 21.5 / 0.75 / 1.50) - so DISPLAYED means
HALF_UP at the CELL'S OWN display precision (`display_decimals`), not a
blanket integer. EXACT (the full-precision fraction) is retained for
comparison; the bless proof runs under DISPLAYED.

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
    """Quantize to paise HALF_UP - rounding option (a) round-at-END (finance
    D-1, 2026-07-24), applied to each STORED figure from its own full-precision
    value (intermediates are never rounded)."""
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


def represent_rate(rate_pct, rate_repr, display_decimals=0):
    """The rate (PERCENT units) as it enters the money math under the
    chosen representation. DISPLAYED = the cell's OWN rendering: HALF_UP
    at `display_decimals` (the decimals of the cell's percent number
    format - 0 for '0%', 1 for '0.0%', 2 for '0.00%'). Verified against
    the books' formats + the printed PDF cards (29.142857@0dp -> 29;
    14.571@0dp -> 15; 11.4999...@1dp -> 11.5; 0.75@2dp -> 0.75). The
    display precision is bounded by the 4dp rate column - beyond it the
    displayed value could not be stored losslessly, so it is refused."""
    rate_pct = _decimal('rate_pct', rate_pct)
    if rate_repr == RATE_REPR_EXACT:
        return rate_pct
    if rate_repr == RATE_REPR_DISPLAYED:
        decimals = int(display_decimals)
        if decimals < 0 or decimals > 4:
            raise ValueError(
                'display_decimals %r outside the storable 0..4 range '
                '(the D2 rate column is 4dp) - refusing to derive a '
                'displayed rate' % (display_decimals,))
        quantum = Decimal(1).scaleb(-decimals)
        return rate_pct.quantize(quantum, rounding=ROUND_HALF_UP)
    raise ValueError('unknown rate representation %r (legal: %s)'
                     % (rate_repr, list(RATE_REPRESENTATIONS)))


def expected_money_from_gross(gross_referral, gst_pct, tds_pct,
                              gst_registered):
    """Back-half oracle: GST / final / TDS / net from a given FULL-PRECISION
    gross referral. Round-at-END (finance D-1, option (a)): intermediates
    carry full precision, and every STORED figure is quantized to paise
    HALF_UP INDEPENDENTLY (GST/TDS on the unrounded gross; final/net from the
    full-precision sums, NOT from already-rounded parts - so a stored figure
    may differ from a re-sum of the parts by up to one paise). GST %% is
    required only when GST is actually re-added; TDS is ALWAYS taken on the
    ex-GST gross."""
    gross_referral = _decimal('gross_referral', gross_referral)
    tds_pct = _decimal('tds_pct', tds_pct)
    if tds_pct < 0:
        raise ValueError('negative tds_pct %s - refusing' % tds_pct)
    if gst_registered:
        gst_pct = _decimal('gst_pct', gst_pct)
        if gst_pct < 0:
            raise ValueError('negative gst_pct %s - refusing' % gst_pct)
        gst_full = gross_referral * (gst_pct / HUNDRED)
        gst_amount = _q(gst_full)
    else:
        gst_full = Decimal('0')
        gst_amount = Decimal('0.00')
    tds_full = gross_referral * (tds_pct / HUNDRED)
    final_full = gross_referral + gst_full
    net_full = final_full - tds_full
    return {'gross_referral': _q(gross_referral), 'gst_amount': gst_amount,
            'final_referral': _q(final_full), 'tds_amount': _q(tds_full),
            'net_payable': _q(net_full)}


def expected_money(rate_pct, base_amount, gst_pct, tds_pct, gst_registered,
                   rate_repr=RATE_REPR_EXACT, display_decimals=0):
    """The full-chain oracle for ONE grid cell rate applied to ONE base
    amount (net premium, or the OD component once motor activates - the
    BASIS choice is upstream data, not money math).

    Chain (finance-written): base x rate% / (1 + gst%) -> gross carried at
    FULL precision into the back-half; each stored figure is quantized to
    paise HALF_UP from its OWN full-precision value (round-at-END, D-1
    option (a)). gst_pct is required for EVERY partner (the grid rate is
    GST-inclusive - G1). Under DISPLAYED, `display_decimals` is the source
    cell's own percent-format precision (see represent_rate)."""
    base_amount = _decimal('base_amount', base_amount)
    gst_pct = _decimal('gst_pct', gst_pct)
    rate = represent_rate(rate_pct, rate_repr,
                          display_decimals=display_decimals)
    if rate < 0 or base_amount < 0 or gst_pct < 0:
        raise ValueError('negative rate/base/gst (%s/%s/%s) - the oracle '
                         'refuses to derive a payout from corrupt inputs'
                         % (rate, base_amount, gst_pct))
    gross_full = base_amount * (rate / HUNDRED) / (ONE + gst_pct / HUNDRED)
    out = expected_money_from_gross(gross_full, gst_pct, tds_pct,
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
