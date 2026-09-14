// ADJ-1 Partner Adjustments - the entries table. One row per entry: partner
// and kind, the reason, the typed policy (or "no policy"), the four figures
// as the server sent them, the status chip with the step it waits at, who
// raised it and when, and who signs next. A row awaiting a signature carries
// the hold tint + left mark (adjustmentsLogic supplies the tone once).
//
// Accessibility: the row is not a bare clickable <tr> - the partner cell
// holds a real <button> (the Ledger precedent), so the table keeps valid
// semantics and one accessible open control per row; Enter / Space on the
// focused button opens the drawer.
import type { AdjustmentRow } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { dateLabel, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { adjStatusMeta, nextSignerLabel, pctLabel } from './adjustmentsLogic';

function bareMoney(v: string | null): string {
  // The gross / GST / TDS columns read as bare numbers (the mockup); the
  // rupee sign rides only the net. formatMoney's grouping without the sign.
  const s = formatMoney(v);
  return s === G.dash ? s : s.replace(G.rupee, '').trim();
}

export function AdjustmentsTable({ rows, total, filtered, readOnly, onOpen }: {
  rows: AdjustmentRow[];
  total: number;
  filtered: boolean;
  readOnly: boolean;
  onOpen: (row: AdjustmentRow) => void;
}) {
  return (
    <div className="adj-tablewrap">
      <table className="adj-table">
        <caption className="sr-only">
          {filtered
            ? 'Adjustments matching the filters, ' + rows.length + ' of ' + total
            : 'Adjustments in this cycle, ' + rows.length + ' total'}
        </caption>
        <thead>
          <tr>
            <th scope="col">Partner / kind</th>
            <th scope="col">Reason</th>
            <th scope="col">Linked policy</th>
            <th scope="col" className="num">Gross</th>
            <th scope="col" className="num">GST</th>
            <th scope="col" className="num">TDS</th>
            <th scope="col" className="num">Net payable</th>
            <th scope="col">Status</th>
            <th scope="col">Raised by / on</th>
            <th scope="col">Next signer</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const meta = adjStatusMeta(row.status);
            const awaiting = row.status === 'IN_CHAIN';
            const next = nextSignerLabel(row);
            const who = row.raised_by
              ? (row.raised_by.role_label
                ? row.raised_by.role_label + ' ' + G.middot + ' ' : '')
                + row.raised_by.username
              : G.dash;
            return (
              <tr
                key={row.id}
                className={'adj-row' + (awaiting ? ' is-awaiting' : '')
                  + (row.status === 'ARCHIVED' ? ' is-archived' : '')}
                style={awaiting ? { background: meta.row } : undefined}
                onClick={() => onOpen(row)}
              >
                <td style={awaiting
                  ? { boxShadow: 'inset 3px 0 0 0 ' + meta.mark } : undefined}>
                  <button
                    type="button"
                    className="adj-rowbtn"
                    onClick={(e) => { e.stopPropagation(); onOpen(row); }}
                  >
                    {row.partner.name}
                  </button>
                  <div className="adj-cell-sub">{row.kind_label}</div>
                </td>
                <td className="adj-reason" title={row.reason}>{row.reason}</td>
                <td>
                  {row.linked_policy_no ? (
                    <span className="adj-mono">{row.linked_policy_no}</span>
                  ) : (
                    <>
                      <span aria-hidden="true">{G.dash}</span>
                      <div className="adj-cell-sub">no policy</div>
                    </>
                  )}
                </td>
                <td className="num">{bareMoney(row.gross_amount)}</td>
                <td className="num">
                  {row.gst_registered ? (
                    <>
                      {bareMoney(row.gst_amount)}
                      <div className="adj-cell-sub">{pctLabel(row.gst_pct)}</div>
                    </>
                  ) : (
                    <>
                      <span aria-hidden="true">{G.dash}</span>
                      <span className="sr-only">no GST</span>
                      <div className="adj-cell-sub">no GST</div>
                    </>
                  )}
                </td>
                <td className="num">
                  {bareMoney(row.tds_amount)}
                  <div className="adj-cell-sub">{pctLabel(row.tds_pct)}</div>
                </td>
                <td className="num adj-net">{formatMoney(row.net_payable)}</td>
                <td>
                  <div className="adj-cell-stack">
                    <span className="sr-only">Status: {row.status_label}.</span>
                    <StatusBadge
                      label={row.status_label}
                      fg={meta.fg} bg={meta.bg} glyph={meta.glyph}
                    />
                    {awaiting && row.current_step_label ? (
                      <span className="adj-cell-sub">
                        Awaiting {row.current_step_label}
                      </span>
                    ) : null}
                  </div>
                </td>
                <td>
                  <div>{who}</div>
                  <div className="adj-cell-sub">{dateLabel(row.raised_at.slice(0, 10))}</div>
                </td>
                <td>
                  <div>{next.head}</div>
                  <div className="adj-cell-sub">{next.sub}</div>
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <div className="adj-table-foot">
        {filtered
          ? 'Showing ' + rows.length + ' of ' + total + ' ' + G.middot
            + ' the strip above stays whole-cycle'
          : rows.length + (rows.length === 1 ? ' entry' : ' entries')
            + (readOnly ? ' ' + G.middot + ' read-only' : '')}
        {' '}{G.middot} Row click or Enter on the row opens the drawer.
      </div>
    </div>
  );
}
