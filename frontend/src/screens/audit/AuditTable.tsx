import { Fragment } from 'react';
import type { AuditEntry } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { auditActionMeta } from './auditActionMeta';
import { buildDiff } from './beforeAfter';

// The dense audit timeline table. Each row: when / who (or "system") / a redundant
// action chip / the entity (a CommissionRecord DEEP-LINKS to its derivation
// drawer; any other entity type is plain text - never a dead link) / an expand
// affordance. A row with a recorded before/after expands to a compact
// key: before -> after diff (money rendered VERBATIM - a recorded value, not a
// live figure). READ-ONLY: no row edits, deletes, or "corrects" anything - the
// UI mirrors the model's append-only guarantee (an audit log you can edit is not
// an audit log).

// Only entity types with a real screen link out (today: CommissionRecord ->
// GET /api/payouts/<id>/ derivation drawer). Others render as plain text.
const LINKABLE_ENTITY = 'CommissionRecord';

function recordIdOf(entry: AuditEntry): number | null {
  if (entry.entity_type !== LINKABLE_ENTITY) return null;
  return /^\d+$/.test(entry.entity_id) ? Number(entry.entity_id) : null;
}

export function AuditTable({ entries, expanded, onToggle, onOpenEntity }: {
  entries: AuditEntry[];
  expanded: Set<number>;
  onToggle: (id: number) => void;
  onOpenEntity: (recordId: number) => void;
}) {
  return (
    <div className="au-tablewrap">
      <table className="au-table">
        <thead>
          <tr>
            <th>Time</th>
            <th>Actor</th>
            <th>Action</th>
            <th>Entity</th>
            <th className="au-th-change">Change</th>
          </tr>
          <tr className="au-head-rule"><td colSpan={5} /></tr>
        </thead>
        <tbody>
          {entries.map((e) => {
            const meta = auditActionMeta(e.action);
            const diff = buildDiff(e.before_values, e.after_values);
            const isOpen = expanded.has(e.id);
            const recordId = recordIdOf(e);
            return (
              <Fragment key={e.id}>
                <tr className="au-row">
                  <td className="mono muted au-nowrap">{dateTimeShort(e.timestamp)}</td>
                  <td className={e.actor ? '' : 'muted'}>{e.actor ?? 'system'}</td>
                  <td>
                    <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} glyph={meta.glyph} />
                  </td>
                  <td>
                    {recordId !== null ? (
                      <button
                        type="button"
                        className="au-entity-link"
                        onClick={() => onOpenEntity(recordId)}
                        title="Open this record's derivation"
                      >
                        {e.entity_type} #{e.entity_id}
                        <span aria-hidden="true"> {G.neArrow}</span>
                      </button>
                    ) : (
                      <span className="au-entity-plain">
                        {e.entity_type} #{e.entity_id}
                      </span>
                    )}
                  </td>
                  <td className="au-th-change">
                    {diff.length > 0 ? (
                      <button
                        type="button"
                        className="au-expand"
                        aria-expanded={isOpen}
                        onClick={() => onToggle(e.id)}
                      >
                        {diff.length} change{diff.length === 1 ? '' : 's'}
                        <span className={'au-caret' + (isOpen ? ' open' : '')} aria-hidden="true">
                          {G.caretDown}
                        </span>
                      </button>
                    ) : (
                      <span className="muted" aria-hidden="true">{G.dash}</span>
                    )}
                  </td>
                </tr>
                {isOpen && diff.length > 0 ? (
                  <tr className="au-diff-tr">
                    <td colSpan={5}>
                      <div className="au-diff">
                        {diff.map((r) => (
                          <div className="au-diff-row" key={r.key}>
                            <span className="au-diff-k">{r.key}</span>
                            <span className="au-diff-vals">
                              <span className="au-diff-before">{r.before}</span>
                              <span className="au-diff-arrow" aria-hidden="true">{G.arrow}</span>
                              <span className="au-diff-after">{r.after}</span>
                            </span>
                          </div>
                        ))}
                      </div>
                    </td>
                  </tr>
                ) : null}
              </Fragment>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
