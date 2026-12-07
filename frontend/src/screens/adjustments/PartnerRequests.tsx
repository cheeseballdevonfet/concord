import { useCallback, useEffect, useState } from 'react';
import type { AdjustmentTicketQueue, PortalTicket } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { indiaDate } from '../../lib/format';
import { G } from '../../lib/glyphs';

// PARTNER-PORTAL-1: the ops side of the partner-request queue. A partner
// raised it in words on their portal; the answer typed here is what they
// read there, VERBATIM - which is why an empty answer is refused. Answering
// moves no money: an amount actually owed is raised as an adjustment entry
// through its own chain, right above this panel.

function RequestRow({ t, canResolve, onAnswered }: {
  t: PortalTicket;
  canResolve: boolean;
  onAnswered: (row: PortalTicket) => void;
}) {
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState<'resolve' | 'decline' | null>(null);
  const [error, setError] = useState<string | null>(null);
  const open = t.status === 'OPEN';

  const act = (action: 'resolve' | 'decline') => {
    if (busy) return;
    setBusy(action);
    setError(null);
    api.resolveAdjustmentTicket(t.id, action, note.trim())
      .then((row) => onAnswered(row))
      .catch((e) => setError(e instanceof ApiError ? e.message
        : 'The answer could not be recorded.'))
      .finally(() => setBusy(null));
  };

  return (
    <div className="adj-req">
      <div className="adj-req-head">
        <span className="adj-req-partner">{t.partner}</span>
        <span className="adj-req-subject">{t.subject}</span>
        <span className={'adj-req-chip ' + t.status.toLowerCase()}>
          {t.status_label}
        </span>
        <span className="adj-req-when">{indiaDate(t.created_at)}</span>
      </div>
      <div className="adj-req-body">
        {t.linked_policy_no
          ? <span className="mono">{t.linked_policy_no} {G.middot} </span>
          : null}
        {t.body}
      </div>
      {open && canResolve ? (
        <div className="adj-req-answer">
          <input
            type="text"
            className="tool-search adj-req-note"
            placeholder="The answer the partner will read, verbatim..."
            value={note}
            maxLength={500}
            disabled={busy !== null}
            onChange={(e) => setNote(e.target.value)}
            aria-label={'Answer to ' + t.partner}
          />
          <button type="button" className="btn btn-primary adj-req-btn"
            disabled={busy !== null} onClick={() => act('resolve')}>
            {busy === 'resolve' ? 'Recording...' : 'Resolve'}
          </button>
          <button type="button" className="btn btn-secondary adj-req-btn"
            disabled={busy !== null} onClick={() => act('decline')}>
            {busy === 'decline' ? 'Recording...' : 'Decline'}
          </button>
        </div>
      ) : null}
      {t.resolution_note ? (
        <div className="adj-req-resolved">
          {t.resolved_by}: {t.resolution_note}
        </div>
      ) : null}
      {error ? <div className="adj-req-error" role="alert">{error}</div> : null}
    </div>
  );
}

export function PartnerRequests() {
  const [data, setData] = useState<AdjustmentTicketQueue | null>(null);
  const [error, setError] = useState<string | null>(null);

  const load = useCallback(() => {
    api.getAdjustmentTickets()
      .then((d) => setData(d))
      .catch((e) => setError(e instanceof ApiError ? e.message
        : 'Could not load the partner requests.'));
  }, []);
  useEffect(() => { load(); }, [load]);

  if (error) {
    return (
      <div className="state state-error" role="alert">
        <div className="state-text">{error}</div>
      </div>
    );
  }
  if (data === null || data.rows.length === 0) {
    return null;   // no queue, no noise - the section renders only with rows
  }
  const openCount = data.rows.filter((t) => t.status === 'OPEN').length;
  return (
    <section className="adj-req-section" aria-label="Partner requests">
      <div className="adj-req-title">
        PARTNER REQUESTS
        {openCount > 0 ? (
          <span className="adj-req-count">{openCount} open</span>
        ) : null}
        <span className="adj-req-note-cap">
          raised on the partner portal {G.middot} the answer is read there
          verbatim {G.middot} money, if owed, is raised as an adjustment above
        </span>
      </div>
      {data.rows.map((t) => (
        <RequestRow key={t.id} t={t} canResolve={data.can_resolve}
          onAnswered={() => load()} />
      ))}
    </section>
  );
}
