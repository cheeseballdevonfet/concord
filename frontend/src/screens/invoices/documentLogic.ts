// ADVICE FOOT (finance decision, Pooja 2026-08-03): the outbound documents'
// rounding-adjustment line, derived ONCE for the advice summary and the MIS
// totals row. The server computes the signed paisa delta that makes the
// printed arithmetic foot (taxable/gross + GST - TDS + adjustment = net) and
// sends it as an exact-decimal string, or null when the arithmetic is already
// clean - the UI only decides presence and formatting, it NEVER computes the
// delta (money is server-authoritative throughout).

import { formatSignedMoney } from '../../lib/format';

/** The one label both documents (and both .xlsx exports) use. */
export const ADJUSTMENT_LABEL = 'Rounding adjustment';

/**
 * The formatted adjustment line text, or null when the line must be ABSENT
 * (clean arithmetic = no line, per the sprint decision). A negative delta
 * renders with a true minus sign; the value is displayed, never recomputed.
 */
export function adjustmentLineText(
  value: string | null | undefined,
): string | null {
  if (value === null || value === undefined || value === '') return null;
  return formatSignedMoney(value);
}
