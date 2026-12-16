// Types mirror the DRF API shapes exactly (backend/core/serializers.py +
// views.py). The domain choice sets are single-sourced in the backend
// (backend/core/models.py TextChoices); these string unions must track them.

// 'PARTNER' (PARTNER-PORTAL-1): a portal-only login - the server's
// InternalSurface default refuses it on every internal endpoint; the
// SPA routes it to /portal and nowhere else (server enforces anyway).
// 'MEMBER' (HIER-1): a partner's own team member - refused everywhere but
// /api/member/ (core.permissions.MemberSurface); the SPA routes it to /me.
export type Role = 'ADMIN' | 'OPERATIONS' | 'FINANCE' | 'VIEWER' | 'PARTNER'
  | 'MEMBER';
export type ProductLine = 'HEALTH' | 'MOTOR' | 'LIFE' | 'SME' | 'TRAVEL';
export type PartnerType = 'TYPE_1' | 'TYPE_2';

export interface Me {
  id: number;
  username: string;
  name: string;
  email: string;
  role: Role;
  role_label: string;
  /** PARTNER-PORTAL-1: set on a linked partner login; null for staff. */
  partner_id: number | null;
  partner_name: string | null;
  /** HIER-1: set on a team member's login; null for everyone else. */
  member_id: number | null;
  member_code: string | null;
}

export interface MeResponse {
  authenticated: boolean;
  user: Me | null;
}


export interface TdsConfig { key: string; label: string; pct: string | null; }

/** The composite Master Payout row status (single-sourced server-side in
 *  core/payouts.py): calc HOLD x reconciliation MatchResult x payout hold. */
export type PayoutDisplayStatus =
  | 'reconciled' | 'hold' | 'mismatch' | 'pending' | 'calculated';

export type CommissionStatus =
  | 'CALCULATED' | 'HOLD' | 'APPROVED' | 'REJECTED';

/** One Master Payout table row (GET /api/payouts/). Money fields are exact-
 *  decimal STRINGS ("23802.04") or NULL - a null is a HELD/unresolved figure
 *  the UI renders as a dash + reason, never a fabricated number. */
export interface PayoutRow {
  id: number;
  policy_no: string;
  partner: string;
  product: ProductLine;
  product_label: string;
  segment: string;
  insurer: string;
  net_premium: string | null;
  rate_used: string | null;       // PERCENT units ("17.0000")
  gross_referral: string | null;
  gst_amount: string | null;
  tds_pct: string | null;
  tds_amount: string | null;
  net_payable: string | null;
  status: CommissionStatus;        // raw CommissionStatus
  display_status: PayoutDisplayStatus;
  status_label: string;
  current_step: string;
  step_label: string;
  hold_reason: string;
  zero_payout: ZeroPayoutFlag | null;
  /** PAY-7 (AUD-P6-001): the partner is marked NON-PAYABLE, so the calc run
   *  SKIPS this policy and generate REFUSES the batch - correctly, and until
   *  s97 invisibly. Null for every ordinary partner. */
  non_payable: NonPayableFlag | null;
  /** s101: the figure came from a RateRule, not a grid cell. Null for every
   *  ordinary row. */
  rule_priced: RulePricedFlag | null;
  /** s102: the latest audited money EDIT on this record - the figure is an
   *  override, NOT the grid's. Null for every ordinary row. */
  money_edited: MoneyEditedFlag | null;
}

/**
 * s102 (the UI lens): an approver's EDIT replaces the figures but the screens
 * showed the edited 4% exactly like a grid 4%, with the before/after buried
 * in the history payload. Server-authored (approvals.money_edit_for) and
 * rendered verbatim on the chain, the sheet, the queue, the review pane and
 * the drawer - one wording. Informs; never blocks.
 */
export interface MoneyEditedFlag {
  actor: string;
  step: string;
  when: string;
  comment: string;
  /** Money fields the edit touched, as the server stored them. */
  before: Record<string, string | null>;
  after: Record<string, string | null>;
  /** The full sentence to show verbatim. */
  note: string;
}

/**
 * PAY-7 / AUD-P6-001: WHY a row never acquires a figure. The switch has been
 * enforced since s91 (calc_runs skips the policy, invoices.generate_batch
 * refuses the batch) and appeared in no serializer, view or frontend file -
 * so BeyondSure's own in-house book (D-04) was blocked in code and silent on
 * every screen. `note` is the server's own refusal sentence, verbatim.
 */
export interface NonPayableFlag {
  partner: string;
  reason: string;
  note: string;
}

/**
 * AUD-B4-001 (s92): the server's verdict that a row PAYS NOTHING on a real
 * premium. A zero rate raises no hold, keeps a full and self-consistent money
 * set, and therefore looks exactly like a completed row - the only failure
 * shape that is silent. NULL on every ordinary row.
 *
 * The UI RENDERS this; it never derives it. `note` is authored server-side
 * (zero_sweep.flag_for) precisely so the chip, the drawer and the approval
 * pane cannot word the same fact three different ways.
 */
export interface ZeroPayoutFlag {
  kind: 'zero_rate' | 'zero_gross' | 'zero_net';
  kind_label: string;
  /** true = the engine recorded a rule for it (a code-change NIL). */
  explained: boolean;
  /** Which grid cell / rule produced the zero. */
  provenance: string;
  /** The full sentence to show verbatim. */
  note: string;
}

/**
 * s101 (D-26 amended): this record was priced by a terminal RateRule, not by
 * a grid cell - the SAAS portability 5% is the first. NULL on an ordinary
 * record. Server-authored (rate_rules.flag_for) and rendered verbatim: the
 * approval chain is the review Pooja asked for, and the reviewer must SEE
 * that the figure came from a rule and why. It informs; it never blocks.
 */
export interface RulePricedFlag {
  code: string;
  outcome: string;
  /** PERCENT units for FORCE_RATE ("5.0000"); null for NIL / HOLD. */
  value: string | null;
  /** The rule's own reason, verbatim. */
  reason: string;
  /** The full sentence to show verbatim. */
  note: string;
}

export interface PayoutCounts {
  all: number;
  reconciled: number;
  hold: number;
  mismatch: number;
  pending: number;      // DR-1: awaiting-insurer (NOT_FOUND) rows
  calculated: number;
}

export interface PayoutListResponse {
  cycle: string;
  counts: PayoutCounts;
  /** Role-aware, sent by the server (calc_runs.can_run_calc - Finance/Admin).
   *  The screen MIRRORS this; the run endpoint stays the enforcement point. */
  can_run_calc: boolean;
  /** Role-aware, sent by the server (approvals.can_act for the FIRST chain
   *  step - Operations/Admin, NOT Finance, which owns the later stages). The
   *  screen MIRRORS this; the submit endpoint stays the enforcement point. */
  can_submit: boolean;
  results: PayoutRow[];
}

/** What one calculation run did (calc_runs.RunSummary.as_dict). Every number
 *  is the server's count of what happened; the UI words it (runLogic.ts) and
 *  re-derives nothing. `skipped` is keyed by the server's stable skip reasons
 *  (approved / rejected / in_chain / batched / recon_verified). */
export interface CalcRunSummary {
  cycle: string;
  scope: number;
  computed: number;
  calculated: number;
  held: number;
  created: number;
  to_hold: number;
  to_calculated: number;
  unchanged: number;
  recon_stale: number;
  /** The run-site hold guards, in the order calc_runs applies them (zero
   *  sweep -> zero premium -> twin premium -> Fire remark -> multi-year
   *  base -> cancellation -> PA row). Counts of records this run routed to
   *  HOLD by each, and a sample of their ids. Mirrors RunSummary.as_dict
   *  key for key (docs/PROPAGATION_MAP.md, run-site guards). */
  zero_held: number;
  zero_held_ids: number[];
  zero_premium_held: number;
  zero_premium_held_ids: number[];
  twin_premium_held: number;
  twin_premium_held_ids: number[];
  remark_held: number;
  remark_held_ids: number[];
  multi_year_held: number;
  multi_year_held_ids: number[];
  cancelled_held: number;
  cancelled_held_ids: number[];
  pa_row_held: number;
  pa_row_held_ids: number[];
  skipped_total: number;
  skipped: Record<string, number>;
  skipped_ids: Record<string, number[]>;
}

export interface RateGridRef {
  id: number;
  label: string;            // "HLT-2026-07"
  product: ProductLine;
  effective_month: string;  // ISO date
}

export interface ReconciliationSummary {
  cycle_month: string;
  match_result: 'MATCHED' | 'MISMATCH' | 'NOT_FOUND';
  match_result_label: string;
  outgoing_commission: string | null;  // our Master Payout figure
  outgoing_basis: string;
  incoming_commission: string | null;  // insurer MIS
  commission_margin: string | null;    // incoming - outgoing
  insurer_premium: string | null;
  premium_variance: string | null;
  premium_matched: boolean | null;
  payout_hold: boolean;
  hold_state: string;
  hold_reason: string;
  released_by: string | null;
  released_at: string | null;
}

export interface AuditEvent {
  // 'ledger' (E5) = a recorded payment / TDS / GST compliance fact, built
  // server-side by ledger.compliance_history in this same shape.
  kind: 'calc' | 'hold' | 'approval' | 'recon' | 'release' | 'ledger';
  what: string;
  /** LEDGER-UX-1: the recorded fact's own evidence (a ledger event's amount,
   *  date and reference), shown under `what`. Absent on other kinds. */
  detail?: string | null;
  who: string;
  when: string;          // ISO datetime
  result?: string;
}

/** E7: a record's ACTIVE payout-layer hold (the 50/50 renewal hold derived
 * at batch generation) - the drawer's provenance line. Null = no hold. */
export interface PayoutHold5050 {
  kind: string;                  // HoldKind member (RENEWAL_5050)
  kind_label: string;
  held_amount: string;           // held GROSS (before TDS/GST - the Q3 rule)
  hold_pct: string;
  batch_id: number;
  run_no: number;
  created_at: string;
}

/** One record's full explainability payload (GET /api/payouts/:id/). */
export interface PayoutDetail extends PayoutRow {
  final_referral: string | null;
  incoming_commission: string | null;
  partner_type: PartnerType;
  partner_type_label: string;
  tds_basis: string;
  tds_basis_label: string;
  gst_registered: boolean;
  calc_basis: string;
  // s107 motor release: the figure the chain's first row multiplies -
  // od_amount for an OD-basis motor row, net premium everywhere else.
  calc_base: { field: string; label: string; value: string | null } | null;
  rate_grid: RateGridRef | null;
  reconciliation: ReconciliationSummary | null;
  audit: AuditEvent[];
  payout_hold: PayoutHold5050 | null;
  updated_at: string;
  // U-1(ii): the policy's grid-resolution keys + A1 output-contract
  // provenance. source_gst_amount is the POLICY's source-reported GST -
  // distinct from the record's computed gst_amount.
  vehicle_type: string;
  ppt: number | null;
  od_amount: string | null;
  tp_amount: string | null;
  source_gst_amount: string | null;
  customer_name: string;
  login_date: string | null;
  ncb: string;
  pt: number | null;
  lead_status: string;
  remark: string;
  product_attributes: Record<string, string>;
  /** REC-1 (GAP-S5a screens): what the drawer's "Record cancellation" act
   *  posts (policy_id), what decides its consequence line (the payout batch
   *  - `paid` is recoveries.is_paid: a non-DRAFT batch), the read-only chip
   *  once a cancellation exists, and whether THIS user may record (the
   *  closure write tier; the server re-enforces at the POST). */
  policy_id: number;
  payout_batch: PayoutBatchRef | null;
  cancellation: CancellationRef | null;
  can_record_cancellation: boolean;
  /** HOLD-CONFIRM-1: what this held record can be confirmed as, for this
   *  user (no options outside the money tier). */
  hold_confirm?: HoldConfirmOutlook;
  /** PREM-FIX-SCREEN: whether this user may correct the policy's base, and
   *  why not right now (null when it may). */
  premium_correction?: PremiumCorrectionOutlook;
  /** PAYOUT-UNLINK-SCREEN: whether this user may take the record out of
   *  the payout it is in, and why not right now (null when it may). */
  payout_unlink?: PayoutUnlinkOutlook;
  /** REL-DRAWER-1: the open reconciliation hold THIS user may release from
   *  the drawer (Finance / Admin), or null. */
  recon_release?: { item_id: number } | null;
  /** REL-DRAWER-1: whether THIS user may send this record for approval now
   *  (CALCULATED, not in the chain, first-step role). */
  can_send_for_approval?: boolean;
}

export interface PayoutUnlinkOutlook {
  in_payout: boolean;
  can_unlink: boolean;
  blocked: string | null;
  batch_id: number | null;
  batch_status: string | null;
}

export interface PayoutUnlinkResult {
  record_id: number;
  batch_id: number;
  message: string;
}

export interface PremiumCorrectionOutlook {
  can_correct: boolean;
  blocked: string | null;
  net_premium: string | null;
  od_amount: string | null;
}

export interface PremiumCorrectionResult {
  record_id: number;
  changed: Record<string, { from: string | null; to: string }>;
  message: string;
}

/** One figure the confirm dialog shows (a decimal string). */
export interface HoldConfirmFact {
  label: string;
  amount: string;
}

/** A confirmation the server offers on a held record - every word is the
 *  server's (core/hold_confirm.py). */
export interface HoldConfirmOption {
  kind: 'nil' | 'od_base' | 'multi_year_full' | 'multi_year_divide'
    | 'twin_base' | 'withdraw_nil' | 'withdraw_od_base'
    | 'withdraw_multi_year_full' | 'withdraw_twin_base';
  button: string;
  title: string;
  facts: HoldConfirmFact[];
  consequence: string;
  warning: string;
  /** MY-1: the option asks for a policy term in whole years (pre-filled
   *  from the file's PT when it has one). */
  term?: HoldConfirmTerm;
}

export interface HoldConfirmTerm {
  label: string;
  min: number;
  max: number;
  value: number | null;
}

export interface HoldConfirmOutlook {
  can_confirm: boolean;
  options: HoldConfirmOption[];
  /** Confirmations already on the policy that the next run will price. */
  recorded: string[];
  min_reason: number;
  max_reason: number;
}

export interface HoldConfirmResult {
  record_id: number;
  policy_no: string;
  kind: string;
  message: string;
}

export interface PayoutBatchRef {
  id: number;
  month: string;          // YYYY-MM-DD (first of the cycle month)
  run_no: number;
  status: string;         // PayoutBatchStatus
  status_label: string;
  paid: boolean;          // recoveries.is_paid - the ONE definition
}

export interface CancellationRef {
  id: number;
  cancelled_on: string;   // YYYY-MM-DD
  source: CancellationSource;
  source_label: string;
  reference: string;
  note: string;
  recovery: RecoveryRow | null;
}

// ---- REC-1 - Recoveries (GAP-S5a R1+R2; GET /api/recoveries/, the three
// acts). A cancellation is a FACT a human records with its source; its
// Recovery is the money consequence with a lifecycle. Every money value is
// the server's exact-decimal string; the UI formats, never computes.
export type RecoveryStatus =
  | 'NOTHING_PAID' | 'OPEN' | 'APPLIED' | 'RECOVERED_DIRECT' | 'WRITTEN_OFF';
export type CancellationSource =
  | 'INSURER_STATEMENT' | 'CLOSURE_SHEET' | 'PARTNER' | 'OTHER';

