import { describe, expect, it } from 'vitest';
import type {
  DraftNames,
  GridLoadDetail, GridLoadRow, GridLoadStatus, LintBlock, LintFinding, LintSeverity,
} from '../../api/types';
import {
  DEFAULT_MAX_BOOK_BYTES, FOLD_AT, SEVERITIES, TEXT_MAX, abandonText, activateFacts,
  NEW_LAYOUT_NOTE, attrsText, barHint, bySeverity, bytesText, carryKind, countOf, defaultSelection,
  draftFacts, fileError, fileNames, fileRule, groupFindings, lastAct, loadFiles, loadStatusMeta,
  loadSubject,
  md5Short, namesLine, nextStep,
  missingParts, normalizeReason, plural, roleNote, severityMeta, shapeFiles, shapeHelper,
  showActionBar, splitBlocks, stageReady, statTiles, stepsFor, terminalNote,
  trimDecimal, upsertRow, validateReason, validateStage, versionsSubtitle, whenFull,
  whoLine,
} from './gridLoadsLogic';

const STATUSES: GridLoadStatus[] = ['LINTED', 'REFUSED', 'DRAFTED', 'ACTIVATED', 'ABANDONED'];
const OPS = { id: 3, username: 'ops', name: 'Arjun Mehta' };
const FIN = { id: 2, username: 'finance', name: 'Priya Nair' };

function row(over: Partial<GridLoadRow> = {}): GridLoadRow {
  return {
    id: 14, shape_code: 'JULY_70', shape_label: '70% book, July 2026 layout',
    shape_fingerprint: 'abc', slab_code: 'TYPE_1', slab_label: 'Type 1 - Regular 70%',
    effective_month: '2026-09-01', original_filename: 'Referral Grids Sep 2026 70%.xlsx',
    book_md5: '4c1f9b7d2a6e0c3f58d1b4a7c9e2f6d0e2a9', book_size: 55812, note: '',
    status: 'LINTED', status_label: 'Linted', counts: { BLOCKING: 0, WARN: 2, INFO: 3 },
    blocking: false, parsed_blocks: 5, loadable_blocks: 4, version_ids: [],
    version_counts: { draft: 0, active: 0, archived: 0 },
    created_by: OPS, created_at: '2026-09-03T09:12:00+00:00',
    drafted_by: null, drafted_at: null, activated_by: null, activated_at: null,
    closed_by: null, closed_at: null, close_reason: '',
    actions: { draft: true, activate: false, abandon: true },
    ...over,
  };
}

function block(over: Partial<LintBlock> = {}): LintBlock {
  return {
    block_id: 'health_main', sheet: 'Health', product: 'HEALTH', product_label: 'Health',
    parsed: true, skip_reason: '', title_found: 'HEALTH', stats: {},
    existing_version: null, month_tables: [], carry_check: [], findings: [],
    ...over,
  };
}

function detail(over: Partial<GridLoadDetail> = {}): GridLoadDetail {
  return { ...row(), lint_report: {}, versions: [], ...over };
}

describe('status + severity vocabularies are exhaustive and colour is never the only cue', () => {
  it('every GridLoadStatus has a label, a hint and a terminal flag', () => {
    for (const s of STATUSES) {
      const m = loadStatusMeta(s);
      expect(m.label.length).toBeGreaterThan(0);
      expect(m.hint.length).toBeGreaterThan(0);
    }
    expect(loadStatusMeta('REFUSED').fg).toBe('var(--bad)');       // the only red
    expect(loadStatusMeta('ACTIVATED').fg).toBe('var(--ok)');
    expect(loadStatusMeta('LINTED').terminal).toBe(false);
    expect(loadStatusMeta('DRAFTED').terminal).toBe(false);
    for (const s of ['REFUSED', 'ACTIVATED', 'ABANDONED'] as const) {
      expect(loadStatusMeta(s).terminal).toBe(true);
    }
  });

  it('BLOCKING alone takes the hold treatment; an unknown severity shows as its code', () => {
    expect(severityMeta('BLOCKING')).toMatchObject({ hold: true, fg: 'var(--hold)' });
    expect(severityMeta('WARN').hold).toBe(false);
    expect(severityMeta('INFO').hold).toBe(false);
    expect(severityMeta('FATAL' as LintSeverity).label).toBe('FATAL');
    expect(SEVERITIES).toEqual(['BLOCKING', 'WARN', 'INFO']);
  });

  it('countOf reads a partial counts map and never invents a number', () => {
    expect(countOf({ WARN: 2 }, 'WARN')).toBe(2);
    expect(countOf({ WARN: 2 }, 'BLOCKING')).toBe(0);
    expect(countOf(undefined, 'INFO')).toBe(0);
  });
});

