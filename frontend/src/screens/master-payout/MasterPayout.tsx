import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useOutletContext, useSearchParams } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type {
  CalcConfig, PayoutDetail, PayoutListResponse,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { matchesQuery } from '../../lib/rowSearch';
import { cycleLongLabel } from '../../lib/recoveryLogic';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { saveBlob } from '../../lib/download';
import {
  EXPORT_TITLE, exportFailure, masterExportFilename,
} from './exportLogic';
import { PayoutTable } from './PayoutTable';
import { PayoutDrawer } from './PayoutDrawer';
import type { RunFlash } from './runLogic';
import type { RecoveryRow } from '../../api/types';
import { confirmSentence, runFlash, emptySheetNextStep } from './runLogic';
import type { SubmitSkip } from './submitLogic';
import {
  progressLabel, selectAllLabel, submitConfirmSentence, submitOutcome,
  submitPlan,
} from './submitLogic';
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
  // SEARCH-1: per-screen search + the Product/Partner/Insurer filters (the
  // three dead placeholder pills, made real). All four are row VIEWS over
  // the loaded sheet - counts and totals stay whole-cycle.
  const [query, setQuery] = useState('');
  const [fProduct, setFProduct] = useState('');
  const [fPartner, setFPartner] = useState('');
  const [fInsurer, setFInsurer] = useState('');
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
  const [bulkWarn, setBulkWarn] = useState(false);
  // s71: "n of N" while a sequential bulk loop runs. A frozen button with no
  // progress is how someone reloads mid-run and half-approves a cycle.
  const [bulkProgress, setBulkProgress] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  // EXPORT-MP-1: the month's sheet as the server builds it for Reports.
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);
  const exportSheet = useCallback(() => {
    if (exporting) return;
    setExporting(true);
    setExportError(null);
    api.exportMasterPayout(cycle)
      .then((blob) => saveBlob(blob, masterExportFilename(cycle)))
      .catch((e) => setExportError(
        exportFailure(e instanceof ApiError ? e.message : null)))
      .finally(() => setExporting(false));
  }, [exporting, cycle]);

  // s71 LAUNCH-BLOCKERS: SEND FOR APPROVAL. The chain could never receive
  // anything - the route and the service existed, no screen called them. The
  // confirm modal shows the eligible count AND the skip list, always.
  const [submitOpen, setSubmitOpen] = useState(false);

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
    setBulkProgress(null);
    setSubmitOpen(false);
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

  // s71: the bulk OUTCOME line is cleared on a CYCLE change only - never by
  // the reload a bulk action itself triggers. Found in the s71 browser pass:
  // the load effect above runs on [cycle, reloadTick], so clearing bulkMsg
  // there wiped "2 of 13 sent ... Refused - X: why" the instant the table
  // came back. The per-record refusals ARE the point of that line; the run
  // flash was already kept out of the effect for exactly this reason.
  useEffect(() => {
    setBulkMsg(null);
    setBulkWarn(false);
    // A cycle switch re-scopes the sheet: a search/filter for last cycle's
    // rows must not silently empty the new one.
    setQuery('');
    setFProduct('');
    setFPartner('');
    setFInsurer('');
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

  // REC-1: a cancellation recorded from the drawer. The record is re-read
  // (it now reads HOLD, or a recovery is open), the sheet is re-fetched,
  // and the outcome is said in the run-flash slot - which survives the
  // reload it triggers (see the effect above).
  const onCancellationRecorded = useCallback((id: number, row: RecoveryRow) => {
    detailCache.current.delete(id);
    setRunFlashMsg(row.status === 'NOTHING_PAID'
      ? { tone: 'warn', text: `Cancellation recorded ${G.dash} record held. `
          + 'The record now reads HOLD, with the cancellation as its reason.' }
      : { tone: 'ok', text: `Recovery opened ${G.dash} ${formatMoney(row.net_payable)} `
          + `nets against the partner's next payout from ${cycleLongLabel(row.recovery_cycle)}.` });
    // Re-fetch the sheet IN PLACE (not through reloadTick, whose effect
    // resets the drawer) so the re-opened record stays on screen with its
    // new state - the mockup's "the index and the drawer are re-read".
    api.getPayouts(cycle).then((d) => setData(d)).catch(() => undefined);
    openRow(id);
  }, [openRow, cycle]);

  // HOLD-CONFIRM-1: a nil / an OD base confirmed from the drawer; the record
  // is re-read (its options are gone) and the next step is said in the
  // run-flash slot. REL-DRAWER-1: a hold released or a record sent for
  // approval from the drawer changes its row status, so the sheet is
  // re-read IN PLACE too (as after a cancellation) - never left stale.
  const onHoldConfirmed = useCallback((id: number, message: string) => {
    detailCache.current.delete(id);
    setRunFlashMsg({ tone: 'ok', text: message });
    api.getPayouts(cycle).then((d) => setData(d)).catch(() => undefined);
    openRow(id);
  }, [openRow, cycle]);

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
    setBulkWarn(false);
    const byId = new Map(data.results.map((r) => [r.id, r.policy_no]));
    // s71: walk the SHEET's order, not the click order, and only over rows
    // this payload actually carries (the selection is pruned to the visible
    // rows above, so this is the same set - stated here so the two bulk
    // actions are provably operating on the same records).
    const ids = data.results.filter((r) => selected.has(r.id)).map((r) => r.id);
    let ok = 0;
    const failures: SubmitSkip[] = [];
    for (const [i, id] of ids.entries()) {
      setBulkProgress(progressLabel(i, ids.length));
      try {
        await api.decideApproval(id, action, bulkNote.trim());
        ok += 1;
      } catch (e) {
        failures.push({
          policy_no: String(byId.get(id) ?? id),
          reason: e instanceof ApiError ? e.message : 'failed',
        });
      }
    }
    const verb = action === 'APPROVE' ? 'approved' : 'sent back';
    // s71: each refusal on its own line, quoted verbatim - the old single
    // run-on paragraph was unreadable exactly when it mattered most.
    setBulkMsg(`${ok} of ${ids.length} ${verb}.`
      + (failures.length
        ? ` Refused - ${failures
          .map((f) => `${f.policy_no}: ${f.reason}`).join(' | ')}`
        : ''));
    setBulkWarn(failures.length > 0);
    setSelected(new Set());
    setBulkNote('');
    setBulkProgress(null);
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
  // s71: server-sent (approvals.can_act at the FIRST chain step). The screen
  // mirrors it; the submit endpoint stays the enforcement point.
  const canSubmit = data?.can_submit ?? false;
  // The dropdowns offer what the loaded sheet actually contains.
  const options = useMemo(() => ({
    products: [...new Set(rows.map((r) => r.product_label))].sort(),
    partners: [...new Set(rows.map((r) => r.partner))].sort(),
    insurers: [...new Set(rows.map((r) => r.insurer))].sort(),
  }), [rows]);
  const filtered = filter !== 'all' || query.trim() !== ''
    || fProduct !== '' || fPartner !== '' || fInsurer !== '';
  const clearFilters = useCallback(() => {
    setFilter('all');
    setQuery('');
    setFProduct('');
    setFPartner('');
    setFInsurer('');
  }, []);
  const visible = useMemo(
    () => rows.filter((r) => (filter === 'all' || r.display_status === filter)
      && (fProduct === '' || r.product_label === fProduct)
      && (fPartner === '' || r.partner === fPartner)
      && (fInsurer === '' || r.insurer === fInsurer)
      && matchesQuery(query, [r.policy_no, r.partner, r.insurer, r.segment])),
    [rows, filter, query, fProduct, fPartner, fInsurer]);

  // s71 (found in the adversarial review of this sprint): A SELECTION MUST
  // NEVER OUTLIVE THE ROWS THAT MADE IT. Nothing used to prune it on a filter
  // change, so select-all under "All" then switching to "Reconciled" left rows
  // selected but off-screen - and submitPlan only walks the VISIBLE rows, so
  // those fell out of BOTH the eligible list AND the skip list and the outcome
  // line reported a clean success for a partial send. Worse, the two bulk bars
  // disagreed: Send-for-approval acted on the visible subset while
  // Approve/Send-back acted on the whole stale set, i.e. on records the
  // operator could no longer see. Pruning to what is on screen makes the count
  // truthful and both actions mean the same thing.
  useEffect(() => {
    setSelected((prev) => {
      if (prev.size === 0) return prev;
      const onScreen = new Set(visible.map((r) => r.id));
      const next = new Set(Array.from(prev).filter((id) => onScreen.has(id)));
      return next.size === prev.size ? prev : next;
    });
  }, [visible]);

  // s71: select-all over the VISIBLE (filtered) rows ONLY. Sweeping in rows
  // the operator cannot see is a wrong-payout shape; the label says so too.
  const toggleAll = useCallback(() => {
    setSelected((prev) => {
      const allPicked = visible.length > 0
        && visible.every((r) => prev.has(r.id));
      const next = new Set(prev);
      for (const r of visible) {
        if (allPicked) next.delete(r.id); else next.add(r.id);
      }
      return next;
    });
  }, [visible]);

  // s71: the plan is derived ONCE (pure), so the confirm modal, the button
  // count and the outcome line can never disagree about what will be sent.
  const plan = useMemo(() => submitPlan(visible, selected),
    [visible, selected]);

  const sendForApproval = useCallback(async () => {
    if (bulkBusy || plan.eligible.length === 0) return;
    setBulkBusy(true);
    setBulkMsg(null);
    setBulkWarn(false);
    const targets = plan.eligible;
    let ok = 0;
    const failures: SubmitSkip[] = [];
    for (const [i, row] of targets.entries()) {
      setBulkProgress(progressLabel(i, targets.length));
      try {
        await api.submitApproval(row.id);
        ok += 1;
      } catch (e) {
        // The server's own refusal text, verbatim - never a UI paraphrase.
        failures.push({
          policy_no: row.policy_no,
          reason: e instanceof ApiError ? e.message : 'failed',
        });
      }
    }
    const outcome = submitOutcome(ok, targets.length, failures, plan.skipped);
    setBulkMsg(outcome.text);
    setBulkWarn(outcome.tone === 'warn');
    setSubmitOpen(false);
    setSelected(new Set());
    setBulkProgress(null);
    setBulkBusy(false);
    detailCache.current.clear();
    setReloadTick((t) => t + 1);
  }, [bulkBusy, plan]);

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

  // s71: the send-for-approval confirm. It ALWAYS shows the skip list - a
  // hidden skip is how someone believes they sent forty and sent thirty-one.
  const submitModal = submitOpen ? (
    <div className="ur-modal-backdrop" role="presentation"
      onClick={() => (bulkBusy ? null : setSubmitOpen(false))}>
      <div className="ur-modal" role="dialog" aria-modal="true"
        aria-label="Send for approval"
        onClick={(e) => e.stopPropagation()}>
        <div className="ur-modal-title">
          Send {plan.eligible.length} for approval
        </div>
        <div className="ur-modal-warn">
          <span className="ur-modal-warn-glyph" aria-hidden="true">
            {G.doubleBar}
          </span>
          <div className="ur-modal-warn-text">
            {submitConfirmSentence(plan.eligible.length)}
          </div>
        </div>
        {plan.skipped.length ? (
          <div className="mp-skiplist">
            <div className="mp-skiplist-title">
              {plan.skipped.length} selected record
              {plan.skipped.length === 1 ? '' : 's'} will NOT be sent
            </div>
            <ul className="mp-skiplist-items">
              {plan.skipped.map((s) => (
                <li key={s.policy_no}>
                  <span className="mono">{s.policy_no}</span> {G.dash} {s.reason}
                </li>
              ))}
            </ul>
          </div>
        ) : null}
        <div className="ur-modal-actions">
          <button type="button" className="btn btn-secondary ur-btn-sm"
            onClick={() => setSubmitOpen(false)} disabled={bulkBusy}>
            Cancel
          </button>
          <button type="button" className="btn btn-primary ur-btn-sm"
            onClick={() => void sendForApproval()}
            disabled={bulkBusy || plan.eligible.length === 0}>
            {bulkBusy
              ? (bulkProgress ?? 'Sending...')
              : `Send ${plan.eligible.length}`}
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
            Nothing has been ingested and calculated for {cycle} yet.{' '}
            {emptySheetNextStep(canRunCalc)}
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
          cycle={cycle}
          onClose={closeDrawer}
          onCancellationRecorded={onCancellationRecorded}
          onHoldConfirmed={onHoldConfirmed}
        />
      </div>
    );
  }

  return (
    <div>
      {runFlashNode}
      {runModal}
      {submitModal}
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
          <input
            type="search"
            className="tool-search"
            placeholder="Search policy no. / partner / insurer..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search payout rows"
          />
          <select className="tool-select" value={fProduct}
            onChange={(e) => setFProduct(e.target.value)}
            aria-label="Filter by product">
            <option value="">Product: all</option>
            {options.products.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
          <select className="tool-select" value={fPartner}
            onChange={(e) => setFPartner(e.target.value)}
            aria-label="Filter by partner">
            <option value="">Partner: all</option>
            {options.partners.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
          <select className="tool-select" value={fInsurer}
            onChange={(e) => setFInsurer(e.target.value)}
            aria-label="Filter by insurer">
            <option value="">Insurer: all</option>
            {options.insurers.map((p) => (
              <option key={p} value={p}>{p}</option>
            ))}
          </select>
          <span className="toolbar-divider" aria-hidden="true" />
          {runButton}
          <button className="btn btn-toolbar" onClick={exportSheet}
            disabled={exporting} aria-busy={exporting} title={EXPORT_TITLE}>
            {exporting ? 'Exporting' + G.ellipsis : 'Export'}
          </button>
        </div>
      </div>

      {exportError ? (
        <div className="mp-bulkmsg warn" role="alert">
          <span aria-hidden="true">{G.doubleBar}</span>{' '}{exportError}
        </div>
      ) : null}

      {/* bulk outcome line (per-record truth: approved N, skipped M + why).
          s71: amber whenever ANYTHING was refused - a partial bulk is not a
          success, and the dress must match the words. */}
      {bulkMsg ? (
        <div className={'mp-bulkmsg' + (bulkWarn ? ' warn' : '')}
          role={bulkWarn ? 'alert' : 'status'}>
          <span aria-hidden="true">{bulkWarn ? G.doubleBar : G.check}</span>{' '}
          {bulkMsg}
        </div>
      ) : null}

      {/* bulk-action bar (U-4(ii)): Approve / Send back act through the
          per-record decide endpoint (server re-enforces role + step each
          time); Put on hold / Assign have NO backend action - honest
          disabled affordances, never dead buttons that pretend. */}
      {selected.size > 0 ? (
        <div className="mp-bulkbar" role="region" aria-label="Bulk actions">
          <span className="mp-bulk-count">
            {selected.size} selected
            {bulkProgress ? (
              <span className="mp-bulk-progress" role="status">
                {' '}{G.middot} {bulkProgress}
              </span>
            ) : null}
          </span>
          <span className="mp-bulk-divide" aria-hidden="true" />
          <div className="mp-bulk-actions">
            {/* s71: SEND FOR APPROVAL - the act that was missing entirely.
                Shown only when the server says this role may act at the
                first chain step; other roles get the note below. */}
            {canSubmit ? (
              <button
                type="button"
                className="btn btn-primary"
                disabled={bulkBusy || plan.eligible.length === 0}
                title={plan.eligible.length === 0
                  ? 'None of the selected records can enter the chain'
                  : 'Send the eligible selection into the approval chain'}
                onClick={() => setSubmitOpen(true)}
              >
                Send {plan.eligible.length} for approval
              </button>
            ) : null}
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
            {canSubmit ? '' : 'Sending for approval is Operations / Admin '
              + `${G.middot} `}
            Each decision is applied per record {G.middot} refused records are
            listed with why {G.middot} nothing is ever sent externally.
          </span>
        </div>
      ) : null}

      {/* table */}
      {visible.length === 0 ? (
        <div className="state">
          <div className="state-title">
            {filtered ? 'No matching records' : 'No records'}
          </div>
          <div className="state-text">
            Nothing matches {query.trim()
              ? <>{G.quoteL}{query.trim()}{G.quoteR} and the filters</>
              : 'these filters'} for {cycle}.{' '}
            <button
              type="button"
              className="btn btn-secondary"
              style={{ marginTop: 10 }}
              onClick={clearFilters}
            >
              Clear search &amp; filters
            </button>
          </div>
        </div>
      ) : (
        <PayoutTable
          rows={visible}
          selected={selected}
          onOpen={openRow}
          onToggle={toggleSelect}
          selectAllLabel={selectAllLabel(visible.length, rows.length)}
          onToggleAll={toggleAll}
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
        cycle={cycle}
        onClose={closeDrawer}
        onCancellationRecorded={onCancellationRecorded}
        onHoldConfirmed={onHoldConfirmed}
      />
    </div>
  );
}
