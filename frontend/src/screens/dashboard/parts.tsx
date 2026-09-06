import { Link } from 'react-router-dom';
import type {
  AgingBucket, AttentionApprovalStep, AttentionItem, CommissionByInsurer,
  DashboardKpis, PartnerBar, TrendPoint,
} from '../../api/types';
import { DASH, formatCompactINR, formatMoney, formatPercent } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { StatusBadge } from '../../components/StatusBadge';
import { payoutStatusMeta } from '../master-payout/statusMeta';
import { tileFigure } from '../../lib/recoveryLogic';

// Presentational pieces for the Dashboard (spec screen 2). LOOK from the
// BeyondSure Commission prototype; every figure comes from /api/dashboard/. A
// held / unresolved figure is a dash + reason, never a fabricated number
// (NO SILENT WRONG PAYOUT). Money abbreviates in tiles/axes (formatCompactINR);
// the hero keeps a full mono figure.

const DONUT_COLORS = ['var(--m1)', 'var(--m2)', 'var(--m3)', 'var(--m4)',
  'var(--m5)'];

/** Short month for a "YYYY-MM" cycle: "2026-06" -> "Jun". */
function monthShort(cycle: string): string {
  const MONTHS = ['Jan', 'Feb', 'Mar', 'Apr', 'May', 'Jun', 'Jul', 'Aug',
    'Sep', 'Oct', 'Nov', 'Dec'];
  const m = parseInt(cycle.split('-')[1], 10);
  return MONTHS[m - 1] ?? cycle;
}

// ---- trend deltas (render only when a prior cycle exists) -----------------

/** A small KPI-tile trend chip. `positiveIsGood` flips the good/bad color for
 *  metrics where an increase is bad (on-hold). Null delta -> honest "first
 *  cycle" (no fabricated comparison). */
export function TrendChip({ delta, positiveIsGood = true }:
{ delta: number | null; positiveIsGood?: boolean }) {
  if (delta === null) {
    return <div className="dash-kpi-sub muted">first cycle</div>;
  }
  const up = delta > 0;
  const good = delta === 0 ? true : up === positiveIsGood;
  const dir = up ? G.up : delta < 0 ? G.down : '';
  return (
    <div className={'dash-kpi-sub ' + (good ? 'ok' : 'bad')}>
      <span className="dir" aria-hidden="true">{dir}</span>
      {' '}{Math.abs(delta)}%
    </div>
  );
}

export function HeroTrend({ delta, priorCycle }:
{ delta: number | null; priorCycle: string }) {
  if (delta === null) {
    return (
      <div className="dash-hero-firstcycle">
        First cycle {G.middot} no prior comparison yet
      </div>
    );
  }
  const up = delta > 0;
  return (
    <div className="dash-hero-trend">
      <span aria-hidden="true">{up ? G.up : G.down}</span>
      {' '}{Math.abs(delta)}%
      <span className="vs">vs {monthShort(priorCycle)}</span>
    </div>
  );
}

// ---- hero (net payable + derivation) --------------------------------------

export function HeroTile({ kpis, delta, priorCycle }:
{ kpis: DashboardKpis; delta: number | null; priorCycle: string }) {
  return (
    <div className="dash-hero">
      <div className="dash-hero-label">Net payable {G.middot} this cycle</div>
      <div className="dash-hero-fig">{formatCompactINR(kpis.net_payable)}</div>
      <div className="dash-hero-full">{formatMoney(kpis.net_payable)}</div>
      <HeroTrend delta={delta} priorCycle={priorCycle} />
      {kpis.renewal_hold.count > 0 && kpis.renewal_hold.held_amount !== null ? (
        // E7 (slice 3): the net above is what is ACTUALLY PAID, so the half
        // held back under the 50/50 health-renewal rule is stated here rather
        // than disappearing into a smaller number.
        //
        // "GROSS" IS LOAD-BEARING, not decoration (F-2, 2026-08-14). The hero
        // figure above is a NET; this one is not - dashboard.py sums
        // plan[i].held_gross. Unlabelled, the two invite being added: on the
        // July book that reads 85,906.35 + 9,617.01 = 95,523.36, which is not
        // any real total (the full net is 97,062.10; the withheld NET is
        // 11,155.75). Naming the basis is the whole fix - the arithmetic was
        // always right. UX charter: every figure renders its provenance.
        <div className="dash-hero-held">
          {G.doubleBar} {formatMoney(kpis.renewal_hold.held_amount)} gross
          {' '}withheld{' '}{G.middot} {kpis.renewal_hold.count} health renewal
          {kpis.renewal_hold.count === 1 ? '' : 's'} (50/50 rule)
        </div>
      ) : null}
      <div className="dash-hero-deriv">
        <div className="dash-deriv-label">DERIVATION</div>
        <div className="dash-deriv-chips">
          <span className="dash-deriv-chip">
            Gross {formatCompactINR(kpis.gross_referral)}
          </span>
          <span>+GST</span>
          <span className="dash-deriv-chip">{formatCompactINR(kpis.gst)}</span>
          <span>{G.minus}TDS</span>
          <span className="dash-deriv-chip">{formatCompactINR(kpis.tds)}</span>
          <span>=</span>
          <span className="dash-deriv-chip strong">
            Net {formatCompactINR(kpis.net_payable)}
          </span>
        </div>
      </div>
    </div>
  );
}