describe('formatting: exact, never rounded, never guessed', () => {
  it('bytes are an exact grouped count and a missing size is a dash', () => {
    expect(bytesText(55812)).toBe('55,812');
    expect(bytesText(8 * 1024 * 1024)).toBe('8,388,608');   // threes, not lakhs
    expect(bytesText(0)).toBe('0');
    expect(bytesText(null)).toBe('\u2014');
  });
  it('md5 keeps both ends; a short or missing digest is not mangled', () => {
    expect(md5Short('4c1f9b7d2a6e0c3f58d1b4a7c9e2f6d0e2a9')).toBe('4c1f\u2026e2a9');
    expect(md5Short('abc123')).toBe('abc123');
    expect(md5Short('')).toBe('\u2014');
  });
  it('the file rule is worded from the server cap', () => {
    expect(fileRule(8 * 1024 * 1024)).toBe('Choose the .xlsx book (under 8 MB).');
    expect(fileRule(DEFAULT_MAX_BOOK_BYTES)).toContain('8 MB');
    expect(fileRule(1.5 * 1024 * 1024)).toContain('1.5 MB');
  });
  it('plural', () => {
    expect(plural(1, 'block')).toBe('1 block');
    expect(plural(4, 'block')).toBe('4 blocks');
  });
});

describe('stage validation mirrors the server rules', () => {
  const ok = { shape: 'JULY_70', month: '2026-09', file: { name: 'book.XLSX', size: 1000 }, note: '', maxBytes: 8388608 };
  it('a complete input is ready', () => {
    expect(validateStage(ok)).toEqual({});
    expect(stageReady(validateStage(ok))).toBe(true);
  });
  it('each missing or bad field has its own message', () => {
    expect(validateStage({ ...ok, shape: '' }).shape).toBe("Choose the book's shape.");
    expect(validateStage({ ...ok, month: '' }).month).toBe('Pick the month these rates take effect.');
    expect(validateStage({ ...ok, month: '2026-13' }).month).toBeDefined();
    expect(validateStage({ ...ok, file: null }).file).toBe('Choose the .xlsx book (under 8 MB).');
    expect(validateStage({ ...ok, file: { name: 'book.xls', size: 10 } }).file).toBeDefined();
    expect(validateStage({ ...ok, file: { name: 'book.xlsx', size: 8388609 } }).file).toBeDefined();
    expect(validateStage({ ...ok, file: { name: 'book.xlsx', size: 0 } }).file).toBeDefined();
    expect(validateStage({ ...ok, note: 'x'.repeat(TEXT_MAX + 1) }).note).toBe('At most 500 characters.');
    expect(validateStage({ ...ok, note: 'x'.repeat(TEXT_MAX) }).note).toBeUndefined();
  });
  it('fileError is the instant check on pick', () => {
    expect(fileError({ name: 'a.xlsx', size: 5 }, 100)).toBeNull();
    expect(fileError({ name: 'a.csv', size: 5 }, 100)).not.toBeNull();
    expect(fileError({ name: 'a.xlsx', size: 101 }, 100)).not.toBeNull();
  });
  it('the abandon reason is required and bounded', () => {
    expect(validateReason('')).toBe('Say why - it is recorded.');
    expect(validateReason('   ')).toBe('Say why - it is recorded.');
    expect(validateReason('wrong month picked')).toBeNull();
    expect(validateReason('x'.repeat(TEXT_MAX + 1))).toBe('At most 500 characters.');
  });
  it('the shape helper lists what the shape parses and how many it merely lists', () => {
    expect(shapeHelper(undefined)).toBeNull();
    expect(shapeHelper({ code: 'X', label: 'x', slab_code: 'TYPE_1', expect_sheets: [],
      parsed_blocks: ['health_main', 'life_main'], enumerated_blocks: ['a', 'b', 'c'] }))
      .toEqual({ parsed: ['health_main', 'life_main'], enumerated: 3 });
  });
});