export interface RecoveryRow {
  id: number;
  cancellation_id: number;
  policy_id: number;
  policy_no: string;
  partner: string;
  partner_id: number;
  insurer: string;
  product: ProductLine;
  cancelled_on: string;
  source: CancellationSource;
  source_label: string;
  reference: string;
  note: string;
  recorded_by: string | null;
  recorded_at: string | null;
  record_status_at_recording: string;
  paid_at_recording: boolean;
  insurer_recovered_amount: string | null;
  recovery_cycle: string;            // YYYY-MM-DD, the cycle it nets in (D-46)
  status: RecoveryStatus;
  status_label: string;
  gross_referral: string | null;
  gst_amount: string | null;
  tds_amount: string | null;
  net_payable: string | null;        // what was PAID, copied - the claim
  cycles_carried: number;            // live for an OPEN row (R2)
  direct_due: boolean;               // D-35 as a read (R2)
  applied_batch_id: number | null;
  applied_batch_month: string | null;
  settled_on: string | null;
  settled_reference: string;
  settled_by: string | null;
  settled_note: string;
}

export interface RecoveryTotals {
  count: number;
  nothing_paid_count: number;
  open_count: number;
  open_net: string | null;
  recovered_count: number;
  recovered_net: string | null;
  written_off_count: number;
  insurer_recovered: string | null;
  insurer_stated_count: number;
  applied_count: number;
  applied_net: string | null;
  carried_count: number;
  direct_due_count: number;
  direct_due_net: string | null;
}

export interface RecoveryIndex {
  cycle: string;
  recoveries: RecoveryRow[];
  totals: RecoveryTotals;
  statuses: { value: RecoveryStatus; label: string }[];
  sources: { value: CancellationSource; label: string }[];
  direct_recovery_after_cycles: number;
  can_record: boolean;
  can_settle: boolean;
}

export interface CancellationBody {
  policy_id: number;
  cancelled_on: string;
  source: string;
  reference?: string;
  note?: string;
  insurer_recovered_amount?: string;
}

export interface SettleDirectBody {
  settled_on: string;
  reference: string;
  note?: string;
}

export interface WriteOffBody { note: string; }

export interface CalcConfig {
  cycle: string;
  gst_pct: string | null;
  renewal_hold_pct: string | null;
  // No 'tiers': the partner tier is baked into the per-partner-type grid rate
  // (session-20 candidate re-bless), so there is no separate tier percentage.
  tds: TdsConfig[];
}

// ---- Calc Config screen (GET /api/config/history/, POST /api/config/append/)
// The row-level versioned money rules (U-6, spec screen 14). engine_status is
// scope-honest: READ = consumed every calc; read_payout = consumed by the
// PAYOUT layer since E7 (the 50/50 hold at batch generation - the frozen
// engine resolves but does not read it); resolved_unused = resolved but the
// consumer is deferred; retired = retained-but-unread since s20 (tier baked
// into the grid). Only CONSUMED keys (read / read_payout) are writable -
// writing an unread key would be false provenance. The UI recomputes NO money.
export type ConfigEngineStatus =
  | 'read' | 'read_payout' | 'resolved_unused' | 'retired';

export interface CalcConfigVersion {
  id: number;
  value: string;              // percent units, exact-decimal string
  effective_month: string;    // YYYY-MM-DD (first of month)
  is_archived: boolean;
  is_current: boolean;        // the value the engine resolves for this cycle
  note: string;
  created_at: string | null;
}
export interface CalcConfigGroup {
  key: string;                // ConfigKey code
  key_label: string;
  qualifier: string;          // '' for the global keys
  qualifier_label: string;
  engine_status: ConfigEngineStatus;
  engine_note: string;
  writable: boolean;
  versions: CalcConfigVersion[];   // newest effective_month first
}
export interface MotorBasisCell {
  vehicle_type: string; vehicle_type_label: string;
  policy_type: string; policy_type_label: string;
  basis: string; basis_label: string;
  loaded: boolean;            // active MotorBasisRule exists on-or-before cycle
}
export interface MotorBasisMatrix { source_ref: string; cells: MotorBasisCell[]; }
export interface ResolvedConfigSnapshot {
  gst_pct: string | null;
  renewal_hold_pct: string | null;
  tds: TdsConfig[];
}
export interface CalcConfigHistory {
  cycle: string;              // YYYY-MM
  resolved: ResolvedConfigSnapshot;
  can_edit: boolean;          // server gate (Finance/Admin); the UI mirrors it
  groups: CalcConfigGroup[];
  motor_basis: MotorBasisMatrix;
}
export interface AppendConfigBody {
  key: string;
  qualifier: string;
  value: string;              // percent units; <= 2 dp, non-negative (GAP-S1e)
  effective_month: string;    // YYYY-MM-DD (first of month)
  note?: string;
}

// ---- Cycles (GET /api/cycles/) --------------------------------------------
// OPEN-ON-MONTH-1: the payout cycles that hold a book (policies ingested
// for them), newest first, and `latest` - the newest not after this month,
// null when there is none. The shell opens on `latest`.
export interface CyclesResponse {
  latest: string | null; // YYYY-MM
  months: string[];      // YYYY-MM, newest first
}

// ---- Dashboard (GET /api/dashboard/) ------------------------------------
// A read-only aggregate over the cycle's already-computed records + recon +
// approvals. Money fields are exact-decimal STRINGS (paise kept) or null; a
// held/motor figure is NEVER folded into a payable total - it rolls up as an
// on_hold count with its withheld amount surfaced separately (single-sourced
// server-side in core/dashboard.py). Trend deltas are percentages or null (no
// prior cycle -> no fabricated delta).

/** KPI keys the prior-cycle trend delta is computed for. */
export type DashboardTrendKey =
  | 'net_payable' | 'gross_referral' | 'gst' | 'tds'
  | 'reconciled_amount' | 'on_hold_count' | 'on_hold_amount'
  | 'pending_count' | 'partners_cleared';

export interface DashboardKpis {
  net_payable: string | null;
  gross_referral: string | null;
  gst: string | null;
  tds: string | null;
  payable_count: number;
  /** E7 (slice 3): the withheld half sitting behind the payable figure - the
   *  50/50 health-renewal hold the payout actually applies. The KPIs above are
   *  the amount ACTUALLY PAID, so this states what was held back; a smaller net
   *  must say why it is smaller. held_amount is null when nothing is held. */
  renewal_hold: { count: number; held_amount: string | null };
  reconciled: { count: number; amount: string | null };
  on_hold: {
    count: number;
    amount: string | null;         // withheld-but-COMPUTED figures only
    no_figure_count: number;       // held rows with no computable figure (motor)
    mismatch_count: number;
  };
  // DR-1: awaiting-insurer (pending) rollup - its own bucket, never in on_hold.
  pending: { count: number; amount: string | null };
  partners: { total: number; cleared: number };
  /** REC-1 / GAP-S5a: the Recovery tracking tile - the cycle's recoveries
   *  (the cycle they are live in), the same totals() the report uses. */
  recovery: RecoveryTotals;
}

export interface TrendPoint { cycle: string; net_payable: string | null; }
export interface PartnerBar { partner: string; amount: string | null; }
export interface InsurerSlice {
  insurer: string; amount: string | null; share: number;
}
export interface CommissionByInsurer {
  total_gross: string | null; slices: InsurerSlice[];
}
export interface AgingBucket {
  bucket: string; count: number; amount: string | null;
}
export interface AttentionItem {
  kind: 'hold' | 'mismatch';
  policy_no: string;
  partner: string;
  status_label: string;
  reason: string;
}
export interface AttentionApprovalStep {
  step: string; step_label: string; count: number;
}
export interface NeedsAttention {
  total: number;
  items: AttentionItem[];
  approvals: { count: number; steps: AttentionApprovalStep[] };
}

export interface DashboardResponse {
  cycle: string;
  prior_cycle: string;
  has_data: boolean;
  kpis: DashboardKpis;
  trends: Record<DashboardTrendKey, number | null>;
  net_payable_series: TrendPoint[];
  payout_by_partner: PartnerBar[];
  commission_by_insurer: CommissionByInsurer;
  hold_aging: AgingBucket[];
  needs_attention: NeedsAttention;
}

// ---- Approvals (M5, GET /api/approvals/*) --------------------------------
// The approval chain state machine (single-sourced server-side in
// backend/core/approvals.py + models.APPROVAL_CHAIN). The steps, roles and
// step->role RBAC are the backend's truth; the UI gates actions off the
// server's my_steps (never a client-side copy of the policy) and the server
// re-enforces every decision (a wrong-role decide is a LOUD 403).

export type ApprovalStep = 'OPERATIONS' | 'REVIEW' | 'APPROVE' | 'RELEASE';
/** Every decision the state machine records (EDIT arrives in slice 2). */
export type ApprovalDecision = 'APPROVE' | 'REJECT' | 'SEND_BACK' | 'EDIT';
/** The decisions this slice's screen can POST (EDIT money-override is slice 2). */
export type ApprovalAction = 'APPROVE' | 'REJECT' | 'SEND_BACK';

export interface ApprovalChainStep {
  step: ApprovalStep;
  step_label: string;
  count: number;            // in-flight records awaiting action at this step
  /** GAP-DR5a: how many of `count` would refuse MY approve under the DR-5
   *  same-actor guard (server-derived via prior_step_approval - the same
   *  single source as the queue rows' same_actor_blocked; 0 on a step the
   *  role gate already excludes). Blocked records still count in `count` -
   *  send back / reject / edit stay open; only the APPROVE needs another
   *  person. */
  blocked_for_me: number;
  actionable_by_me: boolean;
  roles: string[];          // role labels that own this step (STEP_ROLE_POLICY)
}

export interface ApprovalOverview {
  chain: ApprovalChainStep[];
  me: { role: Role; role_label: string };
  my_steps: ApprovalStep[]; // steps THIS user may act on (STEP_ROLE_POLICY)
  total_in_flight: number;
}

/** A record as it appears in an approval queue / decision response
 *  (CommissionRecordApprovalSerializer). Money fields are exact-decimal STRINGS
 *  or null - a held figure renders as a dash + reason, never a fabricated
 *  number (NO SILENT WRONG PAYOUT). */
export interface ApprovalRecord {
  id: number;
  policy_no: string;
  partner: string;
  insurer: string;
  product: ProductLine;
  product_label: string;   // ProductLine label, single-sourced server-side
  status: CommissionStatus;
  current_step: ApprovalStep | '';
  rate_used: string | null;
  gross_referral: string | null;
  gst_amount: string | null;
  final_referral: string | null;
  tds_pct: string | null;
  tds_amount: string | null;
  net_payable: string | null;
  incoming_commission: string | null;
  hold_reason: string;
  updated_at: string;
  // DR-5 [D-3 SEGREGATION]: server-sent mirror of the same-actor guard
  // (approvals.prior_step_approval - the single source decide() gates on).
  // The UI renders these; it NEVER rederives the rule client-side.
  prior_signer: string | null;   // governing prior-stage signer (username)
  same_actor_blocked: boolean;   // true when that signer IS the requester
  /** Slice 2 [BATCHED-RECORD GUARD]: this record belongs to a payout batch that
   *  has already been staged / sent / settled, so decide() refuses the two
   *  decisions that change what it is worth (EDIT, REJECT). Identity-free -
   *  the same verdict for every viewer. Mirrors approvals.batch_lock_reason
   *  (the exact single source the server refuses on); the reason renders
   *  verbatim, never a rederived client-side rule. */
  batch_locked: boolean;
  batch_locked_reason: string | null;
  /** AUD-B4-001 (s92): this record PAYS NOTHING on a real premium. NULL on an
   *  ordinary record. It INFORMS the approver and deliberately does NOT block
   *  the decision - whether a zero should pay or HOLD is the client's open
   *  question, and a refusal here would answer it for them. */
  zero_payout: ZeroPayoutFlag | null;
  /** s101: priced by a RateRule rather than a grid cell (the SAAS
   *  portability 5%). Shown at the moment of signing, with the rule's own
   *  reason - the review Pooja asked for. Informs, never blocks. */
  rule_priced: RulePricedFlag | null;
  /** s102: the latest audited money EDIT - the figure is an override. */
  money_edited: MoneyEditedFlag | null;
}

/** One approval-history row (ApprovalSerializer): who did what at which step,
 *  with the before/after snapshot of an EDIT (M10 audit trail). */
export interface ApprovalHistoryRow {
  id: number;
  policy: number;
  step: ApprovalStep;
  actor: string | null;
  decision: ApprovalDecision;
  comment: string;
  before_values: Record<string, string> | null;
  after_values: Record<string, string> | null;
  timestamp: string;
}

/** The decide endpoint response: the updated record + the recorded decision. */
export interface ApprovalDecisionResponse extends ApprovalRecord {
  approval: ApprovalHistoryRow;
}

// ---- Reconciliation (M4, GET/POST /api/recon/*) --------------------------
// Insurer MIS vs Master Payout (single-sourced server-side in
// backend/core/recon.py + models). A non-MATCHED outcome routes to a payout
// HOLD that carries across cycles until Finance/Admin releases it. Money
// fields are exact-decimal STRINGS or null - a null (no MIS row, uncomputed
// outgoing, missing insurer premium) renders as a dash + reason, never a
// fabricated figure (NO SILENT WRONG PAYOUT). recon.py does NOT compute a
// payout (seam (a) untouched); the UI recomputes nothing.

/** The three-check outcome per CommissionRecord (models.MatchResult). */
export type MatchResult = 'MATCHED' | 'MISMATCH' | 'NOT_FOUND';
/** The payout-hold lifecycle (models.HoldState); '' = never held (matched). */
export type HoldState = 'OPEN' | 'RELEASED' | 'SUPERSEDED' | '';
export type ReconRunStatus = 'UPLOADED' | 'RECONCILED' | 'FAILED';
export type InsurerMisRowStatus =
  | 'MATCHED' | 'UNMATCHED' | 'AMBIGUOUS' | 'ERROR' | 'DUPLICATE';

/** One CommissionRecord's reconciliation outcome for a cycle
 *  (ReconciliationItemSerializer). The recon table + hold queue read these. */
export interface ReconItem {
  id: number;
  commission_record: number;        // -> GET /api/payouts/<id>/ for the drawer
  run: number | null;
  cycle_month: string;              // ISO date, first-of-month
  policy_no: string;
  partner: string;
  insurer: string;
  match_result: MatchResult;
  insurer_mis_row: number | null;
  insurer_premium: string | null;
  premium_variance: string | null;
  premium_matched: boolean | null;
  incoming_commission: string | null;   // insurer-MIS value (incoming)
  outgoing_commission: string | null;    // our Master Payout value (outgoing)
  outgoing_basis: string;
  commission_margin: string | null;      // incoming - outgoing (the variance)
  incoming_exceeds_outgoing: boolean | null;
  payout_hold: boolean;
  hold_state: HoldState;
  hold_reason: string;
  first_held_cycle: string | null;   // ISO date - the month-granularity anchor
  cycles_carried: number;
  // DR-1 (RECON-SLA) hold-aging state.
  first_held_at: string | null;      // ISO datetime - the day-granularity anchor
  sla_escalated_at: string | null;   // set once a RECON_HOLD_AGED was staged
  age_days: number | null;           // days open (OPEN holds only), else null
  sla_aged: boolean;                 // escalated, or past the configured SLA
  released_by: string | null;
  released_at: string | null;
  release_note: string;
  created_at: string;
}

