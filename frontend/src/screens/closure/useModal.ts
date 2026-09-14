// The modal behaviour every dialog on the Business Closure screen shares
// (WCAG 2.4.3): focus INTO the dialog on open and back to its trigger on
// close, a capture-phase focus trap, Escape, and a close refused while a
// request is in flight. Extracted from ResolveModals when the Upload
// layouts section needed the same shell - ONE implementation per screen.
import { useEffect } from 'react';
import type { RefObject } from 'react';

/** Focus INTO the modal on open, RESTORE to the trigger on close - the
 *  RecordModals/DetailDrawer pattern (WCAG 2.4.3). */
export function useModalFocus(confirmRef: RefObject<HTMLButtonElement>) {
  useEffect(() => {
    const restore = document.activeElement as HTMLElement | null;
    confirmRef.current?.focus();
    return () => { restore?.focus?.(); };
  }, [confirmRef]);
}

/** Focus-trap + Escape, CAPTURE phase (the RecordModals recipe): Escape
 *  closes the MODAL only, and a close is refused mid-flight. `enabled`
 *  (default true) lets a surface that stays mounted beneath a stacked
 *  dialog - a DetailDrawer with an edit dialog over it - drop its trap
 *  while it is not the topmost surface (ADJ-1). */
export function useModalKeys(busy: boolean, onCancel: () => void, sel: string,
  enabled = true) {
  useEffect(() => {
    if (!enabled) return undefined;
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') {
        e.stopPropagation();
        if (!busy) onCancel();
        return;
      }
      if (e.key !== 'Tab') return;
      const modal = document.querySelector(sel);
      if (!modal) return;
      const focusables = modal.querySelectorAll<HTMLElement>(
        'button:not([disabled]):not([tabindex="-1"]), [href], '
        + 'input:not([disabled]), select:not([disabled]), '
        + 'textarea:not([disabled]), [tabindex]:not([tabindex="-1"])');
      // Mid-flight every control is disabled, so there is nothing to Tab
      // between: hold focus on the dialog itself rather than letting Tab
      // walk out into the page behind it (the backdrop stops the mouse,
      // not the keyboard).
      if (focusables.length === 0) {
        e.preventDefault();
        (modal as HTMLElement).focus?.();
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
  }, [busy, onCancel, sel, enabled]);
}

