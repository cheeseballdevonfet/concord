import { useRef, useState } from 'react';
import type { DragEvent } from 'react';
import type { VendorSyncBatch } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { G } from '../../lib/glyphs';

// The vendor-payload import panel (DR-3b; the reconcile ImportPanel mold,
// JSON-only). Staging touches NOTHING canonical: the payload is parsed and
// classified against the partner master, and the master changes only on a
// later Finance/Admin commit. An unreadable payload is a LOUD inline error
// carrying the server's reason verbatim - the FAILED batch is persisted and
// appears in the strip, never a silent empty batch.
export function VendorImportPanel({ onStaged, onFailed }: {
  onStaged: (batch: VendorSyncBatch) => void;
  onFailed: () => void;    // a 400 persisted a FAILED batch - refresh the strip
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [file, setFile] = useState<File | null>(null);
  const [dragActive, setDragActive] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  function pick(f: File | null) {
    // Ignore a new selection while a stage is in flight (the in-flight upload
    // captured its own file; success would silently discard this pick).
    if (submitting) return;
    setError(null);
    if (!f) { setFile(null); return; }
    if (!/\.json$/i.test(f.name)) {
      setError('That file type is not supported. Export the vendor payload '
        + 'as .json and try again.');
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

  async function stage() {
    if (!file || submitting) return;
    setSubmitting(true);
    setError(null);
    try {
      const batch = await api.importVendorPayload(file);
      setFile(null);
      if (inputRef.current) inputRef.current.value = '';
      onStaged(batch);
    } catch (e) {
      // The server states exactly why (envelope / JSON errors) - verbatim.
      setError(e instanceof ApiError ? e.message
        : 'The vendor payload could not be staged. Check the file and try again.');
      // A stage_payload 400 PERSISTED a FAILED batch; a JSON-decode 400 did
      // not - refreshing the strip is correct (and harmless) either way.
      onFailed();
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="vs-import" aria-label="Import vendor payload">
      <div className="vs-import-title">Import vendor payload</div>
      <div className="vs-import-sub">
        A vendor payload export (JSON). Nothing touches the partner master
        until a Finance/Admin commit.
      </div>

      <div
        className={'vs-dropzone' + (dragActive ? ' drag' : '')
          + (file ? ' has-file' : '')}
        onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
        onDragLeave={() => setDragActive(false)}
        onDrop={onDrop}
      >
        <input
          ref={inputRef}
          id="vendor-file"
          type="file"
          accept=".json"
          className="vs-file-input"
          disabled={submitting}
          onChange={(e) => pick(e.target.files?.[0] ?? null)}
        />
        <label htmlFor="vendor-file" className="vs-drop-label">
          <span className="vs-drop-glyph" aria-hidden="true">
            <svg width="15" height="15" viewBox="0 0 16 16" fill="none"
              stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"
              strokeLinejoin="round">
              <path d="M4.5 2.5h5l3 3V13a.5.5 0 0 1-.5.5H4.5A.5.5 0 0 1 4 13V3a.5.5 0 0 1 .5-.5z" />
              <path d="M9.5 2.5V5.5h3" />
            </svg>
          </span>
          {file ? (
            <span className="vs-drop-file">{file.name}</span>
          ) : (
            <span className="vs-drop-hint">
              Drop a vendor payload here (<strong>.json</strong>), or{' '}
              <u>browse</u>
            </span>
          )}
        </label>
      </div>

      <div className="vs-import-controls">
        <span className="vs-accepts">ACCEPTS .JSON</span>
        <div className="vs-import-actions">
          <button
            type="button"
            className="btn btn-primary"
            disabled={!file || submitting}
            onClick={stage}
          >
            {submitting ? 'Staging...' : 'Stage payload'}
          </button>
        </div>
      </div>

      {error ? (
        // The server's own detail already carries the "Could not read the
        // payload: ..." prefix - rendered VERBATIM, never re-worded.
        <div className="vs-import-error" role="alert">
          <span className="vs-import-error-glyph" aria-hidden="true">
            {G.triangle}
          </span>
          <span>{error}</span>
        </div>
      ) : null}
    </section>
  );
}
