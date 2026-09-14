import { describe, expect, it } from 'vitest';
import type { AdjustmentRow } from '../../api/types';
import {
  EMPTY_DRAFT, EMPTY_FILTERS, adjStatusMeta, changedFields, entryRef,
  filterSummary, filtersActive, formFromRow, grossProblem, hasErrors,
  nextSignerLabel, normalizeGross, pctLabel, rejectNoteProblem,
  unansweredLine, validateDraft, visibleRows,
} from './adjustmentsLogic';

const DASH = '\u2014';

function row(patch: Partial<AdjustmentRow> = {}): AdjustmentRow {
  return {
    id: 7,
    cycle_month: '2026-09-01',
    partner: {
      id: 3, name: 'Northwind Advisory LLP', gst_registered: true,
      tds_basis: 'ORGANISATION', is_payable: true, non_payable_reason: '',
    },
    kind: 'REWARD', kind_label: 'Reward',
    gross_amount: '10000.00', gst_registered: true, gst_pct: '18',
    gst_amount: '1800.00', final_referral: '11800.00',
    tds_basis: 'ORGANISATION', tds_pct: '2', tds_amount: '200.00',
    net_payable: '11600.00',
    provenance: { gst: 'GST 18%', tds: 'TDS 2%', formula: 'engine' },
    linked_policy_no: '', linked_policy: null,
    reason: 'Q1 volume reward agreed with the partner in July.',
    evidence_ref: '',
    status: 'DRAFT', status_label: 'Draft',
    current_step: null, current_step_label: null, next: null,
    first_step: { step: 'OPERATIONS', step_label: 'Operations check',
      roles: ['OPERATIONS'], role_labels: ['Operations'] },
    after_submit: { step: 'REVIEW', step_label: 'Review',
      roles: ['OPERATIONS'], role_labels: ['Operations'] },
    raised_by: { id: 11, username: 'priya', role: 'OPERATIONS', role_label: 'Operations' },
    raised_at: '2026-09-08T11:04:00', updated_at: '2026-09-08T11:04:00',
    prints_on_advice: false,
    advice_line_label: 'Adjustment - Reward',
    payout_batch: null,
    ...patch,
  };
}

describe('status meta', () => {
  it('rides the one status vocabulary with a glyph on every member', () => {
    const seen = new Set<string>();
    for (const s of ['DRAFT', 'IN_CHAIN', 'RELEASED', 'REJECTED', 'ARCHIVED'] as const) {
      const m = adjStatusMeta(s);
      expect(m.fg.startsWith('var(--')).toBe(true);
      expect(m.glyph.length).toBeGreaterThan(0);
      seen.add(m.glyph);
    }
    expect(seen.size).toBe(5);
  });
  it('only an entry awaiting a signature tints its row', () => {
    expect(adjStatusMeta('IN_CHAIN').row).toBe('var(--hold-row)');
    expect(adjStatusMeta('DRAFT').row).toBe('transparent');
    expect(adjStatusMeta('RELEASED').row).toBe('transparent');
  });
  it('maps each status to its own tone (a mutation of one fails here)', () => {
    expect(adjStatusMeta('DRAFT').fg).toBe('var(--sub)');
    expect(adjStatusMeta('IN_CHAIN').fg).toBe('var(--hold)');
    expect(adjStatusMeta('RELEASED').fg).toBe('var(--ok)');
    expect(adjStatusMeta('REJECTED').fg).toBe('var(--bad)');
    expect(adjStatusMeta('ARCHIVED').fg).toBe('var(--faint)');
  });
});

describe('percentages', () => {
  it('renders the server string as sent - never parsed, never rounded', () => {
    expect(pctLabel('18.125')).toBe('18.125%');
    expect(pctLabel('18')).toBe('18%');
    expect(pctLabel('2.075')).toBe('2.075%');
    expect(pctLabel(null)).toBe(DASH);
    expect(pctLabel('')).toBe(DASH);
  });
});