describe('the timeline of acts and the list row line', () => {
  it('an open batch reads Staged / Drafted / Activated with pending steps said', () => {
    const steps = stepsFor(row());
    expect(steps.map((s) => s.label)).toEqual(['STAGED', 'DRAFTED', 'ACTIVATED']);
    expect(steps[0]).toMatchObject({ done: true, by: 'Arjun Mehta' });
    expect(steps[0].at).toContain('03 Sep');
    expect(steps[1]).toMatchObject({ done: false, by: 'not yet' });
    expect(steps[2]).toMatchObject({ done: false, tone: 'ok' });
  });
  it('a refused batch ends in REFUSED AT LINT (bad tone) at the staging time', () => {
    const steps = stepsFor(row({ status: 'REFUSED' }));
    expect(steps.map((s) => s.label)).toEqual(['STAGED', 'REFUSED AT LINT']);
    expect(steps[1]).toMatchObject({ done: true, tone: 'bad', by: 'Arjun Mehta' });
  });
  it('an abandoned batch ends in CLOSED; a never-drafted one says so', () => {
    const closed = row({ status: 'ABANDONED', closed_by: OPS, closed_at: '2026-08-01T16:00:00+00:00' });
    const steps = stepsFor(closed);
    expect(steps.map((s) => s.label)).toEqual(['STAGED', 'DRAFTED', 'CLOSED']);
    expect(steps[1].by).toBe('not reached');
    expect(steps[2]).toMatchObject({ done: true, by: 'Arjun Mehta' });
    const drafted = row({ status: 'ABANDONED', drafted_by: OPS, drafted_at: '2026-08-01T15:48:00+00:00',
      closed_by: OPS, closed_at: '2026-08-01T16:00:00+00:00' });
    expect(stepsFor(drafted)[1]).toMatchObject({ done: true, by: 'Arjun Mehta' });
  });
  it('an activated batch completes the timeline in ok tone', () => {
    const r = row({ status: 'ACTIVATED', drafted_by: OPS, drafted_at: '2026-07-31T17:12:00+00:00',
      activated_by: FIN, activated_at: '2026-08-02T11:40:00+00:00' });
    const last = stepsFor(r)[2];
    expect(last).toMatchObject({ done: true, by: 'Priya Nair', tone: 'ok' });
  });
  it('the who line names the LAST act (closed > activated > drafted > staged)', () => {
    expect(whoLine(row())).toMatch(/^staged Arjun Mehta \u00b7 03 Sep/);
    expect(lastAct(row({ status: 'REFUSED' })).verb).toBe('refused');
    expect(whoLine(row({ drafted_by: OPS, drafted_at: '2026-09-03T09:20:00+00:00' }))).toMatch(/^drafted Arjun Mehta/);
    expect(whoLine(row({ drafted_by: OPS, drafted_at: '2026-09-03T09:20:00+00:00',
      activated_by: FIN, activated_at: '2026-09-04T09:20:00+00:00' }))).toMatch(/^activated Priya Nair/);
    expect(whoLine(row({ closed_by: OPS, closed_at: '2026-09-05T09:20:00+00:00' }))).toMatch(/^closed Arjun Mehta/);
  });
  it('a missing actor falls back to the username, then to nothing', () => {
    expect(whoLine(row({ created_by: { id: 1, username: 'ops', name: '' } }))).toMatch(/^staged ops/);
    expect(whoLine(row({ created_by: null }))).toMatch(/^staged \u00b7/);
  });
});

describe('selection and list upkeep', () => {
  const rows = [row({ id: 14, status: 'ACTIVATED' }), row({ id: 13, status: 'LINTED' }),
    row({ id: 12, status: 'REFUSED' })];
  it('a valid ?batch= wins; else the newest OPEN batch; else the newest', () => {
    expect(defaultSelection(rows, 12)).toBe(12);
    expect(defaultSelection(rows, 99)).toBe(13);
    expect(defaultSelection(rows, null)).toBe(13);
    expect(defaultSelection([rows[0], rows[2]], null)).toBe(14);
    expect(defaultSelection([], null)).toBeNull();
  });
  it('upsertRow replaces in place and prepends a new batch', () => {
    const replaced = upsertRow(rows, row({ id: 13, status: 'DRAFTED' }));
    expect(replaced.map((r) => r.id)).toEqual([14, 13, 12]);
    expect(replaced[1].status).toBe('DRAFTED');
    expect(upsertRow(rows, row({ id: 15 })).map((r) => r.id)).toEqual([15, 14, 13, 12]);
    expect(rows[1].status).toBe('LINTED');   // the input is not mutated
  });
});