// ---- generic KPI tile -----------------------------------------------------

export function KpiTile({ label, value, children }:
{ label: string; value: string; children?: React.ReactNode }) {
  return (
    <div className="dash-kpi">
      <div className="dash-kpi-label">{label}</div>
      <div className="dash-kpi-fig">{value}</div>
      {children}
    </div>
  );
}

export function OnHoldTile({ kpis }: { kpis: DashboardKpis }) {
  const { count, amount, no_figure_count: noFig } = kpis.on_hold;
  const pendingCount = kpis.pending.count;   // DR-1: awaiting-insurer, distinct
  const amtNum = amount === null ? 0 : parseFloat(amount);
  // A held row with a WITHHELD-but-computed figure shows it; a held row with no
  // computable figure (motor OD/TP, no rate) shows a dash - never a fake 0.
  const fig = count > 0 && amtNum === 0 ? DASH : formatCompactINR(amount);
  return (
    <div className="dash-kpi hold">
      <div className="dash-kpi-label">
        <span className="dash-kpi-holdhead">
          <svg width="11" height="11" viewBox="0 0 11 11" fill="none"
            stroke="currentColor" strokeWidth="1.6" strokeLinecap="round"
            aria-hidden="true">
            <path d="M4 3v5M7 3v5" />
          </svg>
          On hold
        </span>
      </div>
      <div className="dash-kpi-fig">{fig}</div>
      <div className="dash-kpi-sub">
        {count} {count === 1 ? 'policy' : 'policies'}
        {noFig > 0 ? ` ${G.middot} ${noFig} no figure` : ''}
        {pendingCount > 0 ? ` ${G.middot} ${pendingCount} pending` : ''}
      </div>
    </div>
  );
}

// ---- REC-1 / GAP-S5a: the Recovery tracking tile ----------------------------
// One tile in the KPI row, built from the tile part; it spans the row because
// four sub-figures do not fit a third of it (a conformance note). The
// figures are the server's totals() for the cycle the recoveries are live
// in; a dash where the server sends null - never a zero for an unknown. The
// D-35 sub-figure (due for direct recovery) is the tile's one warning.
export function RecoveryTile({ kpis }: { kpis: DashboardKpis }) {
  const r = kpis.recovery;
  const due = r.direct_due_count > 0;
  const recoveredTitle = `applied in payouts ${tileFigure(r.applied_net, r.applied_count)}`
    + ` + recovered directly ${tileFigure(null, r.recovered_count - r.applied_count)}`;
  return (
    <div className={'dash-kpi recovery' + (due ? ' due' : '')}>
      <div className="dash-kpi-label">Recovery tracking</div>
      <div className="dash-kpi-fig">
        {r.count}
        <span className="dash-kpi-of">
          {' '}{r.count === 1 ? 'cancellation' : 'cancellations'} this cycle
        </span>
      </div>
      <div className="dash-kpi-figs">
        <span><span className="k">Open</span>{' '}
          <span className="v">{tileFigure(r.open_net, r.open_count)}</span></span>
        <span title={recoveredTitle}><span className="k">Recovered</span>{' '}
          <span className="v">{tileFigure(r.recovered_net, r.recovered_count)}</span></span>
        <span><span className="k">Caught before payment</span>{' '}
          <span className="v">{r.nothing_paid_count > 0 ? r.nothing_paid_count : DASH}</span></span>
        <span className={due ? 'bad' : ''}>
          <span className="k">Due for direct recovery</span>{' '}
          <span className="v">{tileFigure(r.direct_due_net, r.direct_due_count)}</span>
        </span>
      </div>
    </div>
  );
}

