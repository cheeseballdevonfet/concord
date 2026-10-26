import { describe, expect, it } from 'vitest';
import type { PartnerMergePlan } from '../../api/types';
import {
  mergeDifferenceLines, mergeMovesLine, partnerOptionLabel,
} from './partnerMergeLogic';

// PARTNER-FIX-1: the merge form words the SERVER's plan before the press.

const plan = (over: Partial<PartnerMergePlan> = {}): PartnerMergePlan => ({
  merged: { id: 111, name: 'Ezymoneydeals Capital Pvt Ltd', partner_code: null },
  kept: { id: 73, name: 'Ezymoneydeals Capital Private Limited', partner_code: 'EZYMONEY' },
  moves: { staged_rows: 2, policies: 0, aliases: 1 },
  differences: {},
  blockers: [],
  ...over,
});

describe('partner merge wording', () => {
  it('says what moves, to whom, and that the duplicate goes', () => {
    const line = mergeMovesLine(plan());
    expect(line).toContain('2 staged rows, 0 policies and 1 alias move to '
      + 'Ezymoneydeals Capital Private Limited');
    expect(line).toContain('Ezymoneydeals Capital Pvt Ltd');
    expect(line).toContain('deleted');
    expect(mergeMovesLine(plan({ moves: { staged_rows: 1, policies: 1, aliases: 0 } })))
      .toContain('1 staged row, 1 policy and 0 aliases');
  });

  it('flags each money field that differs, in words', () => {
    const lines = mergeDifferenceLines(plan({
      differences: {
        partner_type: { merged: 'TYPE_2', kept: 'TYPE_1' },
        gst_registered: { merged: true, kept: false },
      },
    }));
    expect(lines).toHaveLength(2);
    expect(lines[0]).toMatch(/^Partner type: .*SaaS.* here, .*on the partner kept/);
    expect(lines[1]).toContain('GST registration: registered here, not registered');
    expect(mergeDifferenceLines(plan())).toEqual([]);
  });

  it('labels the pick list with the code when there is one', () => {
    expect(partnerOptionLabel({ name: 'Hoog Software', partner_code: 'HOOG' }))
      .toBe('Hoog Software (HOOG)');
    expect(partnerOptionLabel({ name: 'FINPICK', partner_code: null })).toBe('FINPICK');
  });
});
