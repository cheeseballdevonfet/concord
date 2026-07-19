// DR-1b: the chip rule + save guard are the screen's LOUD-not-benign core -
// unit-tested pure (the usersGating.test.ts precedent).
import { describe, expect, it } from 'vitest';
import {
  blankForm, chipFor, formFromMapping, formToWrite, headerRowValid, isDirty,
  saveBlocked,
} from './mappingLogic';
import type { MisMapping } from '../../api/types';

const MAPPING: MisMapping = {
  id: 7, name: 'Care Health MIS', insurer: 'Care Health Insurance Ltd',
  insurer_id: 3,
  column_map: { policy_no: 'Policy No', premium: 'Net Premium' },
  sheet_name: 'PolicyWise', header_row_index: 0, is_active: true,
  updated_at: '2026-07-15T10:00:00Z',
};

describe('chipFor (the 6.7 rule)', () => {
  it('a mapped target is calm and carries the header text', () => {
    const c = chipFor('policy_no', 'Policy No', false);
    expect(c.kind).toBe('mapped');
    expect(c.text).toContain('Policy No');
    expect(c.sr).toBe('policy number: mapped to Policy No');
  });

  it('an unmapped policy number BLOCKS regardless of pinning', () => {
    expect(chipFor('policy_no', '', true).kind).toBe('blocking');
    expect(chipFor('policy_no', '  ', false).kind).toBe('blocking');
  });

  it('an unmapped insurer is calm when pinned, BLOCKING when not', () => {
    expect(chipFor('insurer', '', true).kind).toBe('pinned');
    expect(chipFor('insurer', '', false).kind).toBe('blocking');
  });

  it('unmapped premium/commission are amber, never benign-calm', () => {
    expect(chipFor('premium', '', true).kind).toBe('unmapped');
    expect(chipFor('incoming_commission', '', false).kind).toBe('unmapped');
  });
});

describe('saveBlocked (client usable-mapping guard)', () => {
  it('blocks a blank form and unblocks a minimal pinned mapping', () => {
    const f = blankForm();
    expect(saveBlocked(f)).toBe(true);
    f.name = 'X';
    f.map.policy_no = 'Policy No';
    expect(saveBlocked(f)).toBe(true);       // Generic + insurer unmapped
    f.insurerId = 3;
    expect(saveBlocked(f)).toBe(false);      // pinned satisfies the rule
  });

  it('a Generic mapping needs the insurer COLUMN mapped', () => {
    const f = blankForm();
    f.name = 'X';
    f.map.policy_no = 'P';
    f.map.insurer = 'Underwriter';
    expect(saveBlocked(f)).toBe(false);
  });

  it('header row below 1 (or junk) blocks', () => {
    const f = blankForm();
    f.name = 'X'; f.insurerId = 1; f.map.policy_no = 'P';
    for (const bad of ['0', '-1', '', 'x', '1.5']) {
      f.headerRow = bad;
      expect(saveBlocked(f)).toBe(true);
    }
    f.headerRow = '2';
    expect(saveBlocked(f)).toBe(false);
  });
});

describe('form <-> API basis conversion (0-based stored, 1-based shown)', () => {
  it('formFromMapping shows header_row_index 0 as row 1', () => {
    const f = formFromMapping(MAPPING);
    expect(f.headerRow).toBe('1');
    expect(f.insurerId).toBe(3);
    expect(f.map.insurer).toBe('');          // absent key = unmapped
  });

  it('formToWrite stores row 1 as index 0 and drops blank map entries', () => {
    const f = formFromMapping(MAPPING);
    const w = formToWrite(f);
    expect(w.header_row_index).toBe(0);
    expect(w.column_map).toEqual(
      { policy_no: 'Policy No', premium: 'Net Premium' });
    expect('is_active' in w).toBe(false);    // never rides the form save
  });

  it('headerRowValid accepts only whole numbers >= 1', () => {
    expect(headerRowValid('1')).toBe(true);
    expect(headerRowValid('12')).toBe(true);
    expect(headerRowValid('0')).toBe(false);
    expect(headerRowValid('one')).toBe(false);
  });
});

describe('isDirty', () => {
  it('detects any field edit and returns clean on revert', () => {
    const a = formFromMapping(MAPPING);
    const b = formFromMapping(MAPPING);
    expect(isDirty(a, b)).toBe(false);
    a.sheet = 'Other';
    expect(isDirty(a, b)).toBe(true);
    a.sheet = b.sheet;
    expect(isDirty(a, b)).toBe(false);
  });
});
