import { useCallback, useEffect, useRef, useState } from 'react';
import type { FormEvent } from 'react';
import { ApiError } from '../../api/client';
import { ModalShell } from '../../components/ModalShell';
import { G } from '../../lib/glyphs';
import { gridApi } from './gridApiClient';
import type { ApiClientRow, ApiClientsPayload } from './gridApiClient';

// API keys (Admin only). A key is shown ONCE, when it is made; Concord keeps
// only its hash. Making and revoking are audited.

export function KeyPanel() {
  const [data, setData] = useState<ApiClientsPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [name, setName] = useState('');
  const [limit, setLimit] = useState('120');
  const [withDetail, setWithDetail] = useState(false);
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [fresh, setFresh] = useState<{ name: string; key: string } | null>(null);
  const [copied, setCopied] = useState(false);
  const [revoking, setRevoking] = useState<ApiClientRow | null>(null);
  const [revokeBusy, setRevokeBusy] = useState(false);
  const [revokeError, setRevokeError] = useState<string | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);

  const load = useCallback(() => {
    gridApi.clients()
      .then((d) => { setData(d); setError(null); })
      .catch((e) => setError(e instanceof ApiError ? e.message : 'Could not load the keys.'));
  }, []);
  useEffect(() => { load(); }, [load]);

  async function create(e: FormEvent) {
    e.preventDefault();
    if (busy) return;
    setBusy(true); setFormError(null); setCopied(false);
    try {
      const d = await gridApi.createClient({
        name, rate_limit_per_min: /^\d+$/.test(limit.trim()) ? Number(limit) : -1,
        include_detail: withDetail,
      });
      setData(d);
      if (d.created) setFresh({ name: d.created.name, key: d.created.key });
      setName(''); setWithDetail(false);
    } catch (err) {
      setFormError(err instanceof ApiError ? err.message : 'Could not make the key.');
    } finally { setBusy(false); }
  }

  async function copy() {
    if (!fresh) return;
    try {
      await navigator.clipboard.writeText(fresh.key);
      setCopied(true);
    } catch {
      setCopied(false);
    }
  }

  async function revoke() {
    if (!revoking || revokeBusy) return;
    setRevokeBusy(true); setRevokeError(null);
    try {
      setData(await gridApi.revokeClient(revoking.id));
      setRevoking(null);
    } catch (err) {
      setRevokeError(err instanceof ApiError ? err.message : 'Could not revoke the key.');
    } finally { setRevokeBusy(false); }
  }

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load the API keys</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (!data) {
    return <div className="state" aria-busy="true"><div className="state-title">Loading the keys...</div></div>;
  }

  return (
    <div className="ga-keys">
      {fresh ? (
        <div className="ga-card ga-fresh" role="status">
          <div className="ga-fresh-title">
            <span aria-hidden="true">{G.check}</span> Key made for {fresh.name}. Copy it now.
          </div>
          <div className="ga-fresh-text">
            This is the only time it is shown. Concord keeps a hash, not the
            key. Hand it to their tech lead directly, not by mail.
          </div>
          <div className="ga-fresh-row">
            <code className="ga-key">{fresh.key}</code>
            <button type="button" className="btn btn-primary" onClick={copy}>
              {copied ? 'Copied' : 'Copy'}
            </button>
            <button type="button" className="btn btn-secondary" onClick={() => setFresh(null)}>
              I have saved it
            </button>
          </div>
        </div>
      ) : null}

      <form className="ga-card ga-newkey" onSubmit={create}>
        <div className="ga-card-title">New key</div>
        <div className="ga-newkey-row">
          <div className="ga-field">
            <label htmlFor="ga-key-name">Who is it for</label>
            <input id="ga-key-name" className="ga-input" value={name} maxLength={100}
              placeholder="Beyond platform" onChange={(e) => setName(e.target.value)} />
          </div>
          <div className="ga-field ga-field-narrow">
            <label htmlFor="ga-key-limit">Calls a minute</label>
            <input id="ga-key-limit" className="ga-input" value={limit} inputMode="numeric"
              onChange={(e) => setLimit(e.target.value)} />
          </div>
          <label className="ga-check">
            <input type="checkbox" checked={withDetail}
              onChange={(e) => setWithDetail(e.target.checked)} />
            Send the engine&apos;s own reason (testing only)
          </label>
          <button type="submit" className="btn btn-primary" disabled={busy || name.trim() === ''}>
            {busy ? 'Making...' : 'Make key'}
          </button>
        </div>
        {formError ? (
          <div className="ga-field-error" role="alert">
            <span aria-hidden="true">{G.triangle}</span> {formError}
          </div>
        ) : null}
      </form>

      {data.clients.length === 0 ? (
        <div className="state">
          <div className="state-title">No keys yet</div>
          <div className="state-text">Make one above. Until then nobody outside Concord can call the API.</div>
        </div>
      ) : (
        <div className="ga-table-wrap">
          <table className="ga-table">
            <thead>
              <tr>
                <th>For</th><th>Key starts</th><th>Status</th>
                <th className="ga-num">Calls a minute</th>
                <th className="ga-num">Calls today</th>
                <th className="ga-num">Priced / not / unreadable (all time)</th>
                <th>Last used</th><th>Made by</th><th />
              </tr>
            </thead>
            <tbody>
              {data.clients.map((c) => (
                <tr key={c.id} className={c.is_active ? '' : 'ga-row-off'}>
                  <td>{c.name}{c.include_detail ? <span className="ga-code-chip">detail on</span> : null}</td>
                  <td><code>{c.key_prefix}{G.ellipsis}</code></td>
                  <td>
                    <span className={'ga-pill ' + (c.is_active ? 'ga-pill-ok' : 'ga-pill-none')}>
                      {c.is_active ? 'Active' : 'Revoked'}
                    </span>
                  </td>
                  <td className="ga-num">{c.rate_limit_per_min}</td>
                  <td className="ga-num">{c.today.calls}</td>
                  <td className="ga-num">
                    {c.total.quotes_ok} / {c.total.quotes_not_available} / {c.total.quotes_invalid}
                  </td>
                  <td>{c.last_used ?? 'Never'}</td>
                  <td>{c.created_by ?? G.dash}</td>
                  <td className="ga-num">
                    {c.is_active ? (
                      <button type="button" className="btn btn-secondary ga-btn-danger"
                        onClick={() => { setRevokeError(null); setRevoking(c); }}>
                        Revoke
                      </button>
                    ) : null}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {revoking ? (
        <ModalShell
          title={'Revoke the key for ' + revoking.name + '?'}
          intro="Their calls stop working at once. It cannot be turned back on: make a new key instead."
          busy={revokeBusy} busyLine="Revoking..." error={revokeError}
          onCancel={() => { if (!revokeBusy) setRevoking(null); }}
          onConfirm={revoke} confirmLabel="Revoke key" confirmRef={confirmRef}>
          <p className="ga-faint">Key starting {revoking.key_prefix}{G.ellipsis}. Recorded in the audit log.</p>
        </ModalShell>
      ) : null}
    </div>
  );
}
