import { Link } from 'react-router-dom';
import type { AuditEvent, PartnerType, PayoutDetail } from '../api/types';
import { StatusBadge } from './StatusBadge';
import { dateLabel, dateTimeShort, formatMoney, formatPercent, formatSignedMoney, monthLabel } from '../lib/format';
import { G } from '../lib/glyphs';
import { payoutStatusMeta } from '../screens/master-payout/statusMeta';
import './chainview.css';

// The record's explainability body, SHARED verbatim by the Master Payout drawer
// and the Approvals review pane so a figure is derived and read identically
// wherever it appears (a single source for the calc-chain + reconciliation +
// audit-timeline rendering). The UI only SEQUENCES already-computed,
// server-authoritative snapshots; it recomputes nothing, and a HELD / unresolved
// record halts the chain at "unresolved" with no fabricated payable
// (NO SILENT WRONG PAYOUT). Both screens pass the SAME PayoutDetail payload
// (GET /api/payouts/:id/).

const PARTNER_TYPE_SHORT: Record<PartnerType, string> = {
  TYPE_1: 'Type 1', TYPE_2: 'Type 2',
};
const TDS_BASIS_SHORT: Record<string, string> = {
  ORGANISATION: 'Org', INDIVIDUAL: 'Individual',
};

function partnerTypeText(d: PayoutDetail): string {
  // The partner tier (85% / 70% slab) is baked into the per-partner-type grid
  // rate now - the partner TYPE selects which grid is read; there is no separate
  // tier multiplier to show (session-20 candidate re-bless).
  return PARTNER_TYPE_SHORT[d.partner_type] ?? d.partner_type;
}
function tdsText(d: PayoutDetail): string {
  return `${TDS_BASIS_SHORT[d.tds_basis] ?? d.tds_basis} `
    + `${G.middot} ${formatPercent(d.tds_pct)}`;
}

interface ChainRow {
  k: string; v: string; strong?: boolean; muted?: boolean;
  hold?: boolean; withheld?: boolean;
}

function buildChain(d: PayoutDetail, gstPct: string | null): ChainRow[] {
  // s107 motor release: the chain starts at the TRUE referral base - an
  // OD-basis motor row multiplies od_amount (server-authored provenance),
  // and printing net premium there would make the arithmetic not foot.
  const base = d.calc_base;
  const rows: ChainRow[] = [
    {
      k: base?.label ?? 'Net premium',
      v: formatMoney(base?.value ?? d.net_premium),
      strong: true,
    },
  ];
  if (d.rate_used === null) {
    rows.push({ k: `${G.times} Referral rate`, v: 'unresolved', hold: true });
    rows.push({ k: 'Net payable', v: `${G.dash}  held`, muted: true });
    return rows;
  }
  const gridSuffix = d.rate_grid ? `  ${G.middot}  ${d.rate_grid.label}` : '';
  // s101/s102: a figure that is NOT the grid cell's must say so ON THE
  // CHAIN ROW, where the figure is read - a rule (the SAAS 5%) or an
  // audited EDIT (her sheet's 4%). Server-authored flags; worded once here.
  const ruleSuffix = d.rule_priced
    ? `  ${G.middot}  by rule ${d.rule_priced.code}` : '';
  const edited = d.money_edited;
  const editedRate = edited && edited.before.rate_used != null
    ? `  ${G.middot}  EDITED at ${edited.step}, was ${formatPercent(edited.before.rate_used)}`
    : edited ? `  ${G.middot}  EDITED at ${edited.step}` : '';
  const gstLabel = d.gst_registered
    ? `${G.plus} GST ${formatPercent(gstPct)}`
    : `${G.plus} GST (partner not GST-registered)`;
  rows.push({
    k: `${G.times} Referral rate`,
    v: formatPercent(d.rate_used) + ruleSuffix + gridSuffix + editedRate,
    muted: !edited && !d.rule_priced,
    hold: !!edited,
  });
  rows.push({ k: `${G.divide} (1 + GST ${formatPercent(gstPct)})`, v: 'grid rate is GST-inclusive', muted: true });
  rows.push({ k: '= Gross referral', v: formatMoney(d.gross_referral), strong: true });
  rows.push({ k: gstLabel, v: `${G.plus}${formatMoney(d.gst_amount)}`, muted: true });
  rows.push({ k: '= Final referral', v: formatMoney(d.final_referral), muted: true });
  rows.push({ k: `${G.minus} TDS ${G.middot} ${tdsText(d)}`, v: `${G.minus}${formatMoney(d.tds_amount)}`, muted: true });
  const withheld = d.display_status !== 'reconciled';
  const editedNet = edited && edited.before.net_payable != null
    ? `  ${G.middot}  EDITED, was ${formatMoney(edited.before.net_payable)}` : '';
  rows.push({ k: '= Net payable', v: formatMoney(d.net_payable) + editedNet, strong: true, withheld });
  if (d.payout_hold) {
    // E7: the payout-layer withholding is provenance ON the chain - the
    // record's figures above stay the full engine numbers; the batch pays
    // the split (GST/TDS on the paid half - server-derived, never here).
    rows.push({
      k: `${G.doubleBar} ${d.payout_hold.kind_label} (${d.payout_hold.hold_pct}% of gross)`,
      v: `${formatMoney(d.payout_hold.held_amount)} held at payout`,
      hold: true,
    });
  }
  return rows;
}

