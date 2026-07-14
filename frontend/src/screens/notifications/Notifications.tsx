import { useCallback, useEffect, useRef, useState } from 'react';
import type {
  NotificationFacets, NotificationFilters, NotificationItem, PayoutDetail,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { G } from '../../lib/glyphs';
import { PayoutDrawer } from '../master-payout/PayoutDrawer';
import { NotificationCard } from './NotificationCard';
import { SendLogTable } from './SendLogTable';
import './notifications.css';

// Notifications screen (spec UI_STRUCTURE screen 11 / M8) - the in-app feed +
// send log over staged platform events (reconciliation mismatches, payout-hold
// releases, business-closure success/failure, approval routing). NOT cycle-
// scoped: it is global activity (like the Approvals queue / Audit Log), so it
// ignores the top-bar cycle.
//
// SEAM (b) BY CONSTRUCTION: every row is STAGED - there is NO dispatch path (no
// send button that sends). Email delivery + templates land with a future gated-
// sends sprint; the banner states this plainly. Read/unread is an in-app
// acknowledgement (no money, no seam). The screen recomputes no figure and
// reuses the shared PayoutDrawer for a record deep-link (identical derivation).

type View = 'feed' | 'log';

export function Notifications() {
  const [filters, setFilters] = useState<NotificationFilters>({});
  const [view, setView] = useState<View>('feed');
  const [entries, setEntries] = useState<NotificationItem[]>([]);
  const [facets, setFacets] = useState<NotificationFacets | null>(null);
  const [total, setTotal] = useState(0);
  const [hasNext, setHasNext] = useState(false);
  const [pageNum, setPageNum] = useState(1);
  const [loading, setLoading] = useState(true);
  const [loadingMore, setLoadingMore] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [loadMoreError, setLoadMoreError] = useState<string | null>(null);
  const [busyIds, setBusyIds] = useState<Set<number>>(new Set());
  const [markingAll, setMarkingAll] = useState(false);
  const [gstPct, setGstPct] = useState<string | null>(null);

  // Drawer (shared PayoutDrawer, as Master Payout / Reconciliation / Audit use).
  const [openId, setOpenId] = useState<number | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detail, setDetail] = useState<PayoutDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const detailCache = useRef<Map<number, PayoutDetail>>(new Map());

  const reqToken = useRef(0);

  const runFetch = useCallback((flt: NotificationFilters, page: number,
                                replace: boolean) => {
    const token = ++reqToken.current;
    if (replace) { setLoading(true); setError(null); }
    else { setLoadingMore(true); setLoadMoreError(null); }
    api.getNotifications(flt, page)
      .then((p) => {
        if (token !== reqToken.current) return;
        setFacets(p.facets);
        setTotal(p.total);
        setHasNext(p.has_next);
        setPageNum(p.page);
        setEntries((prev) => (replace ? p.results : [...prev, ...p.results]));
        if (replace) setLoading(false); else setLoadingMore(false);
      })
      .catch((e) => {
        if (token !== reqToken.current) return;
        const msg = e instanceof ApiError ? e.message
          : 'Failed to load notifications.';
        if (replace) { setError(msg); setLoading(false); }
        else { setLoadMoreError(msg); setLoadingMore(false); }
      });
  }, []);

  useEffect(() => { runFetch(filters, 1, true); }, [filters, runFetch]);

  // The drawer chain annotates the cycle's GST% - fetch the current config once
  // (this screen is global, so there is no top-bar cycle to scope it to).
  useEffect(() => {
    let alive = true;
    api.getConfig()
      .then((c) => { if (alive) setGstPct(c.gst_pct); })
      .catch(() => { if (alive) setGstPct(null); });
    return () => { alive = false; };
  }, []);

  const setBusy = (id: number, on: boolean) => {
    setBusyIds((prev) => {
      const next = new Set(prev);
      if (on) next.add(id); else next.delete(id);
      return next;
    });
  };

  const toggleRead = useCallback((item: NotificationItem) => {
    if (busyIds.has(item.id)) return;
    setBusy(item.id, true);
    api.markNotificationRead(item.id, !item.is_read)
      .then((resp) => {
        setFacets(resp.facets);
        const updated = resp.notification;
        setEntries((prev) => {
          // If the active read-filter would now exclude the row, drop it;
          // otherwise update it in place.
          const excluded = (filters.read === 'unread' && updated.is_read)
            || (filters.read === 'read' && !updated.is_read);
          if (excluded) {
            setTotal((t) => Math.max(0, t - 1));
            return prev.filter((n) => n.id !== updated.id);
          }
          return prev.map((n) => (n.id === updated.id ? updated : n));
        });
      })
      .catch(() => { /* leave the row as-is; a refetch will reconcile */ })
      .finally(() => setBusy(item.id, false));
  }, [busyIds, filters.read]);

  const markAll = useCallback(() => {
    if (markingAll) return;
    setMarkingAll(true);
    api.markAllNotificationsRead()
      .then(() => runFetch(filters, 1, true))
      .catch(() => { /* surfaced on next fetch */ })
      .finally(() => setMarkingAll(false));
  }, [markingAll, filters, runFetch]);

  const openEntity = useCallback((recordId: number) => {
    setOpenId(recordId);
    setDrawerOpen(true);
    setDetailError(null);
    const cached = detailCache.current.get(recordId);
    if (cached) { setDetail(cached); setDetailLoading(false); return; }
    setDetail(null);
    setDetailLoading(true);
    api.getPayout(recordId)
      .then((d) => {
        detailCache.current.set(recordId, d);
        setOpenId((cur) => {
          if (cur === recordId) { setDetail(d); setDetailLoading(false); }
          return cur;
        });
      })
      .catch((e) => {
        setOpenId((cur) => {
          if (cur === recordId) {
            setDetailError(e instanceof ApiError ? e.message
              : 'Could not load this record. Try again.');
            setDetailLoading(false);
          }
          return cur;
        });
      });
  }, []);

  const patch = (p: Partial<NotificationFilters>) =>
    setFilters((f) => ({ ...f, ...p }));

  const unread = facets ? facets.unread : 0;
  const filtered = Boolean(filters.kind || filters.severity || filters.read
    || filters.since || filters.until);

  return (
    <div className="nt-screen">
      <div className="nt-head">
        <div className="nt-head-titles">
          <div className="nt-head-title">Notifications</div>
          <div className="nt-head-sub">
            In-app feed and send log {G.middot}{' '}
            {facets ? facets.total : total} event
            {(facets ? facets.total : total) === 1 ? '' : 's'} {G.middot}{' '}
            {unread} unread
          </div>
        </div>
        <button
          type="button"
          className="btn btn-secondary nt-markall"
          onClick={markAll}
          disabled={markingAll || unread === 0}
          title={unread === 0 ? 'Nothing unread'
            : 'Mark every notification read'}
        >
          {markingAll ? 'Marking...' : 'Mark all read'}
        </button>
      </div>

      <div className="nt-banner" role="note">
        <span className="nt-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
        <span>
          <strong>Email delivery is not enabled.</strong> Notifications are
          staged in the platform only - nothing is dispatched. Partner-MIS
          emails, alerts and their templates arrive with a future release; until
          then every row below shows who a message <em>would</em> reach.
        </span>
      </div>

      <div className="nt-toolbar">
        <div className="nt-tabs" role="tablist" aria-label="Notification view">
          <button
            type="button"
            role="tab"
            aria-selected={view === 'feed'}
            className={'nt-tab' + (view === 'feed' ? ' active' : '')}
            onClick={() => setView('feed')}
          >
            Feed
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={view === 'log'}
            className={'nt-tab' + (view === 'log' ? ' active' : '')}
            onClick={() => setView('log')}
          >
            Send log
          </button>
        </div>

        <div className="nt-filters">
          <select
            className="nt-select"
            aria-label="Read state"
            value={filters.read ?? ''}
            onChange={(e) => patch({
              read: (e.target.value || undefined) as NotificationFilters['read'],
            })}
          >
            <option value="">All</option>
            <option value="unread">Unread{unread ? ' (' + unread + ')' : ''}</option>
            <option value="read">Read</option>
          </select>
          <select
            className="nt-select"
            aria-label="Severity"
            value={filters.severity ?? ''}
            onChange={(e) => patch({ severity: e.target.value || undefined })}
          >
            <option value="">All severities</option>
            {(facets?.severities ?? []).map((s) => (
              <option key={s.value} value={s.value}>
                {s.value.charAt(0) + s.value.slice(1).toLowerCase()} ({s.count})
              </option>
            ))}
          </select>
          <select
            className="nt-select"
            aria-label="Event kind"
            value={filters.kind ?? ''}
            onChange={(e) => patch({ kind: e.target.value || undefined })}
          >
            <option value="">All events</option>
            {(facets?.kinds ?? []).map((k) => (
              <option key={k.value} value={k.value}>{k.value} ({k.count})</option>
            ))}
          </select>
          {filtered ? (
            <button
              type="button"
              className="btn btn-secondary nt-clear"
              onClick={() => setFilters({})}
            >
              Clear
            </button>
          ) : null}
        </div>
      </div>

      {loading && entries.length === 0 ? (
        <div className="state" aria-busy="true">
          <div className="state-title">Loading notifications...</div>
          <div className="state-text">Fetching the most recent activity.</div>
        </div>
      ) : error && entries.length === 0 ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load notifications</div>
          <div className="state-text">{error}</div>
        </div>
      ) : entries.length === 0 ? (
        <div className="state">
          <div className="state-title">
            {filtered ? 'No notifications match these filters'
              : 'No notifications yet'}
          </div>
          <div className="state-text">
            {filtered ? (
              <>
                Nothing matches the current filters.{' '}
                <button
                  type="button"
                  className="btn btn-secondary"
                  style={{ marginTop: 10 }}
                  onClick={() => setFilters({})}
                >
                  Clear filters
                </button>
              </>
            ) : (
              'Reconciliation mismatches, hold releases, business-closure '
              + 'results and approval decisions will appear here as they happen.'
            )}
          </div>
        </div>
      ) : view === 'feed' ? (
        <div className="nt-feed">
          {entries.map((item) => (
            <NotificationCard
              key={item.id}
              item={item}
              onOpen={openEntity}
              onToggleRead={toggleRead}
              busy={busyIds.has(item.id)}
            />
          ))}
        </div>
      ) : (
        <SendLogTable items={entries} onOpen={openEntity} />
      )}

      {entries.length > 0 ? (
        <div className="nt-footer">
          <span>
            Showing {entries.length} of {total} event{total === 1 ? '' : 's'}
            {' '}{G.middot} newest first
          </span>
        </div>
      ) : null}

      {loadMoreError ? (
        <div className="state state-error" role="alert" style={{ marginTop: 10 }}>
          <div className="state-text">{loadMoreError}</div>
        </div>
      ) : null}

      {hasNext ? (
        <div className="nt-loadmore">
          <button
            type="button"
            className="btn btn-secondary"
            onClick={() => runFetch(filters, pageNum + 1, false)}
            disabled={loadingMore}
          >
            {loadingMore ? 'Loading...' : 'Load more'}
          </button>
        </div>
      ) : null}

      <PayoutDrawer
        open={drawerOpen}
        detail={openId !== null ? detail : null}
        loading={detailLoading}
        error={detailError}
        gstPct={gstPct}
        onClose={() => setDrawerOpen(false)}
      />
    </div>
  );
}
