import { useRef, useState } from 'react';
import type { DragEvent } from 'react';
import type {
  IngestionUploadResult, SourceTemplate,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { cycleLabelLong } from '../../lib/cycles';
import { G } from '../../lib/glyphs';

// The Business-Closure upload panel (U-3; the SECOND file-upload-from-UI -
// Reconciliation's ImportPanel set the pattern). A source-template picker
// (the column map is DATA - /api/ingestion/templates/) + a dropzone
// (accept .xlsx) + an "Upload & validate" button. Uploading creates a NEW
// batch, parses + validates + de-duplicates every row, and returns the
// staged outcome; a parse failure is surfaced LOUD and specific. Nothing
// is consolidated here - that is an explicit separate action.
export function UploadPanel({ cycle, templates, onUploaded }: {
  cycle: string;
  templates: SourceTemplate[];
  onUploaded: (batch: IngestionUploadResult) => void;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [template, setTemplate] = useState('');
  const [dragActive, setDragActive] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const chosenTemplate = template
    || (templates.length === 1 ? templates[0].name : '');

  function pick(f: File | null) {
    if (submitting) return;
    setError(null);
    if (!f) { setFile(null); return; }
    if (!/\.xlsx$/i.test(f.name)) {
      setError('That is not a .xlsx workbook. Export the closure data as an '
        + 'Excel .xlsx file and try again.');
      setFile(null);
      return;
    }
    setFile(f);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
    if (submitting) return;
    pick(e.dataTransfer.files?.[0] ?? null);
  }

  async function upload() {
    if (!file || !chosenTemplate || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const batch = await api.uploadIngestion(cycle, chosenTemplate, file);
      setFile(null);
      if (inputRef.current) inputRef.current.value = '';
      onUploaded(batch);
    } catch (e) {
      // LOUD + specific: the backend states exactly why (a missing sheet,
      // a duplicate mapped header, an unreadable workbook).
      setError(e instanceof ApiError ? e.message
        : 'The workbook could not be uploaded. Check the file and try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="cl-upload" aria-label="Upload closure workbook">
      <div className="cl-upload-head">
        <div>
          <div className="cl-upload-title">Upload closure data</div>
          <div className="cl-upload-sub">
            Bring <strong>{cycleLabelLong(cycle)}</strong>&apos;s business into
            staging {G.middot} the month is chosen at the top of the screen,
            check it before you upload. Every row is validated, resolved
            against the partner / insurer masters and
            de-duplicated {G.middot} anything broken or ambiguous is surfaced
            with a fix, never guessed.
          </div>
        </div>
      </div>

      <div className="cl-upload-grid">
        <label className="cl-field">
          <span className="cl-field-label">Source template</span>
          <select
            className="cl-select"
            value={chosenTemplate}
            onChange={(e) => setTemplate(e.target.value)}
            disabled={submitting || templates.length === 0}
          >
            <option value="" disabled>
              {templates.length === 0
                ? 'No active templates' : 'Pick the file layout...'}
            </option>
            {templates.map((t) => (
              <option key={t.id} value={t.name}>{t.name}</option>
            ))}
          </select>
          <span className="cl-field-hint">
            The template maps the file&apos;s column headers to policy fields
            {' '}{G.middot} mappings are versioned data, not code.{' '}
            <a href="#upload-layouts" className="cl-quiet-link">
              Layouts and their columns
            </a>
          </span>
        </label>

        <div
          className={'cl-dropzone' + (dragActive ? ' drag' : '')
            + (file ? ' has-file' : '')}
          onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
          onDragLeave={() => setDragActive(false)}
          onDrop={onDrop}
        >
          <input
            ref={inputRef}
            id="closure-file"
            type="file"
            accept=".xlsx"
            className="cl-file-input"
            disabled={submitting}
            onChange={(e) => pick(e.target.files?.[0] ?? null)}
          />
          <label htmlFor="closure-file" className="cl-drop-label">
            <span className="cl-drop-glyph" aria-hidden="true">
              <svg width="24" height="24" viewBox="0 0 24 24" fill="none"
                stroke="currentColor" strokeWidth={1.6} strokeLinecap="round"
                strokeLinejoin="round">
                <path d="M12 16V4M7 9l5-5 5 5" />
                <path d="M4 15v3a2 2 0 002 2h12a2 2 0 002-2v-3" />
              </svg>
            </span>
            {file ? (
              <span className="cl-drop-file">{file.name}</span>
            ) : (
              <span className="cl-drop-hint">
                Drop the closure <strong>.xlsx</strong> here, or <u>browse</u>
              </span>
            )}
          </label>
        </div>

        <button
          type="button"
          className="btn btn-primary cl-upload-btn"
          disabled={!file || !chosenTemplate || submitting}
          onClick={upload}
        >
          {submitting ? 'Uploading + validating...' : 'Upload & validate'}
        </button>
      </div>

      {error ? (
        <div className="cl-upload-error" role="alert">
          <span className="cl-upload-error-glyph" aria-hidden="true">{G.triangle}</span>
          <span>{error}</span>
        </div>
      ) : null}
    </section>
  );
}
