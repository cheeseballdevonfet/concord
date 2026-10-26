import { useEffect, useRef } from 'react';
import type { ReactNode } from 'react';
import { StatusBadge } from './StatusBadge';
import './detail-drawer.css';

// The shared right-side detail drawer: a scrim + a sliding panel with WCAG
// modal-dialog focus management (focus moves IN on open, restores to the
// trigger on close) and Escape-to-close. SHARED by the Master Payout drawer and
// the Approvals review pane so the slide-in behaviour + the delicate transition
// specificity fix (see detail-drawer.css) live in ONE place. The header, body
// and action bar are supplied by the caller; the drawer owns only the shell +
// its loading / error states.

export interface DrawerBadge {
  label: string; fg: string; bg: string; glyph?: string;
}

function CloseButton({ onClose }: { onClose: () => void }) {
  return (
    <button
      type="button"
      className="dd-close"
      onClick={onClose}
      aria-label="Close detail"
    >
      <svg width="13" height="13" viewBox="0 0 13 13" fill="none"
        stroke="currentColor" strokeWidth={1.6} strokeLinecap="round" aria-hidden="true">
        <path d="M3 3l7 7M10 3l-7 7" />
      </svg>
    </button>
  );
}

export function DetailDrawer({
  open, onClose, busy = false, loading = false, error = null,
  id, badge, heading, sub, ariaLabel, children, actions, wide = false,
}: {
  open: boolean;
  onClose: () => void;
  busy?: boolean;
  loading?: boolean;
  error?: string | null;
  id?: string;
  badge?: DrawerBadge | null;
  heading?: string;
  sub?: string;
  ariaLabel?: string;
  children?: ReactNode;
  actions?: ReactNode;
  /** STMT-ROWS-VIEW-1: a wider panel for a table that needs the room. */
  wide?: boolean;
}) {
  const asideRef = useRef<HTMLElement>(null);
  const restoreRef = useRef<HTMLElement | null>(null);

  // Move focus INTO the drawer on open, restore to the trigger on close.
  useEffect(() => {
    if (open) {
      restoreRef.current = document.activeElement as HTMLElement | null;
      asideRef.current?.focus();
    } else if (restoreRef.current) {
      restoreRef.current.focus?.();
      restoreRef.current = null;
    }
  }, [open]);

  // A close is REFUSED while busy: a caller mid-write (e.g. an in-flight
  // approval decision) locks the dialog so an accidental Escape / scrim-click
  // can never dismiss the pane before its LOUD success/failure lands off-screen
  // (NO SILENT WRONG PAYOUT - a refused decision must be seen, never swallowed).
  const requestClose = () => { if (!busy) onClose(); };

  // Escape closes (dialog convention). Self-contained so callers need not wire it.
  useEffect(() => {
    if (!open) return;
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape' && !busy) onClose();
    }
    document.addEventListener('keydown', onKey);
    return () => document.removeEventListener('keydown', onKey);
  }, [open, onClose, busy]);

  return (
    <>
      <div
        className={'dd-scrim' + (open ? ' open' : '')}
        onClick={requestClose}
        aria-hidden="true"
      />
      <aside
        ref={asideRef}
        tabIndex={-1}
        className={'dd-drawer mp-scroll' + (wide ? ' dd-wide' : '') + (open ? ' open' : '')}
        role="dialog"
        aria-modal="true"
        aria-label={ariaLabel ?? 'Detail'}
        aria-hidden={!open}
      >
        {error ? (
          <div className="dd-pad">
            <div className="dd-head">
              <h2 className="dd-heading">Detail unavailable</h2>
              <CloseButton onClose={requestClose} />
            </div>
            <div className="state state-error" role="alert">
              <div className="state-title">Could not load this record</div>
              <div className="state-text">{error}</div>
            </div>
          </div>
        ) : loading ? (
          <div className="dd-pad">
            <div className="skeleton" style={{ height: 28, width: '60%', marginBottom: 14 }} />
            <div className="skeleton" style={{ height: 160, marginBottom: 16 }} />
            <div className="skeleton" style={{ height: 120 }} />
          </div>
        ) : (
          <div className="dd-pad">
            <div className="dd-head">
              <div style={{ minWidth: 0 }}>
                {id || badge ? (
                  <div className="dd-idrow">
                    {id ? <span className="dd-id">{id}</span> : null}
                    {badge ? (
                      <StatusBadge label={badge.label} fg={badge.fg} bg={badge.bg} glyph={badge.glyph} />
                    ) : null}
                  </div>
                ) : null}
                {heading ? <h2 className="dd-heading">{heading}</h2> : null}
                {sub ? <div className="dd-sub">{sub}</div> : null}
              </div>
              <CloseButton onClose={requestClose} />
            </div>
            {children}
            {actions ? <div className="dd-actions">{actions}</div> : null}
          </div>
        )}
      </aside>
    </>
  );
}
