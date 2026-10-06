import { describe, expect, it } from 'vitest';
import type { CalcRunSummary } from '../../api/types';
import { confirmSentence, emptySheetNextStep, runFlash, skipClause } from './runLogic';

function summary(patch: Partial<CalcRunSummary> = {}): CalcRunSummary {
  return {
    cycle: '2026-07',
    scope: 0,
    computed: 0,
    calculated: 0,
    held: 0,
    created: 0,
    to_hold: 0,
    to_calculated: 0,
    unchanged: 0,
    recon_stale: 0,
    zero_held: 0,
    zero_held_ids: [],
    zero_premium_held: 0,
    zero_premium_held_ids: [],
    twin_premium_held: 0,
    twin_premium_held_ids: [],
    remark_held: 0,
    remark_held_ids: [],
    multi_year_held: 0,
    multi_year_held_ids: [],
    cancelled_held: 0,
    cancelled_held_ids: [],
    pa_row_held: 0,
    pa_row_held_ids: [],
    skipped_total: 0,
    skipped: {},
    skipped_ids: {},
    ...patch,
  };
}

describe('runLogic', () => {
  it('reads a clean run as ok-toned', () => {
    const flash = runFlash(summary({
      scope: 4, computed: 4, calculated: 4, created: 4,
    }));
    expect(flash.tone).toBe('ok');
    expect(flash.text).toContain('4 policies calculated');
    expect(flash.text).toContain('2026-07');
  });

  it('turns amber when anything is on hold and says so', () => {
    const flash = runFlash(summary({
      scope: 5, computed: 5, calculated: 3, held: 2, created: 5,
    }));
    expect(flash.tone).toBe('warn');
    expect(flash.text).toContain('2 on hold with a reason');
  });

  it('names every skip reason in human words', () => {
    const clause = skipClause(summary({
      skipped_total: 4,
      skipped: { approved: 2, rejected: 1, batched: 1 },
    }));
    expect(clause).toContain('4 records left untouched');
    expect(clause).toContain('2 already approved');
    expect(clause).toContain('1 rejected');
    expect(clause).toContain('1 already in a payout batch');
  });

  it('surfaces an unknown server skip reason instead of dropping it', () => {
    const clause = skipClause(summary({
      skipped_total: 1, skipped: { some_new_reason: 1 },
    }));
    expect(clause).toContain('some_new_reason');
  });

  it('omits the skip clause entirely when nothing was skipped', () => {
    expect(skipClause(summary({ skipped: {}, skipped_total: 0 }))).toBe('');
    expect(runFlash(summary({ computed: 1, calculated: 1 })).text)
      .not.toContain('untouched');
  });

  it('prompts a re-reconcile when items were superseded', () => {
    const flash = runFlash(summary({
      computed: 2, calculated: 2, recon_stale: 2,
    }));
    expect(flash.tone).toBe('warn');
    expect(flash.text).toContain('re-run reconciliation');
  });

  it('reports movement in both directions', () => {
    const flash = runFlash(summary({
      computed: 3, calculated: 2, held: 1, to_hold: 1, to_calculated: 2,
    }));
    expect(flash.text).toContain('2 moved off hold');
    expect(flash.text).toContain('1 moved to hold');
  });

  it('singularises one record', () => {
    expect(runFlash(summary({ computed: 1, calculated: 1 })).text)
      .toContain('1 policy calculated');
    expect(skipClause(summary({ skipped_total: 1, skipped: { approved: 1 } })))
      .toContain('1 record left untouched');
  });

  it('states the protection promise in the confirm sentence', () => {
    const text = confirmSentence('2026-07', 12);
    expect(text).toContain('12 policies');
    expect(text).toContain('2026-07');
    expect(text).toContain('never touched');
  });
});

describe('a month run for the first time', () => {
  it('the confirm does not say 0 policies', () => {
    const text = confirmSentence('2026-08', 0);
    expect(text).not.toContain('0 polic');
    expect(text).toContain('every policy consolidated into 2026-08');
    expect(text).toContain('first run for the month');
    expect(text).toContain('never touched');
    // With records on the sheet it still counts them.
    expect(confirmSentence('2026-07', 12)).toContain('12 policies');
  });
  it('the empty sheet says who runs the calculation', () => {
    expect(emptySheetNextStep(true)).toContain('then calculate');
    const ops = emptySheetNextStep(false);
    expect(ops).toContain('Finance or Admin');
    expect(ops).toContain('not offered to your role');
    expect(ops).not.toContain('then calculate.');
  });
});
