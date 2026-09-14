// The shared record-dialog shell (REC-1, s107 follow-on 40). PROMOTED from
// the identical ledger (RecordModals) and closure (ResolveModals) recipes so
// a third and fourth dialog family did not copy the markup a third time:
// title + sub, an in-flight progress line, the server's own words as the
// error, Cancel + confirm. Behaviour comes from the shared useModal hooks
// (focus in / restore to the opener, capture-phase trap, Escape, a close
// refused mid-flight - WCAG 2.4.3). Every control inside is disabled while
// busy, so no aria-hidden wrapper is needed (WCAG 4.1.2).
//
// The existing ledger / closure dialogs are NOT rewritten onto this shell in
// the same commit (a look-preserving refactor is its own act); the two
// families stay byte-identical in look, which is why this one copies their
// tokens exactly (see modal-shell.css).
import type { ReactNode, RefObject } from 'react';
import { G } from '../lib/glyphs';
import './modal-shell.css';

export function ModalShell({ title, sub, intro, busy, busyLine, error, onCancel,
  onConfirm, confirmLabel, confirmRef, disabled = false, wide = false,
  cancelLabel = 'Cancel', className = '', children }: {
  title: string;
  sub?: ReactNode;
  /** One sentence under the title, in the dialog's own voice (optional). */
  intro?: ReactNode;
  busy: boolean;
  busyLine: string;
  error: string | null;
  onCancel: () => void;
  onConfirm: () => void;
  confirmLabel: string;
  confirmRef: RefObject<HTMLButtonElement>;
  disabled?: boolean;
  wide?: boolean;
  /** The secondary button's label (default 'Cancel'); a discard confirm
   *  says 'Keep editing' (ADJ-1). */
  cancelLabel?: string;
  /** An extra class on the dialog, so a screen's capture-phase key trap can
   *  scope to ONE dialog when two are stacked (ADJ-1's discard confirm). */
  className?: string;
  children: ReactNode;
}) {
  return (
    <div className="md-backdrop" role="presentation" onClick={busy ? undefined : onCancel}>
      <div
        className={'md-modal mp-scroll' + (wide ? ' md-wide' : '') + (className ? ' ' + className : '')}
        role="dialog"
        aria-modal="true"
        aria-label={title}
        aria-busy={busy}
        tabIndex={-1}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="md-title">{title}</div>
        {sub ? <div className="md-sub">{sub}</div> : null}
        {intro ? <p className="md-intro">{intro}</p> : null}

        {busy ? (
          <div className="md-progress">
            <span className="md-spinner" aria-hidden="true" />
            <span>{busyLine}</span>
          </div>
        ) : null}

        {children}

        {/* The server's own words, verbatim - never a generic failure line. */}
        {error ? (
          <div className="md-error" role="alert">
            <span aria-hidden="true">{G.triangle}</span>
            <span>{error}</span>
          </div>
        ) : null}

        <div className="md-actions">
          <button
            type="button"
            className="btn btn-secondary md-btn-sm"
            onClick={onCancel}
            disabled={busy}
          >
            {cancelLabel}
          </button>
          <button
            ref={confirmRef}
            type="button"
            className="btn btn-primary md-btn-sm"
            onClick={onConfirm}
            disabled={busy || disabled}
          >
            {confirmLabel}
          </button>
        </div>
      </div>
    </div>
  );
}

/** A labelled field with an optional hint and its error, the ledger / closure
 *  field recipe under the shared prefix. `tag` is the small right-aligned
 *  marker (REQUIRED / a character cap) the REC-1 mockup carries. */
export function Field({ id, label, tag, hint, error, children }: {
  id: string; label: string; tag?: string; hint?: ReactNode; error?: string | null;
  children: ReactNode;
}) {
  return (
    <div className="md-field">
      <label className="md-lab" htmlFor={id}>
        <span>{label}</span>
        {tag ? <span className="md-tag">{tag}</span> : null}
      </label>
      {hint ? <div className="md-hint">{hint}</div> : null}
      {children}
      {error ? (
        <div className="md-err" role="alert">
          <span aria-hidden="true">{G.triangle}</span>
          <span>{error}</span>
        </div>
      ) : null}
    </div>
  );
}
