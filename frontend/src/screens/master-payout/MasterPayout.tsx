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
import type { RunFlash } from './runLogic';
import { confirmSentence, runFlash } from './runLogic';
import './master-payout.css';

type Filter = 'all' | 'reconciled' | 'hold' | 'mismatch' | 'pending';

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

  // U-4(ii): bulk Approve / Send-back over the selection, applied through
  // the SAME per-record decide endpoint the Approvals screen uses (server
  // re-enforces role + step per record). Outcomes are reported per record -
  // a row not in the chain / not at the user's step is SKIPPED with its
  // reason, never silently dropped. "Put on hold" / "Assign" have NO
  // backend action - honest disabled affordances (deferred design).
  const [bulkNote, setBulkNote] = useState('');
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkMsg, setBulkMsg] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  // s64 RUN-SITE: the calculation run (Finance/Admin - the server sends the
  // capability, this mirrors it). The run refetches the sheet, so the flash
  // is deliberately NOT reset by the load effect: it must survive the
  // reload it triggers, or the outcome vanishes as the table returns.
  const [runOpen, setRunOpen] = useState(false);
  const [runBusy, setRunBusy] = useState(false);
  const [runFlashMsg, setRunFlashMsg] = useState<RunFlash | null>(null);

  useEffect(() => {
    let alive = true;
    setData(null);
    setConfig(null);
    setError(null);
    setSelected(new Set());
    setBulkMsg(null);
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
  }, [cycle, reloadTick]);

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

  const bulkDecide = useCallback(async (action: 'APPROVE' | 'SEND_BACK') => {
    if (bulkBusy || selected.size === 0 || !data) return;
    if (action === 'SEND_BACK' && !bulkNote.trim()) {
      setBulkMsg('A note is required to send records back.');
      return;
    }
    setBulkBusy(true);
    setBulkMsg(null);
    const byId = new Map(data.results.map((r) => [r.id, r.policy_no]));
    let ok = 0;
    const failures: string[] = [];
    for (const id of Array.from(selected)) {
      try {
        await api.decideApproval(id, action, bulkNote.trim());
        ok += 1;
      } catch (e) {
        failures.push(`${byId.get(id) ?? id}: `
          + (e instanceof ApiError ? e.message : 'failed'));
      }
    }
    const verb = action === 'APPROVE' ? 'approved' : 'sent back';
    setBulkMsg(`${ok} of ${selected.size} ${verb}.`
      + (failures.length ? ` Skipped - ${failures.join(' | ')}` : ''));
    setSelected(new Set());
    setBulkNote('');
    setBulkBusy(false);
    detailCache.current.clear();
    setReloadTick((t) => t + 1);
  }, [bulkBusy, selected, data, bulkNote]);

  const runCalc = useCallback(async () => {
    if (runBusy) return;
    setRunBusy(true);
    try {
      const summary = await api.runCalc(cycle);
      setRunFlashMsg(runFlash(summary));
      setRunOpen(false);
      detailCache.current.clear();
      setReloadTick((t) => t + 1);
    } catch (e) {
      setRunFlashMsg({
        tone: 'warn',
        text: e instanceof ApiError ? e.message
          : 'The calculation run could not be started.',
      });
      setRunOpen(false);
    } finally {
      setRunBusy(false);
    }
  }, [cycle, runBusy]);

  const rows = useMemo(() => data?.results ?? [], [data]);
  const counts = data?.counts;
  const canRunCalc = data?.can_run_calc ?? false;
  const visible = useMemo(
    () => (filter === 'all' ? rows : rows.filter((r) => r.display_status === filter)),
    [rows, filter]);

  const segments = [
    { key: 'all', label: 'All', count: counts?.all ?? 0 },
    { key: 'reconciled', label: 'Reconciled', count: counts?.reconciled ?? 0 },
    { key: 'hold', label: 'On Hold', count: counts?.hold ?? 0 },
    { key: 'mismatch', label: 'Mismatch', count: counts?.mismatch ?? 0 },
    { key: 'pending', label: 'Pending', count: counts?.pending ?? 0 },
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
  // The run affordance + its confirm modal live at this level so BOTH the
  // populated sheet and the empty state (an early return below) can offer it.
  const runFlashNode = runFlashMsg ? (
    <div className={'mp-run-flash' + (runFlashMsg.tone === 'warn' ? ' warn' : '')}
      role="status">
      <span aria-hidden="true">
        {runFlashMsg.tone === 'warn' ? G.doubleBar : G.check}
      </span>{' '}
      {runFlashMsg.text}
    </div>
  ) : null;

  const runButton = canRunCalc ? (
    <button type="button" className="btn btn-toolbar" onClick={() => setRunOpen(true)}
      disabled={runBusy}
      title="Compute this cycle's commission with the approved rate grids">
      {runBusy ? 'Calculating...' : 'Run calculation'}
    </button>
  ) : null;

  const runModal = runOpen ? (
    <div className="ur-modal-backdrop" role="presentation"
      onClick={() => (runBusy ? null : setRunOpen(false))}>
      <div className="ur-modal" role="dialog" aria-modal="true"
        aria-label="Run calculation"
        onClick={(e) => e.stopPropagation()}>
        <div className="ur-modal-title">Run calculation for {cycle}</div>
        <div className="ur-modal-warn">
          <span className="ur-modal-warn-glyph" aria-hidden="true">
            {G.doubleBar}
          </span>
          <div className="ur-modal-warn-text">
            {confirmSentence(cycle, rows.length)} The run is recorded in the
            audit log.
          </div>
        </div>
        <div className="ur-modal-actions">
          <button type="button" className="btn btn-secondary ur-btn-sm"
            onClick={() => setRunOpen(false)} disabled={runBusy}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary ur-btn-sm"
            onClick={runCalc} disabled={runBusy}>
            {runBusy ? 'Calculating...' : 'Run calculation'}
          </button>
        </div>
      </div>
    </div>
  ) : null;

  if (rows.length === 0) {
    return (
      <div>
        {runFlashNode}
        <div className="state">
          <div className="state-title">No commission records for this cycle</div>
          <div className="state-text">
            Nothing has been ingested and calculated for {cycle} yet. Bring in
            the month&apos;s policies from Business Closure, then calculate.
          </div>
          {runButton ? (
            <div className="state-actions">{runButton}</div>
          ) : null}
        </div>
        {runModal}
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
      {runFlashNode}
      {runModal}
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
          {runButton}
          <button className="btn btn-toolbar" disabled title="Export - coming in a later sprint">
            Export
          </button>
        </div>
      </div>

      {/* bulk outcome line (per-record truth: approved N, skipped M + why) */}
      {bulkMsg ? (
        <div className="mp-bulkmsg" role="status">{bulkMsg}</div>
      ) : null}

      {/* bulk-action bar (U-4(ii)): Approve / Send back act through the
          per-record decide endpoint (server re-enforces role + step each
          time); Put on hold / Assign have NO backend action - honest
          disabled affordances, never dead buttons that pretend. */}
      {selected.size > 0 ? (
        <div className="mp-bulkbar" role="region" aria-label="Bulk actions">
          <span className="mp-bulk-count">{selected.size} selected</span>
          <span className="mp-bulk-divide" aria-hidden="true" />
          <div className="mp-bulk-actions">
            <input
              type="text"
              className="mp-bulk-note"
              placeholder="Note (required to send back)"
              value={bulkNote}
              disabled={bulkBusy}
              onChange={(e) => setBulkNote(e.target.value)}
              aria-label="Bulk action note"
            />
            <button
              type="button"
              className="btn btn-primary"
              disabled={bulkBusy}
              onClick={() => void bulkDecide('APPROVE')}
            >
              {bulkBusy ? 'Working...' : 'Approve'}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={bulkBusy}
              onClick={() => void bulkDecide('SEND_BACK')}
            >
              Send back
            </button>
            {['Put on hold', 'Assign'].map((a) => (
              <button
                key={a}
                type="button"
                className="btn btn-secondary"
                disabled
                title={a + ' has no backend action yet - it needs its own design (deferred).'}
              >
                {a}
              </button>
            ))}
          </div>
          <span className="mp-bulk-aside">
            Each decision is applied per record {G.middot} refused records are
            listed with why {G.middot} nothing is ever sent externally.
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
          {' '}{G.middot} Pending {counts?.pending ?? 0}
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
