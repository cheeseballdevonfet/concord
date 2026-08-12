// E5 Payment Ledger - the dense settlement table. One row per payout batch:
// the partner, the net, and the three independent tracks as chips over their
// evidence. A row whose PAYMENT is still Pending or Partial carries the
// status-tinted treatment so an outstanding settlement is scannable.
//
// Accessibility: the row is NOT a bare clickable <tr> - the partner cell holds
// a real <button>, so the table keeps valid semantics and one accessible open
// control per row (the app's MisMappings/VendorSync precedent, and a
// deliberate correction of the older Invoices table).
import type { LedgerRow } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import {
  compactLabel, gstStatusMeta, isOutstanding, paymentStatusMeta, tdsStatusMeta,
} from './ledgerLogic';

export function LedgerTable({ rows, filtered, total, filterLabel, onOpen }: {
  rows: LedgerRow[];
  filtered: boolean;
  total: number;
  filterLabel: string;
  onOpen: (row: LedgerRow) => void;
}) {
  return (
    <div className="lg-tablewrap">
      <table className="lg-table">
        <caption className="sr-only">
          {filtered
            ? filterLabel + ' payout batches, ' + rows.length + ' of ' + total
            : 'Payout batches settling this cycle, ' + rows.length + ' total'}
        </caption>
        <thead>
          <tr>
            <th scope="col">Partner</th>
            <th scope="col" className="num">Net payable</th>
            <th scope="col">Payment</th>
            <th scope="col">TDS</th>
            <th scope="col">GST</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => {
            const pay = paymentStatusMeta(row.payment_status);
            const tds = tdsStatusMeta(row.tds_status);
            const gst = gstStatusMeta(row.gst_status);
            const outstanding = isOutstanding(row);
            return (
              <tr
                key={row.batch_id}
                className={'lg-row' + (outstanding ? ' is-outstanding' : '')}
                style={outstanding ? { background: pay.row } : undefined}
                onClick={() => onOpen(row)}
              >
                <td
                  style={outstanding
                    ? { boxShadow: 'inset 3px 0 0 0 ' + pay.mark }
                    : undefined}
                >
                  <button
                    type="button"
                    className="lg-rowbtn"
                    onClick={(e) => { e.stopPropagation(); onOpen(row); }}
                  >
                    {row.partner}
                  </button>
                  {/* Only a supplementary run is tagged; run 1 is the norm. */}
                  {row.run_no > 1 ? (
                    <span className="lg-runtag">Run {row.run_no}</span>
                  ) : null}
                </td>
                <td className="num">
                  {formatMoney(row.net_payable)}
                  {row.drift_reason ? (
                    // PAY-1 (AUD-P1-002): this net is a SNAPSHOT and the
                    // sheet has moved under it. record_payment validates the
                    // amount against it ONCE and never re-validates, so a
                    // payment settled here against a superseded figure is
                    // simply counted as settled.
                    <span className="lg-stale" title={row.drift_reason}>
                      {G.doubleBar} STALE
                    </span>
                  ) : null}
                </td>
                <td>
                  <div className="lg-cell-stack">
                    {/* Each chip names its TRACK to a screen reader, so the
                      * glyph and the spoken meaning carry the same thing. */}
                    <span className="sr-only">
                      Payment: {row.payment_status_label}.
                    </span>
                    <StatusBadge
                      label={row.payment_status_label}
                      fg={pay.fg} bg={pay.bg} glyph={pay.glyph}
                    />
                    {/* A not-yet-paid amount is a DASH, never a fabricated 0. */}
                    <span className="lg-cell-sub">
                      {formatMoney(row.amount_paid)}
                    </span>
                  </div>
                </td>
                <td>
                  <div className="lg-cell-stack">
                    <span className="lg-cell-sub">{formatMoney(row.tds)}</span>
                    <span className="sr-only">
                      TDS deposit: {row.tds_status_label}.
                    </span>
                    <StatusBadge
                      label={row.tds_status_label}
                      fg={tds.fg} bg={tds.bg} glyph={tds.glyph}
                    />
                  </div>
                </td>
                <td>
                  {/* The dense column drops the trailing parenthetical; the
                    * drawer keeps the server's full wording, and so does the
                    * screen-reader text. */}
                  <span className="sr-only">
                    GST deposit: {row.gst_status_label}.
                  </span>
                  <StatusBadge
                    label={compactLabel(row.gst_status_label)}
                    fg={gst.fg} bg={gst.bg} glyph={gst.glyph}
                  />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <div className="lg-table-foot">
        Outstanding rows stay tinted {G.dash} a not-yet-paid amount is a dash,
        never a fabricated zero.
      </div>
    </div>
  );
}
