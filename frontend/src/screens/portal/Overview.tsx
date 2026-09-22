import { useEffect, useState } from 'react';
import type { PortalCycle, PortalSummary } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { saveBlob } from '../../lib/download';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';

// PARTNER-PORTAL-1: the partner's own overview. Every figure is either their
// own book fact (policies, premiums - data they supplied) or the PERSISTED
// figure of a payout batch BeyondSure prepared; a cycle with no prepared
// statement says so instead of showing a number nobody signed.

const DOC_LABELS: Array<['mis' | 'invoice' | 'signed', string]> = [
  ['mis', 'Statement (MIS)'],
  ['invoice', 'Payout advice'],
  ['signed', 'Signed copy'],
];

function StatementBlock({ row }: { row: PortalCycle }) {
  const [error, setError] = useState<string | null>(null);
  const st = row.statement;
  if (!st) {
    return (
      <span className="pp-muted">
        Statement not prepared yet {G.middot} figures appear here once
        BeyondSure prepares your payout for this cycle.
      </span>
    );
  }
  const download = (doc: 'mis' | 'invoice' | 'signed') => {
    setError(null);
    api.downloadPortalDocument(row.cycle.slice(0, 7), doc)
      .then(({ blob, filename }) => saveBlob(blob, filename ?? doc + '.xlsx'))
      .catch((e) => setError(e instanceof ApiError ? e.message
        : 'The download failed.'));
  };
  return (
    <div className="pp-statement">
      <div className="pp-statement-figs">
        <span>Net payable{' '}
          <strong className="mono">{formatMoney(st.net_payable)}</strong>
        </span>
        {st.recovered && st.recovered !== '0.00' ? (
          <span>after recoveries{' '}
            <strong className="mono">{formatMoney(st.amount_payable)}</strong>
          </span>
        ) : null}
        <span className={'pp-paychip ' + st.paid_status.toLowerCase()}>
          {st.paid_status_label}
          {st.paid_on ? <> {G.middot} {st.paid_on}</> : null}
        </span>
      </div>
      <div className="pp-statement-docs">
        {DOC_LABELS.filter(([k]) => st.documents[k]).map(([k, label]) => (
          <button key={k} type="button" className="btn btn-secondary pp-btn-sm"
            onClick={() => download(k)}>
            {label}
          </button>
        ))}
      </div>
      {error ? <div className="pp-error" role="alert">{error}</div> : null}
    </div>
  );
}

export function PortalOverview() {
  const [data, setData] = useState<PortalSummary | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    api.getPortalSummary()
      .then((d) => { if (alive) setData(d); })
      .catch((e) => {
        if (alive) {
          setError(e instanceof ApiError ? e.message
            : 'Could not load your overview.');
        }
      });
    return () => { alive = false; };
  }, []);

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load your overview</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (data === null) {
    return (
      <div className="state" aria-busy="true">
        <div className="state-title">Loading your business overview...</div>
      </div>
    );
  }
  return (
    <div>
      <div className="pp-head">
        <div className="pp-head-title">{data.partner.name}</div>
        <div className="pp-head-sub">
          {data.partner.partner_code
            ? <>Partner code <span className="mono">{data.partner.partner_code}</span> {G.middot}{' '}</>
            : null}
          {data.policies_total} polic{data.policies_total === 1 ? 'y' : 'ies'} referred
          {data.open_tickets > 0
            ? <> {G.middot} {data.open_tickets} open request
              {data.open_tickets === 1 ? '' : 's'}</>
            : null}
        </div>
      </div>

      {data.cycles.length === 0 ? (
        <div className="state">
          <div className="state-title">No business on record yet</div>
          <div className="state-text">
            Your referred policies appear here once BeyondSure loads them.
          </div>
        </div>
      ) : data.cycles.map((row) => (
        <section key={row.cycle} className="pp-cycle" aria-label={row.cycle_label}>
          <div className="pp-cycle-head">
            <span className="pp-cycle-title">{row.cycle_label}</span>
            <span className="pp-cycle-meta">
              {row.policies} polic{row.policies === 1 ? 'y' : 'ies'}
              {' '}{G.middot} premium{' '}
              <span className="mono">{formatMoney(row.net_premium_total)}</span>
            </span>
          </div>
          <div className="pp-products">
            {Object.entries(row.by_product).map(([label, n]) => (
              <span key={label} className="pp-prodchip">
                {label} <strong>{n}</strong>
              </span>
            ))}
          </div>
          <StatementBlock row={row} />
        </section>
      ))}
    </div>
  );
}