describe('the block card', () => {
  it("stat tiles use the loader's own keys, dim a zero, dash a missing one, keep the span exact", () => {
    const tiles = statTiles({ cells: 90, absent_cells: 0, error_cells: 0, text_rate_cells: 2,
      membership_entries: 39, rate_min_pct: '0.75', rate_max_pct: '27' });
    expect(tiles.map((t) => t.label)).toEqual(['cells', 'absent', 'unparseable', 'text-rate', 'membership', 'rate span']);
    expect(tiles[0]).toMatchObject({ value: '90', dim: false });
    expect(tiles[1]).toMatchObject({ value: '0', dim: true });
    expect(tiles[3]).toMatchObject({ value: '2', dim: false });
    expect(tiles[5]).toMatchObject({ value: '0.75% .. 27%', dim: false });
    const empty = statTiles(undefined);
    expect(empty[0].value).toBe('\u2014');
    expect(empty[5]).toMatchObject({ value: '\u2014', dim: true });
    expect(statTiles({ cells: 0 })[0]).toMatchObject({ value: '0', dim: false });
  });
  it('a 9.75 rate span is never re-rounded (D-08)', () => {
    expect(statTiles({ rate_min_pct: '9.75', rate_max_pct: '12.125' })[5].value).toBe('9.75% .. 12.125%');
  });
  it('carry kinds: refinement > alternatives > alias', () => {
    expect(carryKind({ source_key: 'a', member_value: 'b', alternatives: [], match_attrs: { plan_family: 'OPTIMA' } }).word).toBe('refinement');
    expect(carryKind({ source_key: 'a', member_value: 'b', alternatives: ['x'], match_attrs: {} }).word).toBe('alternatives');
    expect(carryKind({ source_key: 'a', member_value: 'b', alternatives: [], match_attrs: {} }).word).toBe('alias');
    expect(attrsText({ plan_family: 'OPTIMA', tier: 'A' })).toBe('plan_family: OPTIMA, tier: A');
    expect(attrsText(undefined)).toBe('');
  });
  it('findings sort BLOCKING, WARN, INFO and keep an unknown severity last, never dropped', () => {
    const f = (severity: LintSeverity, code: string): LintFinding => ({ severity, code, where: '', message: '' });
    const ordered = bySeverity([f('INFO', 'i1'), f('WARN', 'w1'), f('ODD' as LintSeverity, 'o'),
      f('BLOCKING', 'b1'), f('WARN', 'w2')]);
    expect(ordered.map((x) => x.code)).toEqual(['b1', 'w1', 'w2', 'i1', 'o']);
  });
  it('a rate span drops trailing zeros but never a digit that carries value', () => {
    expect(trimDecimal('29.14285714285713700')).toBe('29.142857142857137');
    expect(trimDecimal('27.00')).toBe('27');
    expect(trimDecimal('0.750')).toBe('0.75');
    expect(trimDecimal('0')).toBe('0');
    expect(trimDecimal('10')).toBe('10');
    expect(trimDecimal('abc')).toBe('abc');
    expect(statTiles({ rate_min_pct: '0', rate_max_pct: '29.14285714285713700' })[5].value)
      .toBe('0% .. 29.142857142857137%');
  });
  it('groupFindings folds repeats by code, keeps severity order and every finding', () => {
    const f = (severity: LintSeverity, code: string, where: string): LintFinding => ({ severity, code, where, message: 'm ' + where });
    const groups = groupFindings([
      f('WARN', 'rate_exceeds_4dp', 'C7'), f('INFO', 'hidden_sheet', 'Life'),
      f('WARN', 'text_rate_extracted', 'C4'), f('WARN', 'rate_exceeds_4dp', 'E7'),
      f('BLOCKING', 'sheet_inventory_changed', 'book'), f('WARN', 'membership_not_carried', 'h'),
      f('WARN', 'rate_exceeds_4dp', 'G7'),
    ]);
    expect(groups.map((g) => [g.code, g.items.length])).toEqual([
      ['sheet_inventory_changed', 1], ['rate_exceeds_4dp', 3], ['text_rate_extracted', 1],
      ['membership_not_carried', 1], ['hidden_sheet', 1],
    ]);
    expect(groups[1].items.map((x) => x.where)).toEqual(['C7', 'E7', 'G7']);
    expect(groups.reduce((n, g) => n + g.items.length, 0)).toBe(7);
    expect(FOLD_AT).toBe(3);
  });
  it('splitBlocks cards the parsed blocks and lists the enumerated ones', () => {
    const { cards, listed, parsedCount } = splitBlocks([
      block(), block({ block_id: 'lp1', parsed: false, skip_reason: 'OQ-15' })]);
    expect(cards.map((b) => b.block_id)).toEqual(['health_main']);
    expect(listed.map((b) => b.block_id)).toEqual(['lp1']);
    expect(parsedCount).toBe(1);
    expect(splitBlocks(undefined)).toEqual({ cards: [], listed: [], parsedCount: 0 });
  });

  it('a REFUSED block gets a full card: its BLOCKING finding can never hide in the compact list', () => {
    // grid_loader refuses a block whose title moved with a BLOCKING finding
    // and parsed=False - that finding is the whole reason the book is
    // refused, so the block must not fall into the ids-and-reasons list.
    const refused = block({
      block_id: 'motor_main', parsed: false, skip_reason: '', title_found: 'Motor (old)',
      findings: [{ severity: 'BLOCKING', code: 'title_mismatch', where: 'Motor!B2',
        message: 'expected block title ... the sheet layout moved' }],
    });
    const info = block({ block_id: 'lp1', parsed: false, skip_reason: 'OQ-15',
      findings: [{ severity: 'INFO', code: 'block_enumerated_unparsed', where: 'x', message: 'listed' }] });
    const { cards, listed, parsedCount } = splitBlocks([block(), refused, info]);
    expect(cards.map((b) => b.block_id)).toEqual(['health_main', 'motor_main']);
    expect(listed.map((b) => b.block_id)).toEqual(['lp1']);
    expect(parsedCount).toBe(1);       // the subtitle still counts only parsed blocks
  });
});

