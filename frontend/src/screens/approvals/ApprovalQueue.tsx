import type { ApprovalRecord } from '../../api/types';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';

// The per-step work queue: the CALCULATED records awaiting action at the
// selected step. Dense-table pattern (mirrors the Master Payout sheet). Every
// money cell is formatMoney - a null/held figure renders as a dash, never a
// fabricated number. Click a row -> the review pane (full derivation + the
// sign-off actions).
export function ApprovalQueue({ rows, onOpen }: {
  rows: ApprovalRecord[];
  onOpen: (id: number) => void;
}) {
  return (
    <div className="ap-tablewrap mp-scroll">
      <table className="ap-table">
        <thead>
          <tr>
            <th>Policy no.</th>
            <th>Partner</th>
            <th>Product</th>
            <th>Insurer</th>
            <th className="num">Net payable</th>
            <th className="ap-th-open" />
          </tr>
          <tr className="ap-head-rule"><td colSpan={6} /></tr>
        </thead>
        <tbody>
          {rows.map((r) => (
            <tr key={r.id} className="ap-row" onClick={() => onOpen(r.id)}>
              <td className="ap-id">{r.policy_no}</td>
              <td className="ap-partner">{r.partner}</td>
              <td className="muted">{r.product_label}</td>
              <td className="muted">{r.insurer}</td>
              <td className="num mono ap-pay">{formatMoney(r.net_payable)}</td>
              <td className="num ap-open" aria-hidden="true">
                Review {G.arrow}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
