import { useCallback, useEffect, useState } from 'react';
import type { PortalAdjustments as PortalAdjustmentsData } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { formatMoney, indiaDate } from '../../lib/format';
import { G } from '../../lib/glyphs';

// PARTNER-PORTAL-1: the adjustments made FOR this partner (released lines -
// the ones that print on a payout) and their own requests. A request asks in
// words; BeyondSure answers it here, verbatim. No money field anywhere on
// the form - an amount actually owed is raised inside Concord's own audited
// adjustment flow.

export function PortalAdjustments() {
  const [data, setData] = useState<PortalAdjustmentsData | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [subject, setSubject] = useState('');
  const [policyNo, setPolicyNo] = useState('');
  const [body, setBody] = useState('');
  const [busy, setBusy] = useState(false);
  const [formError, setFormError] = useState<string | null>(null);
  const [flash, setFlash] = useState<string | null>(null);

  const load = useCallback(() => {
    api.getPortalAdjustments()
      .then((d) => setData(d))
      .catch((e) => setError(e instanceof ApiError ? e.message
        : 'Could not load your adjustments.'));
  }, []);
  useEffect(() => { load(); }, [load]);

  const submit = () => {
    if (busy) return;
    setBusy(true);
    setFormError(null);
    setFlash(null);
    api.raisePortalTicket({
      subject: subject.trim(),
      body: body.trim(),
      linked_policy_no: policyNo.trim() || undefined,
    })
      .then(() => {
        setSubject(''); setPolicyNo(''); setBody('');
        setFlash('Request sent - BeyondSure will answer it here.');
        load();
      })
      .catch((e) => setFormError(e instanceof ApiError ? e.message
        : 'The request could not be sent.'))
      .finally(() => setBusy(false));
  };

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-title">Could not load</div>
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (data === null) {
    return (
      <div className="state" aria-busy="true">
        <div className="state-title">Loading adjustments...</div>
      </div>
    );
  }
  return (
    <div>
      <section className="pp-cycle" aria-label="Adjustments on your payouts">
        <div className="pp-cycle-head">
          <span className="pp-cycle-title">Adjustments on your payouts</span>
          <span className="pp-cycle-meta">
            released lines {G.middot} each prints on a payout advice
          </span>
        </div>
        {data.adjustments.length === 0 ? (
          <span className="pp-muted">No adjustments have been released.</span>
        ) : (
          <table className="pp-table">
            <thead>
              <tr>
                <th>Cycle</th><th>Kind</th><th>Reason</th>
                <th className="num">Gross</th><th className="num">GST</th>
                <th className="num">TDS</th><th className="num">Net</th>
              </tr>
            </thead>
            <tbody>
              {data.adjustments.map((a) => (
                <tr key={a.id}>
                  <td>{a.cycle_label}</td>
                  <td>{a.kind_label}</td>
                  <td className="pp-reason">{a.reason}</td>
                  <td className="num mono">{formatMoney(a.gross)}</td>
                  <td className="num mono">{formatMoney(a.gst)}</td>
                  <td className="num mono">{formatMoney(a.tds)}</td>
                  <td className="num mono">{formatMoney(a.net)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>

      <section className="pp-cycle" aria-label="Raise a request">
        <div className="pp-cycle-head">
          <span className="pp-cycle-title">Raise a request</span>
          <span className="pp-cycle-meta">
            a reward, a correction, anything you believe is owed or wrong
          </span>
        </div>
        {flash ? <div className="pp-flash" role="status">{G.check} {flash}</div> : null}
        <div className="pp-form">
          <input className="tool-search pp-input" type="text" maxLength={200}
            placeholder="Subject (what is this about?)"
            value={subject} disabled={busy}
            onChange={(e) => setSubject(e.target.value)}
            aria-label="Request subject" />
          <input className="tool-search pp-input" type="text" maxLength={100}
            placeholder="Policy number (optional)"
            value={policyNo} disabled={busy}
            onChange={(e) => setPolicyNo(e.target.value)}
            aria-label="Linked policy number" />
          <textarea className="tool-search pp-body" maxLength={1000} rows={4}
            placeholder="Describe it - what happened, and what you believe is owed or wrong."
            value={body} disabled={busy}
            onChange={(e) => setBody(e.target.value)}
            aria-label="Request description" />
          {formError ? (
            <div className="pp-error" role="alert">{formError}</div>
          ) : null}
          <button type="button" className="btn btn-primary pp-btn-sm"
            disabled={busy} onClick={submit}>
            {busy ? 'Sending...' : 'Send request'}
          </button>
        </div>
      </section>

      <section className="pp-cycle" aria-label="Your requests">
        <div className="pp-cycle-head">
          <span className="pp-cycle-title">Your requests</span>
        </div>
        {data.tickets.length === 0 ? (
          <span className="pp-muted">Nothing raised yet.</span>
        ) : data.tickets.map((t) => (
          <div key={t.id} className="pp-ticket">
            <div className="pp-ticket-head">
              <span className="pp-ticket-subject">{t.subject}</span>
              <span className={'pp-paychip ' + t.status.toLowerCase()}>
                {t.status_label}
              </span>
            </div>
            <div className="pp-ticket-body">
              {t.linked_policy_no
                ? <span className="mono">{t.linked_policy_no} {G.middot} </span>
                : null}
              {t.body}
            </div>
            {t.resolution_note ? (
              <div className="pp-ticket-answer">
                <strong>BeyondSure:</strong> {t.resolution_note}
                {t.resolved_at ? (
                  <span className="pp-muted">
                    {' '}{G.middot} {indiaDate(t.resolved_at)}
                  </span>
                ) : null}
              </div>
            ) : null}
          </div>
        ))}
      </section>
    </div>
  );
}
