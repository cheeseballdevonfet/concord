import { describe, expect, it } from 'vitest';
import { buildDiff } from './beforeAfter';

describe('buildDiff', () => {
  it('emits only the CHANGED keys, labelled', () => {
    const rows = buildDiff(
      { status: 'CALCULATED', current_step: 'REVIEW' },
      { status: 'CALCULATED', current_step: 'OPERATIONS' },
    );
    expect(rows).toEqual([
      { key: 'Step', before: 'REVIEW', after: 'OPERATIONS' },
    ]);
  });

  it('renders a null/absent side as "(none)"', () => {
    const rows = buildDiff(
      { current_step: null },
      { current_step: 'OPERATIONS' },
    );
    expect(rows).toEqual([
      { key: 'Step', before: '(none)', after: 'OPERATIONS' },
    ]);
  });

  it('flattens a nested EDIT fields snapshot and renders money VERBATIM', () => {
    const rows = buildDiff(
      { status: 'CALCULATED', current_step: 'RELEASE',
        fields: { tds_amount: '410.38', net_payable: '23802.04' } },
      { status: 'CALCULATED', current_step: 'RELEASE',
        fields: { tds_amount: '460.38', net_payable: '23752.04' } },
    );
    expect(rows).toEqual([
      { key: 'TDS amount', before: '410.38', after: '460.38' },
      { key: 'Net payable', before: '23802.04', after: '23752.04' },
    ]);
  });

  it('returns no rows when nothing changed or both sides are null', () => {
    expect(buildDiff({ status: 'CALCULATED' }, { status: 'CALCULATED' }))
      .toEqual([]);
    expect(buildDiff(null, null)).toEqual([]);
  });

  it('keeps an unknown key as its own label (never a guessed one)', () => {
    const rows = buildDiff({ foo_bar: '1' }, { foo_bar: '2' });
    expect(rows).toEqual([{ key: 'foo_bar', before: '1', after: '2' }]);
  });
});
