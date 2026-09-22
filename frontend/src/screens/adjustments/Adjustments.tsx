// ADJ-1: Partner Adjustments (spec: docs/mockup-specs/ADJ-1-partner-
// adjustments.md; the received mockup: ADJ-1-partner-adjustments.mockup.html).
// An amount owed to a partner that belongs to NO policy row in the month - a
// reward on an earlier policy, a correction, a top-up agreed after the fact.
// Each one is an entry: partner, kind, amount, reason, optional policy,
// signed through the same chain as every commission figure and printed as
// its own line on the advice (once build note 4 lands; until then release
// refuses itself, and the drawer says so).
//
// Three things to hold onto: the UI COMPUTES no money (GST / TDS / net are
// derived by the server at save and formatted here); every write control
// mirrors the server's `actions` / `can_raise` / `can_archive` and the
// server re-enforces each with a LOUD 403 / 400 shown verbatim; nothing
// here sends anything or settles anything (settlement is the Ledger).
//
// Cycle-scoped through the top bar's cycle (the Ledger precedent - there is
// no in-page month picker; the mockup drew one, recorded as a divergence).
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import { useAuth } from '../../api/auth';
import { api, ApiError } from '../../api/client';
import type {
  AdjustmentDetail, AdjustmentDraftBody, AdjustmentIndex, AdjustmentRow,
  AdjustmentStatus, PartnerRow,
} from '../../api/types';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { formatMoney, monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';
import { AdjustmentsTable } from './AdjustmentsTable';
import { PartnerRequests } from './PartnerRequests';
import { AdjustmentDrawer } from './AdjustmentDrawer';
import { AdjustmentDialog } from './AdjustmentDialog';
import {
  ApproveConfirm, ArchiveConfirm, DiscardConfirm, RejectConfirm, SubmitConfirm,
} from './AdjustmentConfirms';
import {
  DraftForm, EMPTY_DRAFT, EMPTY_FILTERS, RowFilters, StatusFilter, adjStatusMeta,
  changedFields, entryRef, filterSummary, filtersActive, formFromRow,
  normalizeGross, visibleRows,
} from './adjustmentsLogic';
import './adjustments.css';

interface Flash { kind: 'ok' | 'bad' | 'next'; text: string; detail?: string }
type Confirm = null | 'submit' | 'approve' | 'reject' | 'archive';
type Dialog = null | { mode: 'create' | 'edit'; initial: DraftForm; editing: AdjustmentRow | null };

const STRIP: Array<{ key: 'DRAFT' | 'IN_CHAIN' | 'RELEASED' | 'REJECTED'; label: string }> = [
  { key: 'DRAFT', label: 'DRAFT' },
  { key: 'IN_CHAIN', label: 'IN CHAIN' },
  { key: 'RELEASED', label: 'RELEASED' },
  { key: 'REJECTED', label: 'REJECTED' },
];

const SEGMENTS: Array<{ key: StatusFilter; label: string }> = [
  { key: 'all', label: 'All' },
  { key: 'DRAFT', label: 'Draft' },
  { key: 'IN_CHAIN', label: 'In chain' },
  { key: 'RELEASED', label: 'Released' },
  { key: 'REJECTED', label: 'Rejected' },
];

export function Adjustments() {
  const { cycle } = useOutletContext<ShellContext>();
  const { state } = useAuth();
  const myUserId = state.status === 'authed' ? state.user.id : null;

  const [index, setIndex] = useState<AdjustmentIndex | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [filters, setFilters] = useState<RowFilters>(EMPTY_FILTERS);
  const [flash, setFlash] = useState<Flash | null>(null);
  const flashRef = useRef<HTMLDivElement>(null);

  const [partners, setPartners] = useState<PartnerRow[] | null>(null);
  const [partnersError, setPartnersError] = useState<string | null>(null);

  // The drawer row PERSISTS after close so the body stays rendered through
  // the slide-out (the Ledger precedent); the detail (timeline + actions) is
  // fetched per open and re-read after every write.
  const [drawerRow, setDrawerRow] = useState<AdjustmentRow | null>(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [detail, setDetail] = useState<AdjustmentDetail | null>(null);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState<string | null>(null);

  const [dialog, setDialog] = useState<Dialog>(null);
  const [dialogDirty, setDialogDirty] = useState(false);
  const [discardAsk, setDiscardAsk] = useState(false);
  const [confirm, setConfirm] = useState<Confirm>(null);
  const [busy, setBusy] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);

  const reqToken = useRef(0);
  const detailToken = useRef(0);

  // ---- load (re-loads whenever the top-bar cycle changes) -----------------
  const load = useCallback(() => {
    const token = ++reqToken.current;
    api.getAdjustments(cycle)
      .then((resp) => {
        if (token !== reqToken.current) return;
        setIndex(resp);
        setError(null);
      })
      .catch((e) => {
        if (token !== reqToken.current) return;
        setError(e instanceof ApiError
          ? (e.status ? 'The server returned ' + e.status + ' ' + G.dash + ' ' : '')
            + e.message
          : 'Failed to load the adjustments.');
      });
  }, [cycle]);
  useEffect(() => { load(); }, [load, reloadTick]);

  // The partner master, once - the dialog's select and the filter's select.
  useEffect(() => {
    let alive = true;
    api.getPartners()
      .then((rows) => { if (alive) { setPartners(rows); setPartnersError(null); } })
      .catch((e) => {
        if (alive) {
          setPartners(null);
          setPartnersError(e instanceof ApiError ? e.message
            : 'The partner master could not be loaded.');
        }
      });
    return () => { alive = false; };
  }, [reloadTick]);

  // A cycle change closes the old cycle's drawer and dialogs; the FILTERS
  // persist (spec section 8: "Cycle change reloads the strip and the table;
  // filters persist").
  useEffect(() => {
    setDrawerOpen(false);
    setDialog(null);
    setConfirm(null);
  }, [cycle]);

  useEffect(() => { if (flash) flashRef.current?.focus(); }, [flash]);

  // ---- the drawer's detail ----------------------------------------------
  const openRow = useCallback((row: AdjustmentRow) => {
    setDrawerRow(row);
    setDrawerOpen(true);
    setDetailError(null);
    setDetailLoading(true);
    const token = ++detailToken.current;
    api.getAdjustment(row.id)
      .then((d) => {
        if (token !== detailToken.current) return;
        setDetail(d);
        setDrawerRow(d);
        setDetailLoading(false);
      })
      .catch((e) => {
        if (token !== detailToken.current) return;
        setDetailLoading(false);
        setDetailError(e instanceof ApiError ? e.message : 'The entry could not be loaded.');
      });
  }, []);

  /** Every write returns the refreshed DETAIL: the table row, the drawer and
   *  the strip re-render from THAT (the server's state), never from a
   *  locally patched guess; the strip totals are re-read. */
  function applyDetail(d: AdjustmentDetail) {
    setIndex((cur) => {
      if (cur === null) return cur;
      const present = cur.rows.some((r) => r.id === d.id);
      return {
        ...cur,
        rows: present ? cur.rows.map((r) => (r.id === d.id ? d : r)) : [d, ...cur.rows],
      };
    });
    setDetail(d);
    setDrawerRow(d);
    setReloadTick((t) => t + 1);
  }

  async function runWrite(
    label: string, call: () => Promise<AdjustmentDetail>,
    done: (d: AdjustmentDetail) => Flash, closeDialog: boolean,
  ) {
    if (busy) return;
    setBusy(true);
    setModalError(null);
    try {
      const d = await call();
      if (closeDialog) { setDialog(null); setDialogDirty(false); }
      setConfirm(null);
      applyDetail(d);
      setFlash(done(d));
    } catch (e) {
      // A DOMAIN refusal (400) or a gate (403) stays in the modal in the
      // server's own words so the operator can fix the field; anything else
      // closes to a LOUD flash. Nothing changed either way.
      const detailText = e instanceof ApiError ? e.message
        : 'The server could not be reached.';
      const inModal = e instanceof ApiError && (e.status === 400 || e.status === 403);
      if (inModal) {
        setModalError(detailText);
      } else {
        setDialog(null);
        setConfirm(null);
        setFlash({ kind: 'bad', text: label + ' was refused. Nothing changed.',
          detail: detailText });
      }
    } finally {
      setBusy(false);
    }
  }

  // ---- the acts -----------------------------------------------------------
  function saveDraft(form: DraftForm) {
    if (dialog === null) return;
    if (dialog.mode === 'create' || dialog.editing === null) {
      const body: AdjustmentDraftBody = {
        partner_id: parseInt(form.partner_id, 10),
        cycle_month: cycle,
        kind: form.kind as AdjustmentDraftBody['kind'],
        gross_amount: normalizeGross(form.gross_amount),
        reason: form.reason.trim(),
        linked_policy_no: form.linked_policy_no.trim(),
        evidence_ref: form.evidence_ref.trim(),
      };
      void runWrite('The draft', () => api.createAdjustment(body), (d) => {
        setDrawerOpen(true);
        return { kind: 'ok', text: 'Draft saved ' + G.dash + ' ' + entryRef(d)
          + ' ' + G.middot + ' ' + d.partner.name + ' ' + G.middot + ' '
          + formatMoney(d.net_payable) + ' net.',
        detail: 'Submitting to the chain is its own confirmed step.' };
      }, true);
      return;
    }
    const editing = dialog.editing;
    const changed = changedFields(form, editing);
    const body: Partial<AdjustmentDraftBody> = {};
    if (changed.partner_id !== undefined) body.partner_id = parseInt(changed.partner_id, 10);
    if (changed.kind !== undefined) body.kind = changed.kind as AdjustmentDraftBody['kind'];
    if (changed.gross_amount !== undefined) body.gross_amount = changed.gross_amount;
    if (changed.reason !== undefined) body.reason = changed.reason;
    if (changed.linked_policy_no !== undefined) body.linked_policy_no = changed.linked_policy_no;
    if (changed.evidence_ref !== undefined) body.evidence_ref = changed.evidence_ref;
    if (Object.keys(body).length === 0) { setDialog(null); setDialogDirty(false); return; }
    void runWrite('The edit', () => api.updateAdjustment(editing.id, body), (d) => ({
      kind: 'ok', text: 'Draft updated ' + G.dash + ' ' + entryRef(d) + ' ' + G.middot
        + ' ' + formatMoney(d.net_payable) + ' net.',
      detail: 'The figures were re-derived from the new gross.',
    }), true);
  }

  function doSubmit(note: string) {
    if (!detail) return;
    void runWrite('The submission', () => api.submitAdjustment(detail.id, note ? { note } : {}),
      (d) => ({ kind: 'next',
        text: 'Submitted ' + G.dash + ' now awaiting ' + (d.next ? d.next.step_label : 'Review'),
        detail: entryRef(d) + ' ' + G.middot + ' your Operations check is recorded against your name.' }),
      false);
  }

  function doApprove(note: string) {
    if (!detail) return;
    void runWrite('The approval',
      () => api.decideAdjustment(detail.id, note ? { decision: 'APPROVE', note } : { decision: 'APPROVE' }),
      (d) => (d.status === 'RELEASED'
        ? { kind: 'ok', text: 'Released ' + G.dash + ' ' + entryRef(d) + ' ' + G.middot + ' '
            + d.partner.name + ' ' + G.middot + ' ' + formatMoney(d.net_payable) + '.',
          detail: 'The drawer and the list are re-read from the server.' }
        : { kind: 'ok', text: 'Approved ' + G.dash + ' now awaiting '
            + (d.next ? d.next.step_label : 'the next step'),
          detail: entryRef(d) + ' ' + G.middot + ' ' + d.partner.name + ' ' + G.middot + ' '
            + formatMoney(d.net_payable) + '. The drawer and the list are re-read from the server.' }),
      false);
  }

  function doReject(note: string) {
    if (!detail) return;
    void runWrite('The rejection',
      () => api.decideAdjustment(detail.id, { decision: 'REJECT', note }),
      (d) => ({ kind: 'bad', text: 'Rejected ' + G.dash + ' the entry stops here',
        detail: 'The note you wrote is shown to '
          + (d.raised_by ? d.raised_by.username : 'the raiser') + ' in the drawer.' }),
      false);
  }

  function doArchive() {
    if (!detail) return;
    void runWrite('The archive', () => api.archiveAdjustment(detail.id),
      (d) => ({ kind: 'ok', text: 'Archived ' + G.dash + ' ' + entryRef(d)
        + ' now shows under All alone.' }), false);
  }

  function openCreate(prefill: DraftForm = EMPTY_DRAFT) {
    setModalError(null);
    setDialogDirty(false);
    setDialog({ mode: 'create', initial: prefill, editing: null });
  }

  function openEdit() {
    if (!detail) return;
    setModalError(null);
    setDialogDirty(false);
    setDialog({ mode: 'edit', initial: formFromRow(detail), editing: detail });
  }

  function raiseAgain() {
    if (!detail) return;
    setDrawerOpen(false);
    openCreate(formFromRow(detail));
  }

  const cancelDialog = useCallback(() => {
    if (busy) return;
    if (dialogDirty) { setDiscardAsk(true); return; }
    setDialog(null);
  }, [busy, dialogDirty]);

  function openConfirm(which: Confirm) {
    setModalError(null);
    setConfirm(which);
  }

  // ---- derived -----------------------------------------------------------
  const loading = index === null && error === null;
  const rows = useMemo(() => index?.rows ?? [], [index]);
  const canRaise = index?.can_raise ?? false;
  const cycleLabel = monthLabel(cycle + '-01');
  const kinds = index?.kinds ?? [];
  const statusLabel = (s: AdjustmentStatus): string =>
    rows.find((r) => r.status === s)?.status_label ?? SEGMENTS.find((x) => x.key === s)?.label ?? s;
  const partnerName = (id: number): string =>
    partners?.find((p) => p.id === id)?.name ?? rows.find((r) => r.partner.id === id)?.partner.name ?? String(id);
  const visible = visibleRows(rows, filters, myUserId);
  const active = filtersActive(filters);
  const counts = useMemo(() => {
    const c: Record<string, number> = { all: rows.length };
    for (const s of SEGMENTS) if (s.key !== 'all') c[s.key] = rows.filter((r) => r.status === s.key).length;
    return c;
  }, [rows]);

  return (
    <div className="adj-screen">
      {index && !canRaise ? (
        <div className="adj-banner" role="note">
          <span className="adj-banner-dot" aria-hidden="true">{G.bullet}</span>
          <span><strong>Read-only</strong> {G.dash} your role can view adjustments
            but not raise or sign them.</span>
        </div>
      ) : null}

      <div className="adj-head">
        <div>
          <div className="adj-head-title">Partner Adjustments</div>
          <div className="adj-head-sub">
            Amounts owed to a partner that belong to no policy row {G.dash} each
            one signed, each one printed with its reason.
          </div>
        </div>
        <div className="adj-head-actions">
          <span className="adj-head-cycle">Cycle {G.middot} <strong>{cycleLabel}</strong></span>
          {canRaise ? (
            <button type="button" className="btn btn-primary" id="adj-new"
              disabled={loading} onClick={() => openCreate()}>
              <span aria-hidden="true">{G.plus}</span> New adjustment
            </button>
          ) : null}
        </div>
      </div>

      {flash ? (
        <div className={'adj-flash' + (flash.kind === 'bad' ? ' bad' : flash.kind === 'next' ? ' next' : '')}
          role="status" tabIndex={-1} ref={flashRef}>
          <span className="adj-flash-glyph" aria-hidden="true">
            {flash.kind === 'bad' ? G.times : flash.kind === 'next' ? G.arrow : G.check}
          </span>
          <span className="adj-flash-text">
            {flash.text}
            {flash.detail ? <span className="adj-flash-detail">{flash.detail}</span> : null}
          </span>
          <button type="button" className="adj-flash-dismiss" aria-label="Dismiss notice"
            onClick={() => setFlash(null)}>{G.times}</button>
        </div>
      ) : null}

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load adjustments</div>
          <div className="state-text">
            {error}
            <div className="adj-state-sub">
              Nothing is shown rather than something wrong. The strip figures
              are withheld, not zeroed.
            </div>
            <div className="adj-state-action">
              <button type="button" className="btn btn-secondary"
                onClick={() => { setIndex(null); setError(null); setReloadTick((t) => t + 1); }}>
                Retry
              </button>
            </div>
          </div>
        </div>
      ) : loading ? (
        <div aria-busy="true" aria-label="Loading adjustments">
          <div className="adj-strip">
            {STRIP.map((c) => (
              <div key={c.key} className="adj-tile is-skel">
                <div className="adj-tile-lab">{c.label}</div>
                <div className="skeleton adj-skel-fig" />
              </div>
            ))}
          </div>
          {[0, 1, 2, 3, 4, 5, 6, 7].map((i) => (
            <div key={i} className="skeleton adj-skel-row" style={{ animationDelay: (i * 0.08) + 's' }} />
          ))}
        </div>
      ) : index ? (
        <>
          <div className="adj-strip">
            {STRIP.map((c) => {
              const cell = index.summary[c.key];
              const meta = adjStatusMeta(c.key);
              return (
                <div key={c.key} className="adj-tile">
                  <div className="adj-tile-lab" style={{ color: meta.fg }}>
                    <span aria-hidden="true">{meta.glyph}</span> {c.label}
                  </div>
                  <div className="adj-tile-fig">{cell ? cell.count : 0}</div>
                  <div className="adj-tile-sub">
                    {cell && cell.count > 0 ? formatMoney(cell.net_payable) : 'none'}
                  </div>
                </div>
              );
            })}
          </div>

          {rows.length === 0 ? (
            <div className="state">
              <div className="state-title">No adjustments in {cycleLabel}</div>
              <div className="state-text">
                Nothing has been raised for this cycle.
                {canRaise ? (
                  <>
                    {' '}An adjustment is for an amount that belongs to no policy
                    row {G.dash} a reward, a correction, a top-up agreed after the fact.
                    <div className="adj-state-action">
                      <button type="button" className="btn btn-primary" onClick={() => openCreate()}>
                        <span aria-hidden="true">{G.plus}</span> New adjustment
                      </button>
                    </div>
                  </>
                ) : null}
              </div>
            </div>
          ) : (
            <>
              <div className="adj-toolbar">
                <SegmentedFilter
                  segments={SEGMENTS.map((s) => ({ key: s.key, label: s.label, count: counts[s.key] ?? 0 }))}
                  active={filters.status}
                  onChange={(k) => setFilters((f) => ({ ...f, status: k as StatusFilter }))}
                  label="Filter entries by status"
                  segWidth={92}
                />
                <label className="adj-select-wrap">
                  <span className="sr-only">Partner</span>
                  <select className="adj-select" value={filters.partnerId ?? ''}
                    onChange={(e) => setFilters((f) => ({
                      ...f, partnerId: e.target.value ? parseInt(e.target.value, 10) : null }))}>
                    <option value="">All partners</option>
                    {(partners ?? []).map((p) => (
                      <option key={p.id} value={String(p.id)}>{p.name}</option>
                    ))}
                  </select>
                </label>
                <label className="adj-search-wrap">
                  <span className="sr-only">Search</span>
                  <input className="adj-search" type="search" value={filters.q}
                    placeholder="Partner, reason or policy no."
                    onChange={(e) => setFilters((f) => ({ ...f, q: e.target.value }))} />
                </label>
                <label className="adj-switch">
                  <input type="checkbox" role="switch" checked={filters.mine}
                    aria-checked={filters.mine}
                    onChange={(e) => setFilters((f) => ({ ...f, mine: e.target.checked }))} />
                  <span>Mine</span>
                </label>
                {active ? (
                  <button type="button" className="adj-clear" onClick={() => setFilters(EMPTY_FILTERS)}>
                    Clear filters
                  </button>
                ) : null}
              </div>

              {visible.length === 0 ? (
                <div className="state">
                  <div className="state-title">No entries match</div>
                  <div className="state-text">
                    {cycleLabel} has entries, but none under these filters.
                    <ul className="adj-filter-list">
                      {filterSummary(filters, statusLabel, partnerName).map((t) => (
                        <li key={t}>{t}</li>
                      ))}
                    </ul>
                    <div className="adj-state-action">
                      <button type="button" className="btn btn-secondary"
                        onClick={() => setFilters(EMPTY_FILTERS)}>
                        Clear filters
                      </button>
                    </div>
                  </div>
                </div>
              ) : (
                <AdjustmentsTable
                  rows={visible}
                  total={rows.length}
                  filtered={active}
                  readOnly={!canRaise}
                  onOpen={openRow}
                />
              )}
            </>
          )}
        </>
      ) : null}

      {/* PARTNER-PORTAL-1: the partner-request queue (renders only when
          requests exist; the answer typed here is read verbatim on the
          portal). */}
      <PartnerRequests />

      <AdjustmentDrawer
        open={drawerOpen}
        row={drawerRow}
        detail={detail}
        loading={detailLoading}
        error={detailError}
        busy={busy}
        stacked={dialog !== null || confirm !== null}
        myUserId={myUserId}
        onClose={() => setDrawerOpen(false)}
        onEdit={openEdit}
        onSubmit={() => openConfirm('submit')}
        onApprove={() => openConfirm('approve')}
        onReject={() => openConfirm('reject')}
        onArchive={() => openConfirm('archive')}
        onRaiseAgain={raiseAgain}
      />

      {dialog ? (
        <AdjustmentDialog
          mode={dialog.mode}
          initial={dialog.initial}
          editing={dialog.editing}
          partners={partners}
          partnersError={partnersError}
          kinds={kinds}
          busy={busy}
          error={modalError}
          onCancel={cancelDialog}
          onSubmit={saveDraft}
          onDirty={setDialogDirty}
        />
      ) : null}
      {discardAsk ? (
        <DiscardConfirm
          onKeep={() => setDiscardAsk(false)}
          onDiscard={() => { setDiscardAsk(false); setDialog(null); setDialogDirty(false); }}
        />
      ) : null}

      {confirm === 'submit' && detail ? (
        <SubmitConfirm detail={detail} busy={busy} error={modalError}
          onCancel={() => { if (!busy) setConfirm(null); }} onConfirm={doSubmit} />
      ) : null}
      {confirm === 'approve' && detail ? (
        <ApproveConfirm detail={detail} busy={busy} error={modalError}
          onCancel={() => { if (!busy) setConfirm(null); }} onConfirm={doApprove} />
      ) : null}
      {confirm === 'reject' && detail ? (
        <RejectConfirm detail={detail} busy={busy} error={modalError}
          onCancel={() => { if (!busy) setConfirm(null); }} onConfirm={doReject} />
      ) : null}
      {confirm === 'archive' && detail ? (
        <ArchiveConfirm detail={detail} busy={busy} error={modalError}
          onCancel={() => { if (!busy) setConfirm(null); }} onConfirm={doArchive} />
      ) : null}
    </div>
  );
}
