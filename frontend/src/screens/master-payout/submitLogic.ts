import type { PayoutRow } from '../../api/types';

// s71 LAUNCH-BLOCKERS slice C: the PURE screen logic for SEND FOR APPROVAL
// (the runLogic.ts / ledgerLogic.ts mold) - derived ONCE here so the bulk bar,
// the confirm modal and the outcome line say the same thing, and so it is
// unit-testable without rendering.
//
// WHY THIS EXISTS AT ALL: the server route (POST /approvals/records/<id>/
// submit/) and the approvals.enqueue service were built in S4 and NOTHING ever
// called them. After a calculation run every approver's queue was empty, which
// would have ended the July launch. This module is the missing surface.
//
// It never re-derives a verdict the server owns: enqueue re-checks the status,
// the double-enqueue and the actor's role on every single record. These
// predicates only decide what is worth ASKING for, and word what came back.

/** Reasons a selected row cannot be sent, in the words a reviewer reads. The
 *  UI states the skip; it never silently drops the row from the count. */
export interface SubmitSkip {
  policy_no: string;
  reason: string;
}

export interface SubmitPlan {
  eligible: PayoutRow[];
  skipped: SubmitSkip[];
}

export interface SubmitOutcome {
  text: string;
  /** amber whenever ANYTHING was refused or skipped - a partial send is not
   *  a success, and a half-approved cycle is exactly the failure mode. */
  tone: 'ok' | 'warn';
}

/** A record may enter the chain only if it is CALCULATED and not already in
 *  it. Mirrors approvals.enqueue's refusals (HOLD / terminal / double-enqueue);
 *  the server re-enforces every one of them. Note `display_status` is a
 *  COMPOSITE (calc status x reconciliation) - a 'reconciled' row is still
 *  CALCULATED and still needs a human signature, so the raw status is what
 *  this reads. */
export function isSubmittable(row: PayoutRow): boolean {
  return row.status === 'CALCULATED' && !row.current_step;
}

function skipReason(row: PayoutRow): string {
  if (row.current_step) {
    return `already in the approval chain${row.step_label
      ? ` at ${row.step_label}` : ''}`;
  }
  if (row.status === 'APPROVED') return 'already approved';
  if (row.status === 'REJECTED') return 'rejected - it cannot re-enter';
  if (row.status === 'HOLD') {
    return 'on hold with a reason - held money is not an approvable payable';
  }
  return `not calculated (${row.status_label || row.status})`;
}

/** Split a selection into what WILL be sent and what will not, each skip
 *  carrying its authored reason. The confirm modal shows BOTH lists, always:
 *  a hidden skip list is how someone believes they sent forty records and
 *  actually sent thirty-one. Row order follows the sheet. */
export function submitPlan(rows: PayoutRow[],
                          selectedIds: Set<number>): SubmitPlan {
  const eligible: PayoutRow[] = [];
  const skipped: SubmitSkip[] = [];
  for (const row of rows) {
    if (!selectedIds.has(row.id)) continue;
    if (isSubmittable(row)) eligible.push(row);
    else skipped.push({ policy_no: row.policy_no, reason: skipReason(row) });
  }
  return { eligible, skipped };
}

/** The select-all label. It must say VISIBLE whenever a filter is narrowing
 *  the sheet: a select-all that silently swept in filtered-out rows would be a
 *  wrong-payout shape, and the reviewer would have no way to notice. */
export function selectAllLabel(visibleCount: number,
                               totalCount: number): string {
  return visibleCount < totalCount
    ? `Select all ${visibleCount} visible`
    : `Select all ${visibleCount}`;
}

function plural(n: number, one: string): string {
  return `${n} ${one}${n === 1 ? '' : 's'}`;
}

/** The outcome line after a bulk send. Server refusals are quoted VERBATIM -
 *  the message is the server's, never a UI paraphrase - and pre-flight skips
 *  are stated separately so "why did this one not go" always has an answer. */
export function submitOutcome(ok: number, attempted: number,
                              failures: SubmitSkip[],
                              skipped: SubmitSkip[]): SubmitOutcome {
  let text = `${ok} of ${plural(attempted, 'record')} sent for approval.`;
  if (failures.length) {
    text += ` Refused - ${failures
      .map((f) => `${f.policy_no}: ${f.reason}`).join(' | ')}`;
  }
  if (skipped.length) {
    text += ` Not sent - ${skipped
      .map((s) => `${s.policy_no}: ${s.reason}`).join(' | ')}`;
  }
  return {
    text,
    tone: failures.length || skipped.length || ok < attempted ? 'warn' : 'ok',
  };
}

/** The confirm modal's sentence: what is about to happen, in one line. */
export function submitConfirmSentence(count: number): string {
  return `Send ${plural(count, 'record')} into the approval chain at its `
    + 'first stage. Each one is applied separately and the server checks it '
    + 'again; nothing is sent outside BeyondSure.';
}

/** "n of N" while a sequential bulk loop runs. Four approvers each staring at
 *  a frozen button for a minute is how a half-approved cycle happens. */
export function progressLabel(done: number, total: number): string {
  return `${done} of ${total}...`;
}
