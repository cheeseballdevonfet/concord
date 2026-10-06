import { useRef, useState } from 'react';
import type { DragEvent } from 'react';
import type {
  ProposeTemplateBody, TemplateSamplePeek, UploadLayout, UploadLayoutIndex,
} from '../../api/types';
import { ApiError, api } from '../../api/client';
import { G } from '../../lib/glyphs';
import {
  DATE_FORMAT_OPTIONS, DEFAULT_MAX_SAMPLE_BYTES, LABEL_MAX, NAME_MAX, NOTE_MAX,
  bytesText,
  formFromLayout, headerOptions, pendingChanges, plural, sampleError, submitBlockers,
  totalChanges, validateForm,
} from './layoutsLogic';
import type { FormState, ServerRefusal } from './layoutsLogic';

// The propose form (OPS-D states 4-6, 14). Its one job is to make the
// operator pick a column THAT IS REALLY THERE: attaching the client's own
// file turns every label control into a picker over that file's header row,
// with up to three of the values each column holds - which is how 'Partner
// Name' (the cleaned name) is told apart from 'Partner Name raw'. Without a
// sample the controls stay free text and the form SAYS that nothing can be
// checked. Nothing here writes: the POST creates a proposal, and a proposal
// changes no layout.

interface Props {
  index: UploadLayoutIndex;
  layout: UploadLayout | null;      // null = a NEW layout
  onProposed: (id: number) => void;
  onCancel: () => void;
}

