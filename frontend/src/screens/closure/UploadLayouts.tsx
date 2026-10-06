import { useCallback, useEffect, useRef, useState } from 'react';
import type { TemplateProposalDetail, UploadLayout, UploadLayoutIndex } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { StatusBadge } from '../../components/StatusBadge';
import { G } from '../../lib/glyphs';
import { LayoutForm } from './LayoutForm';
import { ActDialog, ProposalReview } from './ProposalReview';
import {
  changeSummary, columnRows, countOfSeverity, dateFormatLabel, defaultLayout,
  newLayoutProposals,
  plural, proposalStatusMeta, proposalsFor, whenFull, whenText,
} from './layoutsLogic';
import type { ServerRefusal } from './layoutsLogic';
import './upload-layouts.css';

// Upload layouts (OPERABILITY-1 slice D; mockup OPS-D signed off 2026-09-03):
// a section on Business Closure, under the upload panel, where an operator
// changes what a column MEANS as a reviewed act - propose against the
// client's own file, read the diff, and a second person applies it. Built as
// LEGO from this screen's own recipes (the dropzone, the field and modal
// shells) plus the shared StatusBadge and the grid-loads severity meta, so
// a BLOCKING finding looks the same wherever it is raised. Every control
// mirrors the server's `can_propose` / `can_apply` and the per-proposal
// `actions`; nothing here edits a layout in place.

type Pane =
  | { kind: 'layout' }
  | { kind: 'form'; layoutId: number | null }
  | { kind: 'review'; proposalId: number };

function loadError(e: unknown): string {
  return e instanceof ApiError ? e.message : 'Could not reach the server.';
}
function refusalOf(e: unknown): ServerRefusal {
  return e instanceof ApiError
    ? { code: e.status ? String(e.status) : '', message: e.message }
    : { code: '', message: 'Could not reach the server. Try again.' };
}

