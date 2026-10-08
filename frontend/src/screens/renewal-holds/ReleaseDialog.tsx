// REL-1: the one place a release happens, and only with a note. The facts
// shown are the drawer's (the server's); confirming sends the note and the
// token of what was read, and the server tests the 30% again before it
// writes. Its refusal renders verbatim, and nothing is released.
import { useRef, useState } from 'react';
import type { RenewalHoldDetail } from '../../api/types';
import { Field, ModalShell } from '../../components/ModalShell';
import { useModalFocus, useModalKeys } from '../closure/useModal';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { NOTE_MAX, cleanNote, noteError } from './renewalHoldsLogic';

export function ReleaseDialog({ detail, busy, error, onCancel, onSubmit }: {
  detail: RenewalHoldDetail;
  busy: boolean;
  error: string | null;
  onCancel: () => void;
  onSubmit: (note: string) => void;
}) {
  const [note, setNote] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  const noteRef = useRef<HTMLTextAreaElement>(null);
  useModalKeys(busy, onCancel, '.md-modal.rel-confirm');
  useModalFocus(confirmRef);

  const problem = touched ? noteError(note) : null;
  const releasing = detail.tests.find((t) => t.releases) ?? null;
  const net = detail.pays?.net ?? null;
  const earlier = detail.held.groups.filter((g) => g.earlier);

  function submit() {
    setTouched(true);
    if (noteError(note)) {
      noteRef.current?.focus();
      return;
    }
    onSubmit(cleanNote(note));
  }

  return (
    <ModalShell
      title={'Release the held half for ' + detail.partner}
      busy={busy}
      busyLine={'Releasing ' + G.dash + ' the server is re-testing the 30% and re-reading the held records.'}
      error={error}
      onCancel={onCancel}
      onConfirm={submit}
      confirmLabel={busy ? 'Releasing' + G.ellipsis : 'Release ' + formatMoney(net)}
      confirmRef={confirmRef}
      className="rel-confirm"
      wide
    >
      <div className="md-summary" role="group" aria-label="What is released">
        <div className="md-kv">
          <div className="md-kv-k">Amount</div>
          <div className="md-kv-v mono">
            {formatMoney(net)}
            <div className="rh-kv-sub">net {G.middot} held gross {formatMoney(detail.held.total)}</div>
          </div>
        </div>
        <div className="md-kv">
          <div className="md-kv-k">Period that met the test</div>
          <div className="md-kv-v">
            {releasing ? releasing.name + ', ' + releasing.range : G.dash}
            {releasing && releasing.share !== null ? (
              <div className="rh-kv-sub">
                fresh {releasing.share}% {G.middot} needed {releasing.needed}%
              </div>
            ) : null}
          </div>
        </div>
        <div className="md-kv">
          <div className="md-kv-k">Held records</div>
          <div className="md-kv-v mono">
            {detail.held.count}
            {earlier.length > 0 ? (
              <div className="rh-kv-sub">
                {detail.held.groups.map((g) => g.count + ' from ' + g.label).join(' ' + G.middot + ' ')}
              </div>
            ) : null}
          </div>
        </div>
      </div>

      <Field id="rel-note" label="Note *" tag={`${cleanNote(note).length}/${NOTE_MAX}`}
        hint="Why now, or who approved it. Kept on the audit record."
        error={problem}>
        <textarea id="rel-note" ref={noteRef} className="md-input" value={note}
          rows={3} maxLength={NOTE_MAX + 50} disabled={busy}
          aria-invalid={problem ? true : undefined}
          onChange={(e) => setNote(e.target.value)} />
      </Field>

      <div className="md-consequence" aria-live="polite">
        <span aria-hidden="true">{G.doubleBar}</span>
        <div>
          <strong>This cannot be undone on the screen.</strong>
          {' '}It releases this partner only, and becomes a line on its next
          payout. The server re-tests the 30% first.
        </div>
      </div>
    </ModalShell>
  );
}
