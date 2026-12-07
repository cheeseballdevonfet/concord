import { describe, expect, it } from 'vitest';
import type {
  LintFinding, TemplateDiff, TemplateProposalDetail, TemplateProposalRow,
  TemplateProposalStatus, UploadLayout, UploadLayoutIndex,
} from '../../api/types';
import {
  DATE_FORMAT_OPTIONS, DEFAULT_MAX_SAMPLE_BYTES, DIFF_GROUPS, FORM_TEXT,
  applyAbsentReason, barHint, dateFormatLabel,
  bytesText, changeSummary, columnRows, defaultLayout, diffGroups, findingsSorted,
  formFromLayout, formValid, headerOptions, md5Short, newLayoutProposals,
  pendingChanges, plural,
  proposalStatusMeta,
  proposalSteps, proposalsFor, sampleError, sampleRule, sampleValuesFor,
  submitBlockers, terminalNote, totalChanges, validateForm, whenFull,
} from './layoutsLogic';

const STATUSES: TemplateProposalStatus[] = ['PROPOSED', 'APPLIED', 'DISCARDED'];
const OPS = { id: 3, username: 'ops', name: 'Arjun Mehta' };
const FIN = { id: 2, username: 'finance', name: 'Priya Nair' };

const INDEX: UploadLayoutIndex = {
  canonical_fields: ['policy_no', 'product', 'insurer', 'partner', 'net_premium',
    'remark', 'vehicle_no', 'gvw'],
  required_fields: ['policy_no', 'product', 'insurer', 'partner', 'net_premium'],
  attribute_fields: ['gvw', 'vehicle_no'],
  sources: [{ code: 'UPLOAD', label: 'Bulk upload' }, { code: 'PORTAL', label: 'Portal' }],
  tracked_names: ['Client closure export (July book)'],
  max_sample_bytes: DEFAULT_MAX_SAMPLE_BYTES,
  can_propose: true,
  can_apply: true,
  templates: [],
  proposals: [],
};

function layout(over: Partial<UploadLayout> = {}): UploadLayout {
  return {
    id: 7, name: 'Client closure export (July book)', source: 'UPLOAD',
    source_label: 'Bulk upload', sheet_name: 'Master Final Sheet',
    header_row_index: 0, date_format: 'DAY_FIRST',
    column_map: {
      policy_no: 'policy_no', product: 'Product', insurer: 'Company Names',
      partner: 'Partner Name', net_premium: 'net_premium',
    },
    is_active: true, batches: 1, consolidated_batches: 1, tracked: true,
    ...over,
  };
}

function proposal(over: Partial<TemplateProposalRow> = {}): TemplateProposalRow {
  return {
    id: 31, template_id: 7, name: 'Client closure export (July book)',
    source: 'UPLOAD', sheet_name: 'Master Final Sheet', header_row_index: 0,
    date_format: 'DAY_FIRST',
    creates_template: false, status: 'PROPOSED', status_label: 'Proposed',
    counts: { BLOCKING: 0, WARN: 2, INFO: 1 }, blocking: false, stale: false,
    change_counts: { added: 0, repointed: 1, unmapped: 0, settings: 0 },
    sample_filename: 'Master payout July.xlsx', sample_md5: '912e9f60b681cdf8aaeb9e887c2dacfd',
    sample_size: 57344, note: 'from Pooja',
    created_by: OPS, created_at: '2026-09-03T14:20:00+05:30',
    closed_by: null, closed_at: null, close_reason: '',
    actions: { apply: true, discard: true },
    ...over,
  };
}

function detail(over: Partial<TemplateProposalDetail> = {}): TemplateProposalDetail {
  return { ...proposal(), report: {}, column_map: {}, ...over };
}

