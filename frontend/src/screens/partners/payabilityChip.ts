import type { PartnerRow } from '../../api/types';

/**
 * AUD-P6-001 / AUD-P6-005: what the partner directory shows about a partner
 * the platform will not pay.
 *
 * THE GAP THIS CLOSES. `is_payable` has been ENFORCED since s91 - the calc
 * run skips a non-payable partner's policies and `generate_batch` refuses it
 * outright - and the serializer has sent `is_payable` / `non_payable_reason`
 * since s97 for exactly that reason: "Tirupati (partner id 9, D-04) was
 * blocked in code and invisible on every screen". The invoice table and the
 * master-payout row got a chip. The PARTNER DIRECTORY did not, and it is the
 * one screen where somebody would create the very partner the rule exists to
 * refuse - so the refusal would arrive later, from the calc run, with nothing
 * on the directory having said why.
 *
 * The decision lives here rather than inline in the table so it can be
 * tested: this project's frontend tests are logic tests, and a chip whose
 * condition is buried in JSX is a chip nothing pins.
 */
export interface PayabilityChip {
  /** Short, upper-case, and identical to the invoice screen's wording - one
   *  state should not have two names across screens. */
  label: string;
  /** The reason, in full, on the title. It is a sentence: truncated into a
   *  chip it would read as a label and lose the part that matters. */
  title: string;
}

/** The fallback when a partner is non-payable and no reason was recorded.
 *  It never claims a reason it does not have. */
export const NO_REASON_RECORDED = 'Marked non-payable';

export function payabilityChip(
  row: Pick<PartnerRow, 'is_payable' | 'non_payable_reason'>,
): PayabilityChip | null {
  if (row.is_payable) return null;
  const reason = (row.non_payable_reason ?? '').trim();
  return { label: 'NON-PAYABLE', title: reason || NO_REASON_RECORDED };
}
