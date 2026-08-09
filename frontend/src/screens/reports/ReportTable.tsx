import type { ReportColumn, ReportRow } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { DASH, formatMoney, formatPercent } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { payoutStatusMeta } from '../master-payout/statusMeta';

// The generic report table (spec screen 9). It renders ANY report from its
// self-describing columns/rows/totals payload (core/reports.py), so there is
// one table however many reports exist. Money cells format through formatMoney (a null
// is a dash - a held / unreceived figure, never a fabricated number); a status
// column reuses the SINGLE-SOURCE payoutStatusMeta chip. A row that carries a
// record_id deep-links to its derivation drawer (the shared PayoutDrawer).
export function ReportTable({ columns, rows, totals, onOpenRecord }: {
  columns: ReportColumn[];
  rows: ReportRow[];
  totals: Record<string, string | number | null> | null;
  onOpenRecord: (recordId: number) => void;
}) {
  return (
    <div className="mp-tablewrap mp-scroll">
      <table className="mp-table rp-table">
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c.key} className={c.align === 'right' ? 'num' : ''}>
                {c.label}
              </th>
            ))}
          </tr>
          <tr className="mp-head-rule"><td colSpan={columns.length} /></tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const clickable = row.record_id !== null;
            const open = () => {
              if (row.record_id !== null) onOpenRecord(row.record_id);
            };
            return (
              <tr
                key={row.id}
                className={'rp-row' + (clickable ? ' rp-clickable' : '')}
                tabIndex={clickable ? 0 : undefined}
                aria-label={clickable
                  ? `Open ${row.cells.policy_no ?? 'record'} derivation`
                  : undefined}
                onClick={clickable ? open : undefined}
                onKeyDown={clickable ? (e) => {
                  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }
                } : undefined}
              >
                {columns.map((c) => (
                  <td key={c.key} className={cellClass(c)}>
                    {renderCell(c, row)}
                  </td>
                ))}
              </tr>
            );
          })}
        </tbody>
        {totals ? (
          <tfoot>
            <tr className="rp-total">
              {columns.map((c) => (
                <td key={c.key} className={cellClass(c)}>
                  {renderTotalCell(c, totals)}
                </td>
              ))}
            </tr>
          </tfoot>
        ) : null}
      </table>
    </div>
  );
}

function cellClass(col: ReportColumn): string {
  if (col.kind === 'money' || col.kind === 'percent') return 'num mono';
  if (col.kind === 'int') return 'num tnum';
  return '';
}

function renderCell(col: ReportColumn, row: ReportRow) {
  if (col.kind === 'status') {
    if (!row.status) return <span className="muted">{DASH}</span>;
    const m = payoutStatusMeta(row.status);
    return <StatusBadge label={m.label} fg={m.fg} bg={m.bg} glyph={m.glyph} />;
  }
  return formatByKind(col.kind, row.cells[col.key]);
}

function renderTotalCell(col: ReportColumn, totals: Record<string, string | number | null>) {
  if (col.kind === 'status') return null;
  const value = totals[col.key];
  // The Total label sits in the first text column; render it verbatim.
  if (col.kind === 'text') return value ?? '';
  return formatByKind(col.kind, value);
}

function formatByKind(kind: ReportColumn['kind'], value: string | number | null | undefined) {
  if (kind === 'money') return formatMoney(value as string | null);
  if (kind === 'percent') return formatPercent(value as string | null);
  if (kind === 'int') {
    return value === null || value === undefined ? G.dash : value;
  }
  return value === null || value === undefined || value === '' ? '' : value;
}
