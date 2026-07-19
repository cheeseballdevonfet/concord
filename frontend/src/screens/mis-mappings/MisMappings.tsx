// DR-1b: MIS Mappings (spec: docs/mockup-specs/DR-1b-mis-mapping-editor.md) -
// the per-insurer "how to READ an incoming MIS statement" rules as an editable
// config screen. CONFIG ONLY: it moves no money, sends nothing, runs no
// reconciliation. List + read are open to every authenticated role; writes
// mirror the server gate recon.MAPPING_EDIT_ROLES (Operations/Finance/Admin -
// the server re-enforces, a stale UI can never actually write). Archive is
// soft + confirmed (no hard delete, never a silent one-click flip).
import { useCallback, useEffect, useRef, useState } from 'react';
import { api, ApiError } from '../../api/client';
import { useAuth } from '../../api/auth';
import type { InsurerOption, MisMapping } from '../../api/types';
import { SegmentedFilter } from '../rate-grids/SegmentedFilter';
import { G } from '../../lib/glyphs';
import type { CanonicalKey, MappingForm } from './mappingLogic';
import {
  blankForm, formFromMapping, formToWrite, isDirty, saveBlocked,
} from './mappingLogic';
import { MappingTable } from './MappingTable';
import { MappingDrawer } from './MappingDrawer';
import './mis-mappings.css';

type Filter = 'all' | 'active' | 'archived';
type DrawerState = { mode: 'create' } | { mode: 'edit'; id: number };
interface Pending { kind: 'archive' | 'unarchive'; mapping: MisMapping }

