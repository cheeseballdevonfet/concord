import { describe, expect, it } from 'vitest';
import type { PayoutRow } from '../../api/types';
import {
  isSubmittable, selectAllLabel, submitOutcome, submitPlan,
} from './submitLogic';

// S-0 PIN (launch-blockers sprint, slice C). RED on HEAD: submitLogic.ts does
// not exist, because nothing in the app could send a record for approval at
// all - after the July calculation every approver's queue would have been
// empty. This is the pure screen logic behind the fix.

function row(patch: Partial<PayoutRow> = {}): PayoutRow {
  return {
    id: 1,
    policy_no: 'POL-1',
    partner: 'Org Partner',
    product: 'HEALTH',
    product_label: 'Health',
    segment: '',
    insurer: 'Care',
    net_premium: '100000.00',
    rate_used: '18.0000',
    gross_referral: '18000.00',
    gst_amount: '3240.00',
    tds_pct: '2.00',
    tds_amount: '360.00',
    net_payable: '20880.00',
    status: 'CALCULATED',
    display_status: 'calculated',
    status_label: 'Calculated',
    current_step: '',
    step_label: '',
    hold_reason: '',
    ...patch,
  } as PayoutRow;
}

describe('isSubmittable', () => {
  it('accepts a CALCULATED record that is not yet in the chain', () => {
    expect(isSubmittable(row())).toBe(true);
  });

  it('rejects a record already in the chain (no double-enqueue)', () => {
    expect(isSubmittable(row({ current_step: 'OPERATIONS' }))).toBe(false);
  });

  it('rejects a HOLD record - held money is not an approvable payable', () => {
    expect(isSubmittable(row({
      status: 'HOLD', display_status: 'hold', net_payable: null,
    }))).toBe(false);
  });

  it('rejects the terminal statuses', () => {
    expect(isSubmittable(row({ status: 'APPROVED' }))).toBe(false);
    expect(isSubmittable(row({ status: 'REJECTED' }))).toBe(false);
  });

  it('accepts a reconciled row - reconciliation is not a signature', () => {
    // display_status is a COMPOSITE (calc status x recon result). A matched
    // record is still CALCULATED and still needs a human to sign it.
    expect(isSubmittable(row({ display_status: 'reconciled' }))).toBe(true);
  });
});

describe('submitPlan', () => {
  const rows = [
    row({ id: 1, policy_no: 'A-1' }),
    row({ id: 2, policy_no: 'A-2', status: 'HOLD', display_status: 'hold' }),
    row({ id: 3, policy_no: 'A-3', current_step: 'REVIEW',
          step_label: 'Review' }),
    row({ id: 4, policy_no: 'A-4', status: 'APPROVED' }),
    row({ id: 5, policy_no: 'A-5' }),
  ];

  it('splits the selection into eligible and skipped', () => {
    const plan = submitPlan(rows, new Set([1, 2, 3, 4, 5]));
    expect(plan.eligible.map((r) => r.policy_no)).toEqual(['A-1', 'A-5']);
    expect(plan.skipped).toHaveLength(3);
  });

  it('gives every skip an authored reason, never a bare code', () => {
    const plan = submitPlan(rows, new Set([2, 3, 4]));
    const by = new Map(plan.skipped.map((s) => [s.policy_no, s.reason]));
    expect(by.get('A-2')).toContain('hold');
    expect(by.get('A-3')).toContain('Review');
    expect(by.get('A-4')).toContain('approved');
    for (const s of plan.skipped) {
      expect(s.reason.length).toBeGreaterThan(0);
      expect(s.reason).not.toMatch(/^[A-Z_]+$/);
    }
  });

  it('ignores ids that are not in the visible rows', () => {
    const plan = submitPlan(rows, new Set([1, 999]));
    expect(plan.eligible).toHaveLength(1);
    expect(plan.skipped).toHaveLength(0);
  });

  it('is empty for an empty selection', () => {
    const plan = submitPlan(rows, new Set());
    expect(plan.eligible).toHaveLength(0);
    expect(plan.skipped).toHaveLength(0);
  });

  it('preserves the row order of the sheet', () => {
    const plan = submitPlan(rows, new Set([5, 1]));
    expect(plan.eligible.map((r) => r.id)).toEqual([1, 5]);
  });
});

describe('selectAllLabel', () => {
  it('says VISIBLE when a filter is narrowing the sheet', () => {
    // A select-all that silently includes filtered-out rows is a
    // wrong-payout shape - the label must say what it will take.
    const label = selectAllLabel(12, 40);
    expect(label).toContain('12');
    expect(label.toLowerCase()).toContain('visible');
  });

  it('drops the qualifier when everything is visible', () => {
    const label = selectAllLabel(40, 40);
    expect(label).toContain('40');
    expect(label.toLowerCase()).not.toContain('visible');
  });
});

describe('submitOutcome', () => {
  it('reports ok when everything went through', () => {
    const out = submitOutcome(3, 3, [], []);
    expect(out.tone).toBe('ok');
    expect(out.text).toContain('3 of 3');
  });

  it('turns amber and lists each refusal verbatim', () => {
    const out = submitOutcome(1, 2, [{ policy_no: 'A-9', reason: 'nope' }], []);
    expect(out.tone).toBe('warn');
    expect(out.text).toContain('A-9');
    expect(out.text).toContain('nope');
  });

  it('states pre-flight skips separately from server refusals', () => {
    const out = submitOutcome(1, 1, [],
      [{ policy_no: 'A-2', reason: 'on hold' }]);
    expect(out.tone).toBe('warn');
    expect(out.text).toContain('A-2');
    expect(out.text).toContain('on hold');
  });

  it('singularises one record', () => {
    expect(submitOutcome(1, 1, [], []).text).toContain('1 of 1 record ');
  });
});
