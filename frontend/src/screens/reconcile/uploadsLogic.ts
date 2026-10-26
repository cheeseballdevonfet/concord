import type {
  RowResult, StatementUpload, StatementUploadDetail, UploadResult,
  UploadWithdrawOutlook, UploadWithdrawResult,
} from '../../api/types';
import { dateTimeLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';

// STMT-ROWS-VIEW-1 + STMT-WITHDRAW-1 wording, pure so it is tested. The
// results are the server's (statement_rows / statement_withdraw); this only
// words them. Signed-off mockups: frontend/design-reference/prototypes/
// "Statement Uploads (standalone).html" and "Withdraw Upload (standalone).html".

const n = (k: number, one: string, many: string) => `${k} ${k === 1 ? one : many}`;

export const UPLOAD_RESULT: Record<UploadResult, { label: string; loud: boolean }> = {
  RECONCILED: { label: 'Reconciled', loud: false },
  NOTHING_READ: { label: 'Nothing read', loud: true },
  SOME_NOT_READ: { label: 'Some rows not read', loud: true },
  FAILED: { label: 'Failed', loud: true },
  NO_STATEMENT: { label: 'No statement', loud: false },
};

export const ROW_RESULT: Record<RowResult, { label: string; loud: boolean }> = {
  UNREAD: { label: 'Could not be read', loud: true },
  CONFLICTING: { label: 'Conflicting', loud: true },
  REPEATED: { label: 'Repeated', loud: false },
  NO_RECORD: { label: 'No record matched', loud: false },
  TOTAL_LINE: { label: 'Total or note line', loud: false },
  MATCHED: { label: 'Matched', loud: false },
};

/** The filter segments, in the spec's order. */
export const FILTER_ORDER: Array<RowResult | 'ALL'> = [
  'UNREAD', 'CONFLICTING', 'REPEATED', 'NO_RECORD', 'TOTAL_LINE', 'MATCHED', 'ALL'];

export function uploadTitle(u: StatementUpload): string {
  if (u.kind === 'no_statement') return `No statement received - ${u.insurers[0] ?? ''}`;
  if (u.files.length > 1) return `${u.files.length} files`;
  return u.filename || 'Statement upload';
}

export function rowProblems(u: StatementUpload): string {
  const c = u.row_counts;
  return [
    c.UNREAD ? `${c.UNREAD} not read` : '',
    c.CONFLICTING ? `${c.CONFLICTING} conflicting` : '',
    c.REPEATED ? `${c.REPEATED} repeated` : '',
  ].filter(Boolean).join(` ${G.middot} `);
}

export function recordsLine(u: StatementUpload): string {
  const r = u.records;
  if (r.total === 0) return 'no record checked';
  return [`${r.matched} matched`, r.mismatch ? `${r.mismatch} mismatch` : '',
    r.pending ? `${r.pending} pending` : '', r.on_hold ? `${r.on_hold} on hold` : '']
    .filter(Boolean).join(` ${G.middot} `);
}

/** "What it read": one sentence, then the record line. */
export function whatItRead(u: StatementUpload): [string, string] {
  const c = u.row_counts;
  const parts = [
    `${n(u.rows, 'statement row', 'statement rows')} read from ${n(u.files.length || 1, 'file', 'files')}.`,
    `${c.MATCHED} matched a record.`,
    c.NO_RECORD ? `${c.NO_RECORD} matched no record.` : '',
    c.UNREAD ? `${c.UNREAD} could not be read.` : '',
    c.TOTAL_LINE ? `${c.TOTAL_LINE} ${c.TOTAL_LINE === 1 ? 'is a' : 'are'} total or note line${c.TOTAL_LINE === 1 ? '' : 's'}.` : '',
    c.CONFLICTING ? `${c.CONFLICTING} conflict.` : '',
    c.REPEATED ? `${c.REPEATED} ${c.REPEATED === 1 ? 'repeats' : 'repeat'} another row.` : '',
  ].filter(Boolean).join(' ');
  const r = u.records;
  const recs = `Records checked: ${r.matched} matched, ${r.mismatch} mismatch, `
    + `${r.pending} pending, ${r.on_hold} on hold.`;
  return [parts, recs];
}

/** The segment the drawer opens on. */
export function defaultFilter(u: StatementUpload): RowResult | 'ALL' {
  const c = u.row_counts;
  if (u.result === 'NOTHING_READ') return c.UNREAD ? 'UNREAD' : 'TOTAL_LINE';
  for (const k of ['UNREAD', 'CONFLICTING', 'REPEATED', 'NO_RECORD'] as RowResult[]) {
    if (c[k] > 0) return k;
  }
  return 'ALL';
}

/** The loud (or all-clear) notice under "What it read", or null. */
export function uploadNotice(u: StatementUpload): { loud: boolean; text: string } | null {
  const c = u.row_counts;
  if (u.result === 'FAILED') {
    return { loud: true, text: `${u.notes || 'The upload failed.'} Nothing was reconciled by this upload.` };
  }
  if (u.result === 'NOTHING_READ') {
    const held = u.records.on_hold
      ? ` Records were still checked, so ${n(u.records.on_hold, 'hold was', 'holds were')} carried again.` : '';
    return { loud: true, text: 'No row of this upload could be read: every row has no policy number '
      + 'or a value that could not be read. Check that these are the right insurer\'s files and the '
      + `right layout.${held}` };
  }
  if (u.kind === 'statement' && u.rows > 0
      && c.UNREAD + c.CONFLICTING + c.REPEATED + c.NO_RECORD === 0) {
    const tl = c.TOTAL_LINE ? `, ${n(c.TOTAL_LINE, 'is a total line', 'are total lines')}` : '';
    return { loud: false, text: `All ${u.rows} rows were used: ${c.MATCHED} matched a record${tl}.` };
  }
  return null;
}

export function noStatementSentence(d: NonNullable<StatementUploadDetail['no_statement']>,
  monthLong: string): string {
  const note = d.note ? `: '${d.note}'` : '';
  const rel = d.released ? `; ${d.released} ${d.released === 1 ? 'has' : 'have'} since been released by Finance` : '';
  return `No statement was received from ${d.insurer} for ${monthLong}. Recorded by `
    + `${d.by || 'an unknown user'} on ${dateTimeLabel(d.at)}${note}. `
    + `${n(d.held, 'record was', 'records were')} put on hold${rel}.`;
}

// ---- STMT-WITHDRAW-1 ------------------------------------------------------

export function uploaderLine(o: { by_you: boolean; uploaded_by: string; uploaded_at: string }): string {
  const when = dateTimeLabel(o.uploaded_at);
  if (o.by_you) return `You uploaded this on ${when}.`;
  return `Uploaded by ${o.uploaded_by || 'a script'} on ${when}.`;
}

export const ROLE_LINE = 'The person who uploaded this, or Finance, can withdraw it.';

/** "What happens", sentence by sentence. */
export function whatHappens(o: UploadWithdrawOutlook): string[] {
  if (o.kind === 'no_statement') {
    return [`The ${n(o.records, 'record', 'records')} it put on hold go back to 'not checked `
      + "against a statement'. Their partners cannot be paid until a statement is uploaded or "
      + 'no statement is recorded again.'];
  }
  if (o.records === 0) {
    return [`This upload ${o.status === 'FAILED' ? 'failed and ' : ''}checked no record. Its `
      + `${n(o.rows, 'statement row', 'statement rows')} will be removed.`];
  }
  const out = [`${n(o.rows, 'statement row', 'statement rows')} from `
    + `${n(o.files, 'file', 'files')} will be removed.`];
  const parts = [
    o.back_to_unchecked ? `${o.back_to_unchecked} go back to 'not checked against a statement'` : '',
    o.back_to_earlier_hold ? `${o.back_to_earlier_hold} get back the hold they had before` : '',
    o.back_to_earlier_match ? `${o.back_to_earlier_match} get back the result they had before` : '',
    o.later_upload_stands ? `${o.later_upload_stands} keep the result of a later upload this month` : '',
  ].filter(Boolean);
  const joined = parts.length > 1
    ? `${parts.slice(0, -1).join(', ')}, and ${parts[parts.length - 1]}` : parts[0];
  out.push(`Of the ${n(o.records, 'record', 'records')} it checked: ${joined}.`);
  out.push(o.commission_restored
    ? `The insurer commission it recorded on ${n(o.commission_restored, 'record is', 'records is')} `
      + 'put back as it was. No payout figure changes.'
    : 'No payout figure changes.');
  out.push('This cannot be undone on the screen - the audit record keeps every count, every '
    + 'record it touched and your reason.');
  return out;
}

export function withdrawReasonError(reason: string, attempted: boolean,
  kind: 'statement' | 'no_statement'): string | null {
  if (!attempted || reason.trim() !== '') return null;
  return kind === 'no_statement' ? 'Say why this record is withdrawn.'
    : 'Say why this upload is withdrawn.';
}

export function withdrawnFlash(r: UploadWithdrawResult, insurer: string): string {
  const back = r.records;
  if (r.kind === 'no_statement') {
    return `Withdrew the no-statement record for ${insurer}: `
      + `${n(back.back_to_unchecked + back.back_to_earlier_hold + back.back_to_earlier_match,
        'record is', 'records are')} not checked against a statement again.`;
  }
  const bits = [`${n(r.rows, 'statement row', 'statement rows')} removed`];
  if (back.back_to_unchecked) bits.push(`${n(back.back_to_unchecked, 'record is', 'records are')} not checked against a statement again`);
  if (back.back_to_earlier_hold) bits.push(`${back.back_to_earlier_hold} ${back.back_to_earlier_hold === 1 ? 'is' : 'are'} back on ${back.back_to_earlier_hold === 1 ? 'its' : 'their'} earlier hold`);
  return `Withdrew ${r.original_filename}: ${bits.join('; ')}. The audit record keeps the counts `
    + 'and your reason.';
}
