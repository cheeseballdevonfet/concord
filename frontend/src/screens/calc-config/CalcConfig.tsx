import { useCallback, useEffect, useRef, useState } from 'react';
import { useOutletContext } from 'react-router-dom';
import type { ShellContext } from '../../shell/AppShell';
import type {
  CalcConfigGroup, CalcConfigHistory, ConfigEngineStatus,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { MotorMatrix } from '../../components/MotorMatrix';
import { DocumentsSection, ThresholdsSection } from './ConfigSections';
import { versionChip } from './configSectionLogic';
import { G } from '../../lib/glyphs';
import { formatPercent, monthLabel } from '../../lib/format';
import { cycleLabelLong } from '../../lib/cycles';
import './calc-config.css';

// Calculation Config screen (spec screen 14). The ONE screen that edits DATA the
// payout engine reads (config, not code) - so money-sensitivity is LOUD: an
// engine-read badge per rule, and a two-step (form -> confirm) gate before any
// value is appended. Append-only + audited server-side; the engine is never
// touched. Cycle-scoped (like Dashboard/Payout): the "current" version + the
// resolved snapshot are the values the engine resolves for the picked cycle.

const SHORT_KEY: Record<string, string> = {
  GST_PCT: 'GST', TDS_PCT: 'TDS', TIER_PCT: 'Partner tier',
  RENEWAL_HOLD_PCT: 'Renewal hold',
};
function groupTitle(g: CalcConfigGroup): string {
  const base = SHORT_KEY[g.key] ?? g.key_label;
  return g.qualifier ? `${base} ${G.middot} ${g.qualifier_label}` : base;
}
function currentValue(g: CalcConfigGroup): string | null {
  return g.versions.find((v) => v.is_current)?.value ?? null;
}
const groupId = (g: CalcConfigGroup) => `${g.key}::${g.qualifier}`;

const STATUS_META: Record<ConfigEngineStatus, { label: string; cls: string }> = {
  read: { label: 'Engine: live', cls: 'live' },
  // E7: consumed by the PAYOUT layer (the 50/50 hold at batch generation) -
  // honestly NOT 'Engine: live' (the frozen engine resolves, never reads it).
  read_payout: { label: 'Payout layer: live', cls: 'live' },
  resolved_unused: { label: 'Engine: not yet used', cls: 'pending' },
  retired: { label: 'Engine: retired', cls: 'retired' },
};

// value must be non-negative with at most 2 decimal places (mirrors the server
// GAP-S1e gate; the server re-enforces and surfaces a LOUD 400 regardless).
const VALUE_RE = /^\d+(\.\d{1,2})?$/;

interface Pending {
  group: CalcConfigGroup;
  value: string;
  month: string;   // YYYY-MM
  note: string;
  before: string | null;
}

export function CalcConfig() {
  const { cycle } = useOutletContext<ShellContext>();
  const [data, setData] = useState<CalcConfigHistory | null>(null);
  const [error, setError] = useState<string | null>(null);
  const reqToken = useRef(0);

  // Which group's append form is open + its fields.
  const [editingId, setEditingId] = useState<string | null>(null);
  const [formValue, setFormValue] = useState('');
  const [formMonth, setFormMonth] = useState('');
  const [formNote, setFormNote] = useState('');

  // The confirm-dialog payload (null = closed) + submit state.
  const [pending, setPending] = useState<Pending | null>(null);
  const [submitting, setSubmitting] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const confirmBtn = useRef<HTMLButtonElement>(null);

  const load = useCallback((c: string) => {
    const token = ++reqToken.current;
    api.getConfigHistory(c)
      .then((d) => { if (token === reqToken.current) { setData(d); setError(null); } })
      .catch((e) => {
        if (token !== reqToken.current) return;
        setError(e instanceof ApiError ? e.message
          : 'Failed to load the calculation config.');
      });
  }, []);

  useEffect(() => {
    setData(null); setError(null); setEditingId(null); setPending(null);
    load(cycle);
  }, [cycle, load]);

  // Focus the confirm button + wire ESC when the dialog opens.
  useEffect(() => {
    if (!pending) return undefined;
    confirmBtn.current?.focus();
    const onKey = (e: KeyboardEvent) => {
      // Dismissing the dialog abandons the change, so clear any failed-append
      // error too - it must not leak onto the still-open inline form.
      if (e.key === 'Escape' && !submitting) { setPending(null); setSubmitError(null); }
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [pending, submitting]);

  const canEdit = data?.can_edit ?? false;

  function openForm(g: CalcConfigGroup) {
    setEditingId(groupId(g));
    setFormValue(''); setFormMonth(cycle); setFormNote(''); setSubmitError(null);
  }
  function closeForm() { setEditingId(null); setSubmitError(null); }

  function review(g: CalcConfigGroup) {
    const value = formValue.trim();
    if (!VALUE_RE.test(value) || !formMonth) return;
    setSubmitError(null);
    setPending({ group: g, value, month: formMonth, note: formNote.trim(),
      before: currentValue(g) });
  }

  async function confirmAppend() {
    if (!pending || submitting) return;
    setSubmitting(true); setSubmitError(null);
    try {
      const refreshed = await api.appendConfig({
        key: pending.group.key,
        qualifier: pending.group.qualifier,
        value: pending.value,
        effective_month: pending.month + '-01',
        note: pending.note,
      }, cycle);
      setData(refreshed); setPending(null); setEditingId(null);
    } catch (e) {
      setSubmitError(e instanceof ApiError ? e.message
        : 'Could not apply the change. Try again.');
    } finally { setSubmitting(false); }
  }

  const writable = data ? data.groups.filter((g) => g.writable) : [];
  const retained = data ? data.groups.filter((g) => !g.writable) : [];

  return (
    <div className="cc-screen">
      <Head cycle={cycle} />

      <div className="cc-banner">
        <span className="cc-banner-glyph" aria-hidden="true">{G.doubleBar}</span>
        <div>
          <div className="cc-banner-title">These values move real money</div>
          <div className="cc-banner-text">
            The commission engine reads GST and TDS from here, and the payout
            layer reads the renewal-hold % (config, not code). Every change is
            append-only and audited {G.middot} you add a NEW effective-dated
            version, never overwrite history. Post sign-off, changing a
            blessed rate in production is a finance sign-off event.
          </div>
        </div>
      </div>

      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">Could not load the calculation config</div>
          <div className="state-text">
            {error}
            <div className="cc-state-action">
              <button type="button" className="btn btn-secondary cc-btn-sm"
                onClick={() => { setError(null); load(cycle); }}>
                Retry
              </button>
            </div>
          </div>
        </div>
      ) : !data ? (
        <div className="state" aria-busy="true">
          <div className="state-title">Loading the calculation config...</div>
        </div>
      ) : (
        <>
          {/* resolved snapshot */}
          <div className="cc-section">
            <div className="cc-section-head">
              <div className="cc-section-title">What the engine resolves this cycle</div>
              <div className="cc-section-note">
                The active value effective on-or-before {cycleLabelLong(cycle)}. A
                missing value is a dash {G.middot} the engine HOLDs the affected
                policy, never a made-up default.
              </div>
            </div>
            <div className="cc-snapshot">
              <Snap label="GST" value={data.resolved.gst_pct} />
              {data.resolved.tds.map((t) => (
                <Snap key={t.key} label={`TDS ${G.middot} ${t.label}`} value={t.pct} />
              ))}
              {/* E7: the payout layer's 50/50 hold % (unset = dash; the hold
                  derivation REFUSES rather than silently paying full). */}
              <Snap label="Renewal hold" value={data.resolved.renewal_hold_pct} />
            </div>
          </div>

          {/* writable money rules */}
          <div className="cc-section">
            <div className="cc-section-head">
              <div className="cc-section-title">Money rules {G.middot} versioned</div>
              <div className="cc-section-note">
                {canEdit
                  ? 'Add a new effective-dated version to change a value from a chosen month onward. History is retained.'
                  : 'Read-only for your role. Finance and Admin may append new versions (the server enforces this).'}
              </div>
            </div>
            <div className="cc-cards">
              {writable.map((g) => (
                <RuleCard
                  key={groupId(g)}
                  g={g}
                  cycle={cycle}
                  canEdit={canEdit}
                  editing={editingId === groupId(g)}
                  formValue={formValue}
                  formMonth={formMonth}
                  formNote={formNote}
                  submitError={editingId === groupId(g) ? submitError : null}
                  onOpen={() => openForm(g)}
                  onClose={closeForm}
                  onValue={setFormValue}
                  onMonth={setFormMonth}
                  onNote={setFormNote}
                  onReview={() => review(g)}
                />
              ))}
            </div>
          </div>

        </>
      )}

      {/* OPERABILITY-1 (OPS-A): two config stores that are NOT engine inputs.
          Each section is its OWN read, so a failed one shows its error while
          the rest of the screen stays usable (spec state 10). */}
      <ThresholdsSection cycle={cycle} />
      <DocumentsSection cycle={cycle} />

      {data ? (
        <>
          {/* retained / not-yet-consumed */}
          <div className="cc-section">
            <div className="cc-section-head">
              <div className="cc-section-title">Retained {G.middot} not editable this sprint</div>
              <div className="cc-section-note">
                Shown for provenance. The partner tier is baked into the
                per-partner-type grid rate (retired since the s20 re-bless).
                Writing an unread value would imply provenance the engine does
                not honour. (The renewal 50/50 % moved to the writable money
                rules with E7 {G.middot} the payout layer consumes it.)
              </div>
            </div>
            <div className="cc-cards">
              {retained.map((g) => (
                <RuleCard key={groupId(g)} g={g} cycle={cycle} canEdit={false} editing={false}
                  formValue="" formMonth="" formNote="" submitError={null}
                  onOpen={() => {}} onClose={() => {}} onValue={() => {}}
                  onMonth={() => {}} onNote={() => {}} onReview={() => {}} />
              ))}
            </div>
          </div>

          {/* motor basis matrix (read-only; the shared component) */}
          <div className="cc-section">
            <div className="cc-section-head">
              <div className="cc-section-title">Motor OD / TP basis matrix {G.middot} read-only</div>
              <div className="cc-section-note">
                Which premium component the motor rate multiplies, per (vehicle,
                policy-type). Pinned verbatim by finance {G.middot} editing lands with
                the bless-adjacent config story, not here. The engine reads the
                loaded cells on every motor calculation {G.middot} an OD cell prices
                on the OD premium, and a missing or disagreeing cell holds the
                record.
              </div>
            </div>
            <MotorMatrix cells={data.motor_basis.cells}
              sourceRef={data.motor_basis.source_ref} />
          </div>
        </>
      ) : null}

      {pending ? (
        <ConfirmDialog
          pending={pending}
          submitting={submitting}
          error={submitError}
          confirmRef={confirmBtn}
          onCancel={() => { if (!submitting) { setPending(null); setSubmitError(null); } }}
          onConfirm={confirmAppend}
        />
      ) : null}
    </div>
  );
}

function Head({ cycle }: { cycle: string }) {
  return (
    <div className="cc-head">
      <div className="cc-head-title">Calculation Config</div>
      <div className="cc-head-sub">
        Versioned money rules the engine reads {G.middot} config, not code
        {G.middot} {cycleLabelLong(cycle)}
      </div>
    </div>
  );
}

function Snap({ label, value }: { label: string; value: string | null }) {
  return (
    <div className="cc-snap">
      <div className="cc-snap-label">{label}</div>
      <div className={'cc-snap-value' + (value === null ? ' na' : '')}>
        {value === null ? 'Not set' : formatPercent(value)}
      </div>
    </div>
  );
}

function RuleCard({
  g, cycle, canEdit, editing, formValue, formMonth, formNote, submitError,
  onOpen, onClose, onValue, onMonth, onNote, onReview,
}: {
  g: CalcConfigGroup;
  cycle: string;
  canEdit: boolean;
  editing: boolean;
  formValue: string;
  formMonth: string;
  formNote: string;
  submitError: string | null;
  onOpen: () => void;
  onClose: () => void;
  onValue: (v: string) => void;
  onMonth: (v: string) => void;
  onNote: (v: string) => void;
  onReview: () => void;
}) {
  const meta = STATUS_META[g.engine_status];
  const current = currentValue(g);
  const formValid = VALUE_RE.test(formValue.trim()) && !!formMonth;
  return (
    <div className={'cc-card' + (g.engine_status === 'retired' ? ' retired' : '')}>
      <div className="cc-card-top">
        <div>
          <div className="cc-card-title">{groupTitle(g)}</div>
          <span className={'cc-badge ' + meta.cls}>
            <span className="dot" aria-hidden="true" />{meta.label}
          </span>
        </div>
        <div className="cc-card-current">
          <div className={'cc-card-current-val' + (current === null ? ' na' : '')}>
            {current === null ? 'Not set' : formatPercent(current)}
          </div>
          <div className="cc-card-current-lab">current</div>
        </div>
      </div>

      <div className="cc-card-note">{g.engine_note}</div>

      <div className="cc-versions">
        {g.versions.length === 0 ? (
          <div className="cc-ver-empty">No versions configured.</div>
        ) : (
          g.versions.map((v) => {
            // One chip vocabulary across the whole screen (shared with the
            // OPERABILITY-1 sections): current / scheduled / superseded.
            const chip = versionChip(v, cycle);
            return (
              <div key={v.id} className={'cc-ver' + (chip === 'superseded' ? ' archived' : '')}>
                <span className="cc-ver-val">{formatPercent(v.value)}</span>
                <span className="cc-ver-from">from {monthLabel(v.effective_month)}</span>
                {chip === 'current' ? (
                  <span className="cc-ver-flag current">current</span>
                ) : chip === 'scheduled' ? (
                  <span className="cc-ver-flag scheduled">scheduled</span>
                ) : (
                  <span className="cc-ver-flag archived">superseded</span>
                )}
                {v.note ? <span className="cc-ver-note">{v.note}</span> : null}
              </div>
            );
          })
        )}
      </div>

      {canEdit && g.writable ? (
        editing ? (
          <div className="cc-form">
            <div className="cc-form-title">Add a new version</div>
            <div className="cc-form-row">
              <input
                type="text"
                inputMode="decimal"
                className="cc-input val"
                placeholder="0.00"
                value={formValue}
                onChange={(e) => onValue(e.target.value)}
                aria-label="New percentage value"
              />
              <span aria-hidden="true" style={{ color: 'var(--sub)' }}>%</span>
              <input
                type="month"
                className="cc-input"
                value={formMonth}
                onChange={(e) => onMonth(e.target.value)}
                aria-label="Effective month"
              />
            </div>
            <input
              type="text"
              className="cc-input cc-note-input"
              placeholder="Note / sign-off reference (optional)"
              value={formNote}
              onChange={(e) => onNote(e.target.value)}
              aria-label="Change note"
            />
            <div className="cc-form-hint">
              Effective from the first of the chosen month. Value is a
              percentage, at most 2 decimal places.
            </div>
            {submitError ? (
              <div className="cc-form-error" role="alert">
                <span aria-hidden="true">{G.triangle}</span> {submitError}
              </div>
            ) : null}
            <div className="cc-form-actions">
              <button type="button" className="btn btn-primary cc-btn-sm"
                disabled={!formValid} onClick={onReview}>
                Review change
              </button>
              <button type="button" className="btn btn-secondary cc-btn-sm"
                onClick={onClose}>
                Cancel
              </button>
            </div>
          </div>
        ) : (
          <button type="button" className="cc-add" onClick={onOpen}>
            + Add a new version
          </button>
        )
      ) : null}
    </div>
  );
}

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
  const title = groupTitle(pending.group);
  return (
    <div className="cc-modal-backdrop" role="presentation" onClick={onCancel}>
      <div className="cc-modal" role="dialog" aria-modal="true"
        aria-label={`Confirm ${title} change`}
        onClick={(e) => e.stopPropagation()}>
        <div className="cc-modal-title">Apply this change to the engine?</div>
        <div className="cc-modal-warn">
          <span className="cc-modal-warn-glyph" aria-hidden="true">{G.doubleBar}</span>
          <div className="cc-modal-warn-text">
            This appends a new version of <strong>{title}</strong> that the
            payout engine will resolve from {monthLabel(pending.month + '-01')}.
            It is recorded in the audit log. Existing records are not recomputed
            here.
          </div>
        </div>
        <div className="cc-diff">
          <div className="cc-diff-box">
            <div className="cc-diff-lab">before</div>
            <div className="cc-diff-val before">
              {pending.before === null ? 'Not set' : formatPercent(pending.before)}
            </div>
          </div>
          <span className="cc-diff-arrow" aria-hidden="true">{G.arrow}</span>
          <div className="cc-diff-box">
            <div className="cc-diff-lab">after</div>
            <div className="cc-diff-val">{formatPercent(pending.value)}</div>
          </div>
        </div>
        <div className="cc-diff-meta">
          effective {monthLabel(pending.month + '-01')}
          {pending.note ? ` ${G.middot} ${pending.note}` : ''}
        </div>
        {error ? (
          <div className="cc-modal-error" role="alert">
            <span aria-hidden="true">{G.triangle}</span> {error}
          </div>
        ) : null}
        <div className="cc-modal-actions">
          <button type="button" className="btn btn-secondary cc-btn-sm"
            onClick={onCancel} disabled={submitting}>
            Cancel
          </button>
          <button ref={confirmRef} type="button" className="btn btn-primary cc-btn-sm"
            onClick={onConfirm} disabled={submitting}>
            {submitting ? 'Applying...' : 'Apply to the engine'}
          </button>
        </div>
      </div>
    </div>
  );
}
