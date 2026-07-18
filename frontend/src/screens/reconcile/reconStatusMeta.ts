import type { MatchResult, PayoutDisplayStatus } from '../../api/types';
import type { PayoutStatusMeta } from '../master-payout/statusMeta';
import { payoutStatusMeta } from '../master-payout/statusMeta';

// Map a reconciliation MatchResult onto the SHARED Master Payout status
// vocabulary (the single source of colours + glyphs + row tints - never a
// second palette), overriding ONLY the label so the recon table reads in recon
// terms. MATCHED -> reconciled (calm green check); MISMATCH -> mismatch (LOUD
// red triangle + exception row tint); NOT_FOUND -> hold (LOUD amber double-bar
// + exception tint: no insurer MIS row is a payout HOLD awaiting the insurer).
// Keeping ONE vocabulary keeps the recon table, Master Payout and the shared
// drawer visually consistent (status is never colour-only - the label + glyph
// carry it too, WCAG).
const RESULT_TO_STATUS: Record<MatchResult, PayoutDisplayStatus> = {
  MATCHED: 'reconciled',
  MISMATCH: 'mismatch',
  // DR-1: NOT_FOUND is the SOFTER awaiting-insurer 'pending' state (accent
  // ellipsis), not the amber 'hold' - it is not a discrepancy, never aged as one.
  NOT_FOUND: 'pending',
};
const RESULT_LABEL: Record<MatchResult, string> = {
  MATCHED: 'Matched',
  MISMATCH: 'Mismatch',
  NOT_FOUND: 'Pending',
};

export function reconResultMeta(result: MatchResult): PayoutStatusMeta {
  return {
    ...payoutStatusMeta(RESULT_TO_STATUS[result]),
    label: RESULT_LABEL[result],
  };
}
