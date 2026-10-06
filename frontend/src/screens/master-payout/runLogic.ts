import type { CalcRunSummary } from '../../api/types';

// s64 RUN-SITE S-5: the PURE screen logic for the calculation run (the
// ledgerLogic.ts / vendorLogic.ts mold) - derived ONCE here so the confirm
// modal and the outcome flash say the same thing, and so it is unit-testable
// without rendering. It WORDS the server's summary; it never re-derives a
// verdict, never recomputes a count, and never decides what was skipped.

export interface RunFlash {
  /** The sentence shown after a run. */
  text: string;
  /** amber when anything needs a human (holds / skips / stale recon). */
  tone: 'ok' | 'warn';
}

// The server's stable skip keys -> the words a reviewer reads. The UI never
// invents a reason: an unknown key falls back to its raw key so a new server
// reason surfaces rather than disappearing.
const SKIP_WORDS: Record<string, string> = {
  approved: 'already approved',
  rejected: 'rejected',
  in_chain: 'in the approval chain',
  batched: 'already in a payout batch',
  recon_verified: 'reconciled and verified',
};

function plural(n: number, one: string, many?: string): string {
  return `${n} ${n === 1 ? one : many ?? `${one}s`}`;
}

/** The skip clause, e.g. "3 left untouched (2 already approved, 1 rejected)".
 *  Empty string when nothing was skipped. */
export function skipClause(summary: CalcRunSummary): string {
  const entries = Object.entries(summary.skipped ?? {})
    .filter(([, n]) => n > 0);
  if (entries.length === 0) return '';
  const parts = entries.map(([key, n]) => `${n} ${SKIP_WORDS[key] ?? key}`);
  return `${plural(summary.skipped_total, 'record')} left untouched `
    + `(${parts.join(', ')})`;
}

/** One sentence for the confirm modal: what the run is about to do. The
 *  protection promise is stated up front because it is the reason a re-run is
 *  safe at all. */
export function confirmSentence(cycle: string, rowCount: number): string {
  // rowCount is the records ALREADY on the sheet. A month run for the first
  // time has none yet, and "0 policies" told the person about to price the
  // whole month that nothing would happen (found 2026-10-06 on the August
  // testing file: the dialog said 0, the run priced 190).
  const what = rowCount > 0
    ? `Calculate commission for ${plural(rowCount, 'policy', 'policies')} in ${cycle}.`
    : `Calculate commission for every policy consolidated into ${cycle}. `
      + 'This is the first run for the month.';
  return `${what} Records that are approved, in the approval chain, already `
    + `in a payout batch, or reconciled and verified are never touched.`;
}

/** The empty sheet's second sentence. Only Finance and Admin run the
 *  calculation (calc_runs.CALC_RUN_ROLES); "then calculate" told an
 *  Operations user to do something the screen does not offer them. */
export function emptySheetNextStep(canRunCalc: boolean): string {
  return canRunCalc
    ? "Bring in the month's policies from Business Closure, then calculate."
    : "Bring in the month's policies from Business Closure. Finance or Admin "
      + 'then runs the calculation - it is not offered to your role.';
}

/** The outcome flash. Holds, skips and superseded reconciliation all make it
 *  amber - a run that produced holds is NOT a clean success, and the reviewer
 *  must see that without opening anything. */
export function runFlash(summary: CalcRunSummary): RunFlash {
  const bits: string[] = [];
  bits.push(`${plural(summary.computed, 'policy', 'policies')} calculated`);
  if (summary.held > 0) bits.push(`${summary.held} on hold with a reason`);
  if (summary.created > 0) bits.push(`${summary.created} new`);
  if (summary.to_calculated > 0) {
    bits.push(`${summary.to_calculated} moved off hold`);
  }
  if (summary.to_hold > 0) bits.push(`${summary.to_hold} moved to hold`);

  let text = `${summary.cycle}: ${bits.join(', ')}.`;
  const skips = skipClause(summary);
  if (skips) text += ` ${skips}.`;
  if (summary.recon_stale > 0) {
    text += ` ${plural(summary.recon_stale, 'record')} had unmatched `
      + `reconciliation rows - re-run reconciliation for this cycle.`;
  }
  const tone: RunFlash['tone'] =
    summary.held > 0 || summary.recon_stale > 0 || summary.skipped_total > 0
      ? 'warn' : 'ok';
  return { text, tone };
}