describe('the status vocabulary is exhaustive and nothing here is red', () => {
  it('every status has a label; Applied is the only green', () => {
    for (const s of STATUSES) expect(proposalStatusMeta(s).label.length).toBeGreaterThan(0);
    expect(proposalStatusMeta('APPLIED').fg).toBe('var(--ok)');
    // A discarded proposal changed nothing, so it is muted, never a refusal.
    expect(proposalStatusMeta('DISCARDED').fg).toBe('var(--faint)');
    expect(proposalStatusMeta('PROPOSED').fg).toBe('var(--ink)');
  });
  it('a status this build does not know shows AS its code', () => {
    expect(proposalStatusMeta('SUPERSEDED' as TemplateProposalStatus).label).toBe('SUPERSEDED');
  });
});

describe('the diff reads without colour', () => {
  const diff: TemplateDiff = {
    repointed: { partner: ['Partner Name', 'Partner Name Cleaned'] },
    unmapped: { remark: 'Remark', policy_no: 'policy_no' },
    added: { gvw: 'GVW' },
    settings_changed: { sheet_name: ['Sheet1', 'Master Final Sheet'] },
  };
  it('groups in review order, each item saying what WAS and what BECOMES', () => {
    const groups = diffGroups(diff, INDEX.required_fields);
    expect(groups.map((g) => g.key)).toEqual(
      ['repointed', 'unmapped', 'added', 'settings_changed']);
    expect(groups[0].items).toEqual([{
      field: 'partner', was: 'Partner Name', becomes: 'Partner Name Cleaned',
      required: true, dropped: false,
    }]);
    // An unmapped field BECOMES nothing, and that is said in words.
    expect(groups[1].items[0]).toMatchObject({
      field: 'policy_no', was: 'policy_no', becomes: 'no column',
      required: true, dropped: true,
    });
    expect(groups[1].items.map((i) => i.field)).toEqual(['policy_no', 'remark']);
    expect(groups[2].items[0]).toMatchObject({ field: 'gvw', was: 'no column', becomes: 'GVW' });
    expect(groups[3].items[0]).toMatchObject({
      field: 'sheet_name', was: 'Sheet1', becomes: 'Master Final Sheet',
    });
  });
  it('a changed source reads as its LABEL, never the raw enum code', () => {
    const groups = diffGroups(
      { added: {}, repointed: {}, unmapped: {},
        settings_changed: { source: ['PORTAL', 'UPLOAD'] } },
      [], INDEX.sources);
    expect(groups[3].items[0]).toMatchObject({
      field: 'source', was: 'Portal', becomes: 'Bulk upload',
    });
    // A code the index does not list still shows - as itself, never blank.
    const unknown = diffGroups(
      { added: {}, repointed: {}, unmapped: {},
        settings_changed: { source: ['LEAD', 'UPLOAD'] } }, [], INDEX.sources);
    expect(unknown[3].items[0].was).toBe('LEAD');
    // Any other setting is untouched.
    const rows = diffGroups(
      { added: {}, repointed: {}, unmapped: {},
        settings_changed: { header_row_index: [0, 3] } }, [], INDEX.sources);
    expect(rows[3].items[0]).toMatchObject({ was: '0', becomes: '3' });
  });

  it('an absent diff yields four empty groups, never a crash', () => {
    const groups = diffGroups(undefined, INDEX.required_fields);
    expect(groups).toHaveLength(DIFF_GROUPS.length);
    expect(groups.every((g) => g.items.length === 0)).toBe(true);
  });
  it('change counts and the one-line summary', () => {
    expect(totalChanges({ added: 1, repointed: 2, unmapped: 0, settings: 1 })).toBe(4);
    expect(totalChanges(undefined)).toBe(0);
    expect(changeSummary({ added: 0, repointed: 1, unmapped: 0, settings: 0 }, false))
      .toBe('1 field repointed');
    expect(changeSummary({ added: 2, repointed: 1, unmapped: 1, settings: 1 }, false))
      .toBe('1 field repointed, 1 field unmapped, 2 fields added, 1 setting changed');
    expect(changeSummary({ added: 0, repointed: 0, unmapped: 0, settings: 0 }, false))
      .toBe('no change');
    expect(changeSummary({ added: 8, repointed: 0, unmapped: 0, settings: 0 }, true))
      .toBe('creates this layout');
  });
});