export function PartnersTile({ kpis }: { kpis: DashboardKpis }) {
  const { total, cleared } = kpis.partners;
  const pct = total > 0 ? Math.round((cleared / total) * 100) : 0;
  return (
    <div className="dash-kpi">
      <div className="dash-kpi-label">Partners cleared</div>
      <div className="dash-kpi-fig">
        {cleared}<span className="dash-kpi-of">/{total}</span>
      </div>
      <div className="dash-meter">
        <div className="dash-meter-fill" style={{ width: `${pct}%` }} />
      </div>
    </div>
  );
}

// ---- net-payable trend line (design row-1 left; NOT "product mix") --------

function sparkGeometry(points: TrendPoint[]) {
  const W = 520;
  const H = 120;
  const padX = 12;
  const padT = 14;
  const padB = 14;
  const values = points.map((p) => (p.net_payable === null ? 0
    : parseFloat(p.net_payable)));
  const vmax = Math.max(...values, 0);
  const n = values.length;
  const xy = values.map((v, i) => {
    const x = n === 1 ? W / 2 : padX + (i / (n - 1)) * (W - 2 * padX);
    const y = vmax === 0 ? H - padB
      : H - padB - (v / vmax) * (H - padT - padB);
    return { x, y };
  });
  const line = xy.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ');
  const first = xy[0];
  const last = xy[xy.length - 1];
  const area = `M${first.x.toFixed(1)},${H - padB} L${line
    .split(' ').join(' L')} L${last.x.toFixed(1)},${H - padB} Z`;
  return { line, area, last };
}

export function Sparkline({ series }: { series: TrendPoint[] }) {
  // Honest single-cycle install: one point is not a trend. Show the figure +
  // an italic note rather than a fabricated line.
  if (series.length <= 1) {
    const only = series[0];
    return (
      <div className="dash-spark-empty">
        <div className="fig">
          {only ? formatCompactINR(only.net_payable) : DASH}
        </div>
        <div className="note">
          Only this cycle so far {G.middot} a trend line appears once a prior
          cycle has been calculated.
        </div>
      </div>
    );
  }
  const g = sparkGeometry(series);
  return (
    <>
      <svg viewBox="0 0 520 120" className="dash-spark"
        preserveAspectRatio="none" role="img"
        aria-label="Net payable over recent cycles">
        <path d={g.area} fill="var(--chart-fill)" />
        <polyline points={g.line} fill="none" stroke="var(--chart)"
          strokeWidth="2.5" strokeLinejoin="round" strokeLinecap="round" />
        <circle cx={g.last.x} cy={g.last.y} r="4" fill="var(--chart)"
          stroke="var(--surface)" strokeWidth="2" />
      </svg>
      <div className="dash-spark-axis">
        {series.map((p) => <span key={p.cycle}>{monthShort(p.cycle)}</span>)}
      </div>
    </>
  );
}

// ---- commission by insurer (donut) ----------------------------------------

export function InsurerDonut({ data }: { data: CommissionByInsurer }) {
  const slices = data.slices;
  if (slices.length === 0) {
    return (
      <div className="dash-bars-empty">
        No commission calculated for this cycle yet.
      </div>
    );
  }
  let acc = 0;
  const stops = slices.map((s, i) => {
    const start = acc;
    acc += s.share;
    return `${DONUT_COLORS[i % DONUT_COLORS.length]} ${start}% ${acc}%`;
  }).join(', ');
  return (
    <div className="dash-donut-wrap">
      <div className="dash-donut"
        style={{ background: `conic-gradient(${stops})` }}
        role="img" aria-label="Commission share by insurer">
        <div className="dash-donut-hole">
          <span className="amt">{formatCompactINR(data.total_gross)}</span>
          <span className="cap">gross</span>
        </div>
      </div>
      <div className="dash-legend">
        {slices.map((s, i) => (
          <div className="dash-legend-row" key={s.insurer}>
            <span className="dash-legend-sw"
              style={{ background: DONUT_COLORS[i % DONUT_COLORS.length] }}
              aria-hidden="true" />
            <span className="dash-legend-name" title={s.insurer}>
              {s.insurer}
            </span>
            <b className="dash-legend-pct">{formatPercent(s.share)}</b>
          </div>
        ))}
      </div>
    </div>
  );
}

// ---- payout by partner (bars) ---------------------------------------------