describe('the dialogs say exactly what the act does', () => {
  const blocks = [
    block({ month_tables: [
      { kind: 'membership_table', name: 'health_rate_row', entries: 39, exists: false },
      { kind: 'band_scheme', name: 'sa_band', entries: 4, exists: true },
    ] }),
    block({ block_id: 'life_main', product: 'LIFE', product_label: 'Life',
      month_tables: [{ kind: 'band_scheme', name: 'ppt_band', entries: 5, exists: false }] }),
    block({ block_id: 'motor_main', product: 'MOTOR', product_label: 'Motor',
      existing_version: { id: 88, status: 'DRAFT', source_ref: 'x' },
      month_tables: [{ kind: 'membership_table', name: 'motor_cat', entries: 9, exists: false }] }),
    block({ block_id: 'lp', parsed: false, skip_reason: 'OQ-15' }),
  ];
  it('draft facts: the server loadable count, the skipped keys, only NEW tables of loaded blocks', () => {
    const f = draftFacts(detail({ loadable_blocks: 2, lint_report: { blocks } }));
    expect(f).toEqual({ loadable: 2, skipped: 1,
      creates: ['membership table health_rate_row', 'band scheme ppt_band'] });
  });
  it('activate facts: the DRAFTs, the motor DRAFT, and the reconcile case', () => {
    const v = (id: number, product: string, status: 'DRAFT' | 'ACTIVE' | 'ARCHIVED') => ({
      id, product, product_label: product, slab_code: 'TYPE_2', effective_month: '2026-09-01',
      status, status_label: status, cell_count: 10, source_ref: '',
    });
    const a = activateFacts(detail({ status: 'DRAFTED', versions: [v(83, 'HEALTH', 'DRAFT'), v(86, 'MOTOR', 'DRAFT'), v(80, 'LIFE', 'ARCHIVED')] }));
    expect(a.drafts.map((x) => x.id)).toEqual([83, 86]);
    expect(a.motor.map((x) => x.id)).toEqual([86]);
    expect(a.reconcile).toBe(false);
    expect(activateFacts(detail({ status: 'DRAFTED', versions: [v(83, 'HEALTH', 'ACTIVE'), v(86, 'MOTOR', 'ACTIVE')] })).reconcile).toBe(true);
    expect(activateFacts(detail({ status: 'DRAFTED', versions: [] })).reconcile).toBe(false);
  });
  it('abandon text says what is archived, including the month tables of a load with no DRAFT left', () => {
    const v = (id: number, status: 'DRAFT' | 'ACTIVE') => ({
      id, product: 'HEALTH', product_label: 'Health', slab_code: 'TYPE_1',
      effective_month: '2026-09-01', status, status_label: status, cell_count: 1, source_ref: '',
    });
    // LINTED: never loaded, so nothing of it exists to archive.
    expect(abandonText(detail())).toContain('never loaded');
    const drafted = detail({ status: 'DRAFTED', versions: [v(1, 'DRAFT'), v(2, 'DRAFT')] });
    expect(abandonText(drafted)).toContain('Its 2 DRAFT versions are archived');
    expect(abandonText(drafted)).toContain('month tables and band schemes');
    // DRAFTED but every version already ACTIVE (activated outside the
    // batch): the server still archives what the DRAFT act created, so
    // "nothing is archived" would be false.
    const reconciled = detail({ status: 'DRAFTED', versions: [v(1, 'ACTIVE')] });
    expect(abandonText(reconciled)).not.toContain('nothing is archived');
    expect(abandonText(reconciled)).toContain('month tables and band schemes this load created are archived');
  });

  it('the abandon reason is sent as the server will take it: no control characters', () => {
    expect(normalizeReason('wrong month\npicked  by   me ')).toBe('wrong month picked by me');
    expect(normalizeReason('   ')).toBe('');
    // A newline-only reason is still empty, and still refused client-side.
    expect(validateReason('\n\n')).toBe('Say why - it is recorded.');
  });

  it('a disabled Lint button always says what it is waiting for', () => {
    const base = { shape: '', month: '', file: null, note: '', maxBytes: 8388608 };
    expect(missingParts(validateStage(base))).toEqual([
      "Choose the book's shape.", 'Pick the month these rates take effect.']);
    expect(missingParts(validateStage({ ...base, shape: 'JULY_70', month: '2026-09' }))).toEqual([]);
    // The file rule is NOT repeated here - it renders at the dropzone.
    expect(missingParts(validateStage({ ...base, shape: 'JULY_70', month: '2026-09' })))
      .not.toContain('Choose the .xlsx book (under 8 MB).');
  });
});

