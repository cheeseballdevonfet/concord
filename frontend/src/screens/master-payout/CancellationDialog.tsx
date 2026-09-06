// REC-1 (GAP-S5a screens), section 2 of the signed-off mockup: the ONE human
// act the recovery data needs - recording that a policy was cancelled, with
// its source. What it will do is stated before it is done (the consequence
// line, aria-live): hold an unpaid record, or open a recovery of the PAID
// figures for the month after. Client-side mirrors give instant feedback;
// the server (core/recoveries.py) is the enforcement point and its 400
// renders verbatim above the buttons. The amount is never derived from a
// rate; the insurer's figure is stated from the statement, never computed.
import { useEffect, useRef, useState } from 'react';
import type { CancellationBody, PayoutDetail } from '../../api/types';
import { api } from '../../api/client';
import { Field, ModalShell } from '../../components/ModalShell';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import {
  MAX_NOTE, MAX_REFERENCE, batchLabel, consequenceLine, hasErrors,
  normalizeAmount, todayIso, validateCancellation,
} from '../../lib/recoveryLogic';

interface SourceOption { value: string; label: string; }

function recordLine(d: PayoutDetail): string {
  if (d.payout_batch && d.payout_batch.paid) {
    return `${d.status_label} ${G.middot} in ${batchLabel(d.payout_batch.month, d.payout_batch.run_no)}`;
  }
  if (d.net_payable !== null) {
    return `${d.status_label} ${G.middot} ${formatMoney(d.net_payable)} net`;
  }
  return d.status_label;
}

export function CancellationDialog({ detail, cycle, busy, error, onCancel, onSubmit }: {
  detail: PayoutDetail;
  /** YYYY-MM - only used to fetch the source vocabulary the server ships. */
  cycle: string;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (body: CancellationBody) => void;
}) {
  const [cancelledOn, setCancelledOn] = useState('');
  const [source, setSource] = useState('');
  const [reference, setReference] = useState('');
  const [note, setNote] = useState('');
  const [amount, setAmount] = useState('');
  const [touched, setTouched] = useState(false);
  // The source list is the SERVER's (CancellationSource) - the dialog
  // renders from it, never from a list of its own.
  const [sources, setSources] = useState<SourceOption[] | null>(null);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);

  useEffect(() => {
    let alive = true;
    api.getRecoveries(cycle)
      .then((idx) => { if (alive) setSources(idx.sources); })
      .catch(() => { if (alive) setSources([]); });
    return () => { alive = false; };
  }, [cycle]);

  const form = { cancelled_on: cancelledOn, source, reference, note,
    insurer_recovered_amount: amount };
  const sourceValues = (sources ?? []).map((s) => s.value);
  const errors = touched ? validateCancellation(form, todayIso(), sourceValues) : {};
  const consequence = consequenceLine(detail, cancelledOn);

  function submit() {
    setTouched(true);
    if (hasErrors(validateCancellation(form, todayIso(), sourceValues))) return;
    const body: CancellationBody = {
      policy_id: detail.policy_id,
      cancelled_on: cancelledOn.trim(),
      source,
    };
    if (reference.trim()) body.reference = reference.trim();
    if (note.trim()) body.note = note.trim();
    if (amount.trim()) body.insurer_recovered_amount = normalizeAmount(amount);
    onSubmit(body);
  }

  return (
    <ModalShell
      title="Record cancellation"
      intro={<>The cancellation is a fact you are stating, with where it came
        from. The amount is never derived from a rate.</>}
      busy={busy}
      busyLine={'Recording the cancellation' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Record cancellation"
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
        <div className="md-kv">
          <div className="md-kv-k">Product</div>
          <div className="md-kv-v">{detail.product_label}</div>
        </div>
        <div className="md-kv" style={{ gridColumn: '1 / -1' }}>
          <div className="md-kv-k">Record</div>
          <div className="md-kv-v">{recordLine(detail)}</div>
        </div>
      </div>

      <div className="md-grid">
        <Field id="canc-on" label="Cancelled on" tag="required"
          error={errors.cancelled_on ?? null}>
          <input id="canc-on" className="md-input mono" type="date"
            value={cancelledOn} max={todayIso()} disabled={busy}
            onChange={(e) => setCancelledOn(e.target.value)} />
        </Field>
        <Field id="canc-source" label="Source" tag="required"
          error={errors.source ?? null}>
          <select id="canc-source" className="md-input" value={source}
            disabled={busy || sources === null}
            onChange={(e) => setSource(e.target.value)}>
            <option value="">
              {sources === null ? 'Loading sources' + G.ellipsis : 'Select a source'}
            </option>
            {(sources ?? []).map((s) => (
              <option key={s.value} value={s.value}>{s.label}</option>
            ))}
          </select>
        </Field>
      </div>

      <Field id="canc-ref" label="Reference" tag={`${reference.length}/${MAX_REFERENCE}`}
        hint={<>A statement line, an endorsement number, a mail subject {G.dash} whatever
          a second person could find again.</>}
        error={errors.reference ?? errors.trace ?? null}>
        <input id="canc-ref" className="md-input mono" type="text" value={reference}
          maxLength={MAX_REFERENCE} disabled={busy} placeholder="CANC/778"
          onChange={(e) => setReference(e.target.value)} />
      </Field>
      <Field id="canc-note" label="Note" tag={`${note.length}/${MAX_NOTE}`}
        hint={<>Reference or note {G.dash} one of the two is required.</>}
        error={errors.note ?? (errors.trace && !errors.reference ? errors.trace : null)}>
        <textarea id="canc-note" className="md-input" value={note}
          maxLength={MAX_NOTE} disabled={busy} rows={2}
          onChange={(e) => setNote(e.target.value)} />
      </Field>
      <Field id="canc-amount" label="Insurer took back"
        hint={<>From the statement, if it shows. Leave blank if not stated {G.dash} it
          is never derived.</>}
        error={errors.insurer_recovered_amount ?? null}>
        <div className="md-money">
          <span className="md-money-pre" aria-hidden="true">{G.rupee}</span>
          <input id="canc-amount" className="md-input md-num" type="text"
            inputMode="decimal" value={amount} disabled={busy}
            placeholder="Leave blank if the statement does not state it"
            onChange={(e) => setAmount(e.target.value)} />
        </div>
      </Field>

      {/* The consequence line: heard before the act is taken. */}
      <div className={'md-consequence' + (consequence.paid ? ' paid' : '')}
        aria-live="polite">
        <span aria-hidden="true">{consequence.paid ? G.bullet : G.doubleBar}</span>
        <div>
          <strong>{consequence.title}</strong>
          {consequence.body}
        </div>
      </div>
    </ModalShell>
  );
}