/** One staged insurer-MIS row (InsurerMisRowSerializer). */
export interface ReconMisRow {
  id: number;
  source_row_number: number;
  status: InsurerMisRowStatus;
  reason: string;
  policy_no: string;
  insurer_raw: string;
  resolved_insurer: string | null;
  insurer_premium: string | null;
  incoming_commission: string | null;
  match_key: string;
  matched_policy_no: string | null;
}

/** A per-insurer MIS column mapping (GET /api/recon/mappings/; U-4(iii) editor +
 *  the DR-1 seeded Care/HDFC/ICICI/Go-Digit layouts). Picked at import so the
 *  right per-insurer layout is read (its pinned insurer supplies the row default
 *  when the file carries no insurer column). */
export interface MisMapping {
  id: number;
  name: string;
  insurer: string | null;
  insurer_id: number | null;
  column_map: Record<string, string>;
  sheet_name: string;
  header_row_index: number;
  is_active: boolean;
  updated_at: string;
}

/** The write shape for POST/PATCH /api/recon/mappings/ (DR-1b editor). The
 *  server only touches the keys PRESENT in the body, so the form save omits
 *  is_active (it can never silently archive) and the Archive / Un-archive
 *  action sends is_active ALONE. */
export interface MisMappingWrite {
  name?: string;
  insurer_id?: number | null;
  column_map?: Record<string, string>;
  sheet_name?: string;
  header_row_index?: number;
  is_active?: boolean;
}

/** An active insurer-master row (GET /api/insurers/, DR-1b) - the mapping
 *  editor's pinned-insurer picker and the Closure resolve pickers. A picker
 *  never auto-creates (an unknown insurer is HELD); the write routes
 *  (create / alias-map) are explicit, role-gated human acts on the Closure
 *  rollup. */
export interface InsurerOption {
  id: number;
  canonical_name: string;
}

/** The created raw-spelling -> canonical-insurer mapping echoed back by
 *  POST /api/insurers/<pk>/aliases/ (master onboarding). */
export interface InsurerAliasCreated {
  id: number;
  insurer: number;
  raw_name: string;
  normalized_key: string;
}

export interface ReconItemCounts {
  MATCHED: number; MISMATCH: number; NOT_FOUND: number;
  total: number; on_hold: number;
}
export interface ReconMisCounts {
  MATCHED: number; UNMATCHED: number; AMBIGUOUS: number;
  ERROR: number; DUPLICATE: number; total: number;
}
/** The upload report (recon.reconcile_run). */
export interface ReconReport {
  matched: number; mismatch: number; not_found: number;
  on_hold: number; total: number;
}

/** A reconciliation run header (ReconciliationRunSerializer). */
export interface ReconRun {
  id: number;
  cycle_month: string;      // ISO date
  status: ReconRunStatus;
  original_filename: string;
  notes: string;
  mis_counts: ReconMisCounts;
  item_counts: ReconItemCounts;
  created_at: string;
}
/** s71: the run LIST is an envelope so it can carry the role-aware
 *  capability the import panel mirrors (recon.can_upload_mis - Operations /
 *  Finance / Admin). The upload endpoint stays the enforcement point. */
export interface ReconRunList {
  results: ReconRun[];
  can_upload: boolean;
}
/** A run + its staged MIS rows + per-record items (ReconciliationRunDetail). */
export interface ReconRunDetail extends ReconRun {
  mis_rows: ReconMisRow[];
  items: ReconItem[];
}
/** The import response: the run header + the reconcile report. */
export interface ReconUploadResponse extends ReconRun {
  report: ReconReport;
  /** STMT-COLS-1: the ERROR rows split - no policy number (a total or
   *  note line) vs a value that could not be read (recon.mis_error_split). */
  mis_errors?: { no_policy_no: number; other: number };
}
/** STMT-TRACKER-1: one insurer's statement standing for one month
 *  (models.StatementTrackerState, derived on read - statement_tracker.py). */
export type TrackerState = 'UPLOADED' | 'PENDING' | 'NONE' | 'UNKNOWN';
export interface TrackerCell {
  month: string;                 // YYYY-MM
  state: TrackerState;
  policies: number | null;       // null = the month's policy file is not consolidated
  files: number;
  rows_read: number;
  rows_matched: number;
  last_upload_at: string | null;
  last_upload_by: string;
  last_run_id: number | null;
  no_statement: { at: string; by: string; note: string; held: number } | null;
}
export interface TrackerInsurer {
  id: number;
  name: string;
  layout: string | null;         // the active statement layout to pre-pick
  cells: TrackerCell[];
}
export interface TrackerMonth {
  month: string;
  consolidated: boolean;
  uploaded: number;
  pending: number;
  no_statement: number;
}
export interface StatementTracker {
  month: string;
  months: TrackerMonth[];
  insurers: TrackerInsurer[];
  others: number;
  can_upload: boolean;
}
/** STMT-ROWS-VIEW-1: one statement row's result (models.StatementRowResult). */
export type RowResult = 'UNREAD' | 'CONFLICTING' | 'REPEATED' | 'NO_RECORD'
  | 'TOTAL_LINE' | 'MATCHED';
export type UploadResult = 'FAILED' | 'NOTHING_READ' | 'SOME_NOT_READ'
  | 'RECONCILED' | 'NO_STATEMENT';
export interface StatementUpload {
  id: number;
  month: string;
  status: ReconRunStatus;
  result: UploadResult;
  kind: 'statement' | 'no_statement';
  filename: string;
  files: string[];
  insurers: string[];
  uploaded_by: string;
  uploaded_at: string;
  notes: string;
  rows: number;
  row_counts: Record<RowResult, number>;
  records: { matched: number; mismatch: number; pending: number; on_hold: number; total: number };
}
export interface StatementUploadList { month: string; uploads: StatementUpload[]; rows: number }
export interface StatementRow {
  id: number;
  row: number;
  file: string;
  policy_no: string;
  insurer: string;
  insurer_in_master: boolean;
  premium: string | null;
  commission: string | null;
  result: RowResult;
  reason: string;
  record_id: number | null;
}
export interface StatementUploadDetail {
  upload: StatementUpload;
  rows: StatementRow[];
  no_statement: { insurer: string; by: string; at: string; note: string;
    held: number; released: number } | null;
}
/** STMT-WITHDRAW-1: what withdrawing a statement upload would do. */
export interface UploadWithdrawOutlook {
  id: number;
  can: boolean;
  uploaded_by: string;
  uploaded_at: string;
  by_you: boolean;
  kind: 'statement' | 'no_statement';
  status: ReconRunStatus;
  month: string;
  filename: string;
  insurer: string;
  rows: number;
  files: number;
  records: number;
  back_to_unchecked: number;
  back_to_earlier_hold: number;
  back_to_earlier_match: number;
  later_upload_stands: number;
  commission_restored: number;
  blockers: string[];
}
export interface UploadWithdrawResult {
  withdrawn: boolean;
  run_id: number;
  kind: 'statement' | 'no_statement';
  original_filename: string;
  rows: number;
  records: { back_to_unchecked: number; back_to_earlier_hold: number;
    back_to_earlier_match: number; later_upload_stands: number };
}
/** RECON-NOSTMT-1: one insurer whose records for the cycle no reconciliation
 *  run evaluated (recon.uncovered_by_insurer). `has_statement` = the insurer
 *  DID send one this cycle, so the fix is a re-run, not a no-statement record. */
export interface ReconUncoveredInsurer {
  insurer_id: number | null;
  insurer: string;
  records: number;
  net_payable: string;
  has_statement: boolean;
}
/** RECON-VIEW-1: every record's LATEST item for the cycle across all runs
 *  (recon.standing_items) - per-insurer runs make "the latest run" one
 *  insurer's slice, so the screen reads this instead. */
export interface ReconStanding {
  items: ReconItem[];
  item_counts: ReconItemCounts;
  runs: number;
  last_run_at: string | null;
}
export interface ReconUncoveredList {
  results: ReconUncoveredInsurer[];
  can_record: boolean;
}

// ---- Audit log (M10, GET /api/audit/) ------------------------------------
// A READ-ONLY, filtered, paginated, newest-first view onto the append-only
// AuditLog (backend/core/audit.py + AuditLogSerializer). TODAY the log holds
// ONLY approval-workflow events (approvals.py is the sole writer); the screen
// reads honestly what it contains. before/after are raw recorded JSON - money
// stays the recorded exact-decimal STRING and is rendered verbatim, NEVER
// reformatted as a live figure. actor is null for a system-initiated row.

/** The action codes production writers emit (verified first-hand, DR-2 s37 -
 *  every backend AuditLog.objects.create site). `action` on an entry is kept a
 *  plain string for forward-compatibility: a code not yet listed renders via a
 *  humanised fallback rather than a crash. */
export type AuditAction =
  | 'approval_enqueue' | 'approval_approve' | 'approval_reject'
  | 'approval_send_back' | 'approval_edit'
  | 'calc_config_created' | 'calc_config_changed' | 'calc_config_deleted'
  | 'user_activated' | 'user_deactivated' | 'user_role_changed'
  | 'user_bootstrapped'
  | 'ingestion_batch_staged' | 'ingestion_batch_consolidated'
  | 'ingestion_batch_revalidated'
  | 'insurer_created' | 'insurer_alias_added' | 'partner_created'
  | 'partner_commercials_updated' | 'partner_payable_changed'
  | 'recon_run_reconciled' | 'recon_hold_released'
  | 'mis_mapping_created' | 'mis_mapping_changed'
  | 'recon_config_created' | 'document_config_created'
  | 'volume_config_created'
  | 'rate_grid_uploaded'
  | 'payout_batch_generated' | 'payout_batch_staged'
  | 'payout_batch_withdrawn'
  | 'partner_alias_added' | 'partner_alias_removed'
  | 'PARTNER_SLAB_ASSIGNED' | 'PARTNER_SLAB_SEEDED'
  | 'MOTOR_BASIS_RULE_LOADED'
  | 'RATE_DIMENSION_CREATED' | 'RATE_DIMENSION_VOCAB_CHANGED'
  | 'RATE_DIMENSION_SOURCE_CHANGED' | 'RATE_DIMENSION_KIND_CHANGED'
  | 'MEMBERSHIP_TABLE_CREATED' | 'MEMBERSHIP_ENTRY_CREATED'
  | 'MEMBERSHIP_ALIAS_ADDED'
  | 'BAND_SCHEME_CREATED'
  | 'RATE_GRID_VERSION_DRAFTED' | 'RATE_GRID_CELL_LOADED'
  | 'RATE_GRID_VERSION_ARCHIVED' | 'RATE_GRID_VERSION_ACTIVATED'
  | 'BAND_SCHEME_SUPERSEDED'
  | 'GRID_LOAD_STAGED' | 'GRID_LOAD_DRAFTED' | 'GRID_LOAD_ACTIVATED'
  | 'GRID_LOAD_ABANDONED' | 'MEMBERSHIP_TABLE_ARCHIVED'
  | 'vendor_batch_staged' | 'vendor_batch_committed'
  | 'vendor_partner_created' | 'vendor_code_assigned'
  | 'vendor_state_assigned' | 'vendor_gstin_assigned'
  | 'vendor_pan_assigned' | 'vendor_address_assigned'
  | 'ledger_payment_recorded' | 'ledger_tds_recorded'
  | 'ledger_gst_recorded'
  | 'ledger_payment_added' | 'ledger_payment_reset'
  | 'document_stored'
  | 'calc_run_executed'
  | 'payout_hold_created'
  | 'source_template_created' | 'source_template_map_updated'
  | 'source_template_proposed' | 'source_template_proposal_discarded'
  | 'insurer_alias_removed'
  | 'ingestion_batch_retired'
  | 'dev_fixtures_retired'
  | 'portal_ticket_raised' | 'portal_ticket_resolved'
  | 'user_partner_linked' | 'user_partner_unlinked'
  // HIER-1 team split: every writer in hier_team / hier_rules / hier_split /
  // hier_reports. Labels mirror hier_reports.ACTION_LABELS.
  | 'hier_model_set' | 'hier_member_added' | 'hier_member_edited'
  | 'hier_member_moved' | 'hier_member_deactivated' | 'hier_team_uploaded'
  | 'hier_rule_drafted' | 'hier_rule_edited' | 'hier_rule_submitted'
  | 'hier_rule_approved' | 'hier_rule_rejected' | 'hier_rule_discarded'
  | 'hier_split_run'
  | 'hier_logins_made' | 'hier_login_password_reset' | 'hier_login_switched';

/** One audit-trail row (AuditLogSerializer). before/after are the recorded
 *  transition (status / current_step) and, for an EDIT, a nested `fields` money
 *  snapshot; both may be null. Rendered verbatim - the UI recomputes nothing. */
export interface AuditEntry {
  id: number;
  actor: string | null;   // null = system-initiated
  action: string;         // AuditAction today; string for forward-compat
  entity_type: string;    // e.g. 'CommissionRecord'
  entity_id: string;      // exact-match id (string as recorded)
  before_values: Record<string, unknown> | null;
  after_values: Record<string, unknown> | null;
  timestamp: string;      // ISO datetime
}

/** One filter-facet value + its whole-table count. */
export interface AuditFacetValue { value: string; count: number; }

/** The filter-control options (distinct actions / entity types / actors over
 *  the WHOLE table, so they stay stable as filters narrow the rows).
 *  `system_count` > 0 means the actor filter should offer a 'system' option. */
export interface AuditFacets {
  actions: AuditFacetValue[];
  entity_types: AuditFacetValue[];
  actors: AuditFacetValue[];
  system_count: number;
}

/** One page of the audit trail (newest-first) + the filter facets. */
export interface AuditPage {
  results: AuditEntry[];
  page: number;
  page_size: number;
  total: number;
  has_next: boolean;
  facets: AuditFacets;
}

/** The optional, AND-combined audit filters. `actor` accepts a username or the
 *  sentinel 'system' (NULL actor); `since`/`until` are YYYY-MM-DD date bounds. */
export interface AuditFilters {
  action?: string;
  entity_type?: string;
  entity_id?: string;
  actor?: string;
  since?: string;
  until?: string;
}

// ---- Business Closure / ingestion (M1, U-3) ------------------------------
// The staging pipeline's read shapes. Money is exact-decimal STRINGS or
// null; a non-VALID row carries a `reason` that explains the fix, and a
// VALID row may carry a NOTE (s107 follow-on 45: the same policy number
// under another partner in the cycle) - the UI renders either verbatim,
// never invents one.

export type IngestionBatchStatus =
  | 'UPLOADED' | 'VALIDATED' | 'CONSOLIDATED' | 'FAILED';

export type IngestionRowStatus =
  | 'VALID' | 'CONSOLIDATED' | 'ERROR' | 'DUPLICATE' | 'HELD';

export interface IngestionCounts {
  VALID: number;
  CONSOLIDATED: number;
  ERROR: number;
  DUPLICATE: number;
  HELD: number;
  total: number;
}

