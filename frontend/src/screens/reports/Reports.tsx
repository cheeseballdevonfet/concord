import { useCallback, useEffect, useRef, useState } from 'react';
import { useOutletContext, useSearchParams } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type {
  PayoutDetail, ReportFilters, ReportIndex, ReportPayload, ReportRow,
  SettleDirectBody, WriteOffBody,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { cycleLongLabel, recoveryStatusMeta } from '../../lib/recoveryLogic';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { PayoutDrawer } from '../master-payout/PayoutDrawer';
import type { RecoveryActionTarget } from './RecoveryDialogs';
import { SettleDirectDialog, WriteOffDialog } from './RecoveryDialogs';
import type { ReportActions, ReportStatusMeta } from './ReportTable';
import { ReportTable } from './ReportTable';
import './reports.css';

// REC-1 (GAP-S5a screens): the Recovery report renders through this generic
// table now that `blocked` is null. It brings its own chip vocabulary (the
// RecoveryStatus, the server's cell text as the label, the D-35 due-direct
// row painted red) and, for the Finance tier, an Actions column on OPEN rows
// - Settle directly (D-35) / Write off - each a small confirm dialog whose
// success re-reads the report. The record drawer it shares with Master
// Payout carries the Record-cancellation act; recording one re-reads here
// too. `?report=recovery` deep-links to it (the drawer's chip does).
const RECOVERY_KEY = 'recovery';

function recoveryTarget(row: ReportRow): RecoveryActionTarget {
  return {
    id: Number(row.id),
    policy_no: String(row.cells.policy_no ?? ''),
    partner: String(row.cells.partner ?? ''),
    net_payable: (row.cells.paid_net as string | null) ?? null,
  };
}

function recoveryChip(row: ReportRow): ReportStatusMeta {
  const text = row.cells.status;
  return recoveryStatusMeta(row.status, !!row.loud,
    typeof text === 'string' ? text : null);
}

const DEFAULT_KEY = 'partner-payout';

// Reports & MIS (spec UI_STRUCTURE screen 9 / M7). The six BRD reports plus the
// W-1 Zero-Payout Sweep, behind a SegmentedFilter picker built from the SERVER'S
// registry (never a client-side list - a new report needs no change here),
// each with the Partner / Insurer / Product filters and
// an Excel export. LOOK from the app system; CONTENT + DATA from /api/reports/*
// (the engine's already-computed records + recon + ingestion - the report
// service computes no money and never imports engine.py, seam (a) untouched).
// The UI RENDERS figures and shows a dash + reason for any held / unreceived
// figure (NO SILENT WRONG PAYOUT); the Recovery report is a scope-honest BLOCKED
// state (GAP-S5a), never a fabricated table. Exports are user-initiated .xlsx
// downloads of synthetic/dev data - internal artifacts, not seam-(b) sends (K-2).
export function Reports() {
  const { cycle } = useOutletContext<ShellContext>();
  const [searchParams] = useSearchParams();
  const [index, setIndex] = useState<ReportIndex | null>(null);
  const [activeKey, setActiveKey] = useState<string>(
    searchParams.get('report') || DEFAULT_KEY);
  // REC-1: the Finance acts on the Recovery report + the re-read they trigger.
  const [reloadTick, setReloadTick] = useState(0);
  const [recAct, setRecAct] = useState<{ kind: 'settle' | 'writeoff';
    target: RecoveryActionTarget } | null>(null);
  const [recBusy, setRecBusy] = useState(false);
  const [recError, setRecError] = useState<string | null>(null);
  const [recFlash, setRecFlash] = useState<string | null>(null);
  const [filters, setFilters] = useState<ReportFilters>({});
  const [payload, setPayload] = useState<ReportPayload | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [exporting, setExporting] = useState<'report' | 'master' | null>(null);
  const [exportError, setExportError] = useState<string | null>(null);

  // Row deep-link -> the shared derivation drawer (as on Master Payout / Audit).
  const [gstPct, setGstPct] = useState<string | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detail, setDetail] = useState<PayoutDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const detailCache = useRef<Map<number, PayoutDetail>>(new Map());
  const reqToken = useRef(0);

  // A cycle switch re-scopes everything: drop the filters (their facets change),
  // the open drawer + its cache, and refetch the index (picker meta + facets).
  useEffect(() => {
    let alive = true;
    setIndex(null);
    setFilters({});
    setDrawerOpen(false);
    setOpenId(null);
    setDetail(null);
    detailCache.current.clear();
    api.getReportIndex(cycle)
      .then((d) => {
        if (!alive) return;
        setIndex(d);
        // A deep-linked key the index does not know falls back to the default.
        setActiveKey((k) => (d.reports.some((r) => r.key === k) ? k : DEFAULT_KEY));
      })
      .catch(() => { if (alive) setIndex(null); });
    api.getConfig(cycle)
      .then((c) => { if (alive) setGstPct(c.gst_pct); })
      .catch(() => { if (alive) setGstPct(null); });
    return () => { alive = false; };
  }, [cycle]);

  // Fetch the active report whenever the cycle, report or filters change. A
  // monotonic token drops a superseded response (filters changed mid-flight).
  // REC-1: the outcome line of a Finance act must SURVIVE the re-read it
  // triggers (the same lesson as the Master Payout run flash) - it clears
  // only when the reader moves to another report, cycle or filter set.
  useEffect(() => { setRecFlash(null); }, [activeKey, cycle, filters]);

  useEffect(() => {
    const token = ++reqToken.current;
    setLoading(true);
    setError(null);
    api.getReport(activeKey, cycle, filters)
      .then((d) => {
        if (token !== reqToken.current) return;
        setPayload(d);
        setLoading(false);
      })
      .catch((e) => {
        if (token !== reqToken.current) return;
        setError(e instanceof ApiError ? e.message : 'Failed to load the report.');
        setLoading(false);
      });
  }, [activeKey, cycle, filters, reloadTick]);

  // REC-1: the two Finance acts. The server's 400 renders in the dialog,
  // verbatim; a success closes it, says what happened, and re-reads.
  const submitRecovery = useCallback((body: SettleDirectBody | WriteOffBody) => {
    if (!recAct) return;
    setRecBusy(true);
    setRecError(null);
    const call = recAct.kind === 'settle'
      ? api.settleRecoveryDirect(recAct.target.id, body as SettleDirectBody)
      : api.writeOffRecovery(recAct.target.id, body as WriteOffBody);
    call
      .then((row) => {
        setRecBusy(false);
        setRecAct(null);
        setRecFlash(recAct.kind === 'settle'
          ? `Recovery settled ${G.dash} ${row.policy_no}, ${formatMoney(row.net_payable)} `
            + `received directly (${row.settled_reference}).`
          : `Recovery written off ${G.dash} ${row.policy_no}, ${formatMoney(row.net_payable)}. `
            + 'The row stays, with who and why.');
        setReloadTick((t) => t + 1);
      })
      .catch((e) => {
        setRecBusy(false);
        setRecError(e instanceof ApiError ? e.message
          : 'The recovery was not updated. Try again.');
      });
  }, [recAct]);

  const recoveryActions: ReportActions | null = (
    activeKey === RECOVERY_KEY && payload?.can_settle
  ) ? {
    label: 'Actions',
    render: (row) => (row.status === 'OPEN' ? (
      <span className="rp-act-group">
        <button type="button" className="btn btn-secondary rp-act"
          onClick={() => { setRecError(null); setRecAct({ kind: 'settle', target: recoveryTarget(row) }); }}
          title="D-35: the partner paid it back outside a payout - record the reference">
          Settle directly
        </button>
        <button type="button" className="btn btn-secondary rp-act"
          onClick={() => { setRecError(null); setRecAct({ kind: 'writeoff', target: recoveryTarget(row) }); }}
          title="Finance decides not to recover it - the note is the record">
          Write off
        </button>
      </span>
    ) : null),
  } : null;

  // REC-1: a cancellation recorded from the drawer changes this report and
  // the record - re-read both.
  const onCancellationRecorded = useCallback((id: number) => {
    detailCache.current.delete(id);
    setReloadTick((t) => t + 1);
    setRecFlash(`Cancellation recorded ${G.dash} the report and the record were re-read.`);
    // Re-open the record so the drawer shows the new state.
    setDetail(null);
    setDetailLoading(true);
    api.getPayout(id)
      .then((d) => { detailCache.current.set(id, d); setDetail(d); setDetailLoading(false); })
      .catch(() => { setDetailLoading(false); });
  }, []);

  const setFilter = useCallback((patch: Partial<ReportFilters>) => {
    setFilters((prev) => {
      const next = { ...prev, ...patch };
      (Object.keys(next) as (keyof ReportFilters)[]).forEach((k) => {
        if (!next[k]) delete next[k];
      });
      return next;
    });
  }, []);

  const download = useCallback((blob: Blob, filename: string) => {
    const url = URL.createObjectURL(blob);
    const a = document.createElement('a');
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    URL.revokeObjectURL(url);
  }, []);

  const exportReport = useCallback(() => {
    if (exporting) return;
    setExporting('report');
    setExportError(null);
    api.exportReport(activeKey, cycle, filters)
      .then((blob) => {
        download(blob, `concord-${activeKey}-${cycle}.xlsx`);
        setExporting(null);
      })
      .catch((e) => {
        setExportError(e instanceof ApiError ? e.message
          : 'Could not export the report. Try again.');
        setExporting(null);
      });
  }, [exporting, activeKey, cycle, filters, download]);

  const exportMaster = useCallback(() => {
    if (exporting) return;
    setExporting('master');
    setExportError(null);
    api.exportMasterPayout(cycle)
      .then((blob) => {
        download(blob, `concord-master-payout-${cycle}.xlsx`);
        setExporting(null);
      })
      .catch((e) => {
        setExportError(e instanceof ApiError ? e.message
          : 'Could not export the Master Payout sheet. Try again.');
        setExporting(null);
      });
  }, [exporting, cycle, download]);

  const openRecord = useCallback((id: number) => {
    const token = ++reqToken.current;
    setOpenId(id);
    setDrawerOpen(true);
    setDetailError(null);
    const cached = detailCache.current.get(id);
    if (cached) { setDetail(cached); setDetailLoading(false); return; }
    setDetail(null);
    setDetailLoading(true);
    api.getPayout(id)
      .then((d) => {
        detailCache.current.set(id, d);
        setOpenId((cur) => {
          if (cur === id) { setDetail(d); setDetailLoading(false); }
          return cur;
        });
      })
      .catch((e) => {
        void token;
        setOpenId((cur) => {
          if (cur === id) {
            setDetailError(e instanceof ApiError ? e.message
              : 'Could not load this record. Try again.');
            setDetailLoading(false);
          }
          return cur;
        });
      });
  }, []);

  const facets = index?.facets;
  const segments = (index?.reports ?? []).map((r) => ({
    key: r.key, label: r.short_label,
  }));
  const activeFilters = !!(filters.partner || filters.insurer || filters.product);
  const canExport = !!payload && !payload.blocked && payload.rows.length > 0;

  return (
    <div className="rp-screen">
      <div className="rp-head">
        <div>
          <div className="rp-head-title">Reports &amp; MIS</div>
          <div className="rp-head-sub">
            Reports for {cycle} {G.middot} filter, review, and export
            to Excel {G.middot} figures render with their provenance; a held or
            unreceived amount is a dash, never a fabricated number
          </div>
        </div>
        <button
          type="button"
          className="btn btn-secondary rp-master-btn"
          onClick={exportMaster}
          disabled={exporting !== null}
          title="Download the whole Master Payout sheet (A1b 36-column contract) for this cycle"
        >
          {exporting === 'master' ? 'Exporting...' : 'Master Payout (A1b)'}
        </button>
      </div>

      {/* report picker */}
      {segments.length > 0 ? (
        <div className="rp-picker">
          <SegmentedFilter
            segments={segments}
            active={activeKey}
            onChange={setActiveKey}
            label="Choose a report"
            segWidth={104}
          />
        </div>
      ) : null}

      {/* active report title + description */}
      {payload ? (
        <div className="rp-about">
          <h2 className="rp-title">{payload.title}</h2>
          <p className="rp-desc">{payload.description}</p>
        </div>
      ) : null}

      {/* filters (reuse the Audit au-select controls) */}
      {facets ? (
        <div className="rp-filters au-toolbar">
          <label className="au-field">
            <span className="au-field-label">Partner</span>
            <select
              className="au-select"
              value={filters.partner ?? ''}
              onChange={(e) => setFilter({ partner: e.target.value || undefined })}
            >
              <option value="">All partners</option>
              {facets.partners.map((p) => <option key={p} value={p}>{p}</option>)}
            </select>
          </label>
          <label className="au-field">
            <span className="au-field-label">Insurer</span>
            <select
              className="au-select"
              value={filters.insurer ?? ''}
              onChange={(e) => setFilter({ insurer: e.target.value || undefined })}
            >
              <option value="">All insurers</option>
              {facets.insurers.map((i) => <option key={i} value={i}>{i}</option>)}
            </select>
          </label>
          <label className="au-field">
            <span className="au-field-label">Product</span>
            <select
              className="au-select"
              value={filters.product ?? ''}
              onChange={(e) => setFilter({ product: e.target.value || undefined })}
            >
              <option value="">All products</option>
              {facets.products.map((p) => (
                <option key={p.value} value={p.value}>{p.label}</option>
              ))}
            </select>
          </label>
          {activeFilters ? (
            <button
              type="button"
              className="btn btn-secondary au-clear"
              onClick={() => setFilters({})}
            >
              Clear filters
            </button>
          ) : null}
          <span className="rp-filters-spacer" aria-hidden="true" />
          <button
            type="button"
            className="btn btn-secondary rp-export-btn"
            onClick={exportReport}
            disabled={!canExport || exporting !== null}
            title={payload?.blocked
              ? 'This report is blocked and cannot be exported'
              : 'Download this report as an Excel file'}
          >
            {exporting === 'report' ? 'Exporting...'
              : `Export Excel${activeFilters ? ' (filtered)' : ''}`}
          </button>
        </div>
      ) : null}

      {exportError ? (
        <div className="state state-error" role="alert" style={{ marginBottom: 12 }}>
          <div className="state-text">{exportError}</div>
        </div>
      ) : null}
      {recFlash ? (
        <div className="rp-flash" role="status">
          <span aria-hidden="true">{G.check}</span> {recFlash}
        </div>
      ) : null}

      {/* body */}
      {loading && !payload ? (
        <div className="state" aria-busy="true">
          <div className="state-title">Loading the report...</div>
          <div className="state-text">Building this cycle&apos;s figures.</div>
        </div>
      ) : error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load the report</div>
          <div className="state-text">{error}</div>
        </div>
      ) : payload?.blocked ? (
        <BlockedReport payload={payload} />
      ) : payload ? (
        <ReportBody
          payload={payload}
          activeFilters={activeFilters}
          onClearFilters={() => setFilters({})}
          onOpenRecord={openRecord}
          statusMeta={activeKey === RECOVERY_KEY ? recoveryChip : undefined}
          actions={recoveryActions}
          emptyText={activeKey === RECOVERY_KEY
            ? `No cancellation was recorded against ${cycleLongLabel(cycle + '-01')}. `
              + 'Recording one starts in the Master Payout record drawer.'
            : undefined}
        />
      ) : null}

      <PayoutDrawer
        open={drawerOpen}
        detail={openId !== null ? detail : null}
        loading={detailLoading}
        error={detailError}
        gstPct={gstPct}
        cycle={cycle}
        onClose={() => setDrawerOpen(false)}
        onCancellationRecorded={onCancellationRecorded}
      />
      {recAct && recAct.kind === 'settle' ? (
        <SettleDirectDialog target={recAct.target} busy={recBusy} error={recError}
          onCancel={() => { if (!recBusy) { setRecAct(null); setRecError(null); } }}
          onSubmit={submitRecovery} />
      ) : null}
      {recAct && recAct.kind === 'writeoff' ? (
        <WriteOffDialog target={recAct.target} busy={recBusy} error={recError}
          onCancel={() => { if (!recBusy) { setRecAct(null); setRecError(null); } }}
          onSubmit={submitRecovery} />
      ) : null}
    </div>
  );
}

