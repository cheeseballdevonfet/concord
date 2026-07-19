// DR-1b: the mappings table (presentational). Row-open is a REAL button on the
// name cell (one explicit accessible name per row; a bare <tr> is never the
// control - spec a11y rule), with the whole row clickable as a pointer
// convenience. The "Mapped columns" chips reuse the SAME chipFor rule as the
// drawer (mappingLogic single source); each tiny chip carries visually-hidden
// text naming target + state + header.
import { StatusBadge } from '../../components/StatusBadge';
import { dateLabel } from '../../lib/format';
import type { MisMapping } from '../../api/types';
import {
  CANONICAL_TARGETS, CHIP_TONES, chipFor, mappingStatusMeta,
} from './mappingLogic';

export function MappingTable({ rows, canEdit, onOpen, onQuick }: {
  rows: MisMapping[];
  canEdit: boolean;
  onOpen: (id: number) => void;
  onQuick: (id: number, kind: 'archive' | 'unarchive') => void;
}) {
  return (
    <div className="mm-tablewrap mp-scroll">
      <table className="mm-table">
        <thead>
          <tr>
            <th>Name</th>
            <th>Insurer</th>
            <th>Sheet</th>
            <th className="num">Header row</th>
            <th>Mapped columns</th>
            <th>Status</th>
            <th>Updated</th>
            {canEdit ? <th className="mm-th-actions">Actions</th> : null}
          </tr>
        </thead>
        <tbody>
          {rows.map((m) => {
            const archived = !m.is_active;
            const pinned = m.insurer_id !== null;
            const status = mappingStatusMeta(m.is_active);
            return (
              <tr
                key={m.id}
                className={'mm-row' + (archived ? ' archived' : '')}
                onClick={() => onOpen(m.id)}
              >
                <td className="mm-name-cell">
                  <button
                    type="button"
                    className="mm-rowbtn"
                    aria-label={(canEdit ? 'Edit mapping ' : 'View mapping ')
                      + m.name}
                    onClick={(e) => { e.stopPropagation(); onOpen(m.id); }}
                  >
                    {m.name}
                  </button>
                </td>
                <td className="muted">
                  {m.insurer ?? 'Generic (shared)'}
                </td>
                <td className="muted mono">
                  {m.sheet_name.trim() ? m.sheet_name : 'First sheet'}
                </td>
                <td className="num mono">{m.header_row_index + 1}</td>
                <td>
                  <div className="mm-chiprow">
                    {CANONICAL_TARGETS.map((t) => {
                      const chip = chipFor(
                        t.key, m.column_map[t.key] ?? '', pinned);
                      const tone = CHIP_TONES[chip.kind];
                      return (
                        <span key={t.key} className="mm-chip">
                          <StatusBadge
                            label={t.abbr} fg={tone.fg} bg={tone.bg}
                            glyph={tone.glyph}
                          />
                          <span className="sr-only">{chip.sr}</span>
                        </span>
                      );
                    })}
                  </div>
                </td>
                <td>
                  <StatusBadge
                    label={status.label} fg={status.fg} bg={status.bg}
                    glyph={status.glyph}
                  />
                </td>
                <td className="muted mono mm-updated">
                  {'Last updated ' + dateLabel(m.updated_at.slice(0, 10))}
                </td>
                {canEdit ? (
                  <td className="mm-quick-cell">
                    <button
                      type="button"
                      className="btn btn-secondary mm-btn-sm"
                      aria-label={(archived ? 'Restore mapping '
                        : 'Archive mapping ') + m.name}
                      onClick={(e) => {
                        e.stopPropagation();
                        onQuick(m.id, archived ? 'unarchive' : 'archive');
                      }}
                    >
                      {archived ? 'Restore' : 'Archive'}
                    </button>
                  </td>
                ) : null}
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
