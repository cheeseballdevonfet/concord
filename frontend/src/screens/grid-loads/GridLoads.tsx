import { useCallback, useEffect, useRef, useState } from 'react';
import { useOutletContext, useSearchParams } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type { GridLoadDetail, GridLoadIndex, GridLoadRow } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { StatusBadge } from '../../components/StatusBadge';
import { G } from '../../lib/glyphs';
import { monthLabel } from '../../lib/format';
import { StagePanel } from './StagePanel';
import { LoadDetail } from './LoadDetail';
import { ActDialog } from './LoadDialogs';
import type { ActInput, ActKind } from './LoadDialogs';
import {
  countOf, defaultSelection, lastAct, loadStatusMeta, plural, upsertRow, whoLine,
} from './gridLoadsLogic';
import type { ServerRefusal } from './gridLoadsLogic';
import './grid-loads.css';

// Grid Loads (OPERABILITY-1 slice C; mockup OPS-C signed off 2026-09-03): a
// month's rate books loaded WITHOUT a developer - stage + lint (nothing
// written) -> review -> load as DRAFT -> review -> activate, each act its own
// confirm dialog and its own audit line; abandon closes an open batch.
// Rebuilt as LEGO from the Rate Grids master-detail recipe (list card,
// --hero head), the Closure dropzone, the Calc Config field recipe and the
// ledger / closure modal shell (capture-phase focus trap, verbatim server
// errors). The server's per-batch `actions` and the screen's `can_stage` /
// `can_activate` flags are the ONLY source of what is offered: a
// role-locked control is ABSENT, never disabled, and a 400 / 403 renders
// verbatim where the act was taken. Nothing here recomputes a payout or
// sends anything anywhere.

function loadError(e: unknown): string {
  return e instanceof ApiError ? e.message : 'Could not reach the server.';
}
function refusalOf(e: unknown): ServerRefusal {
  return e instanceof ApiError
    ? { code: e.status ? String(e.status) : '', message: e.message }
    : { code: '', message: 'Could not reach the server. Try again.' };
}

