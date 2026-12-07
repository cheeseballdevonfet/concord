import { useCallback, useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type {
  IngestionBatch, IngestionBatchDetail, IngestionRow, IngestionRowStatus,
  IngestionUploadResult, InsurerOption, PartnerCreateBody, PartnerRow,
  RelistedRow, SourceTemplate,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { cycleLabelLong } from '../../lib/cycles';
import { dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { UploadPanel } from './UploadPanel';
import { UploadLayouts } from './UploadLayouts';
import { RowsTable } from './RowsTable';
import { IN_HOUSE_META, ROW_STATUS_META } from './rowStatusMeta';
import {
  canResolve, insurerOptions, partnerOptions, recheckFlash, recheckState,
} from './closureResolveLogic';
import { monthWarning, wrongMonthFlash } from './monthCheckLogic';
import { withdrawFlash, withdrawState } from './withdrawLogic';
import { distinctFlash, relistedByRow } from './distinctLogic';
import {
  ConfirmDistinctModal, CreatePartnerModal, MapToExistingModal,
  NewInsurerModal, WithdrawUploadModal,
} from './ResolveModals';
import './closure.css';

// IN-HOUSE-TAG-1: 'IN_HOUSE' is a view of HELD rows the server tagged
// in_house (BeyondSure's own business), not a row status.
type Filter = 'all' | IngestionRowStatus | 'IN_HOUSE';

// The resolve-and-recheck loop's modal state: which act, on which raw
// spelling, with how many staged rows waiting on it.
type ResolveKind =
  | 'map-insurer' | 'new-insurer' | 'map-partner' | 'new-partner';
interface ResolveTarget { kind: ResolveKind; name: string; rows: number }

// Business Closure / Ingestion screen (spec UI_STRUCTURE screen 3 / M1) -
// the front door for the month's data. Upload a closure workbook -> the
// staging/validation panel (valid / duplicate / error / held counts +
// grouped issues that explain the fix) -> the staged-rows table -> an
// explicit Consolidate action that promotes VALID rows to policies. LOOK
// from the frozen Meadow tokens (no prototype existed - same as
// Reconciliation); CONTENT from the spec + the built M1 backend. NO SILENT
// WRONG PAYOUT at the front door: a broken/ambiguous row is ERRORed or
// HELD with a stated reason, never coerced; connected sources (portal
// feed / lead sheet) render scope-honest as NOT YET CONNECTED (OQ-3) -
// no fabricated last-sync. No seam touched: ingestion never computes
// money; engine.py is not imported.
export function Closure() {
  const { cycle } = useOutletContext<ShellContext>();
  const [templates, setTemplates] = useState<SourceTemplate[]>([]);
  const [batches, setBatches] = useState<IngestionBatch[] | null>(null);
  const [listError, setListError] = useState<string | null>(null);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [detail, setDetail] = useState<IngestionBatchDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>('all');
  // The post-upload flash carries its own TONE. It used to be unconditionally
  // ok-toned, so a 384-row upload that yielded nothing announced itself with a
  // green tick (2026-07-30 incident). The tone now follows the outcome.
  // offerRecheck: a resolve-success flash also offers the EXPLICIT Re-check
  // act (never fired automatically - Ops may resolve five names first).
  const [flash, setFlash] = useState<
    { text: string; tone: 'ok' | 'warn'; offerRecheck?: boolean } | null>(null);
  const [consolidating, setConsolidating] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  // Resolve-and-recheck loop state. The option lists load when their picker
  // opens (fresh after any create); null = still loading.
  const [resolveTarget, setResolveTarget] = useState<ResolveTarget | null>(null);
  const [resolveBusy, setResolveBusy] = useState(false);
  const [resolveError, setResolveError] = useState<string | null>(null);
  const [insurerList, setInsurerList] = useState<InsurerOption[] | null>(null);
  const [partnerList, setPartnerList] = useState<PartnerRow[] | null>(null);
  const [rechecking, setRechecking] = useState(false);
  // UPLOAD-WITHDRAW-1: the withdraw dialog (Finance / Admin; the server
  // says whether it may go and what stops it).
  const [withdrawOpen, setWithdrawOpen] = useState(false);
  const [withdrawBusy, setWithdrawBusy] = useState(false);
  const [withdrawError, setWithdrawError] = useState<string | null>(null);
  // RELIST-CONFIRM-1: the "two different policies" dialog, on one held row.
  const [distinctTarget, setDistinctTarget] = useState<RelistedRow | null>(null);
  const [distinctBusy, setDistinctBusy] = useState(false);
  const [distinctError, setDistinctError] = useState<string | null>(null);
  const [recheckError, setRecheckError] = useState<string | null>(null);

  // Cycle switch re-scopes everything.
  useEffect(() => {
    setBatches(null);
    setSelectedId(null);
    setDetail(null);
    setFilter('all');
    setFlash(null);
    setActionError(null);
    setResolveTarget(null);
    setResolveError(null);
    setRecheckError(null);
  }, [cycle]);

  useEffect(() => {
    let alive = true;
    api.getIngestionTemplates()
      .then((t) => { if (alive) setTemplates(t); })
      .catch(() => { if (alive) setTemplates([]); });
    return () => { alive = false; };
  }, []);

  // The cycle's batches, newest first; default-select the newest.
  useEffect(() => {
    let alive = true;
    setListError(null);
    api.getIngestionBatches(cycle)
      .then((b) => {
        if (!alive) return;
        setBatches(b);
        setSelectedId((cur) =>
          cur !== null && b.some((x) => x.id === cur)
            ? cur : (b[0]?.id ?? null));
      })
      .catch((e) => {
        if (alive) {
          setListError(e instanceof ApiError ? e.message
            : 'Failed to load this cycle\'s ingestion batches.');
          setBatches([]);
        }
      });
    return () => { alive = false; };
  }, [cycle, reloadTick]);

  // The selected batch's rows.
  useEffect(() => {
    if (selectedId === null) { setDetail(null); return; }
    let alive = true;
    setDetailLoading(true);
    setDetailError(null);
    api.getIngestionBatch(selectedId)
      .then((d) => { if (alive) { setDetail(d); setDetailLoading(false); } })
      .catch((e) => {
        if (alive) {
          setDetailError(e instanceof ApiError ? e.message
            : 'Could not load this batch.');
          setDetailLoading(false);
        }
      });
    return () => { alive = false; };
  }, [selectedId, reloadTick]);

  const onUploaded = useCallback((batch: IngestionUploadResult) => {
    const c = batch.counts;
    const usable = c.VALID + c.CONSOLIDATED;
    const counted =
      `${c.total} row${c.total === 1 ? '' : 's'}: `
      + `${c.VALID} valid, ${c.DUPLICATE} duplicate, ${c.ERROR} error, `
      + `${c.HELD} held.`;
    // UPLOAD-MONTH-GUARD-1: a file in the wrong month says so FIRST, here at
    // the top, before any count.
    const wrongMonth = wrongMonthFlash(
      batch.month_check, batch.cycle_month, batch.original_filename);
    setFlash(wrongMonth ? { tone: 'warn', text: wrongMonth }
      : usable === 0 && c.total > 0
      ? {
        tone: 'warn',
        text: `No usable rows in ${batch.original_filename || 'the workbook'}`
          + ` ${G.middot} ${counted} Nothing can be consolidated until these`
          + ' are resolved.',
      }
      : {
        tone: 'ok',
        text: `Staged ${batch.original_filename || 'the workbook'} `
          + `${G.middot} ${counted}`,
      });
    setSelectedId(batch.id);
    setFilter('all');
    setReloadTick((t) => t + 1);
  }, []);

  const consolidate = useCallback(async () => {
    if (!detail || consolidating) return;
    setConsolidating(true);
    setActionError(null);
    try {
      const resp = await api.consolidateBatch(detail.id);
      setFlash({
        tone: 'ok',
        text: `Consolidated ${resp.consolidated} `
          + `polic${resp.consolidated === 1 ? 'y' : 'ies'} from batch `
          + `#${detail.id} ${G.middot} they are now in the cycle's Master `
          + `Payout calculation scope.`,
      });
      setReloadTick((t) => t + 1);
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message
        : 'Consolidation failed. Reload and try again.');
    } finally {
      setConsolidating(false);
    }
  }, [detail, consolidating]);

  const submitWithdraw = useCallback(async (reason: string) => {
    if (!detail || withdrawBusy) return;
    setWithdrawBusy(true);
    setWithdrawError(null);
    try {
      const gone = await api.retireBatch(detail.id, reason);
      setWithdrawOpen(false);
      setFlash({
        tone: 'ok',
        text: withdrawFlash(gone.original_filename, gone.policies,
          gone.staged_rows, gone.payouts ?? 0),
      });
      setSelectedId(null);
      setDetail(null);
      setReloadTick((t) => t + 1);
    } catch (e) {
      // The server's refusal, verbatim.
      setWithdrawError(e instanceof ApiError ? e.message
        : 'The upload could not be withdrawn. Reload and try again.');
    } finally {
      setWithdrawBusy(false);
    }
  }, [detail, withdrawBusy]);

  const submitDistinct = useCallback(async (reason: string) => {
    if (!distinctTarget || distinctBusy) return;
    setDistinctBusy(true);
    setDistinctError(null);
    try {
      const resp = await api.confirmDistinct(distinctTarget.row_id, reason);
      const { revalidated: _summary, confirmed, ...refreshed } = resp;
      void _summary;
      setDetail(refreshed);
      setBatches((prev) => (prev === null ? prev
        : prev.map((b) => (b.id === refreshed.id ? refreshed : b))));
      setDistinctTarget(null);
      setFlash({
        tone: 'ok',
        text: distinctFlash(confirmed.policy_no, confirmed.source_row_number),
      });
    } catch (e) {
      // The server's refusal, verbatim.
      setDistinctError(e instanceof ApiError ? e.message
        : 'Could not record it. Reload and try again.');
    } finally {
      setDistinctBusy(false);
    }
  }, [distinctTarget, distinctBusy]);

  // ---- the resolve-and-recheck loop ----------------------------------------

  const openResolve = useCallback(
    (kind: ResolveKind, name: string, rowCount: number) => {
      setResolveTarget({ kind, name, rows: rowCount });
      setResolveError(null);
      // A picker loads its master list on open - fresh after any create.
      if (kind === 'map-insurer') {
        setInsurerList(null);
        api.getInsurers()
          .then(setInsurerList)
          .catch((e) => setResolveError(e instanceof ApiError ? e.message
            : 'Could not load the insurer master.'));
      } else if (kind === 'map-partner') {
        setPartnerList(null);
        api.getPartners()
          .then(setPartnerList)
          .catch((e) => setResolveError(e instanceof ApiError ? e.message
            : 'Could not load the partner directory.'));
      }
    }, []);

  const closeResolve = useCallback(() => {
    if (resolveBusy) return;
    setResolveTarget(null);
    setResolveError(null);
  }, [resolveBusy]);

  // A resolve act touches the MASTERS only; the staged rows change on the
  // explicit Re-check, so the success flash offers it.
  const resolveDone = useCallback((text: string) => {
    setResolveTarget(null);
    setResolveError(null);
    setFlash({ tone: 'ok', text, offerRecheck: true });
  }, []);

  const runResolve = useCallback(async (
    act: () => Promise<string>,
    failText: string,
  ) => {
    setResolveBusy(true);
    setResolveError(null);
    try {
      resolveDone(await act());
    } catch (e) {
      // The server's refusal, verbatim - the 400 text is the product speaking.
      setResolveError(e instanceof ApiError ? e.message : failText);
    } finally {
      setResolveBusy(false);
    }
  }, [resolveDone]);

  const submitMapInsurer = useCallback((targetId: number) => {
    if (!resolveTarget) return;
    const spelling = resolveTarget.name;
    void runResolve(async () => {
      await api.addInsurerAlias(targetId, spelling);
      const target = insurerList?.find((i) => i.id === targetId);
      return 'Mapped ' + G.quoteL + spelling + G.quoteR + ' to '
        + (target?.canonical_name ?? 'the insurer') + ' ' + G.middot
        + ' re-check the batch to re-resolve its rows.';
    }, 'The mapping failed. Reload and try again.');
  }, [resolveTarget, insurerList, runResolve]);

  const submitNewInsurer = useCallback((canonicalName: string) => {
    void runResolve(async () => {
      const created = await api.createInsurer(canonicalName);
      return 'Created insurer ' + G.quoteL + created.canonical_name
        + G.quoteR + ' ' + G.middot
        + ' re-check the batch to re-resolve its rows.';
    }, 'Creating the insurer failed. Reload and try again.');
  }, [runResolve]);

  const submitMapPartner = useCallback((targetId: number) => {
    if (!resolveTarget) return;
    const spelling = resolveTarget.name;
    void runResolve(async () => {
      const updated = await api.addAlias(targetId, spelling);
      return 'Mapped ' + G.quoteL + spelling + G.quoteR + ' to '
        + updated.name + ' ' + G.middot
        + ' re-check the batch to re-resolve its rows.';
    }, 'The mapping failed. Reload and try again.');
  }, [resolveTarget, runResolve]);

  const submitCreatePartner = useCallback((body: PartnerCreateBody) => {
    void runResolve(async () => {
      const created = await api.createPartner(body);
      return 'Created partner ' + G.quoteL + created.name + G.quoteR + ' '
        + G.middot + ' re-check the batch to re-resolve its rows.';
    }, 'Creating the partner failed. Reload and try again.');
  }, [runResolve]);

  // The EXPLICIT re-check act (mirrors Consolidate; never automatic). The
  // response IS the refreshed detail - swapped in, not refetched; the batch
  // strip row updates from the same payload.
  const recheck = useCallback(async () => {
    if (!detail || rechecking) return;
    setRechecking(true);
    setRecheckError(null);
    try {
      const resp = await api.revalidateBatch(detail.id);
      const { revalidated, ...refreshed } = resp;
      setDetail(refreshed);
      setBatches((prev) => (prev === null ? prev
        : prev.map((b) => (b.id === refreshed.id ? refreshed : b))));
      setFlash(recheckFlash(revalidated));
    } catch (e) {
      setRecheckError(e instanceof ApiError ? e.message
        : 'Re-check failed. Reload and try again.');
    } finally {
      setRechecking(false);
    }
  }, [detail, rechecking]);

  const rows = useMemo(() => detail?.rows ?? [], [detail]);
  const counts = detail?.counts;
  const inHouseRows = detail?.in_house_rows ?? 0;
  const visible = useMemo(
    () => (filter === 'all' ? rows
      : filter === 'IN_HOUSE' ? rows.filter((r) => r.in_house)
        : rows.filter((r) => r.status === filter && !r.in_house)),
    [rows, filter]);

  // Grouped issues: every non-clean reason with its row numbers (the
  // backend's reason text explains the fix - rendered verbatim). A VALID
  // row can carry a NOTE since s107 follow-on 45 (the same policy number
  // arrived under another partner): it consolidates, and the note is shown
  // here so the operator sees at staging what the run will hold.
  const issueGroups = useMemo(() => {
    const groups = new Map<string, IngestionRow[]>();
    rows.forEach((r) => {
      const noted = r.status === 'VALID' && r.reason !== '';
      // IN-HOUSE-TAG-1: in-house rows need no attention - said once, apart.
      if (r.in_house) return;
      if (r.status !== 'ERROR' && r.status !== 'HELD' && !noted) return;
      const list = groups.get(r.reason) ?? [];
      list.push(r);
      groups.set(r.reason, list);
    });
    return Array.from(groups.entries())
      .map(([reason, list]) => ({ reason, list, status: list[0].status }))
      .sort((a, b) => b.list.length - a.list.length);
  }, [rows]);

  // The onboarding rollup. The SERVER classified which master each held row
  // waits on (ingestion.unresolved_masters); this only words the two lists,
  // and drops a list that is empty so no false "0 unknown" panel appears.
  const unresolvedPanels = useMemo(() => {
    const u = detail?.unresolved;
    if (!u) return [];
    return [
      { key: 'insurers', noun: 'insurer name', master: 'insurer',
        list: u.insurers },
      { key: 'partners', noun: 'partner name', master: 'partner',
        list: u.partners },
    ]
      .filter((p) => p.list.length > 0)
      .map((p) => ({ ...p, rows: p.list.reduce((n, m) => n + m.rows, 0) }));
  }, [detail]);

  const unresolvedRowTotal = useMemo(
    () => unresolvedPanels.reduce((n, p) => n + p.rows, 0),
    [unresolvedPanels]);

  // UPLOAD-MONTH-GUARD-1: the server counted the batch's dates against the
  // month it was uploaded for (and holds every later row); said ONCE here.
  const wState = useMemo(() => withdrawState(detail?.retire), [detail]);
  const relisted = useMemo(() => relistedByRow(detail?.relisted), [detail]);

  const monthWarn = useMemo(
    () => (detail ? monthWarning(detail.month_check, detail.cycle_month)
      : null),
    [detail]);

  const segments = [
    { key: 'all', label: 'All', count: counts?.total ?? 0 },
    { key: 'VALID', label: 'Valid', count: counts?.VALID ?? 0 },
    { key: 'CONSOLIDATED', label: 'Consolidated', count: counts?.CONSOLIDATED ?? 0 },
    { key: 'DUPLICATE', label: 'Duplicates', count: counts?.DUPLICATE ?? 0 },
    { key: 'ERROR', label: 'Errors', count: counts?.ERROR ?? 0 },
    { key: 'HELD', label: 'Held', count: (counts?.HELD ?? 0) - inHouseRows },
    ...(inHouseRows > 0
      ? [{ key: 'IN_HOUSE', label: 'In-house', count: inHouseRows }] : []),
  ];

  // RECHECK-AFTER-1: a consolidated batch can be consolidated again once a
  // re-check has freed rows that never became policies.
  const canConsolidate = !!detail
    && (detail.status === 'VALIDATED' || detail.status === 'CONSOLIDATED')
    && (counts?.VALID ?? 0) > 0;

  // Re-check gating (closureResolveLogic single source): hidden for a role
  // that may not re-validate; blocked-with-reason off the batch status.
  const recheckSt = detail ? recheckState(detail)
    : { kind: 'hidden' as const };

  return (
    <div className="cl-screen">
      <div className="cl-head">
        <div className="cl-head-title">
          Business Closure {G.middot} {cycleLabelLong(cycle)}
        </div>
        <div className="cl-head-sub">
          Bring in the month&apos;s data {G.middot} validate + resolve + de-duplicate
          {' '}{G.middot} consolidate into the cycle&apos;s policy dataset
        </div>
      </div>

      {flash ? (
        <div className={'cl-flash' + (flash.tone === 'warn' ? ' is-warn' : '')}
          role="status">
          <span className="cl-flash-glyph" aria-hidden="true">
            {flash.tone === 'warn' ? G.triangle : G.check}
          </span>
          <span>{flash.text}</span>
          {/* A resolve success OFFERS the explicit re-check act here too -
            * still a human click, never fired automatically. */}
          {flash.offerRecheck && recheckSt.kind === 'ready' ? (
            <button
              type="button"
              className="btn btn-primary cl-flash-btn"
              disabled={rechecking}
              onClick={recheck}
            >
              {rechecking ? 'Re-checking...' : 'Re-check batch'}
            </button>
          ) : null}
        </div>
      ) : null}

      {/* connected sources - scope-honest (OQ-3): only offline upload works */}
      <section className="cl-sources" aria-label="Data sources">
        <div className="cl-source is-active">
          <div className="cl-source-name">Offline Excel upload</div>
          <div className="cl-source-state">
            <span className="cl-dot cl-dot-ok" aria-hidden="true" />
            Active {G.middot} upload below
          </div>
        </div>
        <div className="cl-source">
          <div className="cl-source-name">Insurer portal feed</div>
          <div className="cl-source-state">
            <span className="cl-dot" aria-hidden="true" />
            Not yet connected {G.middot} planned integration
          </div>
        </div>
        <div className="cl-source">
          <div className="cl-source-name">Lead sheet sync</div>
          <div className="cl-source-state">
            <span className="cl-dot" aria-hidden="true" />
            Not yet connected {G.middot} planned integration
          </div>
        </div>
      </section>

      <UploadPanel cycle={cycle} templates={templates} onUploaded={onUploaded} />

      {/* OPERABILITY-1 slice D (OPS-D): what each column MEANS, changed
          as a reviewed act - beside the upload that reads it. */}
      <UploadLayouts />

      {/* batches for this cycle */}
      <section className="cl-section" aria-label="Ingestion batches">
        <div className="cl-section-head">
          <span className="cl-section-title">Batches {G.middot} {cycleLabelLong(cycle)}</span>
          {batches && batches.length > 0 ? (
            <span className="cl-section-meta">
              newest first {G.middot} {batches.length} batch{batches.length === 1 ? '' : 'es'}
            </span>
          ) : null}
        </div>

        {listError ? (
          <div className="state state-error" role="alert">
            <div className="state-title">Could not load the batches</div>
            <div className="state-text">{listError}</div>
          </div>
        ) : batches === null ? (
          <div className="state" aria-busy="true">
            <div className="state-title">Loading batches...</div>
          </div>
        ) : batches.length === 0 ? (
          <div className="state">
            <div className="state-title">
              Nothing ingested for {cycleLabelLong(cycle)} yet
            </div>
            <div className="state-text">
              Upload the month&apos;s closure workbook above to stage and
              validate it. Nothing is created until you consolidate.
            </div>
          </div>
        ) : (
          <div className="cl-batches" role="tablist" aria-label="Batches">
            {batches.map((b) => (
              <button
                key={b.id}
                type="button"
                role="tab"
                aria-selected={b.id === selectedId}
                className={'cl-batch' + (b.id === selectedId ? ' is-selected' : '')}
                onClick={() => { setSelectedId(b.id); setFilter('all'); setActionError(null); }}
              >
                <span className="cl-batch-file">
                  {b.original_filename || `Batch #${b.id}`}
                </span>
                <span className="cl-batch-meta">
                  #{b.id} {G.middot} {dateTimeShort(b.created_at)} {G.middot}{' '}
                  <span className={'cl-batch-status st-' + b.status.toLowerCase()}>
                    {b.status === 'CONSOLIDATED' ? 'Consolidated'
                      : b.status === 'VALIDATED' ? 'Validated'
                        : b.status === 'FAILED' ? 'Failed' : 'Uploaded'}
                  </span>
                </span>
                <span className="cl-batch-counts mono">
                  {b.counts.total} rows {G.middot} {b.counts.VALID + b.counts.CONSOLIDATED} ok
                  {' '}{G.middot} {b.counts.ERROR + b.counts.HELD - b.in_house_rows} issue
                  {b.counts.ERROR + b.counts.HELD - b.in_house_rows === 1 ? '' : 's'}
                  {b.in_house_rows > 0
                    ? ` ${G.middot} ${b.in_house_rows} in-house` : ''}
                </span>
              </button>
            ))}
          </div>
        )}
      </section>

      {/* selected batch: validation panel + rows + consolidate */}
      {selectedId !== null ? (
        <section className="cl-section" aria-label="Staging and validation">
          <div className="cl-section-head">
            <span className="cl-section-title">Staging &amp; validation</span>
            {detail ? (
              <span className="cl-section-meta">
                batch #{detail.id} {G.middot} template{' '}
                {detail.source_template ?? G.dash}
              </span>
            ) : null}
          </div>

          {detailLoading ? (
            <div className="state" aria-busy="true">
              <div className="state-title">Loading the batch...</div>
            </div>
          ) : detailError ? (
            <div className="state state-error" role="alert">
              <div className="state-title">Could not load this batch</div>
              <div className="state-text">{detailError}</div>
            </div>
          ) : detail ? (
            <>
              {detail.status === 'FAILED' ? (
                <div className="cl-failed" role="alert">
                  <span aria-hidden="true">{G.triangle}</span>
                  <span>
                    This file could not be parsed: {detail.notes || 'unknown error'}
                  </span>
                </div>
              ) : null}

              {monthWarn ? (
                <div className={'cl-month is-' + monthWarn.tone} role="alert">
                  <span aria-hidden="true">{G.triangle}</span>
                  <span>
                    <strong>{monthWarn.title}</strong>
                    <span className="cl-month-text">{monthWarn.text}</span>
                  </span>
                </div>
              ) : null}

              {/* IN-HOUSE-TAG-1: BeyondSure's own business, said once and
                * calmly - not a name to map, not an issue to fix. */}
              {detail.unresolved.in_house.length > 0 ? (
                <div className="cl-inhouse" role="note">
                  <span className="cl-inhouse-chip">
                    <span aria-hidden="true">{IN_HOUSE_META.glyph}</span>
                    {' '}{inHouseRows} in-house
                  </span>
                  <span>
                    <strong>In-house business {G.dash} no payout:</strong>{' '}
                    {detail.unresolved.in_house
                      .map((e) => e.name + ' (' + e.rows + ' row'
                        + (e.rows === 1 ? '' : 's') + ')').join(', ')}.
                    {' '}These rows stay out of the payout by design; nothing
                    to do.
                  </span>
                </div>
              ) : null}

              {unresolvedPanels.length > 0 ? (
                <div className="cl-onboard" role="region"
                  aria-label="Names the masters do not recognise">
                  <div className="cl-onboard-head">
                    <div className="cl-onboard-title">
                      {unresolvedRowTotal} of {counts?.total ?? 0} rows are
                      waiting on names the masters do not recognise yet
                      {' '}{G.middot} the rows are fine, the master is incomplete
                    </div>
                    {/* The EXPLICIT re-check act (mirrors Consolidate).
                      * Hidden when the role may not re-validate; a blocked
                      * batch state shows its reason instead of a dead button. */}
                    {recheckSt.kind === 'ready' ? (
                      <button
                        type="button"
                        className="btn btn-primary cl-onboard-btn"
                        disabled={rechecking}
                        title="Re-run name resolution over the staged rows"
                        onClick={recheck}
                      >
                        {rechecking ? 'Re-checking...' : 'Re-check batch'}
                      </button>
                    ) : recheckSt.kind === 'blocked' ? (
                      <span className="cl-recheck-note">
                        {recheckSt.reason}
                      </span>
                    ) : null}
                  </div>
                  {unresolvedPanels.map((p) => {
                    const master = p.key === 'insurers'
                      ? 'insurer' as const : 'partner' as const;
                    const actions = canResolve(master, detail);
                    return (
                      <details key={p.key} className="cl-onboard-group">
                        <summary className="cl-onboard-summary">
                          <span className="cl-onboard-count">{p.list.length}</span>
                          {' '}{p.noun}{p.list.length === 1 ? '' : 's'} not in the
                          {' '}{p.master} master
                          <span className="cl-onboard-rows mono">
                            {p.rows} row{p.rows === 1 ? '' : 's'}
                          </span>
                        </summary>
                        <ul className="cl-onboard-list">
                          {p.list.map((m) => (
                            <li key={m.name}>
                              <span className="cl-onboard-name">{m.name}</span>
                              {actions ? (
                                <span className="cl-onboard-acts">
                                  <button
                                    type="button"
                                    className="btn btn-secondary cl-onboard-btn"
                                    onClick={() => openResolve(
                                      master === 'insurer'
                                        ? 'map-insurer' : 'map-partner',
                                      m.name, m.rows)}
                                  >
                                    Map to existing...
                                  </button>
                                  <button
                                    type="button"
                                    className="btn btn-secondary cl-onboard-btn"
                                    onClick={() => openResolve(
                                      master === 'insurer'
                                        ? 'new-insurer' : 'new-partner',
                                      m.name, m.rows)}
                                  >
                                    {master === 'insurer'
                                      ? 'Add as new insurer...'
                                      : 'Create partner...'}
                                  </button>
                                </span>
                              ) : null}
                              <span className="cl-onboard-n mono">
                                {m.rows} row{m.rows === 1 ? '' : 's'}
                              </span>
                            </li>
                          ))}
                        </ul>
                      </details>
                    );
                  })}
                  {recheckError ? (
                    <div className="cl-onboard-error" role="alert">
                      <span aria-hidden="true">{G.triangle}</span>
                      <span>{recheckError}</span>
                    </div>
                  ) : null}
                </div>
              ) : null}

              {issueGroups.length > 0 ? (
                <div className="cl-issues" role="region" aria-label="Validation issues">
                  <div className="cl-issues-title">
                    {issueGroups.reduce((n, g) => n + g.list.length, 0)} row
                    {issueGroups.reduce((n, g) => n + g.list.length, 0) === 1 ? '' : 's'} need
                    {issueGroups.reduce((n, g) => n + g.list.length, 0) === 1 ? 's' : ''} attention
                    {' '}{G.middot} each issue states its fix
                  </div>
                  {issueGroups.map((g) => (
                    <div key={g.reason} className={'cl-issue '
                      + (g.status === 'ERROR' ? 'is-error'
                        : g.status === 'HELD' ? 'is-held' : 'is-note')}>
                      <span className="cl-issue-chip">
                        <span aria-hidden="true">{ROW_STATUS_META[g.status].glyph}</span>
                        {' '}{g.list.length} {ROW_STATUS_META[g.status].label.toLowerCase()}
                      </span>
                      <span className="cl-issue-reason">{g.reason}</span>
                      <span className="cl-issue-rows mono">
                        row{g.list.length === 1 ? '' : 's'}{' '}
                        {g.list.slice(0, 6).map((r) => r.source_row_number).join(', ')}
                        {g.list.length > 6 ? ` +${g.list.length - 6} more` : ''}
                      </span>
                      {/* RELIST-CONFIRM-1: the way out of a "listed again"
                        * hold, on the row itself. Finance / Admin only. */}
                      {detail.can_confirm_distinct && g.list.length === 1
                        && relisted.has(g.list[0].id) ? (
                          <button
                            type="button"
                            className="btn btn-secondary cl-issue-act"
                            onClick={() => {
                              setDistinctError(null);
                              setDistinctTarget(relisted.get(g.list[0].id) ?? null);
                            }}
                          >
                            Two different policies{G.ellipsis}
                          </button>
                        ) : null}
                    </div>
                  ))}
                </div>
              ) : null}

              <div className="cl-toolbar">
                <SegmentedFilter
                  segments={segments}
                  active={filter}
                  onChange={(k) => setFilter(k as Filter)}
                  label="Filter staged rows by outcome"
                  segWidth={108}
                />
                <div className="cl-toolbar-actions">
                  {detail.status === 'CONSOLIDATED' && !canConsolidate ? (
                    <span className="cl-consolidated-note">
                      <span aria-hidden="true">{G.check}</span> Consolidated
                      {' '}{G.middot} policies are in the calc scope
                    </span>
                  ) : (
                    <button
                      type="button"
                      className="btn btn-primary"
                      disabled={!canConsolidate || consolidating}
                      title={canConsolidate
                        ? 'Promote the VALID rows to policies'
                        : 'Nothing valid to consolidate in this batch'}
                      onClick={consolidate}
                    >
                      {consolidating
                        ? 'Consolidating...'
                        : `Consolidate ${counts?.VALID ?? 0} valid row${(counts?.VALID ?? 0) === 1 ? '' : 's'}`}
                    </button>
                  )}
                  {wState.kind !== 'hidden' ? (
                    <button
                      type="button"
                      className="btn btn-secondary"
                      title="Remove this upload, its staged rows and the policies it created"
                      onClick={() => {
                        setWithdrawError(null);
                        setWithdrawOpen(true);
                      }}
                    >
                      Withdraw this upload
                    </button>
                  ) : null}
                </div>
              </div>

              {actionError ? (
                <div className="cl-upload-error" role="alert">
                  <span className="cl-upload-error-glyph" aria-hidden="true">{G.triangle}</span>
                  <span>{actionError}</span>
                </div>
              ) : null}

              {visible.length === 0 ? (
                <div className="state">
                  <div className="state-title">No rows match this filter</div>
                  <div className="state-text">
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
                <RowsTable rows={visible} />
              )}

              <div className="cl-footer">
                <span>
                  Showing {visible.length} of {counts?.total ?? 0} staged rows
                </span>
                <span className="mono">
                  Valid {counts?.VALID ?? 0} {G.middot} Consolidated{' '}
                  {counts?.CONSOLIDATED ?? 0} {G.middot} Duplicates{' '}
                  {counts?.DUPLICATE ?? 0} {G.middot} Errors {counts?.ERROR ?? 0}
                  {' '}{G.middot} Held {(counts?.HELD ?? 0) - inHouseRows}
                  {inHouseRows > 0 ? ` ${G.middot} In-house ${inHouseRows}` : ''}
                </span>
              </div>
            </>
          ) : null}
        </section>
      ) : null}

      {/* resolve modals - the RecordModals recipe, closure instance. Server
        * refusals render verbatim inside; a success flash offers Re-check. */}
      {resolveTarget?.kind === 'map-insurer' ? (
        <MapToExistingModal
          master="insurer"
          spelling={resolveTarget.name}
          rowCount={resolveTarget.rows}
          options={insurerList === null ? null : insurerOptions(insurerList)}
          busy={resolveBusy}
          error={resolveError}
          onCancel={closeResolve}
          onSubmit={submitMapInsurer}
        />
      ) : null}
      {distinctTarget ? (
        <ConfirmDistinctModal
          pair={distinctTarget}
          busy={distinctBusy}
          error={distinctError}
          onCancel={() => { if (!distinctBusy) setDistinctTarget(null); }}
          onSubmit={submitDistinct}
        />
      ) : null}
      {withdrawOpen && detail && wState.kind !== 'hidden' ? (
        <WithdrawUploadModal
          filename={detail.original_filename || `Batch #${detail.id}`}
          month={cycleLabelLong(detail.cycle_month.slice(0, 7))}
          state={wState}
          who={detail.retire.by_you ? 'You uploaded this file.'
            : detail.retire.uploaded_by ? `Uploaded by ${detail.retire.uploaded_by}.` : undefined}
          busy={withdrawBusy}
          error={withdrawError}
          onCancel={() => { if (!withdrawBusy) setWithdrawOpen(false); }}
          onSubmit={submitWithdraw}
        />
      ) : null}
      {resolveTarget?.kind === 'new-insurer' ? (
        <NewInsurerModal
          spelling={resolveTarget.name}
          rowCount={resolveTarget.rows}
          busy={resolveBusy}
          error={resolveError}
          onCancel={closeResolve}
          onSubmit={submitNewInsurer}
        />
      ) : null}
      {resolveTarget?.kind === 'map-partner' ? (
        <MapToExistingModal
          master="partner"
          spelling={resolveTarget.name}
          rowCount={resolveTarget.rows}
          options={partnerList === null ? null : partnerOptions(partnerList)}
          busy={resolveBusy}
          error={resolveError}
          onCancel={closeResolve}
          onSubmit={submitMapPartner}
        />
      ) : null}
      {resolveTarget?.kind === 'new-partner' ? (
        <CreatePartnerModal
          spelling={resolveTarget.name}
          rowCount={resolveTarget.rows}
          busy={resolveBusy}
          error={resolveError}
          onCancel={closeResolve}
          onSubmit={submitCreatePartner}
        />
      ) : null}
    </div>
  );
}