describe('entry reference', () => {
  it('pads the id to four and carries the cycle', () => {
    expect(entryRef({ id: 7, cycle_month: '2026-09-01' })).toBe('ADJ-2026-09-0007');
    expect(entryRef({ id: 12345, cycle_month: '2026-09-01' })).toBe('ADJ-2026-09-12345');
  });
});

describe('the row view', () => {
  const rows = [
    row({ id: 1, status: 'DRAFT' }),
    row({ id: 2, status: 'IN_CHAIN', current_step: 'REVIEW',
      current_step_label: 'Review',
      next: { step: 'REVIEW', step_label: 'Review', roles: ['OPERATIONS'],
        role_labels: ['Operations'] },
      raised_by: { id: 12, username: 'dev', role: 'OPERATIONS', role_label: 'Operations' } }),
    row({ id: 3, status: 'ARCHIVED', reason: 'archived courier charges',
      partner: { id: 5, name: 'Kestrel Insurance Marketing', gst_registered: true,
        tds_basis: 'ORGANISATION', is_payable: true, non_payable_reason: '' } }),
  ];
  it('All shows everything the server sent, archived included', () => {
    expect(visibleRows(rows, EMPTY_FILTERS, 11).map((r) => r.id)).toEqual([1, 2, 3]);
  });
  it('filters by status, partner, search and mine', () => {
    expect(visibleRows(rows, { ...EMPTY_FILTERS, status: 'IN_CHAIN' }, 11)
      .map((r) => r.id)).toEqual([2]);
    expect(visibleRows(rows, { ...EMPTY_FILTERS, partnerId: 5 }, 11)
      .map((r) => r.id)).toEqual([3]);
    expect(visibleRows(rows, { ...EMPTY_FILTERS, q: 'COURIER' }, 11)
      .map((r) => r.id)).toEqual([3]);
    expect(visibleRows(rows, { ...EMPTY_FILTERS, q: 'kestrel' }, 11)
      .map((r) => r.id)).toEqual([3]);
    expect(filtersActive({ ...EMPTY_FILTERS, q: ' x ' })).toBe(true);
    expect(filtersActive({ ...EMPTY_FILTERS, q: '   ' })).toBe(false);
    expect(visibleRows(rows, { ...EMPTY_FILTERS, mine: true }, 11)
      .map((r) => r.id)).toEqual([1, 3]);
    expect(visibleRows(rows, { ...EMPTY_FILTERS, mine: true }, null)).toEqual([]);
  });
  it('knows when filters are set and lists them back in the mockup words', () => {
    expect(filtersActive(EMPTY_FILTERS)).toBe(false);
    const f = { status: 'REJECTED' as const, partnerId: 5, q: 'reward', mine: true };
    expect(filtersActive(f)).toBe(true);
    expect(filterSummary(f, (s) => s === 'REJECTED' ? 'Rejected' : s,
      (id) => id === 5 ? 'Bluebell Capital' : '?')).toEqual([
      'Status: Rejected', 'Partner: Bluebell Capital',
      'Search: \u201creward\u201d', 'Mine: on',
    ]);
  });
  it('names the next signer from the server, never from a client policy', () => {
    expect(nextSignerLabel(rows[1])).toEqual({ head: 'Review', sub: 'Operations' });
    expect(nextSignerLabel(rows[0])).toEqual({ head: DASH, sub: 'not submitted' });
    expect(nextSignerLabel(row({ status: 'RELEASED' })).sub).toBe('released');
    expect(nextSignerLabel(row({ status: 'REJECTED' })).sub).toBe('rejected');
  });
});

describe('the gross amount', () => {
  it('strips grouping and refuses the wrong shapes on the string', () => {
    expect(normalizeGross('10,000.00')).toBe('10000.00');
    expect(grossProblem('10,000.00')).toBeNull();
    expect(grossProblem('')).toMatch(/greater than zero/);
    expect(grossProblem('0')).toMatch(/greater than zero/);
    expect(grossProblem('0.00')).toMatch(/greater than zero/);
    expect(grossProblem('-5')).toMatch(/greater than zero/);
    expect(grossProblem('10.001')).toMatch(/two decimals/);
    expect(grossProblem('1e5')).toMatch(/two decimals/);
    expect(grossProblem('NaN')).toMatch(/two decimals/);
  });
  it('refuses above the per-entry limit without floating point', () => {
    expect(grossProblem('1000000.00')).toBeNull();
    expect(grossProblem('10,00,000')).toBeNull();
    expect(grossProblem('1000000.01')).toMatch(/per-entry limit/);
    expect(grossProblem('1000001')).toMatch(/per-entry limit/);
    expect(grossProblem('999999.99')).toBeNull();
  });
});

