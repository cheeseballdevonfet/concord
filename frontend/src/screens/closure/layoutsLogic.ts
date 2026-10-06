// Pure logic for the Upload layouts section (OPERABILITY-1 slice D; mockup
// OPS-D). The server decides everything that matters: the canonical
// vocabulary, which fields are required, which are attributes, the findings
// and their severities, and whether an act is offered. This module only
// orders, labels, counts and formats what it was sent - and works out what
// the operator has changed so far, so the form can say it before the server
// does.
import type {
  LintCounts, LintFinding, LintSeverity, TemplateChangeCounts, TemplateDiff, TemplateProposalDetail,
  TemplateProposalRow, TemplateProposalStatus, UploadLayout, UploadLayoutIndex,
} from '../../api/types';
import { DASH, dateTimeLabel, dateTimeShort } from '../../lib/format';
import { G } from '../../lib/glyphs';

export const NAME_MAX = 200;
export const LABEL_MAX = 200;
export const NOTE_MAX = 500;
/** Mirrors template_edits.MAX_SAMPLE_BYTES until the index says otherwise. */
export const DEFAULT_MAX_SAMPLE_BYTES = 12 * 1024 * 1024;

export interface ServerRefusal { code: string; message: string; }

/** Everything the section says per proposal status, in ONE exhaustive switch
 *  (a new TemplateProposalStatus member is a compile error here, never a
 *  silent gap). Applied is the only green; nothing here is red, because a
 *  discarded proposal changed nothing. */
export interface ProposalStatusMeta { label: string; fg: string; bg: string; }
export function proposalStatusMeta(status: TemplateProposalStatus): ProposalStatusMeta {
  switch (status) {
    case 'PROPOSED':
      return { label: 'Proposed', fg: 'var(--ink)', bg: 'var(--chip-strong)' };
    case 'APPLIED':
      return { label: 'Applied', fg: 'var(--ok)', bg: 'var(--ok-bg)' };
    case 'DISCARDED':
      return { label: 'Discarded', fg: 'var(--faint)', bg: 'var(--chip)' };
    default:
      // A status this build does not know (a server ahead of it): shown AS
      // its code, never a blank chip and never a guessed state.
      return { label: String(status), fg: 'var(--ink)', bg: 'var(--chip)' };
  }
}

/** The four diff groups, in the order the review reads them: what moves
 *  first (the dangerous one), then what is dropped, then what is gained,
 *  then the settings. `hold` marks the groups that get the hold treatment
 *  when they are non-empty. */
export type DiffGroupKey = 'repointed' | 'unmapped' | 'added' | 'settings_changed';
export interface DiffGroupMeta { key: DiffGroupKey; label: string; hint: string; }
export const DIFF_GROUPS: DiffGroupMeta[] = [
  { key: 'repointed', label: 'REPOINTED',
    hint: 'reads a different column from now on' },
  { key: 'unmapped', label: 'UNMAPPED',
    hint: 'reads nothing from now on' },
  { key: 'added', label: 'ADDED',
    hint: 'was not read before' },
  { key: 'settings_changed', label: 'SHEET / HEADER / SOURCE / DATES',
    hint: 'decides whether the file can be read at all' },
];

export interface DiffItem {
  field: string;
  was: string;
  becomes: string;
  required: boolean;
  dropped: boolean;      // the "becomes" side is nothing
}
export interface DiffGroup extends DiffGroupMeta { items: DiffItem[]; }

const NOTHING = 'no column';

/** The diff as the review renders it: one list per group, each item saying
 *  what the field WAS and what it BECOMES - in words, so the change reads
 *  without colour. */
