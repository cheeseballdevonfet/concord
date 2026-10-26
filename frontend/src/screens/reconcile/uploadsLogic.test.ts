import { describe, expect, it } from 'vitest';
import type { StatementUpload, UploadWithdrawOutlook } from '../../api/types';
import {
  defaultFilter, recordsLine, rowProblems, uploadNotice, uploadTitle, uploaderLine,
  whatHappens, whatItRead, withdrawReasonError, withdrawnFlash,
} from './uploadsLogic';

function up(p: Partial<StatementUpload> = {}, counts: Partial<StatementUpload['row_counts']> = {}): StatementUpload {
  return {
    id: 1, month: '2026-09', status: 'RECONCILED', result: 'RECONCILED', kind: 'statement',
    filename: 'a.xlsx; b.xlsx', files: ['a.xlsx', 'b.xlsx'], insurers: ['Bajaj Allianz'],
    uploaded_by: 'Asha Kulkarni', uploaded_at: '2026-10-21T16:42:00Z', notes: '', rows: 0,
    row_counts: { UNREAD: 0, CONFLICTING: 0, REPEATED: 0, NO_RECORD: 0, TOTAL_LINE: 0, MATCHED: 0, ...counts },
    records: { matched: 0, mismatch: 0, pending: 0, on_hold: 0, total: 0 }, ...p,
  };
}

describe('statement uploads wording', () => {
  it('names an upload and its problems', () => {
    const u = up({ rows: 312, records: { matched: 16, mismatch: 3, pending: 2, on_hold: 5, total: 21 } },
      { UNREAD: 4, CONFLICTING: 2, REPEATED: 1, MATCHED: 18, NO_RECORD: 284, TOTAL_LINE: 3 });
    expect(uploadTitle(u)).toBe('2 files');
    expect(rowProblems(u)).toBe('4 not read \u00b7 2 conflicting \u00b7 1 repeated');
    expect(recordsLine(u)).toBe('16 matched \u00b7 3 mismatch \u00b7 2 pending \u00b7 5 on hold');
    expect(whatItRead(u)[0]).toBe('312 statement rows read from 2 files. 18 matched a record. '
      + '284 matched no record. 4 could not be read. 3 are total or note lines. 2 conflict. '
      + '1 repeats another row.');
    expect(whatItRead(u)[1]).toBe('Records checked: 16 matched, 3 mismatch, 2 pending, 5 on hold.');
    expect(defaultFilter(u)).toBe('UNREAD');
    expect(uploadTitle(up({ kind: 'no_statement', files: [], insurers: ['Universal Sompo'] })))
      .toBe('No statement received - Universal Sompo');
  });

  it('is loud when nothing was read, and opens on the total lines', () => {
    const u = up({ result: 'NOTHING_READ', rows: 679,
      records: { matched: 0, mismatch: 9, pending: 5, on_hold: 14, total: 14 } }, { TOTAL_LINE: 679 });
    expect(defaultFilter(u)).toBe('TOTAL_LINE');
    const notice = uploadNotice(u);
    expect(notice?.loud).toBe(true);
    expect(notice?.text).toContain('14 holds were carried again');
  });

  it('says when every row was used', () => {
    const u = up({ files: ['care.xlsx'], rows: 31 }, { MATCHED: 28, TOTAL_LINE: 3 });
    expect(uploadNotice(u)).toEqual({ loud: false,
      text: 'All 31 rows were used: 28 matched a record, 3 are total lines.' });
    expect(defaultFilter(u)).toBe('ALL');
  });

  it('carries a failed upload\'s own sentence', () => {
    const u = up({ result: 'FAILED', status: 'FAILED', notes: 'Failed: 2 of 2 file(s) do not fit.' });
    expect(uploadNotice(u)?.text).toBe('Failed: 2 of 2 file(s) do not fit. Nothing was reconciled by this upload.');
  });
});

function out(p: Partial<UploadWithdrawOutlook>): UploadWithdrawOutlook {
  return {
    id: 1, can: true, uploaded_by: 'Asha Kulkarni', uploaded_at: '2026-10-21T16:42:00Z',
    by_you: false, kind: 'statement', status: 'RECONCILED', month: '2026-09', filename: 'x',
    insurer: '', rows: 0, files: 1, records: 0, back_to_unchecked: 0, back_to_earlier_hold: 0,
    back_to_earlier_match: 0, later_upload_stands: 0, commission_restored: 0, blockers: [], ...p,
  };
}

describe('withdraw wording', () => {
  it('says what withdrawing would do', () => {
    const lines = whatHappens(out({ rows: 312, files: 2, records: 21, back_to_unchecked: 15,
      back_to_earlier_hold: 5, later_upload_stands: 1, commission_restored: 17 }));
    expect(lines[0]).toBe('312 statement rows from 2 files will be removed.');
    expect(lines[1]).toBe("Of the 21 records it checked: 15 go back to 'not checked against a "
      + "statement', 5 get back the hold they had before, and 1 keep the result of a later upload this month.");
    expect(lines[2]).toContain('17 records is put back as it was. No payout figure changes.');
  });

  it('words a failed upload and a no-statement record', () => {
    expect(whatHappens(out({ status: 'FAILED', rows: 0 }))[0])
      .toBe('This upload failed and checked no record. Its 0 statement rows will be removed.');
    expect(whatHappens(out({ kind: 'no_statement', records: 7 }))[0])
      .toContain("The 7 records it put on hold go back to 'not checked against a statement'.");
  });

  it('names the uploader, requires a reason, and words the success', () => {
    expect(uploaderLine(out({ by_you: true }))).toBe('You uploaded this on 21 Oct 2026.');
    expect(uploaderLine(out({}))).toBe('Uploaded by Asha Kulkarni on 21 Oct 2026.');
    expect(withdrawReasonError(' ', true, 'statement')).toBe('Say why this upload is withdrawn.');
    expect(withdrawReasonError('', false, 'statement')).toBeNull();
    expect(withdrawnFlash({ withdrawn: true, run_id: 1, kind: 'statement', original_filename: 'w1.xlsx',
      rows: 312, records: { back_to_unchecked: 15, back_to_earlier_hold: 5, back_to_earlier_match: 0,
        later_upload_stands: 1 } }, '')).toBe('Withdrew w1.xlsx: 312 statement rows removed; 15 records '
      + 'are not checked against a statement again; 5 are back on their earlier hold. The audit record '
      + 'keeps the counts and your reason.');
  });
});
