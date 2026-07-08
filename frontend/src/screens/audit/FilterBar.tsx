import { useEffect, useState } from 'react';
import type { AuditFacets, AuditFilters } from '../../api/types';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { auditActionMeta } from './auditActionMeta';

// The audit filter controls. The ACTION dimension is the on-brand segmented
// control (built from the facets, so it only offers actions that actually
// occur + their whole-table counts); entity type / actor / entity id / date
// range are a compact secondary toolbar. Facet counts are over the WHOLE table
// (stable as filters narrow the rows - the same convention the payout / recon
// segmented filters use). A filter that yields nothing is handled by the parent
// (an honest empty state + a clear-filters action).

function anyActive(f: AuditFilters): boolean {
  return !!(f.action || f.entity_type || f.entity_id || f.actor
    || f.since || f.until);
}

export function FilterBar({ filters, facets, allCount, onChange }: {
  filters: AuditFilters;
  facets: AuditFacets;
  allCount: number;   // whole-table event total (the stable "All" segment count)
  onChange: (next: AuditFilters) => void;
}) {
  // entity_id is a free-text search: keep a local draft so we do not refetch on
  // every keystroke - commit on Enter or blur.
  const [entityIdDraft, setEntityIdDraft] = useState(filters.entity_id ?? '');
  useEffect(() => {
    setEntityIdDraft(filters.entity_id ?? '');
  }, [filters.entity_id]);

  const set = (patch: Partial<AuditFilters>) => {
    const next = { ...filters, ...patch };
    // Drop empty strings so they never reach the query builder as active filters.
    (Object.keys(next) as (keyof AuditFilters)[]).forEach((k) => {
      if (!next[k]) delete next[k];
    });
    onChange(next);
  };

  // The action-segment counts are over the WHOLE table (stable as filters
  // narrow the rows - the "counts over full scope" convention); "All" is their
  // sum. The current filtered view's size is shown separately in the footer.
  const actionSegments = [
    { key: '', label: 'All', count: allCount },
    ...facets.actions.map((a) => ({
      key: a.value, label: auditActionMeta(a.value).label, count: a.count,
    })),
  ];

  const commitEntityId = () => {
    const v = entityIdDraft.trim();
    if (v !== (filters.entity_id ?? '')) set({ entity_id: v || undefined });
  };

  return (
    <div className="au-filters">
      <SegmentedFilter
        segments={actionSegments}
        active={filters.action ?? ''}
        onChange={(k) => set({ action: k || undefined })}
        label="Filter the audit log by action"
        segWidth={116}
      />

      <div className="au-toolbar">
        <label className="au-field">
          <span className="au-field-label">Entity type</span>
          <select
            className="au-select"
            value={filters.entity_type ?? ''}
            onChange={(ev) => set({ entity_type: ev.target.value || undefined })}
          >
            <option value="">All</option>
            {facets.entity_types.map((t) => (
              <option key={t.value} value={t.value}>{t.value} ({t.count})</option>
            ))}
          </select>
        </label>

        <label className="au-field">
          <span className="au-field-label">Actor</span>
          <select
            className="au-select"
            value={filters.actor ?? ''}
            onChange={(ev) => set({ actor: ev.target.value || undefined })}
          >
            <option value="">All</option>
            {facets.actors.map((a) => (
              <option key={a.value} value={a.value}>{a.value} ({a.count})</option>
            ))}
            {facets.system_count > 0 ? (
              <option value="system">system ({facets.system_count})</option>
            ) : null}
          </select>
        </label>

        <label className="au-field">
          <span className="au-field-label">Entity ID</span>
          <input
            className="au-input"
            type="text"
            inputMode="numeric"
            placeholder="e.g. 1"
            value={entityIdDraft}
            onChange={(ev) => setEntityIdDraft(ev.target.value)}
            onBlur={commitEntityId}
            onKeyDown={(ev) => { if (ev.key === 'Enter') commitEntityId(); }}
          />
        </label>

        <label className="au-field">
          <span className="au-field-label">From</span>
          <input
            className="au-input au-date"
            type="date"
            value={filters.since ?? ''}
            onChange={(ev) => set({ since: ev.target.value || undefined })}
          />
        </label>

        <label className="au-field">
          <span className="au-field-label">To</span>
          <input
            className="au-input au-date"
            type="date"
            value={filters.until ?? ''}
            onChange={(ev) => set({ until: ev.target.value || undefined })}
          />
        </label>

        {anyActive(filters) ? (
          <button
            type="button"
            className="btn btn-secondary au-clear"
            onClick={() => onChange({})}
          >
            Clear filters
          </button>
        ) : null}
      </div>
    </div>
  );
}
