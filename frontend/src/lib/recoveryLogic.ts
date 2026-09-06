// REC-1 (GAP-S5a screens): the pure logic behind the three touch points -
// the Master Payout record drawer's "Record cancellation" dialog, the Recovery
// report's chips and Finance actions, and the dashboard tile. Client-side
// mirrors are for instant feedback ONLY: the server (core/recoveries.py) is
// the enforcement point and its 400 renders verbatim where the act was
// taken. Nothing here computes money - every figure is the server's string.
import type { PayoutDetail, RecoveryStatus } from '../api/types';
import { formatMoney } from './format';
import { G } from './glyphs';

export const MAX_REFERENCE = 200;
export const MAX_NOTE = 500;

export interface RecoveryChipMeta {
  label: string;
  fg: string;
  bg: string;
  glyph: string;
}

/**
 * The RecoveryStatus chip vocabulary (spec section 5): NOTHING_PAID neutral,
 * OPEN amber (the claim), APPLIED / RECOVERED_DIRECT green, WRITTEN_OFF grey.
 * `loud` (D-35: due for direct recovery) is the ONE red state on the table.
 * The label is the server's own cell text when the caller has one; the
 * status word is the fallback. Colour never carries the state alone.
 */
export function recoveryStatusMeta(
  status: string | null, loud = false, label?: string | null,
): RecoveryChipMeta {
  if (loud) {
    return { label: label || 'Due for direct recovery', fg: 'var(--bad)',
      bg: 'var(--bad-bg)', glyph: G.triangle };
  }
  switch (status as RecoveryStatus | null) {
    case 'OPEN':
      return { label: label || 'Open', fg: 'var(--hold)', bg: 'var(--hold-bg)',
        glyph: G.bullet };
    case 'APPLIED':
      return { label: label || 'Applied in a payout', fg: 'var(--ok)',
        bg: 'var(--ok-bg)', glyph: G.check };
    case 'RECOVERED_DIRECT':
      return { label: label || 'Recovered directly', fg: 'var(--ok)',
        bg: 'var(--ok-bg)', glyph: G.check };
    case 'WRITTEN_OFF':
      return { label: label || 'Written off', fg: 'var(--sub)',
        bg: 'var(--chip)', glyph: G.dash };
    case 'NOTHING_PAID':
      return { label: label || 'Nothing paid - record held', fg: 'var(--sub)',
        bg: 'var(--chip)', glyph: G.doubleBar };
    default:
      return { label: label || (status ?? G.dash), fg: 'var(--sub)',
        bg: 'var(--chip)', glyph: G.bullet };
  }
}

const MONTHS_LONG = ['January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December'];

/** D-46 as the screen states it: the first day of the month AFTER the
 *  cancellation (December rolls to January of the next year). Mirrors
 *  recoveries.recovery_cycle_for; the server's own value is shown after
 *  the act. Null for an unparsable date. */
export function recoveryCycleFor(cancelledOn: string): string | null {
  const m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(cancelledOn.trim());
  if (!m) return null;
  let y = parseInt(m[1], 10);
  let mo = parseInt(m[2], 10);
  if (mo < 1 || mo > 12) return null;
  if (mo === 12) { y += 1; mo = 1; } else { mo += 1; }
  return `${y}-${mo < 10 ? '0' + mo : mo}-01`;
}

/** "2026-08-01" -> "August 2026". */
export function cycleLongLabel(iso: string): string {
  const [y, m] = iso.split('-').map((p) => parseInt(p, 10));
  if (!y || !m || m < 1 || m > 12) return iso;
  return `${MONTHS_LONG[m - 1]} ${y}`;
}

/** "2026-07-01" run 1 -> "batch 2026-07 run 1" (the mockup's wording). */
export function batchLabel(month: string, runNo: number): string {
  return `batch ${month.slice(0, 7)} run ${runNo}`;
}

export interface ConsequenceLine {
  paid: boolean;
  title: string;
  body: string;
}

/**
 * What recording WILL do, stated before it is done (spec section 5; the
 * R2 addendum's wording for the paid case). Computed from the record state
 * the drawer already shows; the server restates it in its response.
 */
export function consequenceLine(
  d: Pick<PayoutDetail, 'payout_batch' | 'net_payable' | 'payout_hold'>,
  cancelledOn: string,
): ConsequenceLine {
  const paid = !!d.payout_batch && d.payout_batch.paid;
  if (!paid) {
    return {
      paid: false,
      title: 'This record has not been paid',
      body: 'Recording will HOLD it out of every payout. Nothing is recovered.',
    };
  }
  const batch = batchLabel(d.payout_batch!.month, d.payout_batch!.run_no);
  const cycle = recoveryCycleFor(cancelledOn);
  const from = cycle ? cycleLongLabel(cycle) : 'the month after the cancellation';
  const amount = d.payout_hold
    ? `what was paid (the paid half of ${formatMoney(d.net_payable)} net)`
    : formatMoney(d.net_payable);
  return {
    paid: true,
    title: `This record was paid (${batch})`,
    body: `Recording opens a recovery of ${amount}. It nets against the `
      + `partner's next generated payout from ${from} ${G.dash} whole, only if `
      + 'it fits ' + G.dash + ' and is flagged for direct recovery after two cycles.',
  };
}