function reasonBanner(d: PayoutDetail): { title: string; body: string } | null {
  // REC-1: a recorded cancellation outranks the generic hold wording - the
  // hold reason IS the cancellation, so say it in the mockup's words: who
  // recorded it, when, from where, and what happened to the money.
  if (d.cancellation) {
    const c = d.cancellation;
    const r = c.recovery;
    const who = r?.recorded_by ? `Recorded by ${r.recorded_by}` : 'Recorded';
    const from = c.source_label.charAt(0).toLowerCase() + c.source_label.slice(1);
    const lead = `${who} on ${dateLabel(c.cancelled_on)} from the ${from}`
      + (c.reference ? ` (${c.reference})` : '') + '.';
    if (!r || r.status === 'NOTHING_PAID') {
      return {
        title: 'Held ' + G.dash + ' the policy was cancelled',
        body: lead + ' The record had not been paid, so nothing is recovered.',
      };
    }
    const paid = `The paid figures (${formatMoney(r.net_payable)} net)`;
    const outcome = r.status === 'APPLIED' && r.applied_batch_month
      ? `${paid} were netted in the ${monthLabel(r.applied_batch_month)} payout.`
      : r.status === 'RECOVERED_DIRECT'
        ? `${paid} were recovered directly${r.settled_on ? ' on ' + dateLabel(r.settled_on) : ''}`
          + `${r.settled_reference ? ' (' + r.settled_reference + ')' : ''}.`
        : r.status === 'WRITTEN_OFF'
          ? `${paid} were written off.`
          : `${paid} are an open recovery, netting against the partner's next `
            + `payout from ${monthLabel(r.recovery_cycle)}`
            + (r.direct_due ? ` ${G.dash} due for direct recovery (D-35).` : '.');
    return {
      title: 'Cancelled ' + G.dash + ' a recovery is on record',
      body: lead + ' ' + outcome,
    };
  }
  if (d.hold_reason) {
    return { title: 'Calculation held', body: d.hold_reason };
  }
  const r = d.reconciliation;
  // Gate on the OPEN hold state, NOT the sticky payout_hold flag: release_hold
  // leaves payout_hold=True and only flips hold_state to RELEASED, and
  // display_status treats a non-OPEN item as cleared ('reconciled'). Keying the
  // banner on hold_state keeps it consistent - a released record shows no stale
  // "mismatch" banner under a green Reconciled badge.
  if (r && r.hold_state === 'OPEN' && r.hold_reason) {
    const title = r.match_result === 'MISMATCH'
      ? 'Reconciliation mismatch'
      : 'Awaiting insurer MIS';
    return { title, body: r.hold_reason };
  }
  return null;
}

function reconVarColor(margin: string | null): string {
  if (margin === null) return 'var(--ink)';
  return parseFloat(margin) < 0 ? 'var(--bad)' : 'var(--ink)';
}

function auditDot(kind: string, result?: string): string {
  if (kind === 'calc') return 'var(--ok)';
  if (kind === 'hold') return 'var(--hold)';
  if (kind === 'release') return 'var(--ok)';
  // E5 ledger: a recorded compliance fact (payment / TDS / GST deposit). Calm
  // ok-toned - it records what already happened; it settles nothing itself.
  if (kind === 'ledger') return 'var(--ok)';
  if (kind === 'recon') {
    if (result === 'Matched') return 'var(--ok)';
    if (result === 'Mismatch') return 'var(--bad)';
    return 'var(--hold)';
  }
  return 'var(--faint)'; // approval steps
}

/** The reason banner (hold / mismatch) - LOUD, colored, first in the body. */
/** s102: the two provenance notes a reader must see BEFORE the figures,
 *  identical in the payout drawer and the approval pane - a rule-priced
 *  figure and an audited money EDIT. Server-authored sentences, verbatim. */
export function ProvenanceNotes({ detail }: { detail: PayoutDetail }) {
  return (
    <>
      {detail.rule_priced ? (
        <div className="cv-note cv-note-rule" role="note">
          <strong>Priced by rule {detail.rule_priced.code}</strong>{' '}
          {G.middot} {detail.rule_priced.note}
        </div>
      ) : null}
      {detail.money_edited ? (
        <div className="cv-note cv-note-edited" role="note">
          <strong>
            Figures edited at {detail.money_edited.step} by {detail.money_edited.actor}
          </strong>{' '}
          {G.middot} {detail.money_edited.note}
        </div>
      ) : null}
    </>
  );
}

