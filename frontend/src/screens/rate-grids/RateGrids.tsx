import { useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type { CalcConfig, RateGridCell } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { ImportIcon, PlusIcon } from '../../shell/icons';
import { G } from '../../lib/glyphs';
import { SegmentedFilter } from './SegmentedFilter';
import { GridList } from './GridList';
import { GridDetail } from './GridDetail';
import {
  PRODUCT_ORDER, countByStatus, synthesizeGrids,
} from './synthesize';
import type { GridStatus } from './synthesize';
import './grids.css';

type Filter = 'all' | GridStatus;

// Rate Grids (spec screen 4 / M2). The one screen both designed and fully
// backed today. LOOK from the Rate Grids prototype; CONTENT + DATA from
// /api/grids/ (flat cells -> documents via ./synthesize) + /api/config/.
export function RateGrids() {
  const { cycle } = useOutletContext<ShellContext>();
  const [cells, setCells] = useState<RateGridCell[] | null>(null);
  const [config, setConfig] = useState<CalcConfig | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<Filter>('all');
  const [selectedId, setSelectedId] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    setCells(null);
    setConfig(null); // drop stale config so the tier/GST show skeleton/dash
    setError(null);
    api.getGrids()
      .then((d) => { if (alive) setCells(d); })
      .catch((e) => {
        if (alive) {
          setError(e instanceof ApiError ? e.message : 'Failed to load grids.');
        }
      });
    api.getConfig(cycle)
      .then((c) => { if (alive) setConfig(c); })
      .catch(() => { if (alive) setConfig(null); });
    return () => { alive = false; };
  }, [cycle]);

  const docs = useMemo(
    () => (cells ? synthesizeGrids(cells, cycle) : []), [cells, cycle]);
  const counts = useMemo(() => countByStatus(docs), [docs]);
  const visible = useMemo(
    () => (filter === 'all' ? docs : docs.filter((d) => d.status === filter)),
    [docs, filter]);

  // Default selection follows the list's render order (product-grouped), and
  // within a product prefers the in-force ACTIVE grid over a scheduled/expired
  // one - so the screen opens on the grid actually applied this cycle.
  const defaultDoc = useMemo(() => {
    for (const p of PRODUCT_ORDER) {
      const active = visible.find((x) => x.product === p && x.status === 'active');
      if (active) return active;
    }
    for (const p of PRODUCT_ORDER) {
      const any = visible.find((x) => x.product === p);
      if (any) return any;
    }
    return visible[0] ?? null;
  }, [visible]);
  const selected = visible.find((d) => d.id === selectedId) ?? defaultDoc;

  const segments = [
    { key: 'all', label: 'All', count: counts.all },
    { key: 'active', label: 'Active', count: counts.active },
    { key: 'scheduled', label: 'Scheduled', count: counts.scheduled },
    { key: 'expired', label: 'Expired', count: counts.expired },
  ];

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load rate grids</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (cells === null) {
    return (
      <div className="state" aria-busy="true">
        <div className="state-title">Loading rate grids...</div>
        <div className="state-text">
          Fetching versioned rate cells from the commission engine.
        </div>
      </div>
    );
  }
  if (docs.length === 0) {
    return (
      <div className="state">
        <div className="state-title">No rate grids yet</div>
        <div className="state-text">
          Upload a monthly referral-rate grid to get started. A policy that
          matches no grid row is held for Operations, never rated at a guess.
        </div>
      </div>
    );
  }

  return (
    <div>
      <div className="grids-toolbar">
        <SegmentedFilter
          segments={segments}
          active={filter}
          onChange={(k) => setFilter(k as Filter)}
          label="Filter grids by status"
        />
        <div className="grids-toolbar-actions">
          <span className="pill-static" title="Insurer filter - coming in a later sprint">
            Insurer {G.caretDown}
          </span>
          <span className="toolbar-divider" aria-hidden="true" />
          <button className="btn btn-toolbar" disabled title="CSV import - coming in a later sprint">
            <ImportIcon />Import CSV
          </button>
          <button className="btn btn-primary" disabled title="Grid creation - coming in a later sprint">
            <PlusIcon />New grid
          </button>
        </div>
      </div>

      {visible.length === 0 ? (
        <div className="state">
          <div className="state-title">No {filter} grids</div>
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
        <div className="grids-md">
          <GridList
            docs={visible}
            selectedId={selected?.id ?? null}
            onSelect={setSelectedId}
          />
          {selected && <GridDetail doc={selected} config={config} />}
        </div>
      )}
    </div>
  );
}
