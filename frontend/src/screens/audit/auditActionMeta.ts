import type { AuditAction } from '../../api/types';
import { G } from '../../lib/glyphs';

// Map an AuditLog action code onto a human label + a redundant tone (colour +
// glyph) for the action chip. Reuses the SHARED status vocabulary tokens (the
// same --ok / --hold / --bad / --sub / --chip pairs the payout + recon status
// badges use - never a second palette). Status is NEVER colour-only: the label
// AND the glyph carry it too (WCAG). An UNKNOWN action (when recon / ingestion /
// config audit-write coverage broadens - the documented follow-up) renders via a
// humanised fallback so the timeline never crashes on a code it does not know.
export interface AuditActionMeta {
  label: string;
  fg: string;
  bg: string;
  glyph: string;
}

const KNOWN: Record<AuditAction, AuditActionMeta> = {
  approval_enqueue: {
    label: 'Enqueued', fg: 'var(--sub)', bg: 'var(--chip)', glyph: G.bullet,
  },
  approval_approve: {
    label: 'Approved', fg: 'var(--ok)', bg: 'var(--ok-bg)', glyph: G.check,
  },
  approval_reject: {
    label: 'Rejected', fg: 'var(--bad)', bg: 'var(--bad-bg)', glyph: G.triangle,
  },
  approval_send_back: {
    label: 'Sent back', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
  approval_edit: {
    // The before->after arrow reads the money override this row expands to show.
    label: 'Edited', fg: 'var(--ink)', bg: 'var(--chip)', glyph: G.arrow,
  },
  // Calc-config writes (U-6 append path + the admin create/change/delete) - a
  // money rule the engine reads changed, so it earns a distinct, legible chip.
  calc_config_created: {
    label: 'Config set', fg: 'var(--ink)', bg: 'var(--chip)', glyph: G.plus,
  },
  calc_config_changed: {
    label: 'Config changed', fg: 'var(--ink)', bg: 'var(--chip)', glyph: G.arrow,
  },
  calc_config_deleted: {
    label: 'Config removed', fg: 'var(--bad)', bg: 'var(--bad-bg)',
    glyph: G.triangle,
  },
  // User & role administration (U-7). Activation enables a login (positive);
  // deactivation restricts one (a hold, not an error); a role change is a
  // before->after mutation (same neutral chip the config/approval edits use).
  user_activated: {
    label: 'User activated', fg: 'var(--ok)', bg: 'var(--ok-bg)', glyph: G.check,
  },
  user_deactivated: {
    label: 'User deactivated', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
  user_role_changed: {
    label: 'Role changed', fg: 'var(--ink)', bg: 'var(--chip)', glyph: G.arrow,
  },
};

/** Humanise an unknown action code: 'recon_release' -> 'Recon release'. */
function humanise(action: string): string {
  const words = action.replace(/^approval_/, '').replace(/_/g, ' ').trim();
  return words ? words.charAt(0).toUpperCase() + words.slice(1) : action;
}

export function auditActionMeta(action: string): AuditActionMeta {
  return KNOWN[action as AuditAction] ?? {
    label: humanise(action), fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.bullet,
  };
}
