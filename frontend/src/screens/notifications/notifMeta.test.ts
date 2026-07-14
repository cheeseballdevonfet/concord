import { describe, expect, it } from 'vitest';
import type { NotificationKind, NotificationSeverity } from '../../api/types';
import { kindGlyph, severityMeta } from './notifMeta';

const KINDS: NotificationKind[] = [
  'RECON_MISMATCH', 'RECON_HOLD_RELEASED', 'INGEST_CONSOLIDATED',
  'INGEST_FAILED', 'APPROVAL_ADVANCED', 'APPROVAL_APPROVED',
  'APPROVAL_REJECTED', 'APPROVAL_SENT_BACK',
];
const SEVERITIES: NotificationSeverity[] = ['INFO', 'WARNING', 'CRITICAL'];

describe('notifMeta', () => {
  it('gives every known kind a non-empty glyph', () => {
    for (const k of KINDS) expect(kindGlyph(k).length).toBeGreaterThan(0);
  });

  it('falls back (never crashes) on an unknown kind', () => {
    expect(kindGlyph('SOME_FUTURE_KIND').length).toBeGreaterThan(0);
  });

  it('maps each severity onto a distinct tone with token colours', () => {
    for (const s of SEVERITIES) {
      const m = severityMeta(s);
      expect(m.fg).toMatch(/^var\(--/);
      expect(m.bg).toMatch(/^var\(--/);
    }
    expect(new Set(SEVERITIES.map((s) => severityMeta(s).tone)).size)
      .toBe(SEVERITIES.length);
  });

  it('falls back to the neutral info tone on an unknown severity', () => {
    expect(severityMeta('WHATEVER').tone).toBe('info');
  });
});
