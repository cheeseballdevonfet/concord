import { describe, expect, it } from 'vitest';
import { MINUS } from '../../lib/format';
import { ADJUSTMENT_LABEL, adjustmentLineText } from './documentLogic';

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
