import { describe, expect, it } from 'vitest';
import type { DocRenewalHold } from '../../api/types';
import { MINUS } from '../../lib/format';
import {
  ADJUSTMENT_LABEL, adjustmentLineText, holdBlockHeadline, holdLineLabel,
  holdMarkerText,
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
