import type { NotificationKind, NotificationSeverity } from '../../api/types';
import { G } from '../../lib/glyphs';

// Presentation metadata for a notification (U-8). Two orthogonal maps, each a
// SINGLE source so they cannot drift:
//   - the GLYPH comes from the event KIND (what happened);
//   - the TONE (colour) comes from the row SEVERITY (how loud), reusing the
//     SHARED status vocabulary tokens (--ok / --hold / --bad / --accent - the
//     same pairs the payout + recon status badges use, never a second palette).
// Severity is never colour-only: the card carries the severity LABEL and the
// kind glyph too (WCAG). Unknown kinds / severities fall back gracefully so a
// future emit code renders instead of crashing the feed.

const KIND_GLYPH: Record<NotificationKind, string> = {
  RECON_MISMATCH: G.triangle,
  RECON_HOLD_RELEASED: G.check,
  RECON_HOLD_AGED: G.doubleBar,   // DR-1: a hold aged past the SLA (still held)
  INGEST_CONSOLIDATED: G.check,
  INGEST_FAILED: G.triangle,
  APPROVAL_ADVANCED: G.arrow,
  APPROVAL_APPROVED: G.check,
  APPROVAL_REJECTED: G.times,
  APPROVAL_SENT_BACK: G.doubleBar,
};

/** The icon glyph for an event kind (falls back to a bullet for an unknown
 *  code, so a newly-added kind never breaks the feed). */
export function kindGlyph(kind: string): string {
  return KIND_GLYPH[kind as NotificationKind] ?? G.bullet;
}

export type Tone = 'info' | 'warn' | 'critical';

export interface SeverityMeta {
  tone: Tone;
  fg: string;
  bg: string;
}

const SEVERITY: Record<NotificationSeverity, SeverityMeta> = {
  INFO: { tone: 'info', fg: 'var(--accent)', bg: 'var(--chip)' },
  WARNING: { tone: 'warn', fg: 'var(--hold)', bg: 'var(--hold-bg)' },
  CRITICAL: { tone: 'critical', fg: 'var(--bad)', bg: 'var(--bad-bg)' },
};

/** The tone (colour tokens) for a severity (falls back to INFO's neutral tone
 *  for an unknown value). */
export function severityMeta(severity: string): SeverityMeta {
  return SEVERITY[severity as NotificationSeverity] ?? SEVERITY.INFO;
}
