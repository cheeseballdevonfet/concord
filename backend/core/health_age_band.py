"""D-86: the health PSU row's AGE-AND-SUM-ASSURED band, derived from a policy.

THE ROW. The health book prices SBI, New India, United and National on one
row (B29) that is not split by sum assured alone, as every other row is, but
by three joint headings, read first-hand and anchor-checked at every load
(grid_parse_specs._health_block):

    C29  'AGE: LESS THAN 45 & SUM ASSURED: INR. 10 LAKHS & ABOVE'
    C32  'AGE: BETWEEN 45-59 & SUM ASSURED: INR. 10 LAKHS & ABOVE'
    G29  'AGE: ABOVE 60 AND/OR SUM ASSURED: BELOW INR. 10 LAKHS'

WHY IT HELD UNTIL NOW. No closure file carried the customer's age, so the
band had no source and every policy on the row held (design review
2026-07-15: "age is not a captured input"). Finance said on 2026-08-12 that
"Going forward we will have age column added in the file", and the August
file (2026-10-08) is the first to carry it: an 'AGE' column.

WHAT THIS MODULE IS. The ONE reading of that band, the motor_vehicle_rows
shape: declared data, no arithmetic, no rate. The resolver asks it for the
token; it never touches a cell or a premium.

THE READING, straight off the three headings:
  * sum assured below 10 lakh          -> the G29 band, WHATEVER the age
    ('AND/OR' - the sum assured alone decides it, so no age is needed);
  * 10 lakh and above, age under 45    -> the C29 band;
  * 10 lakh and above, age 45 to 59    -> the C32 band;
  * 10 lakh and above, age above 60    -> the G29 band;
  * 10 lakh and above, age exactly 60  -> NO band: the headings stop at 59
    and start again above 60. It HOLDS and says so - never binned to a
    neighbour (the Life PPT gap rule).
Exactly 10 lakh is '& ABOVE', the side every other health row takes (domain
review C1).

THE AGE CELL. A whole number of years is read as a number. Finance's own
August cells are not numbers but the band itself, written '<= 45' on three
National renewals whose rows she was asked the age for - her statement of
which heading the customer is under. That ONE spelling is declared below,
because it is the one a real file carries; any other text HOLDS, quoting the
cell, until it is declared here. (She writes '<= 45' where the heading says
'LESS THAN 45'. It names the lowest of the three bands either way - the
other two would be written 45-59 and above 60 - and it is recorded as her
words in DECISIONS D-86, not corrected silently.)
"""
from decimal import Decimal, InvalidOperation

from core import normalize

AGE_ATTR = 'age'

BAND_LT45 = 'AGE_LT45_SA_GTE_10L'
BAND_45_59 = 'AGE_45_59_SA_GTE_10L'
BAND_GT60_OR_SA_LT_10L = 'AGE_GT60_OR_SA_LT_10L'

TEN_LAKH = Decimal('1000000')

# Age-cell TEXT that names a band, exactly as a real closure file carried it
# (normalize.normalize_name'd: casefolded, whitespace collapsed). Add a
# spelling only when a file carries it.
DECLARED_AGE_LABELS = {
    '<= 45': BAND_LT45,
    '<=45': BAND_LT45,
}


def _age_band(cell):
    """(band, reason) for the AGE cell alone, at 10 lakh and above."""
    text = '' if cell is None else str(cell).strip()
    if not text:
        return None, ('the AGE column is blank - at a sum assured of 10 lakh '
                      'and above the PSU row is picked by the customer\'s '
                      'age (under 45, 45 to 59, above 60)')
    label = DECLARED_AGE_LABELS.get(normalize.normalize_name(text))
    if label is not None:
        return label, ''
    try:
        years = Decimal(text)
    except (InvalidOperation, ValueError):
        return None, ('AGE %r is neither a number of years nor a declared '
                      'band spelling (%s) - never guessed into a band'
                      % (text, ', '.join(sorted(DECLARED_AGE_LABELS))))
    if years != years.to_integral_value() or years <= 0:
        return None, 'AGE %r is not a whole number of years' % text
    if years < 45:
        return BAND_LT45, ''
    if years <= 59:
        return BAND_45_59, ''
    if years > 60:
        return BAND_GT60_OR_SA_LT_10L, ''
    return None, ('AGE 60 falls in NO band: the book\'s headings read '
                  '"BETWEEN 45-59" and "ABOVE 60" - a gap is an explicit '
                  'unknown, never binned to a neighbour')


def derive(policy):
    """(present, band, reason). present=False carries the WHY; the caller
    blocks the cells that key on the band and the policy HOLDs."""
    sum_insured = policy.sum_insured
    if sum_insured is None:
        return False, None, ('sum assured is absent - the PSU row is picked '
                             'by age and sum assured together')
    if Decimal(str(sum_insured)) < TEN_LAKH:
        return True, BAND_GT60_OR_SA_LT_10L, ''
    cell = (policy.product_attributes or {}).get(AGE_ATTR)
    band, reason = _age_band(cell)
    if band is None:
        return False, None, reason
    return True, band, ''