export function diffGroups(diff: TemplateDiff | undefined,
                           required: string[],
                           sources: { code: string; label: string }[] = []): DiffGroup[] {
  // A changed `source` shows by its LABEL, the way every other source on
  // the screen does - never the raw enum code.
  const sourceLabel = (code: string) =>
    sources.find((s) => s.code === code)?.label ?? code;
  const req = new Set(required);
  const d: TemplateDiff = {
    added: diff?.added ?? {},
    repointed: diff?.repointed ?? {},
    unmapped: diff?.unmapped ?? {},
    settings_changed: diff?.settings_changed ?? {},
  };
  return DIFF_GROUPS.map((g) => {
    let items: DiffItem[] = [];
    if (g.key === 'repointed') {
      items = Object.entries(d.repointed).map(([field, pair]) => ({
        field, was: pair[0], becomes: pair[1],
        required: req.has(field), dropped: false,
      }));
    } else if (g.key === 'unmapped') {
      items = Object.entries(d.unmapped).map(([field, was]) => ({
        field, was, becomes: NOTHING, required: req.has(field), dropped: true,
      }));
    } else if (g.key === 'added') {
      items = Object.entries(d.added).map(([field, becomes]) => ({
        field, was: NOTHING, becomes, required: req.has(field), dropped: false,
      }));
    } else {
      items = Object.entries(d.settings_changed).map(([field, pair]) => ({
        field,
        was: field === 'source' ? sourceLabel(String(pair[0])) : String(pair[0]),
        becomes: field === 'source' ? sourceLabel(String(pair[1])) : String(pair[1]),
        required: false, dropped: false,
      }));
    }
    items.sort((a, b) => a.field.localeCompare(b.field));
    return { ...g, items };
  });
}

export function totalChanges(counts: TemplateChangeCounts | undefined): number {
  if (!counts) return 0;
  return counts.added + counts.repointed + counts.unmapped + counts.settings;
}

/** One line naming what a proposal does, for the list row. */
export function changeSummary(counts: TemplateChangeCounts | undefined,
                              createsTemplate: boolean): string {
  if (createsTemplate) return 'creates this layout';
  const parts: string[] = [];
  if (counts?.repointed) parts.push(plural(counts.repointed, 'field') + ' repointed');
  if (counts?.unmapped) parts.push(plural(counts.unmapped, 'field') + ' unmapped');
  if (counts?.added) parts.push(plural(counts.added, 'field') + ' added');
  if (counts?.settings) parts.push(plural(counts.settings, 'setting') + ' changed');
  return parts.length ? parts.join(', ') : 'no change';
}

/** One severity's count off the server's partial counts map. */
export function countOfSeverity(counts: LintCounts | undefined,
                                severity: LintSeverity): number {
  const n = counts?.[severity];
  return typeof n === 'number' && Number.isFinite(n) ? n : 0;
}

export function plural(n: number, noun: string): string {
  return `${n} ${noun}${n === 1 ? '' : 's'}`;
}

export function bytesText(n: number | null | undefined): string {
  return typeof n === 'number' && Number.isFinite(n) ? n.toLocaleString('en-US') : DASH;
}

export function md5Short(md5: string | null | undefined): string {
  if (!md5) return DASH;
  return md5.length <= 12 ? md5 : md5.slice(0, 4) + G.ellipsis + md5.slice(-4);
}

export function whenText(iso: string | null | undefined): string {
  return iso ? dateTimeShort(iso) : '';
}
export function whenFull(iso: string | null | undefined): string {
  if (!iso) return '';
  const time = iso.split('T')[1]?.slice(0, 5) ?? '';
  return dateTimeLabel(iso) + (time ? ', ' + time : '');
}

export function actorName(a: { name: string; username: string } | null | undefined): string {
  return a ? (a.name || a.username) : '';
}

/** The two acts a proposal has been through, for the review head. */
export interface ProposalStep { key: string; label: string; by: string; at: string; full: string; done: boolean; }
export function proposalSteps(p: TemplateProposalRow): ProposalStep[] {
  const closedLabel = p.status === 'APPLIED' ? 'APPLIED'
    : p.status === 'DISCARDED' ? 'DISCARDED' : 'NOT YET DECIDED';
  return [
    { key: 'proposed', label: 'PROPOSED', by: actorName(p.created_by),
      at: whenText(p.created_at), full: whenFull(p.created_at), done: true },
    { key: 'closed', label: closedLabel,
      by: p.closed_at ? actorName(p.closed_by) : 'waiting for a reviewer',
      at: whenText(p.closed_at), full: whenFull(p.closed_at),
      done: !!p.closed_at },
  ];
}

