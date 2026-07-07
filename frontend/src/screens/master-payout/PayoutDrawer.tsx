import { useEffect, useRef } from 'react';
import { Link } from 'react-router-dom';
import type {
  PartnerType, PayoutDetail, PayoutDisplayStatus,
} from '../../api/types';
import { StatusBadge } from '../../components/StatusBadge';
import {
  dateTimeShort, formatMoney, formatPercent, formatSignedMoney,
} from '../../lib/format';
import { G } from '../../lib/glyphs';
import { payoutStatusMeta } from './statusMeta';

const PARTNER_TYPE_SHORT: Record<PartnerType, string> = {
  TYPE_1: 'Type 1', TYPE_2: 'Type 2',
};
const TDS_BASIS_SHORT: Record<string, string> = {
  ORGANISATION: 'Org', INDIVIDUAL: 'Individual',
};

const NOT_WIRED = 'Approval actions live on the Approvals screen '
  + '(a later sprint) - this Master Payout build is read-only.';

function tierText(d: PayoutDetail): string {
  return `${PARTNER_TYPE_SHORT[d.partner_type] ?? d.partner_type} `
    + `${G.middot} ${formatPercent(d.tier_pct_used)}`;
}
function tdsText(d: PayoutDetail): string {
  return `${TDS_BASIS_SHORT[d.tds_basis] ?? d.tds_basis} `
    + `${G.middot} ${formatPercent(d.tds_pct)}`;
}

interface ChainRow {
  k: string; v: string; strong?: boolean; muted?: boolean;
  hold?: boolean; withheld?: boolean;
}

// The derivation chain, laid out from the SERVER-computed snapshots. The UI
// only sequences already-computed figures; it recomputes nothing. A HELD record
// halts the chain at "unresolved" and shows no fabricated payable.
function buildChain(d: PayoutDetail, gstPct: string | null): ChainRow[] {
  const rows: ChainRow[] = [
    { k: 'Net premium', v: formatMoney(d.net_premium), strong: true },
  ];
  if (d.rate_used === null) {
    rows.push({ k: `${G.times} Referral rate`, v: 'unresolved', hold: true });
    rows.push({ k: 'Net payable', v: `${G.dash}  held`, muted: true });
    return rows;
  }
  const gridSuffix = d.rate_grid ? `  ${G.middot}  ${d.rate_grid.label}` : '';
  const gstLabel = d.gst_registered
    ? `${G.plus} GST ${formatPercent(gstPct)}`
    : `${G.plus} GST (partner not GST-registered)`;
  rows.push({ k: `${G.times} Referral rate`, v: formatPercent(d.rate_used) + gridSuffix, muted: true });
  rows.push({ k: `${G.times} Partner tier`, v: tierText(d), muted: true });
  rows.push({ k: '= Gross referral', v: formatMoney(d.gross_referral), strong: true });
  rows.push({ k: gstLabel, v: `${G.plus}${formatMoney(d.gst_amount)}`, muted: true });
  rows.push({ k: '= Final referral', v: formatMoney(d.final_referral), muted: true });
  rows.push({ k: `${G.minus} TDS ${G.middot} ${tdsText(d)}`, v: `${G.minus}${formatMoney(d.tds_amount)}`, muted: true });
  const withheld = d.display_status !== 'reconciled';
  rows.push({ k: '= Net payable', v: formatMoney(d.net_payable), strong: true, withheld });
  return rows;
}

