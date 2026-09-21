import { describe, expect, it } from 'vitest';
import type { DocRenewalHold } from '../../api/types';
import { MINUS } from '../../lib/format';
import {
  ADJUSTMENT_LABEL, AMOUNT_PAYABLE_LABEL, REFERRAL_FEES_LABEL, adjustmentBlockHeadline,
  adjustmentLineText, holdBlockHeadline, holdLineLabel, holdMarkerText,
  recoveryBlockHeadline, recoveryLineLabel,
} from './documentLogic';

// ADVICE FOOT: presence + formatting of the rounding-adjustment line. The
// delta itself is server-computed; the UI only renders what it was sent. R is
// the rupee glyph built from its code point so this source stays ASCII
// (preship gate); the output carries it.
const R = String.fromCharCode(0x20b9);

describe('adjustmentLineText', () => {
  it('is ABSENT (null) when the server sends no adjustment - clean arithmetic', () => {
    expect(adjustmentLineText(null)).toBeNull();
    expect(adjustmentLineText(undefined)).toBeNull();
    expect(adjustmentLineText('')).toBeNull();
  });

  it('formats a positive paisa delta as INR', () => {
    expect(adjustmentLineText('0.01')).toBe(R + '0.01');
  });

  it('formats a negative delta with a true minus sign', () => {
    expect(adjustmentLineText('-0.01')).toBe(MINUS + R + '0.01');
  });

  it('keeps a multi-paisa delta exact', () => {
    expect(adjustmentLineText('0.02')).toBe(R + '0.02');
  });

  it('label matches the .xlsx exports wording', () => {
    expect(ADJUSTMENT_LABEL).toBe('Rounding adjustment');
  });
});

// E7: the 50/50 renewal-hold wording. The split is server-derived; the UI
// only words and formats what it was sent.
const RH: DocRenewalHold = {
  count: 2, pct: '50.00', held_total: '7500.00', full_gross: '15000.00',
  note: 'Renewal-only health business ...',
};
const MDASH = String.fromCharCode(0x2014);
const MIDDOT = String.fromCharCode(0x00b7);

describe('holdMarkerText', () => {
  it('is ABSENT (null) for a row with no hold - never an empty chip', () => {
    expect(holdMarkerText(null)).toBeNull();
    expect(holdMarkerText(undefined)).toBeNull();
  });

  it('words the paid-half row marker from the server pct', () => {
    expect(holdMarkerText({ hold_pct: '50.00' })).toBe('50.00% held');
  });
});

describe('holdLineLabel', () => {
  it('mirrors the .xlsx export wording', () => {
    expect(holdLineLabel(RH))
      .toBe(`Less: withheld ${MDASH} renewal hold (50.00% of gross)`);
  });
});

describe('holdBlockHeadline', () => {
  it('counts + formats the withheld total', () => {
    expect(holdBlockHeadline(RH))
      .toBe(`2 policies ${MIDDOT} ${R}7,500.00 withheld`);
  });

  it('singular for one policy', () => {
    expect(holdBlockHeadline({ ...RH, count: 1, held_total: '49.99' }))
      .toBe(`1 policy ${MIDDOT} ${R}49.99 withheld`);
  });
});

// ---- MOTOR-MIS-1: the calc-base column pair + data-variety hardening -------
import { misCellClass, misCellText } from './documentLogic';
import type { MisDocColumn } from '../../api/types';

const DASH_GLYPH = String.fromCharCode(0x2014);
const money: MisDocColumn = { key: 'calc_base', label: 'Calc base', kind: 'money', align: 'right' };
const tag: MisDocColumn = { key: 'base_tag', label: 'Base', kind: 'tag', align: 'center' };
const text: MisDocColumn = { key: 'customer', label: 'Customer', kind: 'text', align: 'left' };

describe('misCellText (MOTOR-MIS-1)', () => {
  it('renders the Net / OD tag as its own word, never as money', () => {
    expect(misCellText(tag, 'OD', true)).toBe('OD');
    expect(misCellText(tag, 'Net', true)).toBe('Net');
  });

  it('a held row shows the em-dash for money AND tag cells - never a fabricated value', () => {
    expect(misCellText(tag, 'OD', false)).toBe(DASH_GLYPH);
    expect(misCellText(money, '5600.00', false)).toBe(DASH_GLYPH);
    expect(misCellText(tag, null, true)).toBe(DASH_GLYPH);
  });

  // MIS-FORMAT-1: a policy FACT (premiums, sum assured) prints on held rows
  // too - only COMPUTED figures go em-dash when the row is held.
  it('a held row still prints a policy-fact money cell', () => {
    const fact: MisDocColumn = {
      key: 'od', label: 'OD', kind: 'money', align: 'right',
      policy_fact: true,
    };
    expect(misCellText(fact, '5600.00', false)).toBe(R + '5,600.00');
    expect(misCellText(fact, null, false)).toBe(DASH_GLYPH);
    expect(misCellClass(fact, false)).toBe('num mono');
  });

  it('formats the calc base as INR like every other money cell', () => {
    expect(misCellText(money, '5600.00', true)).toBe(R + '5,600.00');
  });

  it('passes a long text value through untouched (wrapping is the CSS class\'s job)', () => {
    const long = 'A'.repeat(120);
    expect(misCellText(text, long, true)).toBe(long);
    expect(misCellText(text, null, true)).toBe('');
  });
});

describe('misCellClass (data-variety hardening)', () => {
  it('text columns get the wrapping class, figures never wrap', () => {
    expect(misCellClass(text, true)).toBe('text');
    expect(misCellClass(money, true)).toBe('num mono');
    expect(misCellClass(tag, true)).toBe('center');
  });

  it('a held row marks its computed cells held, text cells untouched', () => {
    expect(misCellClass(money, false)).toBe('num mono held');
    expect(misCellClass(tag, false)).toBe('center held');
    expect(misCellClass(text, false)).toBe('text');
  });
});

describe('recoveries lines (GAP-S5a R2 / REC-1 addendum)', () => {
  it('labels the deduction with the count and the frozen-document wording', () => {
    expect(recoveryLineLabel(1)).toBe('Less: recoveries - cancelled policies (1)');
    expect(AMOUNT_PAYABLE_LABEL).toBe('Amount payable (after recoveries)');
  });

  it('headlines the block with the count and the total', () => {
    const block = { count: 2, total: '1160.00', net_payable: '17400.00',
      amount_payable: '16240.00', rows: [], note: '' };
    expect(recoveryBlockHeadline(block)).toContain('2 cancelled policies');
    expect(recoveryBlockHeadline(block)).toContain('1,160.00 recovered');
    expect(recoveryBlockHeadline({ ...block, count: 1 })).toContain('1 cancelled policy,');
  });
});

describe('adjustment lines (ADJ-1 build note 4)', () => {
  it('captions the referral-fees composition line with the xlsx wording', () => {
    expect(REFERRAL_FEES_LABEL).toBe('Referral fees - policy rows');
  });

  it('headlines the block with the count and the net inside the totals', () => {
    const block = { count: 2, total: '12760.00', gross_total: '11000.00',
      gst_total: '1980.00', tds_total: '220.00', rows: [], note: '' };
    expect(adjustmentBlockHeadline(block)).toContain('2 adjustment lines,');
    expect(adjustmentBlockHeadline(block)).toContain('12,760.00 net, inside the totals');
    expect(adjustmentBlockHeadline({ ...block, count: 1 })).toContain('1 adjustment line,');
  });
});