export function MisMappings() {
  const { state } = useAuth();
  const role = state.status === 'authed' ? state.user.role : null;
  // UI mirror of recon.MAPPING_EDIT_ROLES (Operations/Finance/Admin); the
  // server re-enforces every write with a LOUD 403.
  const canEdit = role === 'OPERATIONS' || role === 'FINANCE'
    || role === 'ADMIN';

  const [rows, setRows] = useState<MisMapping[] | null>(null);
  const [insurers, setInsurers] = useState<InsurerOption[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [reloadTick, setReloadTick] = useState(0);
  const [filter, setFilter] = useState<Filter>('all');

  // drawer + form PERSIST after close so the body stays rendered through the
  // DetailDrawer slide-OUT animation; drawerOpen alone drives open/close.
  const [drawer, setDrawer] = useState<DrawerState>({ mode: 'create' });
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [form, setForm] = useState<MappingForm | null>(null);
  const [orig, setOrig] = useState<MappingForm | null>(null);
  const [busy, setBusy] = useState(false);
  const [submitAttempted, setSubmitAttempted] = useState(false);
  const [nameError, setNameError] = useState<string | null>(null);
  const [writeError, setWriteError] = useState<string | null>(null);
  const [discardAsk, setDiscardAsk] = useState(false);

  const [pending, setPending] = useState<Pending | null>(null);
  const [modalBusy, setModalBusy] = useState(false);
  const [modalError, setModalError] = useState<string | null>(null);
  const confirmBtn = useRef<HTMLButtonElement>(null);

  const [flash, setFlash] = useState<string | null>(null);
  const flashRef = useRef<HTMLDivElement>(null);

  const reqToken = useRef(0);

  // ---- load (mappings + the insurer master for the picker) ----------------
  const load = useCallback(() => {
    const token = ++reqToken.current;
    Promise.all([api.getReconMappings(), api.getInsurers()])
      .then(([maps, ins]) => {
        if (token !== reqToken.current) return;
        setRows(maps);
        setInsurers(ins);
        setError(null);
      })
      .catch((e) => {
        if (token !== reqToken.current) return;
        setError(e instanceof ApiError ? e.message
          : 'Failed to load the MIS mappings.');
      });
  }, []);
  useEffect(() => { load(); }, [load, reloadTick]);

  const refreshList = useCallback(() => {
    api.getReconMappings().then(setRows)
      .catch(() => { /* keep the stale list; the flash already reported */ });
  }, []);

  // Success flash: focus moves to it so it is announced (role="status").
  useEffect(() => {
    if (flash) flashRef.current?.focus();
  }, [flash]);

  // ---- drawer open / close ------------------------------------------------
  function openCreate() {
    setDrawer({ mode: 'create' });
    setForm(blankForm()); setOrig(blankForm());
    setSubmitAttempted(false); setNameError(null); setWriteError(null);
    setDiscardAsk(false);
    setDrawerOpen(true);
  }
  function openEdit(id: number) {
    const m = (rows ?? []).find((r) => r.id === id);
    if (!m) return;
    setDrawer({ mode: 'edit', id });
    setForm(formFromMapping(m)); setOrig(formFromMapping(m));
    setSubmitAttempted(false); setNameError(null); setWriteError(null);
    setDiscardAsk(false);
    setDrawerOpen(true);
  }
  function closeDrawer() {
    // Keep drawer/form so the body persists through the slide-out.
    setDrawerOpen(false); setDiscardAsk(false); setBusy(false);
  }
  const dirty = form !== null && orig !== null && isDirty(form, orig);
  function requestCancel() {
    // The confirm modal owns Escape while it is up; a mid-save close is
    // refused by DetailDrawer's busy lock before we ever get here.
    if (pending || busy) return;
    if (canEdit && dirty) { setDiscardAsk(true); return; }
    closeDrawer();
  }

  function onField(patch: Partial<MappingForm>) {
    setForm((f) => (f ? { ...f, ...patch } : f));
    if ('name' in patch) setNameError(null);
  }
  function onMapField(key: CanonicalKey, value: string) {
    setForm((f) => (f
      ? { ...f, map: { ...f.map, [key]: value } } : f));
  }

  // ---- save (create / update; never touches is_active) --------------------
  async function save() {
    if (!form || !drawer || busy) return;
    setSubmitAttempted(true);
    if (saveBlocked(form)) return;
    setBusy(true); setWriteError(null); setNameError(null);
    try {
      const body = formToWrite(form);
      const saved = drawer.mode === 'create'
        ? await api.createMisMapping(body)
        : await api.updateMisMapping(drawer.id, body);
      closeDrawer();
      setFlash('Mapping ' + G.quoteSL + saved.name + G.quoteSR + ' saved.');
      refreshList();
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : '';
      if (msg.toLowerCase().includes('already exists')) {
        // Unique-name conflict lands AT the Name field (spec 6.9).
        setNameError('A mapping with that name already exists.');
      } else {
        setWriteError('Could not save this mapping. '
          + (msg ? msg + ' ' : '')
          + 'Your changes are kept ' + G.dash + ' try again.');
      }
      setBusy(false);
      return;
    }
    setBusy(false);
  }

  // ---- archive / un-archive (standalone confirmed flag write) -------------
  function openQuick(id: number, kind: 'archive' | 'unarchive') {
    const m = (rows ?? []).find((r) => r.id === id);
    if (!m) return;
    setPending({ kind, mapping: m });
    setModalError(null);
  }
  function drawerArchiveAction() {
    if (!drawerOpen || drawer.mode !== 'edit') return;
    const m = (rows ?? []).find((r) => r.id === drawer.id);
    if (!m) return;
    openQuick(m.id, m.is_active ? 'archive' : 'unarchive');
  }
  function cancelModal() {
    if (modalBusy) return;
    setPending(null); setModalError(null);
  }
  async function confirmModal() {
    if (!pending || modalBusy) return;
    setModalBusy(true); setModalError(null);
    try {
      const updated = await api.updateMisMapping(
        pending.mapping.id, { is_active: pending.kind === 'unarchive' });
      setPending(null);
      if (drawerOpen && drawer.mode === 'edit'
        && drawer.id === pending.mapping.id) closeDrawer();
      setFlash('Mapping ' + G.quoteSL + updated.name + G.quoteSR
        + (pending.kind === 'archive' ? ' archived.' : ' restored.'));
      refreshList();
    } catch (e) {
      const msg = e instanceof ApiError ? e.message : '';
      setModalError('Could not '
        + (pending.kind === 'archive' ? 'archive' : 'restore')
        + ' this mapping. ' + (msg ? msg + ' ' : '') + 'Try again.');
    } finally {
      setModalBusy(false);
    }
  }

  // Modal focus management (Users.tsx pattern): focus Confirm on open, trap
  // Tab, Escape cancels (refused mid-write).
  useEffect(() => {
    if (!pending) return;
    confirmBtn.current?.focus();
    function onKey(e: KeyboardEvent) {
      if (e.key === 'Escape') { e.stopPropagation(); cancelModal(); return; }
      if (e.key !== 'Tab') return;
      const modal = document.querySelector('.mm-modal');
      if (!modal) return;
      const focusables = modal.querySelectorAll<HTMLElement>(
        'button:not([disabled]), [href], input, select, textarea, '
        + '[tabindex]:not([tabindex="-1"])');
      if (focusables.length === 0) return;
      const first = focusables[0];
      const last = focusables[focusables.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault(); last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault(); first.focus();
      }
    }
    // Capture phase so the modal's Escape wins over the drawer's handler.
    document.addEventListener('keydown', onKey, true);
    return () => document.removeEventListener('keydown', onKey, true);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pending, modalBusy]);

  // ---- derived list state -------------------------------------------------
  const counts = {
    all: rows?.length ?? 0,
    active: rows?.filter((m) => m.is_active).length ?? 0,
    archived: rows?.filter((m) => !m.is_active).length ?? 0,
  };
  const visible = (rows ?? []).filter((m) => filter === 'all'
    || (filter === 'active' ? m.is_active : !m.is_active));
  const loading = rows === null && !error;
  const showNew = canEdit && !loading && !error;
  const drawerMapping = drawer.mode === 'edit'
    ? (rows ?? []).find((r) => r.id === drawer.id) ?? null
    : null;

  return (
    <div className="mm-screen">
      {/* header */}
      <div className="mm-head">
        <div className="mm-head-titles">
          <div className="mm-head-title">MIS Mappings</div>
          <div className="mm-head-sub">
            Per-insurer rules for reading incoming MIS statements.
          </div>
        </div>
        {showNew ? (
          <button
            type="button"
            className="btn btn-primary"
            onClick={openCreate}
          >
            + New mapping
          </button>
        ) : null}
      </div>

      {/* filter bar + flash slot */}
      <div className="mm-toolbar">
        <SegmentedFilter
          segments={[
            { key: 'all', label: 'All', count: counts.all },
            { key: 'active', label: 'Active', count: counts.active },
            { key: 'archived', label: 'Archived', count: counts.archived },
          ]}
          active={filter}
          onChange={(k) => setFilter(k as Filter)}
          label="Filter mappings by status"
          segWidth={118}
        />
      </div>
      {flash ? (
        <div
          className="mm-flash"
          role="status"
          tabIndex={-1}
          ref={flashRef}
        >
          <span className="mm-flash-glyph" aria-hidden="true">{G.check}</span>
          <span className="mm-flash-text">{flash}</span>
          <button
            type="button"
            className="mm-flash-dismiss"
            aria-label="Dismiss notice"
            onClick={() => setFlash(null)}
          >
            {G.times}
          </button>
        </div>
      ) : null}

      {/* body: error / loading / empty / filtered-empty / table */}
      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load mappings</div>
          <div className="state-text">
            {error} Check that the backend is running, then retry.
            <div className="mm-state-action">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => { setRows(null); setError(null);
                  setReloadTick((t) => t + 1); }}
              >
                Retry
              </button>
            </div>
          </div>
        </div>
      ) : loading ? (
        <div className="mm-skeletons" aria-busy="true" aria-label="Loading">
          {[0, 1, 2, 3, 4].map((i) => (
            <div
              key={i}
              className="skeleton mm-skeleton-row"
              style={{ animationDelay: (i * 0.1) + 's' }}
            />
          ))}
        </div>
      ) : counts.all === 0 ? (
        <div className="state">
          <div className="state-title">No MIS mappings yet</div>
          <div className="state-text">
            Define once how to read each insurer&apos;s MIS statement
            {G.dash} the mapping is reused every cycle at import.
            {canEdit ? (
              <div className="mm-state-action">
                <button
                  type="button"
                  className="btn btn-primary"
                  onClick={openCreate}
                >
                  + New mapping
                </button>
              </div>
            ) : null}
          </div>
        </div>
      ) : visible.length === 0 ? (
        <div className="state">
          <div className="state-title">
            {filter === 'archived' ? 'No archived mappings'
              : 'No active mappings'}
          </div>
          <div className="state-text">
            {filter === 'archived'
              ? 'Nothing here is archived. Archived mappings are hidden '
                + 'from the import picker until restored.'
              : 'Nothing here is active. Restore an archived mapping to '
                + 'use it at import again.'}
            <div className="mm-state-action">
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => setFilter('all')}
              >
                Show all mappings
              </button>
            </div>
          </div>
        </div>
      ) : (
        <MappingTable
          rows={visible}
          canEdit={canEdit}
          onOpen={openEdit}
          onQuick={openQuick}
        />
      )}

      {/* editor drawer */}
      <MappingDrawer
        open={drawerOpen}
        mode={drawer.mode}
        canEdit={canEdit}
        mapping={drawerMapping}
        form={form}
        insurers={insurers}
        busy={busy}
        nameError={nameError}
        writeError={writeError}
        submitAttempted={submitAttempted}
        discardAsk={discardAsk}
        dirty={dirty}
        onField={onField}
        onMapField={onMapField}
        onSave={save}
        onCancel={requestCancel}
        onArchiveAction={drawerArchiveAction}
        onKeepEditing={() => setDiscardAsk(false)}
        onDiscard={closeDrawer}
      />

      {/* archive / un-archive confirm modal */}
      {pending ? (
        <ConfirmDialog
          pending={pending}
          submitting={modalBusy}
          error={modalError}
          confirmRef={confirmBtn}
          onCancel={cancelModal}
          onConfirm={confirmModal}
        />
      ) : null}
    </div>
  );
}

