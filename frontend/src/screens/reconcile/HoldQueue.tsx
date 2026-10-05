import { useEffect, useMemo, useRef, useState } from 'react';
import type { ReconItem } from '../../api/types';
import { ApiError } from '../../api/client';
import { StatusBadge } from '../../components/StatusBadge';
import { monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { matchesQuery } from '../../lib/rowSearch';
import { reconResultMeta } from './reconStatusMeta';

// The cross-cycle carry-forward queue (/api/recon/holds/): one row per OPEN
// payout hold, aged by first_held_cycle / cycles_carried, with the hold reason
// and an accountable Release action. Release is Finance / Admin only (the
// server re-enforces; the UI mirrors the gate off the user role) - others see
// the queue but the action is a muted lock note, never a dead button. A release
// captures an optional note and, once done, the item leaves the OPEN queue and
// records who + when. U-4(iii): Finance / Admin can also SELECT several holds
// and release them together (each applied through the SAME per-item endpoint -
// the server re-enforces role + open-state per record, and a refused record is
// listed with its reason, never silently dropped).

function agingText(item: ReconItem): string {
  const since = item.first_held_cycle
    ? `Held since ${monthLabel(item.first_held_cycle)}`
    : 'Held';
  if (item.cycles_carried <= 0) return `${since} ${G.middot} this cycle`;
  const n = item.cycles_carried;
  return `${since} ${G.middot} carried ${n} cycle${n === 1 ? '' : 's'}`;
}

function HoldRow({ item, canRelease, onRelease, picked, onToggle }: {
  item: ReconItem;
  canRelease: boolean;
  onRelease: (id: number, note: string) => Promise<void>;
  picked: boolean;
  onToggle: (id: number) => void;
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
    <div className={'rc-hold-card' + (releasing ? ' active' : '')
      + (picked ? ' picked' : '')}>
      <div className="rc-hold-main">
        {canRelease ? (
          <div className="rc-hold-checkcol">
            <button
              type="button"
              className={'rc-check' + (picked ? ' checked' : '')}
              aria-label={picked
                ? `Deselect ${item.policy_no}` : `Select ${item.policy_no}`}
              aria-pressed={picked}
              onClick={() => onToggle(item.id)}
            >
              {picked ? <span aria-hidden="true">{G.check}</span> : null}
            </button>
          </div>
        ) : null}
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
          {item.sla_aged ? (
            <span
              className="rc-hold-aged"
              title="Open past the hold-aging SLA - escalated for review (DR-1)."
            >
              <span aria-hidden="true">{G.doubleBar}</span> SLA aged
              {item.age_days !== null ? ` ${G.middot} ${item.age_days}d` : ''}
            </span>
          ) : null}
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

export function HoldQueue({ items, canRelease, onRelease, onBulkRelease }: {
  items: ReconItem[];
  canRelease: boolean;
  onRelease: (id: number, note: string) => Promise<void>;
  onBulkRelease: (ids: number[], note: string)
    => Promise<{ ok: number; failures: string[] }>;
}) {
  const [selected, setSelected] = useState<Set<number>>(new Set());
  const [bulkNote, setBulkNote] = useState('');
  const [bulkBusy, setBulkBusy] = useState(false);
  const [bulkMsg, setBulkMsg] = useState<string | null>(null);
  // HOLD-PARTNER-1 (Pooja 2026-10-05: "we can give approval per partner for
  // hold or release"): the queue narrows to one partner (or a search) and
  // the shown rows are picked in one click. A row VIEW - the queue itself
  // is whole; and a pick never outlives the rows on screen (the Master
  // Payout rule), so Release acts only on what the operator can see.
  const [query, setQuery] = useState('');
  const [fPartner, setFPartner] = useState('');
  const partners = useMemo(
    () => [...new Set(items.map((i) => i.partner))].sort(), [items]);
  const visible = useMemo(
    () => items.filter((i) => (fPartner === '' || i.partner === fPartner)
      && matchesQuery(query, [i.policy_no, i.partner, i.insurer])),
    [items, fPartner, query]);
  useEffect(() => {
    setSelected((prev) => {
      if (prev.size === 0) return prev;
      const onScreen = new Set(visible.map((i) => i.id));
      const next = new Set(Array.from(prev).filter((id) => onScreen.has(id)));
      return next.size === prev.size ? prev : next;
    });
  }, [visible]);
  const allShownPicked = visible.length > 0
    && visible.every((i) => selected.has(i.id));
  const toggleAllShown = () => setSelected((prev) => {
    const next = new Set(prev);
    for (const i of visible) {
      if (allShownPicked) next.delete(i.id); else next.add(i.id);
    }
    return next;
  });

  const toggle = (id: number) => setSelected((prev) => {
    const next = new Set(prev);
    if (next.has(id)) next.delete(id); else next.add(id);
    return next;
  });

  // Only count / act on selections that are still in the OPEN queue (a prior
  // release may have removed one on refetch).
  const pickedCount = visible.filter((i) => selected.has(i.id)).length;

  async function runBulk() {
    const ids = visible.filter((i) => selected.has(i.id)).map((i) => i.id);
    if (!ids.length || bulkBusy) return;
    setBulkBusy(true);
    setBulkMsg(null);
    const { ok, failures } = await onBulkRelease(ids, bulkNote.trim());
    setBulkMsg(`${ok} of ${ids.length} hold${ids.length === 1 ? '' : 's'} released.`
      + (failures.length ? ` Skipped - ${failures.join(' | ')}` : ''));
    setSelected(new Set());
    setBulkNote('');
    setBulkBusy(false);
  }

  return (
    <div>
      {bulkMsg ? (
        <div className="rc-bulkmsg" role="status">{bulkMsg}</div>
      ) : null}

      {canRelease && pickedCount > 0 ? (
        <div className="rc-bulkbar" role="region" aria-label="Bulk release holds">
          <span className="rc-bulk-count">{pickedCount} selected</span>
          <span className="rc-bulk-divide" aria-hidden="true" />
          <input
            type="text"
            className="rc-bulk-note"
            placeholder="Release note (optional; recorded on the audit trail)"
            value={bulkNote}
            disabled={bulkBusy}
            onChange={(e) => setBulkNote(e.target.value)}
            aria-label="Bulk release note"
          />
          <button
            type="button"
            className="btn btn-primary"
            disabled={bulkBusy}
            onClick={() => void runBulk()}
          >
            {bulkBusy ? 'Releasing...' : `Release ${pickedCount}`}
          </button>
          <span className="rc-bulk-aside">
            Each release is applied per record {G.middot} refused records are
            listed with why {G.middot} nothing is sent externally.
          </span>
        </div>
      ) : null}

      <div className="rc-hold-tools">
        <input
          type="search"
          className="tool-search"
          placeholder="Search policy no. / partner / insurer..."
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          aria-label="Search payout holds"
        />
        <select className="tool-select" value={fPartner}
          onChange={(e) => setFPartner(e.target.value)}
          aria-label="Filter holds by partner">
          <option value="">Partner: all</option>
          {partners.map((p) => (
            <option key={p} value={p}>{p}</option>
          ))}
        </select>
        {canRelease && visible.length > 0 ? (
          <button type="button" className="btn btn-secondary rc-hold-pickall"
            onClick={toggleAllShown}>
            {allShownPicked ? 'Clear selection'
              : `Select all ${visible.length} shown`}
          </button>
        ) : null}
        <span className="rc-hold-shown">
          Showing {visible.length} of {items.length}
        </span>
      </div>

      {visible.length === 0 ? (
        <div className="state">
          <div className="state-title">No matching holds</div>
          <div className="state-text">
            <button type="button" className="btn btn-secondary"
              onClick={() => { setQuery(''); setFPartner(''); }}>
              Clear search &amp; filter
            </button>
          </div>
        </div>
      ) : null}

      <div className="rc-hold-list">
        {visible.map((item) => (
          <HoldRow
            key={item.id}
            item={item}
            canRelease={canRelease}
            onRelease={onRelease}
            picked={selected.has(item.id)}
            onToggle={toggle}
          />
        ))}
      </div>
    </div>
  );
}
