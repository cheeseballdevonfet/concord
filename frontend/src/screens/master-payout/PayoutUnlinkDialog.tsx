// PAYOUT-UNLINK-SCREEN: Finance takes this record out of the generated
// payout it is in - the audited act invoices.unlink_member. The server
// decides whether it may be done (payout_unlink.blocked_reason) and
// re-checks on the act; its refusal renders verbatim above the buttons.
// The payout then has to be generated again before it can be staged.
import { useRef, useState } from 'react';
import type { PayoutDetail, PayoutUnlinkOutlook } from '../../api/types';
import { Field, ModalShell } from '../../components/ModalShell';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { cleanReason, reasonError } from './holdConfirmLogic';

const MIN_REASON = 10;
const MAX_REASON = 300;

export function PayoutUnlinkDialog({ detail, outlook, busy, error, onCancel,
  onSubmit }: {
  detail: PayoutDetail;
  outlook: PayoutUnlinkOutlook;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (reason: string) => void;
}) {
  const [reason, setReason] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);

  const reasonProblem = touched ? reasonError(reason, MIN_REASON, MAX_REASON) : null;

  function submit() {
    setTouched(true);
    if (reasonError(reason, MIN_REASON, MAX_REASON)) return;
    onSubmit(cleanReason(reason));
  }

  return (
    <ModalShell
      title="Take out of payout"
      intro={<>For a record whose figure is wrong and is already in a
        generated payout. It is kept in the audit log with your name and the
        reason.</>}
      busy={busy}
      busyLine={'Taking out' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Take out"
      confirmRef={confirmRef}
    >
      <div className="md-summary" role="group" aria-label="The record">
        <div className="md-summary-title">The record</div>
        <div className="md-kv">
          <div className="md-kv-k">Policy no.</div>
          <div className="md-kv-v mono">{detail.policy_no}</div>
        </div>
        <div className="md-kv">
          <div className="md-kv-k">Partner</div>
          <div className="md-kv-v">{detail.partner}</div>
        </div>
        <div className="md-kv">
          <div className="md-kv-k">Net payable</div>
          <div className="md-kv-v mono">{formatMoney(detail.net_payable)}</div>
        </div>
        <div className="md-kv">
          <div className="md-kv-k">Payout</div>
          <div className="md-kv-v">
            {`#${outlook.batch_id ?? ''} ${G.middot} ${outlook.batch_status ?? ''}`}
          </div>
        </div>
      </div>

      <Field id="pu-reason" label="Reason"
        tag={`${cleanReason(reason).length}/${MAX_REASON}`}
        hint={<>What is wrong with this record and what happens next.</>}
        error={reasonProblem}>
        <textarea id="pu-reason" className="md-input" value={reason} rows={2}
          maxLength={MAX_REASON + 50} disabled={busy}
          onChange={(e) => setReason(e.target.value)} />
      </Field>

      <div className="md-consequence" aria-live="polite">
        <span aria-hidden="true">{G.doubleBar}</span>
        <div>
          <strong>The payout must be generated again before it can be
            staged.</strong>
          {' '}Correct the record first; the next generate takes it back
          with its new figure.
        </div>
      </div>
    </ModalShell>
  );
}
