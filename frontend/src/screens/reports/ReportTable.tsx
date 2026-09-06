import type { ReactNode } from 'react';
import type { PayoutDisplayStatus, ReportColumn, ReportRow } from '../../api/types';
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
//
// REC-1 (GAP-S5a screens): two OPTIONAL props, both off by default so every
// existing report renders exactly as before. `statusMeta` lets a report bring
// its own chip vocabulary (the Recovery report's RecoveryStatus; the chip's
// LABEL is the server's own cell text when the row carries one, so the D-35
// flag and the applied-batch month read the same on the table and in the
// export). `actions` appends one ACTIONS column - the Recovery report's
// Finance acts on OPEN rows - whose cells never open the row.

export interface ReportStatusMeta {
  label: string;
  fg: string;
  bg: string;
  glyph?: string;
}

export interface ReportActions {
  label: string;
  /** null / undefined = no action on this row (a dash). */
  render: (row: ReportRow) => ReactNode;
}

function defaultStatusMeta(row: ReportRow): ReportStatusMeta {
  const m = payoutStatusMeta(row.status as PayoutDisplayStatus);
  return { label: m.label, fg: m.fg, bg: m.bg, glyph: m.glyph };
}

export function ReportTable({ columns, rows, totals, onOpenRecord, statusMeta, actions }: {
  columns: ReportColumn[];
  rows: ReportRow[];
  totals: Record<string, string | number | null> | null;
  onOpenRecord: (recordId: number) => void;
  statusMeta?: (row: ReportRow) => ReportStatusMeta;
  actions?: ReportActions | null;
}) {
  const meta = statusMeta ?? defaultStatusMeta;
  const colCount = columns.length + (actions ? 1 : 0);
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
            {actions ? <th className="rp-actions-head">{actions.label}</th> : null}
          </tr>
          <tr className="mp-head-rule"><td colSpan={colCount} /></tr>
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
                className={'rp-row' + (clickable ? ' rp-clickable' : '')
                  + (row.loud ? ' rp-loud' : '')}
                tabIndex={clickable ? 0 : undefined}
                aria-label={clickable
                  ? `Open ${row.cells.policy_no ?? 'record'} derivation`
                  : undefined}
                onClick={clickable ? open : undefined}
                onKeyDown={clickable ? (e) => {
                  // A key pressed on an action button inside the row is the
                  // button's, not the row's.
                  if (e.target !== e.currentTarget) return;
                  if (e.key === 'Enter' || e.key === ' ') { e.preventDefault(); open(); }
                } : undefined}
              >
                {columns.map((c) => (
                  <td key={c.key} className={cellClass(c)}>
                    {renderCell(c, row, meta)}
                  </td>
                ))}
                {actions ? (
                  <td
                    className="rp-actions"
                    onClick={(e) => e.stopPropagation()}
                  >
                    {actions.render(row) ?? <span className="muted">{DASH}</span>}
                  </td>
                ) : null}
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
              {actions ? <td /> : null}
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

function renderCell(
  col: ReportColumn, row: ReportRow, meta: (row: ReportRow) => ReportStatusMeta,
) {
  if (col.kind === 'status') {
    if (!row.status) return <span className="muted">{DASH}</span>;
    const m = meta(row);
    const text = row.cells[col.key];
    const label = typeof text === 'string' && text ? text : m.label;
    return <StatusBadge label={label} fg={m.fg} bg={m.bg} glyph={m.glyph} />;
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
