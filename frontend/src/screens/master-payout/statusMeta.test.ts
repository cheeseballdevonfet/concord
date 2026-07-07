import { describe, expect, it } from 'vitest';
import type { PayoutDisplayStatus } from '../../api/types';
import { payoutStatusMeta } from './statusMeta';
import { formatMoney, formatSignedMoney, DASH, MINUS } from '../../lib/format';

const ALL: PayoutDisplayStatus[] = ['reconciled', 'hold', 'mismatch', 'calculated'];

describe('payoutStatusMeta', () => {
  it('gives every status a non-empty label AND glyph (redundant, never color-only)', () => {
    for (const s of ALL) {
      const m = payoutStatusMeta(s);
      expect(m.label.length).toBeGreaterThan(0);
      expect(m.glyph.length).toBeGreaterThan(0);
      expect(m.fg).toMatch(/^var\(--/);
    }
  });

  it('tints exception rows and leaves clean rows transparent', () => {
    expect(payoutStatusMeta('reconciled').row).toBe('transparent');
    expect(payoutStatusMeta('hold').row).not.toBe('transparent');
    expect(payoutStatusMeta('mismatch').row).not.toBe('transparent');
  });

  it('gives each status a distinct label + glyph', () => {
    const labels = new Set(ALL.map((s) => payoutStatusMeta(s).label));
    const glyphs = new Set(ALL.map((s) => payoutStatusMeta(s).glyph));
    expect(labels.size).toBe(ALL.length);
    expect(glyphs.size).toBe(ALL.length);
  });
});

describe('money formatting (NO SILENT WRONG PAYOUT)', () => {
  it('renders a dash for a null/held figure, never a fabricated 0', () => {
    expect(formatMoney(null)).toBe(DASH);
    expect(formatMoney('')).toBe(DASH);
    expect(formatMoney(undefined)).toBe(DASH);
    expect(formatSignedMoney(null)).toBe(DASH);
  });

  it('formats an exact-decimal string with Indian grouping + paise', () => {
    // 23802.04 -> grouped "23,802.04" (lakh grouping kicks in above 99,999).
    expect(formatMoney('23802.04')).toContain('23,802.04');
    expect(formatMoney('1234567.89')).toContain('12,34,567.89');
  });

  it('prefixes a true minus for a negative signed amount', () => {
    expect(formatSignedMoney('-200.00').startsWith(MINUS)).toBe(true);
    expect(formatSignedMoney('200.00').startsWith(MINUS)).toBe(false);
  });
});
