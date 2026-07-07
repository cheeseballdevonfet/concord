// Thin typed API client. Same-origin in dev via the Vite /api proxy, so the
// Django session cookie flows automatically (credentials: 'include'). Unsafe
// methods echo the CSRF cookie in X-CSRFToken (DRF SessionAuthentication).

import type {
  ApprovalAction, ApprovalDecisionResponse, ApprovalHistoryRow,
  ApprovalOverview, ApprovalRecord, CalcConfig, DashboardResponse, MeResponse,
  PayoutDetail, PayoutListResponse, RateGridCell,
} from './types';

const BASE = '/api';

export class ApiError extends Error {
  status: number;
  constructor(status: number, message: string) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

function readCookie(name: string): string | null {
  const match = document.cookie.match(
    new RegExp('(?:^|; )' + name + '=([^;]*)'),
  );
  return match ? decodeURIComponent(match[1]) : null;
}

interface RequestOptions {
  method?: 'GET' | 'POST';
  body?: unknown;
}

async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
  const method = opts.method ?? 'GET';
  const headers: Record<string, string> = {};
  if (opts.body !== undefined) headers['Content-Type'] = 'application/json';
  if (method !== 'GET') {
    const token = readCookie('csrftoken');
    if (token) headers['X-CSRFToken'] = token;
  }

  let resp: Response;
  try {
    resp = await fetch(BASE + path, {
      method,
      credentials: 'include',
      headers,
      body: opts.body !== undefined ? JSON.stringify(opts.body) : undefined,
    });
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Is the backend running?');
  }

  const text = await resp.text();
  const data = text ? safeParse(text) : null;
  if (!resp.ok) {
    const detail =
      (data && typeof data === 'object' && 'detail' in data
        ? String((data as { detail: unknown }).detail)
        : null) ?? ('Request failed (HTTP ' + resp.status + ').');
    throw new ApiError(resp.status, detail);
  }
  return data as T;
}

function safeParse(text: string): unknown {
  try {
    return JSON.parse(text);
  } catch {
    return null;
  }
}

// ---- endpoints -----------------------------------------------------------

export const api = {
  getMe: () => request<MeResponse>('/auth/me/'),

  login: (username: string, password: string) =>
    request<MeResponse>('/auth/login/', {
      method: 'POST',
      body: { username, password },
    }),

  logout: () => request<MeResponse>('/auth/logout/', { method: 'POST' }),

  getConfig: (cycle?: string) =>
    request<CalcConfig>('/config/' + (cycle ? '?cycle=' + cycle : '')),

  /** All rate-grid cells (including archived history) for document synthesis. */
  getGrids: () =>
    request<RateGridCell[]>('/grids/?include_archived=true'),

  /** The cycle's Master Payout rows + live per-status counts. `status` filters
   *  the rows (counts stay over the full scope). */
  getPayouts: (cycle: string, status?: string) =>
    request<PayoutListResponse>(
      '/payouts/?cycle=' + encodeURIComponent(cycle)
      + (status && status !== 'all' ? '&status=' + status : '')),

  /** One record's full derivation / reconciliation / audit payload (drawer). */
  getPayout: (id: number) => request<PayoutDetail>('/payouts/' + id + '/'),

  /** The cycle's month-at-a-glance aggregate (KPIs + charts + needs-attention). */
  getDashboard: (cycle: string) =>
    request<DashboardResponse>(
      '/dashboard/?cycle=' + encodeURIComponent(cycle)),

  // ---- approvals (M5) ----------------------------------------------------

  /** The chain + per-step in-flight counts + which steps THIS user may act on
   *  (the UI gates actions off my_steps; the server re-enforces). */
  getApprovalOverview: () => request<ApprovalOverview>('/approvals/overview/'),

  /** The CALCULATED records awaiting action at one step (the per-step queue). */
  getApprovalQueue: (step: string) =>
    request<ApprovalRecord[]>(
      '/approvals/queue/?step=' + encodeURIComponent(step)),

  /** One record's full approval history (M10), oldest first. */
  approvalHistory: (id: number) =>
    request<ApprovalHistoryRow[]>(
      '/approvals/records/' + id + '/history/'),

  /** Apply one sign-off decision (APPROVE / REJECT / SEND_BACK). A wrong-role
   *  or bad-transition decide is a LOUD 403 / 400 (surfaced, never silent). */
  decideApproval: (id: number, decision: ApprovalAction, comment: string) =>
    request<ApprovalDecisionResponse>(
      '/approvals/records/' + id + '/decide/',
      { method: 'POST', body: { decision, comment } }),
};
