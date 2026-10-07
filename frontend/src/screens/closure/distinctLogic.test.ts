import { describe, expect, it } from 'vitest';
import type { RelistedRow } from '../../api/types';
import {
  distinctFlash, distinctReasonError, distinctWarning, earlierListing,
  relistedByRow, thisListing,
} from './distinctLogic';

function pair(patch: Partial<RelistedRow> = {}): RelistedRow {
  return {
    row_id: 41, source_row_number: 12, policy_no: 'B8394714',
    partner: 'Northwind Advisory Services LLP', issue_date: '2026-08-12',
    net_premium: '26724.00', other_partner: false,
    earlier: {
      policy_id: 7, policy_no: 'B8394714',
      partner: 'Northwind Advisory Services LLP', cycle_month: '2026-07-01',
      issue_date: '2026-07-18', net_premium: '26724.00',
      record_status: 'CALCULATED',
    },
    ...patch,
  };
}

describe('relistedByRow', () => {
  it('keys the server\'s pairs by staged row', () => {
    const map = relistedByRow([pair(), pair({ row_id: 42 })]);
    expect(map.size).toBe(2);
    expect(map.get(41)?.policy_no).toBe('B8394714');
    expect(map.get(99)).toBeUndefined();
  });

  it('is empty before the server has answered', () => {
    expect(relistedByRow(undefined).size).toBe(0);
    expect(relistedByRow(null).size).toBe(0);
  });
});

describe('the two listings, side by side', () => {
  it('words the staged row', () => {
    expect(thisListing(pair())).toBe('B8394714 under Northwind Advisory '
      + 'Services LLP, issued 2026-08-12, net premium 26724.00');
  });

  it('words the earlier policy with its sheet and where it stands', () => {
    expect(earlierListing(pair())).toBe('B8394714 under Northwind Advisory '
      + 'Services LLP, on the July 2026 sheet, issued 2026-07-18, net '
      + 'premium 26724.00 (calculated)');
  });

  it('says not priced yet, and leaves an absent fact out', () => {
    const p = pair();
    p.earlier = {
      ...p.earlier, record_status: null, issue_date: null,
      cycle_month: null, partner: null,
    };
    expect(earlierListing(p)).toBe('B8394714 under no partner, on an '
      + 'earlier sheet, net premium 26724.00 (not priced yet)');
    expect(thisListing(pair({ issue_date: null, net_premium: null })))
      .toBe('B8394714 under Northwind Advisory Services LLP');
  });
});

describe('distinctWarning', () => {
  it('says both will be priced, and how to back out', () => {
    const text = distinctWarning(pair());
    expect(text).toContain('Both will be priced and payable.');
    expect(text).toContain('cancel: the earlier sheet pays it');
  });

  it('says one to each partner when the partners differ', () => {
    expect(distinctWarning(pair({ other_partner: true })))
      .toContain('payable - one to each partner.');
  });
});

describe('the reason and the confirmation', () => {
  it('asks for a reason only after a submit attempt', () => {
    expect(distinctReasonError('', false)).toBeNull();
    expect(distinctReasonError('  ', true))
      .toBe('Say why these are two different policies.');
    expect(distinctReasonError('monthly instalment', true)).toBeNull();
  });

  it('confirms what was recorded and that the batch was re-checked', () => {
    expect(distinctFlash('B8394714', 12)).toBe('Recorded: B8394714 (row 12) '
      + 'is a different policy from the one already in Concord. The batch '
      + 'was re-checked.');
  });
});
