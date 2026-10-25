import { describe, expect, it } from 'vitest';
import type { ReconUploadResponse } from '../../api/types';
import { importSummary } from './importSummary';

function resp(mis: Partial<ReconUploadResponse['mis_counts']>,
  report: Partial<ReconUploadResponse['report']> = {},
  errors?: ReconUploadResponse['mis_errors']): ReconUploadResponse {
  const m = { MATCHED: 0, UNMATCHED: 0, AMBIGUOUS: 0, ERROR: 0, DUPLICATE: 0, ...mis };
  const total = m.MATCHED + m.UNMATCHED + m.AMBIGUOUS + m.ERROR + m.DUPLICATE;
  return {
    id: 1, cycle_month: '2026-09-01', status: 'RECONCILED',
    original_filename: 'abhi sep.xlsx', notes: '', created_at: '',
    mis_counts: { ...m, total },
    item_counts: { MATCHED: 0, MISMATCH: 0, NOT_FOUND: 0, total: 0, on_hold: 0 },
    report: { matched: 0, mismatch: 0, not_found: 0, on_hold: 0, total: 0, ...report },
    mis_errors: errors,
  } as ReconUploadResponse;
}

describe('importSummary', () => {
  it('reads a clean import as ok and counts every statement row', () => {
    const s = importSummary(resp({ MATCHED: 4, UNMATCHED: 2 },
      { matched: 4, total: 4 }, { no_policy_no: 0, other: 0 }));
    expect(s.tone).toBe('ok');
    expect(s.text).toContain('6 statement rows: 4 matched a policy, 2 not in Concord');
    expect(s.text).not.toContain('could not be read');
  });

  it('keeps a total line plain - it is not an unread row', () => {
    // The July ABHI shape: 4 matched + 1 line with no policy number.
    const s = importSummary(resp({ MATCHED: 4, ERROR: 1 }, { matched: 4 },
      { no_policy_no: 1, other: 0 }));
    expect(s.tone).toBe('ok');
    expect(s.text).toContain('1 with no policy number (total or note line)');
    expect(s.text).not.toContain('could not be read');
  });

  it('never reads an import where no row could be read as a clean one', () => {
    // The 2026-10-21 shape: every row an ERROR, 14 carried holds re-held.
    const s = importSummary(resp({ ERROR: 679 },
      { mismatch: 9, not_found: 5, on_hold: 14, total: 14 },
      { no_policy_no: 679, other: 0 }));
    expect(s.tone).toBe('warn');
    expect(s.text).toContain('No row could be read');
  });

  it('turns red for values that could not be read', () => {
    const s = importSummary(resp({ MATCHED: 10, ERROR: 3 }, {},
      { no_policy_no: 1, other: 2 }));
    expect(s.tone).toBe('warn');
    expect(s.text).toContain('2 could not be read');
    expect(s.text).toContain('were not reconciled');
    expect(s.text).not.toContain('No row could be read');
  });

  it('counts every error as unread when the server sends no split', () => {
    const s = importSummary(resp({ MATCHED: 10, ERROR: 2 }));
    expect(s.tone).toBe('warn');
    expect(s.text).toContain('2 could not be read');
  });

  it('lists conflicting and repeated rows', () => {
    const s = importSummary(resp({ MATCHED: 3, AMBIGUOUS: 2, DUPLICATE: 1 }, {},
      { no_policy_no: 0, other: 0 }));
    expect(s.text).toContain('2 conflicting');
    expect(s.text).toContain('1 repeated');
  });
});
