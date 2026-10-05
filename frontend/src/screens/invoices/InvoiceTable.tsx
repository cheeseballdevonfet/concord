import type { InvoiceRow } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { DASH, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { invoiceStatusMeta } from './invoiceStatusMeta';

// The per-partner payout-batch table (spec screen 8). Columns: Partner + type
// tag / GST / Documents / Policies / Net payable / Status. An on-hold partner
// shows a dash for the net (never a fabricated 0). Click a row -> the batch
// drawer.
export function InvoiceTable({ rows, onOpen }: {
  rows: InvoiceRow[];
  onOpen: (partnerId: number) => void;
}) {
  return (
    <div className="iv-tablewrap mp-scroll">
      <table className="iv-table">
        <thead>
          <tr>
            <th>Partner</th>
            <th>GST</th>
            <th className="num">Documents</th>
            <th className="num">Policies</th>
            <th className="num">Net payable</th>
            <th className="iv-th-status">Status</th>
          </tr>
          <tr className="iv-head-rule"><td colSpan={6} /></tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const m = invoiceStatusMeta(r.status);
            const onHold = r.status === 'on_hold';
            return (
              <tr
                key={r.partner_id}
                className="iv-row"
                tabIndex={0}
                aria-label={`Open ${r.partner} payout batch`}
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
                  <span className="iv-partner-type">{r.partner_type_label}</span>
                  {!r.is_payable ? (
                    // PAY-7 (AUD-P6-001): generate REFUSES this partner and
                    // the run skips its policies. Enforced since s91, said
                    // out loud since s97 - a rule nobody can see reads as the
                    // platform silently dropping a partner.
                    <span
                      className="iv-nonpayable"
                      title={r.non_payable_reason ?? 'Marked non-payable'}
                    >
                      NON-PAYABLE
                    </span>
                  ) : null}
                </td>
                <td>
                  <span className={'iv-gst' + (r.gst_registered ? ' on' : '')}>
                    {r.gst_registered ? 'GST' : 'Non-GST'}
                  </span>
                </td>
                <td className="num mono muted">
                  {r.documents > 0 ? r.documents : DASH}
                </td>
                <td className="num mono">
                  {r.policies}
                  {r.held_count > 0 ? (
                    <span className="iv-held-note" title={`${r.held_count} held / excluded`}>
                      {' '}{G.middot} {r.held_count} held
                    </span>
                  ) : null}
                  {r.carried_in && r.carried_in.count > 0 ? (
                    // LATE-RELEASE-1: of these, the policies carried in from
                    // an earlier month. Informational - nothing is wrong
                    // with them - so never the hold colour.
                    <span className="iv-carry-note" title={r.carried_in.note ?? undefined}>
                      {' '}{G.middot} {r.carried_in.count} carried
                    </span>
                  ) : null}
                </td>
                <td className={'num mono iv-net' + (onHold ? ' held' : '')}>
                  {onHold || r.net_payable === null ? DASH
                    : formatMoney(r.net_payable)}
                  {r.held_5050_count > 0 && r.held_5050_total !== null ? (
                    // E7: the 50/50 renewal-hold rollup - withheld money is
                    // LOUD on the row, never folded away into the net.
                    <span
                      className="iv-hold5050-note"
                      title={`50/50 renewal hold - ${r.held_5050_count} health renewal${r.held_5050_count === 1 ? '' : 's'}`}
                    >
                      {' '}{G.doubleBar} {formatMoney(r.held_5050_total)} held
                    </span>
                  ) : null}
                  {r.hold_blocked_reason ? (
                    <span className="iv-hold5050-note" title={r.hold_blocked_reason}>
                      {' '}{G.doubleBar} hold % unset
                    </span>
                  ) : null}
                  {r.generate_blocked_reason ? (
                    // Slice 1: this batch has left the building (staged / sent
                    // / settled) or a supplementary run exists - it can never
                    // be re-footed. The server's reason rides the title.
                    <span
                      className="iv-hold5050-note"
                      title={r.generate_blocked_reason}
                    >
                      {' '}{G.doubleBar} locked
                    </span>
                  ) : null}
                  {r.reconcile_blocked_reason ? (
                    // LEDGER-UX-1: a payable member was never checked against
                    // an insurer statement, so generate refuses. The server's
                    // sentence - the one it refuses with - rides the title.
                    <span
                      className="iv-hold5050-note"
                      title={r.reconcile_blocked_reason}
                    >
                      {' '}{G.doubleBar} not reconciled
                    </span>
                  ) : null}
                  {r.drift_reason ? (
                    // PAY-1 (AUD-P1-002): the sheet has MOVED under this
                    // footed batch. LOUDER than the other notes on purpose -
                    // it is the one that costs a partner money, and the
                    // server refuses to stage it.
                    <span className="iv-stale-note" title={r.drift_reason}>
                      {' '}{G.doubleBar} STALE - re-generate
                    </span>
                  ) : null}
                  {r.carried_forward && r.carried_forward.waiting > 0 ? (
                    // LATE-RELEASE-1: payable policies released after this
                    // payout closed. Nothing pays them until the partner's
                    // next payout is generated - LOUD on the row.
                    <span className="iv-hold5050-note" title={r.carried_forward.note}>
                      {' '}{G.doubleBar} {r.carried_forward.waiting} waiting for next payout
                    </span>
                  ) : null}
                  {r.carried_in && r.carried_in.held_back.length > 0 ? (
                    <span
                      className="iv-hold5050-note"
                      title={r.carried_in.held_back.map((h) => h.reason).join(' ')}
                    >
                      {' '}{G.doubleBar} {r.carried_in.held_back.length} held back
                    </span>
                  ) : null}
                  {r.unapproved_count > 0 ? (
                    // s71: money nobody has signed. The figure is correct;
                    // the signature is missing - and that must be visible on
                    // the row, not only inside the document.
                    <span
                      className="iv-hold5050-note"
                      title={`${r.unapproved_count} of ${r.policies} paid policies carry no approval - send them for approval from the Master Payout sheet`}
                    >
                      {' '}{G.doubleBar} {r.unapproved_count} unapproved
                    </span>
                  ) : null}
                </td>
                <td className="iv-status-cell">
                  <StatusBadge label={m.label} fg={m.fg} bg={m.bg} glyph={m.glyph} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
