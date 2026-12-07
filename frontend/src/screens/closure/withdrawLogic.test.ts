import { describe, expect, it } from 'vitest';
import type { RetireOutlook } from '../../api/types';
import {
  reasonError, withdrawFlash, withdrawState, withdrawSummary,
} from './withdrawLogic';

function outlook(patch: Partial<RetireOutlook>): RetireOutlook {
  return { can: true, policies: 0, staged_rows: 0, blockers: [], ...patch };
}

describe('withdrawState', () => {
  it('is hidden for a user the server says may not', () => {
    expect(withdrawState(outlook({ can: false, policies: 3 })))
      .toEqual({ kind: 'hidden' });
    expect(withdrawState(undefined)).toEqual({ kind: 'hidden' });
    expect(withdrawState(null)).toEqual({ kind: 'hidden' });
  });

  it('is ready when nothing stops it', () => {
    expect(withdrawState(outlook({ policies: 152, staged_rows: 350 })))
      .toEqual({
        kind: 'ready',
        summary: '152 policies and 350 staged rows will be removed.',
      });
  });

  it('names the calculated payouts that go, and the next step', () => {
    expect(withdrawState(outlook({
      policies: 261, staged_rows: 375, payouts: 261,
    }))).toEqual({
      kind: 'ready',
      summary: '261 policies, 261 calculated payouts and 375 staged rows '
        + 'will be removed. Run the calculation again after the new file '
        + 'is in.',
    });
  });

  it('is blocked, with the server\'s own sentences, once work is done', () => {
    const s = withdrawState(outlook({
      policies: 3, staged_rows: 3,
      blockers: ['commission record(s) exist on W-1 - money has been '
        + 'computed on these policies.'],
    }));
    expect(s.kind).toBe('blocked');
    if (s.kind === 'blocked') {
      expect(s.blockers).toHaveLength(1);
      expect(s.blockers[0]).toContain('W-1');
      // it is not going anywhere: "would", never "will"
      expect(s.summary).toBe('3 policies and 3 staged rows would be '
        + 'removed.');
    }
    const p = withdrawState(outlook({
      policies: 3, staged_rows: 3, payouts: 2, blockers: ['x'],
    }));
    if (p.kind === 'blocked') {
      // blocked: no "run the calculation again" - nothing is going
      expect(p.summary).toBe('3 policies, 2 calculated payouts and 3 '
        + 'staged rows would be removed.');
    }
  });
});

describe('withdrawSummary', () => {
  it('keeps one of each singular', () => {
    expect(withdrawSummary(outlook({ policies: 1, staged_rows: 1 })))
      .toBe('1 policy and 1 staged row will be removed.');
  });

  it('says so when the upload created no policy', () => {
    expect(withdrawSummary(outlook({ policies: 0, staged_rows: 350 })))
      .toBe('350 staged rows will be removed. No policy was created from '
        + 'this upload.');
  });
});

describe('reasonError', () => {
  it('asks for a reason only after a submit attempt', () => {
    expect(reasonError('', false)).toBeNull();
    expect(reasonError('   ', true)).toBe('Say why this upload is withdrawn.');
    expect(reasonError('wrong month', true)).toBeNull();
  });
});

describe('withdrawFlash', () => {
  it('says what went and that the record is kept', () => {
    expect(withdrawFlash('august.xlsx', 152, 350)).toBe(
      'Withdrew august.xlsx: 152 policies and 350 staged rows removed. '
      + 'The audit record keeps every policy number and the reason.');
  });

  it('counts the calculated payouts that went', () => {
    expect(withdrawFlash('oct.xlsx', 261, 375, 261)).toBe(
      'Withdrew oct.xlsx: 261 policies, 261 calculated payouts and 375 '
      + 'staged rows removed. The audit record keeps every policy number '
      + 'and the reason.');
    expect(withdrawFlash('oct.xlsx', 1, 1, 1)).toBe(
      'Withdrew oct.xlsx: 1 policy, 1 calculated payout and 1 staged row '
      + 'removed. The audit record keeps every policy number and the '
      + 'reason.');
  });

  it('reads right with no policies and no filename', () => {
    expect(withdrawFlash('', 0, 1)).toBe(
      'Withdrew the upload: 1 staged row removed. The audit record keeps '
      + 'every policy number and the reason.');
  });
});
