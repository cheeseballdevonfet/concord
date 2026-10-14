import { describe, expect, it } from 'vitest';
import type { HoldConfirmOption, HoldConfirmOutlook } from '../../api/types';
import {
  cleanReason, openOptions, reasonError, recordedLines, termError,
} from './holdConfirmLogic';

const NIL: HoldConfirmOption = {
  kind: 'nil', button: 'Confirm nil', title: 'Confirm that this policy pays nothing',
  facts: [{ label: 'Net premium', amount: '0.00' }],
  consequence: 'Concord records that nothing is due.', warning: 'Confirm only when ...',
};
const OD: HoldConfirmOption = {
  kind: 'od_base', button: 'Pay on this OD', title: 'Confirm the OD amount as the base',
  facts: [{ label: 'OD amount', amount: '3892.00' }, { label: 'Net premium', amount: '3298.00' }],
  consequence: 'Concord pays on the OD.', warning: 'Usually includes GST.',
};

function outlook(over: Partial<HoldConfirmOutlook> = {}): HoldConfirmOutlook {
  return { can_confirm: true, options: [NIL, OD], recorded: [],
    min_reason: 10, max_reason: 300, ...over };
}

describe('the reason', () => {
  it('is read the way the server reads it', () => {
    expect(cleanReason('  paid   in\n2025  ')).toBe('paid in 2025');
  });
  it('must be given', () => {
    expect(reasonError('   ', 10, 300)).toMatch(/Give the reason/);
  });
  it('must say something', () => {
    expect(reasonError('ok', 10, 300)).toMatch(/at least 10/);
    expect(reasonError('o   k', 10, 300)).toMatch(/at least 10/);
  });
  it('has a ceiling', () => {
    expect(reasonError('x'.repeat(301), 10, 300)).toMatch(/300/);
  });
  it('passes when it is a real sentence', () => {
    expect(reasonError('Multi-year renewal, paid in 2025', 10, 300)).toBeNull();
  });
});

describe('what is on offer', () => {
  it('is nothing outside the money tier', () => {
    expect(openOptions(outlook({ can_confirm: false }), [])).toEqual([]);
    expect(openOptions(null, [])).toEqual([]);
    expect(openOptions(undefined, [])).toEqual([]);
  });
  it('is the server list', () => {
    expect(openOptions(outlook(), []).map((o) => o.kind)).toEqual(['nil', 'od_base']);
  });
  it('drops what was just confirmed here', () => {
    expect(openOptions(outlook(), ['nil']).map((o) => o.kind)).toEqual(['od_base']);
  });
});

describe('what is already confirmed', () => {
  it('is the server lines, then this drawer own line', () => {
    expect(recordedLines(outlook({ recorded: ['Nil confirmed.'] }), 'Recorded.'))
      .toEqual(['Nil confirmed.', 'Recorded.']);
  });
  it('is empty when nothing was confirmed', () => {
    expect(recordedLines(outlook(), null)).toEqual([]);
    expect(recordedLines(null, null)).toEqual([]);
  });
});

describe('MY-1: the policy term', () => {
  it('must be given, whole and in range', () => {
    expect(termError('', 2, 10)).toMatch(/Give the policy term/);
    expect(termError('2.5', 2, 10)).toMatch(/Whole years/);
    expect(termError('three', 2, 10)).toMatch(/Whole years/);
    expect(termError('1', 2, 10)).toBe('Between 2 and 10 years.');
    expect(termError('11', 2, 10)).toBe('Between 2 and 10 years.');
  });
  it('accepts a whole number of years in range', () => {
    expect(termError(' 3 ', 2, 10)).toBeNull();
    expect(termError('10', 2, 10)).toBeNull();
  });
});
