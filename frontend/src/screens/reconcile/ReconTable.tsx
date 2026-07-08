import type { ReconItem } from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import { formatMoney, formatSignedMoney, dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { reconResultMeta } from './reconStatusMeta';

// The per-run reconciliation table (spec screen 6 columns; dense-table pattern
// shared with Master Payout / Approvals). Master-Payout value (outgoing) vs
// insurer-MIS value (incoming), the variance (incoming - outgoing), the LOUD
// result badge, and the hold reason. A null / withheld figure renders as a
// dash, never a fabricated number (NO SILENT WRONG PAYOUT). Row loudness (tint
// + left mark) keys on the CURRENT hold state (hold_state === 'OPEN'), NOT the
// sticky payout_hold flag - so a released record reads calm + cleared, staying
// consistent with the Master Payout / drawer display. Click a row -> the shared
// derivation drawer (via the record id).
function varColor(margin: string | null): string {
  if (margin === null) return 'var(--ink)';
  return parseFloat(margin) < 0 ? 'var(--bad)' : 'var(--ink)';
}

function HoldCell({ item }: { item: ReconItem }) {
  if (!item.payout_hold) {
    return <span className="rc-hold-clean" aria-hidden="true">{G.dash}</span>;
  }
  if (item.hold_state === 'RELEASED') {
    return (
      <span className="rc-hold-released">
        {G.check} Released{item.released_by ? ` by ${item.released_by}` : ''}
        {item.released_at ? ` ${G.middot} ${dateTimeShort(item.released_at)}` : ''}
      </span>
    );
  }
  if (item.hold_state === 'SUPERSEDED') {
    return <span className="rc-hold-superseded">Superseded by a later run</span>;
  }
  return <span className="rc-hold-open">{item.hold_reason}</span>;
}

export function ReconTable({ rows, onOpen }: {
  rows: ReconItem[];
  onOpen: (recordId: number) => void;
}) {
  return (
    <div className="rc-tablewrap mp-scroll">
      <table className="rc-table">
        <thead>
          <tr>
            <th>Policy no.</th>
            <th>Partner</th>
            <th className="num">Master payout</th>
            <th className="num">Insurer MIS</th>
            <th className="num">Variance</th>
            <th>Result</th>
            <th>Hold reason</th>
          </tr>
          <tr className="rc-head-rule"><td colSpan={7} /></tr>
        </thead>
        <tbody>
          {rows.map((r) => {
            const meta = reconResultMeta(r.match_result);
            // Loudness follows the CURRENT hold (OPEN), not match_result alone:
            // a released mismatch is no longer tinted (it reads as cleared).
            const held = r.hold_state === 'OPEN';
            return (
              <tr
                key={r.id}
                className="rc-row"
                style={{ background: held ? meta.row : 'transparent' }}
                role="button"
                tabIndex={0}
                aria-label={`Reconciliation detail for ${r.policy_no} ${G.middot} ${meta.label}`}
                onClick={() => onOpen(r.commission_record)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter' || e.key === ' ') {
                    e.preventDefault();
                    onOpen(r.commission_record);
                  }
                }}
              >
                <td
                  className="rc-id"
                  style={{ borderLeft: `3px solid ${held ? meta.mark : 'transparent'}` }}
                >
                  {r.policy_no}
                </td>
                <td className="rc-partner">{r.partner}</td>
                <td className="num mono">{formatMoney(r.outgoing_commission)}</td>
                <td className="num mono">{formatMoney(r.incoming_commission)}</td>
                <td className="num mono" style={{ color: varColor(r.commission_margin) }}>
                  {formatSignedMoney(r.commission_margin)}
                </td>
                <td className="rc-result">
                  <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} glyph={meta.glyph} />
                </td>
                <td className="rc-hold">
                  <HoldCell item={r} />
                </td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}
