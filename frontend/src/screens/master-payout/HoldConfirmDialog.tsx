// HOLD-CONFIRM-1: Finance states the fact behind a hold - "nothing is due
// on this policy" or "we pay on this OD amount" - with a reason. Every word
// of the option (title, figures, consequence, warning) is the SERVER's
// (core/hold_confirm.py); this dialog renders it and collects the reason.
// What confirming does is said before it is done; the server re-checks the
// record on the act and its refusal renders verbatim above the buttons.
import { useRef, useState } from 'react';
import type { HoldConfirmOption, PayoutDetail } from '../../api/types';
import { Field, ModalShell } from '../../components/ModalShell';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { cleanReason, reasonError } from './holdConfirmLogic';

export function HoldConfirmDialog({ detail, option, minReason, maxReason, busy,
  error, onCancel, onSubmit }: {
  detail: PayoutDetail;
  option: HoldConfirmOption;
  minReason: number;
  maxReason: number;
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

  const problem = touched ? reasonError(reason, minReason, maxReason) : null;

  function submit() {
    setTouched(true);
    if (reasonError(reason, minReason, maxReason)) return;
    onSubmit(cleanReason(reason));
  }

  return (
    <ModalShell
      title={option.title}
      intro={<>You are stating a fact about this policy. It is kept on the
        policy with your name and the reason.</>}
      busy={busy}
      busyLine={'Recording' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel={option.button}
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
        <div className="md-kv">
          <div className="md-kv-k">Insurer</div>
          <div className="md-kv-v">{detail.insurer}</div>
        </div>
        {option.facts.map((f) => (
          <div className="md-kv" key={f.label}>
            <div className="md-kv-k">{f.label}</div>
            <div className="md-kv-v mono">{formatMoney(f.amount)}</div>
          </div>
        ))}
      </div>

      <Field id="hc-reason" label="Reason" tag={`${cleanReason(reason).length}/${maxReason}`}
        hint={<>Who decided it and where it is written {G.dash} a second person
          should be able to find it again.</>}
        error={problem}>
        <textarea id="hc-reason" className="md-input" value={reason} rows={2}
          maxLength={maxReason + 50} disabled={busy}
          onChange={(e) => setReason(e.target.value)} />
      </Field>

      {/* The consequence, then the caution: heard before the act is taken. */}
      <div className="md-consequence" aria-live="polite">
        <span aria-hidden="true">{G.doubleBar}</span>
        <div>
          <strong>{option.consequence}</strong>
          {' '}{option.warning}
        </div>
      </div>
    </ModalShell>
  );
}
