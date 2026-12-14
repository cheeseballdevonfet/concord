// Pure logic for the Grid Loads screen (OPERABILITY-1 slice C; mockup OPS-C).
// The server decides everything that matters - which acts a batch offers
// (`actions`), which role may stage or activate (`can_stage` /
// `can_activate`), the lint findings and their severities, the version
// counts; this module only labels, orders, counts and formats what it was
// sent. Nothing here invents a status, a severity or a permission.
import type {
  CarrySample, DraftNameRefusal, GridLoadActor, GridLoadDetail, GridLoadFile,
  GridLoadFileSlot, GridLoadRow, GridLoadShape,
  GridLoadStatus, GridLoadVersion, LintBlock, LintCounts, LintFinding,
  LintSeverity, MonthTable,
} from '../../api/types';
import { DASH, dateTimeFull, dateTimeShort, monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';

/** Severity order for every list on the screen (grid_loader.SEV_*). */
export const SEVERITIES: LintSeverity[] = ['BLOCKING', 'WARN', 'INFO'];

/** Mirrors grid_month_load.NOTE_MAX - a note or an abandon reason. The server
 *  re-enforces; this only stops the obvious before a request. */
export const TEXT_MAX = 500;
/** Until the index says (grid_month_load.MAX_BOOK_BYTES). */
export const DEFAULT_MAX_BOOK_BYTES = 8 * 1024 * 1024;

export interface ServerRefusal { code: string; message: string; }

/** Everything the screen says per batch status, in ONE exhaustive switch (a
 *  new GridLoadStatus member is a compile error here, never a silent gap):
 *  the chip (text always, never colour alone - Refused is the ONLY red on
 *  the screen; Activated is the ok green; the two open states and Abandoned
 *  are neutral chips), the one-line hint beside the head chip, and whether
 *  the state is terminal. */
export interface LoadStatusMeta {
  label: string; fg: string; bg: string; hint: string; terminal: boolean;
}
export function loadStatusMeta(status: GridLoadStatus): LoadStatusMeta {
  switch (status) {
    case 'LINTED':
      return { label: 'Linted', fg: 'var(--ink)', bg: 'var(--chip-strong)',
        hint: `reviewable ${G.middot} nothing written`, terminal: false };
    case 'REFUSED':
      return { label: 'Refused', fg: 'var(--bad)', bg: 'var(--bad-bg)',
        hint: `terminal ${G.middot} a new file is a new batch`, terminal: true };
    case 'DRAFTED':
      return { label: 'Drafted', fg: 'var(--ink)', bg: 'var(--chip-strong)',
        hint: `DRAFT versions exist ${G.middot} nothing prices`, terminal: false };
    case 'ACTIVATED':
      return { label: 'Activated', fg: 'var(--ok)', bg: 'var(--ok-bg)',
        hint: `terminal ${G.middot} the engine prices from this book`, terminal: true };
    case 'ABANDONED':
      return { label: 'Abandoned', fg: 'var(--faint)', bg: 'var(--chip)',
        hint: `terminal ${G.middot} its drafts are archived`, terminal: true };
    default:
      // A status the union does not know (a server ahead of this build):
      // shown AS its code, never a blank screen and never a guessed state.
      return { label: String(status), fg: 'var(--ink)', bg: 'var(--chip)',
        hint: '', terminal: false };
  }
}

/** The finding chip per severity: BLOCKING takes the HOLD treatment (the
 *  glyph + the word + the hold tint), WARN is a plain strong chip, INFO a
 *  faint one. A severity the union does not know shows AS its code. */
export interface SeverityMeta { label: string; fg: string; bg: string; hold: boolean; }
export function severityMeta(sev: LintSeverity): SeverityMeta {
  switch (sev) {
    case 'BLOCKING':
      return { label: 'BLOCKING', fg: 'var(--hold)', bg: 'var(--hold-bg)', hold: true };
    case 'WARN':
      return { label: 'WARN', fg: 'var(--ink)', bg: 'var(--chip-strong)', hold: false };
    case 'INFO':
      return { label: 'INFO', fg: 'var(--sub)', bg: 'var(--chip)', hold: false };
    default:
      return { label: String(sev), fg: 'var(--ink)', bg: 'var(--chip)', hold: false };
  }
}

export function countOf(counts: LintCounts | undefined, sev: LintSeverity): number {
  const n = counts?.[sev];
  return typeof n === 'number' && Number.isFinite(n) ? n : 0;
}

/** An exact byte count, grouped in threes (a technical quantity, not money -
 *  the rupee figures elsewhere keep their lakh grouping). */
export function bytesText(n: number | null | undefined): string {
  return typeof n === 'number' && Number.isFinite(n) ? n.toLocaleString('en-US') : DASH;
}

/** "4c1f...e2a9" for the head; the full digest rides the element's title. */
export function md5Short(md5: string | null | undefined): string {
  if (!md5) return DASH;
  return md5.length <= 12 ? md5 : md5.slice(0, 4) + G.ellipsis + md5.slice(-4);
}

/** The file rule, worded from the server's own cap (never a hard-coded 8). */
export function fileRule(maxBytes: number): string {
  const mb = maxBytes / (1024 * 1024);
  const shown = Number.isInteger(mb) ? String(mb) : mb.toFixed(1);
  return `Choose the .xlsx book (under ${shown} MB).`;
}

export const STAGE_TEXT = {
  shape: "Choose the book's shape.",
  month: 'Pick the month these rates take effect.',
  text: `At most ${TEXT_MAX} characters.`,
  reason: 'Say why - it is recorded.',
} as const;

export interface PickedFile { name: string; size: number; }
export interface StageInput {
  shape: string; month: string; file: PickedFile | null; note: string; maxBytes: number;
  /** Files 2 and on of a layout that takes several, with each one's label. */
  more?: (PickedFile | null)[];
  moreLabels?: string[];
}
export interface StageErrors {
  shape?: string; month?: string; file?: string; more?: string; note?: string;
}

const ONE_BOOK: GridLoadFileSlot[] = [{ key: 'book', label: 'Rate book' }];
/** The files a layout takes, in upload order. One rate book unless the
 *  SERVER lists more (a grid read from several files). */
export function shapeFiles(shape: GridLoadShape | undefined): GridLoadFileSlot[] {
  return shape?.files && shape.files.length > 0 ? shape.files : ONE_BOOK;
}

/** Every file of a load as the server recorded it (a load staged before
 *  the list existed is shown from its own row). */
export function loadFiles(row: GridLoadRow): GridLoadFile[] {
  if (row.files && row.files.length > 0) return row.files;
  return [{ key: 'book', label: 'Rate book', filename: row.original_filename,
    md5: row.book_md5, size: row.book_size }];
}
/** The load's file name(s), every one, joined. */
export function fileNames(row: GridLoadRow): string {
  return loadFiles(row).map((f) => f.filename).join(' + ');
}
/** How a sentence names the load: its file, or "these N files" when the
 *  grid is read from several (their names are listed on the load itself). */
export function loadSubject(row: GridLoadRow): string {
  const files = loadFiles(row);
  return files.length > 1 ? `these ${files.length} files` : files[0].filename;
}

/** The instant file check on pick: .xlsx, non-empty, within the server's cap. */
export function fileError(file: PickedFile | null, maxBytes: number): string | null {
  if (!file || !/\.xlsx$/i.test(file.name) || !(file.size > 0) || file.size > maxBytes) {
    return fileRule(maxBytes);
  }
  return null;
}

export function validateStage(input: StageInput): StageErrors {
  const errors: StageErrors = {};
  if (!input.shape) errors.shape = STAGE_TEXT.shape;
  if (!/^\d{4}-(0[1-9]|1[0-2])$/.test(input.month)) errors.month = STAGE_TEXT.month;
  const f = fileError(input.file, input.maxBytes);
  if (f) errors.file = f;
  const more = input.more ?? [];
  const missing = more
    .map((m, i) => (fileError(m, input.maxBytes)
      ? (input.moreLabels?.[i] || 'file ' + (i + 2)) : null))
    .filter((m): m is string => !!m);
  if (missing.length > 0) {
    errors.more = `This layout takes ${more.length + 1} files. Still to add: ${missing.join('; ')}.`;
  }
  if (input.note.length > TEXT_MAX) errors.note = STAGE_TEXT.text;
  return errors;
}

export function stageReady(errors: StageErrors): boolean {
  return Object.keys(errors).length === 0;
}

/** What is still missing, in the spec's own words, so a DISABLED Lint
 *  button always says why (the file rule renders at the dropzone, so it is
 *  not repeated here). */
export function missingParts(errors: StageErrors): string[] {
  return [errors.shape, errors.month, errors.more, errors.note]
    .filter((m): m is string => !!m);
}

/** The abandon reason as the server will accept it: the service refuses
 *  ANY control character (`_clean_text`), and the field is a textarea, so
 *  a newline typed into it would come back as a refusal. Collapsing runs
 *  of whitespace keeps every word the person wrote. */
export function normalizeReason(reason: string): string {
  return reason.replace(/\s+/g, ' ').trim();
}

/** The abandon reason: required (it is recorded on the batch), bounded. */
export function validateReason(reason: string): string | null {
  const t = normalizeReason(reason);
  if (!t) return STAGE_TEXT.reason;
  if (t.length > TEXT_MAX) return STAGE_TEXT.text;
  return null;
}

/** What the shape helper line says once a shape is chosen. */
export function shapeHelper(shape: GridLoadShape | undefined): {
  parsed: string[]; enumerated: number;
} | null {
  if (!shape) return null;
  return { parsed: shape.parsed_blocks, enumerated: shape.enumerated_blocks.length };
}

export function actorName(a: GridLoadActor | null | undefined): string {
  return a ? (a.name || a.username) : '';
}
export function whenText(iso: string | null | undefined): string {
  return iso ? dateTimeShort(iso) : '';
}

/** The same instant with its YEAR, for the title of a short timestamp - a
 *  batch from last December reads "03 Sep, 09:12" otherwise. */
export function whenFull(iso: string | null | undefined): string {
  return iso ? dateTimeFull(iso) : '';
}

// ---- the timeline of acts -----------------------------------------------------

export type StepTone = 'neutral' | 'ok' | 'bad';
export interface ActStep {
  key: string; label: string; done: boolean; by: string; at: string;
  full: string;   // the same instant with its year, for the title
  tone: StepTone;
}

/** The head's timeline: Staged / Drafted / Activated left to right; a refused
 *  batch swaps the last two for what ended it, an abandoned one ends in
 *  Closed (its Drafted step says "not reached" when it never got there). */
export function stepsFor(row: GridLoadRow): ActStep[] {
  const staged: ActStep = {
    key: 'staged', label: 'STAGED', done: true,
    by: actorName(row.created_by), at: whenText(row.created_at),
    full: whenFull(row.created_at), tone: 'neutral',
  };
  const drafted: ActStep = {
    key: 'drafted', label: 'DRAFTED', done: !!row.drafted_at,
    by: row.drafted_at ? actorName(row.drafted_by) : 'not yet',
    at: whenText(row.drafted_at), full: whenFull(row.drafted_at), tone: 'neutral',
  };
  switch (row.status) {
    case 'REFUSED':
      return [staged, { key: 'refused', label: 'REFUSED AT LINT', done: true,
        by: staged.by, at: staged.at, full: staged.full, tone: 'bad' }];
    case 'ABANDONED':
      return [
        staged,
        { ...drafted, by: row.drafted_at ? drafted.by : 'not reached' },
        { key: 'closed', label: 'CLOSED', done: true,
          by: actorName(row.closed_by), at: whenText(row.closed_at),
          full: whenFull(row.closed_at), tone: 'neutral' },
      ];
    default:
      return [staged, drafted, {
        key: 'activated', label: 'ACTIVATED', done: !!row.activated_at,
        by: row.activated_at ? actorName(row.activated_by) : 'not yet',
        at: whenText(row.activated_at), full: whenFull(row.activated_at), tone: 'ok',
      }];
  }
}

export interface LastAct { verb: string; by: string; at: string; full: string; }

/** The list row's last line: the most recent act and who did it. */
export function lastAct(row: GridLoadRow): LastAct {
  const act = (verb: string, by: GridLoadActor | null, iso: string | null): LastAct => ({
    verb, by: actorName(by), at: whenText(iso), full: whenFull(iso),
  });
  if (row.closed_at) return act('closed', row.closed_by, row.closed_at);
  if (row.activated_at) return act('activated', row.activated_by, row.activated_at);
  if (row.drafted_at) return act('drafted', row.drafted_by, row.drafted_at);
  return act(row.status === 'REFUSED' ? 'refused' : 'staged',
    row.created_by, row.created_at);
}

export function whoLine(row: GridLoadRow): string {
  const a = lastAct(row);
  const when = a.at ? ` ${G.middot} ${a.at}` : '';
  return a.by ? `${a.verb} ${a.by}${when}` : `${a.verb}${when}`;
}

/** The batch the screen opens on: a valid ?batch= wins, else the newest OPEN
 *  batch (Linted or Drafted - the one with a decision pending), else the
 *  newest of all, else nothing. */
export function defaultSelection(rows: GridLoadRow[], requested: number | null): number | null {
  if (requested !== null && rows.some((r) => r.id === requested)) return requested;
  const open = rows.find((r) => r.status === 'LINTED' || r.status === 'DRAFTED');
  return (open ?? rows[0])?.id ?? null;
}

/** The response of an act REPLACES its row in place; a freshly staged batch is
 *  the newest and goes on top. */
export function upsertRow<T extends GridLoadRow>(rows: T[], row: T): T[] {
  const i = rows.findIndex((r) => r.id === row.id);
  if (i === -1) return [row, ...rows];
  const next = rows.slice();
  next[i] = row;
  return next;
}

// ---- the block card -------------------------------------------------------------

/** Drops the trailing zeros of a plain decimal string ("29.1428571400" ->
 *  "29.14285714", "27.00" -> "27") - value-preserving, never a rounding; a
 *  string that is not a plain decimal is returned as it came. */
export function trimDecimal(s: string): string {
  if (!/^-?\d+\.\d+$/.test(s)) return s;
  return s.replace(/0+$/, '').replace(/\.$/, '');
}

export interface StatTile { key: string; label: string; value: string; dim: boolean; }

function statNumber(v: number | string | undefined): number | null {
  if (typeof v === 'number') return Number.isFinite(v) ? v : null;
  if (typeof v === 'string' && v.trim() !== '' && Number.isFinite(Number(v))) return Number(v);
  return null;
}

/** The loader's per-block stats as tiles, keyed on grid_loader's own names
 *  (cells / absent_cells / error_cells / text_rate_cells /
 *  membership_entries / rate_min_pct..rate_max_pct). A zero is shown dim,
 *  never hidden; a missing stat is a dash; the rate span is the loader's
 *  exact strings with a percent sign (D-08 - never re-rounded here). */
export function statTiles(stats: Record<string, number | string> | undefined): StatTile[] {
  const s = stats ?? {};
  const num = (key: string, label: string, dimZero: boolean): StatTile => {
    const v = statNumber(s[key]);
    return {
      key, label,
      value: v === null ? DASH : v.toLocaleString('en-IN'),
      dim: v === null || (dimZero && v === 0),
    };
  };
  const min = s.rate_min_pct;
  const max = s.rate_max_pct;
  const span = min !== undefined && min !== '' && max !== undefined && max !== ''
    ? `${trimDecimal(String(min))}% .. ${trimDecimal(String(max))}%` : DASH;
  return [
    num('cells', 'cells', false),
    num('absent_cells', 'absent', true),
    num('error_cells', 'unparseable', true),
    num('text_rate_cells', 'text-rate', true),
    num('membership_entries', 'membership', true),
    { key: 'rate_span', label: 'rate span', value: span, dim: span === DASH },
  ];
}

export interface CarryKind { word: string; why: string; }

/** Why a prior entry is NOT carried by the book (grid_month_load._carry_check):
 *  a refinement (match attrs the book cannot declare - U-06), alternatives
 *  (likewise), or a plain human alias the next month must re-apply. */
export function carryKind(s: CarrySample): CarryKind {
  if (Object.keys(s.match_attrs ?? {}).length > 0) {
    return { word: 'refinement', why: 'a refinement - match attrs the book cannot declare (U-06)' };
  }
  if ((s.alternatives ?? []).length > 0) {
    return { word: 'alternatives', why: 'alternatives the book cannot declare' };
  }
  return { word: 'alias', why: 'a human name map, re-applied per month' };
}

export function attrsText(attrs: Record<string, string> | undefined): string {
  return Object.entries(attrs ?? {}).map(([k, v]) => `${k}: ${v}`).join(', ');
}

/** Findings in severity order (stable within a severity); a severity the
 *  screen does not know goes LAST, never dropped. */
export function bySeverity(findings: LintFinding[]): LintFinding[] {
  const known = SEVERITIES.flatMap((s) => findings.filter((f) => f.severity === s));
  const other = findings.filter((f) => !SEVERITIES.includes(f.severity));
  return [...known, ...other];
}

/** Findings grouped by (severity, code), severity order, first-seen code
 *  order within a severity. A real book raises one `rate_exceeds_4dp` per
 *  cell (50+ per block), which would bury the one `membership_not_carried`
 *  beside them - so the screen shows a group folded behind its count. A
 *  group KEEPS every finding; nothing is dropped, only folded. */
export interface FindingGroup { severity: LintSeverity; code: string; items: LintFinding[]; }
export function groupFindings(findings: LintFinding[]): FindingGroup[] {
  const groups: FindingGroup[] = [];
  for (const f of bySeverity(findings)) {
    const g = groups.find((x) => x.severity === f.severity && x.code === f.code);
    if (g) g.items.push(f); else groups.push({ severity: f.severity, code: f.code, items: [f] });
  }
  return groups;
}

/** How many of a group's findings show before the fold. */
export const FOLD_AT = 3;

export function warnCount(findings: LintFinding[]): number {
  return findings.filter((f) => f.severity === 'WARN').length;
}

export function monthTableKind(t: MonthTable): string {
  return String(t.kind).replace(/_/g, ' ');
}

/** Which blocks get a full card and which are listed compactly. A parsed
 *  block always gets a card. An UNPARSED block gets one too when it carries
 *  a finding above INFO: the loader refuses a block whose title or anchor
 *  moved with a BLOCKING finding and `parsed=False`, and that finding is
 *  the whole reason the book is refused - it must never sit inside the
 *  compact "enumerated" list, which shows only ids and reasons. */
export function splitBlocks(blocks: LintBlock[] | undefined): {
  cards: LintBlock[]; listed: LintBlock[]; parsedCount: number;
} {
  const all = blocks ?? [];
  const carded = (b: LintBlock) =>
    b.parsed || (b.findings ?? []).some((f) => f.severity !== 'INFO');
  return {
    cards: all.filter(carded),
    listed: all.filter((b) => !carded(b)),
    parsedCount: all.filter((b) => b.parsed).length,
  };
}

export function plural(n: number, noun: string): string {
  return `${n} ${noun}${n === 1 ? '' : 's'}`;
}

export function blocksSubtitle(parsed: number, enumerated: number): string {
  return `${parsed} parsed ${G.middot} ${enumerated} enumerated ${G.middot} each parsed block its own card`;
}

// ---- the dialogs -------------------------------------------------------------------

export interface DraftFacts { loadable: number; skipped: number; creates: string[]; }

/** What the DRAFT confirm says: blocks written, blocks skipped (a key that
 *  already holds a version), and the month tables / band schemes the act
 *  CREATES (a skipped block creates nothing - the loader never reaches it).
 *  The loadable count is the server's; the names are read off the report. */
export function draftFacts(detail: GridLoadDetail): DraftFacts {
  const parsed = (detail.lint_report?.blocks ?? []).filter((b) => b.parsed);
  const skipped = parsed.filter((b) => b.existing_version).length;
  const creates: string[] = [];
  for (const b of parsed) {
    if (b.existing_version) continue;
    for (const t of b.month_tables ?? []) {
      const name = `${monthTableKind(t)} ${t.name}`;
      if (!t.exists && !creates.includes(name)) creates.push(name);
    }
  }
  const loadable = typeof detail.loadable_blocks === 'number'
    ? detail.loadable_blocks : parsed.length - skipped;
  return { loadable, skipped, creates };
}

export interface ActivateFacts {
  drafts: GridLoadVersion[];
  motor: GridLoadVersion[];
  reconcile: boolean;
}

/** What the ACTIVATE confirm lists: the batch's DRAFT versions; the motor
 *  ones among them (the second key is asked only when there is a motor
 *  DRAFT); and the reconcile case - every version already ACTIVE outside
 *  the batch, where confirming only records the batch as ACTIVATED. */
export function activateFacts(detail: GridLoadDetail): ActivateFacts {
  const versions = detail.versions ?? [];
  const drafts = versions.filter((v) => v.status === 'DRAFT');
  return {
    drafts,
    motor: drafts.filter((v) => v.product === 'MOTOR'),
    reconcile: drafts.length === 0 && versions.length > 0
      && versions.every((v) => v.status === 'ACTIVE'),
  };
}

/** What ABANDON actually does to THIS batch. A DRAFTED batch always had a
 *  load, so its month tables and band schemes are archived whether or not
 *  a DRAFT version is left (they can have gone ACTIVE outside the batch) -
 *  saying "nothing is archived" there was false. */
export function abandonText(detail: GridLoadDetail): string {
  const n = (detail.versions ?? []).filter((v) => v.status === 'DRAFT').length;
  let middle: string;
  if (detail.status !== 'DRAFTED') {
    middle = 'It was never loaded, so no version and no month table are archived.';
  } else if (n > 0) {
    middle = `Its ${plural(n, 'DRAFT version')} ${n === 1 ? 'is' : 'are'} archived, and the month tables and band schemes this load created go with ${n === 1 ? 'it' : 'them'}.`;
  } else {
    middle = 'No DRAFT version is left to archive, but the month tables and '
      + 'band schemes this load created are archived.';
  }
  return `The batch closes as ABANDONED. ${middle} Nothing here can be reopened; a corrected file is a new batch.`;
}

export function versionsSubtitle(detail: GridLoadDetail): string {
  const versions = detail.versions ?? [];
  // "nothing prices yet" is a claim about the VERSIONS, not the batch: a
  // DRAFTED batch whose versions were activated outside it (the reconcile
  // case) is already pricing, and the chips beside this line say ACTIVE.
  if (detail.status === 'DRAFTED' && versions.length > 0
      && !versions.some((v) => v.status === 'DRAFT')) {
    return `written by the DRAFT act ${G.middot} activated outside this batch`;
  }
  switch (detail.status) {
    case 'DRAFTED': return `written by the DRAFT act ${G.middot} nothing prices yet`;
    case 'ACTIVATED':
      return `the engine prices ${monthLabel(detail.effective_month)} ${detail.slab_label} from these`;
    case 'ABANDONED': return 'archived when the batch closed';
    default: return '';
  }
}

export function barHint(status: GridLoadStatus): string {
  switch (status) {
    case 'LINTED': return 'Each act opens a confirm dialog and is audited.';
    case 'DRAFTED': return 'Activation changes what the engine prices from.';
    default: return '';
  }
}

/** The ONE plain line that says what to do next on an open batch (null on
 *  a closed one - terminalNote speaks there). GRID-LOADS-NEXT-1: a book
 *  staged and drafted on production sat one click short of ACTIVE and its
 *  owner read that as "the upload failed" - the screen named the state
 *  ("DRAFT versions exist") and never the next act. Read off the SERVER's
 *  action flags and version counts only, never a client role list. */
export interface NextStep { step: string; text: string; }
export function nextStep(detail: GridLoadDetail): NextStep | null {
  const a = detail.actions;
  const month = monthLabel(detail.effective_month);
  switch (detail.status) {
    case 'LINTED':
      return {
        step: 'STEP 2 OF 3',
        text: a?.draft
          ? 'Nothing is loaded yet. Check the findings below, then press Load as DRAFT.'
          : 'Nothing is loaded yet. Someone who can stage books has to press Load as DRAFT.',
      };
    case 'DRAFTED': {
      const drafts = detail.version_counts?.draft ?? 0;
      if (a?.activate && drafts > 0) {
        return {
          step: 'ONE STEP LEFT',
          text: `This book is not in use yet. Press Activate and ${detail.slab_label} policies from ${month} on are priced from it. Wrong book? Press Abandon.`,
        };
      }
      if (a?.activate) {
        return {
          step: 'ONE STEP LEFT',
          text: 'Its versions are already active. Press Activate to close this batch.',
        };
      }
      return drafts > 0
        ? {
          step: 'ONE STEP LEFT',
          text: 'This book is not in use yet. Finance or Admin has to press Activate.',
        }
        : {
          step: 'NOTHING TO ACTIVATE',
          text: 'No draft version of this batch is left. Abandon it to close it.',
        };
    }
    default: return null;
  }
}

/** The line under the layout picker: why a new kind of book cannot be
 *  staged here (GRID-LOADS-NEXT-1). */
export const NEW_LAYOUT_NOTE =
  'Only a book with one of these layouts can be loaded. A book with a new '
  + 'layout has to be added to Concord first; until then it cannot be staged here.';

/** The line under a terminal batch (null while acts remain). */
export function terminalNote(detail: GridLoadDetail): string | null {
  switch (detail.status) {
    case 'ACTIVATED':
      return `Terminal. The engine prices ${monthLabel(detail.effective_month)} from these versions; a correction is a new book, a new batch.`;
    case 'REFUSED': return 'Terminal. No action is available on a refused batch.';
    case 'ABANDONED':
      return (detail.versions ?? []).length > 0
        ? 'Terminal. Its versions were archived when it closed.'
        : 'Terminal. It was closed before any version was loaded.';
    default: return null;
  }
}

/** The action bar exists only when the SERVER offers at least one act. */
export function showActionBar(row: GridLoadRow): boolean {
  const a = row.actions;
  return !!a && (a.draft || a.activate || a.abandon);
}

/** Operations on a DRAFTED batch: the Activate control is ABSENT (never
 *  disabled) and this one line says why. */
export function roleNote(row: GridLoadRow, canStage: boolean, canActivate: boolean): string | null {
  return row.status === 'DRAFTED' && canStage && !canActivate
    ? 'Only Finance and Admin can activate.' : null;
}

/** GRID-LOADS-NAMES-1: what the DRAFT step did with the declared insurer
 *  names. A new month's tables hold only the book's own spellings; the
 *  draft puts the declared names on them so a policy carrying the master's
 *  name reads the grid. Null when the draft has no such record (an older
 *  load, or a grid whose tables have no declared names). A refusal is
 *  LOUD: none went on, and policies under those names will hold. */
export interface NamesLine { tone: 'ok' | 'hold'; text: string; refused: DraftNameRefusal[]; }
export function namesLine(detail: GridLoadDetail): NamesLine | null {
  const names = detail.lint_report?.draft?.names;
  if (!names || names.declared === 0) return null;
  if (names.refused.length > 0) {
    return {
      tone: 'hold',
      text: `No insurer name was added: ${plural(names.refused.length, 'declared name')} `
        + 'did not fit this book. Policies under the names below will hold until it is fixed. '
        + 'Send this to the Concord team before activating.',
      refused: names.refused,
    };
  }
  const already = names.already_present > 0
    ? `, ${names.already_present} already there` : '';
  return {
    tone: 'ok',
    text: `${plural(names.added, 'insurer name')} added${already}. `
      + "A policy carrying the insurer's full name reads this grid.",
    refused: [],
  };
}
