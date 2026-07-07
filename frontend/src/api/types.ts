// Types mirror the DRF API shapes exactly (backend/core/serializers.py +
// views.py). The domain choice sets are single-sourced in the backend
// (backend/core/models.py TextChoices); these string unions must track them.

export type Role = 'ADMIN' | 'OPERATIONS' | 'FINANCE' | 'VIEWER';
export type ProductLine = 'HEALTH' | 'MOTOR' | 'LIFE' | 'SME' | 'TRAVEL';
export type PartnerType = 'TYPE_1' | 'TYPE_2';

export interface Me {
  id: number;
  username: string;
  name: string;
  email: string;
  role: Role;
  role_label: string;
}

export interface MeResponse {
  authenticated: boolean;
  user: Me | null;
}

/** One versioned referral-rate CELL as served by GET /api/grids/. The screen
 *  synthesizes grid "documents" over these (see grids/synthesize.ts). */
export interface RateGridCell {
  id: number;
  product: ProductLine;
  segment: string;
  insurer: string;
  partner_type: PartnerType;
  sum_insured_band: string;
  rate: string;            // PERCENT units, exact decimal string ("12.0000")
  effective_month: string; // ISO date, first-of-month
  is_archived: boolean;
  created_at: string;      // ISO datetime
}

export interface TierConfig { key: PartnerType; label: string; pct: string | null; }
export interface TdsConfig { key: string; label: string; pct: string | null; }

/** The composite Master Payout row status (single-sourced server-side in
 *  core/payouts.py): calc HOLD x reconciliation MatchResult x payout hold. */
export type PayoutDisplayStatus =
  | 'reconciled' | 'hold' | 'mismatch' | 'calculated';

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
  tier_pct_used: string | null;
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
}

export interface PayoutCounts {
  all: number;
  reconciled: number;
  hold: number;
  mismatch: number;
  calculated: number;
}

export interface PayoutListResponse {
  cycle: string;
  counts: PayoutCounts;
  results: PayoutRow[];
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
  kind: 'calc' | 'hold' | 'approval' | 'recon' | 'release';
  what: string;
  who: string;
  when: string;          // ISO datetime
  result?: string;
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
  rate_grid: RateGridRef | null;
  reconciliation: ReconciliationSummary | null;
  audit: AuditEvent[];
  updated_at: string;
}

export interface CalcConfig {
  cycle: string;
  gst_pct: string | null;
  renewal_hold_pct: string | null;
  tiers: TierConfig[];
  tds: TdsConfig[];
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
  | 'partners_cleared';

export interface DashboardKpis {
  net_payable: string | null;
  gross_referral: string | null;
  gst: string | null;
  tds: string | null;
  payable_count: number;
  reconciled: { count: number; amount: string | null };
  on_hold: {
    count: number;
    amount: string | null;         // withheld-but-COMPUTED figures only
    no_figure_count: number;       // held rows with no computable figure (motor)
    mismatch_count: number;
  };
  partners: { total: number; cleared: number };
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
