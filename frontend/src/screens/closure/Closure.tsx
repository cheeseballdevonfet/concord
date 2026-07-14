import { useCallback, useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type {
  IngestionBatch, IngestionBatchDetail, IngestionRow, IngestionRowStatus,
  SourceTemplate,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { cycleLabelLong } from '../../lib/cycles';
import { dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { UploadPanel } from './UploadPanel';
import { RowsTable } from './RowsTable';
import { ROW_STATUS_META } from './rowStatusMeta';
import './closure.css';

type Filter = 'all' | IngestionRowStatus;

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
  const [flash, setFlash] = useState<string | null>(null);
  const [consolidating, setConsolidating] = useState(false);
  const [actionError, setActionError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);

  // Cycle switch re-scopes everything.
  useEffect(() => {
    setBatches(null);
    setSelectedId(null);
    setDetail(null);
    setFilter('all');
    setFlash(null);
    setActionError(null);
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

  const onUploaded = useCallback((batch: IngestionBatch) => {
    const c = batch.counts;
    setFlash(
      `Staged ${batch.original_filename || 'the workbook'} `
      + `${G.middot} ${c.total} row${c.total === 1 ? '' : 's'}: `
      + `${c.VALID} valid, ${c.DUPLICATE} duplicate, ${c.ERROR} error, `
      + `${c.HELD} held.`);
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
      setFlash(
        `Consolidated ${resp.consolidated} `
        + `polic${resp.consolidated === 1 ? 'y' : 'ies'} from batch `
        + `#${detail.id} ${G.middot} they are now in the cycle's Master `
        + `Payout calculation scope.`);
      setReloadTick((t) => t + 1);
    } catch (e) {
      setActionError(e instanceof ApiError ? e.message
        : 'Consolidation failed. Reload and try again.');
    } finally {
      setConsolidating(false);
    }
  }, [detail, consolidating]);

  const rows = useMemo(() => detail?.rows ?? [], [detail]);
  const counts = detail?.counts;
  const visible = useMemo(
    () => (filter === 'all' ? rows : rows.filter((r) => r.status === filter)),
    [rows, filter]);

  // Grouped issues: every non-clean reason with its row numbers (the
  // backend's reason text explains the fix - rendered verbatim).
  const issueGroups = useMemo(() => {
    const groups = new Map<string, IngestionRow[]>();
    rows.forEach((r) => {
      if (r.status !== 'ERROR' && r.status !== 'HELD') return;
      const list = groups.get(r.reason) ?? [];
      list.push(r);
      groups.set(r.reason, list);
    });
    return Array.from(groups.entries())
      .map(([reason, list]) => ({ reason, list, status: list[0].status }))
      .sort((a, b) => b.list.length - a.list.length);
  }, [rows]);

  const segments = [
    { key: 'all', label: 'All', count: counts?.total ?? 0 },
    { key: 'VALID', label: 'Valid', count: counts?.VALID ?? 0 },
    { key: 'CONSOLIDATED', label: 'Consolidated', count: counts?.CONSOLIDATED ?? 0 },
    { key: 'DUPLICATE', label: 'Duplicates', count: counts?.DUPLICATE ?? 0 },
    { key: 'ERROR', label: 'Errors', count: counts?.ERROR ?? 0 },
    { key: 'HELD', label: 'Held', count: counts?.HELD ?? 0 },
  ];

  const canConsolidate = !!detail
    && detail.status === 'VALIDATED' && (counts?.VALID ?? 0) > 0;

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
        <div className="cl-flash" role="status">
          <span className="cl-flash-glyph" aria-hidden="true">{G.check}</span>
          {flash}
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
                  {' '}{G.middot} {b.counts.ERROR + b.counts.HELD} issue{b.counts.ERROR + b.counts.HELD === 1 ? '' : 's'}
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
                      + (g.status === 'ERROR' ? 'is-error' : 'is-held')}>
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
                  {detail.status === 'CONSOLIDATED' ? (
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
                  {' '}{G.middot} Held {counts?.HELD ?? 0}
                </span>
              </div>
            </>
          ) : null}
        </section>
      ) : null}
    </div>
  );
}
