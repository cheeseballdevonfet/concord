import { G } from '../../lib/glyphs';
import type { QuoteReference } from './gridApiClient';
import { curlFor } from './gridApiLogic';

// How to call it: the one page their developer needs. Every list here comes
// from the server's own reference, so it cannot drift from what is accepted.

const TYPE_WORDS: Record<string, string> = {
  str: 'text', money: 'number', int: 'whole number', date: 'date',
};

const EXAMPLE = {
  ref: 'HE00003-CUS2917-XLNC-NB', partner_code: 'XLNC', product: 'HEALTH',
  insurer: 'Niva Bupa Health Insurance Company Limited',
  business_type: 'FRESH', net_premium: '19316.21', sum_insured: '1000000',
};

export function CallGuide({ reference }: { reference: QuoteReference }) {
  const origin = window.location.origin;
  return (
    <div className="ga-guide">
      <div className="ga-card">
        <div className="ga-card-title">The call</div>
        <ul className="ga-list">
          <li><code>POST {origin}/api/quote/estimate/</code> with one quote as JSON.</li>
          <li>Send the key in <code>X-API-Key</code> (or <code>Authorization: Bearer</code>). Server to server only: never put the key in a browser or an app.</li>
          <li>Up to {reference.max_batch} quotes in one call: send <code>{'{"quotes": [ ... ]}'}</code>, get <code>results</code> back in the same order.</li>
          <li>Do not send the customer&apos;s name, mobile or email. Concord does not need them and ignores them.</li>
        </ul>
        <pre className="ga-code mp-scroll">{curlFor(origin, EXAMPLE)}</pre>
      </div>

      <div className="ga-card">
        <div className="ga-card-title">The three answers</div>
        <table className="ga-table ga-table-plain">
          <tbody>
            <tr><td><code>OK</code></td><td>HTTP 200</td><td>Priced. Show <code>rate_pct</code> and the commission, labelled Estimated.</td></tr>
            <tr><td><code>NOT_AVAILABLE</code></td><td>HTTP 200</td><td>Concord cannot price it. Show nothing. <code>reason_code</code> says why.</td></tr>
            <tr><td><code>INVALID</code></td><td>HTTP 400</td><td>The request cannot be read. <code>errors</code> names each field.</td></tr>
          </tbody>
        </table>
        <p className="ga-faint">
          Also: 401 for a missing or wrong key, 429 when the key&apos;s calls
          a minute are used up.
        </p>
      </div>

      <div className="ga-card">
        <div className="ga-card-title">Fields</div>
        <div className="ga-table-wrap">
          <table className="ga-table">
            <thead><tr><th>Field</th><th>Type</th><th>Needed</th><th>What it is</th></tr></thead>
            <tbody>
              {reference.fields.map((f) => (
                <tr key={f.name}>
                  <td><code>{f.name}</code></td>
                  <td>{TYPE_WORDS[f.type] ?? f.type}</td>
                  <td>{f.required ? 'Always' : G.dash}</td>
                  <td>{f.help}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="ga-card">
        <div className="ga-card-title">Reason codes</div>
        <div className="ga-table-wrap">
          <table className="ga-table">
            <thead><tr><th>Code</th><th>Meaning</th></tr></thead>
            <tbody>
              {Object.entries(reference.reason_codes).map(([code, text]) => (
                <tr key={code}><td><code>{code}</code></td><td>{text}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="ga-card">
        <div className="ga-card-title">Insurer names Concord knows ({reference.insurers.length})</div>
        <p className="ga-faint">
          Any other spelling answers INSURER_UNKNOWN until it is added as an
          alias on the insurer list.
        </p>
        <div className="ga-namelist">
          {reference.insurers.map((n) => <span key={n} className="ga-code-chip">{n}</span>)}
        </div>
      </div>
    </div>
  );
}