describe('what the detail says per state', () => {
  it('a DRAFTED batch whose versions went ACTIVE outside it does not claim "nothing prices"', () => {
    const v = (status: 'DRAFT' | 'ACTIVE') => ({
      id: 1, product: 'HEALTH', product_label: 'Health', slab_code: 'TYPE_1',
      effective_month: '2026-09-01', status, status_label: status, cell_count: 1, source_ref: '',
    });
    expect(versionsSubtitle(detail({ status: 'DRAFTED', versions: [v('DRAFT')] })))
      .toMatch(/nothing prices yet/);
    const outside = versionsSubtitle(detail({ status: 'DRAFTED', versions: [v('ACTIVE')] }));
    expect(outside).toMatch(/activated outside this batch/);
    expect(outside).not.toMatch(/nothing prices/);
  });

  it('an ABANDONED batch that never loaded is not described as having archived versions', () => {
    expect(terminalNote(detail({ status: 'ABANDONED' }))).toMatch(/closed before any version was loaded/);
    expect(terminalNote(detail({ status: 'ABANDONED', versions: [{
      id: 1, product: 'HEALTH', product_label: 'Health', slab_code: 'TYPE_1',
      effective_month: '2026-09-01', status: 'ARCHIVED', status_label: 'Archived',
      cell_count: 1, source_ref: '' }] }))).toMatch(/versions were archived/);
  });

  it('a short timestamp carries its full date, with the year, for the title', () => {
    expect(whenFull('2025-12-31T09:12:00+05:30')).toBe('31 Dec 2025, 09:12');
    expect(whenFull(null)).toBe('');
    // RECALIBRATED (UPLOAD-TIME-UTC-1): row() is created at 09:12 UTC
    // (+00:00), which is 14:42 India time; this used to expect the UTC
    // digits as written.
    expect(stepsFor(row()).at(0)?.full).toBe('03 Sep 2026, 14:42');
    expect(lastAct(row()).full).toBe('03 Sep 2026, 14:42');
  });

  it('versions subtitle, bar hint, terminal note', () => {
    expect(versionsSubtitle(detail({ status: 'DRAFTED' }))).toMatch(/nothing prices yet/);
    expect(versionsSubtitle(detail({ status: 'ACTIVATED' }))).toBe('the engine prices Sep 2026 Type 1 - Regular 70% from these');
    expect(versionsSubtitle(detail({ status: 'ABANDONED' }))).toMatch(/archived/);
    expect(versionsSubtitle(detail({ status: 'LINTED' }))).toBe('');
    expect(barHint('LINTED')).toMatch(/confirm dialog/);
    expect(barHint('DRAFTED')).toMatch(/engine prices from/);
    expect(barHint('ACTIVATED')).toBe('');
    expect(terminalNote(detail({ status: 'ACTIVATED' }))).toMatch(/Terminal. The engine prices Sep 2026/);
    expect(terminalNote(detail({ status: 'REFUSED' }))).toMatch(/refused batch/);
    expect(terminalNote(detail({ status: 'LINTED' }))).toBeNull();
    expect(terminalNote(detail({ status: 'DRAFTED' }))).toBeNull();
  });
  it('the action bar follows the SERVER flags only; the role note is for Operations on a draft', () => {
    expect(showActionBar(row())).toBe(true);
    expect(showActionBar(row({ actions: { draft: false, activate: false, abandon: false } }))).toBe(false);
    expect(roleNote(row({ status: 'DRAFTED' }), true, false)).toBe('Only Finance and Admin can activate.');
    expect(roleNote(row({ status: 'DRAFTED' }), true, true)).toBeNull();
    expect(roleNote(row({ status: 'DRAFTED' }), false, false)).toBeNull();   // viewer: the screen note covers it
    expect(roleNote(row({ status: 'LINTED' }), true, false)).toBeNull();
  });
});

