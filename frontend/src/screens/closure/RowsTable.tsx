import type { IngestionRow } from '../../api/types';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { ROW_STATUS_META } from './rowStatusMeta';

// The staged-rows table (U-3): every parsed source row with its validation
// outcome. Raw -> resolved names render together so an operator sees WHAT
// the normaliser did (provenance); a row's reason (a non-VALID row's fix,
// or a VALID row's NOTE since s107 follow-on 45) renders
// verbatim (the backend's reasons explain the fix - never re-worded into
// something vaguer). Money is displayed as received; a missing value is a
// dash, never a zero.
export function RowsTable({ rows }: { rows: IngestionRow[] }) {
  return (
    <div className="cl-table-wrap mp-scroll">
      <table className="cl-table">
        <thead>
          <tr>
            <th scope="col" className="cl-th-num">Row</th>
            <th scope="col">Policy no.</th>
            <th scope="col">Product</th>
            <th scope="col">Partner</th>
            <th scope="col">Insurer</th>
            <th scope="col" className="cl-th-money">Net premium</th>
            <th scope="col">Status</th>
            <th scope="col" className="cl-th-reason">Reason / fix</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const meta = ROW_STATUS_META[r.status];
            return (
              <tr key={r.id} className={meta.rowClass}>
                <td className="cl-td-num mono">{r.source_row_number}</td>
                <td className="mono">{r.policy_no || G.dash}</td>
                <td>{r.product || G.dash}</td>
                <td>
                  <NamePair raw={r.partner_raw} resolved={r.resolved_partner} />
                </td>
                <td>
                  <NamePair raw={r.insurer_raw} resolved={r.resolved_insurer} />
                </td>
                <td className="cl-td-money mono">
                  {r.net_premium === null ? G.dash : formatMoney(r.net_premium)}
                </td>
                <td>
                  <span className={'cl-chip ' + meta.chipClass}>
                    <span aria-hidden="true">{meta.glyph}</span> {meta.label}
                  </span>
                </td>
                <td className="cl-td-reason" title={r.reason || undefined}>
                  {r.reason || G.dash}
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

// raw -> resolved rendering: the resolved canonical name leads; the raw
// spelling shows underneath when it differs (what the normaliser mapped).
function NamePair({ raw, resolved }: { raw: string; resolved: string | null }) {
  if (!resolved) {
    return <span>{raw || G.dash}</span>;
  }
  const differs = raw.trim().toLowerCase() !== resolved.trim().toLowerCase();
  return (
    <span className="cl-namepair">
      <span>{resolved}</span>
      {differs ? <span className="cl-nameraw">from {G.quoteL}{raw}{G.quoteR}</span> : null}
    </span>
  );
}
