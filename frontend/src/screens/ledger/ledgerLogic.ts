// E5 Payment Ledger - the PURE screen logic, extracted (the vendorLogic.ts /
// mappingLogic.ts mold) so the three status vocabularies, the composite
// settlement sentence, the record-action availability and the client-side
// amount validation are unit-testable and derived ONCE for the table, the
// drawer and the three record modals.
//
// Two rules this module exists to keep:
//  - Status tones ride the app's ONE status vocabulary (--ok / --hold / --chip
//    / --faint). NO new colors: the signed-off mockup painted Partial +
//    Awaiting with an invented amber `--warn`, which is not in the locked
//    design system (frontend/src/styles/tokens.css has no --warn family), so
//    they ride --hold exactly as the spec's own build note 3 prescribed.
//  - The human LABEL is never redeclared here. The server sends
//    `payment_status_label` / `tds_status_label` / `gst_status_label` off the
//    backend TextChoices, and the UI renders THOSE - this module supplies only
//    tone + glyph + the derived sentences.
import { G } from '../../lib/glyphs';
import { formatMoney } from '../../lib/format';
import type {
  GstDepositStatus, LedgerPaymentStatus, LedgerRow, TdsDepositStatus,
} from '../../api/types';

// ---- status vocabularies ---------------------------------------------------

export interface LedgerStatusMeta {
  fg: string;
  bg: string;
  row: string;    // full-row tint (an outstanding settlement stands out)
  mark: string;   // left-edge mark color
  glyph: string;  // redundant shape cue (never color alone)
}

/** Payment: Paid is closed (ok); Partially paid is settled-in-part, more to
 *  come (hold); Pending is neutral - nothing has happened yet, which is a
 *  state, not an alarm. */
export function paymentStatusMeta(s: LedgerPaymentStatus): LedgerStatusMeta {
  switch (s) {
    case 'PAID':
      return {
        fg: 'var(--ok)', bg: 'var(--ok-bg)', row: 'transparent',
        mark: 'transparent', glyph: G.check,
      };
    case 'PARTIAL':
      return {
        fg: 'var(--hold)', bg: 'var(--hold-bg)', row: 'var(--hold-row)',
        mark: 'var(--hold)', glyph: G.doubleBar,
      };
    case 'PENDING':
      return {
        fg: 'var(--sub)', bg: 'var(--chip-strong)', row: 'var(--chip)',
        mark: 'var(--sub)', glyph: G.ellipsis,
      };
  }
}

/** TDS: Deposited ok; Pending neutral; Not applicable muted (this batch
 *  deducted no TDS - there is nothing to deposit, which is not an omission). */
export function tdsStatusMeta(s: TdsDepositStatus): LedgerStatusMeta {
  switch (s) {
    case 'DEPOSITED':
      return {
        fg: 'var(--ok)', bg: 'var(--ok-bg)', row: 'transparent',
        mark: 'transparent', glyph: G.check,
      };
    case 'PENDING':
      return {
        fg: 'var(--sub)', bg: 'var(--chip-strong)', row: 'transparent',
        mark: 'transparent', glyph: G.ellipsis,
      };
    case 'NA':
      return {
        fg: 'var(--faint)', bg: 'var(--chip)', row: 'transparent',
        mark: 'transparent', glyph: G.dash,
      };
  }
}

/** GST: Deposited by partner ok; Awaiting partner deposit is outstanding on
 *  someone else's action (hold); Not applicable muted (non-GST partner). */
export function gstStatusMeta(s: GstDepositStatus): LedgerStatusMeta {
  switch (s) {
    case 'DEPOSITED':
      return {
        fg: 'var(--ok)', bg: 'var(--ok-bg)', row: 'transparent',
        mark: 'transparent', glyph: G.check,
      };
    case 'AWAITING':
      return {
        fg: 'var(--hold)', bg: 'var(--hold-bg)', row: 'transparent',
        mark: 'transparent', glyph: G.doubleBar,
      };
    case 'NA':
      return {
        fg: 'var(--faint)', bg: 'var(--chip)', row: 'transparent',
        mark: 'transparent', glyph: G.dash,
      };
  }
}

// ---- derived state ---------------------------------------------------------

