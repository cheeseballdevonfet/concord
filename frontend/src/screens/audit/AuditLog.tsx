import { useCallback, useEffect, useRef, useState } from 'react';
import type {
  AuditEntry, AuditFacets, AuditFilters, PayoutDetail,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { useAuth } from '../../api/auth';
import { G } from '../../lib/glyphs';
import { PayoutDrawer } from '../master-payout/PayoutDrawer';
import { FilterBar } from './FilterBar';
import { AuditTable } from './AuditTable';
import './audit.css';

// Audit Log screen (spec UI_STRUCTURE screen 13 / M10) - a READ-ONLY, filterable,
// paginated, newest-first compliance timeline over the append-only AuditLog
// (GET /api/audit/). NOT cycle-scoped: it is global history (like the Approvals
// queue), so it ignores the top-bar cycle. It touches NO seam - it renders
// recorded rows verbatim (recomputes nothing, sends nothing) and exposes no
// edit / delete affordance (mirroring the model's append-only guarantee).
//
// CONTENT HONESTY: write coverage was broadened in U-2 (omnibus sprint) - the
// trail now records approval decisions PLUS ingestion staging/consolidation,
// insurer-MIS imports, payout-hold releases, legacy grid uploads and
// CalcConfig admin changes. The scope note below matches what is written.
// VIEW GATE: Admin / Finance only - the route + nav mirror
// it, the server (audit.can_view) re-enforces (a denied role is a LOUD 403).

export function AuditLog() {
  const { state } = useAuth();
  const role = state.status === 'authed' ? state.user.role : null;
  const canView = role === 'ADMIN' || role === 'FINANCE';

  const [filters, setFilters] = useState<AuditFilters>({});
  const [entries, setEntries] = useState<AuditEntry[]>([]);
  const [facets, setFacets] = useState<AuditFacets | null>(null);
  const [total, setTotal] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [pageNum, setPageNum] = useState(1);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadMoreError, setLoadMoreError] = useState<string | null>(null);
  const [expanded, setExpanded] = useState<Set<number>>(new Set());
  const [gstPct, setGstPct] = useState<string | null>(null);

  // U-4(v): CSV export of the CURRENT filters. A user-initiated download of
  // synthetic/internal audit data (K-2) - not a seam-(b) send. An over-cap
  // match is a LOUD 400 surfaced here, never a silently truncated file.
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  // Drawer: the open record + a per-id detail cache (avoid refetch on re-open) -
  // the same shared PayoutDrawer the Master Payout + Reconciliation screens use.
  const [openId, setOpenId] = useState<number | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detail, setDetail] = useState<PayoutDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const detailCache = useRef<Map<number, PayoutDetail>>(new Map());

  // A monotonic request token so a superseded fetch (filters changed mid-flight,
  // or a stale load-more) never applies its result over the current one.
  const reqToken = useRef(0);

  const runFetch = useCallback((flt: AuditFilters, page: number, replace: boolean) => {
    const token = ++reqToken.current;
    if (replace) { setLoading(true); setError(null); }
    else { setLoadingMore(true); setLoadMoreError(null); }
    api.getAuditLog(flt, page)
      .then((p) => {
        if (token !== reqToken.current) return;
        setFacets(p.facets);
        setTotal(p.total);
        setHasNext(p.has_next);
        setPageNum(p.page);
        setEntries((prev) => (replace ? p.results : [...prev, ...p.results]));
        if (replace) { setExpanded(new Set()); setLoading(false); }
        else setLoadingMore(false);
      })
      .catch((e) => {
        if (token !== reqToken.current) return;
        const msg = e instanceof ApiError ? e.message
          : 'Failed to load the audit log.';
        if (replace) { setError(msg); setLoading(false); }
        else { setLoadMoreError(msg); setLoadingMore(false); }
      });
  }, []);

  // Refetch page 1 whenever the filters change (a new object each time).
  useEffect(() => {
    if (!canView) return;
    runFetch(filters, 1, true);
  }, [filters, canView, runFetch]);

  // The drawer chain annotates the cycle's GST% - fetch the current config once
  // (audit is global, so there is no top-bar cycle to scope it to).
  useEffect(() => {
    if (!canView) return;
    let alive = true;
    api.getConfig()
      .then((c) => { if (alive) setGstPct(c.gst_pct); })
      .catch(() => { if (alive) setGstPct(null); });
    return () => { alive = false; };
  }, [canView]);

  const toggle = useCallback((id: number) => {
    setExpanded((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }, []);

  const exportCsv = useCallback(() => {
    if (exporting) return;
    setExporting(true);
    setExportError(null);
    api.exportAuditCsv(filters)
      .then((blob) => {
        // Trigger a client-side download from the blob (a temp object URL +
        // a synthetic anchor click), then revoke the URL. Kept off the DOM
        // tree - no navigation, so an over-cap 400 is caught above, never a
        // browser page-load of a JSON error.
        const url = URL.createObjectURL(blob);
        const a = document.createElement('a');
        a.href = url;
        a.download = 'concord-audit-log.csv';
        document.body.appendChild(a);
        a.click();
        a.remove();
        URL.revokeObjectURL(url);
        setExporting(false);
      })
      .catch((e) => {
        setExportError(e instanceof ApiError ? e.message
          : 'Could not export the audit log. Try again.');
        setExporting(false);
      });
  }, [exporting, filters]);

  const openEntity = useCallback((recordId: number) => {
    setOpenId(recordId);
    setDrawerOpen(true);
    setDetailError(null);
    const cached = detailCache.current.get(recordId);
    if (cached) { setDetail(cached); setDetailLoading(false); return; }
    setDetail(null);
    setDetailLoading(true);
    api.getPayout(recordId)
      .then((d) => {
        detailCache.current.set(recordId, d);
        setOpenId((cur) => {
          if (cur === recordId) { setDetail(d); setDetailLoading(false); }
          return cur;
        });
      })
      .catch((e) => {
        setOpenId((cur) => {
          if (cur === recordId) {
            setDetailError(e instanceof ApiError ? e.message
              : 'Could not load this record. Try again.');
            setDetailLoading(false);
          }
          return cur;
        });
      });
  }, []);

  if (!canView) {
    return (
      <div className="au-screen">
        <div className="state state-error" role="alert">
          <div className="state-title">Audit Log is restricted</div>
          <div className="state-text">
            The full audit trail is a compliance surface visible to Admin and
            Finance only.
          </div>
        </div>
      </div>
    );
  }

  const filtered = filters.action || filters.entity_type || filters.entity_id
    || filters.actor || filters.since || filters.until;
  // Whole-table event total (stable) - the sum of the whole-table action facet
  // counts. The header + the "All" segment use this; `total` (the FILTERED
  // count) drives only the footer's current-view line.
  const wholeTotal = facets
    ? facets.actions.reduce((sum, a) => sum + a.count, 0)
    : total;

  return (
    <div className="au-screen">
      <div className="au-head">
        <div className="au-head-titles">
          <div className="au-head-title">Audit Log</div>
          <div className="au-head-sub">
            Append-only compliance trail {G.middot} who did what, to which record,
            when {G.middot} {wholeTotal} event{wholeTotal === 1 ? '' : 's'}
          </div>
        </div>
        <button
          type="button"
          className="btn btn-secondary au-export-btn"
          onClick={exportCsv}
          disabled={exporting || entries.length === 0}
          title={filtered
            ? 'Download the rows matching the current filters as CSV'
            : 'Download the whole audit trail as CSV'}
        >
          {exporting ? 'Exporting...'
            : `Export CSV${filtered ? ' (filtered)' : ''}`}
        </button>
      </div>

      {exportError ? (
        <div className="state state-error" role="alert" style={{ marginBottom: 12 }}>
          <div className="state-text">{exportError}</div>
        </div>
      ) : null}

      <div className="au-scope" role="note">
        <span className="au-scope-glyph" aria-hidden="true">{G.bullet}</span>
        <span>
          The trail records <strong>approval-workflow decisions</strong>{' '}
          (enqueue, approve, reject, send-back, money edits - an edit always
          carries its stated reason) plus{' '}
          <strong>ingestion</strong> (batch staged / consolidated),{' '}
          <strong>reconciliation</strong> (MIS import, hold release, mappings,
          thresholds), <strong>rate-grid &amp; motor-basis loads</strong>,{' '}
          <strong>calculation-config changes</strong>,{' '}
          <strong>partner &amp; user administration</strong> and{' '}
          <strong>payout-batch generate / stage</strong>. The log shows only
          what it holds, never a fabricated event.
        </span>
      </div>

      {facets ? (
        <FilterBar filters={filters} facets={facets} allCount={wholeTotal} onChange={setFilters} />
      ) : null}

      {loading && entries.length === 0 ? (
        <div className="state" aria-busy="true">
          <div className="state-title">Loading the audit trail...</div>
          <div className="state-text">Fetching the most recent events.</div>
        </div>
      ) : error && entries.length === 0 ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load the audit log</div>
          <div className="state-text">{error}</div>
        </div>
      ) : entries.length === 0 ? (
        <div className="state">
          <div className="state-title">
            {filtered ? 'No events match these filters' : 'No audit events yet'}
          </div>
          <div className="state-text">
            {filtered ? (
              <>
                Nothing in the trail matches the current filters.{' '}
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ marginTop: 10 }}
                  onClick={() => setFilters({})}
                >
                  Clear filters
                </button>
              </>
            ) : (
              'Approval decisions will appear here as records move through the '
              + 'chain.'
            )}
          </div>
        </div>
      ) : (
        <>
          <AuditTable
            entries={entries}
            expanded={expanded}
            onToggle={toggle}
            onOpenEntity={openEntity}
          />

          <div className="au-footer">
            <span>
              Showing {entries.length} of {total} event{total === 1 ? '' : 's'}
              {' '}{G.middot} newest first
              {' '}{G.middot} expand a row to see what changed
            </span>
          </div>

          {loadMoreError ? (
            <div className="state state-error" role="alert" style={{ marginTop: 10 }}>
              <div className="state-text">{loadMoreError}</div>
            </div>
          ) : null}

          {hasNext ? (
            <div className="au-loadmore">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => runFetch(filters, pageNum + 1, false)}
                disabled={loadingMore}
              >
                {loadingMore ? 'Loading...' : 'Load more'}
              </button>
            </div>
          ) : null}
        </>
      )}

      <PayoutDrawer
        open={drawerOpen}
        detail={openId !== null ? detail : null}
        loading={detailLoading}
        error={detailError}
        gstPct={gstPct}
        onClose={() => setDrawerOpen(false)}
      />
    </div>
  );
}