describe('the next step is said in plain words (GRID-LOADS-NEXT-1)', () => {
  const drafted = (over: Partial<GridLoadDetail> = {}) => detail({
    status: 'DRAFTED', version_counts: { draft: 4, active: 0, archived: 0 },
    actions: { draft: false, activate: true, abandon: true }, ...over,
  });

  it('a drafted book says one step is left, names Activate, the slab and the month, and the way out', () => {
    const n = nextStep(drafted());
    expect(n?.step).toBe('ONE STEP LEFT');
    expect(n?.text).toBe('This book is not in use yet. Press Activate and Type 1 - Regular 70% '
      + 'policies from Sep 2026 on are priced from it. Wrong book? Press Abandon.');
  });

  it('a drafted book the reader cannot activate names who can, and never tells them to press it', () => {
    const n = nextStep(drafted({ actions: { draft: false, activate: false, abandon: true } }));
    expect(n?.step).toBe('ONE STEP LEFT');
    expect(n?.text).toBe('This book is not in use yet. Finance or Admin has to press Activate.');
  });

  it('versions activated outside the batch: Activate only closes it, and nothing is called unused', () => {
    const n = nextStep(drafted({ version_counts: { draft: 0, active: 4, archived: 0 } }));
    expect(n?.text).toBe('Its versions are already active. Press Activate to close this batch.');
    expect(n?.text).not.toMatch(/not in use/);
  });

  it('no draft left and no Activate offered: it says there is nothing to activate', () => {
    const n = nextStep(drafted({
      version_counts: { draft: 0, active: 0, archived: 4 },
      actions: { draft: false, activate: false, abandon: true },
    }));
    expect(n?.step).toBe('NOTHING TO ACTIVATE');
    expect(n?.text).toMatch(/Abandon it to close it/);
  });

  it('a linted book says nothing is loaded yet and names the act the server offers', () => {
    expect(nextStep(detail())).toEqual({
      step: 'STEP 2 OF 3',
      text: 'Nothing is loaded yet. Check the findings below, then press Load as DRAFT.',
    });
    expect(nextStep(detail({ actions: { draft: false, activate: false, abandon: false } }))?.text)
      .toBe('Nothing is loaded yet. Someone who can stage books has to press Load as DRAFT.');
  });

  it('a closed batch has no next step', () => {
    for (const status of ['ACTIVATED', 'REFUSED', 'ABANDONED'] as GridLoadStatus[]) {
      expect(nextStep(detail({ status }))).toBeNull();
    }
  });

  it('the layout picker says a new layout cannot be staged here', () => {
    expect(NEW_LAYOUT_NOTE).toMatch(/new layout has to be added to Concord first/);
    expect(NEW_LAYOUT_NOTE).toMatch(/cannot be staged here/);
  });
});