/** The layout the section opens on: a valid requested id, else the first. */
export function defaultLayout(layouts: UploadLayout[], requested: number | null): number | null {
  if (requested !== null && layouts.some((l) => l.id === requested)) return requested;
  return layouts[0]?.id ?? null;
}

export function proposalsFor(all: TemplateProposalRow[], layoutId: number | null,
                             includeNew = false): TemplateProposalRow[] {
  return all.filter((p) => (p.template_id === layoutId
    || (includeNew && p.template_id === null)));
}

/** The choices a column dropdown offers from the file's own header row:
 *  each DISTINCT label once, in the file's order, with the ones the file
 *  carries more than once marked. A repeated label used to be listed twice
 *  (two options with one value, and two React children with one key) - and
 *  mapping a field to it is refused at upload, so the option says so. */
export interface HeaderOption { value: string; label: string; repeated: boolean }
export function headerOptions(headers: string[]): HeaderOption[] {
  const count = new Map<string, number>();
  for (const h of headers) count.set(h, (count.get(h) ?? 0) + 1);
  return Array.from(count.entries()).map(([h, n]) => ({
    value: h,
    label: n > 1 ? `${h} (in the file ${n} times - refused at upload)` : h,
    repeated: n > 1,
  }));
}

/** The OPEN proposals that CREATE a layout. They have no stored row to hang
 *  under, and the Proposals tab is per layout - so the list shows them as
 *  rows of their own. Without this the reviewer who must apply one cannot
 *  reach it: only the proposer ever saw it, in the pane that opened straight
 *  after proposing (found 2026-10-06, acting as Finance on the August
 *  testing file). Decided ones are not listed: an applied one IS a layout
 *  row by then, and a discarded one is no longer waiting on anyone. */
export function newLayoutProposals(all: TemplateProposalRow[]): TemplateProposalRow[] {
  return all.filter((p) => p.template_id === null && p.status === 'PROPOSED');
}

/** How the Columns tab lists a layout: mapped fields in the canonical order
 *  the SERVER sent, then the unmapped ones. A field the server does not know
 *  (an older row carrying a retired key) is listed too - never dropped from
 *  the view of what the row actually holds. */
export interface ColumnRow {
  field: string; label: string; required: boolean; attribute: boolean; mapped: boolean;
}
export function columnRows(layout: UploadLayout | null, index: UploadLayoutIndex | null): {
  mapped: ColumnRow[]; unmapped: ColumnRow[];
} {
  if (!layout) return { mapped: [], unmapped: [] };
  const canonical = index?.canonical_fields ?? Object.keys(layout.column_map);
  const req = new Set(index?.required_fields ?? []);
  const attr = new Set(index?.attribute_fields ?? []);
  const map = layout.column_map ?? {};
  const known = new Set(canonical);
  const order = [...canonical, ...Object.keys(map).filter((f) => !known.has(f))];
  const mapped: ColumnRow[] = [];
  const unmapped: ColumnRow[] = [];
  for (const field of order) {
    const row: ColumnRow = {
      field, label: map[field] ?? '', required: req.has(field),
      attribute: attr.has(field), mapped: !!map[field],
    };
    (row.mapped ? mapped : unmapped).push(row);
  }
  return { mapped, unmapped };
}

// ---- the propose form ---------------------------------------------------------

export interface FormState {
  templateId: number | null;
  name: string;
  source: string;
  sheetName: string;
  headerRow: string;          // kept as text so a half-typed value is legal
  dateFormat: string;         // '' = undeclared (UPLOAD-LAYOUT-DATE-1)
  map: Record<string, string>;
  note: string;
}

// The date order a layout declares. Values mirror models.SourceDateFormat;
// '' is UNDECLARED - an ambiguous date is then refused at upload, never
// read one way by default.
export const DATE_FORMAT_OPTIONS:
  ReadonlyArray<{ value: string; label: string }> = [
    { value: '', label: 'Not declared' },
    { value: 'DAY_FIRST', label: 'Day first (31-12-2026)' },
    { value: 'MONTH_FIRST', label: 'Month first (12-31-2026)' },
  ];

export function dateFormatLabel(code: string): string {
  return DATE_FORMAT_OPTIONS.find((o) => o.value === code)?.label
    ?? 'Not declared';
}