export function UploadLayouts() {
  const [index, setIndex] = useState<UploadLayoutIndex | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const [selectedId, setSelectedId] = useState<number | null>(null);
  const [tab, setTab] = useState<'columns' | 'proposals'>('columns');
  const [pane, setPane] = useState<Pane>({ kind: 'layout' });
  const [detail, setDetail] = useState<TemplateProposalDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [act, setAct] = useState<'apply' | 'discard' | null>(null);
  const [busy, setBusy] = useState(false);
  const [actError, setActError] = useState<ServerRefusal | null>(null);
  const [live, setLive] = useState('');
  const idxToken = useRef(0);
  const detToken = useRef(0);
  const opener = useRef<HTMLElement | null>(null);
  const [returnFocus, setReturnFocus] = useState(false);

  const load = useCallback((silent: boolean) => {
    const token = ++idxToken.current;
    if (!silent) { setIndex(null); setError(null); }
    api.getUploadLayouts()
      .then((d) => { if (token === idxToken.current) setIndex(d); })
      .catch((e) => { if (token === idxToken.current && !silent) setError(loadError(e)); });
  }, []);
  useEffect(() => { load(false); }, [tick, load]);

  useEffect(() => {
    if (!index) return;
    const next = defaultLayout(index.templates, selectedId);
    if (next !== selectedId) setSelectedId(next);
  }, [index, selectedId]);

  // The review pane reads its proposal fresh (the list row carries no diff).
  useEffect(() => {
    if (pane.kind !== 'review') { setDetail(null); setDetailError(null); return; }
    const token = ++detToken.current;
    setDetail(null); setDetailError(null);
    api.getTemplateProposal(pane.proposalId)
      .then((d) => { if (token === detToken.current) setDetail(d); })
      .catch((e) => { if (token === detToken.current) setDetailError(loadError(e)); });
  }, [pane]);

  useEffect(() => {
    if (act !== null || !returnFocus) return;
    const el = opener.current;
    if (el && document.contains(el)) el.focus();
    else document.getElementById('proposal-review')?.focus();
    opener.current = null;
    setReturnFocus(false);
  }, [act, returnFocus]);

  const layouts = index?.templates ?? [];
  // Open proposals that CREATE a layout: rows of their own in the list.
  const proposedNew = newLayoutProposals(index?.proposals ?? []);
  const selected = layouts.find((l) => l.id === selectedId) ?? null;
  const proposals = proposalsFor(index?.proposals ?? [], selectedId);
  const openCount = proposals.filter((p) => p.status === 'PROPOSED').length;
  const canPropose = index?.can_propose ?? false;
  const canApply = index?.can_apply ?? false;

  function openAct(kind: 'apply' | 'discard', el: HTMLElement | null) {
    opener.current = el;
    setActError(null);
    setAct(kind);
  }
  function readProposal(id: number) {
    const token = ++detToken.current;
    api.getTemplateProposal(id)
      .then((d) => { if (token === detToken.current) setDetail(d); })
      .catch(() => undefined);
  }

  function closeAct() {
    if (busy) return;
    // Closing on a refusal: the proposal may have moved under it (another
    // reviewer applied, a role changed), so re-read rather than leave the
    // bar offering the act that was just refused.
    if (actError && detail) readProposal(detail.id);
    setAct(null); setActError(null); setReturnFocus(true);
  }

  async function run(kind: 'apply' | 'discard', reason: string) {
    if (!detail || busy) return;
    setBusy(true); setActError(null);
    try {
      const d = kind === 'apply'
        ? await api.applyTemplateProposal(detail.id)
        : await api.discardTemplateProposal(detail.id, reason);
      setDetail(d);
      setAct(null); setReturnFocus(true);
      setLive(kind === 'apply'
        ? `Applied ${G.middot} every future upload of ${d.name} reads these columns.`
        : 'Discarded. The layout was not touched.');
      load(true);
    } catch (e) {
      setActError(refusalOf(e));
      if (e instanceof ApiError && e.status === 403) { setAct(null); setReturnFocus(true); }
      // Whatever the refusal, the flags that come back decide which
      // controls remain - never the snapshot taken before the act.
      readProposal(detail.id);
      load(true);
    } finally {
      setBusy(false);
    }
  }

  function onProposed(id: number) {
    setPane({ kind: 'review', proposalId: id });
    setTab('proposals');
    setLive('Proposed. Nothing is written until it is applied.');
    load(true);
  }

  const columns = columnRows(selected, index);

  return (
    <section className="ul-section" aria-label="Upload layouts" id="upload-layouts">
      <div className="ul-head">
        <div style={{ minWidth: 0 }}>
          <h2 className="ul-head-title">Upload layouts</h2>
          <p className="ul-head-sub">
            What each column of the file means. A change is proposed, reviewed
            against a real file, then applied.
          </p>
        </div>
        {canPropose && index ? (
          <div className="ul-head-actions">
            {/* Both are locked while a form is open: switching target under
                an edited form would discard the draft silently. */}
            <button id="new-layout-btn" type="button" className="btn btn-secondary"
              disabled={pane.kind === 'form'}
              onClick={() => setPane({ kind: 'form', layoutId: null })}>
              New layout
            </button>
            <button id="propose-btn" type="button" className="btn btn-primary"
              disabled={!selected || pane.kind === 'form'}
              onClick={() => setPane({ kind: 'form', layoutId: selectedId })}>
              Propose a change
            </button>
          </div>
        ) : null}
      </div>

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">The upload layouts did not load</div>
          <div className="state-text">
            {error} No layout and no proposal is shown rather than a stale map;
            proposing is closed until the read succeeds. The upload panel above
            still works on the layout it already holds.
            <div className="ul-state-action">
              <button type="button" className="btn btn-secondary"
                onClick={() => setTick((t) => t + 1)}>
                Retry
              </button>
            </div>
          </div>
        </div>
      ) : (
        <>
          {index && !canPropose ? (
            <div className="ul-note" role="status">
              <span aria-hidden="true">{G.doubleBar}</span>
              <span>
                <strong>Read-only for your role.</strong> Layouts and their
                proposals are visible; proposing, applying and discarding are not.
              </span>
            </div>
          ) : null}

          {/* The polite live region exists before any act so the outcome is
              announced; it is empty until then. */}
          <div className="ul-live" role="status" aria-live="polite">{live}</div>

          <div className="ul-md">
            {/* ---- left: the layouts ---- */}
            <div className="ul-list">
              <div className="ul-list-head">
                <h3 className="ul-list-title">Layouts</h3>
                <span className="ul-list-aside">one row per stored map</span>
              </div>
              <div className="ul-list-body mp-scroll">
                {!index ? (
                  <div aria-busy="true" aria-label="Loading the upload layouts">
                    {[0, 1, 2].map((i) => (
                      <div key={i} className="skeleton ul-skel-row"
                        style={{ animationDelay: (i * 0.08) + 's' }} />
                    ))}
                  </div>
                ) : layouts.length === 0 && proposedNew.length === 0 ? (
                  <div className="ul-list-empty">
                    No upload layout is stored yet. A layout says which column of
                    the file holds each field.
                  </div>
                ) : (
                  <>
                    {layouts.map((l) => (
                      <LayoutRow key={l.id} l={l}
                        selected={l.id === selectedId && pane.kind !== 'review'}
                        locked={pane.kind === 'form'}
                        proposals={proposalsFor(index.proposals, l.id)
                          .filter((p) => p.status === 'PROPOSED').length}
                        onSelect={() => {
                          setSelectedId(l.id);
                          setPane({ kind: 'layout' });
                          setTab('columns');
                        }} />
                    ))}
                    {proposedNew.map((p) => {
                      const open = pane.kind === 'review' && pane.proposalId === p.id;
                      return (
                        <button key={'proposed-' + p.id} type="button"
                          id={'layout-proposal-' + p.id}
                          className={'ul-row' + (open ? ' selected' : '')}
                          aria-current={open ? 'true' : undefined}
                          disabled={pane.kind === 'form'}
                          title={pane.kind === 'form'
                            ? 'Finish or cancel the open proposal first.' : undefined}
                          onClick={() => setPane({ kind: 'review', proposalId: p.id })}>
                          <div className="ul-row-top">
                            <span className="ul-row-name">{p.name}</span>
                            <span className="ul-row-source">Proposed</span>
                          </div>
                          <div className="ul-mono ul-row-sheet">
                            {p.sheet_name || 'first sheet'} {G.middot} header row {p.header_row_index}
                          </div>
                          <div className="ul-row-meta">
                            <span>Not a layout yet</span>
                            <span className="ul-sep">{G.middot}</span>
                            <span>proposal #{p.id} waits for a reviewer</span>
                            <span className="ul-tag mark">1 open</span>
                          </div>
                        </button>
                      );
                    })}
                  </>
                )}
              </div>
            </div>

            {/* ---- right: columns / proposals / form / review ---- */}
            <div className="ul-detail">
              {!index ? (
                <div className="skeleton ul-skel-detail" aria-busy="true"
                  aria-label="Loading the layout" />
              ) : pane.kind === 'form' ? (
                <LayoutForm
                  // Keyed on the target: switching between a new layout and
                  // an edit REMOUNTS the form, so its state can never
                  // describe one layout while its header names another.
                  key={pane.layoutId ?? 'new'}
                  index={index}
                  layout={pane.layoutId === null ? null
                    : layouts.find((l) => l.id === pane.layoutId) ?? null}
                  onProposed={onProposed}
                  onCancel={() => setPane({ kind: 'layout' })}
                />
              ) : pane.kind === 'review' ? (
                detailError ? (
                  <div className="state state-error" role="alert">
                    <div className="state-title">This proposal did not load</div>
                    <div className="state-text">
                      {detailError}
                      <div className="ul-state-action">
                        <button type="button" className="btn btn-secondary"
                          onClick={() => setPane({ ...pane })}>
                          Retry
                        </button>
                      </div>
                    </div>
                  </div>
                ) : !detail ? (
                  <div className="skeleton ul-skel-detail" aria-busy="true"
                    aria-label="Loading the proposal" />
                ) : (
                  <ProposalReview
                    detail={detail}
                    requiredFields={index.required_fields}
                    sources={index.sources}
                    canApply={canApply}
                    busy={busy}
                    actError={act === null ? actError : null}
                    onApply={(el) => openAct('apply', el)}
                    onDiscard={(el) => openAct('discard', el)}
                    onBack={() => setPane({ kind: 'layout' })}
                  />
                )
              ) : !selected ? (
                <div className="ul-detail-none">
                  No layout to show. A layout says which column of the file holds
                  each field.
                </div>
              ) : (
                <div className="ul-card">
                  <div className="ul-layout-head">
                    <div style={{ minWidth: 0 }}>
                      <div className="ul-layout-name">{selected.name}</div>
                      <div className="ul-layout-meta">
                        <span className="ul-mono">{selected.sheet_name || 'first sheet'}</span>
                        <span className="ul-sep">{G.middot}</span>
                        <span>header row <span className="ul-mono">{selected.header_row_index}</span></span>
                        <span className="ul-sep">{G.middot}</span>
                        <span>dates: {dateFormatLabel(selected.date_format)}</span>
                        <span className="ul-sep">{G.middot}</span>
                        <span>{selected.source_label}</span>
                        <span className="ul-sep">{G.middot}</span>
                        <span>
                          {plural(selected.batches, 'upload')}
                          {selected.consolidated_batches > 0
                            ? ` (${selected.consolidated_batches} consolidated)` : ''}
                        </span>
                      </div>
                    </div>
                    {selected.tracked ? (
                      <span className="ul-tag" title="A layout of this name also exists in the platform's reviewed code.">
                        {G.check} TRACKED
                      </span>
                    ) : null}
                  </div>

                  {/* A real tablist: only the selected tab is a tab stop and
                      Left/Right move between them (the pattern the role
                      promises), and aria-controls names a panel only while
                      that panel is mounted. */}
                  <div className="ul-tabs" role="tablist" aria-label="Layout detail"
                    onKeyDown={(e) => {
                      if (e.key !== 'ArrowLeft' && e.key !== 'ArrowRight') return;
                      e.preventDefault();
                      const next = tab === 'columns' ? 'proposals' : 'columns';
                      setTab(next);
                      window.setTimeout(
                        () => document.getElementById('ul-tab-' + next)?.focus(), 0);
                    }}>
                    <button type="button" role="tab" id="ul-tab-columns"
                      aria-selected={tab === 'columns'}
                      aria-controls={tab === 'columns' ? 'ul-panel-columns' : undefined}
                      tabIndex={tab === 'columns' ? 0 : -1}
                      className={'ul-tab' + (tab === 'columns' ? ' on' : '')}
                      onClick={() => setTab('columns')}>
                      Columns <span className="ul-mono muted">{columns.mapped.length}</span>
                    </button>
                    <button type="button" role="tab" id="ul-tab-proposals"
                      aria-selected={tab === 'proposals'}
                      aria-controls={tab === 'proposals' ? 'ul-panel-proposals' : undefined}
                      tabIndex={tab === 'proposals' ? 0 : -1}
                      className={'ul-tab' + (tab === 'proposals' ? ' on' : '')}
                      onClick={() => setTab('proposals')}>
                      Proposals <span className="ul-mono muted">{proposals.length}</span>
                      {openCount > 0 ? <span className="ul-tag mark">{openCount} open</span> : null}
                    </button>
                  </div>

                  {tab === 'columns' ? (
                    <div id="ul-panel-columns" role="tabpanel" aria-labelledby="ul-tab-columns">
                      <div className="ul-cols-head">
                        <span>CANONICAL FIELD</span><span /><span>READS THE COLUMN</span>
                      </div>
                      <div className="ul-cols mp-scroll">
                        {columns.mapped.map((c) => (
                          <div key={c.field} className="ul-col-row">
                            <span className="ul-col-field">
                              <span className="ul-mono">{c.field}</span>
                              {c.required ? <span className="ul-tag">REQUIRED</span> : null}
                              {c.attribute ? <span className="ul-tag faint">ATTR</span> : null}
                            </span>
                            <span className="ul-col-arrow" aria-hidden="true">{G.arrow}</span>
                            <span className="ul-mono strong">
                              {G.quoteL}{c.label}{G.quoteR}
                            </span>
                          </div>
                        ))}
                        {columns.unmapped.length > 0 ? (
                          <>
                            <div className="ul-cols-sub">
                              NOT MAPPED {G.middot} {columns.unmapped.length} {G.middot}{' '}
                              READS NOTHING ON EVERY ROW
                            </div>
                            {columns.unmapped.map((c) => (
                              <div key={c.field} className="ul-col-row muted-row">
                                <span className="ul-col-field">
                                  <span className="ul-mono muted">{c.field}</span>
                                  {c.required ? <span className="ul-tag">REQUIRED</span> : null}
                                  {c.attribute ? <span className="ul-tag faint">ATTR</span> : null}
                                </span>
                                <span className="ul-col-arrow" aria-hidden="true">{G.arrow}</span>
                                <span className="ul-hint">no column</span>
                              </div>
                            ))}
                          </>
                        ) : null}
                      </div>
                      <div className="ul-card-foot">
                        Matching is byte-exact: a label the file does not carry
                        reads nothing on every row.
                      </div>
                    </div>
                  ) : (
                    <div id="ul-panel-proposals" role="tabpanel" aria-labelledby="ul-tab-proposals">
                      {proposals.length === 0 ? (
                        <div className="ul-card-empty">
                          No proposal has been made for this layout.
                        </div>
                      ) : proposals.map((p) => {
                        const meta = proposalStatusMeta(p.status);
                        const blocking = countOfSeverity(p.counts, 'BLOCKING');
                        return (
                          <button key={p.id} type="button" className="ul-prop-row"
                            onClick={() => setPane({ kind: 'review', proposalId: p.id })}>
                            <span className="ul-prop-top">
                              <span className="ul-prop-id">
                                <span className="ul-mono strong">#{p.id}</span>
                                <span>{changeSummary(p.change_counts, p.creates_template)}</span>
                              </span>
                              <span className="ul-prop-chips">
                                {p.stale ? (
                                  <StatusBadge label="Stale" fg="var(--hold)"
                                    bg="var(--hold-bg)" glyph={G.doubleBar} />
                                ) : null}
                                <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} />
                              </span>
                            </span>
                            <span className="ul-prop-counts">
                              {blocking > 0 ? (
                                <span className="ul-count-hold">
                                  <span aria-hidden="true">{G.doubleBar}</span>
                                  {blocking} BLOCKING
                                </span>
                              ) : (
                                <span className="ul-count zero">0 BLOCKING</span>
                              )}
                              <span className="ul-count">
                                {countOfSeverity(p.counts, 'WARN')} WARN
                              </span>
                              <span className="ul-count zero">
                                {countOfSeverity(p.counts, 'INFO')} INFO
                              </span>
                            </span>
                            <span className="ul-prop-who" title={whenFull(p.created_at) || undefined}>
                              {p.created_by?.name || p.created_by?.username || ''}
                              {p.created_at ? ' ' + G.middot + ' ' + whenText(p.created_at) : ''}
                              {p.close_reason ? ` ${G.middot} ${G.quoteL}${p.close_reason}${G.quoteR}` : ''}
                            </span>
                          </button>
                        );
                      })}
                      <div className="ul-card-foot">
                        Newest first. A proposal never changes the layout until
                        someone applies it.
                      </div>
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>

          <div className="ul-foot">
            A layout is matched byte-exactly against the file&apos;s own header.
            A label the file does not carry reads nothing on every row.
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
          onConfirm={(reason) => { void run(act, reason); }}
        />
      ) : null}
    </section>
  );
}

function LayoutRow({ l, selected, proposals, locked, onSelect }: {
  l: UploadLayout;
  selected: boolean;
  proposals: number;
  locked: boolean;    // a form is open: a row must not pull the rug from it
  onSelect: () => void;
}) {
  return (
    <button type="button" id={'layout-row-' + l.id}
      className={'ul-row' + (selected ? ' selected' : '')}
      aria-current={selected ? 'true' : undefined}
      disabled={locked && !selected}
      title={locked && !selected
        ? 'Finish or cancel the open proposal first.' : undefined}
      onClick={onSelect}>
      <div className="ul-row-top">
        <span className="ul-row-name">{l.name}</span>
        <span className="ul-row-source">{l.source_label}</span>
      </div>
      <div className="ul-mono ul-row-sheet">
        {l.sheet_name || 'first sheet'} {G.middot} header row {l.header_row_index}
      </div>
      <div className="ul-row-meta">
        <span>{plural(Object.keys(l.column_map ?? {}).length, 'field')} mapped</span>
        <span className="ul-sep">{G.middot}</span>
        <span>
          {plural(l.batches, 'upload')}
          {l.consolidated_batches > 0
            ? ` (${l.consolidated_batches} consolidated)` : ''}
        </span>
        {proposals > 0 ? <span className="ul-tag mark">{proposals} open</span> : null}
        {l.tracked ? <span className="ul-tag">{G.check} TRACKED</span> : null}
      </div>
    </button>
  );
}
