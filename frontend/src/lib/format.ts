// Display formatters. The UI never computes money; it only formats
// already-computed, server-authoritative values. Non-ASCII glyphs are produced
// at runtime (Intl / \u escapes) so the source stays ASCII (preship gate).

const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep',
  'Oct', 'Nov', 'Dec'];

export const DASH = '\u2014';   // em dash: the "no value" marker
export const TIMES = '\u00d7';  // multiplication sign

const inr = new Intl.NumberFormat('en-IN', {
  style: 'currency', currency: 'INR', maximumFractionDigits: 2,
});

/** Format an INR amount (rupees) with Indian grouping + the rupee glyph. */
export function formatINR(amount: number): string {
  return inr.format(amount);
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
