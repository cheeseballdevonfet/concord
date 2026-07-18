import type { PayoutDisplayStatus } from '../../api/types';
import { G } from '../../lib/glyphs';

// The row/status vocabulary + redundant cues, ported from the Master Payout
// prototype's meta(): a colored badge (glyph + label), a full-row tint and a
// left mark for exception rows. Status is NEVER conveyed by color alone - the
// label + glyph carry it too (WCAG). 'calculated' (a payable not yet
// reconciled) is a real backend state the design does not name; it gets a
// neutral treatment so it is never mislabeled as reconciled.
export interface PayoutStatusMeta {
  label: string;
  fg: string;
  bg: string;
  row: string;    // full-row background tint (exception rows stand out)
  mark: string;   // left-edge mark color
  glyph: string;  // redundant shape cue
  dot: string;    // audit-timeline dot
}

export function payoutStatusMeta(status: PayoutDisplayStatus): PayoutStatusMeta {
  switch (status) {
    case 'reconciled':
      return {
        label: 'Reconciled', fg: 'var(--ok)', bg: 'var(--ok-bg)',
        row: 'transparent', mark: 'transparent', glyph: G.check, dot: 'var(--ok)',
      };
    case 'hold':
      return {
        label: 'On Hold', fg: 'var(--hold)', bg: 'var(--hold-bg)',
        row: 'var(--hold-row)', mark: 'var(--hold)', glyph: G.doubleBar,
        dot: 'var(--hold)',
      };
    case 'mismatch':
      return {
        label: 'Mismatch', fg: 'var(--bad)', bg: 'var(--bad-bg)',
        row: 'var(--bad-row)', mark: 'var(--bad)', glyph: G.triangle,
        dot: 'var(--bad)',
      };
    case 'pending':
      // DR-1: awaiting the insurer's MIS - a SOFTER state than a mismatch. An
      // accent (info) tone + an ellipsis glyph reads as "waiting", with a subtle
      // left mark but NO loud exception row tint (it is not a discrepancy). The
      // label + glyph carry it, never colour alone (WCAG).
      return {
        label: 'Pending', fg: 'var(--accent)', bg: 'var(--chip)',
        row: 'transparent', mark: 'var(--accent)', glyph: G.ellipsis,
        dot: 'var(--accent)',
      };
    case 'calculated':
      return {
        label: 'Calculated', fg: 'var(--sub)', bg: 'var(--chip)',
        row: 'transparent', mark: 'transparent', glyph: G.bullet,
        dot: 'var(--sub)',
      };
  }
}
