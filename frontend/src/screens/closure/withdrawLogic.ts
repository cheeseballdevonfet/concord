// UPLOAD-WITHDRAW-1 - the pure wording of batch_retire.outlook.
//
// The SERVER decides who may withdraw an upload and what stops it (a person
// having acted on its policies, or a statement upload that checked them -
// batch_retire.blockers). This module only WORDS that verdict for the button
// and the dialog - it never re-derives a role or a belt, and the server
// refuses again on the act itself. UPLOAD-WITHDRAW-2: calculated payouts
// nobody has acted on go with the policies, and the summary says so.
import type { RetireOutlook } from '../../api/types';

export type WithdrawState =
  | { kind: 'hidden' }
  | { kind: 'ready'; summary: string }
  | { kind: 'blocked'; summary: string; blockers: string[] };

function count(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** "261 policies, 261 calculated payouts and 375 staged rows" - the
 *  payouts named only when there are some. */
function whatGoes(policies: number, payouts: number, rows: number): string {
  const r = count(rows, 'staged row', 'staged rows');
  const p = count(policies, 'policy', 'policies');
  if (payouts > 0) {
    return `${p}, ${count(payouts, 'calculated payout', 'calculated payouts')}`
      + ` and ${r}`;
  }
  return `${p} and ${r}`;
}

/** What goes, in one sentence - "would", when something stops it. */
export function withdrawSummary(retire: RetireOutlook): string {
  const rows = count(retire.staged_rows, 'staged row', 'staged rows');
  const verb = retire.blockers.length > 0 ? 'would' : 'will';
  if (retire.policies === 0) {
    return `${rows} ${verb} be removed. No policy was created from this `
      + 'upload.';
  }
  const payouts = retire.payouts ?? 0;
  const tail = payouts > 0 && retire.blockers.length === 0
    ? ' Run the calculation again after the new file is in.' : '';
  return `${whatGoes(retire.policies, payouts, retire.staged_rows)} `
    + `${verb} be removed.${tail}`;
}

export function withdrawState(
  retire: RetireOutlook | null | undefined,
): WithdrawState {
  if (!retire || !retire.can) return { kind: 'hidden' };
  const summary = withdrawSummary(retire);
  if (retire.blockers.length > 0) {
    return { kind: 'blocked', summary, blockers: retire.blockers };
  }
  return { kind: 'ready', summary };
}

/** A reason is required: the rows are gone afterwards and the audit record
 *  is all that remains. Shown on a submit attempt, never on blur. */
export function reasonError(reason: string, attempted: boolean): string | null {
  return attempted && reason.trim() === ''
    ? 'Say why this upload is withdrawn.' : null;
}

export function withdrawFlash(
  filename: string, policies: number, rows: number, payouts = 0,
): string {
  const what = policies === 0
    ? count(rows, 'staged row', 'staged rows')
    : whatGoes(policies, payouts, rows);
  return `Withdrew ${filename || 'the upload'}: ${what} removed. `
    + 'The audit record keeps every policy number and the reason.';
}
