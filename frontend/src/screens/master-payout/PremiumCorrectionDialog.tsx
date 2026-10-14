// PREM-FIX-SCREEN: Finance corrects the net premium or the OD amount of the
// policy behind this record - the same audited act as the command
// scripts/correct_policy_premium.py. The server decides whether it may be
// done (blocked_reason) and re-checks on the act; its refusal renders
// verbatim above the buttons. The record goes on hold and the next
// calculation run prices it on the corrected base.
import { useRef, useState } from 'react';
import type { PayoutDetail, PremiumCorrectionOutlook } from '../../api/types';
import { Field, ModalShell } from '../../components/ModalShell';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { cleanReason, reasonError } from './holdConfirmLogic';
import { amountError, changedFigures } from './premiumCorrectionLogic';

const MIN_REASON = 10;
const MAX_REASON = 300;

export function PremiumCorrectionDialog({ detail, outlook, busy, error,
  onCancel, onSubmit }: {
  detail: PayoutDetail;
  outlook: PremiumCorrectionOutlook;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (body: { net_premium?: string; od_amount?: string;
    reason: string }) => void;
}) {
  const showOd = outlook.od_amount !== null || detail.product === 'MOTOR';
  const [net, setNet] = useState(outlook.net_premium ?? '');
  const [od, setOd] = useState(outlook.od_amount ?? '');
  const [reason, setReason] = useState('');
  const [touched, setTouched] = useState(false);
  const [noChange, setNoChange] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);

  const netProblem = touched ? amountError(net) : null;
  const odProblem = touched && showOd && od.trim() !== '' ? amountError(od) : null;
  const reasonProblem = touched ? reasonError(reason, MIN_REASON, MAX_REASON) : null;

  function submit() {
    setTouched(true);
    if (amountError(net) || reasonError(reason, MIN_REASON, MAX_REASON)) return;
    if (showOd && od.trim() !== '' && amountError(od)) return;
    const changes = changedFigures(outlook, net, showOd ? od : '');
    if (Object.keys(changes).length === 0) {
      setNoChange(true);
      return;
    }
    setNoChange(false);
    onSubmit({ ...changes, reason: cleanReason(reason) });
  }

  return (
    <ModalShell
      title="Correct the premium"
      intro={<>For a figure loaded wrongly from the file. The change is kept on
        the policy and in the audit log with your name and the reason.</>}
      busy={busy}
      busyLine={'Correcting' + G.ellipsis}
      error={error ?? (noChange ? 'Nothing changed - enter the corrected '
        + 'figure.' : null)}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Correct"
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
          <div className="md-kv-k">Net premium now</div>
          <div className="md-kv-v mono">{formatMoney(outlook.net_premium)}</div>
        </div>
        {showOd ? (
          <div className="md-kv">
            <div className="md-kv-k">OD amount now</div>
            <div className="md-kv-v mono">{formatMoney(outlook.od_amount)}</div>
          </div>
        ) : null}
      </div>

      <Field id="pc-net" label="Net premium" error={netProblem}
        hint={<>The amount the rate is applied to.</>}>
        <input id="pc-net" className="md-input mono" inputMode="decimal"
          value={net} disabled={busy} onChange={(e) => setNet(e.target.value)} />
      </Field>
      {showOd ? (
        <Field id="pc-od" label="OD amount" error={odProblem}
          hint={<>Own damage, without GST. Leave as it is if it is right.</>}>
          <input id="pc-od" className="md-input mono" inputMode="decimal"
            value={od} disabled={busy} onChange={(e) => setOd(e.target.value)} />
        </Field>
      ) : null}
      <Field id="pc-reason" label="Reason"
        tag={`${cleanReason(reason).length}/${MAX_REASON}`}
        hint={<>What the file had, what is right, and who said so.</>}
        error={reasonProblem}>
        <textarea id="pc-reason" className="md-input" value={reason} rows={2}
          maxLength={MAX_REASON + 50} disabled={busy}
          onChange={(e) => setReason(e.target.value)} />
      </Field>

      <div className="md-consequence" aria-live="polite">
        <span aria-hidden="true">{G.doubleBar}</span>
        <div>
          <strong>The record goes on hold now; the next calculation run prices
            it on the corrected figure.</strong>
          {' '}Correct only a figure that was loaded wrongly. A record that is
          approved, in approvals or in a payout cannot be corrected here.
        </div>
      </div>
    </ModalShell>
  );
}
