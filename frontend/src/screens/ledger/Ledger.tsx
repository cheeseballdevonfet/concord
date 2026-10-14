// E5: Payment Ledger (spec: docs/mockup-specs/E5-payment-ledger.md) - the
// downstream companion to Invoices. Invoices GENERATES a partner's payout
// batch; the Ledger records what happened to it afterwards: the payment made,
// the TDS deposited to government, the GST deposited by a GST-registered
// partner.
//
// The one thing to hold onto: this screen RECORDS facts, it EXECUTES nothing.
// A recorded payment is a manual mark-paid with the UTR/NEFT a human typed -
// the platform makes no NEFT, sends nothing, and never generates a reference
// (seam (b) uncrossed; direct payout is a separately-gated future capability).
//
// Cycle-scoped (the Invoices precedent). Reading is open to every role; the
// three record actions mirror the server-sent `can_edit`
// (ledger.LEDGER_EDIT_ROLES = Finance/Admin), and the server re-enforces every
// POST with a LOUD 403.
import { useCallback, useEffect, useRef, useState } from 'react';
import { useNavigate, useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import { api, ApiError } from '../../api/client';
import type { LedgerIndex, LedgerRow } from '../../api/types';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { matchesQuery } from '../../lib/rowSearch';
import { LedgerTable } from './LedgerTable';
import { LedgerDrawer } from './LedgerDrawer';
import { toPaise } from './ledgerLogic';
import {
  RecordGstModal, RecordPaymentModal, RecordTdsModal, ResetPaymentModal,
} from './RecordModals';
import type { PaymentBody } from './RecordModals';
import './ledger.css';

type Filter = 'all' | 'paid' | 'pending' | 'partial';
type Modal = null | 'payment' | 'reset' | 'tds' | 'gst';
interface Flash { kind: 'ok' | 'bad'; text: string; detail?: string }

const FILTER_LABEL: Record<Filter, string> = {
  all: 'All', paid: 'Paid', pending: 'Pending', partial: 'Partial',
};

export function Ledger() {
  const { cycle } = useOutletContext<ShellContext>();
  const navigate = useNavigate();

  const [index, setIndex] = useState<LedgerIndex | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [filter, setFilter] = useState<Filter>('all');
  // SEARCH-1: partner / batch-id search over the rows (a row view, like the
  // status filter). Cleared on a cycle switch.
  const [query, setQuery] = useState('');
  useEffect(() => { setQuery(''); }, [cycle]);
  const [flash, setFlash] = useState<Flash | null>(null);
  const flashRef = useRef<HTMLDivElement>(null);

  // The drawer row PERSISTS after close so the body stays rendered through the
  // DetailDrawer slide-out (the MisMappings/VendorSync precedent).
  const [drawerRow, setDrawerRow] = useState<LedgerRow | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);

  const [modal, setModal] = useState<Modal>(null);
  const [recording, setRecording] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  const reqToken = useRef(0);

  // ---- load (re-loads whenever the top-bar cycle changes) -----------------
  const load = useCallback(() => {
    const token = ++reqToken.current;
    api.getLedger(cycle)
      .then((resp) => {
        if (token !== reqToken.current) return;
        setIndex(resp);
        setError(null);
      })
      .catch((e) => {
        if (token !== reqToken.current) return;
        setError(e instanceof ApiError ? e.message
          : 'Failed to load the payment ledger.');
      });
  }, [cycle]);
  useEffect(() => { load(); }, [load, reloadTick]);

  // A cycle change resets the row view; the old cycle's drawer must not linger.
  useEffect(() => {
    setFilter('all');
    setDrawerOpen(false);
    setModal(null);
  }, [cycle]);

  // Success flash: focus moves to it so it is announced (role="status").
  useEffect(() => { if (flash) flashRef.current?.focus(); }, [flash]);

  // ---- record ------------------------------------------------------------
  // Each record POST returns the REFRESHED row (the same key set as the GET
  // rows). The drawer + table re-render from THAT - the authoritative server
  // state, never a locally-patched optimistic guess.
  function applyRow(row: LedgerRow) {
    setIndex((cur) => (cur === null ? cur : {
      ...cur,
      rows: cur.rows.map((r) => (r.batch_id === row.batch_id ? row : r)),
    }));
    setDrawerRow(row);
    // The KPI row + segment counts are server-computed, so re-read them rather
    // than recomputing client-side (they would drift).
    setReloadTick((t) => t + 1);
  }

  async function runRecord(
    label: string, call: () => Promise<LedgerRow>, done: (row: LedgerRow) => string,
  ) {
    if (recording) return;
    setRecording(true);
    setModalError(null);
    try {
      const row = await call();
      setModal(null);
      applyRow(row);
      setFlash({ kind: 'ok', text: done(row) });
    } catch (e) {
      // A DOMAIN violation stays in the modal so the operator can fix the
      // field; the server's reason is shown VERBATIM (never paraphrased).
      // Anything else closes to a LOUD flash. Nothing changed either way.
      const detail = e instanceof ApiError ? e.message
        : 'The server could not be reached.';
      const domain = e instanceof ApiError && e.status === 400;
      if (domain) {
        setModalError(detail);
      } else {
        setModal(null);
        setFlash({
          kind: 'bad',
          text: label + ' was refused. Nothing changed.',
          detail,
        });
      }
    } finally {
      setRecording(false);
    }
  }

  function submitPayment(body: PaymentBody) {
    if (!drawerRow) return;
    const id = drawerRow.batch_id;
    void runRecord('The payment record',
      () => api.recordLedgerPayment(id, body),
      (row) => {
        // LEDGER-UX-1: the flash names THIS transfer - the amount typed, with
        // its reference - and, after a part payment, the server's total. It
        // used to pair the new reference with the total, the same
        // misattribution the entry itself no longer makes.
        const total = toPaise(row.amount_paid) !== toPaise(body.amount_paid)
          ? '; ' + formatMoney(row.amount_paid) + ' recorded in total' : '';
        return 'Payment recorded ' + G.dash + ' '
          + formatMoney(body.amount_paid) + ' against ' + row.partner
          + ' (' + row.payment_reference + ')' + total + '.';
      });
  }

  function submitReset(body: { reason: string }) {
    if (!drawerRow) return;
    const id = drawerRow.batch_id;
    void runRecord('The payment reset',
      () => api.resetLedgerPayment(id, body),
      (row) => 'Payment record reset to pending for ' + row.partner
        + ' ' + G.dash + ' record each transfer again.');
  }

  function submitTds(body: { challan_ref: string; deposited_on?: string }) {
    if (!drawerRow) return;
    const id = drawerRow.batch_id;
    void runRecord('The TDS deposit record',
      () => api.recordLedgerTds(id, body),
      (row) => 'TDS deposit recorded ' + G.dash + ' '
        + formatMoney(row.tds) + ' for ' + row.partner
        + ' (' + row.tds_challan_ref + ').');
  }

  function submitGst(body: { gst_period: string }) {
    if (!drawerRow) return;
    const id = drawerRow.batch_id;
    void runRecord('The GST deposit record',
      () => api.recordLedgerGst(id, body),
      (row) => 'GST deposit recorded for ' + row.partner
        + ' (period ' + row.gst_period + ').');
  }

  function openModal(which: Modal) {
    setModalError(null);
    setModal(which);
  }

  // ---- derived -----------------------------------------------------------
  const loading = index === null && error === null;
  const rows = index?.rows ?? [];
  const counts = index?.counts ?? { all: 0, paid: 0, pending: 0, partial: 0 };
  const kpis = index?.kpis ?? null;
  const canEdit = index?.can_edit ?? false;
  const cycleLabel = index?.cycle_label ?? '';

  // Client-side row VIEW. The KPI totals + segment counts stay whole-cycle -
  // filtering is never a recount. SEARCH-1: the partner search rides the
  // same view.
  const visible = rows.filter((r) => {
    if (!matchesQuery(query, [r.partner, r.batch_id])) return false;
    if (filter === 'all') return true;
    if (filter === 'paid') return r.payment_status === 'PAID';
    if (filter === 'pending') return r.payment_status === 'PENDING';
    return r.payment_status === 'PARTIAL';
  });

  return (
    <div className="lg-screen">
      <div className="lg-head">
        <div className="lg-head-title">Payment Ledger</div>
        <div className="lg-head-sub">
          What happened to each payout after approval {G.dash} payment, TDS,
          and GST, recorded against its evidence.
        </div>
      </div>

      {/* Reassurance, deliberately QUIET - this is not an alert. */}
      <div className="lg-note" role="note">
        <span className="lg-note-glyph" aria-hidden="true">
          <svg width="13" height="13" viewBox="0 0 14 14" fill="none"
            stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"
            strokeLinejoin="round">
            <circle cx="7" cy="7" r="5.4" />
            <path d="M7 4.4v.1M7 6.4v3.2" />
          </svg>
        </span>
        <span>
          The platform records these facts {G.dash} it makes no payment and
          sends nothing.
        </span>
      </div>

      {flash ? (
        <div
          className={'lg-flash' + (flash.kind === 'bad' ? ' bad' : '')}
          role="status"
          tabIndex={-1}
          ref={flashRef}
        >
          <span className="lg-flash-glyph" aria-hidden="true">
            {flash.kind === 'bad' ? G.times : G.check}
          </span>
          <span className="lg-flash-text">
            {flash.text}
            {flash.detail ? (
              <span className="lg-flash-detail">{flash.detail}</span>
            ) : null}
          </span>
          <button
            type="button"
            className="lg-flash-dismiss"
            aria-label="Dismiss notice"
            onClick={() => setFlash(null)}
          >
            {G.times}
          </button>
        </div>
      ) : null}

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load the ledger</div>
          <div className="state-text">
            {error} Check that the backend is running, then retry.
            <div className="lg-state-action">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => { setIndex(null); setError(null);
                  setReloadTick((t) => t + 1); }}
              >
                Retry
              </button>
            </div>
          </div>
        </div>
      ) : loading ? (
        <div aria-busy="true" aria-label="Loading the ledger">
          <div className="lg-skel-kpis">
            {[0, 1, 2, 3, 4].map((i) => (
              <div key={i} className="skeleton lg-skel-kpi"
                style={{ animationDelay: (i * 0.08) + 's' }} />
            ))}
          </div>
          {[0, 1, 2, 3, 4].map((i) => (
            <div key={i} className="skeleton lg-skel-row"
              style={{ animationDelay: (i * 0.1) + 's' }} />
          ))}
        </div>
      ) : (
        <>
          {kpis ? (
            <div className="lg-kpis">
              <Kpi
                icon="net"
                label="Net payable"
                value={formatMoney(kpis.net_total)}
                sub={kpis.batches_total + ' batch'
                  + (kpis.batches_total === 1 ? '' : 'es')}
                money
              />
              <Kpi
                icon="paid"
                label="Paid"
                value={formatMoney(kpis.paid_total)}
                sub={kpis.paid_count + ' paid, ' + kpis.partial_count + ' partial'}
                money
              />
              <Kpi
                icon="awaiting"
                label="Awaiting payment"
                value={String(kpis.pending_count)}
                sub="fully unpaid"
              />
              <Kpi
                icon="tds"
                label="TDS to deposit"
                value={formatMoney(kpis.tds_due_total)}
                sub={kpis.tds_pending_count + ' batch'
                  + (kpis.tds_pending_count === 1 ? '' : 'es') + ' pending'}
                money
              />
              <Kpi
                icon="gst"
                label="GST awaiting"
                value={String(kpis.gst_awaiting_count)}
                sub="partner deposits"
              />
            </div>
          ) : null}

          {rows.length === 0 ? (
            <div className="state">
              <div className="state-title">
                No payout batches settle in {cycleLabel} yet.
              </div>
              <div className="state-text">
                Batches appear here once a partner{G.quoteSR}s payout is
                generated on the Invoices screen.
                <div className="lg-state-action">
                  <button
                    type="button"
                    className="btn btn-secondary"
                    onClick={() => navigate('/invoices')}
                  >
                    Go to Invoices
                  </button>
                </div>
              </div>
            </div>
          ) : (
            <>
              <div className="lg-toolbar">
                <SegmentedFilter
                  segments={[
                    { key: 'all', label: 'All', count: counts.all },
                    { key: 'paid', label: 'Paid', count: counts.paid },
                    { key: 'pending', label: 'Pending', count: counts.pending },
                    { key: 'partial', label: 'Partial', count: counts.partial },
                  ]}
                  active={filter}
                  onChange={(k) => setFilter(k as Filter)}
                  label="Filter batches by payment status"
                  segWidth={92}
                />
                <input
                  type="search"
                  className="tool-search"
                  placeholder="Search partner / batch id..."
                  value={query}
                  onChange={(e) => setQuery(e.target.value)}
                  aria-label="Search ledger batches"
                />
                <span className="lg-toolbar-note">
                  Filter is a row view {G.dash} KPI totals stay whole-cycle.
                </span>
              </div>

              {visible.length === 0 ? (
                <div className="state">
                  <div className="state-title">
                    No {query.trim() ? 'matching' : FILTER_LABEL[filter]
                      .toLowerCase() === 'partial' ? 'partially-paid'
                      : FILTER_LABEL[filter].toLowerCase()} batches in this
                    cycle.
                  </div>
                  <div className="state-text">
                    The totals above are unchanged {G.dash} this is a row view,
                    not a recount.
                    <div className="lg-state-action">
                      <button
                        type="button"
                        className="btn btn-secondary"
                        onClick={() => { setFilter('all'); setQuery(''); }}
                      >
                        Show all batches
                      </button>
                    </div>
                  </div>
                </div>
              ) : (
                <LedgerTable
                  rows={visible}
                  filtered={filter !== 'all' || query.trim() !== ''}
                  total={counts.all}
                  filterLabel={FILTER_LABEL[filter]}
                  onOpen={(row) => { setDrawerRow(row); setDrawerOpen(true); }}
                />
              )}
            </>
          )}
        </>
      )}

      <LedgerDrawer
        open={drawerOpen}
        row={drawerRow}
        cycleLabel={cycleLabel}
        canEdit={canEdit}
        busy={recording}
        onClose={() => setDrawerOpen(false)}
        onRecordPayment={() => openModal('payment')}
        onResetPayment={() => openModal('reset')}
        onRecordTds={() => openModal('tds')}
        onRecordGst={() => openModal('gst')}
        // A batch spans MANY commission records, so there is no single record
        // to deep-link to (/payout takes ?record=<id>). The honest destination
        // is the cycle's worksheet itself - never a fabricated row anchor.
        onOpenDerivation={() => navigate('/payout')}
      />

      {modal === 'payment' && drawerRow ? (
        <RecordPaymentModal
          row={drawerRow}
          busy={recording}
          error={modalError}
          onCancel={() => { if (!recording) setModal(null); }}
          onSubmit={submitPayment}
        />
      ) : null}
      {modal === 'reset' && drawerRow ? (
        <ResetPaymentModal
          row={drawerRow}
          busy={recording}
          error={modalError}
          onCancel={() => { if (!recording) setModal(null); }}
          onSubmit={submitReset}
        />
      ) : null}
      {modal === 'tds' && drawerRow ? (
        <RecordTdsModal
          row={drawerRow}
          busy={recording}
          error={modalError}
          onCancel={() => { if (!recording) setModal(null); }}
          onSubmit={submitTds}
        />
      ) : null}
      {modal === 'gst' && drawerRow ? (
        <RecordGstModal
          row={drawerRow}
          busy={recording}
          error={modalError}
          onCancel={() => { if (!recording) setModal(null); }}
          onSubmit={submitGst}
        />
      ) : null}
    </div>
  );
}

