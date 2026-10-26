// Closure resolve actions - the PURE screen logic, extracted (the
// mappingLogic / ledgerLogic mold) so action availability, the re-check
// gating, the outcome-flash wording and the create-partner validation /
// payload assembly are unit-testable and derived ONCE for the rollup, the
// modals and the flash.
//
// Rules this module keeps:
//  - The server classified WHICH master each held row waits on
//    (ingestion.unresolved_masters) and what this user MAY do (the three
//    capability flags, derived from the imported gates). This module WORDS
//    those server verdicts - it never rederives a role list or a
//    classification.
//  - Client-side validation is the instant-feedback layer ONLY; the server
//    re-enforces every rule and a server rejection is surfaced VERBATIM.
//    The three money fields have NO default and nothing is inferred from
//    the name - the backend's refusal-first posture, mirrored.
import { G } from '../../lib/glyphs';
import type {
  IngestionBatchDetail, InsurerOption, PartnerCreateBody, PartnerRow,
  PartnerType, RevalidateSummary, TdsBasis,
} from '../../api/types';

// ---- choice options --------------------------------------------------------
// Values ride the types.ts unions (compile-checked against the API mirror);
// labels mirror the backend TextChoices display labels - the same strings the
// server echoes back as partner_type_label / tds_basis_label on every row.

export const PARTNER_TYPE_OPTIONS:
  ReadonlyArray<{ value: PartnerType; label: string }> = [
    { value: 'TYPE_1', label: 'Type 1 (current)' },
    { value: 'TYPE_2', label: 'Type 2 (SaaS)' },
  ];

export const TDS_BASIS_OPTIONS:
  ReadonlyArray<{ value: TdsBasis; label: string }> = [
    { value: 'ORGANISATION', label: 'Organisation' },
    { value: 'INDIVIDUAL', label: 'Individual' },
  ];

// ---- picker option shaping -------------------------------------------------

/** Insurer master rows -> the map-to-existing picker's id + display pairs. */
export function insurerOptions(
  list: InsurerOption[],
): Array<{ id: number; name: string }> {
  return list.map((i) => ({ id: i.id, name: i.canonical_name }));
}

/** Partner directory rows -> picker pairs; the stable partner_code rides
 *  along in the display where one exists (the U-5 convention: show the
 *  name, carry the code). */
export function partnerOptions(
  list: PartnerRow[],
): Array<{ id: number; name: string }> {
  return list.map((p) => ({
    id: p.id,
    name: p.name + (p.partner_code ? ' (' + p.partner_code + ')' : ''),
  }));
}

// ---- action availability ---------------------------------------------------

/** Whether THIS user may resolve names in the given rollup partition. The
 *  flags come from the server (the imported single-source gates); the UI
 *  only picks which flag governs which list. */
export function canResolve(
  master: 'insurer' | 'partner',
  detail: Pick<IngestionBatchDetail, 'can_edit_insurers' | 'can_edit_partners'>,
): boolean {
  return master === 'insurer'
    ? detail.can_edit_insurers : detail.can_edit_partners;
}

// ---- the re-check act ------------------------------------------------------

export type RecheckState =
  | { kind: 'ready' }
  | { kind: 'blocked'; reason: string }
  | { kind: 'hidden' };

/**
 * Re-check is an EXPLICIT human act (never automatic) on a VALIDATED batch.
 * Hidden entirely when the role may not re-validate (the viewer's read-only
 * rollup); disabled-with-reason when the batch state refuses it - the
 * server's contract (revalidate_batch), worded, never rederived: forcing
 * the call anyway gets the server's own LOUD 400.
 */
