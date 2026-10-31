import { describe, expect, it } from 'vitest';
import type { VendorCommitSummary, VendorRow } from '../../api/types';
import {
  commitBarSentence, commitFlash, commitPlan, diffRows, drawerSub, gstLabel,
  orDash, rowNote, vendorBatchStatusMeta, vendorRowStatusMeta,
} from './vendorLogic';

// Built from escapes so the authored test stays ASCII (preship gate).
const DASH = '\u2014';   // em dash
const MIDDOT = '\u00b7'; // middle dot

function row(patch: Partial<VendorRow>): VendorRow {
  return {
    id: 1,
    source_index: 0,
    status: 'NEW',
    status_label: 'New vendor (no matching partner)',
    reason: '',
    commit_blocked_reason: '',
    vendor_code: 'VD-1003',
    name: 'Sample Vendor Gamma',
    partner_type: 'TYPE_1',
    gst_registered: false,
    tds_basis: 'INDIVIDUAL',
    gstin: '',
    pan: '',
    registered_address: '',
    email: '',
    rm: '',
    state: '',
    match_basis: '',
    matched_partner: null,
    matched_partner_id: null,
    diff: {},
    raw: { name: 'Sample Vendor Gamma' },
    ...patch,
  };
}

// The five DR-3b spec rows (mockup-spec section 7).
const NEW_ROW = row({});
const CODE_FILL = row({
  id: 2, source_index: 1, status: 'MATCHED', vendor_code: 'VD-1010',
  name: 'Plain Partner', partner_type: 'TYPE_2', match_basis: 'name',
  matched_partner: 'Plain Partner', matched_partner_id: 11,
  diff: { proposals: { code_fill: 'VD-1010' } },
});
const CONFLICT = row({
  id: 3, source_index: 2, status: 'CONFLICT', vendor_code: 'VC-100',
  name: 'Coded Partner', gst_registered: true, tds_basis: 'ORGANISATION',
  match_basis: 'code', matched_partner: 'Coded Partner',
  matched_partner_id: 12,
  diff: { gst_registered: { current: false, vendor: true } },
  reason: 'differs from the partner master: gst_registered - never '
    + 'auto-applied; resolve via the Partners screen',
});
const ALIAS_ADD = row({
  id: 4, source_index: 3, status: 'MATCHED', vendor_code: 'VC-100',
  name: 'Coded Partner Pvt Ltd', partner_type: '', gst_registered: null,
  tds_basis: '', match_basis: 'code', matched_partner: 'Coded Partner',
  matched_partner_id: 12,
  diff: { proposals: { alias_add: 'Coded Partner Pvt Ltd' } },
});
const ERROR_ROW = row({
  id: 5, source_index: 4, status: 'ERROR', vendor_code: 'VD-9999',
  partner_type: '', gst_registered: null, tds_basis: '',
  reason: 'duplicate vendor name in this payload (also row 0)',
});
// s49 place-of-supply: a matched partner with no state on record, and the
// vendor sent one - a recognised name FILLS (state_fill = the GST code); an
// unrecognised one carries no code, only a LOUD note (never a guess).
const STATE_FILL = row({
  id: 6, source_index: 5, status: 'MATCHED', vendor_code: '',
  name: 'Plain Partner', partner_type: 'TYPE_2', match_basis: 'name',
  matched_partner: 'Plain Partner', matched_partner_id: 11,
  state: 'Punjab', diff: { proposals: { state_fill: '03' } },
});
const STATE_NOTE = row({
  id: 7, source_index: 6, status: 'MATCHED', vendor_code: '',
  name: 'Plain Partner', partner_type: 'TYPE_2', match_basis: 'name',
  matched_partner: 'Plain Partner', matched_partner_id: 11,
  state: 'Atlantis',
  diff: {
    state_note: "state 'Atlantis' is not a recognised Indian state - "
      + 'state_code left unset (never guessed)',
  },
});
// s63 partner-load S-1: the GSTIN carry. A blank master GSTIN FILLS; with no
// state name, the state code is DECODED from the GSTIN's statutory two-digit
// prefix (state_fill present, state name '' -> rendered 'from GSTIN').
const GSTIN_FILL = row({
  id: 8, source_index: 7, status: 'MATCHED', vendor_code: 'VC-100',
  name: 'Coded Partner', match_basis: 'code', matched_partner: 'Coded Partner',
  matched_partner_id: 12, gstin: '27ABCDE1234F1Z5',
  diff: { proposals: { gstin_fill: '27ABCDE1234F1Z5', state_fill: '27' } },
});
const GSTIN_CONFLICT = row({
  id: 9, source_index: 8, status: 'CONFLICT', vendor_code: 'VC-100',
  name: 'Coded Partner', match_basis: 'code', matched_partner: 'Coded Partner',
  matched_partner_id: 12, gstin: '29ABCDE1234F1Z5',
  diff: {
    gstin: { current: '27ABCDE1234F1Z5', vendor: '29ABCDE1234F1Z5' },
  },
  reason: 'differs from the partner master: gstin - never auto-applied; '
    + 'resolve via the Partners screen',
});
const ALL = [NEW_ROW, CODE_FILL, CONFLICT, ALIAS_ADD, ERROR_ROW];