/** The form's starting point: the live layout as it stands (an edit), or an
 *  empty map (a new layout). */
export function formFromLayout(layout: UploadLayout | null,
                               index: UploadLayoutIndex | null): FormState {
  const source = layout?.source ?? index?.sources[0]?.code ?? '';
  return {
    templateId: layout?.id ?? null,
    name: layout?.name ?? '',
    source,
    sheetName: layout?.sheet_name ?? '',
    headerRow: String(layout?.header_row_index ?? 0),
    dateFormat: layout?.date_format ?? '',
    map: { ...(layout?.column_map ?? {}) },
    note: '',
  };
}

export interface FormErrors {
  name?: string; sheetName?: string; headerRow?: string; note?: string;
  labels?: Record<string, string>;
}

export const FORM_TEXT = {
  name: 'Name this layout.',
  nameLong: `At most ${NAME_MAX} characters.`,
  headerRow: 'Which row holds the headers? A whole number from 0 to 1000.',
  label: 'Pick the column this field reads.',
  labelLong: `At most ${LABEL_MAX} characters.`,
  control: 'A label cannot contain a tab or a line break.',
  note: `At most ${NOTE_MAX} characters.`,
  sheetLong: `At most ${NAME_MAX} characters.`,
  reason: 'Say why - it is recorded.',
} as const;

/** The server refuses ANY control character (template_edits._clean_text).
 *  Checked by code point rather than a regex: a control character INSIDE
 *  a pattern is exactly what the linter (rightly) refuses to read. */
function hasControlChar(text: string): boolean {
  for (let i = 0; i < text.length; i += 1) {
    const code = text.charCodeAt(i);
    if (code < 32 || code === 127) return true;
  }
  return false;
}

/** Every client-side rule mirrors one the server enforces (template_edits'
 *  _clean_text / _clean_map / _clean_header_row). The server is still the
 *  enforcement point; this only spares a round trip. */
export function validateForm(form: FormState, isNew: boolean): FormErrors {
  const errors: FormErrors = {};
  if (isNew) {
    const name = form.name.trim();
    if (!name) errors.name = FORM_TEXT.name;
    else if (name.length > NAME_MAX) errors.name = FORM_TEXT.nameLong;
    else if (hasControlChar(name)) errors.name = FORM_TEXT.control;
  }
  if (form.sheetName.length > NAME_MAX) errors.sheetName = FORM_TEXT.sheetLong;
  else if (hasControlChar(form.sheetName)) errors.sheetName = FORM_TEXT.control;
  const row = form.headerRow.trim();
  if (!/^\d+$/.test(row) || Number(row) > 1000) errors.headerRow = FORM_TEXT.headerRow;
  if (form.note.length > NOTE_MAX) errors.note = FORM_TEXT.note;
  const labels: Record<string, string> = {};
  for (const [field, label] of Object.entries(form.map)) {
    if (!label.trim()) labels[field] = FORM_TEXT.label;
    else if (label.length > LABEL_MAX) labels[field] = FORM_TEXT.labelLong;
    else if (hasControlChar(label)) labels[field] = FORM_TEXT.control;
  }
  if (Object.keys(labels).length) errors.labels = labels;
  return errors;
}

export function formValid(errors: FormErrors): boolean {
  return Object.keys(errors).length === 0;
}

/** What the operator has changed so far, computed the same way the server
 *  computes it - so the form can say "nothing has changed yet" instead of
 *  posting a proposal that proposes nothing. A NEW layout is all-added. */
export function pendingChanges(form: FormState, layout: UploadLayout | null): TemplateChangeCounts {
  const live = layout?.column_map ?? {};
  const counts = { added: 0, repointed: 0, unmapped: 0, settings: 0 };
  for (const [field, label] of Object.entries(form.map)) {
    const current = live[field];
    if (current === undefined) counts.added += 1;
    else if (current !== label) counts.repointed += 1;
  }
  for (const field of Object.keys(live)) {
    if (form.map[field] === undefined) counts.unmapped += 1;
  }
  if (layout) {
    if (form.sheetName !== layout.sheet_name) counts.settings += 1;
    if (Number(form.headerRow) !== layout.header_row_index) counts.settings += 1;
    if (form.dateFormat !== (layout.date_format ?? '')) counts.settings += 1;
    if (form.source !== layout.source) counts.settings += 1;
    if (!layout.is_active) counts.settings += 1;
  }
  return counts;
}

