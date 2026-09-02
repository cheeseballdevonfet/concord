import { useEffect, useRef, useState } from 'react';
import type {
  AppendVersionBody, ConfigVersionRow, DocumentConfigPayload, ReconConfigPayload,
  StateCodeOption,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { StatusBadge } from '../../components/StatusBadge';
import { G } from '../../lib/glyphs';
import { monthLabel } from '../../lib/format';
import {
  DOCUMENT_CARDS, THRESHOLD_CARDS, documentProvenance, documentValue, orderDocumentGroups,
  thresholdDisplay, thresholdKind, thresholdProvenance, validateMonth, validateValue,
  versionChip, versionValueText,
} from './configSectionLogic';
import type { ValueKind } from './configSectionLogic';

// OPERABILITY-1 slice A (mockup OPS-A, signed off 2026-09-03): two sections on
// the Calculation Config screen for the config stores that are NOT engine
// inputs - reconciliation thresholds and what the documents print. Built from
// the screen's own card / timeline / add-form recipe (LEGO rule), with the
// spec's deliberate differences from the money rules: each section is its
// OWN read (a failed one shows its error while the rest stays usable), and a
// save posts on the spot - NO confirm dialog, because nothing here moves
// money. The server enforces the role gate; can_edit only mirrors it.

interface CardModel {
  key: string;
  label: string;
  hint: string;
  kind: ValueKind;
  valueText: string;      // the value in force for the selected cycle
  hold: boolean;          // unset document value -> hold treatment, never blank
  provenance: string;
  versions: ConfigVersionRow[];
  states: StateCodeOption[];
}

interface ServerRefusal { code: string; message: string; }

function valueLabel(kind: ValueKind): string {
  switch (kind) {
    case 'rupees': return 'Value (rupees)';
    case 'days': return 'Value (days)';
    case 'state': return 'State';
    case 'text': return 'Value';
  }
}

// ---- the generic section -----------------------------------------------------

function VersionedSection({
  title, note, canEdit, cycle, cards, error, skeletons, onRetry, onAppend,
}: {
  title: string;
  note: string;
  canEdit: boolean | null;     // null = not known yet (loading / failed read)
  cycle: string;
  cards: CardModel[] | null;   // null = loading
  error: string | null;
  skeletons: number;
  onRetry: () => void;
  onAppend: (body: AppendVersionBody) => Promise<void>;
}) {
  const [editingKey, setEditingKey] = useState<string | null>(null);
  const [value, setValue] = useState('');
  const [month, setMonth] = useState('');
  const [noteText, setNoteText] = useState('');
  const [touched, setTouched] = useState(false);
  const [saving, setSaving] = useState(false);
  const [refusal, setRefusal] = useState<ServerRefusal | null>(null);
  const [successKey, setSuccessKey] = useState<string | null>(null);
  // The card whose "+ Add" button takes focus back when its form closes
  // (Escape, Cancel or a save) - the form unmounts, so focus would otherwise
  // drop to <body>.
  const [returnFocusKey, setReturnFocusKey] = useState<string | null>(null);
  const valueRef = useRef<HTMLInputElement | HTMLSelectElement | null>(null);
  const cycleRef = useRef(cycle);

  // A cycle switch re-reads the section; an open form or a stale success line
  // must not survive onto the new cycle's cards.
  useEffect(() => {
    cycleRef.current = cycle;
    setEditingKey(null); setSuccessKey(null); setRefusal(null);
  }, [cycle]);
  useEffect(() => { if (editingKey) valueRef.current?.focus(); }, [editingKey]);
  useEffect(() => {
    if (editingKey === null && returnFocusKey !== null) {
      document.getElementById('add-' + returnFocusKey)?.focus();
      setReturnFocusKey(null);
    }
  }, [editingKey, returnFocusKey]);

  function open(key: string) {
    setEditingKey(key); setValue(''); setMonth(cycle); setNoteText('');
    setTouched(false); setRefusal(null); setSuccessKey(null);
  }
  function close() {
    if (saving) return;
    setReturnFocusKey(editingKey);
    setEditingKey(null); setRefusal(null);
  }
  async function save(card: CardModel) {
    // A new attempt starts clean: a stale server refusal must not sit under
    // a fresh field-level error.
    setTouched(true); setRefusal(null);
    if (validateValue(card.kind, value)) { valueRef.current?.focus(); return; }
    if (validateMonth(month)) { document.getElementById('month-' + card.key)?.focus(); return; }
    const startCycle = cycle;
    setSaving(true);
    try {
      await onAppend({
        key: card.key, value: value.trim(), effective_month: month + '-01',
        note: noteText.trim(),
      });
      // The cycle moved under the save: the new cycle's cards are already
      // on screen (the wrapper dropped the stale payload); say nothing here.
      if (cycleRef.current !== startCycle) return;
      setReturnFocusKey(card.key);
      setEditingKey(null); setSuccessKey(card.key);
    } catch (e) {
      setRefusal(e instanceof ApiError
        ? { code: String(e.status), message: e.message }
        : { code: '', message: 'Could not reach the server. Try again.' });
    } finally { setSaving(false); }
  }

  return (
    <div className="cc-section">
      <div className="cc-section-head">
        <div className="cc-section-title">{title}</div>
        <div className="cc-section-note">
          {note}{canEdit === false ? ' Only Finance and Admin can add a version.' : ''}
        </div>
      </div>
      {error ? (
        <div className="state state-error" role="alert">
          <div className="state-title">{title} did not load</div>
          <div className="state-text">
            {error} The rest of the screen loaded from its own reads.
            <div className="cc-state-action">
              <button type="button" className="btn btn-secondary cc-btn-sm" onClick={onRetry}>
                Retry
              </button>
            </div>
          </div>
        </div>
      ) : cards === null ? (
        <div className="cc-cards" aria-busy="true" aria-label={'Loading ' + title}>
          {Array.from({ length: skeletons }, (_, i) => (
            <div key={i} className="skeleton cc-skel-card"
              style={{ animationDelay: (i * 0.08) + 's' }} />
          ))}
        </div>
      ) : (
        <div className="cc-cards">
          {cards.map((c) => (
            <VersionCard
              key={c.key}
              card={c}
              cycle={cycle}
              canEdit={canEdit === true}
              editing={editingKey === c.key}
              success={successKey === c.key}
              value={value} month={month} noteText={noteText}
              touched={touched} saving={saving} refusal={refusal}
              valueRef={valueRef}
              onOpen={() => open(c.key)}
              onClose={close}
              onValue={setValue} onMonth={setMonth} onNote={setNoteText}
              onSave={() => save(c)}
            />
          ))}
        </div>
      )}
    </div>
  );
}

function VersionCard({
  card, cycle, canEdit, editing, success, value, month, noteText, touched,
  saving, refusal, valueRef, onOpen, onClose, onValue, onMonth, onNote, onSave,
}: {
  card: CardModel;
  cycle: string;
  canEdit: boolean;
  editing: boolean;
  success: boolean;
  value: string;
  month: string;
  noteText: string;
  touched: boolean;
  saving: boolean;
  refusal: ServerRefusal | null;
  valueRef: React.MutableRefObject<HTMLInputElement | HTMLSelectElement | null>;
  onOpen: () => void;
  onClose: () => void;
  onValue: (v: string) => void;
  onMonth: (v: string) => void;
  onNote: (v: string) => void;
  onSave: () => void;
}) {
  const numeric = card.kind === 'rupees' || card.kind === 'days';
  const valueError = touched ? validateValue(card.kind, value) : null;
  const monthError = touched ? validateMonth(month) : null;
  const k = card.key;

  return (
    <div className="cc-card" id={'card-' + k}>
      <div className="cc-card-top">
        <div style={{ minWidth: 0 }}>
          <div className="cc-card-title">{card.label}</div>
          <div className="cc-card-hint">{card.hint}</div>
        </div>
        {numeric ? (
          <div className="cc-card-current">
            <div className="cc-card-current-val" id={'current-' + k}>{card.valueText}</div>
            <div className="cc-card-current-lab">in force</div>
          </div>
        ) : null}
      </div>

      {numeric ? null : (
        <div className="cc-card-value" id={'current-' + k}>
          {card.hold ? (
            <StatusBadge label={card.valueText} fg="var(--hold)" bg="var(--hold-bg)"
              glyph={G.doubleBar} size="lg" />
          ) : card.valueText}
        </div>
      )}
      <div className="cc-card-prov" id={'prov-' + k}>{card.provenance}</div>
      {/* The polite live region exists before a save so the insertion is
          announced; it is empty (and collapses) until then. */}
      <div className="cc-card-success" role="status" aria-live="polite">
        {success ? <>{G.check} Version added</> : null}
      </div>

      <div className="cc-versions" id={'timeline-' + k}>
        {card.versions.length === 0 ? (
          <div className="cc-ver-empty">No versions yet.</div>
        ) : (
          card.versions.map((v) => {
            const chip = versionChip(v, cycle);
            return (
              <div key={v.id} className={'cc-ver' + (chip === 'superseded' ? ' archived' : '')}>
                <span className="cc-ver-val">
                  {versionValueText(card.kind, v.value, card.states)}
                </span>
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

      {canEdit ? (
        editing ? (
          <form
            className="cc-form"
            id={'form-' + k}
            aria-label={'New ' + card.label + ' version'}
            aria-busy={saving || undefined}
            onSubmit={(e) => { e.preventDefault(); onSave(); }}
            onKeyDown={(e) => {
              if (e.key === 'Escape' && !saving) { e.stopPropagation(); onClose(); }
            }}
          >
            <div className="cc-form-title">
              Add a new version
              <span className="cc-form-esc" aria-hidden="true">Esc closes</span>
            </div>

            <label className="cc-label" htmlFor={'value-' + k}>{valueLabel(card.kind)}</label>
            {card.kind === 'state' ? (
              <select
                id={'value-' + k}
                ref={(el) => { valueRef.current = el; }}
                className="cc-input cc-wide"
                value={value}
                disabled={saving}
                aria-invalid={valueError ? true : undefined}
                aria-describedby={valueError ? 'value-' + k + '-err' : undefined}
                onChange={(e) => onValue(e.target.value)}
              >
                <option value="">Choose a state</option>
                {card.states.map((s) => (
                  <option key={s.value} value={s.value}>
                    {s.label.includes('(') ? s.label : `${s.label} (${s.value})`}
                  </option>
                ))}
              </select>
            ) : (
              <input
                id={'value-' + k}
                ref={(el) => { valueRef.current = el; }}
                type="text"
                inputMode={card.kind === 'days' ? 'numeric' : card.kind === 'rupees' ? 'decimal' : 'text'}
                className={'cc-input ' + (numeric ? 'val' : 'cc-wide')}
                maxLength={numeric ? 24 : 200}
                placeholder={numeric ? '0' : ''}
                value={value}
                disabled={saving}
                aria-invalid={valueError ? true : undefined}
                aria-describedby={valueError ? 'value-' + k + '-err' : undefined}
                onChange={(e) => onValue(e.target.value)}
              />
            )}
            {valueError ? (
              <div id={'value-' + k + '-err'} className="cc-field-error" role="alert">
                <span aria-hidden="true">{G.triangle}</span> {valueError}
              </div>
            ) : null}

            <div className="cc-form-grid">
              <div>
                <label className="cc-label" htmlFor={'month-' + k}>Effective from</label>
                <input
                  id={'month-' + k}
                  type="month"
                  className="cc-input cc-wide"
                  value={month}
                  disabled={saving}
                  aria-invalid={monthError ? true : undefined}
                  aria-describedby={monthError ? 'month-' + k + '-err' : undefined}
                  onChange={(e) => onMonth(e.target.value)}
                />
                {monthError ? (
                  <div id={'month-' + k + '-err'} className="cc-field-error" role="alert">
                    <span aria-hidden="true">{G.triangle}</span> {monthError}
                  </div>
                ) : null}
              </div>
              <div>
                <label className="cc-label" htmlFor={'note-' + k}>
                  Note <span style={{ color: 'var(--faint)' }}>{G.middot} optional</span>
                </label>
                <input
                  id={'note-' + k}
                  type="text"
                  className="cc-input cc-wide"
                  placeholder="Why this changes"
                  maxLength={500}
                  value={noteText}
                  disabled={saving}
                  onChange={(e) => onNote(e.target.value)}
                />
              </div>
            </div>

            {refusal ? (
              <div className="cc-form-error" role="alert">
                {refusal.code ? <span className="cc-form-error-code">{refusal.code}</span> : null}
                {refusal.message}
                <div className="cc-form-error-sub">Nothing was saved. Your input is kept.</div>
              </div>
            ) : null}

            <div className="cc-form-actions">
              <button id={'save-' + k} type="submit" className="btn btn-primary cc-btn-sm"
                disabled={saving}>
                {saving ? 'Saving...' : 'Save version'}
              </button>
              <button id={'cancel-' + k} type="button" className="btn btn-secondary cc-btn-sm"
                disabled={saving} onClick={onClose}>
                Cancel
              </button>
            </div>
            <div className="cc-form-hint">
              Versions are never edited or deleted; a new version supersedes
              from its month. Saved on this step {G.dash} no review dialog,
              because this value does not move money.
            </div>
          </form>
        ) : (
          <button id={'add-' + k} type="button" className="cc-add" onClick={onOpen}>
            + Add a new version
          </button>
        )
      ) : null}
    </div>
  );
}

// ---- the two wired sections ---------------------------------------------------

function loadError(e: unknown): string {
  return e instanceof ApiError ? e.message : 'Could not reach the server.';
}

/** Section 3: reconciliation thresholds (GET/POST /api/recon/config/). */
export function ThresholdsSection({ cycle }: { cycle: string }) {
  const [data, setData] = useState<ReconConfigPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const reqToken = useRef(0);

  useEffect(() => {
    const token = ++reqToken.current;
    setData(null); setError(null);
    api.getReconConfig(cycle)
      .then((d) => { if (token === reqToken.current) setData(d); })
      .catch((e) => { if (token === reqToken.current) setError(loadError(e)); });
  }, [cycle, tick]);

  const cards: CardModel[] | null = data ? data.groups.map((g) => {
    const meta = THRESHOLD_CARDS[g.key];
    const kind = thresholdKind(g);
    return {
      key: g.key,
      label: meta?.label ?? g.key_label,
      hint: meta?.hint ?? g.unit,
      kind,
      valueText: thresholdDisplay(g, data.resolved),
      hold: false,
      provenance: thresholdProvenance(g),
      versions: g.versions,
      states: [],
    };
  }) : null;

  return (
    <VersionedSection
      title={'Reconciliation thresholds ' + G.middot + ' versioned'}
      note="Reconciliation applies these. A default is shown as a default, never as a configured value."
      canEdit={data ? data.can_edit : null}
      cycle={cycle}
      cards={cards}
      error={error}
      skeletons={2}
      onRetry={() => setTick((t) => t + 1)}
      onAppend={(body) => {
        // Same guard as the read: a response that lands after a cycle switch
        // (the token moved on) must not overwrite the new cycle's cards.
        const token = reqToken.current;
        return api.appendReconConfig(body, cycle)
          .then((d) => { if (token === reqToken.current) setData(d); });
      }}
    />
  );
}

/** Section 4: document details (GET/POST /api/documents/config/). */
export function DocumentsSection({ cycle }: { cycle: string }) {
  const [data, setData] = useState<DocumentConfigPayload | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [tick, setTick] = useState(0);
  const reqToken = useRef(0);

  useEffect(() => {
    const token = ++reqToken.current;
    setData(null); setError(null);
    api.getDocumentConfig(cycle)
      .then((d) => { if (token === reqToken.current) setData(d); })
      .catch((e) => { if (token === reqToken.current) setError(loadError(e)); });
  }, [cycle, tick]);

  const cards: CardModel[] | null = data ? orderDocumentGroups(data.groups).map((g) => {
    const meta = DOCUMENT_CARDS[g.key];
    const shown = documentValue(g.key, data.resolved, g);
    return {
      key: g.key,
      label: meta?.label ?? g.key_label,
      hint: meta?.hint ?? '',
      kind: meta?.kind ?? 'text',
      valueText: shown.text,
      hold: shown.hold,
      provenance: documentProvenance(g),
      versions: g.versions,
      states: data.resolved.state_codes,
    };
  }) : null;

  return (
    <VersionedSection
      title={'Document details ' + G.middot + ' versioned'}
      note={'What partner documents print. An unset value prints as not on record ' + G.dash + ' it is never guessed.'}
      canEdit={data ? data.can_edit : null}
      cycle={cycle}
      cards={cards}
      error={error}
      skeletons={4}
      onRetry={() => setTick((t) => t + 1)}
      onAppend={(body) => {
        const token = reqToken.current;
        return api.appendDocumentConfig(body, cycle)
          .then((d) => { if (token === reqToken.current) setData(d); });
      }}
    />
  );
}