export interface IngestionRow {
  id: number;
  source_row_number: number;
  status: IngestionRowStatus;
  reason: string;
  policy_no: string;
  product: string;
  segment: string;
  plan_type: string;
  insurer_raw: string;
  partner_raw: string;
  net_premium: string | null;
  sum_insured: string | null;
  issue_date: string | null;
  vehicle_type: string;
  ppt: number | null;
  od_amount: string | null;
  tp_amount: string | null;
  gst_amount: string | null;
  customer_name: string;
  login_date: string | null;
  ncb: string;
  pt: number | null;
  lead_status: string;
  remark: string;
  product_attributes: Record<string, string>;
  resolved_partner: string | null;
  resolved_insurer: string | null;
  dedup_key: string;
  policy_id: number | null;
  /** IN-HOUSE-TAG-1: held only because the partner is BeyondSure's own
   *  business (ingestion.is_in_house_row) - shown as In-house, not Held. */
  in_house: boolean;
}

export interface IngestionBatch {
  id: number;
  cycle_month: string;          // YYYY-MM-DD (first of month)
  source: string;
  source_template: string | null;
  status: IngestionBatchStatus;
  original_filename: string;
  notes: string;
  counts: IngestionCounts;
  /** IN-HOUSE-TAG-1: of counts.HELD, the rows that are BeyondSure's own
   *  business (ingestion.in_house_row_count) - shown apart from Held. */
  in_house_rows: number;
  created_at: string;
}

// One unonboarded master spelling + how many staged rows wait on it.
export interface UnresolvedMaster {
  name: string;
  rows: number;
}

// The two onboarding lists, classified SERVER-side by
// ingestion.unresolved_masters (the single source - the screen words these
// numbers, it never rederives which master a held row is waiting on).
export interface UnresolvedMasters {
  insurers: UnresolvedMaster[];
  partners: UnresolvedMaster[];
  /** IN-HOUSE-TAG-1: BeyondSure's own business - listed apart, never a
   *  name to map; `entity` is the in-house entity it matched. */
  in_house: (UnresolvedMaster & { entity: string | null })[];
}

// UPLOAD-MONTH-GUARD-1: how the batch's dated rows sit against the month it
// was uploaded for, counted SERVER-side by ingestion.month_check over rows
// of every status. `later` rows are the ones the server holds.
export interface MonthCheck {
  in_month: number;
  earlier: number;
  later: number;
  undated: number;
  later_months: { month: string; rows: number }[];   // YYYY-MM-DD, day 01
}

// RELIST-CONFIRM-1: a row held as "listed again" and the earlier policy
// the server found it is held against (ingestion.relisted_rows).
export interface RelistedRow {
  row_id: number;
  source_row_number: number;
  policy_no: string;
  partner: string;
  issue_date: string | null;       // YYYY-MM-DD
  net_premium: string | null;
  other_partner: boolean;          // the earlier copy is another partner's
  earlier: {
    policy_id: number;
    policy_no: string;
    partner: string | null;
    cycle_month: string | null;    // YYYY-MM-DD, day 01
    issue_date: string | null;
    net_premium: string | null;
    record_status: string | null;  // null = not priced yet
  };
}

// UPLOAD-WITHDRAW-1: may this user withdraw the upload, how much would go,
// and what stops it - decided SERVER-side (batch_retire.outlook).
export interface RetireOutlook {
  can: boolean;
  /** STMT-WITHDRAW-1: who uploaded it, and whether that is the viewer. */
  uploaded_by?: string;
  by_you?: boolean;
  policies: number;
  staged_rows: number;
  /** UPLOAD-WITHDRAW-2: the calculated payouts that go with the policies
   *  (nobody has acted on them; the next calculation makes them again). */
  payouts?: number;
  blockers: string[];
}

/** The withdraw act's answer (the batch is gone; this is what went). */
export interface RetireResult {
  retired: boolean;
  batch_id: number;
  original_filename: string;
  policies: number;
  payouts?: number;
  staged_rows: number;
}

/** What an upload answers with: the staged batch and its month check. */
export interface IngestionUploadResult extends IngestionBatch {
  month_check: MonthCheck;
}

export interface IngestionBatchDetail extends IngestionBatch {
  rows: IngestionRow[];
  unresolved: UnresolvedMasters;
  month_check: MonthCheck;
  retire: RetireOutlook;
  relisted: RelistedRow[];
  can_confirm_distinct: boolean;
  // Capability flags, derived SERVER-side per request from the imported
  // single-source role gates (ingestion.can_close_business /
  // insurers.can_edit_insurers / partners.can_edit_partners - the ledger
  // `can_edit` pattern). The Closure screen hides/disables the resolve +
  // re-check actions on these; the server re-enforces every write.
  can_revalidate: boolean;
  can_edit_insurers: boolean;
  can_edit_partners: boolean;
}

export interface ConsolidateResponse extends IngestionBatch {
  consolidated: number;
}

/** The revalidate outcome (ingestion.revalidate_batch): how many staged rows
 *  re-classified, each status transition (e.g. 'HELD->VALID': 3), and the
 *  batch counts before/after. changed=0 = the masters still do not know the
 *  names (the screen words it warn-toned, never success green). */
export interface RevalidateSummary {
  changed: number;
  transitions: Record<string, number>;
  before_counts: IngestionCounts;
  after_counts: IngestionCounts;
}

/** POST /ingestion/batches/<id>/revalidate/ - the response IS the refreshed
 *  batch detail (swap it in; no refetch) plus the outcome summary. */
/** The confirm-distinct act's answer: the refreshed batch, the re-check
 *  summary, and what was confirmed. */
export interface ConfirmDistinctResponse extends RevalidateResponse {
  confirmed: {
    row_id: number; source_row_number: number; policy_no: string;
    earlier_policy_id: number;
  };
}

export interface RevalidateResponse extends IngestionBatchDetail {
  revalidated: RevalidateSummary;
}

export interface SourceTemplate {
  id: number;
  name: string;
  source: string;
  sheet_name: string;
  header_row_index: number;
  column_map: Record<string, string>;
  is_active: boolean;
}

// ---- Global search (GET /api/search/?q=) ---------------------------------
// U-1(iv): the top-bar lookup over policy-no / partner / insurer (+ alias
// resolution). A policy hit carries its CommissionRecord id when one exists
// (record_id null = ingested but not calculated yet - stated, not hidden).

export interface SearchResult {
  type: 'policy' | 'partner' | 'insurer';
  id: number;
  label: string;
  sub: string;
  record_id?: number | null;   // policy hits only
  cycle?: string | null;       // policy hits only (issue month, YYYY-MM)
}

export interface SearchResponse {
  query: string;
  results: SearchResult[];
  truncated: boolean;
}

// ---- Partners (U-5, GET /api/partners/) ----------------------------------
// The partner master directory + alias mappings + effective-dated slab
// provenance (spec screen 10). Read-only: nothing rates or pays. partner_code
// is the stable backend key (the UI shows the NAME, carries the code). An
// unresolved slab surfaces its exact reason - never a borrowed slab.

export type TdsBasis = 'ORGANISATION' | 'INDIVIDUAL';

export interface PartnerAliasRow {
  id: number;
  raw_name: string;
  normalized_key: string;
  created_at: string;
}

export interface PartnerSlabAssignmentRow {
  id: number;
  slab_code: string;
  slab_label: string;
  effective_month: string;   // ISO date, first-of-month
  is_archived: boolean;
  note: string;
  created_at: string;
}

export interface SlabResolution {
  slab_code: string | null;
  slab_label: string | null;
  source: string;            // 'ASSIGNMENT' | 'LEGACY_FK'
  reason: string;            // '' when resolved; the exact why when not
  as_of: string;             // ISO date
}

export interface PartnerRow {
  id: number;
  name: string;
  partner_code: string | null;
  partner_type: PartnerType;
  partner_type_label: string;
  gst_registered: boolean;
  tds_basis: TdsBasis;
  tds_basis_label: string;
  rm: string;
  renewal_hold_flag: boolean;
  alias_count: number;
  current_slab: string | null;
  /** PAY-7 (AUD-P6-001 / AUD-P6-005): the partner is marked NON-PAYABLE, so
   *  the calc run skips its policies and generate REFUSES it. The
   *  serializer has sent these two since s97; PartnerRow did not declare
   *  them, so the only partner directory in the app could not reach them
   *  and showed nothing - which is how D-04's in-house rule stayed
   *  invisible on the screen where somebody would create the partner it
   *  exists to refuse. */
  is_payable: boolean;
  non_payable_reason: string | null;
}

export interface PartnerDetail extends PartnerRow {
  /** PARTNER-DOC-FMT-1: what the payout advice prints for the partner
   *  beside its name - '' when not on record. Corrected through PATCH. */
  state_code: string;
  state_label: string | null;
  gstin: string;
  pan: string;
  registered_address: string;
  emails: string[];
  aliases: PartnerAliasRow[];
  slab_assignments: PartnerSlabAssignmentRow[];
  slab_resolution: SlabResolution;
  created_at: string;
  updated_at: string;
}

/** An assignable slab (GET /api/partners/slabs/ - active only). */
export interface PartnerSlabOption { code: string; label: string; }

/** PARTNER-PAY-EDIT: what a correction to the partner master changed, and
 *  the server's warning when records were already computed under the old
 *  value (null when none were). */
export interface PartnerCorrection {
  changed: Record<string, { from: unknown; to: unknown }>;
  recompute_warning: string | null;
}

/** POST /api/partners/ (master onboarding). THE REFUSAL IS THE POINT: the
 *  three money fields (partner_type / gst_registered / tds_basis) are
 *  MANDATORY server-side with no default and no inference - partner_type
 *  selects the rate grid, so a missing field is a LOUD 400 naming it and
 *  nothing is written. Optional fields are omitted when blank; state_code /
 *  gstin are validated LOUDLY by the server (rendered verbatim). */
export interface PartnerCreateBody {
  name: string;
  partner_type: PartnerType;
  gst_registered: boolean;
  tds_basis: TdsBasis;
  partner_code?: string;
  state_code?: string;
  gstin?: string;
  /** PARTNER-FIX-1: the person says this is a different partner from the
   *  look-alike the server found (a real true - never a string). */
  confirm_new?: boolean;
}

/** PARTNER-FIX-1: GET /api/partners/lookalike/?name= - the existing partner
 *  a new name looks like (company suffix / a trailing "(CODE)" ignored). */
export interface PartnerLookalike {
  match: { id: number; name: string; partner_code: string | null } | null;
  sentence: string;
}

/** PARTNER-FIX-1: GET /api/partners/<id>/merge/?into=<id> - what merging
 *  this partner into another would move, which money fields differ, and
 *  every reason it is refused (empty = it can go). */
export interface PartnerMergePlan {
  merged: { id: number; name: string; partner_code: string | null };
  kept: { id: number; name: string; partner_code: string | null } | null;
  moves: { staged_rows: number; policies: number; aliases: number };
  differences: Record<string, { merged: unknown; kept: unknown }>;
  blockers: string[];
}

// ---- Users & Roles (U-7, GET /api/users/) --------------------------------
// The Admin-only user directory + a READ-ONLY permissions matrix DERIVED
// server-side from the real role gates (backend/core/users.py - never a
// redeclared policy). Writes (activate/deactivate, role change) are audited
// with guardrails (no self-lockout; the last active admin is protected). The
// WHOLE screen is Admin-gated: the nav item + route guard mirror
// users.can_admin_users, and the server re-enforces every request.

export interface UserRow {
  id: number;
  username: string;
  name: string;
  email: string;
  role: Role;
  role_label: string;
  is_active: boolean;
  is_superuser: boolean;
  is_self: boolean;         // the requesting user (self-lockout actions disabled)
  /** PARTNER-PORTAL-1: the linked Partner of a portal login (null = staff). */
  partner_id: number | null;
  partner_name: string | null;
  /** HIER-1: the team member a MEMBER login belongs to (null otherwise). */
  member_code: string | null;
  last_login: string | null;
  date_joined: string | null;
}

export interface RoleOption { value: Role; label: string; }

/** One capability row of the permissions matrix: a label + note + a per-role
 *  allow map. Each cell is computed server-side by calling the IMPORTED gate
 *  for that role, so the matrix can never silently drift from enforcement. */
export interface PermissionCapability {
  key: string;
  label: string;
  note: string;
  allow: Record<Role, boolean>;
}
export interface PermissionGroup {
  group: string;
  capabilities: PermissionCapability[];
}
export interface PermissionMatrix {
  roles: RoleOption[];       // column order (models.Role)
  groups: PermissionGroup[];
  default_note: string;      // the ungated read surfaces every role may view
}

export interface UsersResponse {
  users: UserRow[];
  matrix: PermissionMatrix;
  can_admin: boolean;        // Admin only; the server re-enforces
  current_user_id: number | null;
}

// ---- Notifications (U-8, GET /api/notifications/) ------------------------
// The in-app feed + send log over staged platform events (spec screen 11, M8;
// backend/core/notifications.py + serializers.NotificationSerializer). SEAM (b)
// BY CONSTRUCTION: every row is STAGED - there is NO dispatch path (no send).
// recipient_* say who a future send WOULD reach. Money-neutral: no figure here.
// commission_record deep-links the feed row to the shared payout drawer (null
// when the event is run / batch-level). The kind union tracks the backend
// TextChoices; `kind` on a row stays a plain string via the meta fallback so a
// future emit code renders instead of crashing.

export type NotificationKind =
  | 'RECON_MISMATCH' | 'RECON_HOLD_RELEASED' | 'RECON_HOLD_AGED'
  | 'INGEST_CONSOLIDATED' | 'INGEST_FAILED'
  | 'APPROVAL_ADVANCED' | 'APPROVAL_APPROVED'
  | 'APPROVAL_REJECTED' | 'APPROVAL_SENT_BACK';
export type NotificationSeverity = 'INFO' | 'WARNING' | 'CRITICAL';
/** STAGED is the only state today (seam b: no dispatch); SENT / FAILED are the
 *  future gated-sends outcomes the send log's status column is built to show. */
export type NotificationStatus = 'STAGED' | 'SENT' | 'FAILED';

export interface NotificationItem {
  id: number;
  kind: NotificationKind;
  kind_label: string;
  severity: NotificationSeverity;
  severity_label: string;
  status: NotificationStatus;
  status_label: string;
  title: string;
  body: string;
  entity_type: string;              // e.g. 'ReconciliationRun' | 'IngestionBatch'
  entity_id: string;
  commission_record: number | null; // -> GET /api/payouts/<id>/ (drawer)
  recipient_emails: string[];       // who a future send WOULD reach (staged)
  recipient_hint: string;
  actor: string | null;             // null = system-initiated
  is_read: boolean;
  read_at: string | null;
  created_at: string;
}

export interface NotificationFacetValue { value: string; count: number; }
export interface NotificationFacets {
  kinds: NotificationFacetValue[];
  severities: NotificationFacetValue[];
  statuses: NotificationFacetValue[];
  total: number;
  unread: number;
  staged: number;
}
export interface NotificationPage {
  results: NotificationItem[];
  page: number;
  page_size: number;
  total: number;
  has_next: boolean;
  facets: NotificationFacets;
}
export interface NotificationFilters {
  kind?: string;
  severity?: string;
  status?: string;
  read?: 'unread' | 'read';
  since?: string;
  until?: string;
}
export interface NotificationReadResponse {
  notification: NotificationItem;
  facets: NotificationFacets;
}
export interface NotificationReadAllResponse {
  changed: number;
  facets: NotificationFacets;
}