describe('vendorRowStatusMeta', () => {
  it('labels every status with a redundant glyph (never color alone)', () => {
    const statuses = ['NEW', 'MATCHED', 'CONFLICT', 'ERROR', 'COMMITTED'] as const;
    const seen = new Set<string>();
    for (const s of statuses) {
      const m = vendorRowStatusMeta(s);
      expect(m.label).toBeTruthy();
      expect(m.glyph).toBeTruthy();
      expect(m.fg).toMatch(/^var\(--/);
      seen.add(m.label + m.glyph);
    }
    expect(seen.size).toBe(statuses.length);   // per-member distinct cues
  });

  it('makes conflict + error LOUD (row tint + mark) and the rest calm-marked', () => {
    for (const s of ['CONFLICT', 'ERROR'] as const) {
      const m = vendorRowStatusMeta(s);
      expect(m.row).toBe('var(--bad-row)');
      expect(m.mark).toBe('var(--bad)');
    }
    expect(vendorRowStatusMeta('NEW').row).toBe('transparent');
    expect(vendorRowStatusMeta('MATCHED').row).toBe('transparent');
    expect(vendorRowStatusMeta('COMMITTED').row).toBe('var(--ok-row)');
  });
});

describe('vendorBatchStatusMeta', () => {
  it('covers the three batch statuses with distinct labeled chips', () => {
    expect(vendorBatchStatusMeta('STAGED').label).toBe('Staged');
    expect(vendorBatchStatusMeta('COMMITTED').label).toBe('Committed');
    const failed = vendorBatchStatusMeta('FAILED');
    expect(failed.label).toBe('Failed');
    expect(failed.fg).toBe('var(--bad)');
  });
});

describe('gstLabel / orDash', () => {
  it('renders the tri-state honestly: null is a dash, never No', () => {
    expect(gstLabel(true)).toBe('Yes');
    expect(gstLabel(false)).toBe('No');
    expect(gstLabel(null)).toBe(DASH);
  });
  it('dashes absent strings', () => {
    expect(orDash('')).toBe(DASH);
    expect(orDash(null)).toBe(DASH);
    expect(orDash('VC-100')).toBe('VC-100');
  });
});

describe('rowNote', () => {
  it('renders an authored server reason VERBATIM', () => {
    expect(rowNote(CONFLICT)).toBe(CONFLICT.reason);
    expect(rowNote(ERROR_ROW)).toBe(ERROR_ROW.reason);
  });
  it('surfaces a commit-blocked NEW row by its stored reason', () => {
    const blocked = row({
      commit_blocked_reason: 'cannot create a partner without partner_type',
    });
    expect(rowNote(blocked)).toBe(blocked.commit_blocked_reason);
  });
  it('derives the forward-looking notes for clean rows', () => {
    expect(rowNote(NEW_ROW)).toBe('Creates a new partner on commit.');
    expect(rowNote(CODE_FILL)).toBe('Will fill empty code: VD-1010.');
    expect(rowNote(ALIAS_ADD)).toBe('Will add alias: Coded Partner Pvt Ltd.');
    expect(rowNote(row({ status: 'MATCHED', match_basis: 'name' })))
      .toBe('Nothing to change.');
  });
  it('derives the past-tense notes after commit (match_basis discriminates '
    + 'created-NEW from accepted-MATCHED)', () => {
    expect(rowNote({ ...NEW_ROW, status: 'COMMITTED' }))
      .toBe('Partner created.');
    expect(rowNote({ ...CODE_FILL, status: 'COMMITTED' }))
      .toBe('Code filled: VD-1010.');
    expect(rowNote({ ...ALIAS_ADD, status: 'COMMITTED' }))
      .toBe('Alias added.');
    expect(rowNote(row({ status: 'COMMITTED', match_basis: 'name' })))
      .toBe('Committed unchanged.');
  });
  it('narrates a state fill and, after commit, its past tense (s49)', () => {
    expect(rowNote(STATE_FILL)).toBe('Will fill state: Punjab (03).');
    expect(rowNote({ ...STATE_FILL, status: 'COMMITTED' }))
      .toBe('State filled: Punjab (03).');
  });
  it('surfaces an unrecognised-state note verbatim, never a guess', () => {
    expect(rowNote(STATE_NOTE)).toContain('Atlantis');
    expect(rowNote(STATE_NOTE)).toContain('never guessed');
  });
  it('narrates a GSTIN fill + a from-GSTIN state fill (s63)', () => {
    expect(rowNote(GSTIN_FILL)).toBe(
      'Will fill GSTIN: 27ABCDE1234F1Z5. Will fill state: from GSTIN (27).');
    expect(rowNote({ ...GSTIN_FILL, status: 'COMMITTED' })).toBe(
      'GSTIN filled: 27ABCDE1234F1Z5. State filled: from GSTIN (27).');
  });
  it('appends the unusable-GSTIN note on a NEW row (s63 flag-echo find)', () => {
    const noted = row({
      diff: {
        gstin_note: "gstin 'Yes' is not a 15-character GSTIN - left OFF "
          + 'the record, never stored malformed / truncated / guessed '
          + '(fills additively once a real GSTIN arrives)',
      },
    });
    expect(rowNote(noted)).toContain('Creates a new partner on commit.');
    expect(rowNote(noted)).toContain('not a 15-character GSTIN');
  });
  it('appends an out-of-range GSTIN prefix note on a NEW row (s63)', () => {
    const noted = row({
      gstin: '99ABCDE1234F1Z5',
      diff: {
        state_note: "GSTIN '99ABCDE1234F1Z5' carries state-code prefix "
          + "'99' which is not a statutory GST state code - state_code "
          + 'left unset (never guessed)',
      },
    });
    expect(rowNote(noted)).toContain('Creates a new partner on commit.');
    expect(rowNote(noted)).toContain('never guessed');
  });
});

describe('commitPlan', () => {
  it('splits the spec batch into 3 applies + 2 skips', () => {
    const plan = commitPlan(ALL);
    expect(plan.apply.map((a) => a.kind))
      .toEqual(['create', 'code_fill', 'alias_add']);
    expect(plan.apply[0].text).toBe('Create: Sample Vendor Gamma');
    expect(plan.apply[1].text).toBe('Fill code VD-1010 on Plain Partner');
    expect(plan.apply[2].text)
      .toBe('Add alias Coded Partner Pvt Ltd to Coded Partner');
    expect(plan.skip).toEqual([
      { sourceIndex: 2, status: 'CONFLICT', reason: CONFLICT.reason },
      { sourceIndex: 4, status: 'ERROR', reason: ERROR_ROW.reason },
    ]);
    expect(plan.creates).toBe(1);
    expect(plan.codeFills).toBe(1);
    expect(plan.aliasAdds).toBe(1);
  });

  it('skips a commit-blocked NEW row with its stored reason', () => {
    const blocked = row({
      commit_blocked_reason: 'cannot create a partner without partner_type',
    });
    const plan = commitPlan([blocked]);
    expect(plan.apply).toEqual([]);
    expect(plan.skip).toEqual([{
      sourceIndex: 0, status: 'NEW',
      reason: 'cannot create a partner without partner_type',
    }]);
  });

  it('a zero-applicable batch still lists every skip (and may proceed)', () => {
    const plan = commitPlan([CONFLICT, ERROR_ROW]);
    expect(plan.apply).toEqual([]);
    expect(plan.skip.length).toBe(2);
  });

  it('emits a state_fill apply item + count (s49)', () => {
    const plan = commitPlan([STATE_FILL]);
    expect(plan.apply).toEqual([{
      kind: 'state_fill', text: 'Fill state Punjab (03) on Plain Partner',
    }]);
    expect(plan.stateFills).toBe(1);
  });

  it('emits gstin_fill + a from-GSTIN state fill (s63)', () => {
    const plan = commitPlan([GSTIN_FILL]);
    expect(plan.apply).toEqual([
      { kind: 'gstin_fill',
        text: 'Fill GSTIN 27ABCDE1234F1Z5 on Coded Partner' },
      { kind: 'state_fill',
        text: 'Fill state from GSTIN (27) on Coded Partner' },
    ]);
    expect(plan.gstinFills).toBe(1);
    expect(plan.stateFills).toBe(1);
  });

  it('a gstin conflict is a skip, never an apply (s63)', () => {
    const plan = commitPlan([GSTIN_CONFLICT]);
    expect(plan.apply).toEqual([]);
    expect(plan.skip).toEqual([{
      sourceIndex: 8, status: 'CONFLICT', reason: GSTIN_CONFLICT.reason,
    }]);
  });
});

describe('commitBarSentence', () => {
  it('states the full prediction', () => {
    expect(commitBarSentence(commitPlan(ALL))).toBe(
      'Committing will create 1 partner, fill 1 code, add 1 alias; '
      + '2 rows will be skipped.');
  });
  it('states a no-op commit honestly', () => {
    expect(commitBarSentence(commitPlan([CONFLICT])))
      .toBe('Committing will apply no changes; 1 row will be skipped.');
  });
  it('counts state fills in the prediction (s49)', () => {
    expect(commitBarSentence(commitPlan([STATE_FILL])))
      .toBe('Committing will fill 1 state.');
  });
  it('counts GSTIN fills in the prediction (s63)', () => {
    expect(commitBarSentence(commitPlan([GSTIN_FILL])))
      .toBe('Committing will fill 1 GSTIN, fill 1 state.');
  });
});

describe('commitFlash', () => {
  it('renders from the AUTHORITATIVE server summary', () => {
    const summary: VendorCommitSummary = {
      created: 1, code_filled: 1, aliases_added: 1, state_filled: 0,
      gstin_filled: 0, pan_filled: 0, address_filled: 0, accepted: 3,
      skipped: [
        { source_index: 2, status: 'CONFLICT', reason: 'x' },
        { source_index: 4, status: 'ERROR', reason: 'y' },
      ],
    };
    expect(commitFlash(summary)).toBe(
      'Committed: 1 partner created, 1 code filled, 0 GSTINs filled, '
      + '0 states filled, 1 alias added; 2 skipped.');
  });
  it('pluralises', () => {
    const summary: VendorCommitSummary = {
      created: 2, code_filled: 0, aliases_added: 2, state_filled: 3,
      gstin_filled: 2, pan_filled: 0, address_filled: 0, accepted: 4,
      skipped: [],
    };
    expect(commitFlash(summary)).toBe(
      'Committed: 2 partners created, 0 codes filled, 2 GSTINs filled, '
      + '3 states filled, 2 aliases added; 0 skipped.');
  });
});

describe('PAN and address (PARTNER-DOCS-SYNC-1)', () => {
  const FILLS = row({
    id: 20, source_index: 9, status: 'MATCHED', vendor_code: 'VC-100',
    name: 'Coded Partner', match_basis: 'code',
    matched_partner: 'Coded Partner', matched_partner_id: 12,
    pan: 'ABCDE1234F', registered_address: '1 Long Road, Mumbai',
    diff: { proposals: { pan_fill: 'ABCDE1234F',
                         address_fill: '1 Long Road, Mumbai' } },
  });

  it('plans both fills and says so in the row note, without the PAN', () => {
    const plan = commitPlan([FILLS]);
    expect(plan.panFills).toBe(1);
    expect(plan.addressFills).toBe(1);
    expect(plan.apply.map((a) => a.text)).toEqual([
      'Fill PAN on Coded Partner', 'Fill address on Coded Partner']);
    expect(rowNote(FILLS)).toBe('Will fill PAN. Will fill address.');
    expect(commitBarSentence(plan)).toBe(
      'Committing will fill 1 PAN, fill 1 address.');
  });

  it('shows the counts in the flash only when something filled', () => {
    const summary: VendorCommitSummary = {
      created: 0, code_filled: 0, aliases_added: 0, state_filled: 0,
      gstin_filled: 0, pan_filled: 2, address_filled: 3, accepted: 3,
      skipped: [],
    };
    expect(commitFlash(summary)).toBe(
      'Committed: 0 partners created, 0 codes filled, 0 GSTINs filled, '
      + '2 PANs filled, 3 addresses filled, 0 states filled, 0 aliases '
      + 'added; 0 skipped.');
  });

  it('marks a fill and a differing PAN in the table', () => {
    const fields = diffRows(FILLS);
    expect(fields.find((d) => d.field === 'pan')?.highlight).toBe('fill');
    expect(fields.find((d) => d.field === 'address')?.highlight).toBe('fill');
    const conflict = row({
      id: 21, source_index: 10, status: 'CONFLICT', reason: 'differs',
      pan: 'ZZZZZ9999Z',
      diff: { pan: { current: 'ABCDE1234F', vendor: 'ZZZZZ9999Z' } },
    });
    expect(diffRows(conflict).find((d) => d.field === 'pan')?.highlight)
      .toBe('differs');
  });

  it('puts a pan or address note in the row note', () => {
    const noted = row({
      id: 22, source_index: 11, status: 'MATCHED', vendor_code: 'VC-100',
      name: 'Coded Partner', match_basis: 'code',
      diff: { pan_note: 'pan is not a PAN', address_note: 'address differs' },
    });
    expect(rowNote(noted)).toBe('pan is not a PAN. address differs.');
  });
});

describe('diffRows', () => {
  it('highlights the differing field from the recorded diff', () => {
    const rows = diffRows(CONFLICT);
    const gst = rows.find((r) => r.field === 'gst_registered');
    expect(gst).toEqual({
      field: 'gst_registered', current: 'No', vendor: 'Yes',
      highlight: 'differs',
    });
    // The name row shows master vs vendor side by side, unhighlighted.
    expect(rows[0]).toEqual({
      field: 'name', current: 'Coded Partner', vendor: 'Coded Partner',
      highlight: null,
    });
  });

  it('marks a code-fill proposal as fill (empty -> vendor code)', () => {
    const rows = diffRows(CODE_FILL);
    const code = rows.find((r) => r.field === 'code');
    expect(code).toEqual({
      field: 'code', current: DASH + ' empty', vendor: 'VD-1010',
      highlight: 'fill',
    });
  });

  it('renders unknown master values as an honest dash (never guessed)', () => {
    const rows = diffRows(CODE_FILL);
    expect(rows.find((r) => r.field === 'type')?.current).toBe(DASH);
    expect(rows.find((r) => r.field === 'tds_basis')?.current).toBe(DASH);
  });

  it('renders an absent vendor gst as a dash via the tri-state', () => {
    const rows = diffRows(ALIAS_ADD);
    expect(rows.find((r) => r.field === 'gst_registered')?.vendor).toBe(DASH);
  });

  it('marks a state-fill proposal as fill (empty -> name + code, s49)', () => {
    const state = diffRows(STATE_FILL).find((r) => r.field === 'state');
    expect(state).toEqual({
      field: 'state', current: DASH + ' empty', vendor: 'Punjab (03)',
      highlight: 'fill',
    });
  });

  it('shows an unrecognised vendor state unhighlighted (note carries the why)', () => {
    const state = diffRows(STATE_NOTE).find((r) => r.field === 'state');
    expect(state).toEqual({
      field: 'state', current: DASH, vendor: 'Atlantis', highlight: null,
    });
  });

  it('omits the state row entirely when the vendor sent none', () => {
    expect(diffRows(CODE_FILL).find((r) => r.field === 'state')).toBeUndefined();
  });

  it('marks a gstin-fill proposal as fill and a differing gstin as differs '
    + '(s63)', () => {
    const fill = diffRows(GSTIN_FILL).find((r) => r.field === 'gstin');
    expect(fill).toEqual({
      field: 'gstin', current: DASH + ' empty', vendor: '27ABCDE1234F1Z5',
      highlight: 'fill',
    });
    const differs = diffRows(GSTIN_CONFLICT).find((r) => r.field === 'gstin');
    expect(differs).toEqual({
      field: 'gstin', current: '27ABCDE1234F1Z5', vendor: '29ABCDE1234F1Z5',
      highlight: 'differs',
    });
  });

  it('renders a from-GSTIN state fill when no state name arrived (s63)', () => {
    const state = diffRows(GSTIN_FILL).find((r) => r.field === 'state');
    expect(state).toEqual({
      field: 'state', current: DASH + ' empty', vendor: 'from GSTIN (27)',
      highlight: 'fill',
    });
  });

  it('omits the gstin row entirely when the vendor sent none', () => {
    expect(diffRows(CODE_FILL).find((r) => r.field === 'gstin')).toBeUndefined();
  });
});

describe('drawerSub', () => {
  it('describes the match provenance', () => {
    expect(drawerSub(CONFLICT))
      .toBe('payload row #2 ' + MIDDOT + ' matched by code VC-100');
    expect(drawerSub(CODE_FILL))
      .toBe('payload row #1 ' + MIDDOT + ' matched by name');
    expect(drawerSub(NEW_ROW)).toBe('payload row #0');
  });
});
