import { useEffect, useRef, useState } from 'react';
import type { ReactNode } from 'react';
import type { GridLoadDetail } from '../../api/types';
import { G } from '../../lib/glyphs';
import { monthLabel } from '../../lib/format';
import type { ServerRefusal } from './gridLoadsLogic';
import {
  TEXT_MAX, abandonText, activateFacts, draftFacts, loadSubject, normalizeReason, plural,
  validateReason,
} from './gridLoadsLogic';

// The three confirm dialogs - the ledger RecordModals / closure ResolveModals
// shell (real modal: focus in, capture-phase focus trap, Escape closes,
// focus restored by the screen, lock-in-flight, the server's refusal
// VERBATIM inside the open dialog). Each says exactly what the act writes:
// DRAFT names the blocks, the month tables it creates and the keys it skips;
// ACTIVATE lists product x slab and asks the MOTOR second key only when a
// motor DRAFT is in the batch; ABANDON requires the reason it records.

export type ActKind = 'draft' | 'activate' | 'abandon';
export interface ActInput { includeMotor: boolean; reason: string; }

/** Focus-trap + Escape, CAPTURE phase (the RecordModals recipe): Escape
 *  closes the dialog only, and a close is refused mid-flight. */
function useModalKeys(busy: boolean, onCancel: () => void) {
  useEffect(() => {
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        e.stopPropagation();
        if (!busy) onCancel();
        return;
      }
      if (e.key !== 'Tab') return;
      const modal = document.querySelector<HTMLElement>('.gl-modal');
      if (!modal) return;
      const focusables = modal.querySelectorAll<HTMLElement>(
        'button:not([disabled]):not([tabindex="-1"]), [href], '
        + 'input:not([disabled]), select:not([disabled]), '
        + 'textarea:not([disabled]), [tabindex]:not([tabindex="-1"])');
      // Mid-flight every control is disabled, so there is nothing to Tab
      // between: hold focus on the dialog itself rather than letting Tab
      // walk out into the page behind it.
      if (focusables.length === 0) {
        e.preventDefault();
        modal.focus();
        return;
      }
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault(); last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault(); first.focus();
      }
    }
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
  }, [busy, onCancel]);
}

interface Copy {
  kicker: string;
  title: string;
  confirm: string;
  busyLabel: string;
  errorSub: string;
  danger: boolean;
}

function copyFor(kind: ActKind, detail: GridLoadDetail): Copy {
  const file = loadSubject(detail);
  const month = monthLabel(detail.effective_month);
  switch (kind) {
    case 'draft':
      return { kicker: `CONFIRM ${G.middot} LOAD AS DRAFT`,
        title: `Load ${file} as DRAFT versions for ${month}?`,
        confirm: 'Load as DRAFT', busyLabel: 'Loading...',
        errorSub: 'Nothing was loaded. The dialog stays open.', danger: false };
    case 'activate':
      return { kicker: `CONFIRM ${G.middot} ACTIVATE`,
        title: `Activate ${file} for ${month}?`,
        confirm: 'Activate', busyLabel: 'Activating...',
        errorSub: 'Nothing activated. The dialog stays open with your choices.', danger: false };
    case 'abandon':
      return { kicker: `CLOSE ${G.middot} ABANDON`,
        title: `Abandon ${file}?`,
        confirm: 'Abandon', busyLabel: 'Abandoning...',
        errorSub: 'The batch is still open. The dialog stays open.', danger: true };
  }
}

