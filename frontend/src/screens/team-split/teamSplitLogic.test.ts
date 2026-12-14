import { describe, expect, it } from 'vitest';
import {
  changeWords, inForce, matchesMember, pctLabel, pctUnits, ruleActions,
  shareSegments, totalState, treeOrder,
} from './teamSplitLogic';
import type { Flags, Rule, TeamRow } from './teamSplitClient';

function member(code: string, parent: string | null, level: number | null,
  active = true): TeamRow {
  return {
    id: code.length, code, name: 'Name ' + code, designation: '', email: '',
    mobile: '', active, level, parent_code: parent, parent_name: null,
    since: '2026-01-01', ended: null, reports: 0, has_login: false,
  };
}

function rule(over: Partial<Rule>): Rule {
  return {
    id: 1, partner_id: 1, insurer_id: null, insurer: null, product: null,
    product_label: null, scope_label: 'All business', effective_from: '2026-01-01',
    version_no: 1, status: 'DRAFT', status_label: 'Draft', unfilled_to: 'PARTNER',
    unfilled_to_label: 'The partner', note: '', created_by: 'a', created_by_id: 7,
    created_at: '', submitted_by: null, submitted_by_id: null, submitted_at: null,
    decided_by: null, decided_at: null, decision_note: '', lines: [], total_pct: '0',
    ...over,
  };
}

const ALL: Flags = { can_manage: true, can_admin: true, can_approve: true, can_run: true };
const NONE: Flags = { can_manage: false, can_admin: false, can_approve: false, can_run: false };

describe('pctUnits', () => {
  it('reads a share exactly, to four decimals', () => {
    expect(pctUnits('30')).toBe(300000);
    expect(pctUnits(' 33.3334 ')).toBe(333334);
    expect(pctUnits('0')).toBe(0);
    expect(pctUnits('100')).toBe(1000000);
  });
  it('refuses what is not a share', () => {
    for (const bad of ['', 'abc', '-1', '100.01', '1.23456', '1e2', '.5', '5.']) {
      expect(pctUnits(bad), bad).toBeNull();
    }
  });
});

describe('totalState', () => {
  it('is exact only at exactly 100', () => {
    const thirds = [{ share_pct: '33.3333' }, { share_pct: '33.3333' }, { share_pct: '33.3334' }];
    expect(totalState(thirds).exact).toBe(true);
    expect(totalState([{ share_pct: '0.1' }, { share_pct: '0.2' }]).label).toBe('0.3');
  });
  it('says how far off it is, in words', () => {
    expect(totalState([{ share_pct: '30' }, { share_pct: '65.5' }]).gap).toBe('4.5 short');
    expect(totalState([{ share_pct: '60' }, { share_pct: '42' }]).gap).toBe('2 over');
  });
  it('is never exact while a line is unreadable', () => {
    const state = totalState([{ share_pct: '100' }, { share_pct: 'x' }]);
    expect(state.exact).toBe(false);
    expect(state.unreadable).toBe(1);
  });
});

describe('shareSegments', () => {
  it('orders by level and drops a zero share', () => {
    const segs = shareSegments([
      { level: 2, share_pct: '20.0000' }, { level: 0, share_pct: '30.0000' },
      { level: 1, share_pct: '0.0000' }, { level: 3, share_pct: '50.0000' }]);
    expect(segs.map((s) => [s.level, s.label])).toEqual([[0, '30'], [2, '20'], [3, '50']]);
  });
  it('trims a share for reading', () => {
    expect(pctLabel('33.3340')).toBe('33.334');
    expect(pctLabel('30.0000')).toBe('30');
  });
});

