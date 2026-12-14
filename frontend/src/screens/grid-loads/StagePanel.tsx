import { useRef, useState } from 'react';
import type { DragEvent } from 'react';
import type { GridLoadDetail, GridLoadFileSlot, GridLoadIndex } from '../../api/types';
import { ApiError, api } from '../../api/client';
import { G } from '../../lib/glyphs';
import {
  DEFAULT_MAX_BOOK_BYTES, TEXT_MAX, bytesText, fileError, missingParts, plural,
  NEW_LAYOUT_NOTE, shapeFiles, shapeHelper, stageReady, validateStage,
} from './gridLoadsLogic';
import type { ServerRefusal } from './gridLoadsLogic';

// The "Stage a book" panel: shape + effective month + the shape's .xlsx
// file(s) (+ a note) - one dropzone per file the SERVER says the layout
// takes (one for most; a grid read from several files gets one each)
// -> POST /api/grids/loads/ -> a LINTED or REFUSED batch. Staging writes
// NOTHING to the grids - the result is a lint report. The dropzone is the
// Closure / Reconcile recipe (hidden file input over a dashed zone, drag
// state, has-file state); the fields are the Calc Config field recipe. The
// panel is rendered only when the server said `can_stage`; a 403 on the
// POST (the role changed under the session) renders verbatim AND asks the
// screen to re-read, which removes the panel.

function BookGlyph() {
  return (
    <svg width="18" height="18" viewBox="0 0 17 17" fill="none" stroke="currentColor"
      strokeWidth={1.5} strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
      <path d="M4.5 14.5h8a1 1 0 0 0 1-1V6l-3.5-3.5h-5.5a1 1 0 0 0-1 1v10a1 1 0 0 0 1 1z" />
      <path d="M10 2.5V6h3.5" />
      <path d="M8.5 12.2V8.2M6.8 9.9l1.7-1.7 1.7 1.7" />
    </svg>
  );
}

/** One file of the layout: the dropzone, its picked state and its own
 *  instant check. The panel owns the picked file; this owns the input. */
function BookDrop({ n, total, slot, file, busy, maxBytes, mbText, onPick }: {
  n: number;
  total: number;
  slot: GridLoadFileSlot;
  file: File | null;
  busy: boolean;
  maxBytes: number;
  mbText: string;
  onPick: (f: File | null) => void;
}) {
  const [fileErr, setFileErr] = useState<string | null>(null);
  const [drag, setDrag] = useState(false);
  const inputRef = useRef<HTMLInputElement>(null);
  const suffix = n === 1 ? '' : '-' + n;
  const multi = total > 1;

  function pick(f: File | null) {
    if (busy || !f) return;
    const err = fileError(f, maxBytes);
    if (err) {
      setFileErr(err); onPick(null);
      if (inputRef.current) inputRef.current.value = '';
      return;
    }
    setFileErr(null); onPick(f);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDrag(false);
    pick(e.dataTransfer.files?.[0] ?? null);
  }

  return (
    <div className="gl-field">
      <span className="gl-label" id={'book-label' + suffix}>
        {multi ? `File ${n} of ${total}` : 'Book'}{' '}
        <span className="gl-label-hint">
          {G.middot} {multi ? slot.label : `one .xlsx, under ${mbText} MB`}
        </span>
      </span>
      <div
        className={'gl-drop' + (drag ? ' drag' : '') + (file ? ' has-file' : '')}
        onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
        onDragLeave={() => setDrag(false)}
        onDrop={onDrop}
      >
        <input
          ref={inputRef}
          id={'book-file' + suffix}
          type="file"
          accept=".xlsx"
          className="gl-drop-input"
          disabled={busy}
          aria-labelledby={'book-label' + suffix}
          aria-describedby={fileErr ? 'book-file-err' + suffix : undefined}
          onChange={(e) => pick(e.target.files?.[0] ?? null)}
        />
        {file ? (
          <div className="gl-drop-picked">
            <div className="gl-drop-file">
              <span className="gl-drop-glyph ink"><BookGlyph /></span>
              <div style={{ minWidth: 0 }}>
                <div className="gl-drop-name">{file.name}</div>
                <div className="gl-drop-size gl-mono">
                  {bytesText(file.size)} bytes {G.middot} .xlsx
                </div>
              </div>
            </div>
            <div className="gl-drop-actions">
              <button type="button" className="btn btn-secondary gl-btn-sm"
                disabled={busy} onClick={() => inputRef.current?.click()}>
                Replace
              </button>
              <span className="gl-hint">Nothing is read until you lint.</span>
            </div>
          </div>
        ) : (
          <label htmlFor={'book-file' + suffix} className="gl-drop-label">
            <span className="gl-drop-glyph"><BookGlyph /></span>
            <span className="gl-drop-hint">
              Drop the <strong>.xlsx</strong> {multi ? 'file' : 'book'} here, or <u>browse</u>
            </span>
            <span className="gl-drop-rule gl-mono">
              .xlsx {G.middot} max {bytesText(maxBytes)} bytes
            </span>
          </label>
        )}
      </div>
      {fileErr ? (
        <div id={'book-file-err' + suffix} className="gl-field-error" role="alert">
          <span aria-hidden="true">{G.triangle}</span> {fileErr}
        </div>
      ) : null}
    </div>
  );
}