// ---- Reports & MIS (U-9 / M7, GET /api/reports/*) --------------------------
// A report payload is SELF-DESCRIBING: the backend (core/reports.py) owns the
// columns, rows, Python-summed totals, aging and scope-honesty note, so the
// screen renders every report from one generic table.

export type ReportColumnKind =
  | 'text' | 'int' | 'money' | 'percent' | 'date' | 'status';

export interface ReportColumn {
  key: string;
  label: string;
  kind: ReportColumnKind;
  align: 'left' | 'right';
}

/** One report row. Money cells are exact-decimal STRINGS or null (a dash - a
 *  held / unreceived figure, never a fabricated number); status is the composite
 *  payout status where the row carries one (Pending Payout); record_id, when
 *  set, deep-links the row to its derivation drawer. */
export interface ReportRow {
  id: string | number;
  /** The composite payout status on the payout reports; the RecoveryStatus
   *  on the Recovery report (REC-1) - the report's own statusMeta reads it. */
  status: PayoutDisplayStatus | RecoveryStatus | string | null;
  record_id: number | null;
  /** REC-1: the ONE loud row state a report may flag (the Recovery
   *  report's D-35 due-for-direct-recovery row) - painted red. */
  loud?: boolean;
  cells: Record<string, string | number | null>;
}

export interface ReportAgingBucket {
  bucket: string;
  count: number;
  amount: string | null;
}

export interface ReportBlocked {
  gap: string;
  reason: string;
  detail: string;
}

export interface ReportMeta {
  key: string;
  short_label: string;
  title: string;
  description: string;
}

export interface ReportFacets {
  partners: string[];
  insurers: string[];
  products: { value: ProductLine; label: string }[];
}

export interface ReportPayload {
  key: string;
  title: string;
  short_label: string;
  description: string;
  cycle: string;
  columns: ReportColumn[];
  rows: ReportRow[];
  totals: Record<string, string | number | null> | null;
  aging: ReportAgingBucket[] | null;
  note: string | null;
  blocked: ReportBlocked | null;
  facets: ReportFacets;
  /** REC-1: on the Recovery report only - whether THIS user may settle a
   *  recovery directly or write it off (the Finance tier; the server
   *  re-enforces). Absent on every other report. */
  can_settle?: boolean;
}

export interface ReportIndex {
  cycle: string;
  reports: ReportMeta[];
  facets: ReportFacets;
}

export interface ReportFilters {
  partner?: string;
  insurer?: string;
  product?: string;
}

// ---- Partner MIS & Invoices (U-10 / M6, GET/POST /api/invoices/*) -----------
// The /invoices screen: per-partner payout BATCHES + two outbound documents (a
// partner MIS + a payout advice) + generate / stage-for-send
// (backend/core/invoices.py). Money is exact-decimal STRINGS or null (a dash - a
// held / on-hold figure, never a fabricated number). SEAM (b) BY CONSTRUCTION:
// stage is STAGED only, there is NO dispatch path. Generate + stage are
// Finance/Admin (the server re-enforces; the UI mirrors can_generate/can_stage).

export type InvoiceBatchStatus =
  | 'generated' | 'staged' | 'not_generated' | 'on_hold';

export interface InvoiceRow {
  partner_id: number;
  partner: string;
  partner_type_label: string;
  gst_registered: boolean;
  status: InvoiceBatchStatus;
  status_label: string;
  policies: number;              // payable policy count
  held_count: number;            // held / excluded count
  documents: number;             // 0 (no batch) or 2 (MIS + invoice)
  gross: string | null;
  gst: string | null;
  tds: string | null;
  net_payable: string | null;    // projected or the batch snapshot; null on-hold
  /** GAP-S5a R2: recoveries netted (or that would net) for cancelled
   *  policies, and what is actually paid after them. amount_payable ==
   *  net_payable when none; null wherever net_payable is null. */
  recovered: string | null;
  recoveries_count: number;
  /** ADJ-1 build note 4: the released adjustment lines printed (or that
   *  would print) on this payout and their net - INSIDE the four figures
   *  above ('of which'; an adjustment is referral fee footed with the
   *  policy rows), never added again. null wherever net_payable is null. */
  adjustments_total: string | null;
  adjustments_count: number;
  amount_payable: string | null;
  run_no: number | null;
  batch_id: number | null;
  can_generate: boolean;
  // E7: the 50/50 renewal-hold rollup (persisted rows for a generated batch,
  // the live plan's projection otherwise). A REFUSED plan (rule fires but
  // RENEWAL_HOLD_PCT is unset / a record failed the consistency belt) blocks
  // generate and carries its LOUD reason here; totals go null (dashes).
  held_5050_count: number;
  held_5050_total: string | null;
  hold_blocked_reason: string | null;
  /** Slice 1 (payout lifecycle guard): why a RE-generate is refused - the batch
   *  is staged/sent, a supplementary run exists, or a payment / TDS / GST
   *  deposit is recorded against it. Deliberately separate from
   *  hold_blocked_reason (the E7 50/50 refusal): the row captions them
   *  differently, and a shared key would print the wrong caption. */
  generate_blocked_reason: string | null;
  /** s71: payable members nobody has signed. The row marks it; it does NOT
   *  block generate this cycle (a stated decision - see DocUnapproved). */
  unapproved_count: number;
  unapproved: boolean;
  /** PAY-1 (AUD-P1-002): the footed batch no longer matches the sheet - its
   *  member set or its net has MOVED since it was generated (a reconciliation
   *  landed, a hold opened, a record was edited). The stored batch, the frozen
   *  documents and any ledger row carry the OLD figure while every screen
   *  re-derives the new one. Blocks staging server-side. */
  drift_reason: string | null;
  /** PAY-1: the cycle has no RECONCILED insurer-MIS run, so every figure is
   *  our own computation unchecked against the insurer. Cycle-level, repeated
   *  on each row so a row can explain itself in isolation. */
  unreconciled_reason: string | null;
  /** LEDGER-UX-1: the refusal generate raises for this partner while a payable
   *  member was never evaluated by a reconciliation run (null when nothing
   *  blocks). can_generate is false whenever this is set. */
  reconcile_blocked_reason: string | null;
  /** LATE-RELEASE-1: of the policies on this row, the ones carried in from
   *  an earlier cycle (INSIDE the net - 'of which'), and the own-cycle
   *  policies this payout does not pay because they were released after it
   *  closed. Null = none. */
  carried_in?: CarriedIn | null;
  carried_forward?: CarriedForward | null;
  /** PAY-7 (AUD-P6-001): the payability switch, VISIBLE. generate_batch has
   *  refused a non-payable partner since s91; until s97 no screen said so. */
  is_payable: boolean;
  non_payable_reason: string | null;
}

export interface InvoiceKpis {
  ready_to_send: number;         // generated batches
  staged: number;                // staged (in the send log)
  on_hold: number;               // partners with no payable policy
  not_generated: number;         // payable partners with no batch yet
  partners_total: number;
  stale: number;                 // PAY-1: batches the sheet has moved under
}

export interface InvoiceIndex {
  cycle: string;
  cycle_label: string;
  kpis: InvoiceKpis;
  counts: { all: number; ready: number; hold: number };
  rows: InvoiceRow[];
  can_generate: boolean;         // server gate (Finance/Admin); UI mirrors it
  /** PAY-1: cycle-level, so the banner is not inferred from 72 identical
   *  row values. Null once a RECONCILED run exists for the cycle. */
  unreconciled_reason: string | null;
}

// ---- Vendor / Partner sync (DR-3, GET/POST /api/vendors/sync/*) -------------
// The /vendor-sync review screen (DR-3b): staged vendor payloads classified
// against the Partner master (backend/core/vendor_sync.py). Staging is open to
// every role; the COMMIT is Finance/Admin (vendor_sync.VENDOR_COMMIT_ROLES -
// the server re-enforces, the UI mirrors `can_commit`) and strictly ADDITIVE:
// create NEW partners, fill an EMPTY code, record an alias. A CONFLICT or
// ERROR row is skipped LOUDLY with its reason - never applied. These unions
// mirror models.VendorSyncBatchStatus / VendorRowStatus - single source,
// never redeclared elsewhere.

export type VendorSyncBatchStatus = 'STAGED' | 'COMMITTED' | 'FAILED';
export type VendorRowStatus =
  | 'NEW' | 'MATCHED' | 'CONFLICT' | 'ERROR' | 'COMMITTED';

/** Derived live per-status row counts (VendorSyncBatch.counts()); keys are the
 *  UPPERCASE VendorRowStatus tokens + a lowercase total. */
export interface VendorRowCounts {
  NEW: number; MATCHED: number; CONFLICT: number; ERROR: number;
  COMMITTED: number; total: number;
}

/** A CONFLICT diff entry for one material field: the stored partner value vs
 *  what the vendor sent (vendor_sync._MATERIAL_LABELS). Values are strings or
 *  the gst_registered booleans/null. */
export interface VendorFieldDiff {
  current: string | boolean | null;
  vendor: string | boolean | null;
}

/** VendorRow.diff - mutually exclusive shapes ({} otherwise): MATCHED additive
 *  proposals (+ an optional state_note when the vendor state / GSTIN prefix
 *  is unrecognised - s63 also written on NEW rows); CONFLICT per-field
 *  current/vendor entries; CONFLICT identity split (code and name resolve to
 *  different partners). `state_fill` is the GST state CODE (IndianState
 *  value) to write when the partner has none - mapped from the state NAME,
 *  or (s63, when no name arrived) DECODED from the GSTIN's statutory
 *  two-digit prefix. `gstin_fill` (s63) additively fills a BLANK
 *  Partner.gstin; a DIFFERING gstin is a `gstin` CONFLICT entry instead. */
export interface VendorRowDiff {
  proposals?: {
    code_fill?: string; alias_add?: string; state_fill?: string;
    gstin_fill?: string; pan_fill?: string; address_fill?: string;
  };
  state_note?: string;
  /** s63: the payload's gstin was not a 15-char GSTIN (e.g. a literal
   *  'Yes' flag-echo) - left OFF the record, never stored malformed; the
   *  original survives in `raw`. Present on ANY row status. */
  gstin_note?: string;
  /** PARTNER-DOCS-SYNC-1: the payload's pan is not in the PAN shape, or its
   *  address is too long - left OFF the record. Present on ANY row status. */
  pan_note?: string;
  /** Also: the API address differs from the one on record (left as it is). */
  address_note?: string;
  identity?: { code_partner: string; name_partner: string };
  partner_code?: VendorFieldDiff;
  partner_type?: VendorFieldDiff;
  gst_registered?: VendorFieldDiff;
  tds_basis?: VendorFieldDiff;
  gstin?: VendorFieldDiff;
  pan?: VendorFieldDiff;
}

/** One staged vendor row (VendorRowSerializer). Absent string fields are ''
 *  (never null); gst_registered is TRI-STATE (null = not supplied - render a
 *  dash, never No). `raw` is the exact payload item the vendor sent
 *  (provenance; unknown keys ride along). */
export interface VendorRow {
  id: number;
  source_index: number;
  status: VendorRowStatus;
  status_label: string;
  reason: string;                   // authored WHY; '' on clean rows
  commit_blocked_reason: string;    // non-'' on a NEW row the commit will skip
  vendor_code: string;
  name: string;
  partner_type: string;             // 'TYPE_1' | 'TYPE_2' | ''
  gst_registered: boolean | null;
  tds_basis: string;                // 'ORGANISATION' | 'INDIVIDUAL' | ''
  gstin: string;                    // <=15 chars ('' if absent; s63)
  pan: string;                      // '' if absent or not a PAN
  registered_address: string;       // one line; '' if absent or too long
  email: string;
  rm: string;
  state: string;                    // partner STATE name as the API sent it ('' if absent)
  match_basis: string;              // 'code' | 'name' | 'alias' | 'name_code' | ''
  matched_partner: string | null;   // partner NAME (not an object)
  matched_partner_id: number | null;
  diff: VendorRowDiff;
  raw: Record<string, unknown>;
}

/** One staged vendor payload batch (VendorSyncBatchSerializer - list rows). */
export interface VendorSyncBatch {
  id: number;
  source_label: string;             // 'upload:<file>' | 'api-import' | 'file:...'
  original_filename: string;
  status: VendorSyncBatchStatus;
  status_label: string;
  notes: string;                    // FAILED batch: the stored parse reason
  uploaded_by: string | null;
  committed_by: string | null;
  committed_at: string | null;
  counts: VendorRowCounts;
  created_at: string;
}

/** GET /api/vendors/sync/<pk>/ - the batch + every row (source_index order). */
export interface VendorSyncBatchDetail extends VendorSyncBatch {
  rows: VendorRow[];
}

/** GET /api/vendors/sync/ - every batch newest first + the role-gate
 *  mirrors (vendor_sync.can_commit / can_import; the commit and import
 *  views re-enforce - the server stays the enforcement point). */
export interface VendorSyncList {
  batches: VendorSyncBatch[];
  can_commit: boolean;
  can_import: boolean;
}

/** POST /api/vendors/sync/<pk>/commit/ - the authoritative outcome. Render
 *  the success flash from THIS, never from the client-side prediction. */
export interface VendorCommitSummary {
  created: number;
  code_filled: number;
  aliases_added: number;
  state_filled: number;
  gstin_filled: number;
  pan_filled: number;
  address_filled: number;
  accepted: number;
  skipped: Array<{
    source_index: number;
    status: VendorRowStatus;
    reason: string;
  }>;
}

export interface VendorCommitResponse {
  summary: VendorCommitSummary;
  batch: VendorSyncBatchDetail;
}

export interface InvoiceHeldRow {
  policy_no: string; product: string; reason: string;
}

export interface InvoiceDocumentRef {
  kind: 'mis' | 'invoice'; label: string; available: boolean;
}

export interface InvoiceDetail {
  cycle: string;
  cycle_label: string;
  partner: {
    id: number; name: string; partner_code: string | null;
    partner_type_label: string; gst_registered: boolean;
    tds_basis_label: string;
  };
  status: InvoiceBatchStatus;
  status_label: string;
  net: {
    gross: string | null; gst: string | null;
    tds: string | null; net_payable: string | null;
    /** GAP-S5a R2: the deduction and what is paid after it. */
    recovered: string | null; amount_payable: string | null;
    /** ADJ-1 build note 4: of which released adjustment lines (inside the
     *  four figures above, never added again). */
    adjustments: string | null;
  };
  /** GAP-S5a R2: the recoveries this payout nets (null when none). */
  recoveries: RecoveryBlock | null;
  /** ADJ-1 build note 4: the adjustments this payout prints (null when none). */
  adjustments: AdjustmentBlock | null;
  policies: number;
  held: InvoiceHeldRow[];
  documents: InvoiceDocumentRef[];
  delivery: {
    recipient_emails: string[]; recipient_hint: string;
    dispatched: boolean;   // always false (seam b: STAGED only, no dispatch)
  };
  batch_id: number | null;
  run_no: number | null;
  can_generate: boolean;
  can_stage: boolean;
  /** PAY-12: why "Stage for send" is withheld - a STALE figure (drift), or a
   *  payable member that has not completed the approval chain. The server has
   *  emitted this since drift was added; nothing rendered it until s98, so
   *  the action vanished with no reason. null = nothing blocking. */
  stage_blocked_reason: string | null;
  generate_blocked_reason: string | null;
  /** Slice 5: take a STAGED batch back to generated so it can be corrected -
   *  the way out of staging, which is otherwise terminal (nothing else moves a
   *  batch back, and there is no un-link action). A status act: no total
   *  moves. Blocked once a payment / TDS / GST deposit is recorded, and then
   *  withdraw_blocked_reason says so in the server's own words. */
  can_withdraw: boolean;
  withdraw_blocked_reason: string | null;
  /** E7: the 50/50 renewal-hold rollup (persisted rows for a generated
   *  batch, the live plan's projection otherwise). Null = nothing held. */
  renewal_hold: { count: number; held_total: string | null } | null;
  /** LATE-RELEASE-1: the carried policies, each NAMED with its month, and
   *  the own-cycle policies released after this payout closed. */
  carried_in?: CarriedIn | null;
  carried_forward?: CarriedForward | null;
  /** s71: the unsigned payable members, NAMED. Null = all signed. */
  unapproved: DocUnapproved | null;
  /** SIGNED-INVOICE-1: the stored partner-SIGNED invoice PDF (null until
   *  one is uploaded), and whether THIS user may attach/replace one (role
   *  + a generated batch; the server re-enforces). */
  signed_invoice: SignedInvoiceInfo | null;
  can_upload_signed: boolean;
}

