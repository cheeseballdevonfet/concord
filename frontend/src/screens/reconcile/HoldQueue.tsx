import { useEffect, useRef, useState } from 'react';
import type { ReconItem } from '../../api/types';
import { ApiError } from '../../api/client';
import { StatusBadge } from '../../components/StatusBadge';
import { monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { reconResultMeta } from './reconStatusMeta';

// The cross-cycle carry-forward queue (/api/recon/holds/): one row per OPEN
// payout hold, aged by first_held_cycle / cycles_carried, with the hold reason
// and an accountable Release action. Release is Finance / Admin only (the
// server re-enforces; the UI mirrors the gate off the user role) - others see
// the queue but the action is a muted lock note, never a dead button. A release
// captures an optional note and, once done, the item leaves the OPEN queue and
// records who + when.

function agingText(item: ReconItem): string {
  const since = item.first_held_cycle
    ? `Held since ${monthLabel(item.first_held_cycle)}`
    : 'Held';
  if (item.cycles_carried <= 0) return `${since} ${G.middot} this cycle`;
  const n = item.cycles_carried;
  return `${since} ${G.middot} carried ${n} cycle${n === 1 ? '' : 's'}`;
}

function HoldRow({ item, canRelease, onRelease }: {
  item: ReconItem;
  canRelease: boolean;
  onRelease: (id: number, note: string) => Promise<void>;
}) {
  const [releasing, setReleasing] = useState(false);
  const [note, setNote] = useState('');
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const meta = reconResultMeta(item.match_result);
  const releaseBtnRef = useRef<HTMLButtonElement>(null);
  const noteRef = useRef<HTMLTextAreaElement>(null);
  const wasReleasing = useRef(false);

  // Move focus INTO the revealed release box on open (the trigger button
  // unmounts), and restore it to the Release button on cancel/close - matching
  // the app's focus discipline (DetailDrawer) so a keyboard / screen-reader user
  // is never dropped to document.body on this money-releasing action.
  useEffect(() => {
    if (releasing) {
      noteRef.current?.focus();
      wasReleasing.current = true;
    } else if (wasReleasing.current) {
      releaseBtnRef.current?.focus();
      wasReleasing.current = false;
    }
  }, [releasing]);

  async function confirm() {
    setBusy(true);
    setError(null);
    try {
      await onRelease(item.id, note.trim());
      // On success the parent refetches and this row unmounts (left the queue).
    } catch (e) {
      setError(e instanceof ApiError ? e.message
        : 'The hold could not be released. Try again.');
      setBusy(false);
    }
  }

  return (
    <div className={'rc-hold-card' + (releasing ? ' active' : '')}>
      <div className="rc-hold-main">
        <div className="rc-hold-idcol">
          <span className="rc-hold-id">{item.policy_no}</span>
          <StatusBadge label={meta.label} fg={meta.fg} bg={meta.bg} glyph={meta.glyph} />
        </div>
        <div className="rc-hold-mid">
          <div className="rc-hold-partner">
            {item.partner} <span className="rc-hold-insurer">{G.middot} {item.insurer}</span>
          </div>
          <div className="rc-hold-reason">{item.hold_reason}</div>
        </div>
        <div className="rc-hold-agecol">
          <span className="rc-hold-age">{agingText(item)}</span>
        </div>
        <div className="rc-hold-actioncol">
          {canRelease ? (
            !releasing ? (
              <button
                ref={releaseBtnRef}
                type="button"
                className="btn btn-secondary rc-release-btn"
                onClick={() => setReleasing(true)}
              >
                Release {G.arrow}
              </button>
            ) : null
          ) : (
            <span className="rc-hold-locked" title="Only Finance and Admin may release a hold.">
              Finance / Admin only
            </span>
          )}
        </div>
      </div>

      {releasing ? (
        <div className="rc-release-box">
          <label className="rc-field-label" htmlFor={`rc-note-${item.id}`}>
            Release note <span className="rc-field-hint">(optional; recorded on the audit trail)</span>
          </label>
          <textarea
            ref={noteRef}
            id={`rc-note-${item.id}`}
            className="rc-input rc-release-note"
            rows={2}
            value={note}
            placeholder="Why is this held payout being released?"
            onChange={(e) => setNote(e.target.value)}
            disabled={busy}
          />
          <div className="rc-release-confirm-line">
            Releasing clears this record for payout despite the reconciliation
            flag. It leaves the hold queue and records you as the releaser.
          </div>
          {error ? (
            <div className="rc-import-error" role="alert">
              <span className="rc-import-error-glyph" aria-hidden="true">{G.triangle}</span>
              <span>{error}</span>
            </div>
          ) : null}
          <div className="rc-release-btns">
            <button
              type="button"
              className="btn btn-primary"
              disabled={busy}
              onClick={confirm}
            >
              {busy ? 'Releasing...' : 'Confirm release'}
            </button>
            <button
              type="button"
              className="btn btn-secondary"
              disabled={busy}
              onClick={() => { setReleasing(false); setNote(''); setError(null); }}
            >
              Cancel
            </button>
          </div>
        </div>
      ) : null}
    </div>
  );
}

export function HoldQueue({ items, canRelease, onRelease }: {
  items: ReconItem[];
  canRelease: boolean;
  onRelease: (id: number, note: string) => Promise<void>;
}) {
  return (
    <div className="rc-hold-list">
      {items.map((item) => (
        <HoldRow
          key={item.id}
          item={item}
          canRelease={canRelease}
          onRelease={onRelease}
        />
      ))}
    </div>
  );
}
