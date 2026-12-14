// Thin typed API client. Same-origin in dev via the Vite /api proxy, so the
// Django session cookie flows automatically (credentials: 'include'). Unsafe
// methods echo the CSRF cookie in X-CSRFToken (DRF SessionAuthentication).

import type {
  AppendConfigBody, AppendVersionBody, ApprovalAction, ApprovalDecisionResponse,
  ApprovalHistoryRow, ApprovalOverview, ApprovalRecord, AuditFilters, AuditPage,
  CalcConfig, CalcConfigHistory, CalcRunSummary, ConsolidateResponse,
  CyclesResponse,
  DashboardResponse, DocumentConfigPayload, GridCatalog, GridLoadDetail, GridLoadIndex,
  GridVersionDetail, ProposeTemplateBody, TemplateProposalDetail,
  TemplateSamplePeek, UploadLayoutIndex,
  IngestionBatch, ConfirmDistinctResponse, IngestionBatchDetail, IngestionUploadResult, RetireResult, InsurerAliasCreated, InsurerOption,
  InvoiceDetail, InvoiceIndex, LedgerIndex, LedgerRow, SignedInvoiceInfo,
  MeResponse, MisDocument, MisMapping, MisMappingWrite, NotificationFilters,
  PortalAdjustments, PortalSummary, PortalTicket, AdjustmentTicketQueue,
  NotificationPage, NotificationReadAllResponse, NotificationReadResponse,
  PartnerCorrection, PartnerCreateBody, PartnerDetail, PartnerLookalike,
  PartnerMergePlan, PartnerRow, PartnerSlabOption,
  PartnerType, PayoutDetail, TdsBasis,
  PayoutListResponse, ReconConfigPayload, ReconItem, ReconRunDetail,
  ReconRunList, ReconStanding, ReconUncoveredList, ReconUploadResponse,
  StatementTracker, StatementUploadDetail, StatementUploadList,
  UploadWithdrawOutlook, UploadWithdrawResult,
  ReportFilters,
  ReportIndex, ReportPayload,
  RevalidateResponse, Role,
  PayoutAdviceDocument, SearchResponse, SendLog, SourceTemplate, UsersResponse,
  VendorCommitResponse, VendorSyncBatch, VendorSyncBatchDetail, VendorSyncList,
  CancellationBody, RecoveryIndex, RecoveryRow, SettleDirectBody, WriteOffBody,
  HoldConfirmResult, PremiumCorrectionResult, PayoutUnlinkResult,
  RenewalHoldDetail,
  RenewalHoldsOverview,
  AdjustmentDetail, AdjustmentDraftBody, AdjustmentIndex,
} from './types';
import { filenameFromDisposition } from '../lib/download';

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
  method?: 'GET' | 'POST' | 'PATCH' | 'DELETE';
  body?: unknown;
}

export async function request<T>(path: string, opts: RequestOptions = {}): Promise<T> {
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
  return handleResponse<T>(resp);
}

// Multipart POST for a file upload (the recon MIS import - the first file-
// upload-from-UI). CRITICAL: do NOT set Content-Type - the browser must set
// multipart/form-data WITH its boundary. The CSRF token is still echoed (a
// non-GET write); same-origin via the Vite proxy so the session cookie flows.
async function requestMultipart<T>(path: string, form: FormData): Promise<T> {
  const headers: Record<string, string> = {};
  const token = readCookie('csrftoken');
  if (token) headers['X-CSRFToken'] = token;

  let resp: Response;
  try {
    resp = await fetch(BASE + path, {
      method: 'POST',
      credentials: 'include',
      headers,
      body: form,
    });
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Is the backend running?');
  }
  return handleResponse<T>(resp);
}

