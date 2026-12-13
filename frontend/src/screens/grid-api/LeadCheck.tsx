import { Fragment, useCallback, useEffect, useRef, useState } from 'react';
import { ApiError } from '../../api/client';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { gridApi } from './gridApiClient';
import type { LeadPage, LeadRow, QuoteDetail } from './gridApiClient';
import { isoDay, leadOutcome } from './gridApiLogic';

// Beyond leads: one page of the Beyond platform's own leads, each with the
// estimate it would get. Read-only; nothing is stored and no customer detail
// is shown or fetched to the browser.

export function LeadCheck() {
  const [from, setFrom] = useState(() => isoDay(new Date(), 6));
  const [upto, setUpto] = useState(() => isoDay(new Date()));
  const [page, setPage] = useState(1);
  const [data, setData] = useState<LeadPage | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [open, setOpen] = useState<string | null>(null);
  const token = useRef(0);

  const load = useCallback((f: string, u: string, p: number) => {
    const mine = ++token.current;
    setBusy(true); setError(null);
    gridApi.leads(f, u, p)
      .then((d) => { if (mine === token.current) { setData(d); setOpen(null); } })
      .catch((e) => {
        if (mine !== token.current) return;
        setError(e instanceof ApiError ? e.message : 'Could not read the leads.');
      })
      .finally(() => { if (mine === token.current) setBusy(false); });
  }, []);

  // One load on arrival; after that only on an explicit act.
  const started = useRef(false);
  useEffect(() => {
    if (started.current) return;
    started.current = true;
    load(from, upto, 1);
  }, [load, from, upto]);

  function go(p: number) { setPage(p); load(from, upto, p); }

  if (data && !data.configured) {
    return (
      <div className="state">
        <div className="state-title">Not connected to the Beyond platform</div>
        <div className="state-text">
          {data.detail} Set BEYOND_API_TOKEN on the server to read their
          leads here. The estimate API itself does not need it.
        </div>
      </div>
    );
  }

  const counts = data?.counts;
  const last = data?.last_page ?? 1;

  return (
    <div className="ga-leads">
      <div className="ga-toolbar">
        <label className="ga-inline">From
          <input type="date" className="ga-input" value={from} max={upto}
            onChange={(e) => setFrom(e.target.value)} />
        </label>
        <label className="ga-inline">To
          <input type="date" className="ga-input" value={upto} min={from}
            onChange={(e) => setUpto(e.target.value)} />
        </label>
        <button type="button" className="btn btn-primary" disabled={busy}
          onClick={() => go(1)}>
          {busy ? 'Reading...' : 'Read leads'}
        </button>
        <span className="ga-toolbar-note">
          Live from the Beyond platform {G.middot} read-only {G.middot} nothing stored
        </span>
      </div>

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not read the leads</div>
          <div className="state-text">{error}</div>
        </div>
      ) : null}

      {counts ? (
        <div className="ga-tiles">
          <Tile tone="ok" value={counts.priced} label="Priced, this page" />
          <Tile tone="hold" value={counts.not_available} label="Not available, this page" />
          <Tile tone="none" value={counts.not_ready} label="No plan picked yet, this page" />
          <Tile tone="none" value={data?.total ?? 0} label="Leads in the date range" />
        </div>
      ) : null}

      {data && data.rows.length === 0 && !error ? (
        <div className="state">
          <div className="state-title">No leads in this range</div>
          <div className="state-text">Pick other dates and read again.</div>
        </div>
      ) : null}

      {data && data.rows.length > 0 ? (
        <div className="ga-table-wrap">
          <table className="ga-table">
            <thead>
              <tr>
                <th>Lead</th><th>Partner</th><th>Product</th><th>Insurer</th>
                <th>Plan</th><th className="ga-num">Net premium</th>
                <th>Stage</th><th>Estimate</th>
                <th className="ga-num">Before GST</th>
              </tr>
            </thead>
            <tbody>
              {data.rows.map((row) => (
                <LeadLine key={row.ref} row={row} open={open === row.ref}
                  onToggle={() => setOpen(open === row.ref ? null : row.ref)} />
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      {data && last > 1 ? (
        <div className="ga-pager">
          <button type="button" className="btn btn-secondary"
            disabled={busy || page <= 1} onClick={() => go(page - 1)}>Previous</button>
          <span>Page {page} of {last}</span>
          <button type="button" className="btn btn-secondary"
            disabled={busy || page >= last} onClick={() => go(page + 1)}>Next</button>
        </div>
      ) : null}
    </div>
  );
}

function Tile({ tone, value, label }: { tone: 'ok' | 'hold' | 'none'; value: number; label: string }) {
  return (
    <div className={'ga-tile ga-tile-' + tone}>
      <div className="ga-tile-value">{value.toLocaleString('en-IN')}</div>
      <div className="ga-tile-label">{label}</div>
    </div>
  );
}

function LeadLine({ row, open, onToggle }: { row: LeadRow; open: boolean; onToggle: () => void }) {
  const outcome = leadOutcome(row.estimate);
  const est = row.estimate;
  const detail = est && typeof est.detail === 'object' ? (est.detail as QuoteDetail) : null;
  return (
    <Fragment>
      <tr className={'ga-row ga-row-' + outcome.tone + (open ? ' is-open' : '')}>
        <td>
          <button type="button" className="ga-row-btn" onClick={onToggle}
            aria-expanded={open}>
            <span aria-hidden="true">{open ? G.caretDown : G.arrow}</span> {row.ref}
          </button>
        </td>
        <td>{row.partner_code || G.dash}</td>
        <td>{row.product_type || row.product || G.dash}</td>
        <td>{row.insurer || G.dash}</td>
        <td>{row.plan || G.dash}</td>
        <td className="ga-num">{formatMoney(row.net_premium)}</td>
        <td>{row.lead_status}</td>
        <td>
          <span className={'ga-pill ga-pill-' + outcome.tone}>
            {outcome.tone === 'hold' ? <span aria-hidden="true">{G.doubleBar} </span> : null}
            {outcome.text}
          </span>
        </td>
        <td className="ga-num">
          {est?.status === 'OK' ? formatMoney(est.commission?.before_gst) : G.dash}
        </td>
      </tr>
      {open ? (
        <tr className="ga-row-detail">
          <td colSpan={9}>
            {row.estimate === null ? (
              <p>{row.not_ready}</p>
            ) : (
              <div className="ga-wire-grid">
                <div>
                  <div className="ga-wire-label">What their server would send</div>
                  <pre className="ga-code mp-scroll">{JSON.stringify(row.request, null, 2)}</pre>
                </div>
                <div>
                  <div className="ga-wire-label">
                    {est?.status === 'OK' ? 'Where the rate came from' : 'Why not'}
                  </div>
                  {est?.status === 'OK' ? (
                    <p>
                      {est.insurer} {G.middot} grid {est.grid?.slab} in force
                      from {est.grid?.effective_month}
                      {detail?.rate_cell?.note ? ' ' + G.middot + ' ' + detail.rate_cell.note : ''}.
                      Net payable {formatMoney(est.commission?.net_payable)}.
                    </p>
                  ) : (
                    <>
                      <p><code className="ga-code-chip">{est?.reason_code}</code> {est?.reason}</p>
                      {est?.fields_not_sent && est.fields_not_sent.length > 0 ? (
                        <p>Not sent, may be needed: {est.fields_not_sent.join(', ')}.</p>
                      ) : null}
                      {typeof est?.detail === 'string' ? (
                        <p className="ga-faint">{est.detail}</p>
                      ) : null}
                    </>
                  )}
                </div>
              </div>
            )}
          </td>
        </tr>
      ) : null}
    </Fragment>
  );
}
