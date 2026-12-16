// REL-DRAWER-1: release a reconciliation hold from the record drawer - the
// same audited act as the Reconcile hold queue (recon.release_hold, Finance /
// Admin; the server re-checks). It moves no figure: the record keeps its
// payout and becomes ready to send for approval.
import { useRef, useState } from 'react';
import type { PayoutDetail } from '../../api/types';
import { Field, ModalShell } from '../../components/ModalShell';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';

const MAX_NOTE = 500;

export function ReleaseHoldDialog({ detail, busy, error, onCancel, onSubmit }: {
  detail: PayoutDetail;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (note: string) => void;
}) {
  const [note, setNote] = useState('');
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);
  const r = detail.reconciliation;

  return (
    <ModalShell
      title="Release this hold"
      intro={<>The record keeps its figures. Releasing clears the
        reconciliation flag so it can be sent for approval. Your name and
        note go on the audit trail.</>}
      busy={busy}
      busyLine={'Releasing' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={() => onSubmit(note.trim().slice(0, MAX_NOTE))}
      confirmLabel="Release hold"
      confirmRef={confirmRef}
      wide
    >
      <div className="md-summary" role="group" aria-label="The policy">
        <div className="md-summary-title">The policy</div>
        <div className="md-kv">
          <div className="md-kv-k">Policy no.</div>
          <div className="md-kv-v mono">{detail.policy_no}</div>
        </div>
        <div className="md-kv">
          <div className="md-kv-k">Partner</div>
          <div className="md-kv-v">{detail.partner}</div>
        </div>
        {r ? (
          <>
            <div className="md-kv">
              <div className="md-kv-k">We pay the partner</div>
              <div className="md-kv-v mono">{formatMoney(r.outgoing_commission)}</div>
            </div>
            <div className="md-kv">
              <div className="md-kv-k">Insurer pays us</div>
              <div className="md-kv-v mono">{formatMoney(r.incoming_commission)}</div>
            </div>
          </>
        ) : null}
      </div>

      <Field id="rh-note" label="Note" tag={`${note.trim().length}/${MAX_NOTE}`}
        hint={<>Optional. Why it is fine to pay {G.dash} e.g. who agreed the
          margin.</>}>
        <textarea id="rh-note" className="md-input" value={note} rows={2}
          maxLength={MAX_NOTE} disabled={busy}
          onChange={(e) => setNote(e.target.value)} />
      </Field>

      {r ? (
        <div className="md-consequence" aria-live="polite">
          <span aria-hidden="true">{G.doubleBar}</span>
          <div>
            <strong>Held because: {r.hold_reason}</strong>
          </div>
        </div>
      ) : null}
    </ModalShell>
  );
}
