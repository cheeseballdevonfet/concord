import { describe, expect, it } from 'vitest';
import type { MatchResult } from '../../api/types';
import { reconResultMeta } from './reconStatusMeta';

const ALL: MatchResult[] = ['MATCHED', 'MISMATCH', 'NOT_FOUND'];

describe('reconResultMeta', () => {
  it('labels each match result in recon terms', () => {
    expect(reconResultMeta('MATCHED').label).toBe('Matched');
    expect(reconResultMeta('MISMATCH').label).toBe('Mismatch');
    expect(reconResultMeta('NOT_FOUND').label).toBe('Not found');
  });

  it('leaves a matched row calm and tints exception rows LOUD', () => {
    expect(reconResultMeta('MATCHED').row).toBe('transparent');
    expect(reconResultMeta('MATCHED').mark).toBe('transparent');
    for (const r of ['MISMATCH', 'NOT_FOUND'] as MatchResult[]) {
      expect(reconResultMeta(r).row).not.toBe('transparent');
      expect(reconResultMeta(r).mark).not.toBe('transparent');
    }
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
