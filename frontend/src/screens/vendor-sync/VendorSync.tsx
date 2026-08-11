// DR-3b: Vendor Sync Review (spec: docs/mockup-specs/DR-3b-vendor-sync-review.md)
// - the staging companion to the Partners directory. An operator imports a
// vendor payload; the platform STAGES it and classifies every row against the
// partner master (backend/core/vendor_sync.py); a Finance/Admin commit applies
// ONLY the additive subset (create / fill an empty code / add an alias) and
// skips everything else LOUDLY. NOT a partner editor: nothing is edited or
// resolved in place; a conflict stays surfaced until a human fixes it at the
// source or on the Partners screen. Master-data screen - not cycle-scoped
// (the Users/MisMappings precedent). The commit gate mirrors the server-sent
// `can_commit` (vendor_sync.VENDOR_COMMIT_ROLES; the server re-enforces with
// a LOUD 403).
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError } from '../../api/client';
import type {
  VendorRow, VendorRowStatus, VendorSyncBatch, VendorSyncBatchDetail,
} from '../../api/types';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { StatusBadge } from '../../components/StatusBadge';
import { G } from '../../lib/glyphs';
import { dateTimeLabel, dateTimeShort } from '../../lib/format';
import {
  commitBarSentence, commitFlash, commitPlan, vendorBatchStatusMeta,
} from './vendorLogic';
import type { CommitPlan } from './vendorLogic';
import { VendorImportPanel } from './VendorImportPanel';
import { VendorRowsTable } from './VendorRowsTable';
import { VendorRowDrawer } from './VendorRowDrawer';
import './vendor-sync.css';

type Filter = 'all' | VendorRowStatus;
interface Flash { kind: 'ok' | 'bad'; text: string; detail?: string }

const FILTER_LABEL: Record<Filter, string> = {
  all: 'All', NEW: 'New', MATCHED: 'Matched', CONFLICT: 'Conflict',
  ERROR: 'Error', COMMITTED: 'Committed',
};