describe('the draft form', () => {
  it('refuses the empty form at every required field', () => {
    const e = validateDraft(EMPTY_DRAFT, null, null);
    expect(Object.keys(e).sort()).toEqual(['gross_amount', 'kind', 'partner_id', 'reason']);
    expect(hasErrors(e)).toBe(true);
    expect(unansweredLine(e)).toBe('4 fields are unanswered. Save wakes when they are.');
  });
  it('quotes the master reason for a non-payable partner', () => {
    const e = validateDraft({ ...EMPTY_DRAFT, partner_id: '9', kind: 'REWARD',
      gross_amount: '10', reason: 'a reward on the June policy' }, false,
      'In-house, no payout');
    expect(e.partner_id).toContain('In-house, no payout');
    expect(e.partner_id).toContain('non-payable');
    expect(Object.keys(e)).toEqual(['partner_id']);
  });
  it('accepts a complete form and caps the free text', () => {
    const ok = { ...EMPTY_DRAFT, partner_id: '3', kind: 'REWARD',
      gross_amount: '10,000.00', reason: 'Q1 volume reward agreed in July' };
    expect(validateDraft(ok, true, null)).toEqual({});
    expect(validateDraft({ ...ok, reason: 'nine char' }, true, null).reason)
      .toBe('Say why in at least 10 characters.');
    expect(validateDraft({ ...ok, reason: 'ten chars.' }, true, null)).toEqual({});
    expect(unansweredLine({})).toBe('');
    expect(validateDraft({ ...ok, evidence_ref: 'x'.repeat(201) }, true, null)
      .evidence_ref).toMatch(/under 200/);
    expect(validateDraft({ ...ok, reason: 'x'.repeat(501) }, true, null)
      .reason).toMatch(/under 500/);
    expect(validateDraft({ ...ok, linked_policy_no: 'p'.repeat(101) }, true, null)
      .linked_policy_no).toMatch(/under 100/);
  });
  it('prefills the dialog from a row and blanks the optional fields', () => {
    const r = row({ linked_policy_no: 'HX20261234', evidence_ref: 'mail 02 Sep' });
    expect(formFromRow(r)).toEqual({ partner_id: '3', kind: 'REWARD',
      gross_amount: '10000.00', linked_policy_no: 'HX20261234',
      reason: r.reason, evidence_ref: 'mail 02 Sep' });
    expect(formFromRow(row({ gross_amount: null, evidence_ref: '' })).gross_amount).toBe('');
    expect(changedFields(formFromRow(r), r)).toEqual({});
  });
  it('sends only the fields that changed on an edit', () => {
    const r = row();
    const same = { partner_id: '3', kind: 'REWARD', gross_amount: '10,000.00',
      linked_policy_no: '', reason: r.reason, evidence_ref: '' };
    expect(changedFields(same, r)).toEqual({});
    expect(changedFields({ ...same, gross_amount: '20', evidence_ref: ' mail ' }, r))
      .toEqual({ gross_amount: '20', evidence_ref: 'mail' });
  });
});

describe('the reject note', () => {
  it('wakes the button at ten characters and counts down before', () => {
    expect(rejectNoteProblem('Duplic')).toMatch(/^4 more characters/);
    expect(rejectNoteProblem('Duplicat')).toMatch(/^2 more characters/);
    expect(rejectNoteProblem('Duplicate')).toMatch(/^One more character/);
    expect(rejectNoteProblem('Duplicate of June')).toBeNull();
    expect(rejectNoteProblem('n'.repeat(501))).toMatch(/under 500/);
  });
});
