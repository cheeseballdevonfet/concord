// REL-1: Renewal holds (spec: docs/mockup-specs/REL-1-renewal-hold-release.md;
// the received design: design-reference/prototypes/Renewal Holds
// (standalone).html). Who meets the 30% fresh-business test, what is held,
// what a release would pay - and, for Finance and Admin, the release.
//
// Three things to hold onto: the UI COMPUTES nothing (shares, held totals,
// GST / TDS / net are the server's, formatted here); the Release control
// mirrors the server's `can_release` and the server re-enforces it and
// RE-TESTS the 30% on the act, its refusal shown verbatim; nothing is
// released by one click - only the confirmation, with a note.
//
// Month-scoped through the top bar's cycle (the Ledger / Adjustments
// precedent - no in-page month picker; the design drew one, recorded as a
// divergence in frontend/README.md).
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import { api, ApiError } from '../../api/client';
import type {
  RenewalHoldDetail, RenewalHoldRow, RenewalHoldsOverview,
} from '../../api/types';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { dateLabel, formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { RenewalHoldDrawer } from './RenewalHoldDrawer';
import { ReleaseDialog } from './ReleaseDialog';
import {
  HoldFilter, bareMoney, emptyFilterLine, resultMeta, shareLine, stripTiles,
  totalLine, visibleRows,
} from './renewalHoldsLogic';
import '../adjustments/adjustments.css';
import './renewal-holds.css';

interface Flash { kind: 'ok' | 'bad'; text: string }

const STRIP_LABELS = ['PARTNERS WITH HELD MONEY', 'HELD IN ALL',
  'MEET THE 30% NOW', 'COULD BE RELEASED NOW'];

function loadError(e: unknown, fallback: string): string {
  return e instanceof ApiError
    ? (e.status ? 'The server returned ' + e.status + ' ' + G.dash + ' ' : '') + e.message
    : fallback;
}

export function RenewalHolds() {
  const { cycle } = useOutletContext<ShellContext>();
  const navigate = useNavigate();
  const [data, setData] = useState<RenewalHoldsOverview | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [filter, setFilter] = useState<HoldFilter>('ALL');
  const [flash, setFlash] = useState<Flash | null>(null);
  const flashRef = useRef<HTMLDivElement>(null);

  const [drawerRow, setDrawerRow] = useState<RenewalHoldRow | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detail, setDetail] = useState<RenewalHoldDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);
  const [confirming, setConfirming] = useState(false);
  const [busy, setBusy] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  const reqToken = useRef(0);
  const detailToken = useRef(0);

  const load = useCallback(() => {
    const token = ++reqToken.current;
    api.getRenewalHolds(cycle)
      .then((resp) => {
        if (token !== reqToken.current) return;
        setData(resp);
        setError(null);
      })
      .catch((e) => {
        if (token !== reqToken.current) return;
        setError(loadError(e, 'Failed to load the renewal holds.'));
      });
  }, [cycle]);

  // A new month is a new page: the old rows, the drawer and the notice go.
  useEffect(() => {
    setData(null);
    setError(null);
    setDrawerOpen(false);
    setConfirming(false);
    setFlash(null);
    load();
  }, [load]);
  useEffect(() => { if (flash) flashRef.current?.focus(); }, [flash]);

  const openRow = useCallback((row: RenewalHoldRow) => {
    setDrawerRow(row);
    setDrawerOpen(true);
    setDetail(null);
    setDetailError(null);
    setDetailLoading(true);
    const token = ++detailToken.current;
    api.getRenewalHold(row.partner_id, cycle)
      .then((d) => {
        if (token !== detailToken.current) return;
        setDetail(d);
        setDetailLoading(false);
      })
      .catch((e) => {
        if (token !== detailToken.current) return;
        setDetailLoading(false);
        setDetailError(e instanceof ApiError ? e.message : 'The partner could not be loaded.');
      });
  }, [cycle]);

  function submitRelease(note: string) {
    if (detail === null) return;
    setBusy(true);
    setModalError(null);
    api.releaseRenewalHold({
      partner_id: detail.partner_id, month: detail.month, note,
      expect: detail.expect,
    })
      .then((d) => {
        setBusy(false);
        setConfirming(false);
        setDetail(d);
        setFlash({ kind: 'ok',
          text: 'Released ' + bareMoney(d.released?.net) + ' for ' + d.partner
            + '. It is a line on the partner' + G.quoteSR + 's next payout '
            + G.dash + ' open Invoices to generate and stage it.' });
        load();
      })
      .catch((e) => {
        setBusy(false);
        // The server's sentence, verbatim, inside the dialog. Nothing was
        // released; the person closes, reloads and reviews again.
        setModalError(e instanceof ApiError ? e.message : 'The release could not be sent.');
      });
  }

  const rows = useMemo(
    () => (data ? visibleRows(data.rows, filter) : []), [data, filter]);
  const tiles = data ? stripTiles(data) : [];
  const nothingHeld = data !== null && data.strip.partners_with_held === 0
    && data.rows.every((r) => Number(r.held) === 0);

  return (
    <div className="adj-screen rh-screen">
      <div className="adj-head">
        <div>
          <div className="adj-head-title">
            Renewal holds{data ? ' ' + G.dash + ' as of ' + data.month_label : ''}
          </div>
          <div className="adj-head-sub">
            Half of a partner{G.quoteSR}s referral is held in a month when its
            health business is only renewals. It is released when fresh
            business is 30% of the partner{G.quoteSR}s total health premium,
            over the quarter or over the year so far.
          </div>
          {data ? (
            <div className="rh-periods">
              <span>Quarter: <strong>{data.quarter_label}</strong>.</span>
              <span>Year so far: <strong>{data.year_label}</strong>.</span>
            </div>
          ) : null}
        </div>
      </div>

      {flash ? (
        <div className={'adj-flash' + (flash.kind === 'bad' ? ' bad' : '')}
          role="status" tabIndex={-1} ref={flashRef}>
          <span className="adj-flash-glyph" aria-hidden="true">
            {flash.kind === 'bad' ? G.times : G.check}
          </span>
          <span className="adj-flash-text">{flash.text}</span>
          {flash.kind === 'ok' ? (
            <button type="button" className="btn btn-secondary rh-flash-go"
              onClick={() => navigate('/invoices')}>
              Open Invoices
            </button>
          ) : null}
          <button type="button" className="adj-flash-dismiss" aria-label="Dismiss notice"
            onClick={() => setFlash(null)}>
            {G.times}
          </button>
        </div>
      ) : null}

      {error ? (
        <>
          <div className="adj-strip">
            {STRIP_LABELS.map((label) => (
              <div key={label} className="adj-tile">
                <div className="adj-tile-lab">{label}</div>
                <div className="adj-tile-fig rh-faint">{G.dash}</div>
                <div className="adj-tile-sub">not loaded</div>
              </div>
            ))}
          </div>
          <div className="state state-error" role="alert">
            <div className="state-title">Could not load renewal holds</div>
            <div className="state-text">
              {error}
              <div className="adj-state-sub">
                Nothing is shown rather than something wrong. The month can
                still be changed in the top bar.
              </div>
              <div className="adj-state-action">
                <button type="button" className="btn btn-secondary" onClick={load}>
                  Retry
                </button>
              </div>
            </div>
          </div>
        </>
      ) : data === null ? (
        <div aria-busy="true" aria-label="Loading renewal holds">
          <div className="adj-strip">
            {STRIP_LABELS.map((label) => (
              <div key={label} className="adj-tile is-skel">
                <div className="adj-tile-lab">{label}</div>
                <div className="skeleton adj-skel-fig" />
              </div>
            ))}
          </div>
          {Array.from({ length: 6 }, (_, i) => (
            <div key={i} className="skeleton adj-skel-row" style={{ animationDelay: (i * 0.08) + 's' }} />
          ))}
        </div>
      ) : (
        <>
          <div className="adj-strip">
            {tiles.map((t) => (
              <div key={t.key} className="adj-tile">
                <div className="adj-tile-lab">{t.label}</div>
                <div className="adj-tile-fig">{t.value}</div>
                <div className="adj-tile-sub">{t.sub}</div>
              </div>
            ))}
          </div>

          {data.rows.length === 0 ? (
            <div className="state">
              <div className="state-title">
                No renewal payout is held for {data.fy_label}
              </div>
              <div className="state-text">
                A hold is made when a partner{G.quoteSR}s health business in a
                month is only renewals. No partner has health business in{' '}
                {data.year_label} either, so there is nobody to test.
              </div>
            </div>
          ) : (
            <>
              {nothingHeld ? (
                <div className="rh-banner" role="note">
                  No renewal payout is held for {data.fy_label}. A hold is
                  made when a partner{G.quoteSR}s health business in a month is
                  only renewals, and is recorded when that month{G.quoteSR}s
                  payout is generated. The test below is shown all the same.
                </div>
              ) : null}
              <div className="adj-toolbar">
                <SegmentedFilter
                  segments={data.filters.map((f) => ({ key: f.key, label: f.label, count: f.count }))}
                  active={filter}
                  onChange={(k) => setFilter(k as HoldFilter)}
                  label="Filter partners by result"
                  segWidth={132}
                />
                {!data.can_release ? (
                  <span className="rh-role-note">{data.role_note}</span>
                ) : null}
              </div>

              {rows.length === 0 ? (
                <div className="state">
                  <div className="state-title">{emptyFilterLine(filter, data.month_label)}</div>
                  <div className="state-text">
                    The other filters still list every partner and its test.
                    <div className="adj-state-action">
                      <button type="button" className="btn btn-secondary"
                        onClick={() => setFilter('ALL')}>
                        Show all partners
                      </button>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="adj-tablewrap">
                  <table className="adj-table rh-table">
                    <caption className="sr-only">
                      Renewal holds as of {data.month_label}, {rows.length} of {data.rows.length} partners
                    </caption>
                    <thead>
                      <tr>
                        <th scope="col">Partner</th>
                        <th scope="col">Quarter {G.middot} {data.quarter_label}</th>
                        <th scope="col">Year so far {G.middot} {data.year_label}</th>
                        <th scope="col">Result</th>
                        <th scope="col" className="num">Held now {G.rupee}</th>
                        <th scope="col" className="num">Would be paid {G.rupee}</th>
                      </tr>
                    </thead>
                    <tbody>
                      {rows.map((row) => {
                        const meta = resultMeta(row.result);
                        return (
                          <tr key={row.partner_id} className="adj-row"
                            id={'rel-row-' + row.partner_id}
                            onClick={() => openRow(row)}>
                            <td>
                              <button type="button" className="adj-rowbtn"
                                aria-label={row.partner + ', ' + row.result_label
                                  + ', held ' + bareMoney(row.held) + '. Opens the detail.'}
                                onClick={(e) => { e.stopPropagation(); openRow(row); }}>
                                {row.partner}
                              </button>
                              <div className="adj-cell-sub">{row.partner_type_label}</div>
                            </td>
                            <td>
                              <div className={row.quarter.share === null ? 'rh-faint' : 'adj-mono'}>
                                {shareLine(row.quarter, Number(data.threshold_pct))}
                              </div>
                              <div className="adj-cell-sub">{totalLine(row.quarter)}</div>
                            </td>
                            <td>
                              <div className={row.year.share === null ? 'rh-faint' : 'adj-mono'}>
                                {shareLine(row.year, Number(data.threshold_pct))}
                              </div>
                              <div className="adj-cell-sub">{totalLine(row.year)}</div>
                            </td>
                            <td>
                              <span className="rh-chip" style={{ color: meta.fg,
                                background: meta.bg, border: meta.border,
                                borderRadius: meta.shape }}>
                                <span aria-hidden="true">{meta.glyph}</span> {row.result_label}
                              </span>
                            </td>
                            <td className="num">
                              <span className={Number(row.held) === 0 ? 'rh-faint' : ''}>
                                {bareMoney(row.held)}
                              </span>
                              <div className="adj-cell-sub">{row.held_note}</div>
                            </td>
                            <td className={'num' + (row.would_pay !== null ? ' adj-net' : '')}>
                              {row.would_pay !== null
                                ? (row.result === 'RELEASED' ? 'paid ' : '') + bareMoney(row.would_pay)
                                : <span className="rh-faint">{G.dash}</span>}
                              <div className="adj-cell-sub">
                                {/^\d{4}-\d{2}-\d{2}$/.test(row.would_pay_note)
                                  ? dateLabel(row.would_pay_note) : row.would_pay_note}
                              </div>
                            </td>
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                  <div className="adj-table-foot">
                    {rows.length === data.rows.length
                      ? rows.length + (rows.length === 1 ? ' partner' : ' partners')
                      : 'Showing ' + rows.length + ' of ' + data.rows.length}
                    {' '}{G.middot} {formatMoney(data.strip.held_total)} held now {G.middot}{' '}
                    Held now is for the period the result refers to. A dash
                    always carries its reason.
                  </div>
                </div>
              )}
            </>
          )}
        </>
      )}

      <RenewalHoldDrawer
        open={drawerOpen}
        row={drawerRow}
        detail={detail}
        loading={detailLoading}
        error={detailError}
        busy={busy}
        stacked={confirming}
        onClose={() => { if (!busy) setDrawerOpen(false); }}
        onRelease={() => { setModalError(null); setConfirming(true); }}
      />

      {confirming && detail !== null ? (
        <ReleaseDialog
          detail={detail}
          busy={busy}
          error={modalError}
          onCancel={() => { if (!busy) { setConfirming(false); setModalError(null); } }}
          onSubmit={submitRelease}
        />
      ) : null}
    </div>
  );
}
