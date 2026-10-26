import { useCallback, useEffect, useRef, useState } from 'react';
import type { PartnerDetail, PartnerRow, PartnerSlabOption } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { useAuth } from '../../api/auth';
import { G } from '../../lib/glyphs';
import { PartnerTable } from './PartnerTable';
import { PartnerDrawer } from './PartnerDrawer';
import './partners.css';

// Partners screen (spec screen 10 / M-partners). The partner master directory:
// a searchable list + a per-partner detail drawer (master fields + alias
// mappings + effective-dated slab provenance). NOT cycle-scoped - master data,
// like Audit / Approvals, so it ignores the top-bar cycle. Read-only this
// increment (no seam touched; engine untouched; SYNTHETIC dev partners); the
// write actions (alias add/remove with GAP-S2f, slab assignment) land next.
export function Partners() {
  const { state } = useAuth();
  // Write gates MIRROR the server single sources (partners.can_edit_partners /
  // can_assign_slab); the server re-enforces every write, so a stale UI can
  // never actually mutate a partner.
  const role = state.status === 'authed' ? state.user.role : null;
  const canEditAliases = role === 'OPERATIONS' || role === 'FINANCE' || role === 'ADMIN';
  const canAssignSlab = role === 'FINANCE' || role === 'ADMIN';
  // partners.can_set_payable: the money tier, the same roles as a slab.
  const canSetPayable = role === 'FINANCE' || role === 'ADMIN';

  const [query, setQuery] = useState('');
  const [rows, setRows] = useState<PartnerRow[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [slabs, setSlabs] = useState<PartnerSlabOption[]>([]);
  const reqToken = useRef(0);

  // Drawer: the open record + a per-id detail cache (avoid refetch on re-open).
  const [openId, setOpenId] = useState<number | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detail, setDetail] = useState<PartnerDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const detailCache = useRef<Map<number, PartnerDetail>>(new Map());

  // Debounced, sequence-guarded directory fetch (a superseded query never
  // applies its result over a newer one).
  useEffect(() => {
    const token = ++reqToken.current;
    const handle = setTimeout(() => {
      api.getPartners(query)
        .then((d) => { if (token === reqToken.current) { setRows(d); setError(null); } })
        .catch((e) => {
          if (token !== reqToken.current) return;
          setError(e instanceof ApiError ? e.message
            : 'Failed to load the partner directory.');
        });
    }, query ? 220 : 0);
    return () => clearTimeout(handle);
  }, [query]);

  // The assignable slabs (active only) for the drawer's slab-assign control -
  // fetched once (only matters for Finance/Admin, but harmless to hold).
  useEffect(() => {
    let alive = true;
    if (!canAssignSlab) return undefined;
    api.getPartnerSlabs()
      .then((s) => { if (alive) setSlabs(s); })
      .catch(() => { if (alive) setSlabs([]); });
    return () => { alive = false; };
  }, [canAssignSlab]);

  // A write (alias add/remove, slab assign) returns the updated partner: refresh
  // the open drawer + its cache, and reload the list so the row's alias count /
  // current slab track the change.
  const onChanged = useCallback((updated: PartnerDetail) => {
    detailCache.current.set(updated.id, updated);
    setDetail(updated);
    api.getPartners(query).then(setRows).catch(() => { /* keep the stale list */ });
  }, [query]);

  // PARTNER-FIX-1: the open partner was merged away - forget it, show the
  // partner everything moved to, and reload the list (one row fewer).
  const onMerged = useCallback((mergedId: number, kept: PartnerDetail) => {
    detailCache.current.delete(mergedId);
    detailCache.current.set(kept.id, kept);
    setOpenId(kept.id);
    setDetail(kept);
    api.getPartners(query).then(setRows).catch(() => { /* keep the stale list */ });
  }, [query]);

  const openRow = useCallback((id: number) => {
    setOpenId(id);
    setDrawerOpen(true);
    setDetailError(null);
    const cached = detailCache.current.get(id);
    if (cached) { setDetail(cached); setDetailLoading(false); return; }
    setDetail(null);
    setDetailLoading(true);
    api.getPartner(id)
      .then((d) => {
        detailCache.current.set(id, d);
        setOpenId((cur) => {
          if (cur === id) { setDetail(d); setDetailLoading(false); }
          return cur;
        });
      })
      .catch((e) => {
        setOpenId((cur) => {
          if (cur === id) {
            setDetailError(e instanceof ApiError ? e.message
              : 'Could not load this partner. Try again.');
            setDetailLoading(false);
          }
          return cur;
        });
      });
  }, []);

  const count = rows?.length ?? 0;

  return (
    <div className="pt-screen">
      <div className="pt-head">
        <div className="pt-head-titles">
          <div className="pt-head-title">Partners</div>
          <div className="pt-head-sub">
            The referral-partner master {G.middot} canonical name + code, aliases,
            and which grid slab each partner reads
          </div>
        </div>
        <div className="pt-search">
          <input
            type="search"
            className="pt-search-input"
            placeholder="Search name, code or alias..."
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            aria-label="Search partners"
          />
        </div>
      </div>

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load partners</div>
          <div className="state-text">{error}</div>
        </div>
      ) : rows === null ? (
        <div className="state" aria-busy="true">
          <div className="state-title">Loading the partner directory...</div>
        </div>
      ) : rows.length === 0 ? (
        <div className="state">
          <div className="state-title">
            {query ? 'No partners match this search' : 'No partners yet'}
          </div>
          <div className="state-text">
            {query ? (
              <>
                Nothing matches {G.quoteL}{query}{G.quoteR}.{' '}
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ marginTop: 10 }}
                  onClick={() => setQuery('')}
                >
                  Clear search
                </button>
              </>
            ) : (
              'Partners are created from the partner-data sheet (M1). This is the '
              + 'synthetic dev directory.'
            )}
          </div>
        </div>
      ) : (
        <>
          <PartnerTable rows={rows} onOpen={openRow} />
          <div className="pt-footer">
            <span>
              {count} partner{count === 1 ? '' : 's'}
              {' '}{G.middot} click any row for aliases + slab provenance
            </span>
          </div>
        </>
      )}

      <PartnerDrawer
        open={drawerOpen}
        detail={openId !== null ? detail : null}
        loading={detailLoading}
        error={detailError}
        canEditAliases={canEditAliases}
        canAssignSlab={canAssignSlab}
        canSetPayable={canSetPayable}
        slabs={slabs}
        onChanged={onChanged}
        onMerged={onMerged}
        onClose={() => setDrawerOpen(false)}
      />
    </div>
  );
}
