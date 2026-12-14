import { describe, expect, it } from 'vitest';
import {
  checkValue, conditionTone, conditionWords, conditionsHeld, heldCount,
  lineDropped, lineHeld, lineTone, monthIso, monthValue, productLabel,
  settingsMissing,
} from './volumeSlabsLogic';
import type { Condition, PartnerMonth, Setting, SlabLine } from './volumeSlabsClient';

function line(over: Partial<SlabLine>): SlabLine {
  return {
    product: 'HEALTH', insurer: 'Acme Health', fresh: '250000.00',
    fresh_low: '250000.00', fresh_high: '250000.00', other: '0.00',
    policies: 3, unsure_policies: 0, earned: 'SLAB_2L', earned_label: 'Rs 2 lakh',
    earned_reason: '', paid: 'SLAB_2L', paid_label: 'Rs 2 lakh', paid_reason: '',
    ...over,
  };
}

function setting(over: Partial<Setting>): Setting {
  return { key: 'SLAB_2L_MIN', name: 'Floor', label: 'Floor', unit: 'rupees', value: null, versions: [], ...over };
}

function condition(status: Condition['status']): Condition {
  return { code: 'X', label: 'X', status, detail: '', actual_pct: null, needed_pct: null };
}

describe('conditions', () => {
  it('words and tones every status', () => {
    expect(conditionWords('MET')).toBe('Met');
    expect(conditionWords('NOT_MET')).toBe('Not met');
    expect(conditionWords('UNKNOWN')).toBe('Cannot be checked');
    expect(conditionWords('LEFT_OUT')).toBe('Left out');
    expect(conditionTone('MET')).toBe('ok');
    expect(conditionTone('NOT_MET')).toBe('bad');
    expect(conditionTone('UNKNOWN')).toBe('hold');
    expect(conditionTone('LEFT_OUT')).toBe('none');
  });
  it('a missed or uncheckable condition is what holds a partner', () => {
    expect(conditionsHeld([condition('MET'), condition('LEFT_OUT')])).toBe(false);
    expect(conditionsHeld([condition('MET'), condition('UNKNOWN')])).toBe(true);
    expect(conditionsHeld([condition('NOT_MET')])).toBe(true);
  });
});

describe('lines', () => {
  it('no slab to read the grid at is held, and loud', () => {
    const held = line({ paid: null, paid_label: null });
    expect(lineHeld(held)).toBe(true);
    expect(lineTone(held)).toBe('hold');
  });
  it('an uplift earned and taken away is flagged', () => {
    const dropped = line({ paid: 'SLAB_NONE', paid_label: 'No commitment' });
    expect(lineDropped(dropped)).toBe(true);
    expect(lineTone(dropped)).toBe('bad');
  });
  it('a plain line reads ok, no commitment reads quiet', () => {
    expect(lineTone(line({}))).toBe('ok');
    expect(lineTone(line({ earned: 'SLAB_NONE', paid: 'SLAB_NONE' }))).toBe('none');
    expect(lineDropped(line({}))).toBe(false);
  });
  it('counts held lines across partners', () => {
    const p = (n: number) => ({ lines_held: n }) as PartnerMonth;
    expect(heldCount([p(2), p(0), p(3)])).toBe(5);
    expect(heldCount([])).toBe(0);
  });
});

describe('months and labels', () => {
  it('moves between the month input and the date the server reads', () => {
    expect(monthValue('2026-11-01')).toBe('2026-11');
    expect(monthIso('2026-11')).toBe('2026-11-01');
    for (const bad of ['', '2026', '2026-13', '2026-00', '26-11', '2026-11-01']) {
      expect(monthIso(bad)).toBeNull();
    }
  });
  it('labels a product', () => {
    expect(productLabel('HEALTH')).toBe('Health');
    expect(productLabel('MOTOR')).toBe('Motor');
  });
});

describe('checkValue', () => {
  it('accepts a floor with commas and a share with decimals', () => {
    expect(checkValue(setting({}), '2,00,000')).toEqual({ ok: true, value: '200000' });
    expect(checkValue(setting({ unit: 'percent' }), ' 7.5 ')).toEqual({ ok: true, value: '7.5' });
    expect(checkValue(setting({ unit: 'percent' }), '0')).toEqual({ ok: true, value: '0' });
    expect(checkValue(setting({ unit: 'percent' }), '100')).toEqual({ ok: true, value: '100' });
  });
  it('refuses what the server would refuse', () => {
    expect(checkValue(setting({}), '').ok).toBe(false);
    expect(checkValue(setting({}), '0').ok).toBe(false);
    expect(checkValue(setting({}), '-5').ok).toBe(false);
    expect(checkValue(setting({}), 'two lakh').ok).toBe(false);
    expect(checkValue(setting({}), '1.23456').ok).toBe(false);
    expect(checkValue(setting({ unit: 'percent' }), '100.01').ok).toBe(false);
  });
});

describe('settingsMissing', () => {
  it('names the unset ones', () => {
    const rows = [setting({ key: 'A', value: '1' }), setting({ key: 'B' })];
    expect(settingsMissing(rows).map((s) => s.key)).toEqual(['B']);
  });
});