/** SIGNED-INVOICE-1: the stored signed copy's descriptor. */
export interface SignedInvoiceInfo {
  document_id: number;
  filename: string;
  byte_size: number;
  sha256: string;
  uploaded_at: string;      // ISO datetime
  uploaded_by: string | null;
}

// The two outbound documents (rendered as branded pages - the one place with no
// in-app equivalent). Money is exact-decimal STRINGS or null.

/** E7: the 50/50 renewal-hold block both documents print when the rule fired
 *  (renewal-only health business): full_gross - held_total = the taxable
 *  value advised; GST/TDS are computed on the paid half (the Q3 answer).
 *  Null = the block is absent, not empty. */
export interface DocRenewalHold {
  count: number;
  pct: string;
  held_total: string | null;
  full_gross: string | null;
  note: string;
}

/** s71: the UNAPPROVED-MEMBERS block. Payable members that carry computed
 *  figures nobody has signed off in the approval chain. The figures are
 *  correct; the signature is missing. Null = every payable member is signed
 *  (the block is ABSENT, not empty). This cycle WARNS and RECORDS - the
 *  server's invoices.REQUIRE_APPROVAL_TO_GENERATE turns it into a refusal in
 *  one line once the chain is proven. */
export interface DocUnapproved {
  count: number;
  total: number;
  policy_nos: string[];
  /** Never sent for approval - someone sends these from the Master Payout
   *  sheet. */
  not_sent: string[];
  /** Part-way through the chain: they HAVE signatures (an intermediate
   *  APPROVE only advances the step) and CANNOT be re-sent - they wait on the
   *  approver at that step. Two cases, two instructions; the server words the
   *  note and the UI never re-derives which applies. */
  in_chain: { policy_no: string; step_label: string }[];
  note: string;
}

export interface MisDocColumn {
  key: string; label: string;
  /** 'tag' (MOTOR-MIS-1): a short monochrome word-chip (Net / OD) - NOT a
   *  status, never coloured. A held row renders it as the em-dash. */
  kind: 'text' | 'int' | 'money' | 'percent' | 'status' | 'tag';
  align: 'left' | 'right' | 'center';
  /** MIS-FORMAT-1: a FACT OF THE POLICY (premiums, sum assured). It prints
   *  on held rows too; only COMPUTED cells go em-dash when a row is held. */
  policy_fact?: boolean;
}
export interface MisDocRow {
  /** 'adjustment' (ADJ-1 build note 4): a released adjustment LINE - its
   *  own row under the policy rows, footed into the totals row; record_id
   *  null, adjustment_id set, paid true. The modal styles by `paid` only. */
  id: string; status: PayoutDisplayStatus | 'adjustment';
  record_id: number | null; adjustment_id?: number;
  paid: boolean;                 // a held row (paid=false) shows an em-dash
  cells: Record<string, string | number | null>;
  /** E7: set when this row's money cells are the PAID-HALF figures - the
   *  held gross rides here, never a money cell. Null = no hold. */
  hold: { held_amount: string; hold_pct: string } | null;
  /** PAY-3 / AUD-P3-003: this row is on the PAID list and pays NOTHING. The
   *  audit stored a Rs 0.00 advice + MIS for a real partner with no marker on
   *  either, so a nil row was indistinguishable from one that paid. Null on
   *  every row that pays money. */
  zero: DocZeroRow | null;
  /** LATE-RELEASE-1: set when this row is paid here for an EARLIER cycle
   *  (released after that month's payout closed). The label is the
   *  server's: 'Carried from July 2026'. */
  carried?: { cycle: string; label: string } | null;
}

/** LATE-RELEASE-1: policies a payout pays for an earlier cycle. `net` is
 *  inside the payout's own net. `held_back` names a policy that WOULD carry
 *  but is refused because a later sheet lists its number again. */
export interface CarriedInRow {
  record_id: number; policy_no: string; from_cycle: string;
  label: string; net: string | null;
}
export interface CarriedIn {
  count: number; net: string | null; from: string[];
  held_back: { policy_no: string; reason: string }[];
  note: string | null;
  rows?: CarriedInRow[];
}

/** LATE-RELEASE-1: own-cycle policies a payout does NOT pay - released
 *  after it closed. `waiting` are paid by nothing yet. */
export interface CarriedForwardRow {
  record_id: number; policy_no: string;
  state: 'waiting' | 'paid_later';
  net: string | null; reason: string;
}
export interface CarriedForward {
  count: number; waiting: number; paid_later: number;
  net: string | null; note: string;
  rows?: CarriedForwardRow[];
}

/** PAY-3: one nil row, in PARTNER-FACING words - the internal provenance
 *  (grid cell, rule) stays on the record, the sweep and the hold reason. */
export interface DocZeroRow {
  /** true = a nil BY RULE (the engine's code-change NIL). */
  explained: boolean;
  label: string;
  note: string;
}

/** PAY-3: the document-level zero verdict. Two distinct facts, because they
 *  are different conversations: SOME rows pay nothing, and the WHOLE document
 *  pays nothing. Null when the document pays money on every row. */
export interface DocZeroPayout {
  rows: number;
  unexplained_rows: number;
  whole_document: boolean;
  note: string;
}
export interface MisDocument {
  doc_type: 'partner_mis';
  title: string; cycle: string; cycle_label: string;
  partner: {
    id: number; name: string; partner_code: string | null;
    gst_registered: boolean; tds_basis_label: string; emails: string[];
  };
  columns: MisDocColumn[];
  rows: MisDocRow[];
  totals: Record<string, string | number | null> | null;
  /** ADVICE FOOT (finance 2026-08-03): the signed paisa line under the totals
   *  row that makes it cross-foot (gross + GST - TDS + adjustment = net) under
   *  D-1 independent per-figure rounding. Null when the arithmetic is clean. */
  rounding_adjustment: string | null;
  /** E7: the 50/50 renewal-hold block (absent when nothing is held). */
  renewal_hold: DocRenewalHold | null;
  /** PAY-3 / AUD-P3-003: the zero verdict, on the document itself.
   *  Both documents carry the SAME block - they leave together and
   *  must never disagree about it. */
  zero_payout: DocZeroPayout | null;
  /** s71: the unapproved-members marker printed on the document. */
  unapproved: DocUnapproved | null;
  held_excluded: InvoiceHeldRow[];
  /** LATE-RELEASE-1: see CarriedIn / CarriedForward. */
  carried_in?: CarriedIn | null;
  carried_forward?: CarriedForward | null;
  note: string;
  /** MOTOR-MIS-1: the one-line provenance footnote printed DIRECTLY under
   *  the table (the Base column's authority). Null = absent. */
  footnote: string | null;
  /** PAY-4 / D-14: the LEGAL entity raising the payout, from document
   *  config - never a literal in this codebase. `company_on_record`
   *  false means nobody has set it and `company` is the LOUD marker. */
  brand: { company: string; company_on_record: boolean;
           wordmark_placeholder: boolean };
  /** GAP-S5a R2: the recoveries netted into this payout (null when none)
   *  and the amount payable after them; the totals row stays the net. */
  recoveries: RecoveryBlock | null;
  /** ADJ-1 build note 4: the released adjustment lines on this MIS (null
   *  when none) - each is also a ROW in `rows` (status 'adjustment') and
   *  the totals row foots it; this block carries the reasons. */
  adjustments: AdjustmentBlock | null;
  amount_payable: string | null;
}

/** How the GST amount is attributed. 'unknown' is a REAL third state, not a
 *  loading placeholder: without both states on record the CGST/SGST-vs-IGST
 *  split is withheld rather than assumed (server-derived; the UI never guesses
 *  a disposition from the presence of a cgst/igst value). */
export type SupplyDisposition = 'intra_state' | 'inter_state' | 'unknown';

/** GAP-S5a R2: the recoveries block both outbound documents and the drawer
 *  carry when a cancelled policy's paid fee is deducted from the payout.
 *  Absent (null) when nothing nets. */
export interface RecoveryBlock {
  count: number;
  total: string | null;
  net_payable: string | null;
  amount_payable: string | null;
  rows: {
    recovery_id: number; policy_no: string; cancelled_on: string;
    recovery_cycle: string; gross: string | null; gst: string | null;
    tds: string | null; net: string | null;
  }[];
  note: string;
}

/** ADJ-1 build note 4: the adjustments block both outbound documents and the
 *  drawer carry when a RELEASED partner adjustment prints on the payout -
 *  each entry as ITS OWN line (the server's label, its reason, its own
 *  gross / GST / TDS / net), the total added and the members' net it is
 *  added to. Absent (null) when none prints. Every label is the server's. */
export interface AdjustmentBlock {
  count: number;
  /** The lines' NET, and their gross / GST / TDS - all INSIDE the document's
   *  four totals (an adjustment is referral fee footed with the rows). */
  total: string | null;
  gross_total: string | null;
  gst_total: string | null;
  tds_total: string | null;
  rows: {
    adjustment_id: number; label: string;
    kind: AdjustmentKind; kind_label: string;
    cycle_month: string; cycle_label: string;
    linked_policy_no: string | null; reason: string; evidence_ref: string | null;
    gross: string | null; gst: string | null; tds: string | null; net: string | null;
  }[];
  note: string;
}

export interface PayoutAdviceDocument {
  doc_type: 'payout_advice';
  /** LATE-RELEASE-1: of the policies advised, the ones carried from an
   *  earlier cycle (inside the figures). */
  carried_in?: CarriedIn | null;
  title: string; advice_no: string; cycle: string; cycle_label: string;
  // INVOICE-DATE-1: when the advice was made (frozen copy store moment
  // once generated; the render day on an ungenerated preview).
  advice_date: string; advice_date_label: string;
  raised_on_behalf: boolean;
  supplier: {
    name: string; partner_code: string | null; gst_registered: boolean;
    gstin: string | null; state: string | null;
    /** PARTNER-DOC-FMT-1: the partner's PAN and registered address, from the
     *  partner master; null when not on record (printed as such). */
    pan: string | null; address: string | null;
  };
  /** PARTNER-DOC-FMT-1: the paying entity's registered address, GSTIN and
   *  PAN come from the document settings; null when not on record. */
  recipient: {
    name: string; state: string | null;
    address: string | null; gstin: string | null; pan: string | null;
  };
  taxable_value: string | null;
  /** ADJ-1 build note 4: the policy rows' referral fees - the taxable
   *  value's first component when adjustment lines are on the advice (each
   *  line's gross is the rest). null when nothing is payable. */
  referral_fees: string | null;
  hsn_sac: string | null;
  payment_terms: string | null;
  gst: {
    applicable: boolean;
    disposition: SupplyDisposition;
    intra_state: boolean;
    /** GST is charged but the split cannot be attributed - render the amount,
     *  withhold the CGST/SGST/IGST lines, and say why. */
    split_withheld: boolean;
    /** The PRINTED rate, resolved server-side from the same versioned
     *  config the amount came from (s98). null = the server could not resolve
     *  one rate for every row; render the amount with NO rate rather than
     *  defaulting to 18. */
    cgst_pct: string | null; cgst: string | null;
    sgst_pct: string | null; sgst: string | null;
    igst_pct: string | null; igst: string | null;
    total: string | null;
  };
  place_of_supply: {
    disposition: SupplyDisposition;
    home_state: string | null;
    partner_state: string | null;
    note: string;
  };
  tds: { section: string; pct: string | null; basis_label: string; amount: string | null };
  /** E7: the 50/50 renewal-hold block. taxable_value is ALREADY net of the
   *  held gross (full_gross - held_total = taxable value). Null = no hold. */
  renewal_hold: DocRenewalHold | null;
  /** ADVICE FOOT (finance 2026-08-03): the signed paisa line that makes the
   *  vertical arithmetic foot (taxable + GST - TDS + adjustment = net). Rides
   *  the non-net side - net is never adjusted. Null when clean. */
  rounding_adjustment: string | null;
  /** PAY-3 / AUD-P3-003: the zero verdict, on the document itself.
   *  Both documents carry the SAME block - they leave together and
   *  must never disagree about it. */
  zero_payout: DocZeroPayout | null;
  /** s71: the unapproved-members marker printed on the document. */
  unapproved: DocUnapproved | null;
  net_payable: string | null;
  reconciles_to_mis: string | null;
  /** GAP-S5a R2: net_payable reconciles to the MIS (ADJ-1: the released
   *  adjustment lines are INSIDE it); amount_payable is what is paid after
   *  recoveries. */
  recoveries: RecoveryBlock | null;
  /** ADJ-1 build note 4: the released adjustment lines on this advice
   *  (null when none) - each prints as its own line in the taxable value's
   *  composition and is footed into taxable value, GST, TDS and net. */
  adjustments: AdjustmentBlock | null;
  amount_payable: string | null;
  policies: number;
  legal_note: string;
  gst_not_applicable_note: string | null;
  /** PAY-4 / D-14: the LEGAL entity raising the payout, from document
   *  config - never a literal in this codebase. `company_on_record`
   *  false means nobody has set it and `company` is the LOUD marker. */
  brand: { company: string; company_on_record: boolean;
           wordmark_placeholder: boolean };
}

export interface SendLogRow {
  batch_id: number; partner_id: number; partner: string; run_no: number;
  net_payable: string | null;
  /** GAP-S5a R2 + ADJ-1 build note 4 */
  adjustments: string | null; recovered: string | null; amount_payable: string | null;
  recipient_emails: string[];
  recipient_hint: string; status_label: string; dispatched: boolean;
  staged_at: string;
}
export interface SendLog {
  cycle: string; cycle_label: string; rows: SendLogRow[]; dispatched: boolean;
}

// ---------------------------------------------------------------------------
// E5 - Payment Ledger (GET /api/ledger/). The per-payout COMPLIANCE record of
// what happened AFTER approval: payment made / TDS deposited to government /
// GST deposited by a GST-registered partner. It RECORDS facts and EXECUTES
// nothing (no NEFT, no dispatch - seam (b)).
//
// The three unions MIRROR the backend single-source choice sets
// (models.LedgerPaymentStatus / TdsDepositStatus / GstDepositStatus). The
// human LABEL is NOT redeclared here - the server sends `*_status_label`
// alongside each code and the UI renders that, so the wording has exactly one
// home (backend/core/models.py).
// ---------------------------------------------------------------------------
export type LedgerPaymentStatus = 'PENDING' | 'PAID' | 'PARTIAL';
export type TdsDepositStatus = 'PENDING' | 'DEPOSITED' | 'NA';
export type GstDepositStatus = 'NA' | 'AWAITING' | 'DEPOSITED';

