import { describe, expect, it } from 'vitest';
import { DEFAULT_CYCLE, currentCycle, cycleLabelLong, cycleToDate,
         recentCycles } from './cycles';

// AUD-E2E-008 (CYCLE-1): with DEFAULT_CYCLE pinned to 2026-07 and fwd=1,
// the selector's range ended at 2026-08 FOREVER - from 1 September a user
// could not reach the month they were living in without a code change.
// The range's top now always extends to the machine's real current month.
// The DEFAULT stays pinned to the data-bearing cycle on purpose (which
// cycle a screen OPENS on mid-ingest is a parked product decision); these
// tests pin reachability, not the default.

describe('currentCycle', () => {
  it('formats with a padded month', () => {
    expect(currentCycle(new Date(2026, 8, 15))).toBe('2026-09');
    expect(currentCycle(new Date(2026, 11, 31))).toBe('2026-12');
    expect(currentCycle(new Date(2027, 0, 1))).toBe('2027-01');
  });
});

describe('recentCycles', () => {
  it('reaches September 2026 on 1 September (the AUD-E2E-008 defect)', () => {
    const cycles = recentCycles(DEFAULT_CYCLE, 5, 1, new Date(2026, 8, 1));
    expect(cycles[0]).toBe('2026-09');
    expect(cycles).toContain('2026-08');
    expect(cycles).toContain(DEFAULT_CYCLE);
  });

  it('is unchanged while the current month is inside the old window', () => {
    // On 31 August the old code produced exactly this list; the fix must
    // be byte-identical there - reachability only ever ADDS months.
    const cycles = recentCycles(DEFAULT_CYCLE, 5, 1, new Date(2026, 7, 31));
    expect(cycles).toEqual(['2026-08', '2026-07', '2026-06', '2026-05',
                            '2026-04', '2026-03', '2026-02']);
  });

  it('still reaches the anchor window across a year boundary', () => {
    const cycles = recentCycles(DEFAULT_CYCLE, 5, 1, new Date(2027, 0, 10));
    expect(cycles[0]).toBe('2027-01');
    expect(cycles).toContain('2026-12');
    expect(cycles).toContain('2026-07');
    expect(cycles[cycles.length - 1]).toBe('2026-02');
  });

  it('descends with no gaps and no duplicates', () => {
    const cycles = recentCycles(DEFAULT_CYCLE, 5, 1, new Date(2026, 8, 15));
    expect(new Set(cycles).size).toBe(cycles.length);
    for (let i = 1; i < cycles.length; i++) {
      const [py, pm] = cycles[i - 1].split('-').map(Number);
      const [cy, cm] = cycles[i].split('-').map(Number);
      expect(py * 12 + pm - (cy * 12 + cm)).toBe(1);
    }
  });
});

describe('labels', () => {
  it('renders the full period label', () => {
    expect(cycleLabelLong('2026-09')).toBe('September 2026');
  });

  it('renders the first-of-month ISO date', () => {
    expect(cycleToDate('2026-09')).toBe('2026-09-01');
  });
});
