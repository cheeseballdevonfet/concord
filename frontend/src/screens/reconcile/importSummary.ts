import type { ReconUploadResponse } from '../../api/types';
import { G } from '../../lib/glyphs';

export interface ImportSummary {
  text: string;
  /** 'warn' when a statement row's values could not be read, or no row
   *  could be read at all - the flash then reads as a problem, never as a
   *  clean import. */
  tone: 'ok' | 'warn';
}

// STMT-COLS-1: the line shown after a statement import. It used to count
// only the records checked, so 679 rows that could not be read (every row
// of the file) read as "679 MIS rows staged" on a green line. Every
// statement-row outcome is now counted. A row with no policy number is a
// statement's total or note line (every July error on hosted was one), so
// it is counted plainly; red is kept for values that could not be read.
export function importSummary(resp: ReconUploadResponse): ImportSummary {
  const m = resp.mis_counts;
  const r = resp.report;
  // An older server sends no split: every error then counts as unread.
  const noPolicy = resp.mis_errors?.no_policy_no ?? 0;
  const unread = resp.mis_errors ? resp.mis_errors.other : m.ERROR;
  const parts = [`${m.MATCHED} matched a policy`];
  if (m.UNMATCHED > 0) parts.push(`${m.UNMATCHED} not in Concord`);
  if (unread > 0) parts.push(`${unread} could not be read`);
  if (noPolicy > 0) {
    parts.push(`${noPolicy} with no policy number (total or note line${
      noPolicy === 1 ? '' : 's'})`);
  }
  if (m.AMBIGUOUS > 0) parts.push(`${m.AMBIGUOUS} conflicting`);
  if (m.DUPLICATE > 0) parts.push(`${m.DUPLICATE} repeated`);
  let text = `Imported ${resp.original_filename || 'the insurer MIS'} `
    + `${G.middot} ${m.total} statement row${m.total === 1 ? '' : 's'}: `
    + `${parts.join(', ')} `
    + `${G.middot} records: ${r.matched} matched, ${r.mismatch} mismatch, `
    + `${r.not_found} pending ${G.middot} ${r.on_hold} on hold.`;
  const nothingRead = m.total > 0 && m.ERROR === m.total;
  if (nothingRead) {
    text += ' No row could be read. Check that this is the right '
      + 'insurer\'s file and the right layout.';
  } else if (unread > 0) {
    text += ' Rows that could not be read were not reconciled. Check them '
      + 'in the file.';
  }
  return { text, tone: nothingRead || unread > 0 ? 'warn' : 'ok' };
}
