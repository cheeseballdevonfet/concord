import { useEffect, useMemo, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type { CalcConfig, DashboardResponse } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { formatCompactINR, formatPercent } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { cycleLabelLong } from '../../lib/cycles';
import {
  AgingBars, HeroTile, InsurerDonut, KpiTile, NeedsAttentionCard, OnHoldTile,
  PartnerBars, PartnersTile, RecoveryTile, Sparkline, TrendChip,
} from './parts';
import './dashboard.css';

// Dashboard (spec UI_STRUCTURE screen 2) - the cycle month-at-a-glance. LOOK
// from the BeyondSure Commission prototype; CONTENT + DATA from /api/dashboard/
// (a read-only aggregate over the engine's already-computed records + recon +
// approvals) + /api/config/ (the GST/TDS percentages the tiles annotate). Every
// KPI traces to the rows behind it; a HELD / motor figure is never folded into a
// payable total - it rolls up as an on-hold count (NO SILENT WRONG PAYOUT).
export function Dashboard() {
  const { cycle } = useOutletContext<ShellContext>();
  const [data, setData] = useState<DashboardResponse | null>(null);
  const [config, setConfig] = useState<CalcConfig | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    setData(null);
    setConfig(null);
    setError(null);
    api.getDashboard(cycle)
      .then((d) => { if (alive) setData(d); })
      .catch((e) => {
        if (alive) {
          setError(e instanceof ApiError ? e.message
            : 'Failed to load the dashboard.');
        }
      });
    api.getConfig(cycle)
      .then((c) => { if (alive) setConfig(c); })
      .catch(() => { if (alive) setConfig(null); });
    return () => { alive = false; };
  }, [cycle]);

  const gstLabel = useMemo(() => {
    const pct = config?.gst_pct;
    return pct ? `GST collected ${G.middot} ${formatPercent(pct)}` : 'GST collected';
  }, [config]);

  const tdsSplit = useMemo(() => {
    if (!config) return null;
    const parts = config.tds
      .filter((t) => t.pct !== null)
      .map((t) => `${t.label.split(' ')[0].toLowerCase()} ${formatPercent(t.pct)}`);
    return parts.length ? parts.join(` ${G.middot} `) : null;
  }, [config]);

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load the dashboard</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (data === null) {
    return (
      <div className="state" aria-busy="true">
        <div className="state-title">Loading the dashboard...</div>
        <div className="state-text">
          Aggregating this cycle&apos;s calculated commission.
        </div>
      </div>
    );
  }
  if (!data.has_data) {
    return (
      <div className="state">
        <div className="state-title">This cycle has not been run yet</div>
        <div className="state-text">
          Nothing has been ingested and calculated for {cycleLabelLong(cycle)}.
          Bring in the month&apos;s policies from Business Closure and calculate,
          then the cycle&apos;s figures appear here.
        </div>
      </div>
    );
  }

  const { kpis, trends } = data;
  return (
    <div>
      {/* hero + KPI grid */}
      <div className="dash-topgrid">
        <HeroTile kpis={kpis} delta={trends.net_payable}
          priorCycle={data.prior_cycle} />
        <div className="dash-kpigrid">
          <KpiTile label="Gross referral"
            value={formatCompactINR(kpis.gross_referral)}>
            <TrendChip delta={trends.gross_referral} />
          </KpiTile>
          <KpiTile label={gstLabel} value={formatCompactINR(kpis.gst)}>
            <TrendChip delta={trends.gst} />
          </KpiTile>
          <KpiTile label="TDS deducted" value={formatCompactINR(kpis.tds)}>
            {tdsSplit
              ? <div className="dash-kpi-sub muted">{tdsSplit}</div>
              : <TrendChip delta={trends.tds} />}
          </KpiTile>
          <OnHoldTile kpis={kpis} />
          <PartnersTile kpis={kpis} />
          <KpiTile label="Reconciled"
            value={formatCompactINR(kpis.reconciled.amount)}>
            <div className="dash-kpi-sub muted">
              {kpis.reconciled.count}{' '}
              {kpis.reconciled.count === 1 ? 'policy' : 'policies'}
              {' '}ready to release
            </div>
          </KpiTile>
          {/* REC-1 / GAP-S5a: the Recovery tracking tile the proposal promised. */}
          <RecoveryTile kpis={kpis} />
        </div>
      </div>

      {/* charts row 1: net-payable trend line + commission-by-insurer donut */}
      <div className="dash-chartrow">
        <div className="dash-card">
          <div className="dash-card-head">
            <span className="dash-card-title">Net payable</span>
            <span className="dash-card-aside">
              last {data.net_payable_series.length}{' '}
              {data.net_payable_series.length === 1 ? 'cycle' : 'cycles'}
            </span>
          </div>
          <Sparkline series={data.net_payable_series} />
        </div>
        <div className="dash-card">
          <div className="dash-card-head">
            <span className="dash-card-title">Commission by insurer</span>
          </div>
          <InsurerDonut data={data.commission_by_insurer} />
        </div>
      </div>

      {/* charts row 2: payout-by-partner + hold & pending aging */}
      <div className="dash-chartrow">
        <div className="dash-card">
          <div className="dash-card-head">
            <span className="dash-card-title">Payout by partner</span>
            <span className="dash-card-note">top {data.payout_by_partner.length}</span>
          </div>
          <PartnerBars rows={data.payout_by_partner} />
        </div>
        <div className="dash-card">
          <div className="dash-card-head">
            <span className="dash-card-title">Hold &amp; pending aging</span>
          </div>
          <AgingBars buckets={data.hold_aging} />
        </div>
      </div>

      {/* needs attention */}
      <NeedsAttentionCard
        items={data.needs_attention.items}
        total={data.needs_attention.total}
        approvals={data.needs_attention.approvals}
      />
    </div>
  );
}
