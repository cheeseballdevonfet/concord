import type { CalcConfig } from '../../api/types';
import type { GridDocument } from './synthesize';
import { gridStatusMeta } from './statusMeta';
import { StatusBadge } from '../../components/StatusBadge';
import { G } from '../../lib/glyphs';
import {
  dateLabel, dateTimeLabel, formatPercent, monthLabel,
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
          <span className="fchip">Grid rate</span>
          <span className="fop">{G.divide}</span>
          <span className="fchip">(1 + GST {formatPercent(config?.gst_pct)})</span>
          <span className="fop">=</span>
          <span className="fchip strong">Gross referral</span>
          <span>+ GST</span>
          <span>{G.minus} TDS</span>
          <span className="fop">=</span>
          <span className="fchip strong">Net payable</span>
        </div>
        <div style={{ marginTop: 10, fontSize: 12, color: 'var(--faint)', lineHeight: 1.5 }}>
          The grid rate is inclusive of GST and already reflects the partner
          type ({G.middot} 85% / 70% slab {G.middot}) - there is no separate
          tier multiplier. A GST-registered partner has the GST added back; a
          non-registered partner keeps the ex-GST base.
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

      {/* partner tier note: the tier is baked into each per-type grid now,
          so there is no separate multiplier to meter (session-20 re-bless). */}
      <h3 className="grid-section-label">PARTNER TYPE {G.middot} TIER</h3>
      <div style={{ fontSize: 13, color: 'var(--faint)', lineHeight: 1.6, maxWidth: 640 }}>
        Each partner type reads its OWN grid, and the rate shown above already
        embodies that type's slab (Type 1 = 85%, Type 2 = 70%). Selecting the
        partner's grid IS the tier - there is no separate x85% / x70% multiplier
        applied on top. Future partner slabs arrive as their own full grids.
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
