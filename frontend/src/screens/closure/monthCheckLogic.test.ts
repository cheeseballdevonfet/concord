import { describe, expect, it } from 'vitest';
import type { MonthCheck } from '../../api/types';
import { monthWarning, wrongMonthFlash } from './monthCheckLogic';

function check(patch: Partial<MonthCheck>): MonthCheck {
  return {
    in_month: 0, earlier: 0, later: 0, undated: 0, later_months: [],
    ...patch,
  };
}

describe('monthWarning', () => {
  it('says nothing for a file in its own month', () => {
    expect(monthWarning(check({ in_month: 169, earlier: 21, undated: 5 }),
      '2026-07-01')).toBeNull();
  });

  it('says nothing before the server has answered', () => {
    expect(monthWarning(undefined, '2026-07-01')).toBeNull();
    expect(monthWarning(null, '2026-07-01')).toBeNull();
  });

  it('names the month a misfiled file belongs to (the 2026-10-06 upload)',
    () => {
      const w = monthWarning(check({
        in_month: 33, earlier: 6, later: 306, undated: 5,
        later_months: [{ month: '2026-08-01', rows: 306 }],
      }), '2026-07-01');
      expect(w?.tone).toBe('bad');
      expect(w?.title).toBe('306 of 345 rows with a date were issued after '
        + 'July 2026 ended - held, not loaded');
      expect(w?.text).toBe("This looks like August 2026's file. Choose "
        + 'August 2026 at the top of the screen and upload it there.');
    });

  it('lists the months when a misfiled file spans more than one', () => {
    const w = monthWarning(check({
      in_month: 2, later: 4,
      later_months: [{ month: '2026-08-01', rows: 3 },
        { month: '2026-09-01', rows: 1 }],
    }), '2026-07-01');
    expect(w?.tone).toBe('bad');
    // the file of the month MOST of those rows are dated in
    expect(w?.text).toBe("This looks like August 2026's file (August 2026: "
      + '3 rows, September 2026: 1 row). Choose August 2026 at the top of '
      + 'the screen and upload it there.');
  });

  it('reads the real misfiled upload: 300 August rows and 6 September', () => {
    const w = monthWarning(check({
      in_month: 33, earlier: 6, later: 306, undated: 5,
      later_months: [{ month: '2026-08-01', rows: 300 },
        { month: '2026-09-01', rows: 6 }],
    }), '2026-07-01');
    expect(w?.tone).toBe('bad');
    expect(w?.text).toContain("This looks like August 2026's file");
    expect(w?.text).toContain('Choose August 2026 at the top of the screen');
  });

  it('does not call the file misfiled over a few stray rows (the real '
    + 'August file: six rows dated 1 September)', () => {
    const w = monthWarning(check({
      in_month: 300, earlier: 39, later: 6, undated: 5,
      later_months: [{ month: '2026-09-01', rows: 6 }],
    }), '2026-08-01');
    expect(w?.tone).toBe('hold');
    expect(w?.title).toBe('6 of 345 rows with a date were issued after '
      + 'August 2026 ended - held, not loaded');
    expect(w?.text).toBe('The rest of the file is in its month. If these '
      + "dates are right, load those rows with September 2026's file; if a "
      + 'date is wrong, correct it in the file and upload again.');
    expect(w?.text).not.toContain('looks like');
  });

  it('names each month when the stray rows span more than one', () => {
    const w = monthWarning(check({
      in_month: 50, later: 3,
      later_months: [{ month: '2026-09-01', rows: 2 },
        { month: '2027-08-01', rows: 1 }],
    }), '2026-08-01');
    expect(w?.tone).toBe('hold');
    expect(w?.text).toContain("their own months' files (September 2026: "
      + '2 rows, August 2027: 1 row)');
  });

  it('half the file is not most of it', () => {
    const w = monthWarning(check({
      in_month: 5, later: 5,
      later_months: [{ month: '2026-08-01', rows: 5 }],
    }), '2026-07-01');
    expect(w?.tone).toBe('hold');
  });

  it('keeps one row singular', () => {
    const w = monthWarning(check({
      later: 1, later_months: [{ month: '2027-01-01', rows: 1 }],
    }), '2026-12-01');
    expect(w?.tone).toBe('bad');
    expect(w?.title).toBe('1 of 1 row with a date was issued after '
      + 'December 2026 ended - held, not loaded');
    expect(w?.text).toContain("January 2027's file");
  });

  it('cautions, without holding, when nothing is in the month at all', () => {
    const w = monthWarning(check({ earlier: 190, undated: 3 }), '2026-08-01');
    expect(w?.tone).toBe('hold');
    expect(w?.title).toBe('No policy in this file was issued in August 2026');
    expect(w?.text).toContain('All 190 rows with a date are from earlier');
    expect(w?.text).toContain('do not consolidate');
  });

  it('does not caution a file with only undated rows', () => {
    expect(monthWarning(check({ undated: 4 }), '2026-08-01')).toBeNull();
  });
});

describe('wrongMonthFlash', () => {
  const misfiled = check({
    in_month: 33, earlier: 6, later: 306, undated: 5,
    later_months: [{ month: '2026-08-01', rows: 306 }],
  });

  it('leads the top message with the wrong month', () => {
    expect(wrongMonthFlash(misfiled, '2026-07-01', 'august.xlsx')).toBe(
      'august.xlsx is in the wrong month: 306 of 345 rows with a date were '
      + 'issued after July 2026 ended - held, not loaded. This looks like '
      + "August 2026's file. Choose August 2026 at the top of the screen "
      + 'and upload it there.');
  });

  it('names the workbook when the filename was not kept', () => {
    expect(wrongMonthFlash(misfiled, '2026-07-01', ''))
      .toContain('The workbook is in the wrong month');
  });

  it('leaves the usual message alone for a few stray rows', () => {
    expect(wrongMonthFlash(check({
      in_month: 300, earlier: 39, later: 6,
      later_months: [{ month: '2026-09-01', rows: 6 }],
    }), '2026-08-01', 'august.xlsx')).toBeNull();
  });

  it('leaves it alone for a file in its month, and before any answer', () => {
    expect(wrongMonthFlash(check({ in_month: 10 }), '2026-07-01', 'a.xlsx'))
      .toBeNull();
    expect(wrongMonthFlash(undefined, '2026-07-01', 'a.xlsx')).toBeNull();
  });
});