export function recheckState(
  detail: Pick<IngestionBatchDetail, 'status' | 'can_revalidate'>
    & { counts?: Pick<IngestionBatchDetail['counts'], 'HELD' | 'VALID'> },
): RecheckState {
  if (!detail.can_revalidate) return { kind: 'hidden' };
  switch (detail.status) {
    case 'VALIDATED':
      return { kind: 'ready' };
    case 'CONSOLIDATED':
      // RECHECK-AFTER-1 (2026-10-26): a consolidated batch re-checks the
      // rows that never became policies, so its held rows can still come in
      // without a re-upload; with none left there is nothing to re-check.
      if ((detail.counts?.HELD ?? 0) + (detail.counts?.VALID ?? 0) > 0) {
        return { kind: 'ready' };
      }
      return {
        kind: 'blocked',
        reason: 'Consolidated ' + G.middot + ' no row is waiting',
      };
    case 'FAILED':
      return {
        kind: 'blocked',
        reason: 'This file failed to parse ' + G.middot + ' there are no '
          + 'staged rows to re-check',
      };
    default:   // UPLOADED - staging has not finished validating yet
      return {
        kind: 'blocked',
        reason: 'Still staging ' + G.middot + ' the batch has not been '
          + 'validated yet',
      };
  }
}

/** 'HELD->VALID': 3 -> 'HELD -> VALID x3', stably ordered for reading. */
export function wordTransitions(
  transitions: Record<string, number>,
): string {
  return Object.keys(transitions)
    .sort()
    .map((k) => k.replace('->', ' ' + G.arrow + ' ')
      + ' ' + G.times + transitions[k])
    .join(', ');
}

/**
 * The outcome-toned flash for a re-check. The tone follows the OUTCOME (the
 * 2026-07-30 flash-tone rule): rows changing is ok-toned; "nothing changed
 * while rows stay held" must NOT announce itself in success green.
 */
export function recheckFlash(
  summary: RevalidateSummary,
): { tone: 'ok' | 'warn'; text: string } {
  const held = summary.after_counts.HELD;
  const heldNote = held > 0
    ? held + ' row' + (held === 1 ? '' : 's') + ' still held.'
    : 'No rows are held now.';
  if (summary.changed > 0) {
    // A row can change WITHOUT a status transition (e.g. a held row's
    // resolution moved from the insurer to the partner) - the parenthetical
    // only appears when there are transitions to word.
    const worded = wordTransitions(summary.transitions);
    return {
      tone: 'ok',
      text: 'Re-check re-classified ' + summary.changed + ' row'
        + (summary.changed === 1 ? '' : 's')
        + (worded ? ' (' + worded + ')' : '') + ' ' + G.middot + ' '
        + heldNote,
    };
  }
  if (held > 0) {
    return {
      tone: 'warn',
      text: 'Nothing changed ' + G.dash + ' the masters still do not '
        + 'recognise these names. ' + heldNote,
    };
  }
  return {
    tone: 'ok',
    text: 'Nothing to change ' + G.dash + ' no staged rows are waiting on '
      + 'the masters.',
  };
}

// ---- create-partner form ---------------------------------------------------

/** The form's working state. The three money fields start UNCHOSEN on
 *  purpose ('' / null, no preselection) - the user must decide each one,
 *  mirroring the backend's no-default no-inference refusal. */
export interface PartnerCreateForm {
  name: string;
  partnerType: PartnerType | '';
  gstRegistered: boolean | null;
  tdsBasis: TdsBasis | '';
  partnerCode: string;
  stateCode: string;
  gstin: string;
  /** PARTNER-FIX-1: ticked when the person says the look-alike the server
   *  found is a DIFFERENT partner; sent as confirm_new. */
  confirmNew: boolean;
}

// PARTNER-FIX-1: "Name (CODE)" - the file's spelling of a partner with its
// portal code. The same shape the server's resolver reads (ingestion
// _NAME_CODE): the name, then one bracketed group at the end.
const NAME_CODE = /^(.*\S)\s*\(([^()]+)\)\s*$/;

/** Split "Hoog Software Private Limited (HOOG)" into its name and code;
 *  a spelling with no trailing bracket is all name. */