describe('the columns tab', () => {
  it('lists mapped fields in the SERVER canonical order, then the unmapped', () => {
    const { mapped, unmapped } = columnRows(layout(), INDEX);
    expect(mapped.map((r) => r.field)).toEqual(
      ['policy_no', 'product', 'insurer', 'partner', 'net_premium']);
    expect(unmapped.map((r) => r.field)).toEqual(['remark', 'vehicle_no', 'gvw']);
    expect(mapped[0]).toMatchObject({ label: 'policy_no', required: true, attribute: false });
    expect(unmapped.find((r) => r.field === 'gvw')).toMatchObject({
      attribute: true, required: false, mapped: false,
    });
  });
  it('a key the vocabulary no longer knows is still shown - it IS in the row', () => {
    const { mapped } = columnRows(layout({ column_map: { policy_no: 'A', legacy_col: 'B' } }), INDEX);
    expect(mapped.map((r) => r.field)).toEqual(['policy_no', 'legacy_col']);
  });
  it('no layout, no rows', () => {
    expect(columnRows(null, INDEX)).toEqual({ mapped: [], unmapped: [] });
  });
});

describe('the propose form mirrors the server rules', () => {
  const form = formFromLayout(layout(), INDEX);

  it('starts from the live layout', () => {
    expect(form).toMatchObject({
      templateId: 7, sheetName: 'Master Final Sheet', headerRow: '0', source: 'UPLOAD',
    });
    expect(form.map.partner).toBe('Partner Name');
    // A copy, not the layout's own object.
    form.map.partner = 'x';
    expect(layout().column_map.partner).toBe('Partner Name');
  });
  it('a new layout starts empty on the first source', () => {
    const blank = formFromLayout(null, INDEX);
    expect(blank).toMatchObject({ templateId: null, name: '', source: 'UPLOAD', headerRow: '0' });
    expect(blank.map).toEqual({});
  });
  it('each rule has its own message', () => {
    const base = formFromLayout(layout(), INDEX);
    expect(validateForm(base, false)).toEqual({});
    expect(validateForm({ ...base, name: '' }, true).name).toBe(FORM_TEXT.name);
    expect(validateForm({ ...base, name: 'x'.repeat(201) }, true).name).toBe(FORM_TEXT.nameLong);
    expect(validateForm({ ...base, name: 'a\tb' }, true).name).toBe(FORM_TEXT.control);
    expect(validateForm({ ...base, sheetName: 'a\nb' }, false).sheetName).toBe(FORM_TEXT.control);
    expect(validateForm({ ...base, headerRow: '' }, false).headerRow).toBe(FORM_TEXT.headerRow);
    expect(validateForm({ ...base, headerRow: 'first' }, false).headerRow).toBe(FORM_TEXT.headerRow);
    expect(validateForm({ ...base, headerRow: '1001' }, false).headerRow).toBe(FORM_TEXT.headerRow);
    expect(validateForm({ ...base, headerRow: '1000' }, false).headerRow).toBeUndefined();
    expect(validateForm({ ...base, note: 'x'.repeat(501) }, false).note).toBe(FORM_TEXT.note);
    expect(validateForm({ ...base, map: { partner: '' } }, false).labels)
      .toEqual({ partner: FORM_TEXT.label });
    expect(validateForm({ ...base, map: { partner: 'a\tb' } }, false).labels)
      .toEqual({ partner: FORM_TEXT.control });
    expect(formValid(validateForm(base, false))).toBe(true);
  });
  it('the name is only required for a NEW layout', () => {
    const base = { ...formFromLayout(layout(), INDEX), name: '' };
    expect(validateForm(base, false).name).toBeUndefined();
    expect(validateForm(base, true).name).toBe(FORM_TEXT.name);
  });
});