// Tile glyphs, in the rail's inline-stroked-SVG idiom (one icon set, no font).
// Tone follows the tile's MEANING: a settled figure reads ok, an outstanding
// one reads hold, a plain total stays neutral - color is never the only cue,
// the label always says what it is.
const KPI_ICONS: Record<string, { path: JSX.Element; tone: string }> = {
  net: {
    tone: 'var(--sub)',
    path: <><circle cx="7" cy="7" r="5.4" /><path d="M5.2 4.8h3.6M5.2 6.6h3.6M8 4.8c1 0 1.4 1.8 0 1.8H5.6l2.6 2.6" /></>,
  },
  paid: {
    tone: 'var(--ok)',
    path: <><circle cx="7" cy="7" r="5.4" /><path d="M4.6 7.2 6.3 8.9 9.5 5.4" /></>,
  },
  awaiting: {
    tone: 'var(--sub)',
    path: <><circle cx="7" cy="7" r="5.4" /><path d="M7 4.3V7l2.2 1.3" /></>,
  },
  tds: {
    tone: 'var(--hold)',
    path: <><path d="M2.6 4.2h8.8v6.4H2.6z" /><path d="M2.6 6.4h8.8" /><path d="M5 8.6h2" /></>,
  },
  gst: {
    tone: 'var(--hold)',
    path: <><path d="M7 2.3 11.6 4.6v3.1c0 2.4-2 3.7-4.6 4.4-2.6-.7-4.6-2-4.6-4.4V4.6z" /></>,
  },
};

function Kpi({ icon, label, value, sub, money = false }: {
  icon: keyof typeof KPI_ICONS; label: string; value: string; sub: string;
  money?: boolean;
}) {
  const meta = KPI_ICONS[icon];
  return (
    <div className="lg-kpi">
      <div className="lg-kpi-head" style={{ color: meta.tone }}>
        <svg width="12" height="12" viewBox="0 0 14 14" fill="none"
          stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"
          strokeLinejoin="round" aria-hidden="true">
          {meta.path}
        </svg>
        <span className="lg-kpi-label">{label}</span>
      </div>
      <div className={'lg-kpi-fig' + (money ? ' money' : '')}>{value}</div>
      <div className="lg-kpi-sub">{sub}</div>
    </div>
  );
}