export function GridLoads() {
  const { cycle } = useOutletContext<ShellContext>();
  const [params, setParams] = useSearchParams();
  const [index, setIndex] = useState<GridLoadIndex | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(() => {
    const n = parseInt(params.get('batch') ?? '', 10);
    return Number.isFinite(n) ? n : null;
  });
  const [detail, setDetail] = useState<GridLoadDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detailTick, setDetailTick] = useState(0);
  const [act, setAct] = useState<ActKind | null>(null);
  const [busy, setBusy] = useState(false);
  const [actError, setActError] = useState<ServerRefusal | null>(null);
  const [barNotice, setBarNotice] = useState<ServerRefusal | null>(null);
  // A stage refusal that took the panel with it (a 403): the screen keeps
  // the server's words after the panel unmounts.
  const [stageRefusal, setStageRefusal] = useState<ServerRefusal | null>(null);
  const [live, setLive] = useState('');
  const [returnFocus, setReturnFocus] = useState(false);
  const idxToken = useRef(0);
  const detToken = useRef(0);
  const opener = useRef<HTMLElement | null>(null);
  // The detail an act just returned: the selection effect uses it instead
  // of a second read (no skeleton flash over data the server just sent).
  const preloaded = useRef<GridLoadDetail | null>(null);

  const loadIndex = useCallback((silent: boolean) => {
    const token = ++idxToken.current;
    if (!silent) { setIndex(null); setError(null); }
    api.getGridLoads()
      .then((d) => { if (token === idxToken.current) setIndex(d); })
      .catch((e) => { if (token === idxToken.current && !silent) setError(loadError(e)); });
  }, []);
  useEffect(() => { loadIndex(false); }, [tick, loadIndex]);

  // A valid ?batch= wins (a link opens on it); otherwise the newest OPEN
  // batch - the one with a decision pending.
  useEffect(() => {
    if (!index) return;
    const next = defaultSelection(index.batches, selectedId);
    if (next !== selectedId) setSelectedId(next);
  }, [index, selectedId]);

  // Mirror the selection into the URL (replace, so Back leaves the screen).
  useEffect(() => {
    const next = selectedId === null ? null : String(selectedId);
    if ((params.get('batch') ?? null) === next) return;
    const p = new URLSearchParams(params);
    if (next === null) p.delete('batch'); else p.set('batch', next);
    setParams(p, { replace: true });
  }, [selectedId, params, setParams]);

  useEffect(() => {
    if (selectedId === null) { setDetail(null); setDetailError(null); return; }
    const token = ++detToken.current;
    setDetailError(null);
    if (preloaded.current && preloaded.current.id === selectedId) {
      setDetail(preloaded.current);
      preloaded.current = null;
      return;
    }
    setDetail(null);
    api.getGridLoad(selectedId)
      .then((d) => { if (token === detToken.current) setDetail(d); })
      .catch((e) => { if (token === detToken.current) setDetailError(loadError(e)); });
  }, [selectedId, detailTick]);

  // A new selection starts clean: no stale act notice or live line.
  useEffect(() => { setBarNotice(null); setLive(''); }, [selectedId]);

  // Focus goes back to the button that opened the dialog; when the act
  // removed that button (a drafted batch has no Load as DRAFT), it goes to
  // the batch head instead of dropping to <body>.
  useEffect(() => {
    if (act !== null || !returnFocus) return;
    const el = opener.current;
    if (el && document.contains(el)) el.focus();
    else document.getElementById('detail-head')?.focus();
    opener.current = null;
    setReturnFocus(false);
  }, [act, returnFocus]);

  function applyDetail(d: GridLoadDetail) {
    setDetail(d);
    setIndex((i) => (i ? { ...i, batches: upsertRow(i.batches, d) } : i));
  }

  function onStaged(d: GridLoadDetail) {
    preloaded.current = d;
    applyDetail(d);
    setSelectedId(d.id);
    setStageRefusal(null);
    // The outcome is the whole point of the act, and the Lint button
    // disables itself as the file clears - say it, and move focus to the
    // report it produced.
    const meta = loadStatusMeta(d.status);
    setLive(d.status === 'REFUSED'
      ? `Refused ${G.middot} the book does not fit its shape. Nothing was written.`
      : `${meta.label} ${G.middot} review the report before loading.`);
    window.setTimeout(() => document.getElementById('detail-head')?.focus(), 0);
    // The silent re-read picks up rows this stage changed for other batches
    // (a key another LINTED batch now sees as already loaded, later).
    loadIndex(true);
  }

  function openAct(kind: ActKind, el: HTMLElement | null) {
    opener.current = el;
    setActError(null);
    setAct(kind);
  }
  function closeAct() {
    if (busy) return;
    // The dialog is closing on a server refusal: the batch may have moved
    // under it (another session drafted or activated it), so re-read
    // rather than leave the bar offering what was just refused.
    if (actError) { setDetailTick((t) => t + 1); loadIndex(true); }
    setAct(null); setActError(null); setReturnFocus(true);
  }

  async function run(kind: ActKind, input: ActInput) {
    if (!detail || busy) return;
    setBusy(true); setActError(null);
    try {
      const d = kind === 'draft' ? await api.draftGridLoad(detail.id)
        : kind === 'activate' ? await api.activateGridLoad(detail.id, input.includeMotor)
          : await api.abandonGridLoad(detail.id, input.reason);
      applyDetail(d);
      setAct(null); setReturnFocus(true);
      setLive(kind === 'draft'
        ? `Loaded as DRAFT ${G.middot} nothing prices until activation.`
        : kind === 'activate'
          ? `Activated ${G.middot} the engine prices ${monthLabel(d.effective_month)} from this book.`
          : 'Abandoned. Its drafts are archived.');
      loadIndex(true);
    } catch (e) {
      const r = refusalOf(e);
      if (e instanceof ApiError && e.status === 403) {
        // The server refused the act itself (a changed role, an expired
        // session, a rejected CSRF token - the screen cannot tell which).
        // Say it where the act was taken and re-read; the flags that come
        // back decide which controls remain.
        setAct(null); setReturnFocus(true); setBarNotice(r);
        loadIndex(true);
        const token = ++detToken.current;
        api.getGridLoad(detail.id)
          .then((d) => { if (token === detToken.current) applyDetail(d); })
          .catch(() => undefined);
      } else {
        setActError(r);
      }
    } finally {
      setBusy(false);
    }
  }

  const rows = index?.batches ?? [];
  const canStage = index?.can_stage ?? false;
  const canActivate = index?.can_activate ?? false;

  return (
    <div className="gl-screen">
      <div className="gl-head">
        <div className="gl-head-title">Grid Loads</div>
        <div className="gl-head-sub">
          Lint, review, load as draft, activate {G.dash} each step its own act,
          nothing prices until activation
        </div>
      </div>

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">The batches did not load</div>
          <div className="state-text">
            {error} Nothing is shown rather than a stale list; staging is closed
            until the read succeeds.
            <div className="gl-state-action">
              <button type="button" className="btn btn-secondary"
                onClick={() => setTick((t) => t + 1)}>
                Retry
              </button>
            </div>
          </div>
        </div>
      ) : (
        <>
          {index === null ? (
            <div className="skeleton gl-skel-panel" aria-busy="true"
              aria-label="Loading the declared shapes" />
          ) : canStage ? (
            <StagePanel
              index={index}
              cycle={cycle}
              defaultOpen={rows.length === 0}
              onStaged={onStaged}
              onRefused={(r) => { setStageRefusal(r); loadIndex(true); }}
            />
          ) : (
            <div className="gl-role-note" role="status">
              <span className="gl-role-glyph" aria-hidden="true">{G.doubleBar}</span>
              <span>
                <strong>Read-only for your role.</strong> Batches and their lint
                reports are visible; staging, drafting, activating and abandoning
                are not.
              </span>
            </div>
          )}

          {stageRefusal ? (
            <div className="gl-server-error gl-stage-notice" role="alert">
              <span className="gl-err-code">{stageRefusal.code || 'refused'}</span>
              <div>
                {stageRefusal.message}
                <div className="gl-err-sub">
                  No batch was created. Staging is no longer offered for your role.
                </div>
              </div>
            </div>
          ) : null}

          <div className="gl-md">
            {/* ---- left: batches ---- */}
            <div className="gl-list">
              <div className="gl-list-head">
                <h2 className="gl-list-title">Batches</h2>
                <span className="gl-list-aside">
                  one row per uploaded book {G.middot} newest first
                </span>
              </div>
              <div className="gl-list-body mp-scroll">
                {index === null ? (
                  <div aria-busy="true" aria-label="Loading the batches">
                    {[0, 1, 2, 3].map((i) => (
                      <div key={i} className="skeleton gl-skel-row"
                        style={{ animationDelay: (i * 0.08) + 's' }} />
                    ))}
                  </div>
                ) : rows.length === 0 ? (
                  <div className="gl-list-empty">
                    No month has been loaded from here yet.
                    {canStage ? ' Stage a book to begin.' : ''}
                  </div>
                ) : (
                  rows.map((r) => (
                    <BatchRow key={r.id} r={r} selected={r.id === selectedId}
                      onSelect={() => setSelectedId(r.id)} />
                  ))
                )}
              </div>
            </div>

            {/* ---- right: the selected batch ---- */}
            <div className="gl-detail" key={selectedId ?? 'none'}>
              {selectedId === null ? (
                index ? (
                  <div className="gl-detail-none">
                    No batch to review. The lint report of a staged book appears here.
                  </div>
                ) : <DetailSkeleton />
              ) : detailError ? (
                <div className="state state-error" role="alert">
                  <div className="state-title">This batch did not load</div>
                  <div className="state-text">
                    {detailError}
                    <div className="gl-state-action">
                      <button type="button" className="btn btn-secondary"
                        onClick={() => setDetailTick((t) => t + 1)}>
                        Retry
                      </button>
                    </div>
                  </div>
                </div>
              ) : !detail ? (
                <DetailSkeleton />
              ) : (
                <LoadDetail
                  detail={detail}
                  canStage={canStage}
                  canActivate={canActivate}
                  barNotice={barNotice}
                  live={live}
                  onAct={openAct}
                />
              )}
            </div>
          </div>

          <div className="gl-foot">
            A book is loaded against a declared shape. A book that does not fit
            is refused, never guessed. Motor activation is a second key.
          </div>
        </>
      )}

      {act !== null && detail ? (
        <ActDialog
          kind={act}
          detail={detail}
          busy={busy}
          error={actError}
          onCancel={closeAct}
          onConfirm={(input) => { void run(act, input); }}
        />
      ) : null}
    </div>
  );
}