describe('what the operator has changed so far', () => {
  const live = layout();
  it('counts added, repointed, unmapped and each setting', () => {
    const base = formFromLayout(live, INDEX);
    expect(pendingChanges(base, live)).toEqual(
      { added: 0, repointed: 0, unmapped: 0, settings: 0 });
    const moved = { ...base, map: { ...base.map, partner: 'Partner Name Cleaned' } };
    expect(pendingChanges(moved, live).repointed).toBe(1);
    const added = { ...base, map: { ...base.map, gvw: 'GVW' } };
    expect(pendingChanges(added, live).added).toBe(1);
    const dropped = { ...base, map: { ...base.map } };
    delete dropped.map.remark;
    delete dropped.map.partner;
    expect(pendingChanges(dropped, live).unmapped).toBe(1);
    expect(pendingChanges({ ...base, sheetName: 'Sheet1' }, live).settings).toBe(1);
    expect(pendingChanges({ ...base, headerRow: '3' }, live).settings).toBe(1);
    // UPLOAD-LAYOUT-DATE-1: the date order is a setting like the others.
    expect(pendingChanges({ ...base, dateFormat: 'MONTH_FIRST' }, live).settings).toBe(1);
    expect(pendingChanges({ ...base, dateFormat: '' }, live).settings).toBe(1);
    expect(pendingChanges({ ...base, source: 'PORTAL' }, live).settings).toBe(1);
    // Reactivating a switched-off layout is a change too.
    expect(pendingChanges(base, layout({ is_active: false })).settings).toBe(1);
  });
  it('a new layout is all-added', () => {
    const blank = { ...formFromLayout(null, INDEX), map: { policy_no: 'A', product: 'B' } };
    expect(pendingChanges(blank, null)).toEqual(
      { added: 2, repointed: 0, unmapped: 0, settings: 0 });
  });
});

describe('a disabled Propose button always says why', () => {
  const live = layout();
  it('names the unmet rule, and refuses a proposal that proposes nothing', () => {
    const base = formFromLayout(live, INDEX);
    expect(submitBlockers(base, live, false))
      .toEqual(['Nothing has changed yet - a proposal must change something.']);
    const moved = { ...base, map: { ...base.map, partner: 'Partner Name Cleaned' } };
    expect(submitBlockers(moved, live, false)).toEqual([]);
    const broken = { ...moved, map: { ...moved.map, insurer: '' } };
    expect(submitBlockers(broken, live, false)[0]).toContain('1 field need a column: insurer.');
    expect(submitBlockers({ ...base, name: '' }, null, true)[0]).toBe(FORM_TEXT.name);
    expect(submitBlockers({ ...formFromLayout(null, INDEX), name: 'New' }, null, true))
      .toEqual(['Map at least one field before proposing a new layout.']);
  });
});

describe('the sample', () => {
  it('the rule is worded from the SERVER cap', () => {
    expect(sampleRule(12 * 1024 * 1024)).toBe('Choose the .xlsx sample (under 12 MB).');
    expect(sampleRule(1.5 * 1024 * 1024)).toContain('1.5 MB');
  });
  it('refuses only what the SERVER refuses: an empty file and an oversize one', () => {
    expect(sampleError(null, 100)).toBeNull();
    expect(sampleError({ name: 'a.xlsx', size: 5 }, 100)).toBeNull();
    // The extension is NOT a rule: the server reads the archive's bytes,
    // and a real export can arrive misnamed. Refusing it here would push
    // the operator onto the free-text path this feature exists to avoid.
    expect(sampleError({ name: 'ClosureBook_Sep', size: 5 }, 100)).toBeNull();
    expect(sampleError({ name: 'a.XLS', size: 5 }, 100)).toBeNull();
    expect(sampleError({ name: 'a.xlsx', size: 0 }, 100)).toMatch(/empty/);
    expect(sampleError({ name: 'a.xlsx', size: 101 }, 100)).toMatch(/under/);
  });
  it('the column values come STRUCTURALLY off the finding, never from its prose', () => {
    const findings: LintFinding[] = [{
      severity: 'WARN', code: 'field_repointed', where: 'partner',
      message: 'reads ... The sample\'s column holds: reworded at any time.',
      values: ['Tirupati', 'XLNC'],
    }];
    expect(sampleValuesFor(findings, 'partner')).toEqual(['Tirupati', 'XLNC']);
    expect(sampleValuesFor(findings, 'insurer')).toEqual([]);
    expect(sampleValuesFor(undefined, 'partner')).toEqual([]);
    // A finding without values yields none - it never guesses.
    expect(sampleValuesFor([{ ...findings[0], values: undefined }], 'partner')).toEqual([]);
  });
});

