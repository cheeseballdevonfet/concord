import { Fragment, useEffect, useMemo, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import { Link, useOutletContext, useSearchParams } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type {
  GridBandScheme, GridCatalog, GridCatalogVersion, GridMembershipTable,
  GridVersionDetail,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { MotorMatrix } from '../../components/MotorMatrix';
import { StatusBadge } from '../../components/StatusBadge';
import { SearchIcon } from '../../shell/icons';
import { G } from '../../lib/glyphs';
import { monthLabel } from '../../lib/format';
import { cycleLabelLong } from '../../lib/cycles';
import { SegmentedFilter } from './SegmentedFilter';
import {
  GRID_FILTERS, basisShort, cellMatches, defaultSelection, exactPercent,
  filterCounts, filteredEmptyText, groupByProduct, intervalText, matchesFilter,
  resolvingTitle, statusMeta,
} from './rateGridsLogic';
import type { GridFilter } from './rateGridsLogic';
import './grids.css';

// Rate Grids (OPERABILITY-1 slice B; mockup OPS-B signed off 2026-09-03): a
// READ-ONLY view of the grid the engine actually prices from - every
// version with its status, the ONE resolving per product x slab (the
// resolver's own rule, computed server-side for the first of the cycle),
// the cells with their displayed rates, and the month's band schemes,
// membership tables and motor basis matrix. Rebuilt from the screen's
// original master-detail recipe (list card, hero header, cells table) plus
// the shared StatusBadge / SegmentedFilter / MotorMatrix. No write control
// exists here on purpose: loading and activating a month are audited acts
// on the Grid Loads screen (OPS-C), linked from the foot.

function loadError(e: unknown): string {
  return e instanceof ApiError ? e.message : 'Could not reach the server.';
}

export function RateGrids() {
  const { cycle } = useOutletContext<ShellContext>();
  const [params, setParams] = useSearchParams();
  const [catalog, setCatalog] = useState<GridCatalog | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const [filter, setFilter] = useState<GridFilter>('all');
  const [selectedId, setSelectedId] = useState<number | null>(() => {
    const n = parseInt(params.get('version') ?? '', 10);
    return Number.isFinite(n) ? n : null;
  });
  const [detail, setDetail] = useState<GridVersionDetail | null>(null);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [detailTick, setDetailTick] = useState(0);
  const [search, setSearch] = useState('');
  const [open, setOpen] = useState({ bands: true, tables: true, matrix: true });
  const catToken = useRef(0);
  const detToken = useRef(0);

  useEffect(() => {
    const token = ++catToken.current;
    setCatalog(null); setError(null);
    api.getGridCatalog(cycle)
      .then((d) => { if (token === catToken.current) setCatalog(d); })
      .catch((e) => { if (token === catToken.current) setError(loadError(e)); });
  }, [cycle, tick]);

  // A valid ?version= wins (a link opens on it); otherwise the screen opens
  // on the first RESOLVING version in product order.
  useEffect(() => {
    if (!catalog) return;
    const valid = selectedId !== null && catalog.versions.some((v) => v.id === selectedId);
    if (!valid) setSelectedId(defaultSelection(catalog.products, catalog.versions));
  }, [catalog, selectedId]);

  // Mirror the selection into the URL (replace, so Back leaves the screen).
  useEffect(() => {
    const next = selectedId === null ? null : String(selectedId);
    if ((params.get('version') ?? null) === next) return;
    const p = new URLSearchParams(params);
    if (next === null) p.delete('version'); else p.set('version', next);
    setParams(p, { replace: true });
  }, [selectedId, params, setParams]);

  useEffect(() => {
    if (selectedId === null) { setDetail(null); setDetailError(null); return; }
    const token = ++detToken.current;
    setDetail(null); setDetailError(null); setSearch('');
    api.getGridVersion(selectedId, cycle)
      .then((d) => { if (token === detToken.current) setDetail(d); })
      .catch((e) => { if (token === detToken.current) setDetailError(loadError(e)); });
  }, [selectedId, cycle, detailTick]);

  const versions = useMemo(() => catalog?.versions ?? [], [catalog]);
  const counts = useMemo(() => filterCounts(versions), [versions]);
  const groups = useMemo(
    () => (catalog ? groupByProduct(catalog.products, versions, filter) : []),
    [catalog, versions, filter]);
  const anyMatch = versions.some((v) => matchesFilter(v, filter));
  const cycleLong = cycleLabelLong(cycle);
  const selected = versions.find((v) => v.id === selectedId) ?? null;
  const schemes = catalog && selected
    ? catalog.band_schemes.filter((s) => s.product === selected.product) : [];
  const tables = catalog && selected
    ? catalog.membership_tables.filter((t) => t.product === selected.product) : [];
  const visibleCells = detail ? detail.cells.filter((c) => cellMatches(c, search)) : [];
  const detailMeta = statusMeta(detail?.status ?? 'ACTIVE');

  return (
    <div className="grids-screen">
      <div className="grids-head">
        <div className="grids-head-title">Rate Grids</div>
        <div className="grids-head-sub">
          What the engine prices against for {cycleLong} {G.middot} read-only
        </div>
      </div>

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">The grid catalog did not load</div>
          <div className="state-text">
            {error} Nothing is shown rather than a stale list.
            <div className="grids-state-action">
              <button type="button" className="btn btn-secondary"
                onClick={() => setTick((t) => t + 1)}>
                Retry
              </button>
            </div>
          </div>
        </div>
      ) : (
        <>
          <div className="grids-toolbar">
            <SegmentedFilter
              segments={GRID_FILTERS.map((f) => ({
                key: f.key, label: f.label, count: catalog ? counts[f.key] : undefined,
              }))}
              active={filter}
              onChange={(k) => setFilter(k as GridFilter)}
              label="Filter versions"
              segWidth={96}
            />
          </div>

          <div className="grids-md">
            {/* ---- left: versions ---- */}
            <div className="grid-list">
              <div className="grid-list-head">
                <h2 className="grid-list-title">Versions</h2>
                <span className="grid-list-aside">
                  in force at 1 {cycleLong} {G.middot} each policy resolves at its own issue date
                </span>
              </div>
              <div className="grid-list-body mp-scroll">
                {!catalog ? (
                  <div aria-busy="true" aria-label="Loading the grid catalog">
                    {[0, 1, 2, 3].map((i) => (
                      <div key={i} className="skeleton grid-skel-row"
                        style={{ animationDelay: (i * 0.08) + 's' }} />
                    ))}
                  </div>
                ) : versions.length === 0 ? (
                  <div className="grid-list-empty">
                    No grid has been loaded yet. Loading a month is an audited act
                    on <Link to="/grid-loads" className="grid-link">Grid Loads</Link>.
                  </div>
                ) : !anyMatch ? (
                  <div className="grid-list-empty">{filteredEmptyText(filter)}</div>
                ) : (
                  groups.map((g) => (
                    <Fragment key={g.code}>
                      <div className="grid-list-group">{g.label.toUpperCase()}</div>
                      {g.items.map((v) => (
                        <VersionRow key={v.id} v={v} selected={v.id === selectedId}
                          cycleLong={cycleLong} onSelect={() => setSelectedId(v.id)} />
                      ))}
                      {g.holds.map((slab) => (
                        <div key={slab} className="grid-hold-line" role="note">
                          <span className="grid-hold-glyph" aria-hidden="true">{G.doubleBar}</span>
                          <span>
                            <strong>{slab}</strong> {G.middot} No version resolves for{' '}
                            {cycleLong} {G.dash} policies of this product{' '}
                            <span className="grid-hold-word">HOLD</span>
                          </span>
                        </div>
                      ))}
                    </Fragment>
                  ))
                )}
              </div>
            </div>

            {/* ---- right: the selected version ---- */}
            <div className="grid-detail" key={selectedId ?? 'none'}>
              {selectedId === null ? (
                catalog ? (
                  <div className="grid-detail-none">No version to show.</div>
                ) : <DetailSkeleton />
              ) : detailError ? (
                <div className="state state-error" role="alert">
                  <div className="state-title">This version did not load</div>
                  <div className="state-text">
                    {detailError}
                    <div className="grids-state-action">
                      <button type="button" className="btn btn-secondary"
                        onClick={() => setDetailTick((t) => t + 1)}>
                        Retry
                      </button>
                    </div>
                  </div>
                </div>
              ) : !detail || !catalog ? (
                <DetailSkeleton />
              ) : (
                <>
                  {detailMeta.banner ? (
                    <div className="grid-banner" role="status">
                      <strong>{detailMeta.label}</strong> {G.dash} {detailMeta.banner}
                    </div>
                  ) : null}

                  <div className="grid-detail-header" id="detail-head">
                    <div className="grid-detail-header-top">
                      <div style={{ minWidth: 0 }}>
                        <div className="grid-detail-meta">
                          <span className="grid-detail-id">{detail.product_label.toUpperCase()}</span>
                          <StatusBadge label={detailMeta.label} fg={detailMeta.fg}
                            bg={detailMeta.bg} size="lg" />
                          {detail.resolving ? (
                            <span className="grid-resolving" title={resolvingTitle(cycleLong)}>
                              <span aria-hidden="true">{G.check}</span> Resolving for {cycleLong}
                            </span>
                          ) : (
                            <span className="grid-not-resolving">
                              not resolving for {cycleLong} {G.middot} effective{' '}
                              {monthLabel(detail.effective_month)}
                            </span>
                          )}
                        </div>
                        <h2 className="grid-detail-title">
                          {detail.product_label} {G.middot} {detail.slab_label}
                        </h2>
                        <div className="grid-detail-eff">
                          Effective <span className="grid-mono">{monthLabel(detail.effective_month)}</span>
                          {' '}{G.middot} source{' '}
                          <span className="grid-mono">{detail.source_ref || G.dash}</span>
                        </div>
                        {detail.note ? (
                          <div className="grid-detail-note">{G.quoteL}{detail.note}{G.quoteR}</div>
                        ) : null}
                        {!detail.slab_is_active ? (
                          <div className="grid-detail-retired">
                            <StatusBadge label={'Retired slab ' + G.middot + ' never resolves'}
                              fg="var(--hold)" bg="var(--hold-bg)" glyph={G.doubleBar} size="lg" />
                          </div>
                        ) : null}
                      </div>
                      <div className="grid-kpis">
                        <div className="grid-kpi">
                          <div className="grid-kpi-label">Live cells</div>
                          <div className="grid-kpi-val">{detail.cell_count}</div>
                        </div>
                        <div className="grid-kpi">
                          <div className="grid-kpi-label">Archived cells</div>
                          <div className="grid-kpi-val muted">{detail.archived_cell_count}</div>
                        </div>
                      </div>
                    </div>
                  </div>

                  <div className="grid-rates" id="cells-table">
                    <div className="grid-rates-head">
                      <div className="grid-rates-head-left">
                        <h3 className="grid-rates-title">Cells</h3>
                        <span className="grid-rates-count">{detail.cells.length}</span>
                        <span className="grid-rates-aside">most specific key wins</span>
                      </div>
                      <label className="grid-search">
                        <SearchIcon />
                        <input
                          id="cell-search"
                          type="search"
                          placeholder="Filter cells by token"
                          aria-label="Filter cells by token"
                          value={search}
                          onChange={(e) => setSearch(e.target.value)}
                        />
                      </label>
                    </div>
                    <div className="grid-rates-scroll mp-scroll">
                      <table>
                        <thead>
                          <tr>
                            <th>Key</th>
                            <th className="num">Rate</th>
                            <th className="center">Basis</th>
                            <th className="num">Specificity</th>
                          </tr>
                          <tr className="head-rule"><td colSpan={4} /></tr>
                        </thead>
                        <tbody>
                          {visibleCells.map((c) => (
                            <tr key={c.id} className={c.is_archived ? 'archived' : undefined}>
                              <td>
                                <div className="grid-chips">
                                  {Object.entries(c.key).map(([k, val]) => (
                                    <span key={k} className="grid-chip" title={k + '=' + val}>
                                      <span className="grid-chip-k">{k}=</span>{val}
                                    </span>
                                  ))}
                                  {c.is_archived ? <span className="grid-band">archived</span> : null}
                                </div>
                              </td>
                              <td className="num">{exactPercent(c.rate)}</td>
                              <td className="center">
                                <span className="basis-chip" title={c.basis_label}>
                                  {basisShort(c.basis)}
                                </span>
                              </td>
                              <td className="num muted">{c.specificity}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                    <div className="grid-rates-foot">
                      {detail.cells.length === 0
                        ? 'This version holds no cells. A policy that reaches it is held, never rated at a guess.'
                        : visibleCells.length === 0
                          ? `No cell matches ${G.quoteL}${search}${G.quoteR}.`
                          : `A policy that matches no cell here is never rated ${G.middot} it drops to Hold for Operations.`}
                    </div>
                  </div>

                  <Panel id="panel-bands" title="Band schemes"
                    sub={`${detail.product_label} ${G.middot} ${cycleLong}`}
                    open={open.bands} onToggle={() => setOpen((o) => ({ ...o, bands: !o.bands }))}>
                    {schemes.length === 0 ? (
                      <div className="grid-panel-empty">
                        No band scheme loaded for {detail.product_label}.
                      </div>
                    ) : schemes.map((s) => (
                      <SchemeBlock key={s.id} s={s} cycleLong={cycleLong} />
                    ))}
                  </Panel>

                  <Panel id="panel-tables" title="Membership tables"
                    sub={`${detail.product_label} ${G.middot} ${cycleLong} ${G.middot} counts only`}
                    open={open.tables} onToggle={() => setOpen((o) => ({ ...o, tables: !o.tables }))}>
                    {tables.length === 0 ? (
                      <div className="grid-panel-empty">
                        No membership table loaded for {detail.product_label}.
                      </div>
                    ) : tables.map((t) => (
                      <TableRow key={t.id} t={t} cycleLong={cycleLong} />
                    ))}
                  </Panel>

                  {detail.product === 'MOTOR' ? (
                    <Panel id="panel-matrix" title="Motor basis matrix"
                      sub={`${catalog.motor_basis.cells.length} cells ${G.middot} read-only`}
                      open={open.matrix} onToggle={() => setOpen((o) => ({ ...o, matrix: !o.matrix }))}>
                      <MotorMatrix cells={catalog.motor_basis.cells}
                        sourceRef={catalog.motor_basis.source_ref} />
                    </Panel>
                  ) : null}
                </>
              )}
            </div>
          </div>

          <div className="grids-foot">
            Loading and activating a month are audited acts on{' '}
            <Link to="/grid-loads" className="grid-link">Grid Loads</Link>.
            Nothing here can change a rate.
          </div>
        </>
      )}
    </div>
  );
}

function VersionRow({ v, selected, cycleLong, onSelect }: {
  v: GridCatalogVersion;
  selected: boolean;
  cycleLong: string;
  onSelect: () => void;
}) {
  const meta = statusMeta(v.status);
  return (
    <button
      type="button"
      id={'version-row-' + v.id}
      className={'grid-list-item' + (selected ? ' selected' : '')}
      aria-current={selected ? 'true' : undefined}
      onClick={onSelect}
    >
      <div className="grid-list-row">
        <span className="grid-list-slab">{v.slab_label}</span>
        <span className="grid-list-ver">{monthLabel(v.effective_month)}</span>
      </div>
      <div className="grid-list-row">
        <span className="grid-list-flags">
          <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} />
          {v.resolving ? (
            <span className="grid-resolving" title={resolvingTitle(cycleLong)}>
              <span aria-hidden="true">{G.check}</span> Resolving
            </span>
          ) : null}
        </span>
        <span className="grid-list-eff">{v.cell_count} cells</span>
      </div>
      {!v.slab_is_active ? (
        <div className="grid-list-row">
          <StatusBadge label={'Retired slab ' + G.middot + ' never resolves'}
            fg="var(--hold)" bg="var(--hold-bg)" glyph={G.doubleBar} />
        </div>
      ) : null}
    </button>
  );
}

function SchemeBlock({ s, cycleLong }: { s: GridBandScheme; cycleLong: string }) {
  return (
    <div className={'grid-scheme' + (s.is_archived ? ' archived' : '')}>
      <div className="grid-scheme-head">
        <span className="grid-scheme-name">{s.dimension_name}</span>
        <span className="grid-scheme-field">
          on field <span className="grid-mono">{s.source_field}</span> {G.middot} from{' '}
          {monthLabel(s.effective_month)}
        </span>
        {s.resolving ? (
          <span className="grid-resolving"><span aria-hidden="true">{G.check}</span> Resolving</span>
        ) : (
          <span className="grid-not-resolving">
            {s.is_archived ? 'archived' : `not resolving for ${cycleLong}`}
          </span>
        )}
      </div>
      <div className="grid-bands">
        {s.intervals.map((iv) => (
          <span key={iv.label} className="grid-band-iv">
            <span className="grid-band-iv-label">{iv.label}</span>
            <span className="grid-band-iv-range">{intervalText(iv)}</span>
          </span>
        ))}
      </div>
    </div>
  );
}

function TableRow({ t, cycleLong }: { t: GridMembershipTable; cycleLong: string }) {
  return (
    <div className={'grid-table-row' + (t.is_archived ? ' archived' : '')}>
      <span className="grid-scheme-head">
        <span className="grid-scheme-name">{t.name}</span>
        <span className="grid-scheme-field">
          source <span className="grid-mono">{t.source_field}</span> {G.middot} from{' '}
          {monthLabel(t.effective_month)}
        </span>
      </span>
      <span className="grid-table-count">{t.entry_count} entries</span>
      {t.resolving ? (
        <span className="grid-resolving"><span aria-hidden="true">{G.check}</span> Resolving</span>
      ) : (
        <span className="grid-not-resolving">
          {t.is_archived ? 'archived' : `not resolving for ${cycleLong}`}
        </span>
      )}
    </div>
  );
}

function Panel({ id, title, sub, open, onToggle, children }: {
  id: string;
  title: string;
  sub: string;
  open: boolean;
  onToggle: () => void;
  children: ReactNode;
}) {
  return (
    <div className="grid-panel" id={id}>
      <button type="button" className="grid-panel-head" aria-expanded={open}
        aria-controls={id + '-body'} onClick={onToggle}>
        <span className="grid-panel-titles">
          <span className="grid-panel-title">{title}</span>
          <span className="grid-panel-sub">{sub}</span>
        </span>
        <span className={'grid-panel-caret' + (open ? ' open' : '')} aria-hidden="true">
          {G.caretDown}
        </span>
      </button>
      {open ? <div className="grid-panel-body" id={id + '-body'}>{children}</div> : null}
    </div>
  );
}

function DetailSkeleton() {
  return (
    <div aria-busy="true" aria-label="Loading the version">
      <div className="skeleton grid-skel-hero" />
      <div className="skeleton grid-skel-table" style={{ animationDelay: '.08s' }} />
      <div className="skeleton grid-skel-panel" style={{ animationDelay: '.16s' }} />
      <div className="skeleton grid-skel-panel" style={{ animationDelay: '.24s' }} />
    </div>
  );
}
