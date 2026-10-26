import type { PayoutUnlinkOutlook, PremiumCorrectionOutlook } from '../../api/types';

// BLOCKED-WHY-1 (2026-10-26): Correct premium and Take out of payout used to
// vanish when the server refused them, with the server's reason sent and
// never shown - a user who expected the button could not tell why it was
// gone. Now the drawer says it, but only to a role that could otherwise press
// it (a role that never could is not told about a button it cannot use).

export function blockedActionNotes(d: {
  premium_correction?: PremiumCorrectionOutlook;
  payout_unlink?: PayoutUnlinkOutlook;
}): string[] {
  const out: string[] = [];
  const p = d.premium_correction;
  if (p && p.can_correct && p.blocked) {
    out.push('Correct premium is not offered: ' + p.blocked);
  }
  const u = d.payout_unlink;
  if (u && u.in_payout && u.can_unlink && u.blocked) {
    out.push('Take out of payout is not offered: ' + u.blocked);
  }
  return out;
}
