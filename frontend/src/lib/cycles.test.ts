import { describe, expect, it } from 'vitest';
import { currentCycle, cycleLabelLong, cycleToDate, isCycle, openingCycle,
         previousCycle, recentCycles, selectorCycles } from './cycles';

// AUD-E2E-008 (CYCLE-1): with the anchor pinned to 2026-07 and fwd=1, the
// selector's range ended at 2026-08 FOREVER - from 1 September a user could
// not reach the month they were living in without a code change. The
// range's top now always extends to the machine's real current month.
// The reachability tests below keep that July anchor on purpose.
const JULY = '2026-07';

describe('currentCycle', () => {
  it('formats with a padded month', () => {
    expect(currentCycle(new Date(2026, 8, 15))).toBe('2026-09');
    expect(currentCycle(new Date(2026, 11, 31))).toBe('2026-12');
    expect(currentCycle(new Date(2027, 0, 1))).toBe('2027-01');
  });
});

describe('recentCycles', () => {
  it('reaches September 2026 on 1 September (the AUD-E2E-008 defect)', () => {
    const cycles = recentCycles(JULY, 5, 1, new Date(2026, 8, 1));
    expect(cycles[0]).toBe('2026-09');
    expect(cycles).toContain('2026-08');
    expect(cycles).toContain(JULY);
  });

  it('is unchanged while the current month is inside the old window', () => {
    // On 31 August the old code produced exactly this list; the fix must
    // be byte-identical there - reachability only ever ADDS months.
    const cycles = recentCycles(JULY, 5, 1, new Date(2026, 7, 31));
    expect(cycles).toEqual(['2026-08', '2026-07', '2026-06', '2026-05',
                            '2026-04', '2026-03', '2026-02']);
  });

  it('still reaches the anchor window across a year boundary', () => {
    const cycles = recentCycles(JULY, 5, 1, new Date(2027, 0, 10));
    expect(cycles[0]).toBe('2027-01');
    expect(cycles).toContain('2026-12');
    expect(cycles).toContain('2026-07');
    expect(cycles[cycles.length - 1]).toBe('2026-02');
  });

  it('descends with no gaps and no duplicates', () => {
    const cycles = recentCycles(JULY, 5, 1, new Date(2026, 8, 15));
    expect(new Set(cycles).size).toBe(cycles.length);
    for (let i = 1; i < cycles.length; i++) {
      const [py, pm] = cycles[i - 1].split('-').map(Number);
      const [cy, cm] = cycles[i].split('-').map(Number);
      expect(py * 12 + pm - (cy * 12 + cm)).toBe(1);
    }
  });
});

// OPEN-ON-MONTH-1: the app opened on July 2026 on every visit, so users
// working October had to switch on every screen (and one upload landed in
// July by mistake). It now opens on the server's newest month with a book.
describe('openingCycle', () => {
  const DEC_7 = new Date(2026, 11, 7);

  it('opens on the newest month with a book, not July', () => {
    expect(openingCycle('2026-10', DEC_7)).toBe('2026-10');
  });

  it('opens on last month when there is no book yet', () => {
    expect(openingCycle(null, DEC_7)).toBe('2026-11');
  });

  it('opens on last month across a year boundary', () => {
    expect(openingCycle(null, new Date(2027, 0, 3))).toBe('2026-12');
  });

  it('never trusts an answer that is not a cycle', () => {
    for (const bad of [undefined, '', '2026-13', '2026-1', 'Oct 2026', 202610]) {
      expect(openingCycle(bad, DEC_7)).toBe('2026-11');
    }
  });
});

describe('previousCycle / isCycle', () => {
  it('steps back one month', () => {
    expect(previousCycle(new Date(2026, 9, 31))).toBe('2026-09');
    expect(previousCycle(new Date(2027, 0, 1))).toBe('2026-12');
  });

  it('accepts only YYYY-MM', () => {
    expect(isCycle('2026-10')).toBe(true);
    expect(isCycle('2026-00')).toBe(false);
    expect(isCycle('2026-10-01')).toBe(false);
    expect(isCycle(null)).toBe(false);
  });
});

describe('selectorCycles', () => {
  const DEC_7 = new Date(2026, 11, 7);

  it('holds the opening month, the current month and a year back', () => {
    const cycles = selectorCycles('2026-10', [], DEC_7);
    expect(cycles[0]).toBe('2026-12');
    expect(cycles).toContain('2026-10');
    expect(cycles).toContain(JULY);
    expect(cycles).toContain('2026-02'); // the old window's floor stays
    expect(cycles[cycles.length - 1]).toBe('2025-10');
  });

  it('keeps every month with a book in reach, however old', () => {
    const cycles = selectorCycles('2026-10', ['2026-10', '2024-04'], DEC_7);
    expect(cycles).toContain('2024-04');
    expect(cycles[cycles.length - 1]).toBe('2024-04');
  });

  it('lists a future book month so it can be found', () => {
    const cycles = selectorCycles('2026-10', ['2027-03', '2026-10'], DEC_7);
    expect(cycles[0]).toBe('2027-03');
  });

  it('is newest first, each month once, cycles only', () => {
    const cycles = selectorCycles('2026-10',
                                  ['2026-10', '2026-07', 'junk', null], DEC_7);
    expect(new Set(cycles).size).toBe(cycles.length);
    expect(cycles.every(isCycle)).toBe(true);
    expect([...cycles].sort().reverse()).toEqual(cycles);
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