/** One payout batch's settlement record. Money is an exact-decimal STRING or
 *  null (never a number, never a coerced 0). The reference / challan / period
 *  strings are '' when unset - they are never null. */
export interface LedgerRow {
  batch_id: number;
  partner_id: number;
  partner: string;
  run_no: number;
  net_payable: string | null;
  /** ADJ-1 build note 4: of which released adjustment lines (INSIDE
   *  net_payable, footed with the policy rows; never added again). GAP-S5a
   *  R2: recoveries netted for cancelled policies, and what is actually
   *  paid after them - amount_payable == net_payable when none applied;
   *  record_payment settles against amount_payable. */
  adjustments: string | null;
  recovered: string | null;
  amount_payable: string | null;
  tds: string | null;
  payment_status: LedgerPaymentStatus;
  payment_status_label: string;
  amount_paid: string | null;
  /** LEDGER-UX-1: the amount payable not yet recorded as paid - the figure the
   *  next transfer is recorded against (all of it while pending, the rest after
   *  a part payment, 0.00 once paid). null while the batch has no computed net. */
  balance_payable: string | null;
  /** LEDGER-UX-1: how many transfers the recorded total is made of (since the
   *  last reset). With more than one, paid_on and payment_reference are the
   *  LATEST transfer's; every transfer is in `history`. */
  payment_transfers: number;
  /** LEDGER-UX-1: why no further payment may be recorded - a part payment a
   *  second recording REPLACED before 2026-09-15 (reset it, then record each
   *  transfer again). null when recording is open. */
  payment_blocked_reason: string | null;
  paid_on: string | null;
  payment_reference: string;
  tds_status: TdsDepositStatus;
  tds_status_label: string;
  tds_deposited_on: string | null;
  tds_challan_ref: string;
  gst_registered: boolean;
  gst_status: GstDepositStatus;
  gst_status_label: string;
  gst_period: string;
  notes: string;
  has_entry: boolean;
  /** PAY-1 (AUD-P1-002): this row's net is a SNAPSHOT, and the sheet has
   *  MOVED under it. record_payment validates amount_paid against the batch
   *  net ONCE, at record time, and never again - so a payment settled against
   *  a superseded figure is simply counted as settled. Null when the batch
   *  still matches. */
  drift_reason: string | null;
  /** The recorded-fact trail, oldest-first, built server-side from the real
   *  audit rows (ledger.compliance_history). Empty when nothing is recorded. */
  history: AuditEvent[];
}

export interface LedgerKpis {
  batches_total: number;
  paid_count: number;
  partial_count: number;
  pending_count: number;
  tds_pending_count: number;
  gst_awaiting_count: number;
  net_total: string | null;
  /** ADJ-1: of which adjustment lines (inside net_total). GAP-S5a R2: the
   *  cycle's recoveries netted, and what is payable after them. */
  adjustments_total: string | null;
  recovered_total: string | null;
  payable_total: string | null;
  paid_total: string | null;
  tds_due_total: string | null;
  /** PAY-1: how many of these rows are settling a superseded figure. */
  stale_count: number;
}

/** Whole-cycle segment counts - the filter is a row VIEW, never a recount. */
export interface LedgerCounts {
  all: number; paid: number; pending: number; partial: number;
}

export interface LedgerIndex {
  cycle: string;
  cycle_label: string;
  kpis: LedgerKpis;
  counts: LedgerCounts;
  rows: LedgerRow[];
  /** Mirrors ledger.LEDGER_EDIT_ROLES (Finance/Admin); the server re-enforces
   *  every record POST with a LOUD 403. */
  can_edit: boolean;
}

// ---- OPERABILITY-1 slice A (GET/POST /api/recon/config/[append/],
// GET/POST /api/documents/config/[append/]). Two config stores that are NOT
// engine inputs: reconciliation thresholds and what the documents PRINT.
// Same append-only version-editor shape as the money rules; NO confirm
// dialog on the screen because nothing here moves money. can_edit mirrors
// recon_config.RECON_CONFIG_EDIT_ROLES / document_config.DOCUMENT_CONFIG_
// EDIT_ROLES (Finance/Admin); the server re-enforces with a LOUD 403.

/** One effective-dated version row (shared by both stores). */
export interface ConfigVersionRow {
  id: number;
  value: string;              // thresholds: plain decimal string; documents: text
  effective_month: string;    // YYYY-MM-DD (first of month)
  is_archived: boolean;
  is_current: boolean;        // the row in force for the requested cycle
  note: string;
  created_at: string | null;
}
export type ConfigInForce = 'default' | 'configured';
export interface ReconConfigGroup {
  key: string;                // ReconConfigKey code
  key_label: string;
  unit: string;               // 'rupees (absolute)' | 'days'
  default: string;            // the code default, stated as such
  in_force: ConfigInForce;
  versions: ConfigVersionRow[];   // newest effective_month first
}
export interface ReconResolvedValue { value: string; is_default: boolean; }
export interface ReconConfigPayload {
  cycle: string;              // YYYY-MM
  resolved: {
    premium_tolerance: ReconResolvedValue;
    hold_sla_days: ReconResolvedValue;
  };
  can_edit: boolean;
  groups: ReconConfigGroup[];
}
export interface DocumentConfigGroup {
  key: string;                // DocumentConfigKey code
  key_label: string;
  on_record: boolean;         // false = the document prints its LOUD marker
  versions: ConfigVersionRow[];
}
export interface DocumentResolvedValue { value: string | null; on_record: boolean; }
export interface StateCodeOption { value: string; label: string; }
export interface DocumentConfigPayload {
  cycle: string;
  resolved: {
    entity_name: DocumentResolvedValue;     // the marker text when unset
    home_state_code: DocumentResolvedValue; // a GST state CODE ('27')
    hsn_sac_code: DocumentResolvedValue;
    payment_terms: DocumentResolvedValue;
    entity_address: DocumentResolvedValue;  // PARTNER-DOC-FMT-1
    entity_gstin: DocumentResolvedValue;
    entity_pan: DocumentResolvedValue;
    state_codes: StateCodeOption[];         // models.IndianState, single source
  };
  can_edit: boolean;
  groups: DocumentConfigGroup[];
}
/** POST body for both append routes. */
export interface AppendVersionBody {
  key: string;
  value: string;
  effective_month: string;    // YYYY-MM-DD, first of month
  note: string;
}

// ---- OPERABILITY-1 slice B (GET /api/grids/catalog/, GET /api/grids/
// catalog/versions/<id>/). READ-ONLY projection of the dimensional grid the
// engine prices from. `resolving` restates rate_resolver STEP 1 (latest
// ACTIVE version effective on-or-before resolving_at = the first of the
// cycle); each policy actually resolves at its OWN issue date.
export type GridVersionStatus = 'DRAFT' | 'ACTIVE' | 'ARCHIVED';
export interface GridProduct { code: ProductLine; label: string; }
export interface GridCatalogVersion {
  id: number;
  product: ProductLine;
  product_label: string;
  slab_code: string;
  slab_label: string;
  slab_is_active: boolean;    // false = RETIRED slab: its partners HOLD before any pick
  effective_month: string;    // YYYY-MM-DD
  status: GridVersionStatus;
  status_label: string;
  cell_count: number;         // live cells
  archived_cell_count: number;
  source_ref: string;
  note: string;
  resolving: boolean;
  created_at: string | null;
}
export interface GridDimension {
  product: ProductLine;
  product_label: string;
  name: string;
  match_kind: string;
  match_kind_label: string;
  source_ref: string;
  is_required: boolean;
  weight: number;
  vocabulary_size: number;
}
export interface BandInterval {
  label: string;
  lower: string | null;
  lower_inclusive: boolean;
  upper: string | null;       // null = open-ended
  upper_inclusive: boolean;
}
export interface GridBandScheme {
  id: number;
  product: ProductLine;
  dimension_name: string;
  source_field: string;
  effective_month: string;
  is_archived: boolean;
  resolving: boolean;
  note: string;
  intervals: BandInterval[];
}
export interface GridMembershipTable {
  id: number;
  product: ProductLine;
  name: string;
  source_field: string;
  effective_month: string;
  is_archived: boolean;
  resolving: boolean;
  entry_count: number;        // counts only - a table can hold thousands
  note: string;
}
export interface GridCatalog {
  cycle: string;              // YYYY-MM
  resolving_at: string;       // YYYY-MM-DD the `resolving` flags are computed for
  products: GridProduct[];    // the ProductLine universe, sorted by code
  versions: GridCatalogVersion[];
  dimensions: GridDimension[];
  band_schemes: GridBandScheme[];
  membership_tables: GridMembershipTable[];
  motor_basis: MotorBasisMatrix;
}
export interface GridCell {
  id: number;
  key: Record<string, string>;   // dimension name -> token
  key_signature: string;
  rate: string;               // PERCENT units, the DISPLAYED value (D-08)
  basis: string;              // RateBasis code
  basis_label: string;
  specificity: number;
  is_archived: boolean;
  note: string;
}
export interface GridVersionDetail extends GridCatalogVersion {
  resolving_at: string;
  cells: GridCell[];          // live first, archived after
}

// ---- OPERABILITY-1 slice C (mockup OPS-C): Grid Loads - the month load as a
// staged surface (GET/POST /api/grids/loads/, .../<id>/, .../draft/,
// .../activate/, .../abandon/). Shapes mirror grid_month_load.batch_row /
// batch_detail / index. The status vocabulary is models.GridLoadStatus and
// the severities are grid_loader.SEV_* (PROPAGATION_MAP: GRID LOAD STATUS) -
// the screen's meta maps are exhaustive switches over these unions.
export type GridLoadStatus = 'LINTED' | 'REFUSED' | 'DRAFTED' | 'ACTIVATED' | 'ABANDONED';
export type LintSeverity = 'BLOCKING' | 'WARN' | 'INFO';

export interface GridLoadShape {
  code: string;
  label: string;
  slab_code: string;
  expect_sheets: string[];
  parsed_blocks: string[];        // block ids the shape PARSES
  enumerated_blocks: string[];    // listed by the shape, never parsed
  /** The files the shape takes, in upload order (file, file_2, ...). One
   *  rate book for most; a grid read from several files lists each. */
  files?: GridLoadFileSlot[];
}
export interface GridLoadFileSlot { key: string; label: string; }
export interface GridLoadFile extends GridLoadFileSlot {
  filename: string; md5: string; size: number;
}
export interface GridLoadActor { id: number; username: string; name: string; }
export interface GridLoadActions { draft: boolean; activate: boolean; abandon: boolean; }
export interface GridLoadVersionCounts { draft: number; active: number; archived: number; }
export type LintCounts = Partial<Record<LintSeverity, number>>;

export interface LintFinding {
  severity: LintSeverity;
  code: string;
  where: string;
  message: string;
  /** Structured facts some findings carry (slice D's repointed columns
   *  send the sample values here); never parsed out of `message`. */
  values?: string[];
}
export interface CarrySample {
  source_key: string;
  member_value: string;
  alternatives: string[];
  match_attrs: Record<string, string>;
}
export interface CarryCheck {
  table: string;
  prior_table_id: number;
  prior_month: string;            // YYYY-MM-DD
  prior_entries: number;
  new_entries: number;
  not_carried: number;
  samples: CarrySample[];         // at most grid_month_load.CARRY_SAMPLE
}
export interface MonthTable {
  kind: 'membership_table' | 'band_scheme';
  name: string;
  entries: number;
  exists: boolean;                // already live for (product, month)
}
export interface ExistingVersion { id: number; status: GridVersionStatus; source_ref: string; }
export interface LintBlock {
  block_id: string;
  sheet: string;
  product: string;
  product_label: string;
  parsed: boolean;
  skip_reason: string;
  title_found: string;
  stats: Record<string, number | string>;
  existing_version: ExistingVersion | null;
  month_tables: MonthTable[];
  carry_check: CarryCheck[];
  findings: LintFinding[];
}
export interface DraftSkipped { block_id: string; product: string; version_id: number; status: string; }
export interface DraftOutcome {
  version_ids: number[];
  skipped: DraftSkipped[];
  created_tables: number[];
  created_schemes: number[];
  entries_added_to_existing_tables: number[];
  /** The declared insurer / plan names put on the tables this draft made
   *  (absent on a draft loaded before 2026-12-15). Whole or nothing: any
   *  refusal means none was added. */
  names?: DraftNames;
  at: string;
}
export interface DraftNameRefusal {
  table: string; source_key: string; member_value: string; why: string;
}
export interface DraftNames {
  tables: string[];
  declared: number;
  added: number;
  already_present: number;
  refused: DraftNameRefusal[];
}
export interface LintReport {
  label?: string;
  sheets?: string[];
  hidden_sheets?: string[];
  book_findings?: LintFinding[];
  blocks?: LintBlock[];
  counts?: LintCounts;
  blocking?: boolean;
  parsed_blocks?: number;
  loadable_blocks?: number;
  draft?: DraftOutcome;
}
export interface GridLoadRow {
  id: number;
  shape_code: string;
  shape_label: string;
  shape_fingerprint: string;
  slab_code: string;
  slab_label: string;
  effective_month: string;        // YYYY-MM-DD (the 1st)
  original_filename: string;
  book_md5: string;
  book_size: number;
  /** Every file of the load, in the shape's order. */
  files?: GridLoadFile[];
  note: string;
  status: GridLoadStatus;
  status_label: string;
  counts: LintCounts;
  blocking: boolean;
  parsed_blocks: number;
  loadable_blocks: number;
  version_ids: number[];
  version_counts: GridLoadVersionCounts;
  created_by: GridLoadActor | null;
  created_at: string | null;
  drafted_by: GridLoadActor | null;
  drafted_at: string | null;
  activated_by: GridLoadActor | null;
  activated_at: string | null;
  closed_by: GridLoadActor | null;
  closed_at: string | null;
  close_reason: string;
  actions: GridLoadActions;       // server-sent; the screen mirrors, never a role list
}
export interface GridLoadIndex {
  shapes: GridLoadShape[];
  can_stage: boolean;
  can_activate: boolean;
  max_book_bytes: number;
  batches: GridLoadRow[];         // newest first
}
export interface GridLoadVersion {
  id: number;
  product: string;
  product_label: string;
  slab_code: string;
  effective_month: string;
  status: GridVersionStatus;
  status_label: string;
  cell_count: number;
  source_ref: string;
}
export interface GridLoadDetail extends GridLoadRow {
  lint_report: LintReport;        // the report the reviewer saw, as stored
  versions: GridLoadVersion[];
}

// ---- OPERABILITY-1 slice D (mockup OPS-D): Upload layouts - changing what a
// column MEANS as PROPOSE -> DIFF -> APPLY (GET/POST
// /api/ingestion/templates/proposals/, .../<id>/, .../apply/, .../discard/).
// Shapes mirror template_edits.index / proposal_row / proposal_detail. The
// canonical vocabulary and the severities are SERVER-SENT (PROPAGATION_MAP:
// CANONICAL POLICY FIELDS, LINT SEVERITY) - the screen never enumerates them.
export type TemplateProposalStatus = 'PROPOSED' | 'APPLIED' | 'DISCARDED';

