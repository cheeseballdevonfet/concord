import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useOutletContext, useSearchParams } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type {
  CalcConfig, PayoutDetail, PayoutListResponse,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { G } from '../../lib/glyphs';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { PayoutTable } from './PayoutTable';
import { PayoutDrawer } from './PayoutDrawer';
import './master-payout.css';

type Filter = 'all' | 'reconciled' | 'hold' | 'mismatch';

// Master Payout sheet (spec screen 5 / M3 output) - the primary review
// workspace. LOOK from the Master Payout prototype; CONTENT + DATA from
// /api/payouts/ (the engine's already-computed records + a composite status) +
// /api/config/ (the GST% the drawer's chain annotates). The UI RENDERS figures
// and their provenance; it computes no money and shows a dash + reason for any
// held/unresolved figure (NO SILENT WRONG PAYOUT).
export function MasterPayout() {
  const { cycle } = useOutletContext<ShellContext>();
  const [data, setData] = useState<PayoutListResponse | null>(null);
  const [config, setConfig] = useState<CalcConfig | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>('all');
  const [selected, setSelected] = useState<Set<number>>(new Set());

  // Drawer: the open record + a per-id detail cache (avoid refetch on re-open).
  const [openId, setOpenId] = useState<number | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detail, setDetail] = useState<PayoutDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const detailCache = useRef<Map<number, PayoutDetail>>(new Map());

  useEffect(() => {
    let alive = true;
    setData(null);
    setConfig(null);
    setError(null);
    setSelected(new Set());
    detailCache.current.clear();
    // A cycle switch re-scopes everything: drop the open drawer + its cached
    // detail so a stale record from the previous cycle can never linger.
    setDrawerOpen(false);
    setOpenId(null);
    setDetail(null);
    setDetailError(null);
    api.getPayouts(cycle)
      .then((d) => { if (alive) setData(d); })
      .catch((e) => {
        if (alive) {
          setError(e instanceof ApiError ? e.message
            : 'Failed to load the Master Payout sheet.');
        }
      });
    api.getConfig(cycle)
      .then((c) => { if (alive) setConfig(c); })
      .catch(() => { if (alive) setConfig(null); });
    return () => { alive = false; };
  }, [cycle]);

  const openRow = useCallback((id: number) => {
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
        // Ignore a stale response if the user moved to another row.
        setOpenId((cur) => {
          if (cur === id) { setDetail(d); setDetailLoading(false); }
          return cur;
        });
      })
      .catch((e) => {
        // Surface the failure in the drawer (never a silent, stuck skeleton).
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

  const closeDrawer = useCallback(() => setDrawerOpen(false), []);
  // Escape-to-close is owned by the shared DetailDrawer (dialog convention).

  // U-1(iv): ?record=<id> deep-link (the global search's policy hits land
  // here). Open the drawer for that record, then drop the param so
  // back/refresh does not re-open it. The drawer fetch is by id and cycle-
  // independent, so a record outside the picked cycle still renders.
  const [searchParams, setSearchParams] = useSearchParams();
  useEffect(() => {
    const raw = searchParams.get('record');
    if (!raw) return;
    const id = Number(raw);
    if (Number.isInteger(id) && id > 0) openRow(id);
    const next = new URLSearchParams(searchParams);
    next.delete('record');
    setSearchParams(next, { replace: true });
  }, [searchParams, setSearchParams, openRow]);

  const toggleSelect = useCallback((id: number) => {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }, []);

  const rows = useMemo(() => data?.results ?? [], [data]);
  const counts = data?.counts;
  const visible = useMemo(
    () => (filter === 'all' ? rows : rows.filter((r) => r.display_status === filter)),
    [rows, filter]);

  const segments = [
    { key: 'all', label: 'All', count: counts?.all ?? 0 },
    { key: 'reconciled', label: 'Reconciled', count: counts?.reconciled ?? 0 },
    { key: 'hold', label: 'On Hold', count: counts?.hold ?? 0 },
    { key: 'mismatch', label: 'Mismatch', count: counts?.mismatch ?? 0 },
  ];

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load the Master Payout sheet</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (data === null) {
    return (
      <div className="state" aria-busy="true">
        <div className="state-title">Loading the Master Payout sheet...</div>
        <div className="state-text">
          Fetching this cycle&apos;s calculated commission records.
        </div>
      </div>
    );
  }
  if (rows.length === 0) {
    return (
      <div>
        <div className="state">
          <div className="state-title">No commission records for this cycle</div>
          <div className="state-text">
            Nothing has been ingested and calculated for {cycle} yet. Bring in
            the month&apos;s policies from Business Closure, then calculate.
          </div>
        </div>
        {/* A search deep-link can target a record outside this cycle - the
            drawer must still render over the empty state. */}
        <PayoutDrawer
          open={drawerOpen}
          detail={openId !== null ? detail : null}
          loading={detailLoading}
          error={detailError}
          gstPct={config?.gst_pct ?? null}
          onClose={closeDrawer}
        />
      </div>
    );
  }

  return (
    <div>
      {/* toolbar */}
      <div className="mp-toolbar">
        <SegmentedFilter
          segments={segments}
          active={filter}
          onChange={(k) => setFilter(k as Filter)}
          label="Filter payout rows by status"
          segWidth={120}
        />
        <div className="mp-toolbar-actions">
          <span className="pill-static" title="Product filter - coming in a later sprint">
            Product {G.caretDown}
          </span>
          <span className="pill-static" title="Partner filter - coming in a later sprint">
            Partner {G.caretDown}
          </span>
          <span className="pill-static" title="Insurer filter - coming in a later sprint">
            Insurer {G.caretDown}
          </span>
          <span className="toolbar-divider" aria-hidden="true" />
          <button className="btn btn-toolbar" disabled title="Export - coming in a later sprint">
            Export
          </button>
        </div>
      </div>

      {/* bulk-action bar (staged - never fires an external send this build) */}
      {selected.size > 0 ? (
        <div className="mp-bulkbar" role="region" aria-label="Bulk actions">
          <span className="mp-bulk-count">{selected.size} selected</span>
          <span className="mp-bulk-divide" aria-hidden="true" />
          <div className="mp-bulk-actions">
            {['Approve', 'Send back', 'Put on hold', 'Assign'].map((a) => (
              <button
                key={a}
                type="button"
                className={'btn ' + (a === 'Approve' ? 'btn-primary' : 'btn-secondary')}
                disabled
                title="Bulk workflow actions arrive with the Approvals screen (a later sprint)."
              >
                {a}
              </button>
            ))}
          </div>
          <span className="mp-bulk-aside">
            External sends are staged for approval {G.middot} never fired from a selection.
          </span>
        </div>
      ) : null}

      {/* table */}
      {visible.length === 0 ? (
        <div className="state">
          <div className="state-title">No {filter} records</div>
          <div className="state-text">
            Nothing matches this filter for {cycle}.{' '}
            <button
              type="button"
              className="btn btn-secondary"
              style={{ marginTop: 10 }}
              onClick={() => setFilter('all')}
            >
              Clear filter
            </button>
          </div>
        </div>
      ) : (
        <PayoutTable
          rows={visible}
          selected={selected}
          onOpen={openRow}
          onToggle={toggleSelect}
        />
      )}

      {/* footer */}
      <div className="mp-footer">
        <span>
          Showing {visible.length} of {counts?.all ?? rows.length} policies
          {' '}{G.middot} click any row to see how it was calculated
        </span>
        <span className="mono">
          Reconciled {counts?.reconciled ?? 0} {G.middot} Hold {counts?.hold ?? 0}
          {' '}{G.middot} Mismatch {counts?.mismatch ?? 0}
        </span>
      </div>

      <PayoutDrawer
        open={drawerOpen}
        detail={openId !== null ? detail : null}
        loading={detailLoading}
        error={detailError}
        gstPct={config?.gst_pct ?? null}
        onClose={closeDrawer}
      />
    </div>
  );
}
