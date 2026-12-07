import { describe, expect, it } from 'vitest';
import type { TrackerCell, TrackerMonth } from '../../api/types';
import { cellSub, columnCount, othersLine, popoverText, summaryLine } from './trackerLogic';

function cell(p: Partial<TrackerCell>): TrackerCell {
  return {
    month: '2026-09', state: 'NONE', policies: 0, files: 0, rows_read: 0,
    rows_matched: 0, last_upload_at: null, last_upload_by: '', last_run_id: null,
    no_statement: null, ...p,
  };
}
const month = (p: Partial<TrackerMonth>): TrackerMonth => ({
  month: '2026-09', consolidated: true, uploaded: 0, pending: 0, no_statement: 0, ...p,
});

describe('trackerLogic', () => {
  it('describes an uploaded cell by its files and latest date', () => {
    const c = cell({ state: 'UPLOADED', files: 2, rows_read: 312, rows_matched: 18,
      last_upload_at: '2026-10-21T16:42:00Z', last_upload_by: 'Asha Kulkarni' });
    expect(cellSub(c)).toBe('2 files \u00b7 21 Oct');
    expect(popoverText(c)).toBe('2 statement files read, last on 21 Oct 2026 by '
      + 'Asha Kulkarni. 312 rows read, 18 matched a record.');
  });

  it('dates an upload and a no-statement record by the India day', () => {
    // UPLOAD-TIME-UTC-1: 19:00 UTC on 21 Oct is 00:30 on 22 Oct in India.
    const up = cell({ state: 'UPLOADED', files: 1, rows_read: 5, rows_matched: 5,
      last_upload_at: '2026-10-21T19:00:00Z', last_upload_by: 'Asha Kulkarni' });
    expect(cellSub(up)).toBe('1 file \u00b7 22 Oct');
    expect(popoverText(up)).toContain('last on 22 Oct 2026 by Asha Kulkarni');
    const ns = cell({ state: 'PENDING', policies: 2, no_statement: {
      at: '2026-10-24T20:15:00Z', by: 'Asha Kulkarni', note: '', held: 2 } });
    expect(cellSub(ns)).toBe('No statement recorded \u00b7 25 Oct');
    expect(popoverText(ns)).toContain('No statement recorded on 25 Oct 2026');
  });

  it('describes a pending cell by its policies', () => {
    const c = cell({ state: 'PENDING', policies: 9 });
    expect(cellSub(c)).toBe('9 policies');
    expect(popoverText(c)).toBe('9 policies, no statement uploaded yet.');
    expect(cellSub(cell({ state: 'PENDING', policies: 1 }))).toBe('1 policy');
  });

  it('keeps a no-statement record a line under pending', () => {
    const c = cell({ state: 'PENDING', policies: 7, no_statement: {
      at: '2026-10-24T11:05:00Z', by: 'Asha Kulkarni', note: 'chased the insurer', held: 7 } });
    expect(cellSub(c)).toBe('No statement recorded \u00b7 24 Oct');
    expect(popoverText(c)).toBe("No statement recorded on 24 Oct 2026 by Asha Kulkarni: "
      + "'chased the insurer'. 7 records on hold until it comes or Finance releases them.");
  });

  it('gives no business and not-known-yet a reason, never a status', () => {
    expect(cellSub(cell({ state: 'NONE' }))).toBe('no policy');
    expect(cellSub(cell({ state: 'UNKNOWN', policies: null }))).toBe('policy file not consolidated');
  });

  it('counts a month, and says when pending cannot be known', () => {
    expect(columnCount(month({ uploaded: 8, pending: 3 }))).toBe('8 of 11 in');
    expect(columnCount(month({ consolidated: false, uploaded: 4 }))).toBe('pending not known');
  });

  it('writes the summary line for the chosen month', () => {
    expect(summaryLine(month({ uploaded: 8, pending: 3, no_statement: 1 }), 'September 2026'))
      .toBe('September 2026: 8 uploaded, 3 pending, 1 of them recorded as no statement.');
    expect(summaryLine(month({ uploaded: 0, pending: 11 }), 'October 2026'))
      .toBe('October 2026: 0 uploaded, 11 pending.');
    expect(summaryLine(month({ consolidated: false, uploaded: 4 }), 'September 2026'))
      .toBe('September 2026: 4 uploaded; pending not known - the September policy file '
        + 'is not consolidated yet.');
  });

  it('says how many insurers were left out', () => {
    expect(othersLine(13)).toBe('13 other insurers in the master had no policy and no '
      + 'statement in these months.');
    expect(othersLine(0)).toBe('');
  });
});