export interface PolicySourceOption { code: string; label: string; }

export interface UploadLayout {
  id: number;
  name: string;
  source: string;
  source_label: string;
  sheet_name: string;
  header_row_index: number;
  // '' = undeclared; DAY_FIRST / MONTH_FIRST (models.SourceDateFormat)
  date_format: string;
  column_map: Record<string, string>;
  is_active: boolean;
  batches: number;
  consolidated_batches: number;
  tracked: boolean;             // a layout of this name is also tracked in code
}
export interface TemplateChangeCounts {
  added: number; repointed: number; unmapped: number; settings: number;
}
export interface TemplateDiff {
  added: Record<string, string>;
  repointed: Record<string, [string, string]>;
  unmapped: Record<string, string>;
  settings_changed: Record<string, [string | number | boolean, string | number | boolean]>;
}
export interface TemplateSampleReport {
  sheets: string[];
  header: string[];             // the header row the proposal points at
  header_found: boolean;
}
export interface TemplateProposalReport {
  diff?: TemplateDiff;
  findings?: LintFinding[];     // same severity vocabulary as the grid loads
  counts?: LintCounts;
  blocking?: boolean;
  live?: UploadLayout | null;   // the row as the diff was computed against
  sample?: TemplateSampleReport | null;
  consolidated_batches?: number;
}
export interface TemplateProposalRow {
  id: number;
  template_id: number | null;
  name: string;
  source: string;
  sheet_name: string;
  header_row_index: number;
  date_format: string;
  creates_template: boolean;
  status: TemplateProposalStatus;
  status_label: string;
  counts: LintCounts;
  blocking: boolean;
  stale: boolean;               // the layout moved since the diff was computed
  change_counts: TemplateChangeCounts;
  sample_filename: string;
  sample_md5: string;
  sample_size: number;
  note: string;
  created_by: GridLoadActor | null;
  created_at: string | null;
  closed_by: GridLoadActor | null;
  closed_at: string | null;
  close_reason: string;
  actions: { apply: boolean; discard: boolean };
}
export interface TemplateProposalDetail extends TemplateProposalRow {
  report: TemplateProposalReport;
  column_map: Record<string, string>;
}
export interface UploadLayoutIndex {
  canonical_fields: string[];
  required_fields: string[];
  attribute_fields: string[];
  sources: PolicySourceOption[];
  tracked_names: string[];
  max_sample_bytes: number;
  can_propose: boolean;
  can_apply: boolean;
  templates: UploadLayout[];
  proposals: TemplateProposalRow[];
}
/** The read-only peek the propose form's column picker is built from
 *  (POST /api/ingestion/templates/sample/): the file's OWN sheets, header
 *  row and up to three values under each header. Writes nothing. */
export interface TemplateSamplePeek {
  filename: string;
  md5: string;
  size: number;
  sheets: string[];
  sheet: string;
  sheet_found: boolean;
  header_row_index: number;
  header: string[];
  header_found: boolean;
  values: Record<string, string[]>;
  duplicate_headers: string[];
  rows_read: number;
  truncated_columns: boolean;
}
export interface ProposeTemplateBody {
  template_id: number | null;
  name: string;
  source: string;
  sheet_name: string;
  header_row_index: number;
  date_format: string;
  column_map: Record<string, string>;
  note: string;
}

// ---------------------------------------------------------------------------
// ADJ-1 - Partner Adjustments (GET/POST /api/adjustments/, GET/PATCH
// /api/adjustments/<id>/, POST .../submit|decide|archive/). An amount owed to
// a partner that belongs to NO policy row (D-39). The figures are DERIVED at
// the run site from the ex-GST gross finance enters - the UI formats them,
// never computes them. The unions MIRROR the backend single-source choice
// sets (models.AdjustmentKind / AdjustmentStatus / ApprovalStep); every human
// LABEL comes from the server (`kind_label`, `status_label`,
// `current_step_label`, `next.step_label`, the timeline's `step_label`) and
// is NOT redeclared here (docs/PROPAGATION_MAP.md).
// ---------------------------------------------------------------------------
// 'HOLD_RELEASE' (REL-1) is written by the server only - a released
// renewal hold; the raise form never offers it (`kinds` leaves it out).
export type AdjustmentKind = 'REWARD' | 'CORRECTION' | 'OTHER' | 'HOLD_RELEASE';
export type AdjustmentStatus =
  | 'DRAFT' | 'IN_CHAIN' | 'RELEASED' | 'REJECTED' | 'ARCHIVED';
export type AdjustmentStep = 'OPERATIONS' | 'REVIEW' | 'APPROVE' | 'RELEASE';

export interface AdjustmentPartner {
  id: number;
  name: string;
  gst_registered: boolean;
  tds_basis: TdsBasis;
  is_payable: boolean;
  non_payable_reason: string;
}

export interface AdjustmentUser {
  id: number;
  username: string;
  role: Role | null;
  /** The server's Role label ('Operations', 'Finance', ...). */
  role_label: string;
}

/** The step awaiting a signature and the roles that may sign it - the
 *  server's chain policy, never a client copy. Null unless IN_CHAIN. */
export interface AdjustmentNext {
  step: AdjustmentStep;
  step_label: string;
  roles: Role[];
  role_labels: string[];
}

export interface AdjustmentLinkedPolicy {
  id: number;
  policy_no: string;
  insurer: string;
  issue_date: string | null;
  /** The linked policy's own commission net, if a record exists. */
  commission_net: string | null;
}

/** One adjustment entry. Money is an exact-decimal STRING (never a number,
 *  never a coerced 0); the derived figures are ALWAYS present on an entry
 *  (the server refuses a draft it cannot derive). */
/** Build note 4: the payout batch a RELEASED entry printed on. */
export interface AdjustmentPayoutBatchRef {
  id: number;
  month: string;           // YYYY-MM-DD (first of the batch's cycle month)
  run_no: number;
  status: string;          // PayoutBatchStatus
  status_label: string;
}

export interface AdjustmentRow {
  id: number;
  cycle_month: string;               // YYYY-MM-01
  partner: AdjustmentPartner;
  kind: AdjustmentKind;
  kind_label: string;
  gross_amount: string | null;
  gst_registered: boolean;
  /** The percentage snapshot EXACTLY as stored, trailing zeros dropped
   *  ('18.125', '2'); rendered as sent, never rounded. */
  gst_pct: string | null;
  gst_amount: string | null;
  final_referral: string | null;
  tds_basis: TdsBasis;
  tds_pct: string | null;
  tds_amount: string | null;
  net_payable: string | null;
  /** Each figure's provenance, in the server's words. */
  provenance: { gst: string; tds: string; formula: string };
  linked_policy_no: string;
  linked_policy: AdjustmentLinkedPolicy | null;
  reason: string;
  evidence_ref: string;
  status: AdjustmentStatus;
  status_label: string;
  current_step: AdjustmentStep | null;
  current_step_label: string | null;
  next: AdjustmentNext | null;
  /** The step a submission signs (the chain's first) and the step it goes
   *  to (null unless DRAFT) - the drawer's awaiting line and the submit
   *  confirm read these, never a client constant. */
  first_step: AdjustmentNext;
  after_submit: AdjustmentNext | null;
  raised_by: AdjustmentUser | null;
  raised_at: string;                 // ISO datetime
  updated_at: string;
  /** True for a RELEASED entry: it prints on the partner's next generated
   *  payout advice (or has printed - see payout_batch). The release GATE
   *  decides whether an entry can still be released, not whether released
   *  money prints. */
  prints_on_advice: boolean;
  /** Build note 4: the line the advice prints for this entry (the server's
   *  words - 'Adjustment - Reward'), and the payout batch a RELEASED entry
   *  printed on; null while it awaits the partner's next generated payout. */
  advice_line_label: string;
  payout_batch: AdjustmentPayoutBatchRef | null;
}

/** The write controls THIS user gets on THIS entry - the server's
 *  adjustments.actions_for, mirrored, never recomputed (both identity
 *  guards and the release gate live there). */
export interface AdjustmentActions {
  edit: boolean;
  submit: boolean;
  approve: boolean;
  reject: boolean;
  archive: boolean;
  /** REJECTED only: whoever may raise may copy it into a fresh draft. */
  raise_again: boolean;
  blocked_reason: string;
}

export interface AdjustmentDecisionRow {
  step: AdjustmentStep;
  step_label: string;
  decision: 'APPROVE' | 'REJECT';
  decided_by: AdjustmentUser | null;
  decided_at: string;
  note: string;
}

export interface AdjustmentDetail extends AdjustmentRow {
  timeline: AdjustmentDecisionRow[];
  actions: AdjustmentActions;
}

export interface AdjustmentSummaryCell {
  count: number;
  net_payable: string | null;
}

export interface AdjustmentIndex {
  cycle: string;
  /** The four LIVE statuses; ARCHIVED has no cell. */
  summary: Record<'DRAFT' | 'IN_CHAIN' | 'RELEASED' | 'REJECTED', AdjustmentSummaryCell>;
  /** Every entry of the cycle (archived included) unless a status filter
   *  was sent. */
  rows: AdjustmentRow[];
  /** The kind vocabulary with the server's labels (the dialog's select). */
  kinds: Array<{ value: AdjustmentKind; label: string }>;
  can_raise: boolean;
  can_archive: boolean;
  /** True since build note 4 (the payout advice prints a released entry as
   *  its own line): the final step signs. False only if the server's gate
   *  is shut again - the final step then refuses, and the drawer says so. */
  release_open: boolean;
}

export interface AdjustmentDraftBody {
  partner_id: number;
  cycle_month: string;               // YYYY-MM or YYYY-MM-01
  kind: AdjustmentKind;
  gross_amount: string;
  reason: string;
  linked_policy_no?: string;
  evidence_ref?: string;
}


// ---- PARTNER-PORTAL-1: the partner portal payloads ------------------------
// Everything here is the LOGIN's own linked partner - the server keys every
// query on it; there is no partner id parameter anywhere to tamper with.

export interface PortalStatement {
  batch_id: number;
  run_no: number;
  net_payable: string | null;
  recovered: string | null;
  amount_payable: string | null;
  paid_status: 'PENDING' | 'PAID' | 'PARTIAL';
  paid_status_label: string;
  amount_paid: string | null;
  paid_on: string | null;
  /** Which FROZEN documents exist to download (mis / invoice / signed). */
  documents: Record<'mis' | 'invoice' | 'signed', boolean>;
}

export interface PortalCycle {
  cycle: string;             // ISO first-of-month
  cycle_label: string;       // 'July 2026'
  policies: number;
  net_premium_total: string;
  by_product: Record<string, number>;
  /** Null until BeyondSure has PREPARED a payout batch for the cycle -
   *  absent, never a fabricated zero. */
  statement: PortalStatement | null;
}

export interface PortalSummary {
  partner: { id: number; name: string; partner_code: string | null };
  cycles: PortalCycle[];
  policies_total: number;
  open_tickets: number;
}

export interface PortalTicket {
  id: number;
  partner: string;
  partner_id: number;
  subject: string;
  body: string;
  linked_policy_no: string | null;
  status: 'OPEN' | 'RESOLVED' | 'DECLINED';
  status_label: string;
  resolution_note: string | null;
  resolved_by: string | null;
  resolved_at: string | null;
  created_at: string;
}

export interface PortalAdjustmentRow {
  id: number;
  cycle_label: string;
  kind_label: string;
  reason: string;
  gross: string | null;
  gst: string | null;
  tds: string | null;
  net: string | null;
}

export interface PortalAdjustments {
  adjustments: PortalAdjustmentRow[];
  tickets: PortalTicket[];
}

/** The ops side of the request queue (Adjustments screen panel). */
export interface AdjustmentTicketQueue {
  rows: PortalTicket[];
  can_resolve: boolean;
}

// ---------------------------------------------------------------------------
// REL-1: Renewal holds (GET /payouts/renewal-holds/, the drawer, the
// release). Every word and figure is the server's (core/hold_release.py);
// the screen formats, never computes. Money and shares arrive as decimal
// strings; null means "not there", always with its reason beside it.
// ---------------------------------------------------------------------------
export type RenewalHoldResult =
  'MEETS_QUARTER' | 'MEETS_YEAR' | 'DOES_NOT_MEET' | 'CANNOT_TEST' | 'RELEASED';

export interface RenewalHoldPeriodCell {
  share: string | null;
  total: string | null;
  note: string;
}

export interface RenewalHoldRow {
  partner_id: number;
  partner: string;
  partner_type: string;
  partner_type_label: string;
  quarter: RenewalHoldPeriodCell;
  year: RenewalHoldPeriodCell;
  result: RenewalHoldResult;
  result_label: string;
  held: string;
  held_count: number;
  held_note: string;
  would_pay: string | null;
  would_pay_note: string;
  releasable: boolean;
}

export interface RenewalHoldsOverview {
  month: string;
  month_label: string;
  fy_label: string;
  quarter_label: string;
  year_label: string;
  threshold_pct: string;
  fresh_floor: string;
  strip: {
    partners_with_held: number;
    holding_now: number;
    released_this_year: number;
    held_total: string;
    meet_with_held: number;
    meet_in_all: number;
    could_release: string;
  };
  filters: Array<{ key: string; label: string; count: number }>;
  rows: RenewalHoldRow[];
  can_release: boolean;
  role_note: string;
}

export interface RenewalHoldTest {
  key: string;
  name: string;
  range: string;
  releases: boolean;
  empty: boolean;
  total_premium: string;
  fresh_premium: string | null;
  portability_premium: string | null;
  top_up_premium: string | null;
  below_floor_count: number;
  below_floor_premium: string;
  share: string | null;
  needed: string;
  met: boolean | null;
}

export interface RenewalHoldGroup {
  label: string;
  earlier: boolean;
  count: number;
  total: string;
  records: Array<{
    hold_id: number; record_id: number; policy_no: string;
    month_label: string; insurer: string; held_amount: string;
  }>;
}

export interface RenewalHoldPays {
  gross?: string;
  gst_registered?: boolean;
  gst_pct?: string;
  gst_amount?: string;
  tds_basis?: string;
  tds_basis_label?: string;
  tds_pct?: string;
  tds_amount?: string;
  net?: string;
  error: string | null;
}

export interface RenewalHoldReleaseBlock {
  adjustment_id: number | null;
  released_at: string;
  released_by: string;
  note: string;
  gross: string;
  gst_amount: string | null;
  tds_amount: string | null;
  net: string | null;
  count: number;
  groups: RenewalHoldGroup[];
  paid_on: { month: string; month_label: string; status: string } | null;
}

export interface RenewalHoldDetail {
  partner_id: number;
  partner: string;
  partner_type_label: string;
  month: string;
  month_label: string;
  result: RenewalHoldResult;
  result_label: string;
  cannot_test_reason: string;
  tests: RenewalHoldTest[];
  test_note: string;
  held: {
    period: string; period_label: string; count: number; total: string;
    groups: RenewalHoldGroup[];
  };
  pays: RenewalHoldPays | null;
  held_gross_only: string | null;
  can_release: boolean;
  say: string;
  releases: RenewalHoldReleaseBlock[];
  expect: string;
  released?: {
    adjustment_id: number; partner: string; gross: string; net: string;
    count: number; period_label: string;
  };
}
