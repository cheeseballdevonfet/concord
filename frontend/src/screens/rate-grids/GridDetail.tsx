import type { CalcConfig } from '../../api/types';
import type { GridDocument } from './synthesize';
import { gridStatusMeta } from './statusMeta';
import { StatusBadge } from '../../components/StatusBadge';
import { G } from '../../lib/glyphs';
import {
  dateLabel, dateTimeLabel, formatPercent, monthLabel, tierMultiplierLabel,
} from '../../lib/format';

interface Action { label: string; primary?: boolean; }

// Status-aware actions (mirrors UI_INVENTORY GRID-ACTIONS). These are WRITE
// endpoints the backend does not expose yet, so they render disabled with a
// tooltip rather than dead-firing - honest, not inert. (This build is
// read-only for grids; no send/edit path is wired.)
function actionsFor(status: GridDocument['status']): Action[] {
  if (status === 'active') {
    return [{ label: 'Publish new version', primary: true }, { label: 'Clone' }, { label: 'Edit rows' }];
  }
  if (status === 'scheduled') return [{ label: 'Edit' }, { label: 'Cancel schedule' }];
  return [{ label: 'Clone to new' }];
}

function effLabel(doc: GridDocument): string {
  const d = dateLabel(doc.effectiveMonth);
  if (doc.status === 'active') return `Effective ${d} ${G.arrow} open`;
  if (doc.status === 'scheduled') return `Takes effect ${d}`;
  return `Effective ${d} ${G.middot} superseded`;
}

const NOT_WIRED = 'Grid editing actions arrive in a later sprint '
  + '(this build is read-only for grids).';

export function GridDetail({ doc, config }: {
  doc: GridDocument;
  config: CalcConfig | null;
}) {
  const meta = gridStatusMeta(doc.status);
  const tiers = config?.tiers ?? [];

  return (
    <div className="grid-detail" key={doc.id}>
      {/* header */}
      <div className="grid-detail-header">
        <div className="grid-detail-header-top">
          <div style={{ minWidth: 0 }}>
            <div className="grid-detail-meta">
              <span className="grid-detail-id">{doc.id}</span>
              <span className="grid-detail-verchip">v{doc.version}</span>
              <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} size="lg" />
            </div>
            <h2 className="grid-detail-title">{doc.productLabel} rate grid</h2>
            <div className="grid-detail-eff">{effLabel(doc)}</div>
          </div>
          <div className="grid-detail-actions">
            {actionsFor(doc.status).map((a) => (
              <button
                key={a.label}
                type="button"
                className={'btn ' + (a.primary ? 'btn-primary' : 'btn-secondary')}
                disabled
                title={NOT_WIRED}
              >
                {a.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* formula reminder */}
      <div className="grid-formula">
        <div className="grid-formula-label">HOW THIS GRID IS APPLIED</div>
        <div className="grid-formula-row">
          <span className="fchip">Net premium</span>
          <span className="fop">{G.times}</span>
          <span className="fchip">Base rate</span>
          <span className="fop">{G.times}</span>
          <span className="fchip">Partner tier</span>
          <span className="fop">=</span>
          <span className="fchip strong">Gross referral</span>
          <span>+ GST {formatPercent(config?.gst_pct)}</span>
          <span>{G.minus} TDS</span>
          <span className="fop">=</span>
          <span className="fchip strong">Net payable</span>
        </div>
      </div>

      {/* rate rows */}
      <div className="grid-rates">
        <div className="grid-rates-head">
          <div className="grid-rates-head-left">
            <h3 className="grid-rates-title">Rate rows</h3>
            <span className="grid-rates-count">{doc.rateCount} rows</span>
          </div>
          <span className="grid-rates-aside">matched top-down {G.middot} first hit wins</span>
        </div>
        <table>
          <thead>
            <tr>
              <th>Sub-product</th>
              <th>Insurer</th>
              <th>Partner type</th>
              <th>Band</th>
              <th className="num">Base rate</th>
            </tr>
            <tr className="head-rule"><td colSpan={5} /></tr>
          </thead>
          <tbody>
            {doc.rows.map((r, i) => (
              <tr key={r.sub + r.insurer + r.partnerType + r.band + i}>
                <td className="sub">{r.sub}</td>
                <td className="muted">{r.insurer}</td>
                <td><span className="grid-ptype">{r.partnerTypeLabel}</span></td>
                <td><span className="grid-band">{r.band}</span></td>
                <td className="num">{formatPercent(r.rate)}</td>
              </tr>
            ))}
          </tbody>
        </table>
        <div className="grid-rates-foot">
          A policy that matches no row here is never rated {G.middot} it drops
          to Hold for Operations.
        </div>
      </div>

      {/* tier multipliers (config, not per-grid) */}
      <h3 className="grid-section-label">PARTNER TIER MULTIPLIERS</h3>
      <div className="grid-tiers">
        {tiers.length === 0
          ? [0, 1].map((i) => (
            <div className="grid-tier" key={i}>
              <div className="skeleton" style={{ height: 44 }} />
            </div>
          ))
          : tiers.map((t) => {
            const pctNum = t.pct === null ? 0 : parseFloat(t.pct);
            return (
              <div className="grid-tier" key={t.key}>
                <div className="grid-tier-top">
                  <span className="grid-tier-label">{t.label}</span>
                  <span className="grid-tier-mult">{tierMultiplierLabel(t.pct)}</span>
                </div>
                <div className="grid-tier-track">
                  <div className="grid-tier-fill" style={{ width: pctNum + '%' }} />
                </div>
              </div>
            );
          })}
      </div>

      {/* version history (real generations; no fabricated author/notes) */}
      <div className="grid-section-header">
        <h3 className="grid-section-label" style={{ marginBottom: 0 }}>
          VERSION HISTORY
        </h3>
        {/* Spec lists a "compare versions" interaction + "diff" state; the diff
            view is a later slice, surfaced honestly (not silently dropped). */}
        <button
          type="button"
          className="btn btn-secondary btn-xs"
          disabled
          title="Version compare / diff - coming in a later sprint"
        >
          Compare versions
        </button>
      </div>
      <div className="grid-history">
        {doc.history.map((h) => (
          <div className="grid-history-row" key={h.version}>
            <div className="grid-history-gutter">
              <span
                className="grid-history-dot"
                style={{ background: h.version === doc.version ? meta.dot : 'var(--faint)' }}
              />
              <span className="grid-history-line" />
            </div>
            <div className="grid-history-body">
              <div className="grid-history-main">
                v{h.version} {G.middot} Effective {monthLabel(h.effectiveMonth)}
                {h.superseded ? ' ' + G.middot + ' superseded' : ''}
              </div>
              <div className="grid-history-sub">
                Created {dateTimeLabel(h.createdAt)}
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