/** The line under a disabled Propose button: what is missing, in the same
 *  words the field errors use. A button that will not move must say why. */
export function submitBlockers(form: FormState, layout: UploadLayout | null,
                               isNew: boolean): string[] {
  const errors = validateForm(form, isNew);
  const out: string[] = [];
  if (errors.name) out.push(errors.name);
  if (errors.sheetName) out.push(errors.sheetName);
  if (errors.headerRow) out.push(errors.headerRow);
  if (errors.note) out.push(errors.note);
  if (errors.labels) {
    const fields = Object.keys(errors.labels).sort();
    out.push(`${plural(fields.length, 'field')} need a column: ${fields.join(', ')}.`);
  }
  if (out.length === 0 && totalChanges(pendingChanges(form, layout)) === 0) {
    out.push(isNew
      ? 'Map at least one field before proposing a new layout.'
      : 'Nothing has changed yet - a proposal must change something.');
  }
  return out;
}

/** The file rule, worded from the server's own cap. */
export function sampleRule(maxBytes: number): string {
  const mb = maxBytes / (1024 * 1024);
  const shown = Number.isInteger(mb) ? String(mb) : mb.toFixed(1);
  return `Choose the .xlsx sample (under ${shown} MB).`;
}

/** The only client-side sample rules are the SERVER's: a non-empty file
 *  within `max_sample_bytes`. The extension is deliberately NOT checked -
 *  the server decides readability from the archive's own bytes (a real
 *  export can arrive misnamed), and its refusal renders verbatim. */
export function sampleError(file: { name: string; size: number } | null,
                            maxBytes: number): string | null {
  if (!file) return null;
  if (!(file.size > 0)) return "That file is empty. Choose the client's workbook.";
  if (file.size > maxBytes) return sampleRule(maxBytes);
  return null;
}

/** Up to three values of the column a field now reads, as the server sent
 *  them ON the finding (`values`). Read STRUCTURALLY - never parsed back out
 *  of the message, which is a sentence written for a person and free to be
 *  reworded. */
export function sampleValuesFor(findings: LintFinding[] | undefined,
                                field: string): string[] {
  const finding = (findings ?? []).find(
    (f) => f.code === 'field_repointed' && f.where === field);
  return finding?.values ?? [];
}

export function findingsSorted(findings: LintFinding[] | undefined): LintFinding[] {
  const order = ['BLOCKING', 'WARN', 'INFO'];
  return [...(findings ?? [])].sort(
    (a, b) => order.indexOf(a.severity) - order.indexOf(b.severity));
}

/** Why the Apply control is absent, when it is. Null when it is offered, or
 *  when the proposal is closed (the terminal note covers that). */
export function applyAbsentReason(p: TemplateProposalRow, canApply: boolean): string | null {
  if (p.status !== 'PROPOSED' || p.actions.apply) return null;
  if (p.blocking) {
    return 'This proposal cannot be applied while it has a BLOCKING finding. '
      + 'Discard it and propose the map again against the file.';
  }
  if (p.stale) {
    return 'The layout changed after this was reviewed, so this diff no longer '
      + 'describes it. Propose the change again against the layout as it stands now.';
  }
  if (!canApply) {
    return 'Only Finance and Admin can apply a layout change.';
  }
  return null;
}

export function terminalNote(p: TemplateProposalRow): string | null {
  switch (p.status) {
    case 'APPLIED':
      return 'Applied. Every upload of this layout from now on reads these '
        + 'columns; policies already loaded keep the values they were loaded with.';
    case 'DISCARDED':
      return 'Discarded. The layout was never touched.';
    default:
      return null;
  }
}

export function barHint(p: TemplateProposalDetail): string {
  const n = totalChanges(p.change_counts);
  if (p.creates_template) {
    return 'Applying creates the layout. Nothing reads it until someone picks '
      + 'it at upload.';
  }
  return `Applying moves ${plural(n, 'thing')} for every future upload of this layout.`;
}
