// UPLOAD-WITHDRAW-1 - the pure wording of batch_retire.outlook.
//
// The SERVER decides who may withdraw an upload and what stops it (a
// commission record, an approval, a released hold, a statement match on any
// of its policies). This module only WORDS that verdict for the button and
// the dialog - it never re-derives a role or a belt, and the server refuses
// again on the act itself.
import type { RetireOutlook } from '../../api/types';

export type WithdrawState =
  | { kind: 'hidden' }
  | { kind: 'ready'; summary: string }
  | { kind: 'blocked'; summary: string; blockers: string[] };

function count(n: number, one: string, many: string): string {
  return `${n} ${n === 1 ? one : many}`;
}

/** What goes, in one sentence - "would", when something stops it. */
export function withdrawSummary(retire: RetireOutlook): string {
  const rows = count(retire.staged_rows, 'staged row', 'staged rows');
  const verb = retire.blockers.length > 0 ? 'would' : 'will';
  if (retire.policies === 0) {
    return `${rows} ${verb} be removed. No policy was created from this `
      + 'upload.';
  }
  return `${count(retire.policies, 'policy', 'policies')} and ${rows} `
    + `${verb} be removed.`;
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
  filename: string, policies: number, rows: number,
): string {
  const what = policies === 0
    ? count(rows, 'staged row', 'staged rows')
    : `${count(policies, 'policy', 'policies')} and `
      + count(rows, 'staged row', 'staged rows');
  return `Withdrew ${filename || 'the upload'}: ${what} removed. `
    + 'The audit record keeps every policy number and the reason.';
}
