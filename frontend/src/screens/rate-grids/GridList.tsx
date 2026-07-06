import { Fragment } from 'react';
import type { GridDocument } from './synthesize';
import { PRODUCT_ORDER, productLabel } from './synthesize';
import { gridStatusMeta } from './statusMeta';
import { StatusBadge } from '../../components/StatusBadge';
import { dayMonthLabel } from '../../lib/format';

function listEff(doc: GridDocument): string {
  const dm = dayMonthLabel(doc.effectiveMonth);
  if (doc.status === 'active') return 'eff ' + dm;
  if (doc.status === 'scheduled') return 'from ' + dm;
  return 'ended ' + dm;
}

// Left master list, grouped by product (shipped default). Selecting an item
// loads its detail on the right.
export function GridList({ docs, selectedId, onSelect }: {
  docs: GridDocument[];
  selectedId: string | null;
  onSelect: (id: string) => void;
}) {
  const groups = PRODUCT_ORDER
    .map((p) => ({
      product: p,
      label: productLabel(p),
      items: docs.filter((d) => d.product === p),
    }))
    .filter((g) => g.items.length > 0);

  return (
    <div className="grid-list">
      <div className="grid-list-head">
        <h2 className="grid-list-title">All grids</h2>
        <span className="grid-list-count">{docs.length}</span>
      </div>
      <div className="grid-list-body mp-scroll">
        {groups.map((g) => (
          <Fragment key={g.product}>
            <div className="grid-list-group">{g.label}</div>
            {g.items.map((doc) => {
              const m = gridStatusMeta(doc.status);
              const sel = doc.id === selectedId;
              return (
                <button
                  key={doc.id}
                  type="button"
                  className={'grid-list-item' + (sel ? ' selected' : '')}
                  aria-current={sel ? 'true' : undefined}
                  onClick={() => onSelect(doc.id)}
                >
                  <div className="grid-list-row">
                    <span className="grid-list-id">{doc.id}</span>
                    <span className="grid-list-ver">v{doc.version}</span>
                  </div>
                  <div className="grid-list-row">
                    <StatusBadge label={m.label} fg={m.fg} bg={m.bg} />
                    <span className="grid-list-eff">{listEff(doc)}</span>
                  </div>
                </button>
              );
            })}
          </Fragment>
        ))}
      </div>
    </div>
  );
}
