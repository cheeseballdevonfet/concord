import { describe, expect, it } from 'vitest';
import type {
  ConfigVersionRow, DocumentConfigGroup, DocumentConfigPayload, ReconConfigGroup,
} from '../../api/types';
import {
  documentProvenance, documentValue, orderDocumentGroups, stateLabel, thresholdKind,
  thresholdDisplay, thresholdProvenance, thresholdResolvedValue, thresholdValueText,
  validateMonth, validateValue,
  versionChip, versionValueText,
} from './configSectionLogic';

const R = String.fromCharCode(0x20b9);
const DASH = String.fromCharCode(0x2014);

function row(over: Partial<ConfigVersionRow>): ConfigVersionRow {
  return {
    id: 1, value: '1', effective_month: '2026-07-01', is_archived: false,
    is_current: false, note: '', created_at: null, ...over,
  };
}
const STATES = [{ value: '27', label: 'Maharashtra' }, { value: '07', label: 'Delhi' }];

describe('thresholdValueText', () => {
  it('prints the EXACT stored decimal behind the rupee glyph (never paise-rounded)', () => {
    expect(thresholdValueText('rupees', '1')).toBe(R + '1');
    expect(thresholdValueText('rupees', '0.0001')).toBe(R + '0.0001');
  });
  it('pluralises days', () => {
    expect(thresholdValueText('days', '7')).toBe('7 days');
    expect(thresholdValueText('days', '1')).toBe('1 day');
  });
});

describe('versionChip', () => {
  it('current beats everything', () => {
    expect(versionChip(row({ is_current: true, effective_month: '2026-09-01' }), '2026-07'))
      .toBe('current');
  });
  it('a later-than-cycle live row is scheduled', () => {
    expect(versionChip(row({ effective_month: '2026-09-01' }), '2026-07')).toBe('scheduled');
  });
  it('an overtaken or archived row is superseded', () => {
    expect(versionChip(row({ effective_month: '2026-04-01' }), '2026-07')).toBe('superseded');
    expect(versionChip(row({ is_archived: true, effective_month: '2026-09-01' }), '2026-07'))
      .toBe('superseded');
  });
});

describe('thresholdProvenance', () => {
  const base: ReconConfigGroup = {
    key: 'PREMIUM_TOLERANCE', key_label: 'x', unit: 'rupees (absolute)',
    default: '0', in_force: 'default', versions: [],
  };
  it('names a default a default', () => {
    expect(thresholdProvenance(base)).toBe('Default ' + DASH + ' not configured');
  });
  it('states the month and note of the configured row', () => {
    const g = { ...base, in_force: 'configured' as const,
      versions: [row({ is_current: true, note: 'RECON-1 measure' })] };
    expect(thresholdProvenance(g)).toBe('Configured from Jul 2026, RECON-1 measure');
  });
  it('the in-force figure is the server RESOLVED one (default folded in), not a client guess', () => {
    const resolved = { premium_tolerance: { value: '1', is_default: false },
      hold_sla_days: { value: '7', is_default: true } };
    expect(thresholdResolvedValue(base, resolved)).toBe('1');
    expect(thresholdResolvedValue({ ...base, key: 'HOLD_SLA_DAYS' }, resolved)).toBe('7');
    expect(thresholdResolvedValue({ ...base, key: 'NEW_KEY', default: '3' }, resolved)).toBe('3');
  });
  it('a long audit note is cut on the provenance line (the timeline keeps it whole)', () => {
    const g = { ...base, in_force: 'configured' as const,
      versions: [row({ is_current: true, note: 'N'.repeat(120) })] };
    const line = thresholdProvenance(g);
    expect(line).toBe('Configured from Jul 2026, ' + 'N'.repeat(90) + String.fromCharCode(0x2026));
    expect(line.length).toBeLessThan(130);
  });
  it('kind follows the key, then the server unit; an unknown unit is plain text', () => {
    expect(thresholdKind(base)).toBe('rupees');
    expect(thresholdKind({ ...base, key: 'HOLD_SLA_DAYS', unit: 'days' })).toBe('days');
    expect(thresholdKind({ ...base, key: 'NEW_KEY', unit: 'days' })).toBe('days');
    expect(thresholdKind({ ...base, key: 'NEW_KEY', unit: 'percent' })).toBe('text');
  });
  it('an unknown key prints its value WITH the server unit, never a guessed rupee glyph', () => {
    const resolved = { premium_tolerance: { value: '1', is_default: false },
      hold_sla_days: { value: '7', is_default: true } };
    const g = { ...base, key: 'NEW_KEY', unit: 'percent', default: '3',
      versions: [row({ is_current: true, value: '2.5' })] };
    expect(thresholdDisplay(g, resolved)).toBe('2.5 percent');
    expect(thresholdDisplay(base, resolved)).toBe(R + '1');
  });
});

