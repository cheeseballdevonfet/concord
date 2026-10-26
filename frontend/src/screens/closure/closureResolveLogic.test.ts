import { describe, expect, it } from 'vitest';
import type { IngestionCounts, RevalidateSummary } from '../../api/types';
import {
  PARTNER_TYPE_OPTIONS, TDS_BASIS_OPTIONS, canResolve, emptyPartnerForm,
  insurerOptions, partnerCodeError, partnerCreatePayload, partnerFormValid,
  partnerOptions, splitNameCode,
  recheckFlash, recheckState, validatePartnerForm, wordTransitions,
} from './closureResolveLogic';

// Built from escapes so the authored test stays ASCII (preship gate).
const ARROW = '\u2192';   // right arrow
const TIMES = '\u00d7';   // multiplication sign

function counts(patch: Partial<IngestionCounts>): IngestionCounts {
  return {
    VALID: 0, CONSOLIDATED: 0, ERROR: 0, DUPLICATE: 0, HELD: 0, total: 0,
    ...patch,
  };
}

function summary(patch: Partial<RevalidateSummary>): RevalidateSummary {
  return {
    changed: 0,
    transitions: {},
    before_counts: counts({}),
    after_counts: counts({}),
    ...patch,
  };
}

describe('canResolve', () => {
  it('routes the insurer partition through can_edit_insurers only', () => {
    expect(canResolve('insurer',
      { can_edit_insurers: true, can_edit_partners: false })).toBe(true);
    expect(canResolve('insurer',
      { can_edit_insurers: false, can_edit_partners: true })).toBe(false);
  });

  it('routes the partner partition through can_edit_partners only', () => {
    expect(canResolve('partner',
      { can_edit_insurers: false, can_edit_partners: true })).toBe(true);
    expect(canResolve('partner',
      { can_edit_insurers: true, can_edit_partners: false })).toBe(false);
  });
});

describe('recheckState', () => {
  it('is hidden entirely when the role may not re-validate', () => {
    expect(recheckState({ status: 'VALIDATED', can_revalidate: false }))
      .toEqual({ kind: 'hidden' });
  });

  it('is ready only on a VALIDATED batch', () => {
    expect(recheckState({ status: 'VALIDATED', can_revalidate: true }))
      .toEqual({ kind: 'ready' });
  });

  it('is ready on a consolidated batch while rows are still waiting', () => {
    // RECALIBRATED (RECHECK-AFTER-1, 2026-10-26): held rows of a
    // consolidated batch can be re-checked; with none it is blocked.
    expect(recheckState({ status: 'CONSOLIDATED', can_revalidate: true,
      counts: { HELD: 3, VALID: 0 } })).toEqual({ kind: 'ready' });
    const s = recheckState({ status: 'CONSOLIDATED', can_revalidate: true,
      counts: { HELD: 0, VALID: 0 } });
    expect(s.kind).toBe('blocked');
    if (s.kind === 'blocked') expect(s.reason).toContain('Consolidated');
  });

  it('is blocked-with-reason on FAILED and UPLOADED too', () => {
    for (const status of ['FAILED', 'UPLOADED'] as const) {
      expect(recheckState({ status, can_revalidate: true }).kind)
        .toBe('blocked');
    }
  });
});

describe('wordTransitions', () => {
  it('words each transition with arrow + count, stably sorted', () => {
    expect(wordTransitions({ 'HELD->VALID': 3, 'HELD->DUPLICATE': 1 }))
      .toBe('HELD ' + ARROW + ' DUPLICATE ' + TIMES + '1, '
        + 'HELD ' + ARROW + ' VALID ' + TIMES + '3');
  });
});

