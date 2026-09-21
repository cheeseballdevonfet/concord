// ADVICE FOOT (finance decision, Pooja 2026-08-03): the outbound documents'
// rounding-adjustment line, derived ONCE for the advice summary and the MIS
// totals row. The server computes the signed paisa delta that makes the
// printed arithmetic foot (taxable/gross + GST - TDS + adjustment = net) and
// sends it as an exact-decimal string, or null when the arithmetic is already
// clean - the UI only decides presence and formatting, it NEVER computes the
// delta (money is server-authoritative throughout).

import type { AdjustmentBlock, DocRenewalHold, RecoveryBlock } from '../../api/types';
import { formatMoney, formatSignedMoney } from '../../lib/format';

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

// ---- E7: the 50/50 renewal hold (Pooja 2026-08-05) -------------------------
// The server derives the split (hold % of GROSS before TDS/GST; GST/TDS on
// the paid half) and sends the block + per-row markers; the UI only words
// and formats what it was sent - it NEVER computes a held amount.

// Glyphs built from code points so this source stays ASCII (preship gate).
const MDASH = String.fromCharCode(0x2014);
const MIDDOT = String.fromCharCode(0x00b7);

/** The per-row marker on a paid-half MIS row: '50.00% held', or null when
 *  the row carries no hold (marker absent, never an empty chip). */
export function holdMarkerText(
  hold: { hold_pct: string } | null | undefined,
): string | null {
  if (!hold) return null;
  return `${hold.hold_pct}% held`;
}

/** The advice's withheld line label: 'Less: withheld - renewal hold (50.00%
 *  of gross)' - mirrors the .xlsx export wording. */
export function holdLineLabel(rh: DocRenewalHold): string {
  return `Less: withheld ${MDASH} renewal hold (${rh.pct}% of gross)`;
}

/** The document-block headline: '2 policies {middot} {rupee}7,500.00 withheld'. */
export function holdBlockHeadline(rh: DocRenewalHold): string {
  const count = `${rh.count} polic${rh.count === 1 ? 'y' : 'ies'}`;
  const total = rh.held_total === null ? '' : formatMoney(rh.held_total);
  return total ? `${count} ${MIDDOT} ${total} withheld` : count;
}

// ---- MOTOR-MIS-1: MIS table cell text + classes (single source) ------------
// The document table is generic over the server's column list. Text comes
// out of ONE function so the on-screen table, the totals row and the tests
// agree; the class rule carries the data-variety hardening (text columns
// wrap inside a capped cell, number and tag columns never wrap).

import type { MisDocColumn } from '../../api/types';
import { DASH, formatPercent } from '../../lib/format';

/** The rendered text of one MIS cell. A held row's COMPUTED cells (money,
 *  percent, tag) are the em-dash; a policy FACT (MIS-FORMAT-1: premiums,
 *  sum assured) prints on held rows too; a blank text cell is empty; a tag
 *  is its own word (Net / OD), never formatted as money. */
export function misCellText(
  col: MisDocColumn,
  value: string | number | null | undefined,
  paid: boolean,
): string {
  const blank = value === null || value === undefined || value === '';
  if (col.kind === 'money' || col.kind === 'percent' || col.kind === 'tag') {
    if (blank || (!paid && !col.policy_fact)) return DASH;
  }
  if (blank) return '';
  if (col.kind === 'money') return formatMoney(String(value));
  if (col.kind === 'percent') return formatPercent(String(value));
  return String(value);
}

/** The cell's classes: alignment ('num' | 'center' | 'text'), 'mono' for
 *  figures, 'held' for a held row's computed cells. */
export function misCellClass(col: MisDocColumn, paid: boolean): string {
  const parts: string[] = [];
  if (col.align === 'right') parts.push('num', 'mono');
  else if (col.align === 'center') parts.push('center');
  else parts.push('text');
  if (!paid && !col.policy_fact
      && (col.kind === 'money' || col.kind === 'percent' || col.kind === 'tag')) {
    parts.push('held');
  }
  return parts.join(' ');
}

// ---- GAP-S5a R2 / REC-1: the recoveries lines on both documents ----------

export const AMOUNT_PAYABLE_LABEL = 'Amount payable (after recoveries)';

/** The deduction line under the totals / net: the server's count, the
 *  cancelled-policies wording the frozen xlsx carries. */
export function recoveryLineLabel(count: number): string {
  return `Less: recoveries - cancelled policies (${count})`;
}

/** The block headline: "2 cancelled policies, 1,160.00 recovered". */
export function recoveryBlockHeadline(block: RecoveryBlock): string {
  return `${block.count} cancelled ${block.count === 1 ? 'policy' : 'policies'}, `
    + `${formatMoney(block.total)} recovered`;
}

// ---- ADJ-1 build note 4: the adjustment lines on both documents ----------
// The lines are INSIDE the four totals (an adjustment is referral fee footed
// with the policy rows). On the MIS each is a row the generic loop renders;
// on the advice the taxable value prints its composition first. The one
// caption authored here mirrors backend/core/invoices_export.py word for word
// (REFERRAL_FEES_LABEL); the on-screen block heading is the screen's short
// word, as 'Recoveries' is for RECOVERY_BLOCK_TITLE.

export const REFERRAL_FEES_LABEL = 'Referral fees - policy rows';

/** The block headline: "2 adjustment lines, 12,760.00 net, inside the totals". */
export function adjustmentBlockHeadline(block: AdjustmentBlock): string {
  return `${block.count} adjustment line${block.count === 1 ? '' : 's'}, `
    + `${formatMoney(block.total)} net, inside the totals`;
}
