import type { SendLog as SendLogData } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { DASH, dateTimeLabel, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';

// The send log: the batches staged for send this cycle. SEAM (b) BY
// CONSTRUCTION: every row is STAGED and NOTHING is dispatched - the banner and
// the "Staged" status say so plainly; the recipients are who a future send
// WOULD reach.
export function SendLog({ data, onOpen }: {
  data: SendLogData;
  onOpen: (partnerId: number) => void;
}) {
  if (data.rows.length === 0) {
    return (
      <div className="state">
        <div className="state-title">Nothing staged yet</div>
        <div className="state-text">
          Generate a partner&apos;s documents, then stage them for send. A staged
          batch waits here - it is never dispatched (no send path exists).
        </div>
      </div>
    );
  }
  return (
    <div className="iv-tablewrap mp-scroll">
      <table className="iv-table">
        <thead>
          <tr>
            <th>Partner</th>
            <th className="num">Net payable</th>
            <th>Would reach</th>
            <th>Staged</th>
            <th className="iv-th-status">Status</th>
          </tr>
          <tr className="iv-head-rule"><td colSpan={5} /></tr>
        </thead>
        <tbody>
          {data.rows.map((r) => (
            <tr
              key={r.batch_id}
              className="iv-row"
              tabIndex={0}
              aria-label={`Open ${r.partner} staged batch`}
              onClick={() => onOpen(r.partner_id)}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault();
                  onOpen(r.partner_id);
                }
              }}
            >
              <td className="iv-partner">
                <span className="iv-partner-name">{r.partner}</span>
                {r.run_no > 1 ? (
                  <span className="iv-partner-type">Run {r.run_no}</span>
                ) : null}
              </td>
              <td className="num mono">{formatMoney(r.net_payable)}</td>
              <td className="muted iv-recipients">
                {r.recipient_emails.length > 0
                  ? r.recipient_emails.join(', ')
                  : `${r.recipient_hint} ${G.middot} no email on file`}
              </td>
              <td className="muted">
                {r.staged_at ? dateTimeLabel(r.staged_at) : DASH}
              </td>
              <td className="iv-status-cell">
                <StatusBadge label="Staged" fg="var(--ink)" bg="var(--chip-strong)"
                  glyph={G.bullet} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