function ReportBody({ payload, activeFilters, onClearFilters, onOpenRecord,
  statusMeta, actions, emptyText }: {
  payload: ReportPayload;
  activeFilters: boolean;
  onClearFilters: () => void;
  onOpenRecord: (id: number) => void;
  statusMeta?: (row: ReportRow) => ReportStatusMeta;
  actions?: ReportActions | null;
  emptyText?: string;
}) {
  if (payload.rows.length === 0) {
    return (
      <div className="state">
        <div className="state-title">
          {activeFilters ? 'No rows match these filters' : 'Nothing to report'}
        </div>
        <div className="state-text">
          {activeFilters ? (
            <>
              Nothing in {payload.title} matches the current filters.{' '}
              <button
                type="button"
                className="btn btn-secondary"
                style={{ marginTop: 10 }}
                onClick={onClearFilters}
              >
                Clear filters
              </button>
            </>
          ) : (
            // The payload's own note when it has one: for a report where
            // EMPTY IS THE GOOD NEWS (the zero-payout sweep), "no rows yet"
            // reads as "not generated yet" and buries the reassurance the
            // server already wrote.
            emptyText || payload.note
              || `No ${payload.title.toLowerCase()} rows for this cycle yet.`
          )}
        </div>
      </div>
    );
  }
  return (
    <>
      {payload.aging ? <AgingStrip aging={payload.aging} /> : null}
      <ReportTable
        columns={payload.columns}
        rows={payload.rows}
        totals={payload.totals}
        onOpenRecord={onOpenRecord}
        statusMeta={statusMeta}
        actions={actions}
      />
      <div className="rp-footer">
        <span>
          {payload.rows.length} row{payload.rows.length === 1 ? '' : 's'}
          {payload.totals ? ` ${G.middot} totals are summed to the paise` : ''}
        </span>
        {payload.note ? <span className="rp-note">{payload.note}</span> : null}
      </div>
    </>
  );
}

function AgingStrip({ aging }: { aging: NonNullable<ReportPayload['aging']> }) {
  return (
    <div className="rp-aging" role="group" aria-label="Pending payout aging">
      {aging.map((b) => (
        <div key={b.bucket} className="rp-aging-cell">
          <div className="rp-aging-bucket">{b.bucket} days</div>
          <div className="rp-aging-count">{b.count}</div>
          <div className="rp-aging-amount">{formatMoney(b.amount)}</div>
        </div>
      ))}
    </div>
  );
}

function BlockedReport({ payload }: { payload: ReportPayload }) {
  const blocked = payload.blocked!;
  return (
    <div className="placeholder rp-blocked">
      <div className="placeholder-badge">BLOCKED {G.middot} {blocked.gap}</div>
      <h2 className="placeholder-title">{payload.title} is not available yet</h2>
      <p className="placeholder-text">{blocked.reason}</p>
      <p className="placeholder-text">{blocked.detail}</p>
      <p className="placeholder-aside">
        Nothing here is assumed - the report ships when its data model and rule
        are real. A blocked report never shows an invented number.
      </p>
    </div>
  );
}