export function VendorSync() {
  const [batches, setBatches] = useState<VendorSyncBatch[] | null>(null);
  const [canCommit, setCanCommit] = useState(false);
  const [canImport, setCanImport] = useState(false);
  const [listError, setListError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);

  const [detail, setDetail] = useState<VendorSyncBatchDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const [importOpen, setImportOpen] = useState(false);
  const [filter, setFilter] = useState<Filter>('all');
  const [flash, setFlash] = useState<Flash | null>(null);
  const flashRef = useRef<HTMLDivElement>(null);

  // drawer row PERSISTS after close so the body stays rendered through the
  // DetailDrawer slide-out (the MisMappings precedent).
  const [drawerRow, setDrawerRow] = useState<VendorRow | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const [confirmOpen, setConfirmOpen] = useState(false);
  const [committing, setCommitting] = useState(false);
  const confirmBtn = useRef<HTMLButtonElement>(null);

  const reqToken = useRef(0);

  // ---- load the batch list (newest first; default-select the newest) ------
  const loadList = useCallback(() => {
    const token = ++reqToken.current;
    api.getVendorBatches()
      .then((resp) => {
        if (token !== reqToken.current) return;
        setBatches(resp.batches);
        setCanCommit(resp.can_commit);
        setCanImport(resp.can_import);
        setListError(null);
        setSelectedId((cur) =>
          cur !== null && resp.batches.some((b) => b.id === cur)
            ? cur : (resp.batches[0]?.id ?? null));
      })
      .catch((e) => {
        if (token !== reqToken.current) return;
        setListError(e instanceof ApiError ? e.message
          : 'Failed to load the vendor sync batches.');
      });
  }, []);
  useEffect(() => { loadList(); }, [loadList, reloadTick]);

  // ---- load the selected batch's rows -------------------------------------
  const selected = (batches ?? []).find((b) => b.id === selectedId) ?? null;
  useEffect(() => {
    if (selectedId === null) { setDetail(null); return; }
    let alive = true;
    setDetailLoading(true);
    setDetailError(null);
    api.getVendorBatch(selectedId)
      .then((d) => { if (alive) { setDetail(d); setDetailLoading(false); } })
      .catch((e) => {
        if (alive) {
          setDetailError(e instanceof ApiError ? e.message
            : 'Could not load this batch.');
          setDetailLoading(false);
        }
      });
    return () => { alive = false; };
  }, [selectedId]);

  // Success flash: focus moves to it so it is announced (role="status").
  useEffect(() => { if (flash) flashRef.current?.focus(); }, [flash]);

  // ---- import ------------------------------------------------------------
  function onStaged(batch: VendorSyncBatch) {
    const c = batch.counts;
    setFlash({
      kind: 'ok',
      text: 'Staged ' + c.total + ' row' + (c.total === 1 ? '' : 's')
        + ' ' + G.dash + ' ' + c.NEW + ' new, ' + c.MATCHED + ' matched, '
        + c.CONFLICT + ' conflict, ' + c.ERROR + ' error.',
    });
    setImportOpen(false);
    setFilter('all');
    setSelectedId(batch.id);
    setReloadTick((t) => t + 1);
  }
  // A stage failure PERSISTED a FAILED batch (or decoded no JSON at all) -
  // refresh the strip so the honest history shows; the panel already carries
  // the LOUD inline reason.
  const onImportFailed = useCallback(() => { loadList(); }, [loadList]);

  // ---- commit ------------------------------------------------------------
  const plan: CommitPlan | null =
    detail && detail.status === 'STAGED' ? commitPlan(detail.rows) : null;

  async function doCommit() {
    if (!detail || committing) return;
    setCommitting(true);
    try {
      const resp = await api.commitVendorBatch(detail.id);
      setConfirmOpen(false);
      // The AUTHORITATIVE outcome: flash from the server summary, table from
      // the re-serialized batch (committed rows flipped, stale rows now
      // CONFLICT), strip refreshed so the card chip reads Committed.
      setFlash({ kind: 'ok', text: commitFlash(resp.summary) });
      setDetail(resp.batch);
      loadList();
    } catch (e) {
      // Spec state 11: the modal closes; a LOUD flash carries the server's
      // reason verbatim. Nothing changed (re-commit / role refusals).
      setConfirmOpen(false);
      setFlash({
        kind: 'bad',
        text: 'The commit was refused. Nothing changed.',
        detail: e instanceof ApiError ? e.message
          : 'The server could not be reached.',
      });
      loadList();
    } finally {
      setCommitting(false);
    }
  }

  // Modal focus management (the MisMappings/Users pattern): focus Confirm on
  // open, trap Tab, Escape cancels (refused mid-commit).
  useEffect(() => {
    if (!confirmOpen) return;
    confirmBtn.current?.focus();
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        e.stopPropagation();
        if (!committing) setConfirmOpen(false);
        return;
      }
      if (e.key !== 'Tab') return;
      const modal = document.querySelector('.vs-modal');
      if (!modal) return;
      const focusables = modal.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input, select, textarea, '
        + '[tabindex]:not([tabindex="-1"])');
      if (focusables.length === 0) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault(); last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault(); first.focus();
      }
    }
    // Capture phase so the modal's Escape wins over the drawer's handler.
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, [confirmOpen, committing]);

  // ---- derived -----------------------------------------------------------
  const loading = batches === null && !listError;
  const counts = detail?.counts ?? null;
  const visibleRows = (detail?.rows ?? []).filter(
    (r) => filter === 'all' || r.status === filter);

  return (
    <div className="vs-screen">
      {/* header */}
      <div className="vs-head">
        <div className="vs-head-titles">
          <div className="vs-head-title">Vendor Sync</div>
          <div className="vs-head-sub">
            Stage a vendor payload, review it against the partner master,
            commit only what agrees.
          </div>
        </div>
        {canImport ? (
          <button
            type="button"
            className="btn btn-primary"
            aria-expanded={importOpen}
            onClick={() => setImportOpen((v) => !v)}
          >
            Import payload
          </button>
        ) : null}
      </div>

      <div className="vs-banner" role="note">
        <span className="vs-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
        <span>
          <strong>Staging touches nothing canonical.</strong> Rows are
          classified against the partner master; only a Finance/Admin commit
          writes it, and only the additive subset {G.dash} a conflict is never
          applied.
        </span>
      </div>

      {importOpen && canImport ? (
        <VendorImportPanel onStaged={onStaged} onFailed={onImportFailed} />
      ) : null}

      {flash ? (
        <div
          className={'vs-flash' + (flash.kind === 'bad' ? ' bad' : '')}
          role="status"
          tabIndex={-1}
          ref={flashRef}
        >
          <span className="vs-flash-glyph" aria-hidden="true">
            {flash.kind === 'bad' ? G.times : G.check}
          </span>
          <span className="vs-flash-text">
            {flash.text}
            {flash.detail ? (
              <span className="vs-flash-detail">{flash.detail}</span>
            ) : null}
          </span>
          <button
            type="button"
            className="vs-flash-dismiss"
            aria-label="Dismiss notice"
            onClick={() => setFlash(null)}
          >
            {G.times}
          </button>
        </div>
      ) : null}

      {/* body: error / loading / empty / the review panel */}
      {listError ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load vendor sync</div>
          <div className="state-text">
            {listError} Check that the backend is running, then retry.
            <div className="vs-state-action">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => { setBatches(null); setListError(null);
                  setReloadTick((t) => t + 1); }}
              >
                Retry
              </button>
            </div>
          </div>
        </div>
      ) : loading ? (
        <div className="vs-skeletons" aria-busy="true" aria-label="Loading">
          <div className="vs-skel-strip">
            {[0, 1, 2].map((i) => (
              <div key={i} className="skeleton vs-skel-card"
                style={{ animationDelay: (i * 0.1) + 's' }} />
            ))}
          </div>
          <div className="vs-skel-stats">
            {[0, 1, 2, 3, 4].map((i) => (
              <div key={i} className="skeleton vs-skel-stat"
                style={{ animationDelay: (i * 0.08) + 's' }} />
            ))}
          </div>
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="skeleton vs-skel-row"
              style={{ animationDelay: (i * 0.1) + 's' }} />
          ))}
        </div>
      ) : (batches ?? []).length === 0 ? (
        <div className="state">
          <div className="state-title">No vendor payloads staged yet.</div>
          <div className="state-text">
            Import a vendor payload to stage it. The platform classifies every
            row against the partner master; you review it, then a
            Finance/Admin commit applies only what agrees {G.dash} nothing
            touches the master before that.
            <div className="vs-state-action">
              <button
                type="button"
                className="btn btn-primary"
                onClick={() => setImportOpen(true)}
              >
                Import payload
              </button>
            </div>
          </div>
        </div>
      ) : (
        <>
          {/* batch strip */}
          <div className="vs-strip-caption">
            STAGED BATCHES {G.middot} NEWEST FIRST
          </div>
          <div className="vs-batches mp-scroll" role="tablist"
            aria-label="Vendor sync batches">
            {(batches ?? []).map((b) => {
              const meta = vendorBatchStatusMeta(b.status);
              const isSel = b.id === selectedId;
              return (
                <button
                  key={b.id}
                  type="button"
                  role="tab"
                  aria-selected={isSel}
                  className={'vs-batch' + (isSel ? ' is-selected' : '')
                    + (b.status === 'FAILED' ? ' failed' : '')}
                  onClick={() => { setSelectedId(b.id); setFilter('all'); }}
                >
                  <span className="vs-batch-top">
                    <span className="vs-batch-file">{b.source_label}</span>
                    <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg}
                      glyph={meta.glyph} />
                  </span>
                  {b.status === 'FAILED' ? (
                    <span className="vs-batch-note">
                      Could not stage {G.dash} nothing classified.
                    </span>
                  ) : b.status === 'COMMITTED' ? (
                    <span className="vs-batch-note">
                      Written to the partner master.
                    </span>
                  ) : (
                    <span className="vs-batch-counts">
                      <span className="vs-batch-count">
                        {b.counts.NEW} new
                      </span>
                      <span className="vs-batch-count">
                        {b.counts.MATCHED} matched
                      </span>
                      <span className={'vs-batch-count'
                        + (b.counts.CONFLICT ? ' loud' : '')}>
                        {b.counts.CONFLICT} conflict
                      </span>
                      <span className={'vs-batch-count'
                        + (b.counts.ERROR ? ' loud' : '')}>
                        {b.counts.ERROR} error
                      </span>
                    </span>
                  )}
                  <span className="vs-batch-meta">
                    <span>{dateTimeShort(b.created_at)}</span>
                    <span>by {b.uploaded_by ?? 'system'}</span>
                  </span>
                </button>
              );
            })}
          </div>

          {/* selected batch */}
          {selected?.status === 'FAILED' ? (
            <div className="vs-failed" role="alert">
              <span className="vs-failed-glyph" aria-hidden="true">
                {G.triangle}
              </span>
              <div style={{ minWidth: 0 }}>
                <div className="vs-failed-title">
                  This batch failed to stage
                </div>
                <div className="vs-failed-text">
                  The payload could not be parsed, so no rows were classified
                  and there is nothing to review. Stored reason:
                </div>
                <div className="vs-failed-reason">{selected.notes}</div>
                <div className="vs-failed-text">
                  Re-export the payload as a single vendor list (bare, or
                  under one of <span className="mono">vendors, data, items,
                  results</span>), then import it again as a new batch.
                  Nothing was created and nothing changed in the partner
                  master.
                </div>
              </div>
            </div>
          ) : detailError ? (
            <div className="state state-error" role="alert">
              <div className="state-title">Could not load this batch</div>
              <div className="state-text">{detailError}</div>
            </div>
          ) : detailLoading || !detail ? (
            <div className="vs-skeletons" aria-busy="true" aria-label="Loading batch">
              <div className="vs-skel-stats">
                {[0, 1, 2, 3, 4].map((i) => (
                  <div key={i} className="skeleton vs-skel-stat"
                    style={{ animationDelay: (i * 0.08) + 's' }} />
                ))}
              </div>
              {[0, 1, 2, 3].map((i) => (
                <div key={i} className="skeleton vs-skel-row"
                  style={{ animationDelay: (i * 0.1) + 's' }} />
              ))}
            </div>
          ) : (
            <>
              {/* count chips (word + glyph + figure - never color alone) */}
              {counts ? (
                <div className="vs-stats">
                  <StatChip label="New" glyph={G.plus} fg="var(--sub)"
                    value={counts.NEW} />
                  <StatChip label="Matched" glyph={G.bullet} fg="var(--hold)"
                    value={counts.MATCHED} />
                  <StatChip label="Conflict" glyph={G.triangle} fg="var(--bad)"
                    value={counts.CONFLICT} loud />
                  <StatChip label="Error" glyph={G.times} fg="var(--bad)"
                    value={counts.ERROR} loud />
                  <StatChip label="Committed" glyph={G.check} fg="var(--ok)"
                    value={counts.COMMITTED} />
                </div>
              ) : null}

              {/* segmented filter (client-side; counts stay whole-batch) */}
              <div className="vs-toolbar">
                <SegmentedFilter
                  segments={[
                    { key: 'all', label: 'All', count: counts?.total ?? 0 },
                    { key: 'NEW', label: 'New', count: counts?.NEW ?? 0 },
                    { key: 'MATCHED', label: 'Matched', count: counts?.MATCHED ?? 0 },
                    { key: 'CONFLICT', label: 'Conflict', count: counts?.CONFLICT ?? 0 },
                    { key: 'ERROR', label: 'Error', count: counts?.ERROR ?? 0 },
                    { key: 'COMMITTED', label: 'Committed', count: counts?.COMMITTED ?? 0 },
                  ]}
                  active={filter}
                  onChange={(k) => setFilter(k as Filter)}
                  label="Filter rows by classification"
                  segWidth={102}
                />
              </div>

              {/* rows */}
              {visibleRows.length === 0 ? (
                <div className="state">
                  <div className="state-title">
                    {filter === 'all' ? 'No rows in this batch.'
                      : 'No ' + FILTER_LABEL[filter].toLowerCase()
                        + ' rows in this batch.'}
                  </div>
                  <div className="state-text">
                    {filter === 'COMMITTED'
                      ? 'Rows become Committed after a Finance/Admin commit. '
                        + 'This batch is still staged.'
                      : filter === 'all'
                        ? 'The payload staged no rows.'
                        : 'Pick another segment to see the rest of the batch.'}
                    {filter !== 'all' ? (
                      <div className="vs-state-action">
                        <button
                          type="button"
                          className="btn btn-secondary"
                          onClick={() => setFilter('all')}
                        >
                          Show all rows
                        </button>
                      </div>
                    ) : null}
                  </div>
                </div>
              ) : (
                <VendorRowsTable
                  rows={visibleRows}
                  filtered={filter !== 'all'}
                  total={counts?.total ?? 0}
                  filterLabel={FILTER_LABEL[filter]}
                  onOpen={(row) => { setDrawerRow(row); setDrawerOpen(true); }}
                />
              )}

              {/* commit bar / past-tense summary / role-locked note */}
              {detail.status === 'COMMITTED' ? (
                <div className="vs-commitbar">
                  <span className="vs-commitbar-past">
                    <span className="vs-past-glyph" aria-hidden="true">
                      {G.check}
                    </span>
                    <span>
                      Committed{' '}
                      <strong>
                        {detail.committed_at
                          ? dateTimeLabel(detail.committed_at) : G.dash}
                      </strong>
                      {' '}by <strong>{detail.committed_by ?? G.dash}</strong>.
                      This batch is now read-only history.
                    </span>
                  </span>
                </div>
              ) : detail.status === 'STAGED' && canCommit && plan ? (
                <div className="vs-commitbar">
                  <span className="vs-commitbar-text">
                    {commitBarSentence(plan)}
                  </span>
                  <button
                    type="button"
                    className="btn btn-primary"
                    onClick={() => setConfirmOpen(true)}
                  >
                    Commit batch
                  </button>
                </div>
              ) : detail.status === 'STAGED' ? (
                <div className="vs-rolenote">
                  <span className="vs-rolenote-glyph" aria-hidden="true">
                    <svg width="15" height="15" viewBox="0 0 16 16" fill="none"
                      stroke="currentColor" strokeWidth={1.5}
                      strokeLinecap="round" strokeLinejoin="round">
                      <rect x="3" y="7" width="10" height="6.5" rx="1.3" />
                      <path d="M5.2 7V5.3a2.8 2.8 0 0 1 5.6 0V7" />
                    </svg>
                  </span>
                  <div>
                    <div className="vs-rolenote-title">
                      Review only {G.dash} committing to the partner master is
                      Finance / Admin.
                    </div>
                    <div className="vs-rolenote-text">
                      The commit action is hidden for your role. The UI mirrors
                      the server gate; the server is the real enforcement
                      point.
                    </div>
                  </div>
                </div>
              ) : null}
            </>
          )}
        </>
      )}

      {/* row detail drawer */}
      <VendorRowDrawer
        open={drawerOpen}
        row={drawerRow}
        onClose={() => setDrawerOpen(false)}
      />

      {/* commit confirm modal */}
      {confirmOpen && detail && plan ? (
        <CommitConfirm
          detail={detail}
          plan={plan}
          committing={committing}
          confirmRef={confirmBtn}
          onCancel={() => { if (!committing) setConfirmOpen(false); }}
          onConfirm={doCommit}
        />
      ) : null}
    </div>
  );
}