/** A settlement still open on the PAYMENT track - the primary outstanding
 *  signal, and the only one that tints a table row. */
export function isOutstanding(row: LedgerRow): boolean {
  return row.payment_status === 'PENDING' || row.payment_status === 'PARTIAL';
}

/** The tracks still owed, as short words for the composite sentence. */
export function outstandingTracks(row: LedgerRow): string[] {
  const out: string[] = [];
  if (row.tds_status === 'PENDING') out.push('TDS');
  if (row.gst_status === 'AWAITING') out.push('GST');
  return out;
}

export interface CompositeStatus {
  label: string;
  fg: string;
  bg: string;
  glyph: string;
}

/**
 * The drawer's one-line settlement verdict across all three tracks. An unpaid
 * batch leads with the payment - not paying at all is the headline, and the
 * per-track chips carry the detail underneath.
 */
export function compositeStatus(row: LedgerRow): CompositeStatus {
  const owed = outstandingTracks(row);
  if (row.payment_status === 'PAID') {
    if (owed.length === 0) {
      return {
        label: row.gst_status === 'NA'
          ? 'Fully settled ' + G.dash + ' no GST due'
          : 'Fully settled',
        fg: 'var(--ok)', bg: 'var(--ok-bg)', glyph: G.check,
      };
    }
    return {
      label: 'Paid ' + G.dash + ' ' + owed.join(' + ') + ' outstanding',
      fg: 'var(--hold)', bg: 'var(--hold-bg)', glyph: G.doubleBar,
    };
  }
  if (row.payment_status === 'PARTIAL') {
    return {
      label: owed.length
        ? 'Payment partial ' + G.dash + ' ' + owed.join(' + ') + ' outstanding'
        : 'Payment partial',
      fg: 'var(--hold)', bg: 'var(--hold-bg)', glyph: G.doubleBar,
    };
  }
  return {
    label: 'Awaiting payment',
    fg: 'var(--sub)', bg: 'var(--chip-strong)', glyph: G.ellipsis,
  };
}

/** '' / null -> an em dash (absent), else the value verbatim. A recorded
 *  reference is a human-typed string: it renders as-is, never reformatted. */
export function orDash(v: string | null | undefined): string {
  return v === null || v === undefined || v === '' ? G.dash : v;
}

/**
 * The narrow-column form of a server status label: a trailing parenthetical is
 * dropped so the dense table reads "Not applicable" while the drawer keeps the
 * full "Not applicable (non-GST partner)".
 *
 * DERIVED from the server string on purpose - re-declaring a short label here
 * would fork the wording away from its single source (the backend TextChoices).
 */
export function compactLabel(label: string): string {
  return label.replace(/\s*\([^)]*\)\s*$/, '');
}

// ---- record-action availability --------------------------------------------
// Three OUTCOMES, deliberately distinct (spec section 4.5):
//   'open'    - the fact is still owed: offer the action.
//   'done'    - already recorded: the section becomes READ-ONLY EVIDENCE and
//               the action DISAPPEARS. A disabled "you already did this"
//               button would be noise on a closed record.
//   'blocked' - the fact can never apply here (a zero-TDS batch, a non-GST
//               partner, an uncomputed batch): show the action DISABLED with
//               its reason inline, so the absence is EXPLAINED, never silent.

export type TrackAction =
  | { kind: 'open' }
  | { kind: 'done' }
  | { kind: 'blocked'; reason: string };

const OPEN: TrackAction = { kind: 'open' };
const DONE: TrackAction = { kind: 'done' };

/** A batch with no computed net (a DRAFT) can carry no ledger fact at all;
 *  the server refuses every record against it (ledger._require_computed). */
export function uncomputedReason(row: LedgerRow): string | null {
  return row.net_payable === null
    ? 'This batch has no computed totals yet ' + G.dash
      + ' generate the payout first.'
    : null;
}

export function paymentAction(row: LedgerRow): TrackAction {
  const un = uncomputedReason(row);
  if (un) return { kind: 'blocked', reason: un };
  // LEDGER-UX-1: the server refuses to add to a part payment that was
  // REPLACED before 2026-09-15 - its words, disabled in place.
  if (row.payment_blocked_reason) {
    return { kind: 'blocked', reason: row.payment_blocked_reason };
  }
  // PARTIAL stays OPEN - a part payment can still be topped up to full.
  return row.payment_status === 'PAID' ? DONE : OPEN;
}