function reasonBanner(d: PayoutDetail): { title: string; body: string } | null {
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

function auditDot(kind: string, result?: string): string {
  if (kind === 'calc') return 'var(--ok)';
  if (kind === 'hold') return 'var(--hold)';
  if (kind === 'release') return 'var(--ok)';
  if (kind === 'recon') {
    if (result === 'Matched') return 'var(--ok)';
    if (result === 'Mismatch') return 'var(--bad)';
    return 'var(--hold)';
  }
  return 'var(--faint)'; // approval steps
}

export function PayoutDrawer({ open, detail, loading, error, gstPct, onClose }: {
  open: boolean;
  detail: PayoutDetail | null;
  loading: boolean;
  error: string | null;
  gstPct: string | null;
  onClose: () => void;
}) {
  const d = detail;
  const status: PayoutDisplayStatus = d?.display_status ?? 'calculated';
  const meta = payoutStatusMeta(status);
  const banner = d ? reasonBanner(d) : null;
  const recon = d?.reconciliation ?? null;
  const actionable = d ? d.display_status !== 'reconciled' : false;

  // Focus management (WCAG modal dialog): move focus INTO the drawer when it
  // opens (so keyboard / screen-reader users land in the dialog), and restore
  // focus to the trigger when it closes (so focus never gets stranded on a
  // now-hidden element). Escape-to-close is handled by the parent.
  const asideRef = useRef<HTMLElement>(null);
  const restoreRef = useRef<HTMLElement | null>(null);
  useEffect(() => {
    if (open) {
      restoreRef.current = document.activeElement as HTMLElement | null;
      asideRef.current?.focus();
    } else if (restoreRef.current) {
      restoreRef.current.focus?.();
      restoreRef.current = null;
    }
  }, [open]);

  return (
    <>
      <div
        className={'mp-scrim' + (open ? ' open' : '')}
        onClick={onClose}
        aria-hidden="true"
      />
      <aside
        ref={asideRef}
        tabIndex={-1}
        className={'mp-drawer mp-scroll' + (open ? ' open' : '')}
        role="dialog"
        aria-modal="true"
        aria-label={d ? `Commission detail ${d.policy_no}` : 'Commission detail'}
        aria-hidden={!open}
      >
        {error ? (
          <div className="mp-drawer-error">
            <div className="mp-drawer-head">
              <h2 className="mp-drawer-partner">Detail unavailable</h2>
              <button
                type="button"
                className="mp-drawer-close"
                onClick={onClose}
                aria-label="Close detail"
              >
                <svg width="13" height="13" viewBox="0 0 13 13" fill="none"
                  stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" aria-hidden="true">
                  <path d="M3 3l7 7M10 3l-7 7" />
                </svg>
              </button>
            </div>
            <div className="state state-error" role="alert">
              <div className="state-title">Could not load this record</div>
              <div className="state-text">{error}</div>
            </div>
          </div>
        ) : loading || !d ? (
          <div className="mp-drawer-body">
            <div className="skeleton" style={{ height: 28, width: '60%', marginBottom: 14 }} />
            <div className="skeleton" style={{ height: 160, marginBottom: 16 }} />
            <div className="skeleton" style={{ height: 120 }} />
          </div>
        ) : (
          <div className="mp-drawer-body">
            {/* header */}
            <div className="mp-drawer-head">
              <div style={{ minWidth: 0 }}>
                <div className="mp-drawer-idrow">
                  <span className="mp-drawer-id">{d.policy_no}</span>
                  <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} glyph={meta.glyph} />
                </div>
                <h2 className="mp-drawer-partner">{d.partner}</h2>
                <div className="mp-drawer-sub">
                  {d.product_label}{d.segment ? ` ${G.middot} ${d.segment}` : ''} {G.middot} {d.insurer}
                </div>
              </div>
              <button
                type="button"
                className="mp-drawer-close"
                onClick={onClose}
                aria-label="Close detail"
              >
                <svg width="13" height="13" viewBox="0 0 13 13" fill="none"
                  stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" aria-hidden="true">
                  <path d="M3 3l7 7M10 3l-7 7" />
                </svg>
              </button>
            </div>

            {/* reason banner (hold / mismatch) */}
            {banner ? (
              <div
                className="mp-reason"
                style={{ background: meta.bg, borderColor: meta.fg }}
                role="note"
              >
                <span className="mp-reason-glyph" style={{ color: meta.fg }} aria-hidden="true">
                  {meta.glyph}
                </span>
                <div>
                  <div className="mp-reason-title" style={{ color: meta.fg }}>{banner.title}</div>
                  <div className="mp-reason-body">{banner.body}</div>
                </div>
              </div>
            ) : null}

            {/* calculation chain */}
            <div className="mp-sec-label">CALCULATION CHAIN</div>
            <div className="mp-chain">
              {buildChain(d, gstPct).map((row, i) => (
                <div
                  key={i}
                  className={'mp-chain-row'
                    + (row.strong ? ' strong' : '')
                    + (row.hold ? ' hold' : '')}
                >
                  <span className="mp-chain-k">{row.k}</span>
                  <span className={'mp-chain-v' + (row.withheld ? ' withheld' : '')}>
                    {row.v}{row.withheld ? ` ${G.middot} withheld` : ''}
                  </span>
                </div>
              ))}
            </div>

            {/* reconciliation */}
            <div className="mp-sec-label">RECONCILIATION</div>
            <div className="mp-recon">
              {recon ? (
                <>
                  <div className="mp-recon-row">
                    <span className="muted">Master payout</span>
                    <span className="mono">{formatMoney(recon.outgoing_commission)}</span>
                  </div>
                  <div className="mp-recon-row">
                    <span className="muted">Insurer MIS</span>
                    <span className="mono">{formatMoney(recon.incoming_commission)}</span>
                  </div>
                  <div className="mp-recon-row divide">
                    <span className="muted">Variance (in {G.minus} out)</span>
                    <span
                      className="mono strong"
                      style={{ color: reconVarColor(recon.commission_margin) }}
                    >
                      {formatSignedMoney(recon.commission_margin)}
                    </span>
                  </div>
                  {recon.premium_matched === false && recon.premium_variance !== null ? (
                    <div className="mp-recon-row">
                      <span className="muted">Premium variance</span>
                      <span className="mono" style={{ color: 'var(--bad)' }}>
                        {formatSignedMoney(recon.premium_variance)}
                      </span>
                    </div>
                  ) : null}
                  <div className="mp-recon-row result">
                    <span className="muted">Result</span>
                    <StatusBadge label={recon.match_result_label} fg={meta.fg} bg={meta.bg} glyph={meta.glyph} />
                  </div>
                </>
              ) : (
                <div className="mp-recon-empty">
                  Not reconciled {G.middot} {d.display_status === 'hold' && d.hold_reason
                    ? 'held before reconciliation'
                    : 'no insurer MIS run for this record yet'}.
                </div>
              )}
            </div>

            {/* record meta */}
            <div className="mp-sec-label">RECORD</div>
            <div className="mp-record">
              <div>
                <div className="mp-record-k">Partner tier</div>
                <div className="mp-record-v">{tierText(d)}</div>
              </div>
              <div>
                <div className="mp-record-k">TDS basis</div>
                <div className="mp-record-v">{tdsText(d)}</div>
              </div>
              <div>
                <div className="mp-record-k">Calc basis</div>
                <div className="mp-record-v">{d.calc_basis}</div>
              </div>
              <div>
                <div className="mp-record-k">Rate grid</div>
                <div className="mp-record-v">
                  {d.rate_grid ? (
                    <Link to="/rate-grids" className="mp-gridlink">
                      {d.rate_grid.label} <span aria-hidden="true">{G.neArrow}</span>
                    </Link>
                  ) : G.dash}
                </div>
              </div>
            </div>

            {/* audit trail */}
            <div className="mp-sec-label">AUDIT TRAIL</div>
            <div className="mp-audit">
              {d.audit.map((e, i) => (
                <div className="mp-audit-row" key={i}>
                  <div className="mp-audit-gutter">
                    <span className="mp-audit-dot" style={{ background: auditDot(e.kind, e.result) }} />
                    {i < d.audit.length - 1 ? <span className="mp-audit-line" /> : null}
                  </div>
                  <div className="mp-audit-body">
                    <div className="mp-audit-what">{e.what}</div>
                    <div className="mp-audit-who">{e.who} {G.middot} {dateTimeShort(e.when)}</div>
                  </div>
                </div>
              ))}
            </div>

            {/* actions (staged - read-only build) */}
            {actionable ? (
              <div className="mp-drawer-actions">
                <button type="button" className="btn btn-primary" disabled title={NOT_WIRED}>
                  Approve
                </button>
                <button type="button" className="btn btn-secondary" disabled title={NOT_WIRED}>
                  Send back
                </button>
              </div>
            ) : null}
          </div>
        )}
      </aside>
    </>
  );
}

function reconVarColor(margin: string | null): string {
  if (margin === null) return 'var(--ink)';
  return parseFloat(margin) < 0 ? 'var(--bad)' : 'var(--ink)';
}