function StatChip({ label, glyph, fg, value, loud = false }: {
  label: string; glyph: string; fg: string; value: number; loud?: boolean;
}) {
  // A zero count reads dim; a loud (conflict/error) chip only alarms when
  // non-zero - the WORD + glyph carry the meaning, never color alone.
  const active = value > 0;
  return (
    <div className={'vs-stat' + (loud && active ? ' loud' : '')
      + (active ? '' : ' dim')}>
      <div className="vs-stat-head" style={{ color: active ? fg : 'var(--faint)' }}>
        <span aria-hidden="true">{glyph}</span>
        <span>{label}</span>
      </div>
      <div className="vs-stat-fig"
        style={loud && active ? { color: 'var(--bad)' } : undefined}>
        {value}
      </div>
    </div>
  );
}

// The commit confirm (the ur/mm ConfirmDialog recipe + the DR-3b apply/skip
// lists): never one-click, the skip-list ALWAYS shows before confirm, both
// buttons disable in flight, never dismissable mid-commit.
function CommitConfirm({ detail, plan, committing, confirmRef, onCancel, onConfirm }: {
  detail: VendorSyncBatchDetail;
  plan: CommitPlan;
  committing: boolean;
  confirmRef: React.RefObject<HTMLButtonElement>;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const changes = plan.creates + plan.codeFills + plan.aliasAdds;
  return (
    <div
      className="vs-modal-backdrop"
      role="presentation"
      onClick={onCancel}
    >
      <div
        className="vs-modal mp-scroll"
        role="dialog"
        aria-modal="true"
        aria-label="Commit to the partner master?"
        aria-busy={committing}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="vs-modal-title">Commit to the partner master?</div>
        <div className="vs-modal-name">
          Batch <span className="mono">{detail.source_label}</span>
          {' '}{G.middot} {detail.counts.total} row
          {detail.counts.total === 1 ? '' : 's'} classified.
        </div>

        {committing ? (
          <div className="vs-modal-progress">
            <span className="vs-spinner" aria-hidden="true" />
            <span>
              Writing {changes} change{changes === 1 ? '' : 's'} to the
              partner master{G.ellipsis}{' '}
              <span className="sub">
                creating {plan.creates}, filling {plan.codeFills}, adding{' '}
                {plan.aliasAdds}.
              </span>
            </span>
          </div>
        ) : (
          <>
            <div className={'vs-list-caption ' + (plan.apply.length ? 'ok' : 'bad')}>
              WILL APPLY {G.middot} {plan.apply.length}
            </div>
            {plan.apply.length ? (
              <ul className="vs-applylist" style={{ listStyle: 'none', margin: 0 }}>
                {plan.apply.map((a, i) => (
                  <li key={i} className="vs-listitem">
                    <span aria-hidden="true">{G.plus}</span>
                    <span>{a.text}</span>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="vs-applylist">
                <div className="vs-listitem">
                  <span aria-hidden="true">{G.dash}</span>
                  <span>
                    Nothing applies {G.dash} committing only marks this batch
                    reviewed.
                  </span>
                </div>
              </div>
            )}

            <div className="vs-list-caption bad">
              WILL SKIP {G.middot} {plan.skip.length}
            </div>
            {plan.skip.length ? (
              <ul className="vs-skiplist" style={{ listStyle: 'none', margin: 0 }}>
                {plan.skip.map((s) => (
                  <li key={s.sourceIndex} className="vs-listitem">
                    <span aria-hidden="true">{G.triangle}</span>
                    <span>
                      <strong>Row {s.sourceIndex}</strong> {G.dash}{' '}
                      {s.status.toLowerCase()}: {s.reason}
                    </span>
                  </li>
                ))}
              </ul>
            ) : (
              <div className="vs-skiplist">
                <div className="vs-listitem">
                  <span aria-hidden="true">{G.check}</span>
                  <span>Nothing is skipped.</span>
                </div>
              </div>
            )}

            <div className="vs-modal-warn">
              Conflicts are never applied. This writes the canonical partner
              master and is audited.
            </div>
          </>
        )}

        <div className="vs-modal-actions">
          <button
            type="button"
            className="btn btn-secondary vs-btn-sm"
            onClick={onCancel}
            disabled={committing}
          >
            Cancel
          </button>
          <button
            ref={confirmRef}
            type="button"
            className="btn btn-primary vs-btn-sm"
            onClick={onConfirm}
            disabled={committing}
          >
            {committing ? 'Committing...' : 'Commit batch'}
          </button>
        </div>
      </div>
    </div>
  );
}