export function ActDialog({ kind, detail, busy, error, onCancel, onConfirm }: {
  kind: ActKind;
  detail: GridLoadDetail;
  busy: boolean;
  error: ServerRefusal | null;
  onCancel: () => void;
  onConfirm: (input: ActInput) => void;
}) {
  const [includeMotor, setIncludeMotor] = useState(false);
  const [reason, setReason] = useState('');
  const [touched, setTouched] = useState(false);
  const confirmRef = useRef<HTMLButtonElement>(null);
  const reasonRef = useRef<HTMLTextAreaElement>(null);
  const motorRef = useRef<HTMLInputElement>(null);
  const modalRef = useRef<HTMLDivElement>(null);
  const downOnBackdrop = useRef(false);
  const copy = copyFor(kind, detail);
  const month = monthLabel(detail.effective_month);
  const reasonError = touched ? validateReason(reason) : null;

  // Focus INTO the dialog on open: the field the act needs first (the
  // reason, the motor key), else the confirm button. The screen restores
  // focus to the opener when the dialog closes.
  useEffect(() => {
    (reasonRef.current ?? motorRef.current ?? confirmRef.current)?.focus();
  }, []);
  // In flight the browser blurs the disabled confirm button to <body>;
  // park focus on the dialog and take it back to the confirm button when
  // the server answers, so a keyboard user never lands behind the modal.
  useEffect(() => {
    if (busy) modalRef.current?.focus();
    else if (document.activeElement === document.body) confirmRef.current?.focus();
  }, [busy]);
  useModalKeys(busy, onCancel);

  function confirm() {
    if (busy) return;
    if (kind === 'abandon') {
      setTouched(true);
      if (validateReason(reason)) { reasonRef.current?.focus(); return; }
    }
    // The service refuses any control character, and this is a textarea:
    // a typed newline would come back as a refusal, so runs of whitespace
    // are collapsed - every word the person wrote is kept.
    onConfirm({ includeMotor, reason: normalizeReason(reason) });
  }

  let body: ReactNode;
  if (kind === 'draft') {
    const f = draftFacts(detail);
    body = (
      <>
        {f.loadable === 0 ? (
          <p className="gl-modal-p">
            No block is free to load: every parsed block already holds a version
            for {month}. The server refuses this load; archive those versions first
            (an act outside this screen).
          </p>
        ) : (
          <p className="gl-modal-p">
            This writes DRAFT versions for {plural(f.loadable, 'block')}; no rate
            prices until activation.
          </p>
        )}
        {f.creates.length > 0 ? (
          <p className="gl-modal-p">
            It also creates this month&apos;s {f.creates.join(', ')}, which policies
            dated in {month} read from now on.
          </p>
        ) : null}
        {f.skipped > 0 ? (
          <p className="gl-modal-p">
            {plural(f.skipped, 'block')} already {f.skipped === 1 ? 'holds' : 'hold'} a
            version and will be skipped.
          </p>
        ) : null}
      </>
    );
  } else if (kind === 'activate') {
    const a = activateFacts(detail);
    const listed = a.reconcile ? detail.versions : a.drafts;
    body = (
      <>
        {a.reconcile ? (
          <p className="gl-modal-p">
            Every version of this batch is already ACTIVE {G.dash} it was activated
            outside this screen. Confirming records the batch as ACTIVATED; the
            grid does not change.
          </p>
        ) : (
          <p className="gl-modal-p">
            {plural(a.drafts.length, 'DRAFT version')} become{a.drafts.length === 1 ? 's' : ''}{' '}
            ACTIVE. This is the act that changes what the engine prices from.
          </p>
        )}
        <div className="gl-modal-list">
          <div className="gl-modal-list-head">
            WHAT ACTIVATES {G.middot} PRODUCT {G.times} SLAB
          </div>
          {listed.map((v) => (
            <div key={v.id} className="gl-modal-list-row">
              <span>
                <strong>{v.product_label}</strong>{' '}
                <span className="faint">{G.times} {v.slab_code}</span>
              </span>
              <span className="gl-mono">#{v.id} {G.middot} {plural(v.cell_count, 'cell')}</span>
            </div>
          ))}
        </div>
        {!a.reconcile ? (
          <div className="gl-modal-warn">
            <span className="gl-modal-warn-glyph" aria-hidden="true">{G.doubleBar}</span>
            <span>From {month} the engine prices these products on this book.</span>
          </div>
        ) : null}
        {a.motor.length > 0 ? (
          <label className="gl-modal-check">
            <input ref={motorRef} id="include-motor" type="checkbox" checked={includeMotor}
              disabled={busy} onChange={(e) => setIncludeMotor(e.target.checked)} />
            <span>
              <strong>Include MOTOR</strong> {G.dash} a second explicit key; nothing in
              this batch activates until it is ticked.
              <span className="gl-modal-check-sub gl-mono">
                motor {G.times} {a.motor.map((v) => v.slab_code).join(', ')} {G.middot}{' '}
                version{a.motor.length === 1 ? '' : 's'} {a.motor.map((v) => '#' + v.id).join(', ')}
              </span>
            </span>
          </label>
        ) : null}
      </>
    );
  } else {
    body = (
      <>
        <p className="gl-modal-p">{abandonText(detail)}</p>
        <div className="gl-field">
          <label className="gl-label" htmlFor="abandon-reason">
            Reason <span className="gl-label-hint">{G.middot} required {G.middot} recorded on the batch</span>
          </label>
          <textarea
            ref={reasonRef}
            id="abandon-reason"
            className="gl-input gl-textarea"
            rows={2}
            maxLength={TEXT_MAX}
            value={reason}
            disabled={busy}
            aria-invalid={reasonError ? true : undefined}
            aria-describedby={reasonError ? 'abandon-reason-err' : undefined}
            placeholder="Why this batch is closed"
            onChange={(e) => setReason(e.target.value)}
          />
          {reasonError ? (
            <div id="abandon-reason-err" className="gl-field-error" role="alert">
              <span aria-hidden="true">{G.triangle}</span> {reasonError}
            </div>
          ) : null}
        </div>
      </>
    );
  }

  return (
    <div
      className="gl-modal-backdrop"
      role="presentation"
      // Only a press that BEGAN on the backdrop closes it: a drag that
      // starts inside (selecting the reason text) and releases outside
      // must not discard what was typed.
      onMouseDown={(e) => { downOnBackdrop.current = e.target === e.currentTarget; }}
      onClick={(e) => {
        if (!busy && downOnBackdrop.current && e.target === e.currentTarget) onCancel();
        downOnBackdrop.current = false;
      }}
    >
      <div
        ref={modalRef}
        className="gl-modal mp-scroll"
        role="dialog"
        aria-modal="true"
        aria-labelledby="act-title"
        aria-describedby="act-body"
        aria-busy={busy || undefined}
        tabIndex={-1}
      >
        <div className="gl-modal-top">
          <span className="gl-modal-kicker">{copy.kicker}</span>
          <span className="gl-modal-esc" aria-hidden="true">Esc closes</span>
        </div>
        <h2 id="act-title" className="gl-modal-title">{copy.title}</h2>
        <div className="gl-modal-body" id="act-body">
          {body}
          {error ? (
            <div className="gl-server-error" role="alert">
              {error.code ? <span className="gl-err-code">{error.code}</span> : null}
              <div>
                {error.message}
                <div className="gl-err-sub">{copy.errorSub}</div>
              </div>
            </div>
          ) : null}
          <div className="gl-modal-actions">
            <button type="button" className="btn btn-secondary gl-btn-sm"
              onClick={onCancel} disabled={busy}>
              Cancel
            </button>
            <button
              ref={confirmRef}
              type="button"
              className={'btn gl-btn-sm ' + (copy.danger ? 'btn-secondary gl-btn-danger' : 'btn-primary')}
              onClick={confirm}
              disabled={busy}
            >
              {busy ? copy.busyLabel : copy.confirm}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
