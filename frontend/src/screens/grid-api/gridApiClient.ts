// GRID-API-1: the Grid API screen's types and calls. Kept beside the screen
// (not in api/types.ts) - the payloads belong to this one surface.
import { request } from '../../api/client';

export type QuoteStatus = 'OK' | 'NOT_AVAILABLE' | 'INVALID';

/** What the Beyond platform's server sends for one quote. */
export type QuoteRequest = Record<string, string | number>;

export interface QuoteCommission {
  before_gst: string;
  gst: string;
  with_gst: string;
  tds: string;
  net_payable: string;
}

export interface QuoteDetail {
  applied_rules?: Record<string, unknown> | null;
  rate_cell?: { key: Record<string, string>; note: string; basis: string };
}

export interface QuoteAnswer {
  status: QuoteStatus;
  estimated?: boolean;
  ref: string | null;
  warnings: string[];
  // OK
  partner_code?: string;
  product?: string;
  insurer?: string;
  business_type?: string;
  as_of?: string;
  rate_pct?: string;
  base?: { field: 'net_premium' | 'od_premium'; amount: string };
  commission?: QuoteCommission;
  gst_pct?: string;
  tds_pct?: string;
  grid?: { slab: string | null; effective_month: string | null };
  zero_rate?: boolean;
  multi_year?: { term_years: number; full_base: string; divided_base: string } | null;
  // NOT_AVAILABLE
  reason_code?: string;
  reason?: string;
  fields_not_sent?: string[];
  // INVALID
  errors?: Record<string, string>;
  // staff only: the engine's own words (a string) or the provenance
  detail?: string | QuoteDetail;
}

export interface QuoteField {
  name: string;
  type: 'str' | 'money' | 'int' | 'date';
  required: boolean;
  help: string;
}

export interface QuoteReference {
  fields: QuoteField[];
  products: string[];
  business_types: string[];
  vehicle_types: string[];
  policy_types: string[];
  insurers: string[];
  reason_codes: Record<string, string>;
  max_batch: number;
}

export interface LeadRow {
  ref: string;
  partner_code: string;
  product: string;
  product_type: string;
  insurer: string;
  plan: string;
  net_premium: string;
  lead_status: string;
  created_at: string;
  request?: QuoteRequest;
  estimate: QuoteAnswer | null;
  not_ready?: string;
}

export interface LeadPage {
  configured: boolean;
  detail?: string;
  from?: string;
  upto?: string;
  page?: number;
  last_page?: number | null;
  total?: number | null;
  counts?: { priced: number; not_available: number; not_ready: number };
  rows: LeadRow[];
}

export interface UsageCounts {
  calls: number;
  quotes_ok: number;
  quotes_not_available: number;
  quotes_invalid: number;
}

export interface ApiClientRow {
  id: number;
  name: string;
  key_prefix: string;
  is_active: boolean;
  rate_limit_per_min: number;
  include_detail: boolean;
  created_at: string;
  created_by: string | null;
  revoked_at: string | null;
  revoked_by: string | null;
  last_used: string | null;
  today: UsageCounts;
  total: UsageCounts;
}

export interface ApiClientsPayload {
  clients: ApiClientRow[];
  can_admin: boolean;
  key_header: string;
  created?: { id: number; name: string; key: string };
}

export const gridApi = {
  reference: () => request<QuoteReference>('/quote/reference/'),
  preview: (body: QuoteRequest) =>
    request<QuoteAnswer>('/quote/preview/', { method: 'POST', body }),
  leads: (from: string, upto: string, page: number) =>
    request<LeadPage>('/quote/beyond-leads/?from=' + encodeURIComponent(from)
      + '&upto=' + encodeURIComponent(upto) + '&page=' + page),
  clients: () => request<ApiClientsPayload>('/api-clients/'),
  createClient: (body: { name: string; rate_limit_per_min: number; include_detail: boolean }) =>
    request<ApiClientsPayload>('/api-clients/', { method: 'POST', body }),
  revokeClient: (id: number) =>
    request<ApiClientsPayload>('/api-clients/' + id + '/revoke/', { method: 'POST' }),
};