// The role-gated action confirm (the Users/CalcConfig ConfirmDialog shape):
// title + from -> to diff + a warning that reads LOUDER for archiving + an
// inline error slot; never dismissable mid-write.
function ConfirmDialog({
  pending, submitting, error, confirmRef, onCancel, onConfirm,
}: {
  pending: Pending;
  submitting: boolean;
  error: string | null;
  confirmRef: React.RefObject<HTMLButtonElement>;
  onCancel: () => void;
  onConfirm: () => void;
}) {
  const archiving = pending.kind === 'archive';
  const title = archiving ? 'Archive this mapping?'
    : 'Restore this mapping?';
  return (
    <div
      className="mm-modal-backdrop"
      role="presentation"
      onClick={onCancel}
    >
      <div
        className="mm-modal"
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(e) => e.stopPropagation()}
      >
        <div className="mm-modal-title">{title}</div>
        <div className="mm-modal-name">{pending.mapping.name}</div>
        <div className="mm-diff">
          <div className="mm-diff-box">
            <div className="mm-diff-lab">from</div>
            <div className="mm-diff-val before">
              {archiving ? 'Active' : 'Archived'}
            </div>
          </div>
          <span className="mm-diff-arrow" aria-hidden="true">{G.arrow}</span>
          <div className="mm-diff-box">
            <div className="mm-diff-lab">to</div>
            <div className="mm-diff-val">
              {archiving ? 'Archived' : 'Active'}
            </div>
          </div>
        </div>
        <div className={'mm-modal-warn' + (archiving ? ' loud' : '')}>
          <span aria-hidden="true">
            {archiving ? G.doubleBar : G.check}
          </span>{' '}
          {archiving
            ? 'Archived mappings are hidden from the import picker and '
              + 'cannot be selected for a new reconciliation until restored.'
            : 'This mapping becomes selectable in the import picker again.'}
        </div>
        {error ? (
          <div className="mm-modal-error" role="alert">
            <span aria-hidden="true">{G.triangle}</span> {error}
          </div>
        ) : null}
        <div className="mm-modal-actions">
          <button
            type="button"
            className="btn btn-secondary mm-btn-sm"
            onClick={onCancel}
            disabled={submitting}
          >
            Cancel
          </button>
          <button
            ref={confirmRef}
            type="button"
            className={'btn mm-btn-sm ' + (archiving
              ? 'btn-secondary mm-btn-danger' : 'btn-primary')}
            onClick={onConfirm}
            disabled={submitting}
          >
            {submitting ? 'Applying...'
              : archiving ? 'Archive mapping' : 'Restore mapping'}
          </button>
        </div>
      </div>
    </div>
  );
}
