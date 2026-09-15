import { useEffect, useState } from 'react';
import type { ReconUncoveredInsurer, ReconUploadResponse } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { cycleLabelLong } from '../../lib/cycles';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';

// RECON-NOSTMT-1 (s109 follow-on 12). The insurers whose records for the cycle
// were never checked against a statement. The pay point refuses a partner's
// whole payout while any member is unchecked, and nothing used to clear that:
// there was no hold to release. Recording "no statement received" puts those
// records ON HOLD with that reason (and the note), so Finance can release them
// in Pending payout holds below - or keep them held until the statement comes.
// Recording pays nothing. The list, the gate and every refusal are the
// server's; this panel computes no figure.
const NOTE_MAX = 300;

export function NoStatementPanel({ cycle, reloadTick, onRecorded }: {
  cycle: string;
  reloadTick: number;
  onRecorded: (resp: ReconUploadResponse) => void;
}) {
  const [rows, setRows] = useState<ReconUncoveredInsurer[] | null>(null);
  const [canRecord, setCanRecord] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);
  const [openId, setOpenId] = useState<number | null>(null);
  const [note, setNote] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let alive = true;
    setLoadError(null);
    api.getReconUncovered(cycle)
      .then((list) => {
        if (!alive) return;
        setRows(list.results);
        setCanRecord(list.can_record);
      })
      .catch((e) => {
        if (!alive) return;
        setRows(null);
        setLoadError(e instanceof ApiError ? e.message
          : 'Could not load the insurers waiting on a statement.');
      });
    return () => { alive = false; };
  }, [cycle, reloadTick]);

  useEffect(() => {
    setOpenId(null);
    setNote('');
    setError(null);
  }, [cycle]);

  if (loadError) {
    return (
      <section className="rc-nostmt" aria-label="Insurers with no statement">
        <div className="rc-import-error" role="alert">
          <span className="rc-import-error-glyph" aria-hidden="true">{G.triangle}</span>
          <span>{loadError}</span>
        </div>
      </section>
    );
  }
  if (!rows || rows.length === 0) return null;

  const total = rows.reduce((n, r) => n + r.records, 0);

  async function record(insurerId: number) {
    if (submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const resp = await api.recordNoStatement(cycle, insurerId, note.trim());
      setOpenId(null);
      setNote('');
      onRecorded(resp);
    } catch (e) {
      setError(e instanceof ApiError ? e.message
        : 'The no-statement record could not be saved. Try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="rc-nostmt" aria-label="Insurers with no statement">
      <div className="rc-import-head">
        <div className="rc-import-title">Not checked against a statement</div>
        <div className="rc-import-sub">
          {total} record{total === 1 ? '' : 's'} for {cycleLabelLong(cycle)}
          {' '}{total === 1 ? 'has' : 'have'} no insurer statement behind{' '}
          {total === 1 ? 'it' : 'them'}, so {total === 1 ? 'its partner' : 'their partners'}
          {' '}cannot be paid yet. If a statement is not coming, record that:
          the records go on hold as {G.quoteL}no statement received{G.quoteR}, and
          Finance releases them below.
        </div>
      </div>

      <ul className="rc-nostmt-list">
        {rows.map((r) => {
          const key = r.insurer_id ?? r.insurer;
          const open = r.insurer_id !== null && openId === r.insurer_id;
          return (
            <li key={key} className={'rc-nostmt-row' + (open ? ' open' : '')}>
              <div className="rc-nostmt-line">
                <div className="rc-nostmt-name">
                  <span className="rc-nostmt-insurer">{r.insurer}</span>
                  <span className="rc-nostmt-meta mono">
                    {r.records} record{r.records === 1 ? '' : 's'} {G.middot}
                    {' '}{formatMoney(r.net_payable)} waiting
                  </span>
                </div>
                {r.has_statement ? (
                  <span className="rc-nostmt-hint">
                    A statement came {G.dash} re-run reconciliation for these
                  </span>
                ) : r.insurer_id === null ? (
                  <span className="rc-nostmt-hint">
                    Not in the insurer master {G.dash} fix the insurer first
                  </span>
                ) : !open ? (
                  <button
                    type="button"
                    className="btn btn-secondary"
                    disabled={!canRecord || submitting}
                    title={canRecord ? undefined
                      : 'Operations, Finance or Admin record this'}
                    onClick={() => {
                      setOpenId(r.insurer_id);
                      setNote('');
                      setError(null);
                    }}
                  >
                    Record no statement
                  </button>
                ) : null}
              </div>

              {open ? (
                <div className="rc-nostmt-form">
                  <label className="rc-field-label" htmlFor={`nostmt-note-${key}`}>
                    What was done to get it
                  </label>
                  <textarea
                    id={`nostmt-note-${key}`}
                    className="rc-input rc-nostmt-note"
                    rows={2}
                    maxLength={NOTE_MAX}
                    placeholder="For example: chased the insurer on 12 Aug, no reply"
                    value={note}
                    disabled={submitting}
                    onChange={(e) => setNote(e.target.value)}
                  />
                  <div className="rc-nostmt-actions">
                    <span className="rc-field-hint">
                      {r.records} record{r.records === 1 ? '' : 's'} will go on hold.
                      Nothing is paid until Finance releases {r.records === 1 ? 'it' : 'them'}.
                    </span>
                    <span className="rc-nostmt-buttons">
                      <button type="button" className="btn btn-secondary"
                        disabled={submitting}
                        onClick={() => { setOpenId(null); setError(null); }}>
                        Cancel
                      </button>
                      <button type="button" className="btn btn-primary"
                        disabled={submitting || note.trim() === ''}
                        onClick={() => { if (r.insurer_id !== null) void record(r.insurer_id); }}>
                        {submitting ? 'Recording...' : 'Record and hold'}
                      </button>
                    </span>
                  </div>
                  {error ? (
                    <div className="rc-import-error" role="alert">
                      <span className="rc-import-error-glyph" aria-hidden="true">{G.triangle}</span>
                      <span>{error}</span>
                    </div>
                  ) : null}
                </div>
              ) : null}
            </li>
          );
        })}
      </ul>
    </section>
  );
}
