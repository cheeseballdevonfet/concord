// ADJ-1 Partner Adjustments - the staged acts. Nothing is one-click: every
// write names what it will do (partner, net, the step it goes to), takes
// its note, and reports what it did. All on the shared ModalShell; the
// server's 400 renders verbatim inside the confirm and the fields reopen.
import { useRef, useState } from 'react';
import type { AdjustmentDetail } from '../../api/types';
import { Field, ModalShell } from '../../components/ModalShell';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { NOTE_MAX, rejectNoteProblem } from './adjustmentsLogic';

function Summary({ d, extraK, extraV }: {
  d: AdjustmentDetail; extraK: string; extraV: string;
}) {
  return (
    <div className="md-summary" role="group" aria-label="The entry">
      <div className="md-kv">
        <div className="md-kv-k">Partner</div>
        <div className="md-kv-v">{d.partner.name}</div>
      </div>
      <div className="md-kv">
        <div className="md-kv-k">Net payable</div>
        <div className="md-kv-v mono">{formatMoney(d.net_payable)}</div>
      </div>
      <div className="md-kv" style={{ gridColumn: '1 / -1' }}>
        <div className="md-kv-k">{extraK}</div>
        <div className="md-kv-v">{extraV}</div>
      </div>
    </div>
  );
}

export function SubmitConfirm({ detail, busy, error, onCancel, onConfirm }: {
  detail: AdjustmentDetail; busy: boolean; error: string | null;
  onCancel: () => void; onConfirm: (note: string) => void;
}) {
  const [note, setNote] = useState('');
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);
  const goesTo = detail.after_submit
    ? detail.after_submit.step_label + ' ' + G.dash + ' '
      + detail.after_submit.role_labels.join(' / ')
    : G.dash;
  return (
    <ModalShell
      title="Submit this adjustment to the chain?"
      intro={<>Submitting is your Operations check {G.dash} your signature on
        the first step. You will not sign anything on this entry after it.</>}
      busy={busy}
      busyLine={'Submitting' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={() => onConfirm(note.trim())}
      confirmLabel="Submit to chain"
      confirmRef={confirmRef}
      disabled={note.trim().length > NOTE_MAX}
    >
      <Summary d={detail} extraK="Goes to" extraV={goesTo} />
      <Field id="adj-c-note" label="Note for the next signer"
        tag={note.trim().length + '/' + NOTE_MAX}>
        <textarea id="adj-c-note" className="md-input" value={note} rows={2}
          maxLength={NOTE_MAX} disabled={busy} placeholder="Optional."
          onChange={(e) => setNote(e.target.value)} />
      </Field>
    </ModalShell>
  );
}

export function ApproveConfirm({ detail, busy, error, onCancel, onConfirm }: {
  detail: AdjustmentDetail; busy: boolean; error: string | null;
  onCancel: () => void; onConfirm: (note: string) => void;
}) {
  const [note, setNote] = useState('');
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);
  const last = detail.current_step === 'RELEASE';
  return (
    <ModalShell
      title={last ? 'Release this adjustment?' : 'Approve this adjustment?'}
      intro={last
        ? <>This is the last step. The entry becomes Released and prints on
          the partner{G.quoteSR}s payout advice as its own line.</>
        : <>Approve moves the entry to the next step. A different person
          signs it there.</>}
      busy={busy}
      busyLine={(last ? 'Releasing' : 'Approving') + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={() => onConfirm(note.trim())}
      confirmLabel={last ? 'Release' : 'Approve'}
      confirmRef={confirmRef}
      disabled={note.trim().length > NOTE_MAX}
    >
      <Summary d={detail} extraK="Signing"
        extraV={(detail.current_step_label ?? '') + ' ' + G.dash + ' you'} />
      <Field id="adj-a-note" label="Note" tag={note.trim().length + '/' + NOTE_MAX}>
        <textarea id="adj-a-note" className="md-input" value={note} rows={2}
          maxLength={NOTE_MAX} disabled={busy} placeholder="Optional."
          onChange={(e) => setNote(e.target.value)} />
      </Field>
    </ModalShell>
  );
}

export function RejectConfirm({ detail, busy, error, onCancel, onConfirm }: {
  detail: AdjustmentDetail; busy: boolean; error: string | null;
  onCancel: () => void; onConfirm: (note: string) => void;
}) {
  const [note, setNote] = useState('');
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);
  const problem = rejectNoteProblem(note);
  return (
    <ModalShell
      title="Reject this adjustment?"
      intro={<>The entry stops here. It can be copied into a new draft, but
        never re-submitted in place.</>}
      busy={busy}
      busyLine={'Rejecting' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={() => { if (!problem) onConfirm(note.trim()); }}
      confirmLabel="Reject"
      confirmRef={confirmRef}
      disabled={problem !== null}
    >
      <Summary d={detail} extraK="Rejecting at"
        extraV={(detail.current_step_label ?? '') + ' ' + G.dash + ' you'} />
      <Field id="adj-r-note" label="Why" tag={'required ' + G.middot + ' ' + note.trim().length + '/' + NOTE_MAX}
        hint={problem ?? 'The note is read by the person who raised it.'}>
        <textarea id="adj-r-note" className="md-input" value={note} rows={3}
          maxLength={NOTE_MAX} disabled={busy}
          onChange={(e) => setNote(e.target.value)} />
      </Field>
    </ModalShell>
  );
}

export function ArchiveConfirm({ detail, busy, error, onCancel, onConfirm }: {
  detail: AdjustmentDetail; busy: boolean; error: string | null;
  onCancel: () => void; onConfirm: () => void;
}) {
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(busy, onCancel, '.md-modal');
  useModalFocus(confirmRef);
  return (
    <ModalShell
      title="Archive this adjustment?"
      intro={<>The entry leaves every view except All. Nothing is deleted
        and the history stays.</>}
      busy={busy}
      busyLine={'Archiving' + G.ellipsis}
      error={error}
      onCancel={onCancel}
      onConfirm={onConfirm}
      confirmLabel="Archive"
      confirmRef={confirmRef}
    >
      <Summary d={detail} extraK="Status" extraV={detail.status_label} />
    </ModalShell>
  );
}

export function DiscardConfirm({ onKeep, onDiscard }: {
  onKeep: () => void; onDiscard: () => void;
}) {
  const confirmRef = useRef<HTMLButtonElement>(null);
  useModalKeys(false, onKeep, '.md-modal.adj-discard');
  useModalFocus(confirmRef);
  return (
    <ModalShell
      title="Discard what you typed?"
      intro={<>Nothing was saved. Closing throws the typed fields away.</>}
      busy={false}
      busyLine=""
      error={null}
      onCancel={onKeep}
      onConfirm={onDiscard}
      confirmLabel="Discard"
      cancelLabel="Keep editing"
      className="adj-discard"
      confirmRef={confirmRef}
    >
      {null}
    </ModalShell>
  );
}