export function PartnerBars({ rows }: { rows: PartnerBar[] }) {
  if (rows.length === 0) {
    return <div className="dash-bars-empty">No payable partners this cycle.</div>;
  }
  const max = Math.max(...rows.map((r) => (r.amount === null ? 0
    : parseFloat(r.amount))), 1);
  return (
    <div className="dash-bars">
      {rows.map((r) => {
        const v = r.amount === null ? 0 : parseFloat(r.amount);
        const w = Math.max(2, (v / max) * 100);
        return (
          <div className="dash-bar-row" key={r.partner}>
            <span className="dash-bar-name" title={r.partner}>{r.partner}</span>
            <div className="dash-bar-track">
              <div className="dash-bar-fill" style={{ width: `${w}%` }} />
            </div>
            <span className="dash-bar-val partner">
              {formatCompactINR(r.amount)}
            </span>
          </div>
        );
      })}
    </div>
  );
}

// ---- hold & pending aging (bars) ------------------------------------------

export function AgingBars({ buckets }: { buckets: AgingBucket[] }) {
  const maxCount = Math.max(...buckets.map((b) => b.count), 1);
  return (
    <>
      <div className="dash-bars">
        {buckets.map((b) => {
          const isOld = b.bucket === '90+';
          const w = maxCount === 0 ? 0 : (b.count / maxCount) * 100;
          const amtNum = b.amount === null ? 0 : parseFloat(b.amount);
          const label = b.count === 0 ? '0'
            : `${b.count}${G.middot}${amtNum > 0 ? formatCompactINR(b.amount) : DASH}`;
          return (
            <div className="dash-bar-row" key={b.bucket}>
              <span className={'dash-bar-name narrow' + (isOld ? ' bad' : '')}>
                {b.bucket}
              </span>
              <div className={'dash-bar-track' + (isOld ? ' bad' : '')}>
                <div className={'dash-bar-fill ' + (isOld ? 'bad' : 'aging')}
                  style={{ width: `${w}%` }} />
              </div>
              <span className={'dash-bar-val aging' + (isOld ? ' bad' : '')}>
                {label}
              </span>
            </div>
          );
        })}
      </div>
      <div className="dash-aging-aside">
        Anything past 90 days is escalated {G.middot} never quietly written off.
      </div>
    </>
  );
}

// ---- needs attention ------------------------------------------------------

function stepSummary(steps: AttentionApprovalStep[]): string {
  if (steps.length === 0) return '';
  if (steps.length === 1) return `awaiting ${steps[0].step_label}`;
  return `awaiting ${steps.length} approval steps`;
}

export function NeedsAttentionCard({ items, total, approvals }:
{ items: AttentionItem[]; total: number; approvals:
{ count: number; steps: AttentionApprovalStep[] } }) {
  const nothing = total === 0 && approvals.count === 0;
  return (
    <div className="dash-attention">
      <div className="dash-att-head">
        <div className="dash-att-titlewrap">
          <span className="dash-att-title">Needs attention</span>
          <span className={'dash-att-count' + (total === 0 ? ' zero' : '')}>
            {total}
          </span>
        </div>
        <Link to="/payout" className="dash-att-viewall">
          View all {G.arrow}
        </Link>
      </div>

      {nothing ? (
        <div className="dash-att-empty">
          <span className="lead">
            Nothing is held or mismatched, and no approvals are pending.
          </span>{' '}
          Every calculated figure is reconciled or cleared for release.
        </div>
      ) : (
        <div className="dash-att-list">
          {items.map((it) => {
            const m = payoutStatusMeta(it.kind);
            return (
              <div className={'dash-att-row ' + it.kind}
                key={`${it.kind}-${it.policy_no}`}>
                <StatusBadge label={m.label} fg={m.fg} bg={m.bg}
                  glyph={m.glyph} />
                {/* title: the column clips very long identifiers, so the
                    full policy number stays reachable on hover. */}
                <span className="dash-att-id" title={it.policy_no}>
                  {it.policy_no}
                </span>
                <span className="dash-att-partner">{it.partner}</span>
                <span className="dash-att-reason" title={it.reason}>
                  {it.reason}
                </span>
                <span className="dash-att-dash" aria-hidden="true">{DASH}</span>
              </div>
            );
          })}
          {approvals.count > 0 ? (
            <div className="dash-att-row approval">
              <StatusBadge label="Approval" fg="var(--ink)" bg="var(--chip)" />
              <span className="dash-att-id">Chain</span>
              <span className="dash-att-partner">Master Payout records</span>
              <span className="dash-att-reason">
                {approvals.count} {approvals.count === 1 ? 'record' : 'records'}
                {' '}{stepSummary(approvals.steps)}
              </span>
              <Link to="/approvals" className="dash-att-action">Review</Link>
            </div>
          ) : null}
        </div>
      )}
    </div>
  );
}