describe('recheckFlash', () => {
  it('rows changed = ok tone, wording the transitions + remaining holds', () => {
    const f = recheckFlash(summary({
      changed: 3,
      transitions: { 'HELD->VALID': 3 },
      after_counts: counts({ VALID: 3, HELD: 2, total: 5 }),
    }));
    expect(f.tone).toBe('ok');
    expect(f.text).toContain('3 rows');
    expect(f.text).toContain('HELD ' + ARROW + ' VALID');
    expect(f.text).toContain('2 rows still held');
  });

  it('nothing changed while rows stay held = warn, never success green', () => {
    const f = recheckFlash(summary({
      changed: 0,
      after_counts: counts({ HELD: 4, total: 4 }),
    }));
    expect(f.tone).toBe('warn');
    expect(f.text).toContain('Nothing changed');
    expect(f.text).toContain('4 rows still held');
  });

  it('nothing changed and nothing held = a calm ok no-op', () => {
    const f = recheckFlash(summary({
      changed: 0,
      after_counts: counts({ VALID: 4, total: 4 }),
    }));
    expect(f.tone).toBe('ok');
    expect(f.text).toContain('Nothing to change');
  });

  it('rows changed WITHOUT a status transition drop the parenthetical', () => {
    // e.g. a held row whose resolution moved from the insurer to the
    // partner: changed=1, transitions={} - never an empty "()".
    const f = recheckFlash(summary({
      changed: 1,
      transitions: {},
      after_counts: counts({ HELD: 1, total: 1 }),
    }));
    expect(f.tone).toBe('ok');
    expect(f.text).not.toContain('(');
    expect(f.text).toContain('1 row ');
  });

  it('singulars read correctly', () => {
    const f = recheckFlash(summary({
      changed: 1,
      transitions: { 'HELD->VALID': 1 },
      after_counts: counts({ VALID: 1, HELD: 1, total: 2 }),
    }));
    expect(f.text).toContain('1 row (');
    expect(f.text).toContain('1 row still held');
  });
});

