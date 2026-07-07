// Display formatters. The UI never computes money; it only formats
// already-computed, server-authoritative values. Non-ASCII glyphs are produced
// at runtime (Intl / \u escapes) so the source stays ASCII (preship gate).

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep',
  'Oct', 'Nov', 'Dec'];

export const DASH = '\u2014';   // em dash: the "no value" marker
export const TIMES = '\u00d7';  // multiplication sign
export const MINUS = '\u2212';  // true minus sign (signed money, TDS)
const RUPEE = '\u20b9';         // rupee sign

const inr = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 2,
});
const inrWhole = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 0,
});

/** Format an INR amount (rupees) with Indian grouping + the rupee glyph. */
export function formatINR(amount: number): string {
  return inr.format(amount);
}

/**
 * Format a server money value (an exact-decimal STRING like "23802.04", paise
 * kept) as INR with Indian lakh/crore grouping + the rupee glyph. Null / empty
 * / unparseable returns a dash - the "no value" marker for a HELD or unresolved
 * figure. NEVER coerces a missing amount to a fabricated 0 (NO SILENT WRONG
 * PAYOUT: money is either the real computed figure or a dash + a reason).
 */
export function formatMoney(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return DASH;
  const n = typeof value === 'number' ? value : parseFloat(value);
  if (Number.isNaN(n)) return DASH;
  return inr.format(n);
}

/**
 * Abbreviated INR for KPI tiles + chart axes (Indian scale): >= 1 crore renders
 * "1.66 Cr", >= 1 lakh "25.67 L", below that full grouping ("8,420"), each with
 * the rupee glyph. A null / unparseable value is a dash - never a fabricated 0
 * (NO SILENT WRONG PAYOUT). Detail surfaces keep formatMoney (full paise); only
 * summary tiles abbreviate.
 */
export function formatCompactINR(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return DASH;
  const n = typeof value === 'number' ? value : parseFloat(value);
  if (Number.isNaN(n)) return DASH;
  const abs = Math.abs(n);
  const sign = n < 0 ? MINUS : '';
  if (abs >= 1e7) return sign + RUPEE + (abs / 1e7).toFixed(2) + ' Cr';
  if (abs >= 1e5) return sign + RUPEE + (abs / 1e5).toFixed(2) + ' L';
  return sign + inrWhole.format(abs);
}

/** A signed money value: negative renders with a true minus (e.g. TDS, a loss
 *  variance). Null returns a dash. */
export function formatSignedMoney(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return DASH;
  const n = typeof value === 'number' ? value : parseFloat(value);
  if (Number.isNaN(n)) return DASH;
  const body = inr.format(Math.abs(n));
  if (n < 0) return MINUS + body;   // true minus sign
  return body;
}

/**
 * Format a percentage stored in PERCENT units ("18.0000" or 18) as e.g. "18%"
 * or "17.5%" - up to one decimal, trailing-zero trimmed. Null/unparseable
 * returns a dash (never a fabricated value).
 */
export function formatPercent(value: string | number | null | undefined): string {
  if (value === null || value === undefined || value === '') return DASH;
  const n = typeof value === 'number' ? value : parseFloat(value);
  if (Number.isNaN(n)) return DASH;
  const rounded = Math.round(n * 10) / 10;
  const text = rounded % 1 === 0 ? rounded.toFixed(0) : rounded.toFixed(1);
  return text + '%';
}

/** Multiplier label from a percent value: 70 -> "x0.70" (renders a times sign). */
export function tierMultiplierLabel(pct: string | number | null): string {
  if (pct === null || pct === '') return DASH;
  const n = typeof pct === 'number' ? pct : parseFloat(pct);
  if (Number.isNaN(n)) return DASH;
  return TIMES + (n / 100).toFixed(2);
}

/** "2026-07-01" -> "01 Jul 2026". */
export function dateLabel(iso: string): string {
  const [y, m, d] = iso.split('-').map((p) => parseInt(p, 10));
  if (!y || !m || !d) return iso;
  const dd = d < 10 ? '0' + d : String(d);
  return `${dd} ${MONTHS[m - 1]} ${y}`;
}

/** "2026-07-01" -> "01 Jul" (compact day+month, no year). */
export function dayMonthLabel(iso: string): string {
  const [, m, d] = iso.split('-').map((p) => parseInt(p, 10));
  if (!m || !d) return iso;
  const dd = d < 10 ? '0' + d : String(d);
  return `${dd} ${MONTHS[m - 1]}`;
}

/** "2026-07-01" -> "Jul 2026" (period label in the top bar / cycle picker). */
export function monthLabel(iso: string): string {
  const [y, m] = iso.split('-').map((p) => parseInt(p, 10));
  if (!y || !m) return iso;
  return `${MONTHS[m - 1]} ${y}`;
}

/** ISO datetime -> "01 Jul 2026" (drops the time). */
export function dateTimeLabel(iso: string): string {
  return dateLabel(iso.slice(0, 10));
}

/** ISO datetime -> "07 Jul, 12:14" (compact date + 24h time; audit timeline). */
export function dateTimeShort(iso: string): string {
  const [datePart, timePart = ''] = iso.split('T');
  const [, m, d] = datePart.split('-').map((p) => parseInt(p, 10));
  if (!m || !d) return iso;
  const dd = d < 10 ? '0' + d : String(d);
  const hhmm = timePart.slice(0, 5);
  return hhmm ? `${dd} ${MONTHS[m - 1]}, ${hhmm}` : `${dd} ${MONTHS[m - 1]}`;
}
