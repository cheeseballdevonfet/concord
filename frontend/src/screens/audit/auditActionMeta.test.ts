import { describe, expect, it } from 'vitest';
import type { AuditAction } from '../../api/types';
import { auditActionMeta } from './auditActionMeta';

const ALL: AuditAction[] = [
  'approval_enqueue', 'approval_approve', 'approval_reject',
  'approval_send_back', 'approval_edit',
];

describe('auditActionMeta', () => {
  it('labels each known approval action in human terms', () => {
    expect(auditActionMeta('approval_enqueue').label).toBe('Enqueued');
    expect(auditActionMeta('approval_approve').label).toBe('Approved');
    expect(auditActionMeta('approval_reject').label).toBe('Rejected');
    expect(auditActionMeta('approval_send_back').label).toBe('Sent back');
    expect(auditActionMeta('approval_edit').label).toBe('Edited');
  });

  it('carries a redundant label + glyph (never colour-only) and token colours', () => {
    for (const a of ALL) {
      const m = auditActionMeta(a);
      expect(m.label.length).toBeGreaterThan(0);
      expect(m.glyph.length).toBeGreaterThan(0);
      expect(m.fg).toMatch(/^var\(--/);
      expect(m.bg).toMatch(/^var\(--/);
    }
  });

  it('gives each known action a distinct colour, glyph and label', () => {
    expect(new Set(ALL.map((a) => auditActionMeta(a).fg)).size).toBe(ALL.length);
    expect(new Set(ALL.map((a) => auditActionMeta(a).glyph)).size).toBe(ALL.length);
    expect(new Set(ALL.map((a) => auditActionMeta(a).label)).size).toBe(ALL.length);
  });

  it('humanises an unknown action instead of crashing (forward-compat)', () => {
    const m = auditActionMeta('recon_release');
    expect(m.label).toBe('Recon release');
    expect(m.fg).toMatch(/^var\(--/);
    expect(m.glyph.length).toBeGreaterThan(0);
  });
});