export function ReasonBanner({ detail }: { detail: PayoutDetail }) {
  const banner = reasonBanner(detail);
  if (!banner) return null;
  const meta = payoutStatusMeta(detail.display_status);
  return (
    <div
      className="cv-reason"
      style={{ background: meta.bg, borderColor: meta.fg }}
      role="note"
    >
      <span className="cv-reason-glyph" style={{ color: meta.fg }} aria-hidden="true">
        {meta.glyph}
      </span>
      <div>
        <div className="cv-reason-title" style={{ color: meta.fg }}>{banner.title}</div>
        <div className="cv-reason-body">{banner.body}</div>
      </div>
    </div>
  );
}

/** The derivation chain + reconciliation + record meta (shared body). */
export function ChainView({ detail, gstPct }: {
  detail: PayoutDetail; gstPct: string | null;
}) {
  const d = detail;
  const meta = payoutStatusMeta(d.display_status);
  const recon = d.reconciliation;
  return (
    <>
      {/* calculation chain */}
      <div className="cv-sec-label">CALCULATION CHAIN</div>
      <div className="cv-chain">
        {buildChain(d, gstPct).map((row, i) => (
          <div
            key={i}
            className={'cv-chain-row'
              + (row.strong ? ' strong' : '')
              + (row.hold ? ' hold' : '')}
          >
            <span className="cv-chain-k">{row.k}</span>
            <span className={'cv-chain-v' + (row.withheld ? ' withheld' : '')}>
              {row.v}{row.withheld ? ` ${G.middot} withheld` : ''}
            </span>
          </div>
        ))}
      </div>

      {/* reconciliation */}
      <div className="cv-sec-label">RECONCILIATION</div>
      <div className="cv-recon">
        {recon ? (
          <>
            <div className="cv-recon-row">
              <span className="muted">Master payout</span>
              <span className="mono">{formatMoney(recon.outgoing_commission)}</span>
            </div>
            <div className="cv-recon-row">
              <span className="muted">Insurer MIS</span>
              <span className="mono">{formatMoney(recon.incoming_commission)}</span>
            </div>
            <div className="cv-recon-row divide">
              <span className="muted">Variance (in {G.minus} out)</span>
              <span
                className="mono strong"
                style={{ color: reconVarColor(recon.commission_margin) }}
              >
                {formatSignedMoney(recon.commission_margin)}
              </span>
            </div>
            {recon.premium_matched === false && recon.premium_variance !== null ? (
              <div className="cv-recon-row">
                <span className="muted">Premium variance</span>
                <span className="mono" style={{ color: 'var(--bad)' }}>
                  {formatSignedMoney(recon.premium_variance)}
                </span>
              </div>
            ) : null}
            <div className="cv-recon-row result">
              <span className="muted">Result</span>
              <StatusBadge label={recon.match_result_label} fg={meta.fg} bg={meta.bg} glyph={meta.glyph} />
            </div>
          </>
        ) : (
          <div className="cv-recon-empty">
            Not reconciled {G.middot} {d.display_status === 'hold' && d.hold_reason
              ? 'held before reconciliation'
              : 'no insurer MIS run for this record yet'}.
          </div>
        )}
      </div>

      {/* record meta */}
      <div className="cv-sec-label">RECORD</div>
      <div className="cv-record">
        <div>
          <div className="cv-record-k">Partner type</div>
          <div className="cv-record-v">{partnerTypeText(d)}</div>
        </div>
        <div>
          <div className="cv-record-k">TDS basis</div>
          <div className="cv-record-v">{tdsText(d)}</div>
        </div>
        <div>
          <div className="cv-record-k">Calc basis</div>
          <div className="cv-record-v">{d.calc_basis}</div>
        </div>
        <div>
          <div className="cv-record-k">Rate grid</div>
          <div className="cv-record-v">
            {d.rate_grid ? (
              <Link to="/rate-grids" className="cv-gridlink">
                {d.rate_grid.label} <span aria-hidden="true">{G.neArrow}</span>
              </Link>
            ) : G.dash}
          </div>
        </div>
      </div>
    </>
  );
}

/** The shared audit timeline (record lifecycle: calc / hold / recon / approval /
 *  release). Renders the SERVER-supplied events in order; adds nothing. */
export function AuditTimeline({ events }: { events: AuditEvent[] }) {
  return (
    <div className="cv-audit">
      {events.map((e, i) => (
        <div className="cv-audit-row" key={i}>
          <div className="cv-audit-gutter">
            <span className="cv-audit-dot" style={{ background: auditDot(e.kind, e.result) }} />
            {i < events.length - 1 ? <span className="cv-audit-line" /> : null}
          </div>
          <div className="cv-audit-body">
            <div className="cv-audit-what">{e.what}</div>
            {e.detail ? (
              // LEDGER-UX-1: the fact's own evidence (amount, date, reference),
              // the server's words - a later recording can no longer be the
              // only one any screen shows.
              <div className="cv-audit-detail">{e.detail}</div>
            ) : null}
            <div className="cv-audit-who">{e.who} {G.middot} {dateTimeShort(e.when)}</div>
          </div>
        </div>
      ))}
    </div>
  );
}
