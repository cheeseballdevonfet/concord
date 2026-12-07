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

// Every time a screen shows is India time, the installation's zone
// (settings.TIME_ZONE). Servers send UTC ("Z", "+00:00") from some
// endpoints and India time ("+05:30") from others; reading the clock digits
// as written showed an upload at 13:47 IST as 08:17 (UPLOAD-TIME-UTC-1).
const INDIA_TZ = 'Asia/Kolkata';
const indiaClock = new Intl.DateTimeFormat('en-GB', {
  timeZone: INDIA_TZ, year: 'numeric', month: '2-digit', day: '2-digit',
  hour: '2-digit', minute: '2-digit', hourCycle: 'h23',
});
const ISO_STAMP =
  /^(\d{4})-(\d{2})-(\d{2})(?:T(\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(Z|[+-]\d{2}:?\d{2})?)?$/;

/**
 * A server timestamp as India wall-clock "YYYY-MM-DDTHH:MM" ("YYYY-MM-DD"
 * for a bare date). A stamp WITH an offset is an instant and is converted;
 * one without an offset is already wall-clock and is kept as written.
 * Text that is not an ISO stamp comes back unchanged.
 */
export function indiaTime(iso: string): string {
  const m = ISO_STAMP.exec(iso);
  if (!m) return iso;
  const [, y, mo, d, hh, mi, off] = m;
  if (hh === undefined) return `${y}-${mo}-${d}`;
  if (off === undefined) return `${y}-${mo}-${d}T${hh}:${mi}`;
  const offMin = off === 'Z' ? 0
    : (off[0] === '-' ? -1 : 1)
      * (parseInt(off.slice(1, 3), 10) * 60 + parseInt(off.slice(-2), 10));
  const instant = Date.UTC(+y, +mo - 1, +d, +hh, +mi) - offMin * 60000;
  const p: Record<string, string> = {};
  for (const part of indiaClock.formatToParts(new Date(instant))) p[part.type] = part.value;
  return `${p.year}-${p.month}-${p.day}T${p.hour}:${p.minute}`;
}

/** The India date of a server timestamp, "YYYY-MM-DD". */
export function indiaDate(iso: string): string {
  return indiaTime(iso).slice(0, 10);
}

/** ISO datetime -> "01 Jul 2026" (drops the time; India date). */
export function dateTimeLabel(iso: string): string {
  return dateLabel(indiaDate(iso));
}

/** ISO datetime -> "01 Jul 2026, 12:14" (full date + 24h India time; the
 *  title of a short timestamp, so last year's batch shows its year). */
export function dateTimeFull(iso: string): string {
  const time = indiaTime(iso).split('T')[1]?.slice(0, 5) ?? '';
  return dateTimeLabel(iso) + (time ? ', ' + time : '');
}

/** ISO datetime -> "07 Jul, 12:14" (compact date + 24h India time). */
export function dateTimeShort(iso: string): string {
  const [datePart, timePart = ''] = indiaTime(iso).split('T');
  const [, m, d] = datePart.split('-').map((p) => parseInt(p, 10));
  if (!m || !d) return iso;
  const dd = d < 10 ? '0' + d : String(d);
  const hhmm = timePart.slice(0, 5);
  return hhmm ? `${dd} ${MONTHS[m - 1]}, ${hhmm}` : `${dd} ${MONTHS[m - 1]}`;
}
