import type { AuditAction } from '../../api/types';
import { G } from '../../lib/glyphs';

// Map an AuditLog action code onto a human label + a redundant tone (colour +
// glyph) for the action chip. Reuses the SHARED status vocabulary tokens (the
// same --ok / --hold / --bad / --sub / --chip pairs the payout + recon status
// badges use - never a second palette). Status is NEVER colour-only: the label
// AND the glyph carry it too (WCAG). KNOWN covers EVERY production writer's
// action (DR-2 s37 - the Record<AuditAction, ...> type makes a union member
// without an entry a compile error, so the union in types.ts stays the single
// source). A code not yet in the union (a future writer) renders via a
// humanised fallback so the timeline never crashes on one it does not know.
export interface AuditActionMeta {
  label: string;
  fg: string;
  bg: string;
  glyph: string;
}

const KNOWN: Record<AuditAction, AuditActionMeta> = {
  // PARTNER-PORTAL-1: the portal request flow + the partner-link admin acts.
  portal_ticket_raised: {
    label: 'Partner request raised', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.bullet,
  },
  portal_ticket_resolved: {
    label: 'Partner request answered', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.check,
  },
  user_partner_linked: {
    label: 'Partner login linked', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  user_partner_unlinked: {
    label: 'Partner login unlinked', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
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
  user_bootstrapped: {
    // HOSTED-REAL (s67): an env-driven account provisioned on the hosted
    // boot path (create-or-update + password reset) - a positive admin act,
    // same ok family as user_activated beside it.
    label: 'User bootstrapped', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.plus,
  },
  // Data ingestion (U-2 write sites): staging is neutral; consolidation
  // CREATES the Business-Closure policies money is later computed on (ok).
  ingestion_batch_staged: {
    label: 'Batch staged', fg: 'var(--sub)', bg: 'var(--chip)', glyph: G.plus,
  },
  ingestion_batch_consolidated: {
    label: 'Batch consolidated', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.check,
  },
  // Master onboarding (the resolve-and-recheck loop): a re-validate re-runs
  // name resolution over staged rows (a neutral re-check, not a promotion);
  // creating an insurer / partner / insurer alias mutates a master, so each
  // earns the same legible chips its partner-side twins use.
  ingestion_batch_revalidated: {
    label: 'Batch re-validated', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  insurer_created: {
    label: 'Insurer created', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.plus,
  },
  insurer_alias_added: {
    label: 'Insurer alias added', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  partner_created: {
    label: 'Partner created', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.plus,
  },
  // A correction to a partner's commercial fields steers money (which grid,
  // which tax lines) on every policy that partner writes from here on - amber,
  // so it never reads as routine housekeeping in the trail.
  partner_commercials_updated: {
    label: 'Partner details corrected', fg: 'var(--hold)',
    bg: 'var(--hold-bg)', glyph: G.arrow,
  },
  // The payability switch. Hold-toned in BOTH directions on purpose: turning a
  // partner off stops it earning, turning it back on lets it earn again, and
  // neither is routine housekeeping. The row's before -> after says which way
  // it went, so one label serves both without ever implying the wrong one.
  partner_payable_changed: {
    label: 'Partner payability changed', fg: 'var(--hold)',
    bg: 'var(--hold-bg)', glyph: G.arrow,
  },
  // Reconciliation activities. A hold RELEASE moves money PAST a recorded
  // discrepancy - amber so it never reads as a routine tick.
  recon_run_reconciled: {
    label: 'MIS reconciled', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.check,
  },
  recon_hold_released: {
    label: 'Hold released', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.arrow,
  },
  mis_mapping_created: {
    label: 'Mapping created', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  mis_mapping_changed: {
    label: 'Mapping changed', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  recon_config_created: {
    label: 'Recon threshold set', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  volume_config_created: {
    label: 'Volume setting set', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  document_config_created: {
    label: 'Document detail set', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  // Referral grid changes (M2 upload + the D2 loader's DRAFT path).
  rate_grid_uploaded: {
    label: 'Grid uploaded', fg: 'var(--ink)', bg: 'var(--chip)', glyph: G.plus,
  },
  RATE_DIMENSION_CREATED: {
    label: 'Dimension created', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  RATE_DIMENSION_VOCAB_CHANGED: {
    label: 'Dimension vocab changed', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  RATE_DIMENSION_SOURCE_CHANGED: {
    // The source decides what a dimension derives from - a resolve-path
    // config change, same ink tone as the vocab change beside it.
    label: 'Dimension source changed', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  RATE_DIMENSION_KIND_CHANGED: {
    // The KIND decides HOW a token derives (raw field vs membership vs
    // band vs scope) - a resolve-path change, same ink family.
    label: 'Dimension kind changed', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  MEMBERSHIP_TABLE_CREATED: {
    label: 'Membership table created', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  MEMBERSHIP_ENTRY_CREATED: {
    label: 'Membership entry created', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.bullet,
  },
  MEMBERSHIP_ALIAS_ADDED: {
    // A name mapped IN THE PLATFORM (not loaded from a rate book) - it
    // decides which rate row a real policy hits, so it reads as a config
    // change (ink), distinct from the loader's calmer entry rows.
    label: 'Name mapped to grid row', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  RATE_GRID_VERSION_DRAFTED: {
    label: 'Grid version drafted', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  RATE_GRID_CELL_LOADED: {
    label: 'Grid cell loaded', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.bullet,
  },
  BAND_SCHEME_CREATED: {
    label: 'Band scheme created', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  RATE_GRID_VERSION_ARCHIVED: {
    label: 'Grid version archived', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.dash,
  },
  RATE_GRID_VERSION_ACTIVATED: {
    // Activation puts a grid on the LIVE money path (s62) - ink, with the
    // check carrying "in force" alongside the label, never colour-only.
    label: 'Grid version activated', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.check,
  },
  BAND_SCHEME_SUPERSEDED: {
    // LIFE-PPT-1: a band scheme retired so a corrected one can load - a
    // rate-selection key moved; hold tone, the double bar says "parked".
    label: 'Band scheme superseded', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
  // OPERABILITY-1 slice C: the month load as a staged surface. Four acts,
  // each a human's explicit step; the activation is the money-adjacent one.
  GRID_LOAD_STAGED: {
    label: 'Month load staged', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.bullet,
  },
  GRID_LOAD_DRAFTED: {
    label: 'Month load drafted', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  GRID_LOAD_ACTIVATED: {
    label: 'Month load activated', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.check,
  },
  GRID_LOAD_ABANDONED: {
    label: 'Month load abandoned', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
  MEMBERSHIP_TABLE_ARCHIVED: {
    label: 'Membership table archived', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.dash,
  },
  // Motor basis + partner config.
  MOTOR_BASIS_RULE_LOADED: {
    label: 'Motor basis loaded', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  partner_alias_added: {
    label: 'Alias added', fg: 'var(--sub)', bg: 'var(--chip)', glyph: G.plus,
  },
  partner_alias_removed: {
    label: 'Alias removed', fg: 'var(--bad)', bg: 'var(--bad-bg)',
    glyph: G.triangle,
  },
  PARTNER_SLAB_ASSIGNED: {
    label: 'Slab assigned', fg: 'var(--ink)', bg: 'var(--chip)', glyph: G.arrow,
  },
  PARTNER_SLAB_SEEDED: {
    label: 'Slab seeded', fg: 'var(--sub)', bg: 'var(--chip)', glyph: G.bullet,
  },
  // Partner payout batches (U-10). STAGED is amber: staged-for-send is NOT
  // sent (seam (b)) and must never read as dispatched.
  payout_batch_generated: {
    label: 'Batch generated', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.check,
  },
  payout_batch_staged: {
    label: 'Staged for send', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
  // Taking a staged payout back so it can be corrected. Hold-toned like the
  // staging it reverses: it is a deliberate step backwards on money, and the
  // trail should read it as such rather than as routine housekeeping.
  payout_batch_withdrawn: {
    label: 'Payout withdrawn', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.arrow,
  },
  // Vendor / partner sync (DR-3). Staging is neutral (master untouched);
  // the commit + its per-partner writes mutate the canonical Partner master,
  // so they earn distinct, legible chips (create = ok; code fill = the
  // before->after mutation chip).
  vendor_batch_staged: {
    label: 'Vendor batch staged', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  vendor_batch_committed: {
    label: 'Vendor batch committed', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.check,
  },
  vendor_partner_created: {
    label: 'Partner created (vendor)', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.plus,
  },
  vendor_code_assigned: {
    label: 'Partner code assigned', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  vendor_state_assigned: {
    label: 'Partner state assigned', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.neArrow,
  },
  vendor_gstin_assigned: {
    label: 'Partner GSTIN assigned', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  vendor_pan_assigned: {
    label: 'Partner PAN assigned', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  vendor_address_assigned: {
    label: 'Partner address assigned', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  // Payment ledger (E5). A recorded payment is a positive settlement (ok);
  // TDS / GST deposits are neutral compliance facts (ink). The ledger records
  // facts and executes nothing (seam (b)), so none of these is a loud tone.
  ledger_payment_recorded: {
    label: 'Payment recorded', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.rupee,
  },
  // LEDGER-UX-1: a further transfer added to a part payment's total (a
  // settlement fact, ok) and the audited reset of a wrong payment record (a
  // correction, hold - it takes a recorded payment back to pending).
  ledger_payment_added: {
    label: 'Payment added', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.plus,
  },
  ledger_payment_reset: {
    label: 'Payment record reset', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
  ledger_tds_recorded: {
    label: 'TDS deposited', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.arrow,
  },
  ledger_gst_recorded: {
    label: 'GST deposited', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.check,
  },
  // Document store (E2). Freezing a payout advice / MIS as durable bytes is a
  // benign internal-artifact event (seam (b) uncrossed) - a muted, calm chip.
  document_stored: {
    label: 'Document stored', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  calc_run_executed: {
    // The run that MINTS every figure downstream shows (the DR-2
    // Referral Calculation Execution event) - ink, never a calm bullet.
    label: 'Calculation run', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.divide,
  },
  payout_hold_created: {
    // E7: money withheld at batch generation (the 50/50 renewal hold) -
    // hold-toned, LOUD: withheld money must never read as a calm event.
    label: 'Payout hold created', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
  source_template_proposed: {
    // OPERABILITY-1 slice D: a layout STAGED for review. It writes nothing
    // to the template, so it reads as a calm, ordinary act.
    label: 'Upload layout proposed', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.ellipsis,
  },
  source_template_proposal_discarded: {
    // Closed without applying: nothing changed, and the reason is on the row.
    label: 'Layout proposal discarded', fg: 'var(--faint)', bg: 'var(--chip)',
    glyph: G.times,
  },
  source_template_created: {
    // s71: an inbound column layout put into this database from the tracked
    // data. It steers WHICH COLUMN every field is read from, so it is
    // configuration - legible ink, never a muted bullet.
    label: 'Upload layout added', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  source_template_map_updated: {
    // A column REPOINTED. The command refuses this without --update-map for
    // a reason: a wrong column mis-prices a whole book. Amber, always.
    label: 'Upload layout repointed', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.arrow,
  },
  dev_fixtures_retired: {
    // HOSTED-REAL (s67): the synthetic demo scenario removed / its grid
    // versions archived ahead of real data - a calm housekeeping act.
    label: 'Dev fixtures retired', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.dash,
  },
  insurer_alias_removed: {
    // W-4 (s71): the partner-side twin's tone exactly - unmapping a
    // spelling re-routes every future row carrying it.
    label: 'Insurer alias removed', fg: 'var(--bad)', bg: 'var(--bad-bg)',
    glyph: G.triangle,
  },
  ingestion_batch_retired: {
    // W-6 (s71): a whole upload and the policies it created DELETED. The
    // most destructive act in the product - it never reads as routine.
    label: 'Upload retired', fg: 'var(--bad)', bg: 'var(--bad-bg)',
    glyph: G.minus,
  },
  // HIER-1 team split. Labels mirror hier_reports.ACTION_LABELS (the
  // Changes tab reads the server's own label; this is the audit log's).
  hier_model_set: {
    label: 'Split model set', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.bullet,
  },
  hier_member_added: {
    label: 'Member added', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  hier_member_edited: {
    label: 'Member details changed', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.bullet,
  },
  hier_member_moved: {
    label: 'Member moved', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.bullet,
  },
  hier_member_deactivated: {
    label: 'Member switched off', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
  hier_team_uploaded: {
    label: 'Team list uploaded', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  hier_rule_drafted: {
    label: 'Rule drafted', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.bullet,
  },
  hier_rule_edited: {
    label: 'Rule edited', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.bullet,
  },
  hier_rule_submitted: {
    label: 'Rule sent for approval', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
  hier_rule_approved: {
    label: 'Rule approved', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.check,
  },
  hier_rule_rejected: {
    label: 'Rule rejected', fg: 'var(--bad)', bg: 'var(--bad-bg)',
    glyph: G.minus,
  },
  hier_rule_discarded: {
    label: 'Rule discarded', fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.minus,
  },
  hier_split_run: {
    label: 'Split worked out', fg: 'var(--ok)', bg: 'var(--ok-bg)',
    glyph: G.check,
  },
  hier_logins_made: {
    label: 'Member logins made', fg: 'var(--ink)', bg: 'var(--chip)',
    glyph: G.plus,
  },
  hier_login_password_reset: {
    label: 'Member password replaced', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.bullet,
  },
  hier_login_switched: {
    label: 'Member login switched on or off', fg: 'var(--hold)', bg: 'var(--hold-bg)',
    glyph: G.doubleBar,
  },
};

/** Humanise an unknown action code: 'recon_release' -> 'Recon release';
 *  an UPPERCASE code ('GRID_FROZEN') lowercases first -> 'Grid frozen'. */
function humanise(action: string): string {
  const words = action.replace(/^approval_/, '').replace(/_/g, ' ').trim();
  const lower = words === words.toUpperCase() ? words.toLowerCase() : words;
  return lower ? lower.charAt(0).toUpperCase() + lower.slice(1) : action;
}

export function auditActionMeta(action: string): AuditActionMeta {
  return KNOWN[action as AuditAction] ?? {
    label: humanise(action), fg: 'var(--sub)', bg: 'var(--chip)',
    glyph: G.bullet,
  };
}
