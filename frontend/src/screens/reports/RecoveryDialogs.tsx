// REC-1 (GAP-S5a screens), section 4 of the signed-off mockup: the two
// Finance acts that close a recovery OUTSIDE a payout. Settle directly (D-35)
// carries a date and a reference; write off carries its reason. Both are the
// shared ModalShell; client-side mirrors give instant feedback and the
// server's 400 renders verbatim above the buttons. Nothing here moves money:
// the amount is what was paid, copied - it is never re-priced.
import { useRef, useState } from 'react';
import type { SettleDirectBody, WriteOffBody } from '../../api/types';
import { Field, ModalShell } from '../../components/ModalShell';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import {
  MAX_NOTE, MAX_REFERENCE, hasErrors, todayIso, validateSettle, validateWriteOff,
} from '../../lib/recoveryLogic';

export interface RecoveryActionTarget {
  id: number;
  policy_no: string;
  partner: string;
  net_payable: string | null;
}

function Sub({ target }: { target: RecoveryActionTarget }) {
  return (
    <>
      <span className="mono">{target.policy_no}</span>
      {' '}{G.middot} {target.partner}
      {' '}{G.middot} open <span className="mono">{formatMoney(target.net_payable)}</span>
    </>
  );
}

export function SettleDirectDialog({ target, busy, error, onCancel, onSubmit }: {
  target: RecoveryActionTarget;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (body: SettleDirectBody) => void;
}) {
  const [settledOn, setSettledOn] = useState('');
  const [reference, setReference] = useState('');
  const [note, setNote] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);

  const form = { settled_on: settledOn, reference, note };
  const errors = touched ? validateSettle(form, todayIso()) : {};

  function submit() {
    setTouched(true);
    if (hasErrors(validateSettle(form, todayIso()))) return;
    onSubmit({
      settled_on: settledOn.trim(),
      reference: reference.trim(),
      note: note.trim() || undefined,
    });
  }

  return (
    <ModalShell
      title="Settle directly"
      sub={<Sub target={target} />}
      busy={busy}
      busyLine={'Recording the settlement' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Settle recovery"
      confirmRef={confirmRef}
    >
      <Field id="rec-settled-on" label="Settled on" tag="required"
        error={errors.settled_on ?? null}>
        <input id="rec-settled-on" className="md-input mono" type="date"
          value={settledOn} max={todayIso()} disabled={busy}
          onChange={(e) => setSettledOn(e.target.value)} />
      </Field>
      <Field id="rec-settle-ref" label="Reference" tag="required"
        hint="The transfer or receipt reference - what a second person could find again."
        error={errors.reference ?? null}>
        <input id="rec-settle-ref" className="md-input mono" type="text"
          value={reference} maxLength={MAX_REFERENCE} disabled={busy}
          placeholder="NEFT/2026/0912"
          onChange={(e) => setReference(e.target.value)} />
      </Field>
      <Field id="rec-settle-note" label="Note" tag={`${note.length}/${MAX_NOTE}`}
        error={errors.note ?? null}>
        <textarea id="rec-settle-note" className="md-input" value={note}
          maxLength={MAX_NOTE} disabled={busy} rows={2}
          onChange={(e) => setNote(e.target.value)} />
      </Field>
      <p className="md-intro">
        The amount is what was paid, copied {G.dash} it is never re-priced here.
      </p>
    </ModalShell>
  );
}

export function WriteOffDialog({ target, busy, error, onCancel, onSubmit }: {
  target: RecoveryActionTarget;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (body: WriteOffBody) => void;
}) {
  const [note, setNote] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);

  const errors = touched ? validateWriteOff(note) : {};

  function submit() {
    setTouched(true);
    if (hasErrors(validateWriteOff(note))) return;
    onSubmit({ note: note.trim() });
  }

  return (
    <ModalShell
      title="Write off"
      sub={<Sub target={target} />}
      busy={busy}
      busyLine={'Recording the write-off' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel="Write off recovery"
      confirmRef={confirmRef}
    >
      <Field id="rec-writeoff-note" label="Note" tag="required"
        hint="Why it is not being recovered, and who decided."
        error={errors.note ?? null}>
        <textarea id="rec-writeoff-note" className="md-input" value={note}
          maxLength={MAX_NOTE} disabled={busy} rows={3}
          onChange={(e) => setNote(e.target.value)} />
      </Field>
      <p className="md-intro">
        Written off, never quietly dropped {G.dash} the row stays, with who and why.
      </p>
    </ModalShell>
  );
}