async function handleResponse<T>(resp: Response): Promise<T> {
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

// A GET that returns a binary blob (an .xlsx / .csv download). Same-origin so
// the session cookie flows; a non-ok response is a LOUD ApiError carrying the
// server's JSON `detail` (e.g. an over-cap 400 or a blocked-report 400), never a
// browser page-load of a JSON error. K-2: the file is a user-initiated download
// of synthetic/internal data - an internal artifact, not a seam-(b) send.
async function blobResponse(path: string): Promise<Response> {
  let resp: Response;
  try {
    resp = await fetch(BASE + path, { credentials: 'include' });
  } catch {
    throw new ApiError(0, 'Cannot reach the server. Is the backend running?');
  }
  if (!resp.ok) {
    const text = await resp.text();
    const data = text ? safeParse(text) : null;
    const detail =
      (data && typeof data === 'object' && 'detail' in data
        ? String((data as { detail: unknown }).detail)
        : null) ?? ('Export failed (HTTP ' + resp.status + ').');
    throw new ApiError(resp.status, detail);
  }
  return resp;
}

async function requestBlob(path: string): Promise<Blob> {
  return (await blobResponse(path)).blob();
}

/** LEDGER-UX-1: a download that keeps the filename the SERVER gave it (null
 *  when it named none) - the browser never composes a document's name. */
async function requestNamedBlob(
  path: string,
): Promise<{ blob: Blob; filename: string | null }> {
  const resp = await blobResponse(path);
  return {
    blob: await resp.blob(),
    filename: filenameFromDisposition(resp.headers.get('Content-Disposition')),
  };
}

// HIER-1: the two helpers a screen-local client needs (a multipart upload
// and a download that keeps the server's filename), exported under names
// that say what they do. The Team Split calls live beside their screen
// (screens/team-split/teamSplitClient.ts), the grid-api precedent.
export const uploadForm = requestMultipart;
export const downloadNamed = requestNamedBlob;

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

  // ---- calc config screen (U-6) --------------------------------------------

  /** The row-level versioned money rules (all versions + qualifiers + engine
   *  read-status) + the resolved snapshot + the read-only motor basis matrix.
   *  Read-only; every authenticated role may view (writes are Finance/Admin). */
  getConfigHistory: (cycle?: string) =>
    request<CalcConfigHistory>(
      '/config/history/' + (cycle ? '?cycle=' + encodeURIComponent(cycle) : '')),

  /** Append a new effective-dated config version (append-only; never edits in
   *  place). Finance/Admin only - the server re-enforces (a wrong role is a
   *  LOUD 403); GAP-S1f/GAP-S1e/first-of-month violations are a LOUD 400.
   *  Audited. Returns the refreshed history payload for the SAME cycle. */
  appendConfig: (body: AppendConfigBody, cycle?: string) =>
    request<CalcConfigHistory>(
      '/config/append/' + (cycle ? '?cycle=' + encodeURIComponent(cycle) : ''),
      { method: 'POST', body }),

  // ---- OPERABILITY-1 slice A: reconciliation thresholds + document details
  // (NOT engine inputs - a separate class from the money rules above).

  /** The reconciliation thresholds in force for the cycle (default or
   *  configured, stated as which) + every version. Read-only, every role. */
  getReconConfig: (cycle: string) =>
    request<ReconConfigPayload>('/recon/config/?cycle=' + encodeURIComponent(cycle)),

  /** Append a new effective-dated threshold version (append-only). Finance/
   *  Admin only - a wrong role is a LOUD 403, a bad value/month a LOUD 400
   *  with `detail`. Audited. Returns the refreshed payload for the SAME
   *  cycle (omitting ?cycle= would scope to the appended month and make a
   *  scheduled version look current). */
  appendReconConfig: (body: AppendVersionBody, cycle: string) =>
    request<ReconConfigPayload>(
      '/recon/config/append/?cycle=' + encodeURIComponent(cycle),
      { method: 'POST', body }),

  /** What the outbound documents PRINT (entity, GST state, SAC, terms) with
   *  on_record flags - an unset key is stated as unset, never blank. */
  getDocumentConfig: (cycle: string) =>
    request<DocumentConfigPayload>(
      '/documents/config/?cycle=' + encodeURIComponent(cycle)),

  /** Append a new document-config version (append-only; same gate shape). */
  appendDocumentConfig: (body: AppendVersionBody, cycle: string) =>
    request<DocumentConfigPayload>(
      '/documents/config/append/?cycle=' + encodeURIComponent(cycle),
      { method: 'POST', body }),

  // ---- OPERABILITY-1 slice B: the grid the engine prices from (READ-ONLY)

  /** Every dimensional grid version (the resolving one per product x slab
   *  flagged by the resolver's own rule), the month's band schemes +
   *  membership tables (counts only) and the motor basis matrix. */
  getGridCatalog: (cycle: string) =>
    request<GridCatalog>('/grids/catalog/?cycle=' + encodeURIComponent(cycle)),

  /** One version with its cells (live first, archived after). 404 -> ApiError. */
  getGridVersion: (id: number, cycle: string) =>
    request<GridVersionDetail>(
      '/grids/catalog/versions/' + id + '/?cycle=' + encodeURIComponent(cycle)),

  // ---- OPERABILITY-1 slice C: Grid Loads (the month load as a staged surface) ----
  /** The declared shapes, the caller's capability flags and every batch,
   *  newest first. */
  getGridLoads: () => request<GridLoadIndex>('/grids/loads/'),

  /** STAGE: upload + lint a month's book against a declared shape. Writes
   *  nothing to the grids; 201 with the batch (LINTED or REFUSED). A 400
   *  (unknown shape, oversize file) is a LOUD, verbatim ApiError. */
  stageGridLoad: (files: File[], shape: string, effectiveMonth: string, note: string) => {
    const form = new FormData();
    // The shape's files in its own order: file, file_2, file_3 ...
    files.forEach((f, i) => form.append(i === 0 ? 'file' : 'file_' + (i + 1), f));
    form.append('shape', shape);
    form.append('effective_month', effectiveMonth);
    form.append('note', note);
    return requestMultipart<GridLoadDetail>('/grids/loads/', form);
  },

  /** One batch with the lint report the reviewer saw + its versions. */
  getGridLoad: (id: number) => request<GridLoadDetail>('/grids/loads/' + id + '/'),

  /** Load a LINTED batch as DRAFT versions (nothing prices). -> detail. */
  draftGridLoad: (id: number) =>
    request<GridLoadDetail>('/grids/loads/' + id + '/draft/', { method: 'POST' }),

  /** ACTIVATE a DRAFTED batch (Finance/Admin) - the act that changes what
   *  the engine prices from. MOTOR needs include_motor, the second key. */
  activateGridLoad: (id: number, includeMotor: boolean) =>
    request<GridLoadDetail>('/grids/loads/' + id + '/activate/', {
      method: 'POST', body: { include_motor: includeMotor },
    }),

  /** Close a LINTED / DRAFTED batch; its own DRAFTs are archived. */
  abandonGridLoad: (id: number, reason: string) =>
    request<GridLoadDetail>('/grids/loads/' + id + '/abandon/', {
      method: 'POST', body: { reason },
    }),

  // ---- OPERABILITY-1 slice D: Upload layouts (propose -> diff -> apply) ----
  /** The canonical vocabulary, the stored layouts and every proposal. */
  getUploadLayouts: () =>
    request<UploadLayoutIndex>('/ingestion/templates/proposals/'),

  /** PROPOSE a layout change: the full desired map, optionally with the
   *  client's real .xlxs so every label is checked against its own header
   *  row. Writes NOTHING to the layout; 201 with the proposal + its diff.
   *  A 400 (unknown field, control character, oversize sample) is a LOUD,
   *  verbatim ApiError. */
  proposeTemplate: (body: ProposeTemplateBody, sample: File | null) => {
    const form = new FormData();
    if (body.template_id !== null) form.append('template_id', String(body.template_id));
    form.append('name', body.name);
    form.append('source', body.source);
    form.append('sheet_name', body.sheet_name);
    form.append('header_row_index', String(body.header_row_index));
    form.append('date_format', body.date_format);
    form.append('column_map', JSON.stringify(body.column_map));
    form.append('note', body.note);
    if (sample) form.append('file', sample);
    return requestMultipart<TemplateProposalDetail>(
      '/ingestion/templates/proposals/', form);
  },

  /** READ a sample: the file's own sheets, the header row and what each
   *  column holds. The propose form's picker is built from this, so an
   *  operator picks a real column. Writes nothing, stores nothing. */
  readTemplateSample: (file: File, sheetName: string, headerRowIndex: number) => {
    const form = new FormData();
    form.append('file', file);
    form.append('sheet_name', sheetName);
    form.append('header_row_index', String(headerRowIndex));
    return requestMultipart<TemplateSamplePeek>(
      '/ingestion/templates/sample/', form);
  },

  /** One proposal with the diff and findings the reviewer saw. */
  getTemplateProposal: (id: number) =>
    request<TemplateProposalDetail>('/ingestion/templates/proposals/' + id + '/'),

  /** APPLY a reviewed proposal to the layout (Finance/Admin) - the act that
   *  changes what every future upload of that layout means. */
  applyTemplateProposal: (id: number) =>
    request<TemplateProposalDetail>(
      '/ingestion/templates/proposals/' + id + '/apply/', { method: 'POST' }),

  /** Close a proposal unapplied; the reason is recorded. */
  discardTemplateProposal: (id: number, reason: string) =>
    request<TemplateProposalDetail>(
      '/ingestion/templates/proposals/' + id + '/discard/', {
        method: 'POST', body: { reason },
      }),

  /** The cycle's Master Payout rows + live per-status counts. `status` filters
   *  the rows (counts stay over the full scope). */
  getPayouts: (cycle: string, status?: string) =>
    request<PayoutListResponse>(
      '/payouts/?cycle=' + encodeURIComponent(cycle)
      + (status && status !== 'all' ? '&status=' + status : '')),

  /** One record's full derivation / reconciliation / audit payload (drawer). */
  getPayout: (id: number) => request<PayoutDetail>('/payouts/' + id + '/'),

  /** Run the commission calculation for a cycle (Finance/Admin; the server
   *  re-enforces). Returns what the run did - records that are approved,
   *  in-chain, batched or verified-reconciled are never touched. */
  runCalc: (cycle: string, note = '') =>
    request<CalcRunSummary>(
      '/payouts/run/?cycle=' + encodeURIComponent(cycle),
      { method: 'POST', body: { note } }),

  /** OPEN-ON-MONTH-1: the cycles that hold a book; the shell opens on
   *  `latest`. */
  getCycles: () => request<CyclesResponse>('/cycles/'),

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

  /** s71: send ONE calculated record into the approval chain at its first
   *  stage (approvals.enqueue). The server refuses a HOLD / terminal /
   *  already-queued record (400) and a role that may not act at the first
   *  step (403) - surfaced per record, never swallowed. Without this the
   *  built approval chain had no way to receive anything at all. */
  submitApproval: (id: number) =>
    request<ApprovalDecisionResponse>(
      '/approvals/records/' + id + '/submit/', { method: 'POST' }),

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

  /** U-4(i): the audited maker-checker money override (decision=EDIT over
   *  the server's EDITABLE_FIELDS whitelist). BEFORE/AFTER is captured
   *  server-side (Approval row + AuditLog); the step does NOT advance. */
  editApproval: (id: number, comment: string,
                 edits: Record<string, string>) =>
    request<ApprovalDecisionResponse>(
      '/approvals/records/' + id + '/decide/',
      { method: 'POST', body: { decision: 'EDIT', comment, edits } }),

  // ---- reconciliation (M4) -----------------------------------------------

  /** The active cycle's reconciliation runs, newest first (the screen takes
   *  the latest; a cycle can have several runs - each import is a NEW run). */
  getReconRuns: (cycle: string) =>
    request<ReconRunList>('/recon/runs/?cycle=' + encodeURIComponent(cycle)),

  /** One run's staged MIS rows + per-record reconciliation items (the table). */
  getReconRun: (id: number) =>
    request<ReconRunDetail>('/recon/runs/' + id + '/'),

  /** The cross-cycle OPEN payout-hold / carry-forward queue, oldest first-held
   *  first (work-to-do, NOT cycle-scoped). */
  getHoldQueue: () => request<ReconItem[]>('/recon/holds/'),

  /** RECON-VIEW-1: the cycle's standing verdicts - every record's latest
   *  reconciliation item across all runs, with the counts over them. */
  getReconStanding: (cycle: string) =>
    request<ReconStanding>('/recon/standing/?cycle='
      + encodeURIComponent(cycle)),

  /** RECON-NOSTMT-1: the cycle's records no reconciliation run evaluated,
   *  grouped by insurer, plus the server-sent gate to record a no-statement. */
  /** STMT-ROWS-VIEW-1: the month's statement uploads; one upload's rows. */
  getStatementUploads: (month: string) =>
    request<StatementUploadList>('/recon/uploads/?month='
      + encodeURIComponent(month)),
  getStatementUpload: (id: number) =>
    request<StatementUploadDetail>(`/recon/uploads/${id}/`),

  /** STMT-WITHDRAW-1: what withdrawing an upload would do; the act. */
  getUploadWithdraw: (id: number) =>
    request<UploadWithdrawOutlook>(`/recon/runs/${id}/withdraw/`),
  withdrawUpload: (id: number, reason: string) =>
    request<UploadWithdrawResult>(`/recon/runs/${id}/withdraw/`,
      { method: 'POST', body: { reason } }),

  /** STMT-TRACKER-1: per insurer, per month, Uploaded / Pending. */
  getStatementTracker: (month: string) =>
    request<StatementTracker>('/recon/statement-tracker/?month='
      + encodeURIComponent(month)),

  getReconUncovered: (cycle: string) =>
    request<ReconUncoveredList>('/recon/no-statement/?cycle='
      + encodeURIComponent(cycle)),

  /** Record that an insurer sent no statement: its waiting records go on hold
   *  as 'no statement received' for Finance to release. Pays nothing. */
  recordNoStatement: (cycle: string, insurerId: number, note: string) =>
    request<ReconUploadResponse>('/recon/no-statement/',
      { method: 'POST', body: { cycle_month: cycle, insurer_id: insurerId, note } }),

  /** Release one OPEN held item for payout. Finance / Admin only - the server
   *  re-enforces (a wrong role is a LOUD 403); records who + when. */
  releaseHold: (id: number, note: string) =>
    request<ReconItem>('/recon/items/' + id + '/release/',
      { method: 'POST', body: { note } }),

  /** The per-insurer MIS column mappings (the import panel's layout picker;
   *  DR-1 seeds + the U-4 editor). Active + archived so the editor can un-
   *  archive; the picker filters to active. */
  getReconMappings: () => request<MisMapping[]>('/recon/mappings/'),

  /** DR-1b: create one MIS column mapping. Operations/Finance/Admin only -
   *  the server re-enforces (recon.MAPPING_EDIT_ROLES; a wrong role is a
   *  LOUD 403) and audits via recon.save_mapping. */
  createMisMapping: (body: MisMappingWrite) =>
    request<MisMapping>('/recon/mappings/', { method: 'POST', body }),

  /** DR-1b: patch one MIS column mapping (same gate + audit). The server
   *  only touches the keys present: the form save sends the form fields
   *  (never is_active); Archive / Un-archive sends is_active ALONE. */
  updateMisMapping: (id: number, body: MisMappingWrite) =>
    request<MisMapping>('/recon/mappings/' + id + '/',
      { method: 'PATCH', body }),

  /** DR-1b: the active insurer master - the mapping editor's pinned-insurer
   *  picker + the Closure map-to-existing picker. A PICKER never
   *  auto-creates (an unknown insurer is HELD); the write routes below are
   *  explicit, role-gated human acts. */
  getInsurers: () => request<InsurerOption[]>('/insurers/'),

  /** Master onboarding: create a canonical insurer (an explicit, audited
   *  human act - never a picker auto-create). Operations/Finance/Admin only
   *  (the server re-enforces with a LOUD 403); a name colliding with a
   *  canonical insurer or an alias is a LOUD 400. Fail-safe by
   *  construction: a new insurer has no grid rows, so its policies HOLD at
   *  rate resolution - creating one can never mint a rate. */
  createInsurer: (canonicalName: string) =>
    request<InsurerOption>('/insurers/',
      { method: 'POST', body: { canonical_name: canonicalName } }),

  /** Master onboarding: map a raw inbound spelling to an EXISTING insurer
   *  (the partner addAlias twin). Operations/Finance/Admin only; a
   *  collision (the spelling already resolves somewhere) is a LOUD 400,
   *  never a silent no-op. Audited. */
  addInsurerAlias: (insurerId: number, rawName: string) =>
    request<InsurerAliasCreated>('/insurers/' + insurerId + '/aliases/',
      { method: 'POST', body: { raw_name: rawName } }),

  /** Import an insurer MIS (multipart) + reconcile the cycle's payables ->
   *  the run header + a reconcile report. A parse / validation failure is a
   *  LOUD, specific ApiError (the backend returns exactly why). `mapping` is an
   *  optional per-insurer MisColumnMapping NAME (DR-1); omit for the generic
   *  header-alias reader. */
  uploadRecon: (cycle: string, files: File | File[],
                opts?: { sheetName?: string; headerRow?: number;
                         mapping?: string }) => {
    const form = new FormData();
    // RECON-MULTI-1: several files of one insurer go up as ONE run.
    for (const f of Array.isArray(files) ? files : [files]) {
      form.append('file', f);
    }
    form.append('cycle_month', cycle);
    if (opts?.sheetName) form.append('sheet_name', opts.sheetName);
    if (opts?.headerRow !== undefined) {
      form.append('header_row_index', String(opts.headerRow));
    }
    if (opts?.mapping) form.append('mapping', opts.mapping);
    return requestMultipart<ReconUploadResponse>('/recon/upload/', form);
  },

  // ---- audit log (M10) ---------------------------------------------------

  // ---- Business Closure / ingestion (M1, U-3) ------------------------------

  /** The ACTIVE source templates (the upload panel's layout picker). */
  getIngestionTemplates: () =>
    request<SourceTemplate[]>('/ingestion/templates/'),

  /** The cycle's ingestion batches, newest first. */
  getIngestionBatches: (cycle: string) =>
    request<IngestionBatch[]>(
      '/ingestion/batches/?cycle=' + encodeURIComponent(cycle)),

  /** One batch + its staged rows (the validation panel + table). */
  getIngestionBatch: (id: number) =>
    request<IngestionBatchDetail>('/ingestion/batches/' + id + '/'),

  /** Upload a Business-Closure workbook (multipart) -> a staged, validated
   *  batch. A parse failure is a LOUD, specific ApiError. */
  uploadIngestion: (cycle: string, templateName: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    form.append('template', templateName);
    form.append('cycle_month', cycle);
    return requestMultipart<IngestionUploadResult>(
      '/ingestion/upload/', form);
  },

  /** Finance's word that a row held as "listed again" is a DIFFERENT
   *  policy from the one already in Concord (RELIST-CONFIRM-1). Finance /
   *  Admin (LOUD 403); a reason is required; the response is the refreshed
   *  batch detail plus the re-check summary. */
  confirmDistinct: (rowId: number, reason: string) =>
    request<ConfirmDistinctResponse>(
      '/ingestion/rows/' + rowId + '/confirm-distinct/',
      { method: 'POST', body: { reason } }),

  /** Withdraw an upload: the batch, its staged rows and the policies it
   *  created (UPLOAD-WITHDRAW-1). Finance/Admin (LOUD 403); refused with a
   *  409 once work has been done on its policies; a reason is required. */
  retireBatch: (id: number, reason: string) =>
    request<RetireResult>(
      '/ingestion/batches/' + id + '/retire/',
      { method: 'POST', body: { reason } }),

  /** Promote the batch's VALID rows to policies (the consolidate action). */
  consolidateBatch: (id: number) =>
    request<ConsolidateResponse>(
      '/ingestion/batches/' + id + '/consolidate/', { method: 'POST' }),

  /** Re-run name resolution + de-dup over the batch's STAGED rows (the
   *  resolve-and-recheck loop's second half) - an EXPLICIT human act,
   *  never automatic. Operations/Finance/Admin (LOUD 403); a CONSOLIDATED
   *  batch is a LOUD 400. The response IS the refreshed batch detail
   *  (swap it in; no refetch) plus the `revalidated` outcome summary.
   *  ERROR rows stay ERROR - a name fix cannot repair broken source data. */
  revalidateBatch: (id: number) =>
    request<RevalidateResponse>(
      '/ingestion/batches/' + id + '/revalidate/', { method: 'POST' }),

  // ---- global search (U-1) -------------------------------------------------

  /** Top-bar lookup over policy-no / partner / insurer (+ aliases). Read-only;
   *  capped per type with a loud `truncated` flag. */
  search: (q: string) =>
    request<SearchResponse>('/search/?q=' + encodeURIComponent(q)),

  // ---- partners (U-5) ------------------------------------------------------

  /** The partner directory (alphabetical). `q` matches name / partner_code /
   *  alias raw spelling. Read-only; nothing rates or pays. */
  getPartners: (q?: string) =>
    request<PartnerRow[]>('/partners/'
      + (q && q.trim() ? '?q=' + encodeURIComponent(q.trim()) : '')),

  /** One partner's full record: master fields + aliases + effective-dated slab
   *  assignments + the slab resolution (source + reason). */
  getPartner: (id: number) => request<PartnerDetail>('/partners/' + id + '/'),

  /** The assignable slabs (active only) for the slab-assign control. */
  getPartnerSlabs: () => request<PartnerSlabOption[]>('/partners/slabs/'),

  /** PARTNER-PAYABLE-SCREEN: stop or restart a partner's payout (Finance /
   *  Admin; audited both ways). Stopping needs the reason; the reply's
   *  payability.warning names money that already exists. */
  setPartnerPayable: (partnerId: number, body: { is_payable: boolean; reason?: string }) =>
    request<PartnerDetail & { payability?: { changed: boolean; warning: string | null } }>(
      '/partners/' + partnerId + '/payable/', { method: 'POST', body }),

  /** PARTNER-PAY-EDIT: correct the partner's payout fields (partner type,
   *  GST registration, TDS basis). Ops / Finance / Admin; the server audits
   *  every real change and returns a recompute warning when records were
   *  already computed under the old value. Only changed fields are sent. */
  updatePartnerPayoutDetails: (partnerId: number, body: {
    partner_type?: PartnerType; gst_registered?: boolean; tds_basis?: TdsBasis;
  }) =>
    request<PartnerDetail & { correction?: PartnerCorrection }>(
      '/partners/' + partnerId + '/', { method: 'PATCH', body }),

  /** PARTNER-DOC-FMT-1: correct what the documents print for a partner
   *  (GST state code, GSTIN, PAN, registered address). Ops / Finance / Admin; every real
   *  change is audited before -> after by the server. */
  updatePartnerDocumentDetails: (partnerId: number, body: {
    state_code?: string; gstin?: string; pan?: string; registered_address?: string;
  }) =>
    request<PartnerDetail>('/partners/' + partnerId + '/',
      { method: 'PATCH', body }),

  /** Master onboarding: create a partner. THE REFUSAL IS THE POINT: the
   *  three money fields (partner_type / gst_registered / tds_basis) are
   *  mandatory server-side with no default and no inference - a missing
   *  field is a LOUD 400 naming it (rendered verbatim) and nothing is
   *  written. Operations/Finance/Admin only; audited. */
  createPartner: (body: PartnerCreateBody) =>
    request<PartnerDetail>('/partners/', { method: 'POST', body }),

  /** U-5(iii): add an alias spelling (Ops/Finance/Admin; a GAP-S2f collision
   *  is a LOUD 400). Returns the updated partner (the drawer refreshes). */
  addAlias: (partnerId: number, rawName: string) =>
    request<PartnerDetail>('/partners/' + partnerId + '/aliases/',
      { method: 'POST', body: { raw_name: rawName } }),

  /** U-5(iii): remove an alias (Ops/Finance/Admin; audited). */
  removeAlias: (partnerId: number, aliasId: number) =>
    request<PartnerDetail>(
      '/partners/' + partnerId + '/aliases/' + aliasId + '/',
      { method: 'DELETE' }),

  /** PARTNER-FIX-1: correct a partner's name and/or code (Ops / Finance /
   *  Admin; audited). A rename keeps the old spelling as an alias; a code is
   *  the code alone - brackets or spaces are a LOUD 400; '' clears it. */
  setPartnerIdentity: (partnerId: number, body: {
    name?: string; partner_code?: string; note?: string;
  }) =>
    request<PartnerDetail>('/partners/' + partnerId + '/identity/',
      { method: 'POST', body }),

  /** PARTNER-FIX-1: what merging this partner into `into` would do (a read). */
  getPartnerMergePlan: (partnerId: number, into: number) =>
    request<PartnerMergePlan>('/partners/' + partnerId + '/merge/?into=' + into),

  /** PARTNER-FIX-1: merge this partner into `into` - its rows, policies and
   *  aliases move, its name becomes an alias, it is deleted. Refused in full
   *  once money has been done on it. Returns the KEPT partner. */
  mergePartner: (partnerId: number, body: { into: number; note?: string }) =>
    request<PartnerDetail & { merge?: { merged_name: string } }>(
      '/partners/' + partnerId + '/merge/', { method: 'POST', body }),

  /** PARTNER-FIX-1: the existing partner a new name looks like, if any. */
  findPartnerLookalike: (name: string) =>
    request<PartnerLookalike>('/partners/lookalike/?name='
      + encodeURIComponent(name)),

  /** U-5(iii): assign a slab (Finance/Admin; audited). effective_month must be
   *  the first of the month; a retired slab / bad date is a LOUD 400. */
  assignSlab: (partnerId: number,
               body: { slab_code: string; effective_month: string; note?: string }) =>
    request<PartnerDetail>('/partners/' + partnerId + '/slab/',
      { method: 'POST', body }),

  // ---- users & roles (U-7) -------------------------------------------------

  /** The Admin-only user directory + the read-only permissions matrix. The
   *  server re-enforces (a wrong role is a LOUD 403). */
  getUsers: () => request<UsersResponse>('/users/'),

  /** Activate / deactivate a user (Admin only; audited). A guard violation
   *  (self-deactivate, last active admin) is a LOUD 400. Returns the refreshed
   *  directory + matrix. */
  setUserActive: (id: number, isActive: boolean) =>
    request<UsersResponse>('/users/' + id + '/active/',
      { method: 'POST', body: { is_active: isActive } }),

  /** Reassign a user's role (Admin only; audited). An unknown role or a guard
   *  violation (self role-change, last active admin) is a LOUD 400. Returns the
   *  refreshed directory + matrix. */
  setUserRole: (id: number, role: Role) =>
    request<UsersResponse>('/users/' + id + '/role/',
      { method: 'POST', body: { role } }),

  // ---- notifications (U-8) -------------------------------------------------

  /** One page of the newest-first notification feed + facets (filter options +
   *  unread / staged totals). Any authenticated user; STAGED-only (seam b: no
   *  dispatch path). The feed is unbounded, so it is always paged. */
  getNotifications: (filters: NotificationFilters, page: number) => {
    const q = new URLSearchParams();
    if (filters.kind) q.set('kind', filters.kind);
    if (filters.severity) q.set('severity', filters.severity);
    if (filters.status) q.set('status', filters.status);
    if (filters.read) q.set('read', filters.read);
    if (filters.since) q.set('since', filters.since);
    if (filters.until) q.set('until', filters.until);
    q.set('page', String(page));
    return request<NotificationPage>('/notifications/?' + q.toString());
  },

  /** Mark one notification read / unread (the feed acknowledgement). Returns
   *  the updated row + the refreshed unread / staged totals. */
  markNotificationRead: (id: number, read: boolean) =>
    request<NotificationReadResponse>('/notifications/' + id + '/read/',
      { method: 'POST', body: { read } }),

  /** Mark every unread notification read. Returns the number changed + the
   *  refreshed facets (the unread badge updates in one round-trip). */
  markAllNotificationsRead: () =>
    request<NotificationReadAllResponse>('/notifications/read-all/',
      { method: 'POST' }),

  // ---- reports & MIS (U-9) -------------------------------------------------

  /** The six-report picker metadata + the cycle's filter-dropdown facets. */
  getReportIndex: (cycle: string) =>
    request<ReportIndex>('/reports/?cycle=' + encodeURIComponent(cycle)),

  /** One report's self-describing payload (columns + rows + Python-summed
   *  totals + any aging + note, or the BLOCKED state for Recovery) under the
   *  optional partner / insurer / product filters. */
  getReport: (key: string, cycle: string, filters: ReportFilters) =>
    request<ReportPayload>('/reports/' + encodeURIComponent(key) + '/?'
      + reportQuery(cycle, filters).toString()),

  /** A report as an .xlsx blob (the caller triggers the download). A BLOCKED
   *  report is a LOUD 400 (surfaced, never an empty fabricated file). K-2: an
   *  internal artifact, not a seam-(b) send. */
  exportReport: (key: string, cycle: string, filters: ReportFilters) =>
    requestBlob('/reports/' + encodeURIComponent(key) + '/export/?'
      + reportQuery(cycle, filters).toString()),

  /** The cycle's Master Payout sheet as the A1b 36-column .xlsx contract; a
   *  held / motor money column exports the HOLD marker, never a number. */
  exportMasterPayout: (cycle: string) =>
    requestBlob('/reports/master-payout/export/?cycle='
      + encodeURIComponent(cycle)),

  // ---- recoveries (REC-1 / GAP-S5a) ---------------------------------------

  /** The cycle's recoveries (the cycle they are live in - D-46 next month,
   *  plus OPEN ones carried in), totals, the choice vocabularies and this
   *  user's can_record / can_settle. */
  getRecoveries: (cycle: string, filters: ReportFilters = {}) =>
    request<RecoveryIndex>('/recoveries/?' + reportQuery(cycle, filters).toString()),

  /** Record that a policy was cancelled (the closure write tier). Holds an
   *  unpaid record; opens a recovery of the PAID figures otherwise. 201 the
   *  recovery row; 400 the server's reason, verbatim. */
  recordCancellation: (body: CancellationBody) =>
    request<RecoveryRow>('/recoveries/cancellations/', { method: 'POST', body }),

  /** HOLD-CONFIRM-1: Finance records the fact behind a hold (a nil on a
   *  zero premium; the OD amount as the base). 200 the message to show;
   *  400 the server's reason, verbatim. Prices nothing - the next
   *  calculation run does. */
  /** PREM-FIX-SCREEN: correct the policy's net premium / OD amount behind a
   *  record (Finance/Admin; audited). 400 carries the server's reason
   *  verbatim. The record goes on hold until the next calculation run. */
  /** PAYOUT-UNLINK-SCREEN: take a record out of the generated payout it
   *  is in (Finance/Admin; audited). 400 carries the server's reason
   *  verbatim. The payout must then be generated again before staging. */
  unlinkFromPayout: (recordId: number, reason: string) =>
    request<PayoutUnlinkResult>(
      '/payouts/' + recordId + '/unlink/', { method: 'POST', body: { reason } }),

  correctPremium: (recordId: number,
    body: { net_premium?: string; od_amount?: string; reason: string }) =>
    request<PremiumCorrectionResult>(
      '/payouts/' + recordId + '/correct-premium/', { method: 'POST', body }),

  confirmHold: (recordId: number,
    body: { kind: string; reason: string; term?: number }) =>
    request<HoldConfirmResult>('/payouts/' + recordId + '/confirm-hold/',
      { method: 'POST', body }),

  /** REL-1: the Renewal holds page as of a month ('YYYY-MM'). */
  getRenewalHolds: (month: string) =>
    request<RenewalHoldsOverview>('/payouts/renewal-holds/?'
      + new URLSearchParams({ month: month.slice(0, 7) }).toString()),

  /** REL-1: one partner's test, held records and what a release pays. */
  getRenewalHold: (partnerId: number, month: string) =>
    request<RenewalHoldDetail>('/payouts/renewal-holds/' + partnerId + '/?'
      + new URLSearchParams({ month: month.slice(0, 7) }).toString()),

  /** REL-1: release ONE partner's held half (Finance / Admin). The server
   *  re-tests the 30% and re-reads the held rows before it writes; `expect`
   *  is the token of the drawer the person confirmed from. */
  releaseRenewalHold: (body: {
    partner_id: number; month: string; note: string; expect: string;
  }) =>
    request<RenewalHoldDetail>('/payouts/renewal-holds/release/',
      { method: 'POST', body }),

  /** D-35: Finance records that the partner paid it back OUTSIDE a payout. */
  settleRecoveryDirect: (id: number, body: SettleDirectBody) =>
    request<RecoveryRow>('/recoveries/' + id + '/settle-direct/',
      { method: 'POST', body }),

  /** Finance decides not to recover it; the note is the whole record. */
  writeOffRecovery: (id: number, body: WriteOffBody) =>
    request<RecoveryRow>('/recoveries/' + id + '/write-off/',
      { method: 'POST', body }),

  // ---- partner MIS & invoices (U-10) --------------------------------------

  /** The /invoices index: KPI row + one row per partner on the cycle's sheet
   *  (generated / staged / not-generated / on-hold) + list-filter counts.
   *  `can_generate` mirrors the server gate (Finance/Admin). */
  getInvoices: (cycle: string) =>
    request<InvoiceIndex>('/invoices/?cycle=' + encodeURIComponent(cycle)),

  /** One partner's batch detail (the drawer): summary + net + documents +
   *  held-excluded + delivery + the role-aware action availability. */
  getInvoiceDetail: (partnerId: number, cycle: string) =>
    request<InvoiceDetail>('/invoices/partner/' + partnerId + '/?cycle='
      + encodeURIComponent(cycle)),

  /** The Partner Payout MIS document payload (preview). A partner with no
   *  payable policy has no document - a LOUD 400. */
  getMisDocument: (partnerId: number, cycle: string) =>
    request<MisDocument>('/invoices/partner/' + partnerId + '/mis/?cycle='
      + encodeURIComponent(cycle)),

  /** The Partner Payout Advice document payload (preview); its net reconciles to
   *  the MIS net. A non-registered partner shows no GST lines. */
  getTaxInvoice: (partnerId: number, cycle: string) =>
    request<PayoutAdviceDocument>('/invoices/partner/' + partnerId
      + '/invoice/?cycle=' + encodeURIComponent(cycle)),

  /** A document (mis | invoice) as an .xlsx blob (K-2 internal artifact). No
   *  payable policy is a LOUD 400, never an empty fabricated file. */
  exportInvoiceDocument: (partnerId: number, doc: 'mis' | 'invoice',
                          cycle: string) =>
    requestNamedBlob('/invoices/partner/' + partnerId + '/' + doc
      + '/export/?cycle=' + encodeURIComponent(cycle)),

  /** Generate (or re-generate) a partner's payout batch + invoice. Finance /
   *  Admin only - the server re-enforces (a wrong role is a LOUD 403); an
   *  on-hold partner (no payable policy) is a LOUD 400 (NO SILENT WRONG PAYOUT).
   *  Audited. Returns the refreshed detail. */
  generateBatch: (partnerId: number, cycle: string) =>
    request<InvoiceDetail>('/invoices/partner/' + partnerId + '/generate/?cycle='
      + encodeURIComponent(cycle), { method: 'POST' }),

  /** Stage a generated batch for send - STAGED only, NOTHING is dispatched
   *  (seam b). Finance / Admin only; audited. Returns the refreshed detail. */
  stageBatch: (partnerId: number, cycle: string) =>
    request<InvoiceDetail>('/invoices/partner/' + partnerId + '/stage/?cycle='
      + encodeURIComponent(cycle), { method: 'POST' }),

  /** Withdraw a STAGED batch back to generated so it can be corrected and
   *  re-footed - the way out of staging, which is otherwise terminal. A status
   *  act: no total moves. Finance / Admin only; audited; a LOUD 400 once a
   *  payment / TDS / GST deposit is recorded against it. */
  withdrawBatch: (partnerId: number, cycle: string) =>
    request<InvoiceDetail>('/invoices/partner/' + partnerId + '/withdraw/?cycle='
      + encodeURIComponent(cycle), { method: 'POST' }),

  /** SIGNED-INVOICE-1: attach the partner-SIGNED invoice PDF to the cycle's
   *  generated batch (Ops/Finance/Admin; a re-upload supersedes; audited).
   *  A non-PDF, an oversize file or an ungenerated batch is a LOUD 400. */
  uploadSignedInvoice: (partnerId: number, cycle: string, file: File) => {
    const form = new FormData();
    form.append('file', file);
    return requestMultipart<SignedInvoiceInfo>(
      '/invoices/partner/' + partnerId + '/signed/?cycle='
      + encodeURIComponent(cycle), form);
  },

  /** The stored signed copy as a PDF blob (404 until one is uploaded). */
  downloadSignedInvoice: (partnerId: number, cycle: string) =>
    requestNamedBlob('/invoices/partner/' + partnerId + '/signed/?cycle='
      + encodeURIComponent(cycle)),

  /** The staged batches for the cycle (the send log). Every row is STAGED and
   *  NOTHING is dispatched (seam b). */
  getInvoiceSendLog: (cycle: string) =>
    request<SendLog>('/invoices/send-log/?cycle=' + encodeURIComponent(cycle)),

  // ---- PARTNER-PORTAL-1: the partner portal + the ops request queue -------

  /** The linked partner's own overview (server keys on the login). */
  getPortalSummary: () => request<PortalSummary>('/portal/summary/'),

  /** A FROZEN statement document as a blob (404 until prepared). */
  downloadPortalDocument: (cycle: string, doc: 'mis' | 'invoice' | 'signed') =>
    requestNamedBlob('/portal/document/?cycle=' + encodeURIComponent(cycle)
      + '&doc=' + doc),

  /** The partner's released adjustment lines + their own requests. */
  getPortalAdjustments: () =>
    request<PortalAdjustments>('/portal/adjustments/'),

  /** Raise an adjustment REQUEST (words only - ops answers it). */
  raisePortalTicket: (body: { subject: string; body: string;
    linked_policy_no?: string }) =>
    request<PortalTicket>('/portal/tickets/', { method: 'POST', body }),

  /** Ops: the partner-request queue (open first) + the caller's answer
   *  capability. */
  getAdjustmentTickets: () =>
    request<AdjustmentTicketQueue>('/adjustments/tickets/'),

  /** Ops: answer a request - the note is mandatory (the partner reads it
   *  verbatim). */
  resolveAdjustmentTicket: (id: number, action: 'resolve' | 'decline',
                            note: string) =>
    request<PortalTicket>('/adjustments/tickets/' + id + '/resolve/',
      { method: 'POST', body: { action, note } }),

  /** Admin: link a PARTNER-role login to its Partner (null unlinks). */
  setUserPartner: (id: number, partnerId: number | null) =>
    request<UsersResponse>('/users/' + id + '/partner/',
      { method: 'POST', body: { partner_id: partnerId } }),

  // ---- vendor / partner sync (DR-3) ---------------------------------------

  /** DR-3b: every staged vendor batch, newest first, + the commit-gate
   *  mirror (`can_commit`, Finance/Admin - the commit view re-enforces). */
  getVendorBatches: () => request<VendorSyncList>('/vendors/sync/'),

  /** DR-3b: stage a vendor payload FILE (multipart field `file`, JSON). The
   *  Partner master is untouched - staging + classification only, any role.
   *  An unreadable payload is a LOUD 400 whose ApiError carries the server's
   *  reason (the FAILED batch is persisted and appears in the list). The 201
   *  carries NO rows - follow up with getVendorBatch for the classification. */
  importVendorPayload: (file: File) => {
    const form = new FormData();
    form.append('file', file);
    return requestMultipart<VendorSyncBatch>('/vendors/sync/import/', form);
  },

  /** DR-3b: one batch + every classified row (payload order). */
  getVendorBatch: (id: number) =>
    request<VendorSyncBatchDetail>('/vendors/sync/' + id + '/'),

  /** DR-3b: commit a STAGED batch to the Partner master - Finance/Admin only
   *  (the server re-enforces with a LOUD 403), audited, ADDITIVE-ONLY: NEW
   *  rows create, MATCHED proposals fill an empty code / add an alias;
   *  CONFLICT + ERROR rows are skipped LOUDLY (summary.skipped states why).
   *  A re-commit is a LOUD 400. Returns the authoritative summary + the
   *  re-serialized batch. */
  commitVendorBatch: (id: number) =>
    request<VendorCommitResponse>('/vendors/sync/' + id + '/commit/',
      { method: 'POST' }),

  // ---- E5 payment ledger ---------------------------------------------------

  /** E5: the cycle's settlement ledger - KPI row + one row per payout batch +
   *  the whole-cycle segment counts + the `can_edit` role mirror. Open to
   *  every authenticated role (reading closes no loop). */
  getLedger: (cycle: string) =>
    request<LedgerIndex>('/ledger/?cycle=' + encodeURIComponent(cycle)),

  /** E5: RECORD a payment that was made OUTSIDE the platform. The platform
   *  makes NO payment and NEVER generates a reference - `payment_reference`
   *  is the UTR/NEFT a human typed (seam (b) uncrossed). Finance/Admin only
   *  (LOUD 403); audited. A domain violation (PAID that is not the full net,
   *  an amount over the net, a DRAFT batch) is a LOUD 400 whose ApiError
   *  carries the server's reason VERBATIM. Returns the refreshed row. */
  recordLedgerPayment: (batchId: number, body: {
    status: 'PAID' | 'PARTIAL';
    amount_paid: string;
    payment_reference: string;
    paid_on?: string;
    notes?: string;
  }) => request<LedgerRow>('/ledger/batch/' + batchId + '/payment/',
    { method: 'POST', body }),

  /** LEDGER-RESET-1: put a WRONG payment record back to pending, with the
   *  reason (audited; the TDS and GST facts are untouched). Finance/Admin.
   *  400 carries the server's reason verbatim. Returns the refreshed row. */
  resetLedgerPayment: (batchId: number, body: { reason: string }) =>
    request<LedgerRow>('/ledger/batch/' + batchId + '/payment/reset/',
      { method: 'POST', body }),

  /** E5: record that the TDS deducted on a batch was deposited to the
   *  government. The challan reference is REQUIRED - the deposit is recorded
   *  with its evidence, never a bare flag. Finance/Admin; audited. */
  recordLedgerTds: (batchId: number, body: {
    challan_ref: string; deposited_on?: string;
  }) => request<LedgerRow>('/ledger/batch/' + batchId + '/tds/',
    { method: 'POST', body }),

  // ---- ADJ-1 partner adjustments -------------------------------------------

  /** ADJ-1: the cycle's adjustments - the four-status summary strip + every
   *  entry of the cycle (archived included) + this user's raise / archive
   *  flags + whether release is open. Every role may read. The screen views
   *  the rows client-side, so a filter is never a recount of the strip. */
  getAdjustments: (cycle: string, filters: {
    status?: string; partner?: number | null; q?: string; mine?: boolean;
  } = {}) => {
    const q = new URLSearchParams({ cycle });
    if (filters.status) q.set('status', filters.status);
    if (filters.partner) q.set('partner', String(filters.partner));
    if (filters.q && filters.q.trim()) q.set('q', filters.q.trim());
    if (filters.mine) q.set('mine', '1');
    return request<AdjustmentIndex>('/adjustments/?' + q.toString());
  },

  /** ADJ-1: raise a DRAFT. Ops / Finance / Admin (LOUD 403). The server
   *  derives GST / TDS / net from the gross at save and refuses - a LOUD 400
   *  in its own words - a non-payable partner, a bad amount, a short reason,
   *  or a cycle with no config. Returns the DETAIL (timeline + actions). */
  createAdjustment: (body: AdjustmentDraftBody) =>
    request<AdjustmentDetail>('/adjustments/', { method: 'POST', body }),

  /** ADJ-1: one entry with its timeline and this user's actions. 404 when
   *  there is no such entry. */
  getAdjustment: (id: number) =>
    request<AdjustmentDetail>('/adjustments/' + id + '/'),

  /** ADJ-1: edit a DRAFT (the raiser, or Finance / Admin). Only the fields
   *  sent change; the figures re-derive from the new gross. */
  updateAdjustment: (id: number, body: Partial<AdjustmentDraftBody>) =>
    request<AdjustmentDetail>('/adjustments/' + id + '/', { method: 'PATCH', body }),

  /** ADJ-1: submit a DRAFT to the chain - the RAISER only (submitting is
   *  their Operations-check signature; anyone else is a LOUD 403). The
   *  optional note goes on that first signature. */
  submitAdjustment: (id: number, body: { note?: string } = {}) =>
    request<AdjustmentDetail>('/adjustments/' + id + '/submit/',
      { method: 'POST', body }),

  /** ADJ-1: sign the current step. APPROVE advances (or releases at the
   *  last step - refused while release is not open); REJECT needs a note of
   *  ten characters and ends the entry. The role gate, the same-person guard
   *  and the raiser-signs-nothing guard are the server's (403 with the
   *  reason). */
  decideAdjustment: (id: number, body: { decision: 'APPROVE' | 'REJECT'; note?: string }) =>
    request<AdjustmentDetail>('/adjustments/' + id + '/decide/',
      { method: 'POST', body }),

  /** ADJ-1: archive a DRAFT or REJECTED entry (Admin only). */
  archiveAdjustment: (id: number) =>
    request<AdjustmentDetail>('/adjustments/' + id + '/archive/',
      { method: 'POST', body: {} }),

  /** E5: record that a GST-registered partner deposited their GST for a
   *  period. A non-GST partner is a LOUD 400 (there is nothing to deposit).
   *  Takes NO date - the server accepts only `gst_period`. Finance/Admin. */
  recordLedgerGst: (batchId: number, body: { gst_period: string }) =>
    request<LedgerRow>('/ledger/batch/' + batchId + '/gst/',
      { method: 'POST', body }),

  /** One page of the filtered, newest-first audit trail + filter facets.
   *  Admin / Finance only - the server re-enforces (a wrong role is a LOUD
   *  403); the append-only log is paged, never fetched whole. */
  getAuditLog: (filters: AuditFilters, page: number) => {
    const q = auditQuery(filters);
    q.set('page', String(page));
    return request<AuditPage>('/audit/?' + q.toString());
  },

  /** U-4(v): the CURRENT FILTERS' audit rows as a CSV blob (the caller
   *  triggers the download). Admin / Finance only; the server re-enforces
   *  and returns a LOUD 400 when the match exceeds its export cap (surfaced,
   *  never a silently truncated file). K-2: a user-initiated download of
   *  SYNTHETIC/internal data is an internal artifact, not a seam-(b) send. */
  exportAuditCsv: async (filters: AuditFilters): Promise<Blob> => {
    let resp: Response;
    try {
      resp = await fetch(BASE + '/audit/export/?' + auditQuery(filters).toString(), {
        credentials: 'include',
      });
    } catch {
      throw new ApiError(0, 'Cannot reach the server. Is the backend running?');
    }
    if (!resp.ok) {
      const text = await resp.text();
      const data = text ? safeParse(text) : null;
      const detail =
        (data && typeof data === 'object' && 'detail' in data
          ? String((data as { detail: unknown }).detail)
          : null) ?? ('Export failed (HTTP ' + resp.status + ').');
      throw new ApiError(resp.status, detail);
    }
    return resp.blob();
  },
};

/** Build a report query (cycle + optional partner / insurer / product). */
function reportQuery(cycle: string, filters: ReportFilters): URLSearchParams {
  const q = new URLSearchParams();
  q.set('cycle', cycle);
  if (filters.partner) q.set('partner', filters.partner);
  if (filters.insurer) q.set('insurer', filters.insurer);
  if (filters.product) q.set('product', filters.product);
  return q;
}

/** Build the shared AND-combined audit filter query (list + export). */
function auditQuery(filters: AuditFilters): URLSearchParams {
  const q = new URLSearchParams();
  if (filters.action) q.set('action', filters.action);
  if (filters.entity_type) q.set('entity_type', filters.entity_type);
  if (filters.entity_id) q.set('entity_id', filters.entity_id);
  if (filters.actor) q.set('actor', filters.actor);
  if (filters.since) q.set('since', filters.since);
  if (filters.until) q.set('until', filters.until);
  return q;
}
