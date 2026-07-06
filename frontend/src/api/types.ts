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

export interface CalcConfig {
  cycle: string;
  gst_pct: string | null;
  renewal_hold_pct: string | null;
  tiers: TierConfig[];
  tds: TdsConfig[];
}
