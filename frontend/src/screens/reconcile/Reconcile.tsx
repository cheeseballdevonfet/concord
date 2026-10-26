import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type {
  MatchResult, PayoutDetail, ReconItem, ReconStanding, ReconUploadResponse,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { useAuth } from '../../api/auth';
import { cycleLabelLong } from '../../lib/cycles';
import { dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { matchesQuery } from '../../lib/rowSearch';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { PayoutDrawer } from '../master-payout/PayoutDrawer';
import { ImportPanel } from './ImportPanel';
import { importSummary } from './importSummary';
import { StatementTracker } from './StatementTracker';
import { StatementUploads } from './StatementUploads';
import { NoStatementPanel } from './NoStatementPanel';
import { ReconTable } from './ReconTable';
import { HoldQueue } from './HoldQueue';
import './reconcile.css';

type Filter = 'all' | MatchResult;

// Reconciliation screen (spec screen 6 / M4) - the THIRD write-from-UI area
// (import RUNS a reconciliation; release CLEARS a hold). It makes the mismatches
// + holds that Master Payout and the Dashboard SURFACE actually get created (an
// import) and cleared (a release). Built IN-SYSTEM from the frozen Meadow tokens
// (no prototype existed); the drawer reuses the SHARED PayoutDrawer via
// /api/payouts/<id>/. No seam touched: recon reads CommissionRecord and computes
// RECON deltas only (never a payout - engine.py byte-identical); nothing is sent
// (the M8 notify hook is left untouched); dev data is synthetic. NO SILENT WRONG
// PAYOUT: a mismatch / not-found is LOUD + routes to a hold; a released figure
// never reads as silently payable.
export function Reconcile() {
  const { cycle } = useOutletContext<ShellContext>();
  const { state } = useAuth();
  // s71: the MIS-import gate is SERVER-SENT (recon.can_upload_mis on the run
  // list) - the ledger can_edit pattern. Default false so a not-yet-loaded
  // screen never offers an act the server would refuse.
  const [canUpload, setCanUpload] = useState(false);

  // Release gate MIRRORS the server single-source recon.RELEASE_ROLES
  // (Finance / Admin); the server re-enforces every release (a wrong role is a
  // LOUD 403), so a stale UI can never actually clear a hold.
  const role = state.status === 'authed' ? state.user.role : null;
  const canRelease = role === 'FINANCE' || role === 'ADMIN';

  const [run, setRun] = useState<ReconStanding | null>(null);
  const [runLoading, setRunLoading] = useState(true);
  const [runError, setRunError] = useState<string | null>(null);
  const [holds, setHolds] = useState<ReconItem[] | null>(null);
  const [holdsError, setHoldsError] = useState<string | null>(null);
  const [gstPct, setGstPct] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>('all');
  // SEARCH-1: search + insurer filter over the standing table (a row view -
  // the counts above stay whole-cycle).
  const [query, setQuery] = useState('');
  const [fInsurer, setFInsurer] = useState('');
  const [flash, setFlash] = useState<string | null>(null);
  // STMT-COLS-1: an import with unread rows flashes as a problem.
  const [flashWarn, setFlashWarn] = useState(false);
  const [reloadTick, setReloadTick] = useState(0);
  // STMT-TRACKER-1: a Pending cell's "Upload statement" hands its layout here.
  const [pick, setPick] = useState<{ layout: string; tick: number } | null>(null);
  // STMT-ROWS-VIEW-1: the tracker's "Open the upload" opens that upload's drawer.
  const [openRunId, setOpenRunId] = useState<number | null>(null);
  const clearOpenRun = useCallback(() => setOpenRunId(null), []);

  // Drawer: the open record + a per-id detail cache (avoid refetch on re-open).
  const [openId, setOpenId] = useState<number | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detail, setDetail] = useState<PayoutDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const detailCache = useRef<Map<number, PayoutDetail>>(new Map());

  // A cycle switch re-scopes the run view + clears transient UI (the hold queue
  // is cross-cycle, so it is NOT reset here - it reloads with the fetch below).
  useEffect(() => {
    setFilter('all');
    setQuery('');
    setFInsurer('');
    setFlash(null);
    setDrawerOpen(false);
    setOpenId(null);
    setDetail(null);
    setDetailError(null);
    detailCache.current.clear();
  }, [cycle]);

  // Fetch the cycle's STANDING verdicts (every record's latest item across all
  // runs - RECON-VIEW-1: per-insurer runs make the latest run one insurer's
  // slice) + the cross-cycle hold queue +
  // the cycle's GST% (the drawer chain annotates it). Re-runs on a cycle change
  // or after an import / release (reloadTick).
  useEffect(() => {
    let alive = true;
    setRunLoading(true);
    setRunError(null);
    api.getReconRuns(cycle)
      .then((list) => {
        if (!alive) return undefined;
        // s71: the server sends the import capability (recon.MIS_UPLOAD_ROLES)
        // - the panel mirrors it and never redeclares the role list.
        setCanUpload(list.can_upload);
        if (list.results.length === 0) { setRun(null); setRunLoading(false); return undefined; }
        return api.getReconStanding(cycle).then((d) => {
          if (alive) { setRun(d); setRunLoading(false); }
        });
      })
      .catch((e) => {
        if (alive) {
          setRunError(e instanceof ApiError ? e.message
            : 'Failed to load this cycle\'s reconciliation.');
          setRunLoading(false);
        }
      });

    setHoldsError(null);
    api.getHoldQueue()
      .then((h) => { if (alive) setHolds(h); })
      .catch((e) => {
        if (alive) {
          setHoldsError(e instanceof ApiError ? e.message
            : 'Failed to load the payout-hold queue.');
        }
      });

    api.getConfig(cycle)
      .then((c) => { if (alive) setGstPct(c.gst_pct); })
      .catch(() => { if (alive) setGstPct(null); });

    return () => { alive = false; };
  }, [cycle, reloadTick]);

  const onImported = useCallback((resp: ReconUploadResponse) => {
    // A re-import re-reconciles the cycle, so every cached drawer detail
    // (display_status / reconciliation summary / audit) is now stale - drop the
    // cache so a re-opened row refetches fresh provenance, never a pre-import
    // snapshot that contradicts the reloaded table (explainability integrity).
    detailCache.current.clear();
    const summary = importSummary(resp);
    setFlash(summary.text);
    setFlashWarn(summary.tone === 'warn');
    setReloadTick((t) => t + 1);
  }, []);

  const onNoStatement = useCallback((resp: ReconUploadResponse) => {
    detailCache.current.clear();
    const n = resp.report.on_hold;
    setFlashWarn(false);
    setFlash(`Recorded ${resp.original_filename} ${G.middot} ${n} record`
      + `${n === 1 ? '' : 's'} on hold ${G.middot} release `
      + `${n === 1 ? 'it' : 'them'} below to pay `
      + 'without the statement.');
    setReloadTick((t) => t + 1);
  }, []);

  const onRelease = useCallback(async (id: number, note: string) => {
    // Throws on failure (a wrong-role 403 / not-open 400) - the HoldRow surfaces
    // it LOUD. On success the refetch drops the item from the OPEN queue and the
    // run table shows it as released (keyed on hold_state, not payout_hold).
    await api.releaseHold(id, note);
    // A release flips the record's composite status + audit trail, so its cached
    // drawer detail is now stale - drop the cache so a re-opened row refetches a
    // cleared/released provenance, never a pre-release "On Hold" snapshot.
    detailCache.current.clear();
    setFlashWarn(false);
    setFlash('Hold released '
      + `${G.middot} the record is cleared for payout and has left the queue.`);
    setReloadTick((t) => t + 1);
  }, []);

  // U-4(iii): release several holds at once. Applied through the SAME per-item
  // endpoint (the server re-enforces role + open-state each time); a refused
  // record is collected with its reason and reported by the queue, never
  // silently dropped. One refetch after the batch reloads the OPEN queue + run.
  const onBulkRelease = useCallback(
    async (ids: number[], note: string): Promise<{ ok: number; failures: string[] }> => {
      const byId = new Map((holds ?? []).map((h) => [h.id, h.policy_no]));
      let ok = 0;
      const failures: string[] = [];
      for (const id of ids) {
        try {
          await api.releaseHold(id, note);
          ok += 1;
        } catch (e) {
          failures.push(`${byId.get(id) ?? id}: `
            + (e instanceof ApiError ? e.message : 'failed'));
        }
      }
      detailCache.current.clear();
      setFlashWarn(false);
      setFlash(ok > 0
        ? `${ok} hold${ok === 1 ? '' : 's'} released ${G.middot} cleared for `
          + 'payout and left the queue.'
        : 'No holds were released.');
      setReloadTick((t) => t + 1);
      return { ok, failures };
    }, [holds]);

  const openRow = useCallback((recordId: number) => {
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

  const counts = run?.item_counts;
  const rows = useMemo(() => run?.items ?? [], [run]);
  const insurers = useMemo(
    () => [...new Set(rows.map((r) => r.insurer))].sort(), [rows]);
  const filtered = filter !== 'all' || query.trim() !== '' || fInsurer !== '';
  const visible = useMemo(
    () => rows.filter((r) => (filter === 'all' || r.match_result === filter)
      && (fInsurer === '' || r.insurer === fInsurer)
      && matchesQuery(query, [r.policy_no, r.partner, r.insurer])),
    [rows, filter, query, fInsurer]);
  const allClear = !!counts && counts.total > 0
    && counts.MISMATCH === 0 && counts.NOT_FOUND === 0 && counts.on_hold === 0;

  const segments = [
    { key: 'all', label: 'All', count: counts?.total ?? 0 },
    { key: 'MATCHED', label: 'Matched', count: counts?.MATCHED ?? 0 },
    { key: 'MISMATCH', label: 'Mismatch', count: counts?.MISMATCH ?? 0 },
    // DR-1: NOT_FOUND presents as the softer 'Pending' (awaiting insurer).
    { key: 'NOT_FOUND', label: 'Pending', count: counts?.NOT_FOUND ?? 0 },
  ];

  const runStatusLine = run
    ? `${run.item_counts.total} record`
      + `${run.item_counts.total === 1 ? '' : 's'} checked `
      + `${G.middot} ${run.runs} run${run.runs === 1 ? '' : 's'}`
      + (run.last_run_at ? ` ${G.middot} last ${dateTimeShort(run.last_run_at)}` : '')
    : `No reconciliation run for ${cycleLabelLong(cycle)} yet`;

  return (
    <div className="rc-screen">
      {/* header */}
      <div className="rc-head">
        <div className="rc-head-title">Reconciliation {G.middot} {cycleLabelLong(cycle)}</div>
        <div className="rc-head-sub">{runStatusLine}</div>
      </div>

      {flash ? (
        <div className={'rc-flash' + (flashWarn ? ' warn' : '')}
          role={flashWarn ? 'alert' : 'status'}>
          <span className="rc-flash-glyph" aria-hidden="true">
            {flashWarn ? G.triangle : G.check}
          </span>
          {flash}
        </div>
      ) : null}

      <StatementTracker cycle={cycle} reloadTick={reloadTick}
        onUpload={(layout) => setPick((p) => ({ layout, tick: (p?.tick ?? 0) + 1 }))}
        onOpenUpload={setOpenRunId} />

      <ImportPanel cycle={cycle} onImported={onImported}
        canUpload={canUpload} pick={pick} />

      <NoStatementPanel cycle={cycle} reloadTick={reloadTick}
        onRecorded={onNoStatement} />

      <StatementUploads cycle={cycle} reloadTick={reloadTick}
        openRunId={openRunId} onOpenHandled={clearOpenRun}
        onWithdrawn={(text) => {
          detailCache.current.clear();
          setFlashWarn(false);
          setFlash(text);
          setReloadTick((t) => t + 1);
        }}
        onOpenRecord={openRow} />

      {/* reconciliation table */}
      <section className="rc-section" aria-label="Reconciliation table">
        <div className="rc-section-head">
          <span className="rc-section-title">Reconciliation table</span>
          {run ? (
            <span className="rc-section-meta">
              {cycleLabelLong(cycle)} {G.middot} each record&apos;s latest result
            </span>
          ) : null}
        </div>

        {runLoading ? (
          <div className="state" aria-busy="true">
            <div className="state-title">Loading reconciliation...</div>
            <div className="state-text">Fetching this cycle&apos;s results.</div>
          </div>
        ) : runError ? (
          <div className="state state-error" role="alert">
            <div className="state-title">Could not load the reconciliation</div>
            <div className="state-text">{runError}</div>
          </div>
        ) : !run ? (
          <div className="state">
            <div className="state-title">
              No reconciliation run for {cycleLabelLong(cycle)} yet
            </div>
            <div className="state-text">
              Import an insurer MIS above to reconcile this cycle&apos;s payables
              against the insurer&apos;s reported premium and commission.
            </div>
          </div>
        ) : (
          <>
            {allClear ? (
              <div className="rc-allclear" role="status">
                <span className="rc-allclear-glyph" aria-hidden="true">{G.check}</span>
                All {counts?.total} record{counts?.total === 1 ? '' : 's'} reconciled
                {' '}{G.middot} no mismatches, nothing on hold.
              </div>
            ) : null}

            <div className="rc-toolbar">
              <SegmentedFilter
                segments={segments}
                active={filter}
                onChange={(k) => setFilter(k as Filter)}
                label="Filter reconciliation rows by result"
                segWidth={112}
              />
              <input
                type="search"
                className="tool-search"
                placeholder="Search policy no. / partner / insurer..."
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                aria-label="Search reconciliation rows"
              />
              <select className="tool-select" value={fInsurer}
                onChange={(e) => setFInsurer(e.target.value)}
                aria-label="Filter by insurer">
                <option value="">Insurer: all</option>
                {insurers.map((i) => (
                  <option key={i} value={i}>{i}</option>
                ))}
              </select>
            </div>

            {visible.length === 0 ? (
              <div className="state">
                <div className="state-title">
                  {filtered ? 'No matching rows' : 'No rows'}
                </div>
                <div className="state-text">
                  Nothing matches {query.trim()
                    ? <>{G.quoteL}{query.trim()}{G.quoteR} and the filters</>
                    : 'these filters'} for {cycleLabelLong(cycle)}.{' '}
                  <button
                    type="button"
                    className="btn btn-secondary"
                    style={{ marginTop: 10 }}
                    onClick={() => { setFilter('all'); setQuery(''); setFInsurer(''); }}
                  >
                    Clear search &amp; filters
                  </button>
                </div>
              </div>
            ) : (
              <ReconTable rows={visible} onOpen={openRow} />
            )}

            <div className="rc-footer">
              <span>
                Showing {visible.length} of {counts?.total ?? rows.length} records
                {' '}{G.middot} click any row to see how it was reconciled
              </span>
              <span className="mono">
                Matched {counts?.MATCHED ?? 0} {G.middot} Mismatch {counts?.MISMATCH ?? 0}
                {' '}{G.middot} Pending {counts?.NOT_FOUND ?? 0}
              </span>
            </div>
          </>
        )}
      </section>

      {/* cross-cycle hold / carry-forward queue */}
      <section className="rc-section" aria-label="Pending payout holds">
        <div className="rc-section-head">
          <span className="rc-section-title">Pending payout holds</span>
          <span className="rc-section-meta">
            Cross-cycle {G.middot} carried forward until released
            {holds ? ` ${G.middot} ${holds.length} open` : ''}
          </span>
        </div>

        {holdsError ? (
          <div className="state state-error" role="alert">
            <div className="state-title">Could not load the hold queue</div>
            <div className="state-text">{holdsError}</div>
          </div>
        ) : holds === null ? (
          <div className="state" aria-busy="true">
            <div className="state-title">Loading holds...</div>
          </div>
        ) : holds.length === 0 ? (
          <div className="state">
            <div className="state-title">No open payout holds</div>
            <div className="state-text">
              Every reconciled record is cleared. A mismatch or not-found result
              routes a record here, where {canRelease ? 'you' : 'Finance / Admin'}
              {' '}can release it for payout.
            </div>
          </div>
        ) : (
          <HoldQueue
            items={holds}
            canRelease={canRelease}
            onRelease={onRelease}
            onBulkRelease={onBulkRelease}
          />
        )}
      </section>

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
