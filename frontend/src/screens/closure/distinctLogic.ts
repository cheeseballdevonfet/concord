// RELIST-CONFIRM-1 - the pure wording of ingestion.relisted_rows.
//
// The SERVER found, for each row held as "listed again", the earlier policy
// it is held against, and it decides who may confirm they are two policies
// (Finance / Admin). This module only WORDS that pair for the button and
// the dialog - it never matches a policy number itself.
//
// Confirming frees a row to be PRICED, so the dialog says so in plain
// words and asks for a reason; the server re-checks everything on the act.
import type { RelistedRow } from '../../api/types';
import { cycleLabelLong } from '../../lib/cycles';

/** row id -> the pair the server found, for the held-rows list. */
export function relistedByRow(
  list: RelistedRow[] | null | undefined,
): Map<number, RelistedRow> {
  const out = new Map<number, RelistedRow>();
  (list ?? []).forEach((r) => out.set(r.row_id, r));
  return out;
}

function part(label: string, value: string | null): string {
  return value === null || value === '' ? '' : `, ${label} ${value}`;
}

/** The staged row, in one line. */
export function thisListing(r: RelistedRow): string {
  return `${r.policy_no} under ${r.partner}`
    + part('issued', r.issue_date) + part('net premium', r.net_premium);
}

/** The policy already in Concord, in one line, with where it stands. */
export function earlierListing(r: RelistedRow): string {
  const e = r.earlier;
  const sheet = e.cycle_month
    ? `the ${cycleLabelLong(e.cycle_month.slice(0, 7))} sheet`
    : 'an earlier sheet';
  const stands = e.record_status === null
    ? 'not priced yet' : e.record_status.toLowerCase();
  return `${e.policy_no} under ${e.partner ?? 'no partner'}, on ${sheet}`
    + part('issued', e.issue_date) + part('net premium', e.net_premium)
    + ` (${stands})`;
}

/** What confirming does - said before the button, never after. */
export function distinctWarning(r: RelistedRow): string {
  return 'Confirming loads this row as its own policy. Both will be priced '
    + 'and payable' + (r.other_partner ? ' - one to each partner.' : '.')
    + ' If it is the same policy listed again, cancel: the earlier sheet '
    + 'pays it.';
}

export function distinctReasonError(
  reason: string, attempted: boolean,
): string | null {
  return attempted && reason.trim() === ''
    ? 'Say why these are two different policies.' : null;
}

export function distinctFlash(policyNo: string, rowNumber: number): string {
  return `Recorded: ${policyNo} (row ${rowNumber}) is a different policy `
    + 'from the one already in Concord. The batch was re-checked.';
}
