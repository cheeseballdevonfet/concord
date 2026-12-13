import { useEffect, useMemo, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { ApiError } from '../../api/client';
import type { PartnerRow } from '../../api/types';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { gridApi } from './gridApiClient';
import type { QuoteAnswer, QuoteDetail, QuoteReference } from './gridApiClient';
import {
  EMPTY_FORM, FIELD_LABELS, PRODUCT_INPUTS, SAMPLES, applySample,
  buildRequest, curlFor, publicAnswer,
} from './gridApiLogic';
import type { QuoteForm } from './gridApiLogic';

// Try a quote: the same pricing the Beyond platform's server gets, run by a
// signed-in member of staff. Left: the quote. Right: the answer with its
// provenance, then the exact request and response.

const HINTS: Partial<Record<keyof QuoteForm, string>> = {
  net_premium: 'Before GST',
  policy_date: 'Blank = today',
  od_premium: 'A car OD or package pays on this',
  policy_term_years: 'Only when paid once for 2+ years',
  segment: 'Health - PA for personal accident',
  insured_age: 'Some insurers pay by age band',
};

const SELECTS: Partial<Record<keyof QuoteForm, keyof QuoteReference>> = {
  product: 'products',
  business_type: 'business_types',
  vehicle_type: 'vehicle_types',
  policy_type: 'policy_types',
};

export function QuoteTry({ reference, partners }: {
  reference: QuoteReference;
  partners: PartnerRow[];
}) {
  const coded = useMemo(
    () => partners.filter((p) => p.partner_code)
      .sort((a, b) => (a.partner_code ?? '').localeCompare(b.partner_code ?? '')),
    [partners]);
  const [form, setForm] = useState<QuoteForm>(EMPTY_FORM);
  const [answer, setAnswer] = useState<QuoteAnswer | null>(null);
  const [sent, setSent] = useState<Record<string, string | number> | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const token = useRef(0);

  // Start on a partner that exists, so the first click prices something.
  useEffect(() => {
    if (form.partner_code !== '' || coded.length === 0) return;
    const preferred = coded.find((p) => p.partner_code === 'XLNC') ?? coded[0];
    setForm((f) => ({ ...f, partner_code: preferred.partner_code ?? '' }));
  }, [coded, form.partner_code]);

  function set(name: keyof QuoteForm, value: string) {
    setForm((f) => ({ ...f, [name]: value }));
  }

  async function run(next: QuoteForm) {
    const body = buildRequest(next);
    const mine = ++token.current;
    setBusy(true); setError(null);
    try {
      const result = await gridApi.preview(body);
      if (mine !== token.current) return;
      setAnswer(result); setSent(body);
    } catch (e) {
      if (mine !== token.current) return;
      setAnswer(null); setSent(body);
      setError(e instanceof ApiError ? e.message : 'Could not get an estimate.');
    } finally {
      if (mine === token.current) setBusy(false);
    }
  }

  function submit(e: FormEvent) {
    e.preventDefault();
    void run(form);
  }

  function pick(index: number) {
    const next = applySample(form, SAMPLES[index]);
    setForm(next);
    void run(next);
  }

  const extra = PRODUCT_INPUTS[form.product] ?? [];
  const errors = answer?.status === 'INVALID' ? (answer.errors ?? {}) : {};
  const origin = window.location.origin;

  function input(name: keyof QuoteForm) {
    const selectKey = SELECTS[name];
    const id = 'ga-f-' + name;
    const err = errors[name];
    return (
      <div className={'ga-field' + (err ? ' has-error' : '')} key={name}>
        <label htmlFor={id}>{FIELD_LABELS[name]}</label>
        {name === 'partner_code' ? (
          <select id={id} className="ga-input" value={form.partner_code}
            onChange={(e) => set(name, e.target.value)}>
            <option value="">Pick a partner</option>
            {coded.map((p) => (
              <option key={p.id} value={p.partner_code ?? ''}>
                {p.partner_code} {G.middot} {p.name}
              </option>
            ))}
          </select>
        ) : selectKey ? (
          <select id={id} className="ga-input" value={form[name]}
            onChange={(e) => set(name, e.target.value)}>
            {name === 'product' || name === 'business_type' ? null
              : <option value="">Not sent</option>}
            {(reference[selectKey] as string[]).map((v) => (
              <option key={v} value={v}>{v}</option>
            ))}
          </select>
        ) : (
          <input id={id} className="ga-input" value={form[name]}
            type={name === 'policy_date' ? 'date' : 'text'}
            inputMode={name === 'insurer' || name === 'plan_name'
              || name === 'segment' || name === 'policy_date' ? undefined : 'decimal'}
            list={name === 'insurer' ? 'ga-insurers' : undefined}
            autoComplete="off"
            onChange={(e) => set(name, e.target.value)} />
        )}
        {err ? <div className="ga-field-error" role="alert">{err}</div>
          : HINTS[name] ? <div className="ga-field-hint">{HINTS[name]}</div> : null}
      </div>
    );
  }

  return (
    <div className="ga-try">
      <form className="ga-card ga-form" onSubmit={submit} noValidate>
        <div className="ga-card-title">The quote</div>
        <div className="ga-samples" role="group" aria-label="Sample quotes">
          {SAMPLES.map((s, i) => (
            <button key={s.label} type="button" className="ga-chip"
              onClick={() => pick(i)} disabled={busy}>
              {s.label}
            </button>
          ))}
        </div>
        <div className="ga-fields">
          {input('partner_code')}
          {input('product')}
          <div className="ga-span">{input('insurer')}</div>
          {input('business_type')}
          {input('net_premium')}
          {extra.map((name) => input(name))}
          {input('policy_date')}
        </div>
        <datalist id="ga-insurers">
          {reference.insurers.map((name) => <option key={name} value={name} />)}
        </datalist>
        <div className="ga-form-actions">
          <button type="submit" className="btn btn-primary" disabled={busy}>
            {busy ? 'Pricing...' : 'Get estimate'}
          </button>
          <button type="button" className="btn btn-secondary" disabled={busy}
            onClick={() => { setForm({ ...EMPTY_FORM, partner_code: form.partner_code }); setAnswer(null); setSent(null); setError(null); }}>
            Clear
          </button>
        </div>
      </form>

      <div className="ga-result-col">
        {error ? (
          <div className="state state-error" role="alert">
            <div className="state-title">Could not get an estimate</div>
            <div className="state-text">{error}</div>
          </div>
        ) : answer === null ? (
          <div className="ga-card ga-empty">
            <div className="ga-empty-title">No estimate yet</div>
            <div className="ga-empty-text">
              Pick a sample or fill in a quote. Nothing is saved: an
              estimate is worked out and thrown away.
            </div>
          </div>
        ) : (
          <Result answer={answer} key={JSON.stringify(sent)} />
        )}

        {sent && answer ? (
          <div className="ga-card ga-wire">
            <div className="ga-card-title">What their server sends and gets back</div>
            <div className="ga-wire-grid">
              <div>
                <div className="ga-wire-label">POST /api/quote/estimate/</div>
                <pre className="ga-code mp-scroll">{JSON.stringify(sent, null, 2)}</pre>
              </div>
              <div>
                <div className="ga-wire-label">
                  {answer.status === 'INVALID' ? 'HTTP 400' : 'HTTP 200'}
                </div>
                <pre className="ga-code mp-scroll">{JSON.stringify(publicAnswer(answer), null, 2)}</pre>
              </div>
            </div>
            <div className="ga-wire-label">As a command</div>
            <pre className="ga-code mp-scroll">{curlFor(origin, sent)}</pre>
          </div>
        ) : null}
      </div>
    </div>
  );
}

function Result({ answer }: { answer: QuoteAnswer }) {
  if (answer.status === 'INVALID') {
    const errors = Object.entries(answer.errors ?? {});
    return (
      <div className="ga-card ga-result ga-result-hold" role="status">
        <div className="ga-result-tag">
          <span aria-hidden="true">{G.triangle}</span> Request not readable
        </div>
        <div className="ga-result-reason">
          {errors.length === 1 ? 'One field needs fixing.'
            : errors.length + ' fields need fixing.'}
        </div>
        <ul className="ga-list">
          {errors.map(([field, message]) => (
            <li key={field}><code>{field}</code> {G.dash} {message}</li>
          ))}
        </ul>
      </div>
    );
  }
  if (answer.status === 'NOT_AVAILABLE') {
    const missing = answer.fields_not_sent ?? [];
    return (
      <div className="ga-card ga-result ga-result-hold" role="status">
        <div className="ga-result-tag">
          <span aria-hidden="true">{G.doubleBar}</span> Not available
          <span className="ga-code-chip">{answer.reason_code}</span>
        </div>
        <div className="ga-result-reason">{answer.reason}</div>
        <div className="ga-result-note">
          No figure is shown to the partner. Concord never guesses a rate.
        </div>
        {missing.length > 0 ? (
          <div className="ga-missing">
            <span className="ga-missing-label">Not sent, may be needed</span>
            {missing.map((f) => <code key={f} className="ga-code-chip">{f}</code>)}
          </div>
        ) : null}
        {typeof answer.detail === 'string' && answer.detail ? (
          <details className="ga-detail">
            <summary>What the engine said (staff only)</summary>
            <p>{answer.detail}</p>
          </details>
        ) : null}
        <Warnings items={answer.warnings} />
      </div>
    );
  }

  const c = answer.commission;
  const detail = typeof answer.detail === 'object' ? (answer.detail as QuoteDetail) : null;
  const cellNote = detail?.rate_cell?.note ?? '';
  const baseLabel = answer.base?.field === 'od_premium' ? 'OD premium' : 'Net premium';
  if (!c || !answer.base) return null;
  return (
    <div className="ga-card ga-result ga-result-ok" role="status">
      <div className="ga-result-tag">
        <span aria-hidden="true">{G.check}</span> Estimated
        <span className="ga-code-chip">{answer.partner_code}</span>
        <span className="ga-code-chip">{answer.product}</span>
        <span className="ga-code-chip">{answer.business_type}</span>
      </div>
      <div className="ga-figures">
        <div className="ga-figure">
          <div className="ga-figure-value ga-rise">{answer.rate_pct}%</div>
          <div className="ga-figure-label">Rate</div>
        </div>
        <div className="ga-figure">
          <div className="ga-figure-value ga-rise">{formatMoney(c.before_gst)}</div>
          <div className="ga-figure-label">Commission before GST</div>
        </div>
        <div className="ga-figure">
          <div className="ga-figure-value ga-rise">{formatMoney(c.net_payable)}</div>
          <div className="ga-figure-label">Net payable after TDS</div>
        </div>
      </div>

      <table className="ga-chain">
        <tbody>
          <tr>
            <td>{baseLabel}</td>
            <td className="ga-num">{formatMoney(answer.base.amount)}</td>
          </tr>
          <tr>
            <td>{G.times} rate {answer.rate_pct}% {G.divide} (1 + GST {answer.gst_pct}%)</td>
            <td className="ga-num">{formatMoney(c.before_gst)}</td>
          </tr>
          <tr>
            <td>{G.plus} GST</td>
            <td className="ga-num">{formatMoney(c.gst)}</td>
          </tr>
          <tr className="ga-chain-sum">
            <td>Commission with GST</td>
            <td className="ga-num">{formatMoney(c.with_gst)}</td>
          </tr>
          <tr>
            <td>{G.minus} TDS {answer.tds_pct}%</td>
            <td className="ga-num">{formatMoney(c.tds)}</td>
          </tr>
          <tr className="ga-chain-sum">
            <td>Net payable</td>
            <td className="ga-num">{formatMoney(c.net_payable)}</td>
          </tr>
        </tbody>
      </table>

      <div className="ga-prov">
        <span className="ga-prov-label">Where the rate came from</span>
        <span className="ga-code-chip">{answer.insurer}</span>
        {answer.grid?.slab ? <span className="ga-code-chip">grid {answer.grid.slab}</span> : null}
        {answer.grid?.effective_month
          ? <span className="ga-code-chip">in force from {answer.grid.effective_month}</span> : null}
        {cellNote ? <span className="ga-code-chip">{cellNote}</span> : null}
        <span className="ga-code-chip">priced as of {answer.as_of}</span>
      </div>
      {answer.multi_year ? (
        <div className="ga-result-note">
          Multi-year: {formatMoney(answer.multi_year.full_base)} {G.divide}{' '}
          {answer.multi_year.term_years} years = {formatMoney(answer.multi_year.divided_base)} a year.
        </div>
      ) : null}
      <Warnings items={answer.warnings} />
    </div>
  );
}

function Warnings({ items }: { items: string[] }) {
  if (!items || items.length === 0) return null;
  return (
    <ul className="ga-list ga-warnings">
      {items.map((w) => <li key={w}>{w}</li>)}
    </ul>
  );
}