function BatchRow({ r, selected, onSelect }: {
  r: GridLoadRow;
  selected: boolean;
  onSelect: () => void;
}) {
  const meta = loadStatusMeta(r.status);
  const blocking = countOf(r.counts, 'BLOCKING');
  const warn = countOf(r.counts, 'WARN');
  return (
    <button
      type="button"
      id={'batch-row-' + r.id}
      className={'gl-row' + (selected ? ' selected' : '')}
      aria-current={selected ? 'true' : undefined}
      onClick={onSelect}
    >
      <div className="gl-row-top">
        <span className="gl-row-file">
          {r.original_filename}
          {(r.files?.length ?? 1) > 1 ? ` + ${plural((r.files?.length ?? 1) - 1, 'more file')}` : ''}
        </span>
        <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} />
      </div>
      <div className="gl-row-meta">
        <span className="gl-row-shape">
          {r.shape_label} {G.middot}{' '}
          <span className="gl-mono">{monthLabel(r.effective_month)}</span>
        </span>
        <span className="gl-row-counts">
          {blocking > 0 ? (
            <span className="gl-count-hold">
              <span aria-hidden="true">{G.doubleBar}</span>{blocking} BLOCKING
            </span>
          ) : (
            <span className="gl-count zero">0 BLOCKING</span>
          )}
          <span className={'gl-count' + (warn ? '' : ' zero')}>{warn} WARN</span>
        </span>
      </div>
      <div className="gl-row-who" title={lastAct(r).full || undefined}>{whoLine(r)}</div>
    </button>
  );
}

function DetailSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading the batch">
      <div className="skeleton gl-skel-hero" />
      <div className="gl-skel-tiles">
        {[0, 1, 2].map((i) => (
          <div key={i} className="skeleton gl-skel-tile"
            style={{ animationDelay: (0.08 + i * 0.04) + 's' }} />
        ))}
      </div>
      <div className="skeleton gl-skel-card" style={{ animationDelay: '.2s' }} />
      <div className="skeleton gl-skel-card" style={{ animationDelay: '.28s' }} />
    </div>
  );
}