describe('findings, formatting and the acts', () => {
  it('findings sort BLOCKING, WARN, INFO', () => {
    const f = (severity: 'BLOCKING' | 'WARN' | 'INFO', code: string): LintFinding =>
      ({ severity, code, where: '', message: '' });
    expect(findingsSorted([f('INFO', 'i'), f('BLOCKING', 'b'), f('WARN', 'w')])
      .map((x) => x.code)).toEqual(['b', 'w', 'i']);
    expect(findingsSorted(undefined)).toEqual([]);
  });
  it('bytes group in threes; a digest keeps both ends', () => {
    expect(bytesText(57344)).toBe('57,344');
    expect(bytesText(null)).toBe('\u2014');
    expect(md5Short('912e9f60b681cdf8aaeb9e887c2dacfd')).toBe('912e\u2026acfd');
    expect(md5Short('')).toBe('\u2014');
    expect(plural(1, 'field')).toBe('1 field');
  });
  it('the two steps say who and when, with the year on the title', () => {
    const open = proposalSteps(proposal());
    expect(open.map((s) => s.label)).toEqual(['PROPOSED', 'NOT YET DECIDED']);
    expect(open[0]).toMatchObject({ by: 'Arjun Mehta', done: true });
    expect(open[0].full).toBe('03 Sep 2026, 14:20');
    expect(open[1]).toMatchObject({ by: 'waiting for a reviewer', done: false });
    const applied = proposalSteps(proposal({
      status: 'APPLIED', closed_by: FIN, closed_at: '2026-09-03T15:02:00+05:30' }));
    expect(applied[1]).toMatchObject({ label: 'APPLIED', by: 'Priya Nair', done: true });
    expect(proposalSteps(proposal({ status: 'DISCARDED', closed_by: OPS,
      closed_at: '2026-09-03T15:02:00+05:30' }))[1].label).toBe('DISCARDED');
    expect(whenFull(null)).toBe('');
    // UPLOAD-TIME-UTC-1: a UTC stamp reads as India time, date and clock.
    expect(whenFull('2026-09-03T19:02:00Z')).toBe('04 Sep 2026, 00:32');
  });
  it('selection and per-layout filtering', () => {
    const layouts = [layout({ id: 7 }), layout({ id: 8 })];
    expect(defaultLayout(layouts, 8)).toBe(8);
    expect(defaultLayout(layouts, 99)).toBe(7);
    expect(defaultLayout([], null)).toBeNull();
    const all = [proposal({ id: 1, template_id: 7 }), proposal({ id: 2, template_id: 8 }),
      proposal({ id: 3, template_id: null })];
    expect(proposalsFor(all, 7).map((p) => p.id)).toEqual([1]);
    expect(proposalsFor(all, 7, true).map((p) => p.id)).toEqual([1, 3]);
  });
  it('a column dropdown lists each header once and marks the repeated ones', () => {
    // The August testing file carries 'Remark' and 'AGE' twice. Listed
    // twice, they were two options with one value (and one React key).
    const opts = headerOptions(['Segment', 'Remark', 'AGE', 'Policy No.', 'Remark', 'AGE']);
    expect(opts.map((o) => o.value)).toEqual(['Segment', 'Remark', 'AGE', 'Policy No.']);
    expect(opts.filter((o) => o.repeated).map((o) => o.value)).toEqual(['Remark', 'AGE']);
    expect(opts[1].label).toBe('Remark (in the file 2 times - refused at upload)');
    expect(opts[0]).toEqual({ value: 'Segment', label: 'Segment', repeated: false });
    expect(headerOptions([])).toEqual([]);
  });
  it('an open proposal that creates a layout is listed on its own', () => {
    // It belongs to no stored layout, so no layout's Proposals tab shows it;
    // the list itself must, or the reviewer cannot reach it.
    const all = [
      proposal({ id: 1, template_id: 7 }),
      proposal({ id: 3, template_id: null, status: 'PROPOSED' }),
      proposal({ id: 4, template_id: null, status: 'DISCARDED' }),
      proposal({ id: 5, template_id: null, status: 'APPLIED' }),
      proposal({ id: 6, template_id: null, status: 'PROPOSED' }),
    ];
    expect(newLayoutProposals(all).map((p) => p.id)).toEqual([3, 6]);
    expect(newLayoutProposals([proposal({ id: 1, template_id: 7 })])).toEqual([]);
    expect(newLayoutProposals([])).toEqual([]);
  });
});

