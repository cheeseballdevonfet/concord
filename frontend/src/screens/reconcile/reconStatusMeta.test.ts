import { describe, expect, it } from 'vitest';
import type { MatchResult } from '../../api/types';
import { reconResultMeta } from './reconStatusMeta';

const ALL: MatchResult[] = ['MATCHED', 'MISMATCH', 'NOT_FOUND'];

describe('reconResultMeta', () => {
  it('labels each match result in recon terms', () => {
    expect(reconResultMeta('MATCHED').label).toBe('Matched');
    expect(reconResultMeta('MISMATCH').label).toBe('Mismatch');
    // DR-1: NOT_FOUND presents as the softer 'Pending' (awaiting insurer).
    expect(reconResultMeta('NOT_FOUND').label).toBe('Pending');
  });

  it('leaves matched calm, tints a MISMATCH LOUD, and keeps PENDING soft', () => {
    expect(reconResultMeta('MATCHED').row).toBe('transparent');
    expect(reconResultMeta('MATCHED').mark).toBe('transparent');
    // A genuine discrepancy is a LOUD exception row (tint + mark).
    expect(reconResultMeta('MISMATCH').row).not.toBe('transparent');
    expect(reconResultMeta('MISMATCH').mark).not.toBe('transparent');
    // DR-1: pending (NOT_FOUND) is softer - NO loud row tint, but a subtle
    // accent mark so it still stands apart from a clean matched row.
    expect(reconResultMeta('NOT_FOUND').row).toBe('transparent');
    expect(reconResultMeta('NOT_FOUND').mark).not.toBe('transparent');
  });

  it('carries a redundant label + glyph (never colour-only) and a token fg', () => {
    for (const r of ALL) {
      const m = reconResultMeta(r);
      expect(m.label.length).toBeGreaterThan(0);
      expect(m.glyph.length).toBeGreaterThan(0);
      expect(m.fg).toMatch(/^var\(--/);
    }
  });

  it('reuses the shared vocabulary with a distinct colour per result', () => {
    const fgs = new Set(ALL.map((r) => reconResultMeta(r).fg));
    expect(fgs.size).toBe(ALL.length);
  });
});