export function StagePanel({ index, cycle, defaultOpen, onStaged, onRefused }: {
  index: GridLoadIndex;
  cycle: string;
  defaultOpen: boolean;
  onStaged: (d: GridLoadDetail) => void;
  /** A 403 takes the panel away with it, so the refusal is handed up to
   *  the screen, which keeps saying it after this component unmounts. */
  onRefused: (refusal: ServerRefusal) => void;
}) {
  const [open, setOpen] = useState(defaultOpen);
  const [shape, setShape] = useState('');
  // No default month on purpose: the effective month is the one input a
  // plausible guess can put a whole book under ("wrong month picked" is the
  // spec's own abandon reason). The button stays disabled until it is picked.
  const [month, setMonth] = useState('');
  const [note, setNote] = useState('');
  // One entry per file the chosen layout takes, by position.
  const [files, setFiles] = useState<(File | null)[]>([]);
  // Bumped after a stage so every dropzone starts empty again.
  const [round, setRound] = useState(0);
  const [busy, setBusy] = useState(false);
  const [refusal, setRefusal] = useState<ServerRefusal | null>(null);

  const maxBytes = index.max_book_bytes > 0 ? index.max_book_bytes : DEFAULT_MAX_BOOK_BYTES;
  const chosen = index.shapes.find((s) => s.code === shape);
  const helper = shapeHelper(chosen);
  const slots = shapeFiles(chosen);
  const picked = slots.map((_s, i) => files[i] ?? null);
  const errors = validateStage({
    shape, month, file: picked[0], more: picked.slice(1),
    moreLabels: slots.slice(1).map((s) => s.label), note, maxBytes,
  });
  const ready = stageReady(errors);
  const missing = missingParts(errors);
  const mb = maxBytes / (1024 * 1024);
  const mbText = Number.isInteger(mb) ? String(mb) : mb.toFixed(1);

  function pick(i: number, f: File | null) {
    setRefusal(null);
    setFiles((prev) => {
      const next = slots.map((_s, k) => prev[k] ?? null);
      next[i] = f;
      return next;
    });
  }

  async function lint() {
    const ready_files = picked.filter((f): f is File => !!f);
    if (!ready || ready_files.length !== slots.length || busy) return;
    setBusy(true); setRefusal(null);
    try {
      const d = await api.stageGridLoad(ready_files, shape, month, note.trim());
      // The batch exists now; the next book (the other slab, same month)
      // keeps the shape and month for the operator to change.
      setFiles([]); setNote(''); setRound((r) => r + 1);
      onStaged(d);
    } catch (e) {
      const r: ServerRefusal = e instanceof ApiError
        ? { code: e.status ? String(e.status) : '', message: e.message }
        : { code: '', message: 'Could not reach the server. Try again.' };
      setRefusal(r);
      // A 403 means the role changed under the session: the screen re-reads
      // (which removes this panel), so it must own the refusal from here.
      if (e instanceof ApiError && e.status === 403) onRefused(r);
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className="gl-panel" aria-label="Stage a book" aria-busy={busy || undefined}>
      <button type="button" className="gl-panel-toggle" aria-expanded={open}
        aria-controls="stage-body" onClick={() => setOpen((o) => !o)}>
        <span className="gl-panel-titles">
          <span className="gl-panel-title">Stage a book</span>
          <span className="gl-panel-sub">
            shape + month + .xlsx {G.arrow} lint report {G.middot} staging writes
            nothing to the grids
          </span>
        </span>
        <span className={'gl-caret' + (open ? ' open' : '')} aria-hidden="true">{G.caretDown}</span>
      </button>

      {open ? (
        <form id="stage-body" className="gl-panel-body"
          onSubmit={(e) => { e.preventDefault(); void lint(); }}>
          <div className="gl-stage-grid">
            <div className="gl-stage-fields">
              <div className="gl-field">
                <label className="gl-label" htmlFor="shape-select">
                  Shape <span className="gl-label-hint">{G.middot} the declared book layout</span>
                </label>
                <select id="shape-select" className="gl-input" value={shape} disabled={busy}
                  onChange={(e) => {
                    // A different layout takes different files.
                    setShape(e.target.value); setFiles([]); setRefusal(null);
                  }}>
                  <option value="">Choose the book&apos;s shape</option>
                  {index.shapes.map((s) => (
                    <option key={s.code} value={s.code}>{s.label} - slab {s.slab_code}</option>
                  ))}
                </select>
                <div className="gl-hint gl-shape-help">
                  {helper ? (
                    <>
                      <span>Parses</span>
                      {helper.parsed.map((id) => (
                        <span key={id} className="gl-chip">{id}</span>
                      ))}
                      <span>
                        {G.middot} enumerates {plural(helper.enumerated, 'secondary block')},
                        never priced from here
                      </span>
                    </>
                  ) : (
                    'Each shape declares which sheets a book must have and which blocks are parsed.'
                  )}
                </div>
                <div className="gl-hint gl-layout-note" id="layout-note">{NEW_LAYOUT_NOTE}</div>
              </div>

              <div className="gl-stage-row">
                <div className="gl-field">
                  <label className="gl-label" htmlFor="month-input">Effective month</label>
                  {/* No `min`: the server accepts any month, and a client
                      bound the server does not have would refuse a real
                      book in the browser's own words. */}
                  <input id="month-input" type="month" className="gl-input gl-input-mono"
                    value={month} disabled={busy}
                    onChange={(e) => { setMonth(e.target.value); setRefusal(null); }} />
                  <div className="gl-hint">
                    Rates take effect on the 1st{cycle ? ` ${G.middot} the cycle in the top bar is only a view` : ''}.
                  </div>
                </div>
                <div className="gl-field">
                  <label className="gl-label" htmlFor="note-input">
                    Note <span className="gl-label-hint">{G.middot} optional {G.middot} why this load / sign-off ref</span>
                  </label>
                  <input id="note-input" type="text" className="gl-input" maxLength={TEXT_MAX}
                    value={note} disabled={busy} placeholder="Why this load / sign-off ref"
                    onChange={(e) => setNote(e.target.value)} />
                </div>
              </div>
            </div>

            <div className={'gl-drops' + (slots.length > 1 ? ' multi' : '')}>
              {slots.map((slot, i) => (
                // Keyed on the layout and the round: a new layout or a
                // finished stage starts every dropzone empty.
                <BookDrop key={shape + ':' + round + ':' + slot.key}
                  n={i + 1} total={slots.length} slot={slot} file={picked[i]}
                  busy={busy} maxBytes={maxBytes} mbText={mbText}
                  onPick={(f) => pick(i, f)} />
              ))}
            </div>
          </div>

          <div className="gl-stage-actions">
            <button id="stage-btn" type="submit" className="btn btn-primary"
              disabled={!ready || busy} aria-busy={busy || undefined}>
              {busy ? 'Linting...' : 'Lint this book'}
            </button>
            <span className="gl-hint">
              {busy
                ? 'Uploading and reading the book against its shape. The panel is locked until the report is back.'
                : missing.length > 0
                  // A disabled button always says what it is waiting for
                  // (the spec's own messages; the file rule renders at the
                  // dropzone, so it is not repeated here).
                  ? missing.join(' ')
                  : 'Staging writes nothing to the grids. The result is a lint report, reviewable before any load.'}
            </span>
          </div>

          {refusal ? (
            <div className="gl-server-error" role="alert">
              {refusal.code ? <span className="gl-err-code">{refusal.code}</span> : null}
              <div>
                {refusal.message}
                <div className="gl-err-sub">
                  No batch was created. Your shape, month, {plural(slots.length, 'file')} and note are kept.
                </div>
              </div>
            </div>
          ) : null}
        </form>
      ) : null}
    </section>
  );
}