describe('treeOrder', () => {
  it('puts each member under the one they report to', () => {
    const rows = [member('M3', 'M2', 3), member('M9', 'M1', 2), member('M1', null, 1),
      member('M2', 'M1', 2), member('Z0', null, 1, false)];
    expect(treeOrder(rows).map((r) => [r.code, r.depth])).toEqual(
      [['M1', 0], ['M2', 1], ['M3', 2], ['M9', 1], ['Z0', 0]]);
  });
  it('sorts codes as numbers where they are numbers', () => {
    const rows = [member('10', null, 1), member('9', null, 1), member('100', null, 1)];
    expect(treeOrder(rows).map((r) => r.code)).toEqual(['9', '10', '100']);
  });
  it('never drops a member and never spins on bad data', () => {
    const rows = [member('A', 'B', 2), member('B', 'A', 2), member('C', 'GONE', 2),
      member('D', 'D', 1)];
    const out = treeOrder(rows).map((r) => r.code).sort();
    expect(out).toEqual(['A', 'B', 'C', 'D']);
  });
});

describe('matchesMember', () => {
  it('searches code, name and who they report to', () => {
    const row = { ...member('M3', 'M2', 3), parent_name: 'Bina' };
    expect(matchesMember(row, 'm3')).toBe(true);
    expect(matchesMember(row, 'bina')).toBe(true);
    expect(matchesMember(row, '  ')).toBe(true);
    expect(matchesMember(row, 'zzz')).toBe(false);
  });
});

describe('ruleActions', () => {
  it('lets a manager edit, send and discard a draft or a rejected rule', () => {
    for (const status of ['DRAFT', 'REJECTED'] as const) {
      const a = ruleActions(rule({ status }), ALL, 99);
      expect([a.edit, a.submit, a.discard, a.copy, a.decide]).toEqual(
        [true, true, true, false, false]);
    }
  });
  it('never lets the writer or the sender approve their own rule', () => {
    const waiting = rule({ status: 'SUBMITTED', created_by_id: 7, submitted_by_id: 8 });
    expect(ruleActions(waiting, ALL, 7).decide).toBe(false);
    expect(ruleActions(waiting, ALL, 8).decide).toBe(false);
    expect(ruleActions(waiting, ALL, 7).decideBlocked).toMatch(/different Admin/);
    expect(ruleActions(waiting, ALL, 9).decide).toBe(true);
    expect(ruleActions(waiting, ALL, 9).decideBlocked).toBeNull();
  });
  it('offers a new version only of an approved or replaced rule', () => {
    expect(ruleActions(rule({ status: 'APPROVED' }), ALL, 1).copy).toBe(true);
    expect(ruleActions(rule({ status: 'SUPERSEDED' }), ALL, 1).copy).toBe(true);
    expect(ruleActions(rule({ status: 'APPROVED' }), ALL, 1).edit).toBe(false);
  });
  it('offers nothing to a reader', () => {
    for (const status of ['DRAFT', 'SUBMITTED', 'APPROVED'] as const) {
      const a = ruleActions(rule({ status }), NONE, 9);
      expect(Object.values(a).some((v) => v === true)).toBe(false);
    }
  });
});

describe('inForce', () => {
  it('picks the newest approved rule started by today, per scope', () => {
    const rules = [
      rule({ id: 1, status: 'APPROVED', effective_from: '2026-01-01' }),
      rule({ id: 2, status: 'APPROVED', effective_from: '2026-07-01' }),
      rule({ id: 3, status: 'APPROVED', effective_from: '2027-01-01' }),
      rule({ id: 4, status: 'SUBMITTED', effective_from: '2026-08-01' }),
      rule({ id: 5, status: 'APPROVED', effective_from: '2026-02-01', insurer_id: 4, product: 'HEALTH' }),
    ];
    expect([...inForce(rules, '2026-12-14')].sort()).toEqual([2, 5]);
  });
});

describe('changeWords', () => {
  it('names only what changed', () => {
    expect(changeWords(
      { placement: { parent: 'M2', level: 3 }, name: 'A' },
      { placement: { parent: 'M9', level: 3 }, name: 'A', partner: 'X' },
    )).toBe('placement: parent M2, level 3 to parent M9, level 3');
  });
  it('reads a first value with nothing before it', () => {
    expect(changeWords(null, { split_model: 'XLNC', is_active: true })).toBe(
      'split model: XLNC ; is active: true');
  });
});
