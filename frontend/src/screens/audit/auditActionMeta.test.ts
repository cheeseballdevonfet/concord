import { describe, expect, it } from 'vitest';
import type { AuditAction } from '../../api/types';
import { auditActionMeta } from './auditActionMeta';

const ALL: AuditAction[] = [
  'approval_enqueue', 'approval_approve', 'approval_reject',
  'approval_send_back', 'approval_edit',
];

// DR-2 s37: every production writer's action code (the types.ts union; the
// Record type makes a missing KNOWN entry a compile error - this list guards
// the LABELS stay human, not humanised codes).
const BROADENED: AuditAction[] = [
  'calc_config_created', 'calc_config_changed', 'calc_config_deleted',
  'user_activated', 'user_deactivated', 'user_role_changed',
  'user_bootstrapped',
  'ingestion_batch_staged', 'ingestion_batch_consolidated',
  'ingestion_batch_revalidated',
  'insurer_created', 'insurer_alias_added', 'partner_created',
  'partner_commercials_updated', 'partner_payable_changed',
  'payout_batch_withdrawn',
  'recon_run_reconciled', 'recon_hold_released',
  'mis_mapping_created', 'mis_mapping_changed', 'recon_config_created',
  'document_config_created', 'volume_config_created',
  'rate_grid_uploaded', 'payout_batch_generated', 'payout_batch_staged',
  'partner_alias_added', 'partner_alias_removed',
  'PARTNER_SLAB_ASSIGNED', 'PARTNER_SLAB_SEEDED', 'MOTOR_BASIS_RULE_LOADED',
  'RATE_DIMENSION_CREATED', 'RATE_DIMENSION_VOCAB_CHANGED',
  'RATE_DIMENSION_SOURCE_CHANGED', 'RATE_DIMENSION_KIND_CHANGED',
  'MEMBERSHIP_TABLE_CREATED', 'MEMBERSHIP_ENTRY_CREATED',
  'MEMBERSHIP_ALIAS_ADDED',
  'BAND_SCHEME_CREATED',
  'RATE_GRID_VERSION_DRAFTED', 'RATE_GRID_CELL_LOADED',
  'RATE_GRID_VERSION_ARCHIVED', 'RATE_GRID_VERSION_ACTIVATED',
  'BAND_SCHEME_SUPERSEDED',
  'GRID_LOAD_STAGED', 'GRID_LOAD_DRAFTED', 'GRID_LOAD_ACTIVATED',
  'GRID_LOAD_ABANDONED', 'MEMBERSHIP_TABLE_ARCHIVED',
  'vendor_batch_staged', 'vendor_batch_committed',
  'vendor_partner_created', 'vendor_code_assigned', 'vendor_state_assigned',
  'vendor_gstin_assigned', 'vendor_pan_assigned', 'vendor_address_assigned',
  'ledger_payment_recorded', 'ledger_tds_recorded', 'ledger_gst_recorded',
  'ledger_payment_added', 'ledger_payment_reset',
  'document_stored',
  'calc_run_executed',
  'payout_hold_created',
  'source_template_created', 'source_template_map_updated',
  'source_template_proposed', 'source_template_proposal_discarded',
  'insurer_alias_removed',
  'ingestion_batch_retired',
  'dev_fixtures_retired',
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

  it('gives every broadened production action a human label + tokens (DR-2)', () => {
    for (const a of BROADENED) {
      const m = auditActionMeta(a);
      // A KNOWN label is authored, never the raw code or a shouting fallback.
      expect(m.label).not.toBe(a);
      expect(m.label).not.toMatch(/_/);
      expect(m.label).not.toMatch(/^[A-Z ]+$/);
      expect(m.glyph.length).toBeGreaterThan(0);
      expect(m.fg).toMatch(/^var\(--/);
      expect(m.bg).toMatch(/^var\(--/);
    }
  });

  it('spot-checks broadened labels + the LOUD tones', () => {
    expect(auditActionMeta('ingestion_batch_consolidated').label)
      .toBe('Batch consolidated');
    expect(auditActionMeta('recon_run_reconciled').label).toBe('MIS reconciled');
    // A hold release moves money past a discrepancy - amber, never calm.
    expect(auditActionMeta('recon_hold_released').fg).toBe('var(--hold)');
    // Staged-for-send is NOT sent (seam (b)) - amber, never ok-green.
    expect(auditActionMeta('payout_batch_staged').fg).toBe('var(--hold)');
    expect(auditActionMeta('partner_alias_removed').fg).toBe('var(--bad)');
  });

  it('humanises an UPPERCASE unknown code without shouting', () => {
    expect(auditActionMeta('GRID_VERSION_FROZEN').label)
      .toBe('Grid version frozen');
  });
});