describe('why the Apply control is absent, when it is', () => {
  it('names the reason, and says nothing when the act is offered', () => {
    expect(applyAbsentReason(proposal(), true)).toBeNull();
    expect(applyAbsentReason(proposal({ blocking: true,
      actions: { apply: false, discard: true } }), true))
      .toContain('cannot be applied while it has a BLOCKING finding');
    expect(applyAbsentReason(proposal({ stale: true,
      actions: { apply: false, discard: true } }), true))
      .toContain('changed after this was reviewed');
    expect(applyAbsentReason(proposal({ actions: { apply: false, discard: true } }), false))
      .toBe('Only Finance and Admin can apply a layout change.');
    // A closed proposal is covered by the terminal note, not by this line.
    expect(applyAbsentReason(proposal({ status: 'APPLIED',
      actions: { apply: false, discard: false } }), true)).toBeNull();
  });
  it('the terminal note and the bar hint', () => {
    expect(terminalNote(proposal())).toBeNull();
    expect(terminalNote(proposal({ status: 'APPLIED' })))
      .toContain('policies already loaded keep the values');
    expect(terminalNote(proposal({ status: 'DISCARDED' })))
      .toContain('never touched');
    expect(barHint(detail())).toBe(
      'Applying moves 1 thing for every future upload of this layout.');
    expect(barHint(detail({ creates_template: true }))).toContain('creates the layout');
  });
});

describe('the date order a layout declares (UPLOAD-LAYOUT-DATE-1)', () => {
  it('starts from the layout as it stands', () => {
    expect(formFromLayout(layout(), INDEX).dateFormat).toBe('DAY_FIRST');
    expect(formFromLayout(layout({ date_format: '' }), INDEX).dateFormat).toBe('');
  });

  it('a new layout starts undeclared - never day-first by default', () => {
    expect(formFromLayout(null, INDEX).dateFormat).toBe('');
  });

  it('offers undeclared and the two orders, by the server\'s own codes', () => {
    expect(DATE_FORMAT_OPTIONS.map((o) => o.value))
      .toEqual(['', 'DAY_FIRST', 'MONTH_FIRST']);
  });

  it('words each code, and an unknown one as undeclared', () => {
    expect(dateFormatLabel('DAY_FIRST')).toBe('Day first (31-12-2026)');
    expect(dateFormatLabel('MONTH_FIRST')).toBe('Month first (12-31-2026)');
    expect(dateFormatLabel('')).toBe('Not declared');
    expect(dateFormatLabel('SOMETHING_ELSE')).toBe('Not declared');
  });

  it('names the date order in the settings group of a diff', () => {
    expect(DIFF_GROUPS.find((g) => g.key === 'settings_changed')?.label)
      .toBe('SHEET / HEADER / SOURCE / DATES');
  });
});
