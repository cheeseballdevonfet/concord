// DR-1b: the editor drawer - Create + Edit are the SAME form (pre-filled when
// editing); a Viewer gets the same drawer read-only (static values, no write
// controls). Hosted in the shared DetailDrawer so the slide-in AND slide-out
// animation, scrim, Escape handling, focus restore and the busy close-lock all
// come from the ONE production shell (never re-implemented here).
import { DetailDrawer } from '../../components/DetailDrawer';
import { G } from '../../lib/glyphs';
import { dateLabel } from '../../lib/format';
import type { InsurerOption, MisMapping } from '../../api/types';
import type { CanonicalKey, MappingForm } from './mappingLogic';
import {
  CANONICAL_TARGETS, CHIP_TONES, chipFor, headerRowValid, isPinned,
} from './mappingLogic';

const TAG_COLOR = {
  REQUIRED: 'var(--bad)', CONDITIONAL: 'var(--sub)', OPTIONAL: 'var(--faint)',
} as const;

export function MappingDrawer({
  open, mode, canEdit, mapping, form, insurers, busy, nameError, writeError,
  submitAttempted, discardAsk, dirty, onField, onMapField, onSave, onCancel,
  onArchiveAction, onKeepEditing, onDiscard,
}: {
  open: boolean;
  mode: 'create' | 'edit';
  canEdit: boolean;
  mapping: MisMapping | null;
  form: MappingForm | null;
  insurers: InsurerOption[];
  busy: boolean;
  nameError: string | null;
  writeError: string | null;
  submitAttempted: boolean;
  discardAsk: boolean;
  dirty: boolean;
  onField: (patch: Partial<MappingForm>) => void;
  onMapField: (key: CanonicalKey, value: string) => void;
  onSave: () => void;
  onCancel: () => void;
  onArchiveAction: () => void;
  onKeepEditing: () => void;
  onDiscard: () => void;
}) {
  const readOnly = !canEdit;
  const heading = mode === 'create' ? 'New mapping'
    : readOnly ? 'View mapping' : 'Edit mapping';
  const sub = mode === 'create'
    ? "Define how to read one insurer's MIS file"
    : (form?.name.trim() || mapping?.name || 'Mapping');

  // Field-level validation (spec 6.8): the name conflict from the server wins
  // over the local required check; header row validates live like the mockup.
  const nameErr = form
    ? (nameError
      ?? (submitAttempted && !form.name.trim() ? 'Name is required.' : null))
    : null;
  const headerErr = form && !headerRowValid(form.headerRow)
    ? 'Header row must be 1 or greater.' : null;
  const pinned = form ? isPinned(form) : false;
  const saveDisabled = !form || busy
    || !form.name.trim() || headerErr !== null
    || !form.map.policy_no.trim()
    || (!pinned && !form.map.insurer.trim());

  const archiveLabel = mapping && !mapping.is_active ? 'Restore' : 'Archive';

  const actions = readOnly || !form ? null : (
    <>
      {mode === 'edit' ? (
        <button
          type="button"
          className="btn btn-secondary mm-btn-archive"
          onClick={onArchiveAction}
          disabled={busy || dirty}
          title={dirty ? 'Save your changes first'
            : archiveLabel + ' this mapping'}
        >
          {archiveLabel}
        </button>
      ) : null}
      <button
        type="button"
        className="btn btn-secondary"
        onClick={onCancel}
        disabled={busy}
      >
        Cancel
      </button>
      <button
        type="button"
        className="btn btn-primary"
        onClick={onSave}
        disabled={saveDisabled}
      >
        {busy ? 'Saving...' : 'Save'}
      </button>
    </>
  );

  return (
    <DetailDrawer
      open={open}
      onClose={onCancel}
      busy={busy}
      heading={heading}
      sub={sub}
      ariaLabel={heading + (mode === 'edit' && mapping
        ? ' ' + mapping.name : '')}
      actions={actions}
    >
      {form ? (
        <div className="mm-form" aria-busy={busy || undefined}>
          {readOnly ? (
            <div className="mm-ro-note">
              Read-only {G.dash} your role cannot edit mappings.
            </div>
          ) : null}

          {/* Name */}
          <div className="mm-field">
            <label className="mm-lab" htmlFor="mm-name">
              Name{readOnly ? '' : ' *'}
            </label>
            <div className="mm-hint">
              A short, unique label, e.g. {G.quoteL}HDFC Health MIS{G.quoteR}.
            </div>
            {readOnly ? (
              <div className="mm-ro-val">{form.name}</div>
            ) : (
              <>
                <input
                  id="mm-name"
                  className="mm-input"
                  type="text"
                  value={form.name}
                  onChange={(e) => onField({ name: e.target.value })}
                  aria-invalid={nameErr ? true : undefined}
                  style={nameErr ? { borderColor: 'var(--bad)' } : undefined}
                />
                {nameErr ? (
                  <div className="mm-err" role="alert">
                    <span aria-hidden="true">{G.triangle}</span> {nameErr}
                  </div>
                ) : null}
              </>
            )}
          </div>

          {/* Insurer */}
          <div className="mm-field">
            <label className="mm-lab" htmlFor="mm-insurer">Insurer</label>
            <div className="mm-hint">
              Pin the insurer whose layout this maps. If the file has no
              insurer column, this pinned insurer is used as the row default.
              Leave as Generic for a shared layout.
            </div>
            {readOnly ? (
              <div className="mm-ro-val">
                {mapping?.insurer ?? 'Generic (shared)'}
              </div>
            ) : (
              <>
                <select
                  id="mm-insurer"
                  className="mm-input mm-select"
                  value={form.insurerId === null ? '' : String(form.insurerId)}
                  onChange={(e) => onField({
                    insurerId: e.target.value === ''
                      ? null : Number(e.target.value),
                  })}
                >
                  <option value="">Generic (no insurer / shared layout)</option>
                  {insurers.map((i) => (
                    <option key={i.id} value={String(i.id)}>
                      {i.canonical_name}
                    </option>
                  ))}
                  {/* A pinned insurer that has since been DEACTIVATED is not
                      in the active picker list - keep it selectable so the
                      select never silently displays "Generic" while the
                      mapping still pins it. */}
                  {form.insurerId !== null
                    && !insurers.some((i) => i.id === form.insurerId) ? (
                      <option value={String(form.insurerId)}>
                        {(mapping?.insurer ?? 'Pinned insurer')
                          + ' (inactive)'}
                      </option>
                    ) : null}
                </select>
                {insurers.length === 0 ? (
                  <div className="mm-note">
                    No insurers configured yet {G.dash} this mapping will be
                    a generic/shared layout.
                  </div>
                ) : null}
              </>
            )}
          </div>

          {/* Sheet name + header row */}
          <div className="mm-fieldrow">
            <div className="mm-field mm-grow">
              <label className="mm-lab" htmlFor="mm-sheet">Sheet name</label>
              <div className="mm-hint">
                Worksheet to read; leave blank for the first sheet. Leave
                blank for CSV / text statements too - a text file has no
                sheets, and a pinned sheet fails its import.
              </div>
              {readOnly ? (
                <div className="mm-ro-val mono">
                  {form.sheet.trim() || 'First sheet'}
                </div>
              ) : (
                <input
                  id="mm-sheet"
                  className="mm-input"
                  type="text"
                  placeholder="First sheet"
                  value={form.sheet}
                  onChange={(e) => onField({ sheet: e.target.value })}
                />
              )}
            </div>
            <div className="mm-field">
              <label className="mm-lab" htmlFor="mm-headerrow">
                Header row
              </label>
              <div className="mm-hint">1-based.</div>
              {readOnly ? (
                <div className="mm-ro-val mono">{form.headerRow}</div>
              ) : (
                <>
                  <input
                    id="mm-headerrow"
                    className="mm-input mm-num"
                    type="number"
                    min={1}
                    step={1}
                    value={form.headerRow}
                    onChange={(e) => onField({ headerRow: e.target.value })}
                    aria-invalid={headerErr ? true : undefined}
                    style={headerErr
                      ? { borderColor: 'var(--bad)' } : undefined}
                  />
                  {headerErr ? (
                    <div className="mm-err" role="alert">
                      <span aria-hidden="true">{G.triangle}</span> {headerErr}
                    </div>
                  ) : null}
                </>
              )}
            </div>
          </div>

          {/* Canonical column mapping */}
          <div className="mm-section">
            <div className="mm-sectionhead">
              <span className="mm-sectiontitle">Canonical column mapping</span>
              <span className="mm-sectioncount">4 targets</span>
            </div>
            <div className="mm-sectionintro">
              Type each source header exactly as it appears in the
              insurer&apos;s file. Leave a Generic layout&apos;s insurer column
              unmapped and every row errors at import {G.dash} so it turns
              red, not benign.
            </div>
            <div className="mm-future" aria-disabled="true">
              <div className="mm-future-body">
                <span className="mm-future-title">
                  Test against a sample file
                </span>
                <span className="mm-future-text">
                  Upload a file to preview detected headers and auto-suggest
                  matches.
                </span>
              </div>
              <span className="mm-future-tag">FUTURE</span>
            </div>

            {CANONICAL_TARGETS.map((t) => {
              const chip = chipFor(t.key, form.map[t.key], pinned);
              const tone = CHIP_TONES[chip.kind];
              return (
                <div
                  key={t.key}
                  className={'mm-target' + (chip.kind === 'blocking'
                    ? ' blocking' : '')}
                >
                  <div className="mm-target-row">
                    <div className="mm-target-lab">
                      <span className="mm-target-name">{t.label}</span>
                      <span
                        className="mm-target-tag"
                        style={{ color: TAG_COLOR[t.tag] }}
                      >
                        {t.tag}
                      </span>
                    </div>
                    <span className="mm-target-arrow" aria-hidden="true">
                      {G.arrow}
                    </span>
                    {readOnly ? (
                      <div className="mm-ro-val mono mm-target-roval">
                        {form.map[t.key].trim() || G.dash + ' unmapped'}
                      </div>
                    ) : (
                      <input
                        className="mm-input mono mm-target-input"
                        type="text"
                        placeholder="source header..."
                        aria-label={'Source header for ' + t.label}
                        value={form.map[t.key]}
                        onChange={(e) => onMapField(t.key, e.target.value)}
                        style={chip.kind === 'blocking'
                          ? { borderColor: 'var(--bad)' } : undefined}
                      />
                    )}
                  </div>
                  <div
                    className="mm-target-chip"
                    style={{ color: tone.fg }}
                  >
                    <span aria-hidden="true">{tone.glyph}</span>
                    <span aria-hidden="true"> {chip.text}</span>
                    <span className="sr-only">{chip.sr}</span>
                  </div>
                </div>
              );
            })}
          </div>

          {/* Write failure (spec 6.13a): inline, near Save; input kept. */}
          {writeError ? (
            <div className="mm-writeerror" role="alert">
              <span aria-hidden="true">{G.triangle}</span> {writeError}
            </div>
          ) : null}

          {mode === 'edit' && mapping ? (
            <div className="mm-meta">
              Last updated {dateLabel(mapping.updated_at.slice(0, 10))}.
            </div>
          ) : null}

          {/* Dirty-cancel discard ask (kept inside the drawer, mockup shape) */}
          {discardAsk ? (
            <div className="mm-discard" role="alertdialog"
              aria-label="Discard unsaved changes?">
              <div className="mm-discard-text">
                You have unsaved changes. Discard them?
              </div>
              <div className="mm-discard-actions">
                <button
                  type="button"
                  className="btn btn-secondary mm-btn-sm"
                  onClick={onKeepEditing}
                >
                  Keep editing
                </button>
                <button
                  type="button"
                  className="btn btn-secondary mm-btn-sm mm-btn-danger"
                  onClick={onDiscard}
                >
                  Discard
                </button>
              </div>
            </div>
          ) : null}

          {/* Polite busy announcement (spec 6.12) */}
          <span className="sr-only" aria-live="polite">
            {busy ? 'Saving mapping...' : ''}
          </span>
        </div>
      ) : null}
    </DetailDrawer>
  );
}