describe('a layout read from several files', () => {
  const two = {
    code: 'VOLUME_HEALTH', label: 'Volume health', slab_code: 'VOL_85', expect_sheets: [],
    parsed_blocks: ['volume_health_port_renewal'], enumerated_blocks: [],
    files: [{ key: 'slab', label: 'Health commitment slab grid (fresh)' },
      { key: 'port_renewal', label: 'Volume partner health grid (portability and renewal)' }],
  };
  const base = { shape: 'VOLUME_HEALTH', month: '2026-11', note: '', maxBytes: 8388608 };
  const book = { name: 'a.xlsx', size: 100 };

  it('the SERVER says how many files a layout takes; one rate book otherwise', () => {
    expect(shapeFiles(two).map((f) => f.key)).toEqual(['slab', 'port_renewal']);
    expect(shapeFiles({ ...two, files: undefined })).toEqual([{ key: 'book', label: 'Rate book' }]);
    expect(shapeFiles({ ...two, files: [] })).toEqual([{ key: 'book', label: 'Rate book' }]);
    expect(shapeFiles(undefined)).toHaveLength(1);
  });

  it('the Lint button waits for EVERY file and names the one still missing', () => {
    const labels = [two.files[1].label];
    const waiting = validateStage({ ...base, file: book, more: [null], moreLabels: labels });
    expect(stageReady(waiting)).toBe(false);
    expect(missingParts(waiting)).toEqual([
      'This layout takes 2 files. Still to add: '
      + 'Volume partner health grid (portability and renewal).']);
    const wrongType = validateStage({
      ...base, file: book, more: [{ name: 'b.csv', size: 5 }], moreLabels: labels });
    expect(wrongType.more).toBeDefined();
    const ready = validateStage({ ...base, file: book, more: [book], moreLabels: labels });
    expect(ready).toEqual({});
    // A one-file layout is exactly as before.
    expect(validateStage({ ...base, file: book })).toEqual({});
    expect(validateStage({ ...base, file: book, more: [] })).toEqual({});
  });

  it('a load shows every file it pinned; an older load shows its own row', () => {
    const files = [
      { key: 'slab', label: 'Slab', filename: 'slab.xlsx', md5: 'a'.repeat(32), size: 10 },
      { key: 'port_renewal', label: 'Renewal', filename: 'vol.xlsx', md5: 'b'.repeat(32), size: 20 }];
    expect(loadFiles(row({ files })).map((f) => f.filename)).toEqual(['slab.xlsx', 'vol.xlsx']);
    expect(fileNames(row({ files }))).toBe('slab.xlsx + vol.xlsx');
    // A dialog title names one file, or counts several.
    expect(loadSubject(row({ files }))).toBe('these 2 files');
    expect(loadSubject(row())).toBe(row().original_filename);
    const old = row();
    expect(loadFiles(old)).toEqual([{ key: 'book', label: 'Rate book',
      filename: old.original_filename, md5: old.book_md5, size: old.book_size }]);
    expect(fileNames(old)).toBe(old.original_filename);
  });
});

describe('the names line says what the DRAFT step did with the declared names', () => {
  const names = (over: Partial<DraftNames> = {}): DraftNames => ({
    tables: ['HEALTH.health_volume_row'], declared: 44, added: 44, already_present: 0,
    refused: [], ...over,
  });
  const withNames = (n: DraftNames | undefined) => detail({
    lint_report: { draft: {
      version_ids: [9], skipped: [], created_tables: [3], created_schemes: [],
      entries_added_to_existing_tables: [], at: '2026-12-15T10:00:00Z',
      ...(n ? { names: n } : {}) } },
  });

  it('nothing to say on an undrafted load, an older draft, or a grid with no declared names', () => {
    expect(namesLine(detail())).toBeNull();
    expect(namesLine(withNames(undefined))).toBeNull();
    expect(namesLine(withNames(names({ declared: 0, added: 0 })))).toBeNull();
  });

  it('added names are counted in plain words', () => {
    expect(namesLine(withNames(names()))).toEqual({
      tone: 'ok', refused: [],
      text: "44 insurer names added. A policy carrying the insurer's full name reads this grid." });
    expect(namesLine(withNames(names({ added: 1, already_present: 3 })))?.text)
      .toBe("1 insurer name added, 3 already there. A policy carrying the insurer's full name reads this grid.");
  });

  it('a refusal is LOUD: none went on, and it says who to tell', () => {
    const refused = [{ table: 'HEALTH.health_volume_row', source_key: 'Acme Ltd',
      member_value: 'VROW_X', why: 'no such row' }];
    const line = namesLine(withNames(names({ added: 0, refused })));
    expect(line?.tone).toBe('hold');
    expect(line?.refused).toEqual(refused);
    expect(line?.text).toContain('No insurer name was added: 1 declared name did not fit this book.');
    expect(line?.text).toContain('will hold');
    expect(line?.text).toContain('Concord team');
  });
});