export function tdsAction(row: LedgerRow): TrackAction {
  const un = uncomputedReason(row);
  if (un) return { kind: 'blocked', reason: un };
  if (row.tds_status === 'NA') {
    return { kind: 'blocked', reason: 'This batch carries no TDS to deposit.' };
  }
  return row.tds_status === 'DEPOSITED' ? DONE : OPEN;
}

export function gstAction(row: LedgerRow): TrackAction {
  const un = uncomputedReason(row);
  if (un) return { kind: 'blocked', reason: un };
  if (row.gst_status === 'NA') {
    return {
      kind: 'blocked',
      reason: row.partner + ' is not GST-registered ' + G.dash
        + ' there is no GST deposit to record.',
    };
  }
  return row.gst_status === 'DEPOSITED' ? DONE : OPEN;
}

// ---- money parsing + client-side validation --------------------------------
// The server re-enforces every rule below (ledger.record_payment); this is the
// instant-feedback layer. A server rejection is surfaced VERBATIM - these
// messages are never used to paraphrase one.

/**
 * Money in PAISE as an exact integer, or null when unparseable. Parsed by
 * string (never parseFloat) so an equality test against the net payable - the
 * PAID rule - can never fail on binary floating point.
 *
 * Grouping separators and spaces are stripped first: the ledger's amount field
 * shows a grouped figure, but the server's Decimal parser rejects commas, so
 * they are removed before the value ever leaves the client.
 */
export function toPaise(value: string | null | undefined): number | null {
  if (value === null || value === undefined) return null;
  const clean = value.replace(/[,\s]/g, '');
  if (!/^(\d+(\.\d{1,2})?|\.\d{1,2})$/.test(clean)) return null;
  const [whole, frac = ''] = clean.split('.');
  const paise = (frac + '00').slice(0, 2);
  return (parseInt(whole || '0', 10) * 100) + parseInt(paise, 10);
}

/** The amount as the server must receive it: ungrouped, plain decimal. */
export function normalizeAmount(value: string): string {
  return value.replace(/[,\s]/g, '');
}

const GROUP = new Intl.NumberFormat('en-IN', {
  minimumFractionDigits: 2, maximumFractionDigits: 2,
});

/**
 * A server money string as an Indian-grouped figure for the amount INPUT (the
 * rupee sign lives in the field's prefix, so it is omitted here). Purely a
 * display aid - normalizeAmount strips the grouping again before the value is
 * sent, because the server's Decimal parser rejects commas.
 */
export function groupAmount(value: string | null): string {
  const paise = toPaise(value);
  if (paise === null) return value ?? '';
  return GROUP.format(paise / 100);
}

/**
 * The figure a payment settles: the amount payable (GAP-S5a R2 - the net
 * less any recoveries netted into the batch), falling back to the net for
 * a row the server has not stamped it on. The two are equal when nothing
 * was recovered.
 */
export function settleFigure(row: LedgerRow): string | null {
  return row.amount_payable ?? row.net_payable;
}

/** True when a recovery was netted into the row's batch (a real deduction
 *  to show; '0.00' and null both mean none). */
export function hasRecovery(row: LedgerRow): boolean {
  const paise = toPaise(row.recovered);
  return paise !== null && paise > 0;
}

/** True when a released adjustment line is inside the row's net (an 'of
 *  which' to show; '0.00' and null both mean none). ADJ-1 build note 4. */
export function hasAdjustment(row: LedgerRow): boolean {
  const paise = toPaise(row.adjustments);
  return paise !== null && paise > 0;
}

/**
 * Validate a typed payment amount against the AMOUNT PAYABLE + the
 * PAID/PARTIAL intent. Returns the field error, or null when the amount is
 * acceptable. Mirrors ledger.record_payment (the server is the judge).
 */
