import { useEffect, useRef, useState } from 'react';
import type { DragEvent } from 'react';
import type { MisMapping, ReconUploadResponse } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { cycleLabelLong } from '../../lib/cycles';
import { G } from '../../lib/glyphs';

// The insurer-MIS import panel (net-new; the FIRST file-upload-from-UI). A
// RECON-MULTI-1: several files of ONE insurer (ICICI 2, HDFC 2, Royal Sundaram
// 3 weekly) go up together and reconcile as ONE run - one file per upload let
// each file supersede the last one's verdicts. HDFC's statements are gzip
// named .zip, which the server reads, so .zip / .gz are accepted too.
// XLS-XLSB-1: the old binary Excel formats (.xls, .xlsb) are read by the
// server too, so .xlsb is accepted here as well.
// A dropzone (accept .xlsx / .xls / .csv - DR-1c: the real HDFC ".xls" is
// tab-separated text and ICICI ships CSV; the server byte-sniffs the actual
// container and never trusts the name) + optional sheet-name / header-row
// inputs + a Reconcile button. On success the parent shows the run report and refreshes
// the table + hold queue; a parse / validation failure is surfaced LOUD and
// specific (the backend returns exactly why). Importing RUNS a reconciliation
// (stages the MIS + re-evaluates every payable + carried hold): each import is
// a NEW run - stated here so a re-import is never mistaken for an in-place edit.
export function ImportPanel({ cycle, onImported, canUpload, pick }: {
  cycle: string;
  onImported: (resp: ReconUploadResponse) => void;
  /** STMT-TRACKER-1: "Upload statement" on a Pending cell hands over the
   *  insurer's layout; the panel scrolls into view, picks it and focuses
   *  the file picker. It uploads nothing by itself. */
  pick?: { layout: string; tick: number } | null;
  /** s71: SERVER-SENT (recon.can_upload_mis via the run list). Staging an MIS
   *  cannot mint a figure but it CAN put records on hold and stop a payout,
   *  so it is gated - and this panel mirrors the flag rather than deriving a
   *  role list of its own. The upload endpoint stays the enforcement point. */
  canUpload: boolean;
}) {
  const inputRef = useRef<HTMLInputElement>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [sheetName, setSheetName] = useState('');
  const [headerRow, setHeaderRow] = useState('');   // 1-based; blank = default
  const [advanced, setAdvanced] = useState(false);
  const [dragActive, setDragActive] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  // DR-1: the per-insurer MIS column mapping to parse with. Blank = the generic
  // header-alias reader; a named mapping reads that insurer's exact layout (and
  // supplies its insurer for a file with no insurer column).
  const [mappings, setMappings] = useState<MisMapping[]>([]);
  const [mappingName, setMappingName] = useState('');

  useEffect(() => {
    let alive = true;
    api.getReconMappings()
      .then((rows) => { if (alive) setMappings(rows.filter((m) => m.is_active)); })
      .catch(() => { if (alive) setMappings([]); });   // picker just stays empty
    return () => { alive = false; };
  }, []);

  const sectionRef = useRef<HTMLElement>(null);
  useEffect(() => {
    if (!pick || submitting) return;
    if (mappings.some((m) => m.name === pick.layout)) setMappingName(pick.layout);
    sectionRef.current?.scrollIntoView({ behavior: 'smooth', block: 'start' });
    inputRef.current?.focus({ preventScroll: true });
    // Only a new hand-off (tick) re-runs this; the mapping list arriving
    // late re-applies the same pick.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pick?.tick, mappings]);

  function pickFiles(list: FileList | null) {
    // Ignore a new selection while a reconcile is in flight: the in-flight
    // upload captured its own files, and on success setFiles([]) would silently
    // discard whatever was picked mid-submit. (The advanced inputs are already
    // disabled during submit; the dropzone + file input are locked the same way.)
    if (submitting) return;
    setError(null);
    const picked = list ? Array.from(list) : [];
    if (picked.length === 0) { setFiles([]); return; }
    const bad = picked.filter((f) => !/\.(xlsx|xlsb|xls|csv|zip|gz)$/i.test(f.name));
    if (bad.length > 0) {
      setError(`${bad.map((f) => f.name).join(', ')} ${G.dash} that file type is `
        + 'not supported. Upload the insurer MIS as .xlsx, .xlsb, .xls, .csv '
        + 'or .zip and try again.');
      setFiles([]);
      return;
    }
    setFiles(picked);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDragActive(false);
    if (submitting) return;
    pickFiles(e.dataTransfer.files ?? null);
  }

  async function reconcile() {
    if (files.length === 0 || submitting) return;
    setSubmitting(true);
    setError(null);
    // Header row is presented 1-based (1 = first row); the API is 0-based.
    // Blank / < 1 -> omit (the backend defaults to the first row).
    const hr = parseInt(headerRow, 10);
    const headerRowIndex = Number.isFinite(hr) && hr >= 1 ? hr - 1 : undefined;
    try {
      const resp = await api.uploadRecon(cycle, files, {
        sheetName: sheetName.trim() || undefined,
        headerRow: headerRowIndex,
        mapping: mappingName || undefined,
      });
      setFiles([]);
      setSheetName('');
      setHeaderRow('');
      if (inputRef.current) inputRef.current.value = '';
      onImported(resp);
    } catch (e) {
      // A LOUD, specific failure - the backend states the reason (an unresolved
      // insurer, an unparseable amount, a missing column). Never a vague retry.
      setError(e instanceof ApiError ? e.message
        : 'The insurer MIS could not be imported. Check the file and try again.');
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <section className="rc-import" aria-label="Import insurer MIS" ref={sectionRef}>
      <div className="rc-import-head">
        <div>
          <div className="rc-import-title">Import insurer MIS</div>
          <div className="rc-import-sub">
            Reconcile {cycleLabelLong(cycle)}&apos;s payables against the insurer&apos;s
            reported premium + commission. Each import creates a new
            reconciliation run and re-evaluates every payable and carried hold.
            If the insurer sent several files for the month, select them all
            together {G.dash} they reconcile as one.
          </div>
        </div>
      </div>

      {!canUpload ? (
        <div className="rc-rolenote">
          <svg width="14" height="14" viewBox="0 0 12 12" fill="none"
            stroke="currentColor" strokeWidth={1.5} strokeLinecap="round"
            strokeLinejoin="round" aria-hidden="true">
            <rect x="2.5" y="5.2" width="7" height="5" rx="1" />
            <path d="M4 5.2V4a2 2 0 0 1 4 0v1.2" />
          </svg>
          <div className="rc-rolenote-text">
            <strong>View only</strong> {G.dash} importing an insurer MIS is
            Operations / Finance / Admin. An import puts records on hold, so it
            is a write.
          </div>
        </div>
      ) : null}

      <div
        className={'rc-dropzone' + (dragActive ? ' drag' : '')
          + (files.length > 0 ? ' has-file' : '')}
        onDragOver={(e) => { e.preventDefault(); setDragActive(true); }}
        onDragLeave={() => setDragActive(false)}
        onDrop={onDrop}
      >
        <input
          ref={inputRef}
          id="recon-file"
          type="file"
          accept=".xlsx,.xlsb,.xls,.csv,.zip,.gz"
          multiple
          className="rc-file-input"
          disabled={submitting || !canUpload}
          onChange={(e) => pickFiles(e.target.files)}
        />
        <label htmlFor="recon-file" className="rc-drop-label">
          <span className="rc-drop-glyph" aria-hidden="true">
            <svg width="26" height="26" viewBox="0 0 24 24" fill="none"
              stroke="currentColor" strokeWidth={1.6} strokeLinecap="round"
              strokeLinejoin="round">
              <path d="M12 16V4M7 9l5-5 5 5" />
              <path d="M4 15v3a2 2 0 002 2h12a2 2 0 002-2v-3" />
            </svg>
          </span>
          {files.length === 1 ? (
            <span className="rc-drop-file">{files[0].name}</span>
          ) : files.length > 1 ? (
            <span className="rc-drop-file">
              {files.length} files, one run: {files.map((f) => f.name).join(', ')}
            </span>
          ) : (
            <span className="rc-drop-hint">
              Drop the insurer&apos;s MIS here {G.dash} one file or all of the
              month&apos;s files together (<strong>.xlsx</strong>,{' '}
              <strong>.xlsb</strong>, <strong>.xls</strong>,{' '}
              <strong>.csv</strong> or{' '}
              <strong>.zip</strong>), or <u>browse</u>
            </span>
          )}
        </label>
      </div>

      {mappings.length > 0 ? (
        <div className="rc-import-mapping">
          <label className="rc-field-label" htmlFor="recon-mapping">
            Insurer layout
          </label>
          <select
            id="recon-mapping"
            className="rc-input rc-mapping-select"
            value={mappingName}
            disabled={submitting}
            onChange={(e) => setMappingName(e.target.value)}
          >
            <option value="">Generic (auto-detect headers)</option>
            {mappings.map((m) => (
              <option key={m.id} value={m.name}>
                {m.name}{m.insurer ? ` (${m.insurer})` : ''}
              </option>
            ))}
          </select>
          <span className="rc-field-hint">
            Pick the insurer&apos;s layout to read its exact columns (and supply
            its insurer for a file with no insurer column); leave on Generic to
            auto-detect common headers.
          </span>
        </div>
      ) : null}

      <div className="rc-import-controls">
        <button
          type="button"
          className="rc-advanced-toggle"
          aria-expanded={advanced}
          onClick={() => setAdvanced((v) => !v)}
        >
          {advanced ? G.caretDown : G.arrow} Sheet / header options
        </button>
        <button
          type="button"
          className="btn btn-primary rc-reconcile-btn"
          disabled={files.length === 0 || submitting || !canUpload
            || (files.length > 1 && !mappingName)}
          title={files.length > 1 && !mappingName
            ? 'Several files reconcile together under one insurer layout - pick it above'
            : undefined}
          onClick={reconcile}
        >
          {submitting ? 'Reconciling...' : 'Reconcile'}
        </button>
      </div>

      {advanced ? (
        <div className="rc-advanced">
          <label className="rc-field">
            <span className="rc-field-label">Sheet name</span>
            <input
              type="text"
              className="rc-input"
              placeholder="(first sheet)"
              value={sheetName}
              onChange={(e) => setSheetName(e.target.value)}
              disabled={submitting}
            />
          </label>
          <label className="rc-field">
            <span className="rc-field-label">Header row</span>
            <input
              type="number"
              min={1}
              className="rc-input rc-input-narrow"
              placeholder="1"
              value={headerRow}
              onChange={(e) => setHeaderRow(e.target.value)}
              disabled={submitting}
            />
            <span className="rc-field-hint">Row with the column headers (1 = first).</span>
          </label>
        </div>
      ) : null}

      {error ? (
        <div className="rc-import-error" role="alert">
          <span className="rc-import-error-glyph" aria-hidden="true">{G.triangle}</span>
          <span>{error}</span>
        </div>
      ) : null}
    </section>
  );
}