describe('documentValue / documentProvenance', () => {
  const resolved: DocumentConfigPayload['resolved'] = {
    entity_name: { value: 'ENTITY NAME NOT ON RECORD', on_record: false },
    home_state_code: { value: '27', on_record: true },
    hsn_sac_code: { value: null, on_record: false },
    payment_terms: { value: 'Payable within 30 days', on_record: true },
    entity_address: { value: null, on_record: false },
    entity_gstin: { value: null, on_record: false },
    entity_pan: { value: null, on_record: false },
    state_codes: STATES,
  };
  it('an unset entity shows the literal marker the documents print, in hold treatment', () => {
    expect(documentValue('ENTITY_NAME', resolved))
      .toEqual({ text: 'ENTITY NAME NOT ON RECORD', hold: true });
  });
  it('a state code renders by name with its code', () => {
    expect(documentValue('HOME_STATE_CODE', resolved))
      .toEqual({ text: 'Maharashtra (27)', hold: false });
    expect(stateLabel('99', STATES)).toBe('99');
    expect(stateLabel(null, STATES)).toBe('');
  });
  it('an unknown key follows its GROUP truth: on record shows the value, unset holds', () => {
    const g: DocumentConfigGroup = { key: 'NEW_KEY', key_label: 'x', on_record: true,
      versions: [row({ is_current: true, value: 'hello' })] };
    expect(documentValue('NEW_KEY', resolved, g)).toEqual({ text: 'hello', hold: false });
    expect(documentValue('NEW_KEY', resolved, { ...g, on_record: false, versions: [] }))
      .toEqual({ text: 'Not on record', hold: true });
    expect(documentValue('NEW_KEY', resolved)).toEqual({ text: 'Not on record', hold: true });
  });
  it('other unset keys say Not on record; set keys show the value', () => {
    expect(documentValue('HSN_SAC_CODE', resolved)).toEqual({ text: 'Not on record', hold: true });
    expect(documentValue('PAYMENT_TERMS', resolved))
      .toEqual({ text: 'Payable within 30 days', hold: false });
  });
  it('provenance', () => {
    const g: DocumentConfigGroup = { key: 'PAYMENT_TERMS', key_label: 'x', on_record: true,
      versions: [row({ is_current: true, effective_month: '2026-08-01' })] };
    expect(documentProvenance(g)).toBe('Configured from Aug 2026');
    expect(documentProvenance({ ...g, on_record: false, versions: [] })).toBe('Not on record');
  });
  it('cards are ordered entity-first; an unknown key trails, never drops', () => {
    const keys = orderDocumentGroups([
      { key: 'HOME_STATE_CODE' }, { key: 'NEW_KEY' }, { key: 'PAYMENT_TERMS' },
      { key: 'ENTITY_NAME' }, { key: 'HSN_SAC_CODE' },
    ]).map((g) => g.key);
    expect(keys).toEqual(['ENTITY_NAME', 'HOME_STATE_CODE', 'HSN_SAC_CODE', 'PAYMENT_TERMS', 'NEW_KEY']);
  });
  it('timeline values print by kind', () => {
    expect(versionValueText('state', '27', STATES)).toBe('Maharashtra (27)');
    expect(versionValueText('rupees', '2')).toBe(R + '2');
    expect(versionValueText('text', 'Payable within 45 days')).toBe('Payable within 45 days');
  });
});

describe('validateValue', () => {
  it('rupees: a non-negative decimal of at most 4 places', () => {
    expect(validateValue('rupees', '2')).toBeNull();
    expect(validateValue('rupees', '0.0001')).toBeNull();
    expect(validateValue('rupees', '-3')).toBe('Enter a number of 0 or more.');
    expect(validateValue('rupees', 'abc')).toBe('Enter a number of 0 or more.');
    expect(validateValue('rupees', '')).toBe('Enter a number of 0 or more.');
    expect(validateValue('rupees', '0.00001')).toBe('Use at most 4 decimal places.');
  });
  it('days: a whole number', () => {
    expect(validateValue('days', '10')).toBeNull();
    expect(validateValue('days', '2.5')).toBe('Enter a whole number of days, 0 or more.');
  });
  it('text: non-blank, no formula leader, capped', () => {
    expect(validateValue('text', 'Payable within 30 days')).toBeNull();
    expect(validateValue('text', '   ')).toBe("Enter a value - leave unset to print 'not on record'.");
    expect(validateValue('text', '=HYPERLINK("x")')).toBe('Must not start with =, +, - or @.');
    expect(validateValue('text', 'A'.repeat(201))).toBe('At most 200 characters.');
    expect(validateValue('text', 'A'.repeat(200))).toBeNull();
  });
  it('state: a choice', () => {
    expect(validateValue('state', '')).toBe('Choose a state.');
    expect(validateValue('state', '27')).toBeNull();
  });
  it('month: YYYY-MM only', () => {
    expect(validateMonth('2026-10')).toBeNull();
    expect(validateMonth('')).toBe('Pick the month it takes effect from.');
    expect(validateMonth('2026-13')).toBe('Pick the month it takes effect from.');
  });
});
