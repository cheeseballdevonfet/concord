import type { VendorRow } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { G } from '../../lib/glyphs';
import {
  gstLabel, orDash, rowNote, vendorRowStatusMeta,
} from './vendorLogic';

// The classified-rows table (DR-3b spec section 4.3): one row per payload
// item, in payload order. Conflict / error rows are LOUD (row tint + left
// mark + the bad-toned chip); the status chip always carries word + glyph,
// never color alone. The Reason cell renders an authored server reason
// VERBATIM (upright) and a derived forward-looking note in the app's italic
// serif; the full text lives in the drawer. Row click / Enter opens the
// drawer (the row-open control is a REAL button with the row's name).
export function VendorRowsTable({ rows, filtered, total, filterLabel, onOpen }: {
  rows: VendorRow[];
  filtered: boolean;
  total: number;
  filterLabel: string;
  onOpen: (row: VendorRow) => void;
}) {
  return (
    <div className="vs-tablewrap mp-scroll">
      <table className="vs-table">
        <thead>
          <tr>
            <th className="num" scope="col">#</th>
            <th scope="col">Vendor name</th>
            <th scope="col">Code</th>
            <th scope="col">Type</th>
            <th scope="col">GST</th>
            <th scope="col">TDS</th>
            <th scope="col">Match</th>
            <th scope="col">Matched partner</th>
            <th scope="col">Status</th>
            <th scope="col">Reason</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const meta = vendorRowStatusMeta(row.status);
            const note = rowNote(row);
            const authored = Boolean(
              row.reason || row.commit_blocked_reason);
            return (
              <tr
                key={row.id}
                className="vs-row"
                style={{
                  background: meta.row,
                  boxShadow: meta.mark === 'transparent'
                    ? undefined : 'inset 3px 0 0 ' + meta.mark,
                }}
                onClick={() => onOpen(row)}
              >
                <td className="num">{row.source_index}</td>
                <td>
                  <button
                    type="button"
                    className="vs-rowbtn"
                    onClick={(e) => { e.stopPropagation(); onOpen(row); }}
                  >
                    {row.name || G.dash}
                  </button>
                </td>
                <td className="mono">{orDash(row.vendor_code)}</td>
                <td className="mono">{orDash(row.partner_type)}</td>
                <td className="muted">{gstLabel(row.gst_registered)}</td>
                <td className="mono">{orDash(row.tds_basis)}</td>
                <td className="mono">{orDash(row.match_basis)}</td>
                <td className="muted">{orDash(row.matched_partner)}</td>
                <td>
                  <StatusBadge
                    label={meta.label}
                    fg={meta.fg}
                    bg={meta.bg}
                    glyph={meta.glyph}
                  />
                </td>
                <td
                  className={'vs-note' + (authored ? ' authored' : '')}
                  title={note}
                >
                  {note}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <div className={'vs-strap' + (filtered ? ' mono' : '')}>
        {filtered
          ? 'Showing ' + rows.length + ' of ' + total + ' rows '
            + G.middot + ' filter: ' + filterLabel
          : 'A conflict is loud here, never a footnote ' + G.dash
            + ' it stays surfaced until a human resolves it at the source.'}
      </div>
    </div>
  );
}