export function validateAmount(
  raw: string, status: 'PAID' | 'PARTIAL', netPayable: string | null,
  // LEDGER-UX-1: what the figure IS - the amount payable on a first recording,
  // the balance still to pay once a part payment is recorded.
  figure = 'amount payable',
): string | null {
  const clean = normalizeAmount(raw);
  if (clean === '') return 'An amount is required.';
  if (/^\d*\.\d{3,}$/.test(clean)) {
    return 'An amount may have at most two decimal places (paise).';
  }
  const paise = toPaise(clean);
  if (paise === null) {
    return 'Enter a plain amount such as 44070.00 ' + G.dash
      + ' digits, with at most two decimals.';
  }
  const net = toPaise(netPayable);
  // R2: a batch recovered in full has an amount payable of exactly 0.00 -
  // the one case a PAID of 0.00 is the true record (the server allows it
  // there and nowhere else).
  if (paise <= 0 && !(paise === 0 && net === 0 && status === 'PAID')) {
    return 'The amount paid must be positive.';
  }

  if (net === null) return null;   // no computed figure: the server is the judge
  if (paise > net) {
    return 'The amount paid (' + formatMoney(clean)
      + ') exceeds the ' + figure + ' (' + formatMoney(netPayable) + ').';
  }
  if (status === 'PAID' && paise !== net) {
    return 'A PAID payment must settle the full ' + figure + ' ('
      + formatMoney(netPayable) + '); record a part payment as Partial.';
  }
  if (status === 'PARTIAL' && paise >= net) {
    return 'A PARTIAL payment must be less than the ' + figure + ' ('
      + formatMoney(netPayable) + '); a full settlement is Paid.';
  }
  return null;
}

/** The UTR / NEFT the bank gave finance. The platform RECORDS it and never
 *  generates one, so an empty reference blocks the record. */
export function validateReference(raw: string): string | null {
  return raw.trim() === ''
    ? 'A payment reference (the UTR / NEFT number) is required ' + G.dash
      + ' the platform records it, it never generates one.'
    : null;
}

export function validateChallan(raw: string): string | null {
  return raw.trim() === ''
    ? 'A TDS challan reference is required ' + G.dash + ' the deposit is '
      + 'recorded with its evidence, never a bare flag.'
    : null;
}

export function validatePeriod(raw: string): string | null {
  return raw.trim() === ''
    ? 'The GST return period is required (e.g. 2026-07).'
    : null;
}

/** LEDGER-UX-1: the date a PAYMENT was made is REQUIRED - the server refuses
 *  a payment without one (PAY-11: the TDS deposit and GST return clocks both
 *  count from it), and the modal used to call it optional. */
export function validatePaidOn(raw: string, today?: string): string | null {
  if (raw.trim() === '') {
    return 'A payment date is required ' + G.dash + ' the TDS deposit and GST '
      + 'return deadlines count from the day the partner was paid.';
  }
  const shape = validateDate(raw);
  if (shape) return shape;
  // ISO dates compare as strings. The server refuses a future date too.
  const now = today ?? localIsoDate(new Date());
  return raw.trim() > now
    ? 'A payment cannot be dated in the future ' + G.dash
      + ' it records a transfer that already happened.'
    : null;
}

/** The browser's local calendar date as YYYY-MM-DD. */
export function localIsoDate(d: Date): string {
  const mm = String(d.getMonth() + 1).padStart(2, '0');
  const dd = String(d.getDate()).padStart(2, '0');
  return `${d.getFullYear()}-${mm}-${dd}`;
}

/** An optional date: blank is fine, a malformed one is refused before the
 *  server has to (it returns a LOUD 400 for a non-YYYY-MM-DD value). */
export function validateDate(raw: string): string | null {
  if (raw.trim() === '') return null;
  return /^\d{4}-\d{2}-\d{2}$/.test(raw.trim())
    ? null : 'Enter a date as YYYY-MM-DD.';
}

/** LEDGER-RESET-1: null when the reason will be accepted, else the line
 *  under the field. Mirrors ledger.reset_payment's own check (required,
 *  at most 500 characters); the server checks again. */
export function validateResetReason(raw: string): string | null {
  const text = raw.trim();
  if (text === '') return 'Say why the payment record is wrong.';
  if (text.length > 500) return 'At most 500 characters.';
  return null;
}

/** LEDGER-RESET-1: a payment record exists to reset (paid in full or in
 *  part). */
export function canResetPayment(status: string): boolean {
  return status === 'PAID' || status === 'PARTIAL';
}