export function LayoutForm({ index, layout, onProposed, onCancel }: Props) {
  const isNew = layout === null;
  const [form, setForm] = useState<FormState>(() => formFromLayout(layout, index));
  const [file, setFile] = useState<File | null>(null);
  const [peek, setPeek] = useState<TemplateSamplePeek | null>(null);
  const [fileError, setFileError] = useState<string | null>(null);
  const [reading, setReading] = useState(false);
  const [drag, setDrag] = useState(false);
  const [touched, setTouched] = useState(false);
  const [busy, setBusy] = useState(false);
  const [refusal, setRefusal] = useState<ServerRefusal | null>(null);
  const inputRef = useRef<HTMLInputElement>(null);
  // Sheet and header row can each start a re-read; only the LAST one may
  // land, or the pickers would offer another sheet's columns.
  const peekToken = useRef(0);

  const maxBytes = index.max_sample_bytes > 0 ? index.max_sample_bytes
    : DEFAULT_MAX_SAMPLE_BYTES;
  const errors = validateForm(form, isNew);
  const blockers = submitBlockers(form, layout, isNew);
  const changes = pendingChanges(form, layout);
  const headers = peek?.header ?? [];
  const canPick = headers.length > 0;

  function patch(next: Partial<FormState>) {
    setRefusal(null);
    setForm((f) => ({ ...f, ...next }));
  }
  function setLabel(field: string, label: string) {
    setRefusal(null);
    setForm((f) => {
      const map = { ...f.map };
      if (label) map[field] = label; else delete map[field];
      return { ...f, map };
    });
  }

  async function readSample(f: File, sheet: string, headerRow: string) {
    const token = ++peekToken.current;
    setReading(true); setFileError(null); setRefusal(null);
    try {
      const body = await api.readTemplateSample(f, sheet, Number(headerRow) || 0);
      if (token !== peekToken.current) return;      // a newer read won
      setPeek(body);
      // The file decides the sheet when the form had none (or an unknown
      // one): the sheet is pinned by NAME, and this is the file's own list.
      if (!body.sheet_found || !sheet) patch({ sheetName: body.sheet });
    } catch (e) {
      if (token !== peekToken.current) return;
      setPeek(null);
      setFileError(e instanceof ApiError ? e.message
        : 'The sample could not be read. Check the file and try again.');
    } finally {
      if (token === peekToken.current) setReading(false);
    }
  }

  function pick(f: File | null) {
    if (busy || !f) return;
    const err = sampleError({ name: f.name, size: f.size }, maxBytes);
    if (err) {
      setFileError(err); setFile(null); setPeek(null);
      if (inputRef.current) inputRef.current.value = '';
      return;
    }
    setFile(f);
    void readSample(f, form.sheetName, form.headerRow);
  }

  function onDrop(e: DragEvent<HTMLDivElement>) {
    e.preventDefault();
    setDrag(false);
    pick(e.dataTransfer.files?.[0] ?? null);
  }

  async function submit() {
    setTouched(true);
    if (blockers.length > 0 || busy) return;
    setBusy(true); setRefusal(null);
    try {
      const body: ProposeTemplateBody = {
        template_id: form.templateId,
        name: form.name.trim() || (layout?.name ?? ''),
        source: form.source,
        sheet_name: form.sheetName.trim(),
        header_row_index: Number(form.headerRow),
        date_format: form.dateFormat,
        column_map: form.map,
        note: form.note.trim(),
      };
      const proposal = await api.proposeTemplate(body, file);
      onProposed(proposal.id);
    } catch (e) {
      setRefusal(e instanceof ApiError
        ? { code: e.status ? String(e.status) : '', message: e.message }
        : { code: '', message: 'Could not reach the server. Try again.' });
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="ul-form" aria-label={isNew ? 'Propose a new layout' : 'Propose a layout change'}
      aria-busy={busy || undefined}
      onSubmit={(e) => { e.preventDefault(); void submit(); }}>
      <div className="ul-form-head">
        <div className="ul-form-title">
          {isNew ? 'New layout' : 'Propose a change to ' + layout.name}
        </div>
        <div className="ul-form-helper">
          Nothing is written until someone applies the proposal this makes.
          Attach the client&apos;s own file and every column is checked against
          its header row.
        </div>
      </div>

      <div className="ul-form-body">
        <div className="ul-form-grid">
          {/* ---- the sample ---- */}
          <div className="cl-field">
            <span className="cl-field-label" id="ul-sample-label">
              Sample of the file{' '}
              <span className="ul-muted">{G.middot} one .xlsx {G.middot} optional, strongly encouraged</span>
            </span>
            <div
              className={'cl-dropzone ul-drop' + (drag ? ' drag' : '') + (file ? ' has-file' : '')}
              onDragOver={(e) => { e.preventDefault(); setDrag(true); }}
              onDragLeave={() => setDrag(false)}
              onDrop={onDrop}
            >
              <input
                ref={inputRef}
                id="sample-file"
                type="file"
                accept=".xlsx"
                className="cl-file-input"
                disabled={busy}
                aria-labelledby="ul-sample-label"
                aria-describedby={fileError ? 'sample-file-err' : undefined}
                onChange={(e) => pick(e.target.files?.[0] ?? null)}
              />
              {file ? (
                <div className="ul-drop-picked">
                  <div className="ul-drop-file">
                    <span className="ul-mono strong">{file.name}</span>
                    <span className="ul-mono muted">
                      {bytesText(file.size)} bytes
                      {peek ? <> {G.middot} md5 {peek.md5.slice(0, 8)}</> : null}
                    </span>
                  </div>
                  {reading ? (
                    <div className="ul-hint">Reading the header row...</div>
                  ) : peek ? (
                    <>
                      <div className="ul-chips-label">SHEETS FOUND</div>
                      <div className="ul-chips">
                        {peek.sheets.map((sh) => (
                          <span key={sh}
                            className={'ul-chip' + (sh === form.sheetName ? ' on' : '')}>
                            {sh}
                          </span>
                        ))}
                      </div>
                      <div className="ul-chips-label">
                        HEADER ROW {peek.header_row_index} HOLDS {peek.header.length} COLUMNS
                      </div>
                      <div className="ul-chips">
                        {peek.header.slice(0, 10).map((h) => (
                          <span key={h} className="ul-chip">{h}</span>
                        ))}
                        {peek.header.length > 10 ? (
                          <span className="ul-hint">
                            +{peek.header.length - 10} more
                          </span>
                        ) : null}
                      </div>
                      {peek.duplicate_headers.length > 0 ? (
                        <div className="ul-note hold">
                          <span aria-hidden="true">{G.doubleBar}</span> This file
                          carries {peek.duplicate_headers.map((d) => `'${d}'`).join(', ')}{' '}
                          more than once. A field mapped to a repeated column is
                          refused at upload.
                        </div>
                      ) : null}
                    </>
                  ) : null}
                  <div className="ul-drop-actions">
                    <button type="button" className="btn btn-secondary cl-btn-sm"
                      disabled={busy} onClick={() => inputRef.current?.click()}>
                      Replace
                    </button>
                    <span className="ul-hint">
                      Only the header row and up to three values per column are read.
                    </span>
                  </div>
                </div>
              ) : (
                <label htmlFor="sample-file" className="cl-drop-label ul-drop-label">
                  <span className="cl-drop-glyph" aria-hidden="true">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none"
                      stroke="currentColor" strokeWidth={1.6} strokeLinecap="round"
                      strokeLinejoin="round">
                      <path d="M12 16V4M7 9l5-5 5 5" />
                      <path d="M4 15v3a2 2 0 002 2h12a2 2 0 002-2v-3" />
                    </svg>
                  </span>
                  <span className="cl-drop-hint">
                    Drop the client&apos;s <strong>.xlsx</strong> here, or <u>browse</u>
                  </span>
                  <span className="ul-hint ul-mono">
                    .xlsx {G.middot} max {bytesText(maxBytes)} bytes
                  </span>
                </label>
              )}
            </div>
            {fileError ? (
              <div id="sample-file-err" className="cl-rm-err" role="alert">
                <span aria-hidden="true">{G.triangle}</span> {fileError}
              </div>
            ) : null}
          </div>

          {/* ---- name / sheet / header row / source ---- */}
          <div className="ul-form-fields">
            {isNew ? (
              <div className="cl-field">
                <label className="cl-field-label" htmlFor="ul-name">Layout name</label>
                <input id="ul-name" type="text" className="cl-rm-input" maxLength={NAME_MAX}
                  value={form.name} disabled={busy}
                  placeholder="Client closure export (Sep book)"
                  aria-invalid={touched && errors.name ? true : undefined}
                  onChange={(e) => patch({ name: e.target.value })} />
                {touched && errors.name ? (
                  <div className="cl-rm-err" role="alert">
                    <span aria-hidden="true">{G.triangle}</span> {errors.name}
                  </div>
                ) : (
                  <span className="cl-field-hint">
                    How the upload panel lists it. It cannot be renamed later.
                  </span>
                )}
              </div>
            ) : (
              <div className="cl-field">
                <span className="cl-field-label">Layout</span>
                <span className="ul-strong">{layout.name}</span>
                <span className="cl-field-hint">
                  A proposal cannot rename a layout. To use another name, propose
                  a new one.
                </span>
              </div>
            )}

            <div className="cl-field">
              <label className="cl-field-label" htmlFor="ul-sheet">Sheet</label>
              {peek && peek.sheets.length > 0 ? (
                <select id="ul-sheet" className="cl-select" value={form.sheetName}
                  disabled={busy || reading}
                  onChange={(e) => {
                    patch({ sheetName: e.target.value });
                    if (file) void readSample(file, e.target.value, form.headerRow);
                  }}>
                  {peek.sheets.map((sh) => <option key={sh} value={sh}>{sh}</option>)}
                </select>
              ) : (
                <input id="ul-sheet" type="text" className="cl-rm-input mono"
                  value={form.sheetName} disabled={busy} maxLength={NAME_MAX}
                  placeholder="Master Final Sheet"
                  aria-invalid={touched && errors.sheetName ? true : undefined}
                  onChange={(e) => patch({ sheetName: e.target.value })} />
              )}
              {touched && errors.sheetName ? (
                <div className="cl-rm-err" role="alert">
                  <span aria-hidden="true">{G.triangle}</span> {errors.sheetName}
                </div>
              ) : (
                <span className="cl-field-hint">Pinned by name, never by order.</span>
              )}
            </div>

            <div className="cl-field">
              <label className="cl-field-label" htmlFor="ul-dates">Dates in this file</label>
              <select id="ul-dates" className="cl-select" value={form.dateFormat}
                disabled={busy} onChange={(e) => patch({ dateFormat: e.target.value })}>
                {DATE_FORMAT_OPTIONS.map((o) => (
                  <option key={o.value} value={o.value}>{o.label}</option>
                ))}
              </select>
              <span className="cl-field-hint">
                A date like 05-08-2026 reads two ways. Say which way this file
                writes it, or such rows are refused at upload.
              </span>
            </div>

            <div className="ul-two">
              <div className="cl-field">
                <label className="cl-field-label" htmlFor="ul-header-row">Header row</label>
                <input id="ul-header-row" type="text" inputMode="numeric"
                  className="cl-rm-input mono" value={form.headerRow}
                  disabled={busy || reading}
                  aria-invalid={touched && errors.headerRow ? true : undefined}
                  onChange={(e) => patch({ headerRow: e.target.value })}
                  onBlur={() => { if (file) void readSample(file, form.sheetName, form.headerRow); }} />
                {touched && errors.headerRow ? (
                  <div className="cl-rm-err" role="alert">
                    <span aria-hidden="true">{G.triangle}</span> {errors.headerRow}
                  </div>
                ) : (
                  <span className="cl-field-hint">0 is the first row.</span>
                )}
              </div>
              <div className="cl-field">
                <label className="cl-field-label" htmlFor="ul-source">Source</label>
                <select id="ul-source" className="cl-select" value={form.source}
                  disabled={busy} onChange={(e) => patch({ source: e.target.value })}>
                  {index.sources.map((s) => (
                    <option key={s.code} value={s.code}>{s.label}</option>
                  ))}
                </select>
                <span className="cl-field-hint">Which upload path reads it.</span>
              </div>
            </div>
          </div>
        </div>

        {!file && !reading ? (
          <div className="ul-note hold" role="status">
            <span aria-hidden="true">{G.doubleBar}</span>
            <span>
              <strong>No sample attached.</strong> Matching is byte-exact: a label
              the file does not carry reads nothing on every row, and nothing here
              can check that without the file.
            </span>
          </div>
        ) : null}

        {/* ---- the map ---- */}
        <div className="ul-map">
          <div className="ul-map-head">
            <span className="ul-map-title">
              THE MAP {G.middot} {index.canonical_fields.length} CANONICAL FIELDS
            </span>
            <span className="ul-hint">
              {canPick ? "Pick a column from the file's own header row."
                : 'Type the header exactly as the file spells it.'}
            </span>
          </div>
          <div className="ul-map-rows mp-scroll">
            {index.canonical_fields.map((field) => {
              const value = form.map[field] ?? '';
              const required = index.required_fields.includes(field);
              const attribute = index.attribute_fields.includes(field);
              const live = layout?.column_map?.[field];
              const mark = live === undefined ? (value ? 'ADDED' : '')
                : value === '' ? 'UNMAPPED'
                  : live !== value ? 'REPOINTED' : '';
              const rowError = touched ? errors.labels?.[field] : undefined;
              const values = value ? (peek?.values?.[value] ?? []) : [];
              return (
                <div key={field}
                  className={'ul-map-row' + (mark ? ' changed' : '')}>
                  <div className="ul-map-main">
                    <span className="ul-map-field">
                      <span className="ul-mono">{field}</span>
                      {required ? <span className="ul-tag">REQUIRED</span> : null}
                      {attribute ? <span className="ul-tag faint">ATTR</span> : null}
                      {mark ? <span className="ul-tag mark">{mark}</span> : null}
                    </span>
                    {canPick ? (
                      <select
                        className="cl-select ul-picker"
                        aria-label={'Column that ' + field + ' reads'}
                        value={value}
                        disabled={busy}
                        onChange={(e) => setLabel(field, e.target.value)}
                      >
                        <option value="">{G.dash} not mapped {G.dash}</option>
                        {headerOptions(headers).map((o) => (
                          <option key={o.value} value={o.value}>{o.label}</option>
                        ))}
                        {value && !headers.includes(value) ? (
                          <option value={value}>{value} (not in this file)</option>
                        ) : null}
                      </select>
                    ) : (
                      <input
                        type="text"
                        className="cl-rm-input mono ul-picker"
                        aria-label={'Column that ' + field + ' reads'}
                        maxLength={LABEL_MAX}
                        value={value}
                        disabled={busy}
                        placeholder="not mapped"
                        aria-invalid={rowError ? true : undefined}
                        onChange={(e) => setLabel(field, e.target.value)}
                      />
                    )}
                    {value ? (
                      <button type="button" className="ul-unmap"
                        aria-label={'Unmap ' + field} title="Unmap this field"
                        disabled={busy} onClick={() => setLabel(field, '')}>
                        {G.times}
                      </button>
                    ) : <span className="ul-unmap-gap" />}
                  </div>
                  {values.length > 0 ? (
                    <div className="ul-holds">
                      <span className="ul-holds-label">THIS COLUMN HOLDS</span>
                      {values.map((v) => <span key={v} className="ul-chip">{v}</span>)}
                    </div>
                  ) : null}
                  {rowError ? (
                    <div className="cl-rm-err" role="alert">
                      <span aria-hidden="true">{G.triangle}</span> {rowError}
                    </div>
                  ) : null}
                </div>
              );
            })}
          </div>
        </div>

        <div className="cl-field">
          <label className="cl-field-label" htmlFor="ul-note">
            Note <span className="ul-muted">{G.middot} optional {G.middot} why this change / sign-off ref</span>
          </label>
          <input id="ul-note" type="text" className="cl-rm-input" maxLength={NOTE_MAX}
            value={form.note} disabled={busy}
            placeholder="Pooja's mail 03-09: use the cleaned partner column"
            onChange={(e) => patch({ note: e.target.value })} />
        </div>

        <div className="ul-form-actions">
          <button type="submit" className="btn btn-primary" id="propose-submit"
            disabled={blockers.length > 0 || busy}>
            {busy ? 'Proposing...' : isNew ? 'Propose this layout' : 'Propose this change'}
          </button>
          <button type="button" className="btn btn-secondary" disabled={busy}
            onClick={onCancel}>
            Cancel
          </button>
          <span className="ul-hint">
            {blockers.length > 0 ? blockers.join(' ')
              : `${plural(totalChanges(changes), 'change')} so far. Proposing writes nothing.`}
          </span>
        </div>

        {refusal ? (
          <div className="ul-server-error" role="alert">
            {refusal.code ? <span className="ul-err-code">{refusal.code}</span> : null}
            <div>
              {refusal.message}
              <div className="ul-err-sub">
                No proposal was created and the layout is untouched. Your sample,
                sheet, header row and every field row are kept.
              </div>
            </div>
          </div>
        ) : null}
      </div>
    </form>
  );
}
