import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import type { SearchResult } from '../api/types';
import { api } from '../api/client';
import { SearchIcon } from './icons';

// U-1(iv): the global top-bar search (UI_STRUCTURE global shell) over
// policy-no / partner / insurer, wired to the read-only /api/search/.
// ARIA combobox pattern; keyboard-first (arrows + Enter + Escape). A policy
// hit with a CommissionRecord deep-links to the Master Payout drawer
// (/payouts?record=<id>); a policy with NO record yet says so honestly
// (disabled option) - never a dead click. Partner hits route to /partners,
// insurer hits to /grids (the insurer-centric surface).

const DEBOUNCE_MS = 250;
const MIN_LEN = 2;

const GROUP_LABELS: Record<SearchResult['type'], string> = {
  policy: 'Policies',
  partner: 'Partners',
  insurer: 'Insurers',
};

// Routes are the nav.ts single source: /payout (Master Payout),
// /partners, /rate-grids.
function targetFor(r: SearchResult): string | null {
  if (r.type === 'policy') {
    return r.record_id != null ? `/payout?record=${r.record_id}` : null;
  }
  if (r.type === 'partner') return `/partners?focus=${r.id}`;
  return '/rate-grids';
}

export function GlobalSearch() {
  const navigate = useNavigate();
  const [q, setQ] = useState('');
  const [open, setOpen] = useState(false);
  const [results, setResults] = useState<SearchResult[]>([]);
  const [truncated, setTruncated] = useState(false);
  const [busy, setBusy] = useState(false);
  const [failed, setFailed] = useState(false);
  const [active, setActive] = useState(-1);
  const rootRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  const seqRef = useRef(0);

  // Debounced fetch; a stale response never overwrites a newer one.
  useEffect(() => {
    const trimmed = q.trim();
    if (trimmed.length < MIN_LEN) {
      setResults([]); setTruncated(false); setBusy(false); setFailed(false);
      setActive(-1);
      return;
    }
    setBusy(true);
    const seq = ++seqRef.current;
    const t = window.setTimeout(() => {
      api.search(trimmed)
        .then((r) => {
          if (seqRef.current !== seq) return;
          setResults(r.results); setTruncated(r.truncated);
          setBusy(false); setFailed(false); setActive(-1);
        })
        .catch(() => {
          if (seqRef.current !== seq) return;
          setResults([]); setTruncated(false);
          setBusy(false); setFailed(true); setActive(-1);
        });
    }, DEBOUNCE_MS);
    return () => window.clearTimeout(t);
  }, [q]);

  // Close on outside click.
  useEffect(() => {
    if (!open) return;
    function onDoc(e: MouseEvent) {
      if (rootRef.current && !rootRef.current.contains(e.target as Node)) {
        setOpen(false);
      }
    }
    document.addEventListener('mousedown', onDoc);
    return () => document.removeEventListener('mousedown', onDoc);
  }, [open]);

  const go = useCallback((r: SearchResult) => {
    const target = targetFor(r);
    if (!target) return; // policy without a record: stated, not clickable
    setOpen(false);
    setQ('');
    navigate(target);
  }, [navigate]);

  const onKeyDown = useCallback((e: React.KeyboardEvent) => {
    if (e.key === 'Escape') {
      setOpen(false);
      inputRef.current?.blur();
      return;
    }
    if (!open || results.length === 0) return;
    if (e.key === 'ArrowDown' || e.key === 'ArrowUp') {
      e.preventDefault();
      const dir = e.key === 'ArrowDown' ? 1 : -1;
      setActive((a) => {
        const n = results.length;
        return ((a + dir) % n + n) % n;
      });
    } else if (e.key === 'Enter' && active >= 0 && active < results.length) {
      e.preventDefault();
      go(results[active]);
    }
  }, [open, results, active, go]);

  // Group in listed order while keeping a flat index for aria/keyboard.
  const grouped = useMemo(() => {
    const out: { type: SearchResult['type']; items: { r: SearchResult; idx: number }[] }[] = [];
    results.forEach((r, idx) => {
      const last = out[out.length - 1];
      if (last && last.type === r.type) last.items.push({ r, idx });
      else out.push({ type: r.type, items: [{ r, idx }] });
    });
    return out;
  }, [results]);

  const trimmed = q.trim();
  const showPanel = open && trimmed.length >= 1;

  return (
    <div className="topbar-search gs-root" ref={rootRef}>
      <SearchIcon />
      <input
        ref={inputRef}
        type="search"
        role="combobox"
        placeholder="Search policy no. / partner / insurer..."
        aria-label="Search policies, partners and insurers"
        aria-expanded={showPanel}
        aria-controls="gs-listbox"
        aria-activedescendant={active >= 0 ? `gs-opt-${active}` : undefined}
        aria-autocomplete="list"
        value={q}
        onChange={(e) => { setQ(e.target.value); setOpen(true); }}
        onFocus={() => setOpen(true)}
        onKeyDown={onKeyDown}
      />
      {showPanel ? (
        <div className="gs-panel" id="gs-listbox" role="listbox"
          aria-label="Search results">
          {trimmed.length < MIN_LEN ? (
            <div className="gs-note">Type at least {MIN_LEN} characters.</div>
          ) : busy ? (
            <div className="gs-note" aria-busy="true">Searching...</div>
          ) : failed ? (
            <div className="gs-note" role="alert">
              Search failed - check the connection and try again.
            </div>
          ) : results.length === 0 ? (
            <div className="gs-note">
              No policy, partner or insurer matches &quot;{trimmed}&quot;.
            </div>
          ) : (
            <>
              {grouped.map((g) => (
                <div key={g.type + g.items[0].idx}>
                  <div className="gs-group">{GROUP_LABELS[g.type]}</div>
                  {g.items.map(({ r, idx }) => {
                    const disabled = targetFor(r) === null;
                    return (
                      <div
                        key={`${r.type}-${r.id}`}
                        id={`gs-opt-${idx}`}
                        role="option"
                        aria-selected={idx === active}
                        aria-disabled={disabled || undefined}
                        className={'gs-option'
                          + (idx === active ? ' is-active' : '')
                          + (disabled ? ' is-disabled' : '')}
                        onMouseEnter={() => setActive(idx)}
                        onMouseDown={(e) => e.preventDefault()}
                        onClick={() => go(r)}
                      >
                        <span className="gs-label">{r.label}</span>
                        <span className="gs-sub">
                          {disabled ? r.sub + ' - no payout record yet' : r.sub}
                        </span>
                      </div>
                    );
                  })}
                </div>
              ))}
              {truncated ? (
                <div className="gs-note">
                  More matches exist - refine the search to see them.
                </div>
              ) : null}
            </>
          )}
        </div>
      ) : null}
    </div>
  );
}
