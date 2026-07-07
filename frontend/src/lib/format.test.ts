import { describe, expect, it } from 'vitest';
import { DASH, MINUS, formatCompactINR } from './format';

// formatCompactINR is the Dashboard's tile/axis money formatter (Indian scale).
// A null / unparseable value must be a dash - never a fabricated 0 (NO SILENT
// WRONG PAYOUT). Full paise stay on the detail surfaces (formatMoney), tested
// only for the abbreviation boundaries here. R is the rupee glyph built from its
// code point so this source stays ASCII (preship gate); the output carries it.
const R = String.fromCharCode(0x20b9);

describe('formatCompactINR', () => {
  it('abbreviates crores to 2dp', () => {
    expect(formatCompactINR('16608050')).toBe(R + '1.66 Cr');
    expect(formatCompactINR('10000000')).toBe(R + '1.00 Cr');
  });

  it('abbreviates lakhs to 2dp', () => {
    expect(formatCompactINR('2567000')).toBe(R + '25.67 L');
    expect(formatCompactINR('100000')).toBe(R + '1.00 L');
  });

  it('groups whole rupees below a lakh', () => {
    expect(formatCompactINR('8420')).toBe(R + '8,420');
    expect(formatCompactINR('99999')).toBe(R + '99,999');
    expect(formatCompactINR('0')).toBe(R + '0');
  });

  it('renders a negative with a true minus', () => {
    expect(formatCompactINR('-400')).toBe(MINUS + R + '400');
  });

  it('returns a dash for null / empty / unparseable (never a fake 0)', () => {
    expect(formatCompactINR(null)).toBe(DASH);
    expect(formatCompactINR('')).toBe(DASH);
    expect(formatCompactINR('n/a')).toBe(DASH);
  });
});