// ---- validation (mirrors core/recoveries.py; the server is the judge) ------

export interface CancellationForm {
  cancelled_on: string;
  source: string;
  reference: string;
  note: string;
  insurer_recovered_amount: string;
}

export interface CancellationErrors {
  cancelled_on?: string;
  source?: string;
  trace?: string;         // reference OR note - shown under both
  reference?: string;
  note?: string;
  insurer_recovered_amount?: string;
}

const ISO_DATE = /^\d{4}-\d{2}-\d{2}$/;
const AMOUNT = /^\d+(\.\d{1,2})?$/;

function validDate(iso: string): boolean {
  if (!ISO_DATE.test(iso)) return false;
  // Local-time components, never toISOString(): that converts to UTC and
  // shifts every IST midnight to the previous day.
  const [y, m, d] = iso.split('-').map((p) => parseInt(p, 10));
  const dt = new Date(y, m - 1, d);
  return dt.getFullYear() === y && dt.getMonth() === m - 1 && dt.getDate() === d;
}

/** `today` is an ISO date (YYYY-MM-DD) - injected so the rule is testable. */
export function validateCancellation(
  f: CancellationForm, today: string, sources: string[],
): CancellationErrors {
  const e: CancellationErrors = {};
  const date = f.cancelled_on.trim();
  if (!date) e.cancelled_on = 'The cancellation date is required.';
  else if (!validDate(date)) e.cancelled_on = 'Enter a date as YYYY-MM-DD.';
  else if (date > today) e.cancelled_on = 'A cancellation cannot be dated in the future.';
  if (!f.source) e.source = 'Pick the source the cancellation came from.';
  else if (sources.length > 0 && !sources.includes(f.source)) {
    e.source = 'Pick a source from the list.';
  }
  const ref = f.reference.trim();
  const note = f.note.trim();
  if (!ref && !note) {
    e.trace = 'Give a reference or a note ' + G.dash + ' one of these is the trace.';
  }
  if (ref.length > MAX_REFERENCE) {
    e.reference = `A reference is at most ${MAX_REFERENCE} characters.`;
  }
  if (note.length > MAX_NOTE) e.note = `A note is at most ${MAX_NOTE} characters.`;
  const amt = f.insurer_recovered_amount.trim().replace(/,/g, '');
  if (amt && !AMOUNT.test(amt)) {
    e.insurer_recovered_amount = 'Two decimals at most, never negative.';
  }
  return e;
}

export function hasErrors(e: object): boolean {
  return Object.keys(e).length > 0;
}

export interface SettleForm { settled_on: string; reference: string; note: string; }
export interface SettleErrors { settled_on?: string; reference?: string; note?: string; }

export function validateSettle(f: SettleForm, today: string): SettleErrors {
  const e: SettleErrors = {};
  const date = f.settled_on.trim();
  if (!date) e.settled_on = 'The settlement date is required.';
  else if (!validDate(date)) e.settled_on = 'Enter a date as YYYY-MM-DD.';
  else if (date > today) e.settled_on = 'A settlement cannot be dated in the future.';
  if (!f.reference.trim()) {
    e.reference = 'A reference is required ' + G.dash + ' a settlement without one is not a settlement.';
  } else if (f.reference.trim().length > MAX_REFERENCE) {
    e.reference = `A reference is at most ${MAX_REFERENCE} characters.`;
  }
  if (f.note.trim().length > MAX_NOTE) e.note = `A note is at most ${MAX_NOTE} characters.`;
  return e;
}

export function validateWriteOff(note: string): { note?: string } {
  const n = note.trim();
  if (!n) return { note: 'A write-off carries its reason ' + G.dash + ' the note is required.' };
  if (n.length > MAX_NOTE) return { note: `A note is at most ${MAX_NOTE} characters.` };
  return {};
}

/** Strip grouping commas; the server parses the plain figure. */
export function normalizeAmount(raw: string): string {
  return raw.trim().replace(/,/g, '');
}

/** Today as an ISO date in the browser's local time (the server checks
 *  against its own clock; this is the instant-feedback mirror). */
export function todayIso(now: Date = new Date()): string {
  const y = now.getFullYear();
  const m = now.getMonth() + 1;
  const d = now.getDate();
  return `${y}-${m < 10 ? '0' + m : m}-${d < 10 ? '0' + d : d}`;
}

/** The dashboard tile's "Rs X (n)" sub-figure; a dash where the server sent
 *  null, and never a zero standing in for an unknown. */
export function tileFigure(amount: string | null, count: number): string {
  if (amount === null) return count > 0 ? `${G.dash} (${count})` : G.dash;
  return `${formatMoney(amount)} (${count})`;
}