describe('create-partner form', () => {
  it('starts with every money field UNCHOSEN (no silent default)', () => {
    const form = emptyPartnerForm('Nova Referrals');
    expect(form.name).toBe('Nova Referrals');
    expect(form.partnerType).toBe('');
    expect(form.gstRegistered).toBeNull();
    expect(form.tdsBasis).toBe('');
  });

  it('flags each unchosen money field + a blank name', () => {
    const errors = validatePartnerForm(emptyPartnerForm(' '));
    expect(errors.name).not.toBeNull();
    expect(errors.partnerType).not.toBeNull();
    expect(errors.gstRegistered).not.toBeNull();
    expect(errors.tdsBasis).not.toBeNull();
    expect(errors.gstin).toBeNull();
    expect(partnerFormValid(errors)).toBe(false);
  });

  it('gst_registered=false is a VALUE, not a gap', () => {
    const form = {
      ...emptyPartnerForm('Nova'),
      partnerType: 'TYPE_1' as const,
      gstRegistered: false,
      tdsBasis: 'INDIVIDUAL' as const,
    };
    expect(partnerFormValid(validatePartnerForm(form))).toBe(true);
    expect(partnerCreatePayload(form).gst_registered).toBe(false);
  });

  it('an over-long GSTIN is flagged, mirroring the server (never truncated)', () => {
    const form = { ...emptyPartnerForm('Nova'), gstin: '27ABCDE1234F1Z56' };
    expect(validatePartnerForm(form).gstin).toContain('15');
  });

  it('payload trims required fields and OMITS blank optionals', () => {
    const body = partnerCreatePayload({
      name: '  Nova Referrals ',
      partnerType: 'TYPE_2',
      gstRegistered: true,
      tdsBasis: 'ORGANISATION',
      partnerCode: '',
      stateCode: ' mh ',
      gstin: '',
      // RECALIBRATED (PARTNER-FIX-1, 2026-10-26): the form gained confirmNew;
      // unticked it adds nothing, so the expected body below is unchanged.
      confirmNew: false,
    });
    expect(body).toEqual({
      name: 'Nova Referrals',
      partner_type: 'TYPE_2',
      gst_registered: true,
      tds_basis: 'ORGANISATION',
      state_code: 'MH',
    });
    expect('partner_code' in body).toBe(false);
    expect('gstin' in body).toBe(false);
  });

  it('payload THROWS on an unchosen money field - nothing is defaulted', () => {
    expect(() => partnerCreatePayload(emptyPartnerForm('Nova')))
      .toThrow(/unchosen/);
  });

  it('the choice options ride the types.ts unions (both members each)', () => {
    expect(PARTNER_TYPE_OPTIONS.map((o) => o.value))
      .toEqual(['TYPE_1', 'TYPE_2']);
    expect(TDS_BASIS_OPTIONS.map((o) => o.value))
      .toEqual(['ORGANISATION', 'INDIVIDUAL']);
  });

  // PARTNER-FIX-1: hosted, 2026-10-26 - "Hoog Software Private Limited
  // (HOOG)" was created with the bracket in the name, and codes were typed
  // as "(HOOG)". The form now splits the spelling and refuses the bracket.
  it('a "Name (CODE)" spelling opens split into the name and the code', () => {
    const form = emptyPartnerForm('Hoog Software Private Limited (HOOG)');
    expect(form.name).toBe('Hoog Software Private Limited');
    expect(form.partnerCode).toBe('HOOG');
    expect(form.confirmNew).toBe(false);
    expect(splitNameCode('Hoog Software(HOOG) ')).toEqual(
      { name: 'Hoog Software', code: 'HOOG' });
  });

  it('a spelling with no trailing bracket is all name', () => {
    expect(splitNameCode('FINPICK')).toEqual({ name: 'FINPICK', code: '' });
    expect(splitNameCode('(HOOG) Software')).toEqual(
      { name: '(HOOG) Software', code: '' });
    expect(emptyPartnerForm('Shubham Investments').partnerCode).toBe('');
  });

  it('a code with brackets or spaces is flagged with the bare code', () => {
    expect(partnerCodeError('(HOOG)')).toContain('HOOG');
    expect(partnerCodeError('HO OG')).not.toBeNull();
    expect(partnerCodeError('HOOG')).toBeNull();
    expect(partnerCodeError('')).toBeNull();
    const form = { ...emptyPartnerForm('Nova'), partnerCode: '(NOVA)' };
    expect(partnerFormValid(validatePartnerForm(form))).toBe(false);
  });

  it('confirm_new is sent only when ticked, as a real true', () => {
    const base = {
      ...emptyPartnerForm('Nova'),
      partnerType: 'TYPE_1' as const,
      gstRegistered: true,
      tdsBasis: 'ORGANISATION' as const,
    };
    expect('confirm_new' in partnerCreatePayload(base)).toBe(false);
    expect(partnerCreatePayload({ ...base, confirmNew: true }).confirm_new)
      .toBe(true);
  });
});

describe('picker option shaping', () => {
  it('insurer options carry the canonical name', () => {
    expect(insurerOptions([{ id: 3, canonical_name: 'Acme General' }]))
      .toEqual([{ id: 3, name: 'Acme General' }]);
  });

  it('partner options show the name and carry the code when one exists', () => {
    const base = {
      partner_type: 'TYPE_1' as const,
      partner_type_label: 'Type 1 (current)',
      gst_registered: true,
      tds_basis: 'ORGANISATION' as const,
      tds_basis_label: 'Organisation',
      rm: '', renewal_hold_flag: false, alias_count: 0, current_slab: null,
      // AUD-P6-005: PartnerRow now declares the payability pair the
      // serializer has always sent. A partner option list does not care,
      // but the fixture must be a real PartnerRow to prove that.
      is_payable: true, non_payable_reason: null,
    };
    expect(partnerOptions([
      { id: 1, name: 'Nova Referrals', partner_code: 'NV-01', ...base },
      { id: 2, name: 'Bright Referrals', partner_code: null, ...base },
    ])).toEqual([
      { id: 1, name: 'Nova Referrals (NV-01)' },
      { id: 2, name: 'Bright Referrals' },
    ]);
  });
});