export function splitNameCode(spelling: string): { name: string; code: string } {
  const m = NAME_CODE.exec(spelling.trim());
  if (!m) return { name: spelling.trim(), code: '' };
  return { name: m[1].trim(), code: m[2].trim() };
}

/** The form opens with the file's spelling split: a "Name (CODE)" spelling
 *  prefills the name WITHOUT the bracket and the code alone, so the new
 *  partner carries the portal code and the rows match it on both. */
export function emptyPartnerForm(prefillName: string): PartnerCreateForm {
  const split = splitNameCode(prefillName);
  return {
    name: split.name,
    partnerType: '',
    gstRegistered: null,
    tdsBasis: '',
    partnerCode: split.code,
    stateCode: '',
    gstin: '',
    confirmNew: false,
  };
}

/** The server's code rule (partners._validate_partner_code): the code
 *  alone - no brackets, no spaces. null when it passes (blank passes). */
export function partnerCodeError(code: string): string | null {
  const c = code.trim();
  if (!c || !/[\s()[\]{}]/.test(c)) return null;
  const bare = c.replace(/[\s()[\]{}]/g, '');
  return 'Type the code alone, without brackets or spaces'
    + (bare ? ' ' + G.dash + ' ' + bare : '') + '.';
}

export interface PartnerFormErrors {
  name: string | null;
  partnerType: string | null;
  gstRegistered: string | null;
  tdsBasis: string | null;
  gstin: string | null;
  partnerCode: string | null;
}

/** Instant feedback mirroring the server's entry rules - never stricter,
 *  never looser where it matters. The server stays the judge (its 400 is
 *  rendered verbatim); this only saves a round-trip on the obvious. */
export function validatePartnerForm(
  form: PartnerCreateForm,
): PartnerFormErrors {
  return {
    name: form.name.trim() === ''
      ? 'A canonical partner name is required.' : null,
    partnerType: form.partnerType === ''
      ? 'Choose the partner type ' + G.dash + ' it selects the rate grid; '
        + 'no default is applied.'
      : null,
    gstRegistered: form.gstRegistered === null
      ? 'Choose whether the partner is GST-registered ' + G.dash + ' it '
        + 'steers the payout GST line; nothing is inferred from the name.'
      : null,
    tdsBasis: form.tdsBasis === ''
      ? 'Choose the TDS basis ' + G.dash + ' organisation and individual '
        + 'deduct at different rates.'
      : null,
    gstin: form.gstin.trim().length > 15
      ? 'A GSTIN is exactly 15 characters ' + G.dash + ' this one is '
        + 'longer. It will not be truncated.'
      : null,
    partnerCode: partnerCodeError(form.partnerCode),
  };
}

export function partnerFormValid(errors: PartnerFormErrors): boolean {
  return Object.values(errors).every((e) => e === null);
}

/** The POST body: required fields verbatim, optional fields trimmed and
 *  OMITTED when blank (absent stays absent - the server treats blank and
 *  missing alike, but an omitted key can never half-set a value). An
 *  unchosen money field is a LOUD throw, never a coerced default - call
 *  only after validatePartnerForm passes. */
export function partnerCreatePayload(
  form: PartnerCreateForm,
): PartnerCreateBody {
  if (form.partnerType === '' || form.gstRegistered === null
    || form.tdsBasis === '') {
    throw new Error('partnerCreatePayload called with an unchosen money '
      + 'field - validate first; nothing is defaulted.');
  }
  const body: PartnerCreateBody = {
    name: form.name.trim(),
    partner_type: form.partnerType,
    gst_registered: form.gstRegistered,
    tds_basis: form.tdsBasis,
  };
  const code = form.partnerCode.trim();
  const state = form.stateCode.trim().toUpperCase();
  const gstin = form.gstin.trim();
  if (code) body.partner_code = code;
  if (state) body.state_code = state;
  if (gstin) body.gstin = gstin;
  if (form.confirmNew) body.confirm_new = true;
  return body;
}
