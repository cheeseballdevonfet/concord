// Pure logic for the two OPERABILITY-1 sections on the Calculation Config
// screen (reconciliation thresholds, document details): what a card shows
// for the value in force, its provenance line, the chip each timeline row
// carries, and the client-side validation the append form runs BEFORE the
// server re-enforces. No money is computed here; every figure is the
// server's, rendered with its provenance.
import type {
  ConfigVersionRow, DocumentConfigGroup, DocumentConfigPayload,
  ReconConfigGroup, ReconConfigPayload, StateCodeOption,
} from '../../api/types';
import { monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';

/** The input a card's append form takes; drives the control + validation. */
export type ValueKind = 'rupees' | 'days' | 'text' | 'state';

/** Card-level copy per key (the server's key_label is the long statutory
 *  sentence; the card title is the short name, like SHORT_KEY on the money
 *  rules). Falls back to the server label for an unknown key. */
export const THRESHOLD_CARDS: Record<string, { label: string; hint: string; kind: ValueKind }> = {
  PREMIUM_TOLERANCE: {
    label: 'Premium-match tolerance', hint: 'rupees, absolute difference',
    kind: 'rupees',
  },
  HOLD_SLA_DAYS: {
    label: 'Hold-aging SLA', hint: 'days before a payout hold is escalated',
    kind: 'days',
  },
};
export const DOCUMENT_CARDS: Record<string, { label: string; hint: string; kind: ValueKind }> = {
  ENTITY_NAME: {
    label: 'Raising entity', hint: 'legal name printed on every document',
    kind: 'text',
  },
  HOME_STATE_CODE: {
    label: 'Home GST state', hint: 'place of supply on the document',
    kind: 'state',
  },
  HSN_SAC_CODE: { label: 'SAC code', hint: 'services accounting code', kind: 'text' },
  PAYMENT_TERMS: {
    label: 'Payment terms', hint: 'free text, printed under the total',
    kind: 'text',
  },
  // PARTNER-DOC-FMT-1: the paying entity's own details on the advice.
  ENTITY_ADDRESS: {
    label: 'Registered address', hint: 'our address, printed on every advice',
    kind: 'text',
  },
  ENTITY_GSTIN: { label: 'Our GSTIN', hint: 'printed on every advice', kind: 'text' },
  ENTITY_PAN: { label: 'Our PAN', hint: 'printed on every advice', kind: 'text' },
};

/** The spec's card order (entity first). The server lists DocumentConfigKey
 *  in declaration order; the screen presents by importance. */
export const DOCUMENT_ORDER = ['ENTITY_NAME', 'ENTITY_ADDRESS', 'ENTITY_GSTIN', 'ENTITY_PAN',
  'HOME_STATE_CODE', 'HSN_SAC_CODE', 'PAYMENT_TERMS'];

/** Groups in presentation order; an unknown key keeps the server's place
 *  after the known ones (never dropped). */
export function orderDocumentGroups<T extends { key: string }>(groups: T[]): T[] {
  const rank = (k: string) => {
    const i = DOCUMENT_ORDER.indexOf(k);
    return i < 0 ? DOCUMENT_ORDER.length : i;
  };
  return [...groups].sort((a, b) => rank(a.key) - rank(b.key));
}

/** The input kind: the known keys' declared kind, else read off the server's
 *  own unit string ('days' / 'rupees ...'); anything else is plain text -
 *  never a guessed rupee glyph on a key this screen has not met. */
export function thresholdKind(g: ReconConfigGroup): ValueKind {
  const known = THRESHOLD_CARDS[g.key]?.kind;
  if (known) return known;
  if (g.unit === 'days') return 'days';
  if (g.unit.startsWith('rupees')) return 'rupees';
  return 'text';
}

/** What a threshold card prints as its in-force value: the typed rendering
 *  for a known kind; an unknown key prints the value with its server unit. */
export function thresholdDisplay(
  g: ReconConfigGroup, resolved: ReconConfigPayload['resolved'],
): string {
  const kind = thresholdKind(g);
  const value = thresholdResolvedValue(g, resolved);
  if (kind === 'text') return (value + ' ' + g.unit).trim();
  return thresholdValueText(kind, value);
}

/** A threshold value as the card prints it: the rupee glyph + the exact
 *  decimal the server stored (a 4-dp tolerance is NOT rounded to paise -
 *  formatMoney would misstate it), or "N day(s)". */
export function thresholdValueText(kind: ValueKind, value: string): string {
  if (kind === 'days') return value + (value === '1' ? ' day' : ' days');
  return G.rupee + value;
}

/** The timeline chip: the row in force, a later-than-cycle row (scheduled),
 *  or an overtaken / archived row (superseded - the money rules' word). */
export type VersionChip = 'current' | 'scheduled' | 'superseded';
export function versionChip(v: ConfigVersionRow, cycle: string): VersionChip {
  if (v.is_current) return 'current';
  if (!v.is_archived && v.effective_month.slice(0, 7) > cycle) return 'scheduled';
  return 'superseded';
}

/** The provenance line quotes the note only up to this length - real notes
 *  are audit sentences; the timeline row below carries the full text. */
export const PROVENANCE_NOTE_MAX = 90;

function fromLine(current: ConfigVersionRow): string {
  const note = current.note.length > PROVENANCE_NOTE_MAX
    ? current.note.slice(0, PROVENANCE_NOTE_MAX).trimEnd() + G.ellipsis
    : current.note;
  return 'Configured from ' + monthLabel(current.effective_month)
    + (note ? ', ' + note : '');
}

/** The value reconciliation ACTUALLY applies for the cycle: the server's
 *  resolved figure for the two known keys (it already folds in the default),
 *  else the current row or the stated default. */
export function thresholdResolvedValue(
  g: ReconConfigGroup, resolved: ReconConfigPayload['resolved'],
): string {
  if (g.key === 'PREMIUM_TOLERANCE') return resolved.premium_tolerance.value;
  if (g.key === 'HOLD_SLA_DAYS') return resolved.hold_sla_days.value;
  return g.versions.find((v) => v.is_current)?.value ?? g.default;
}

/** Provenance line under a threshold value. A default is named a default. */
export function thresholdProvenance(g: ReconConfigGroup): string {
  const current = g.versions.find((v) => v.is_current);
  if (g.in_force !== 'configured' || !current) {
    return 'Default ' + G.dash + ' not configured';
  }
  return fromLine(current);
}

/** Provenance line under a document value. Unset says so. */
export function documentProvenance(g: DocumentConfigGroup): string {
  const current = g.versions.find((v) => v.is_current);
  if (!g.on_record || !current) return 'Not on record';
  return fromLine(current);
}

/** "Maharashtra (27)" from a code, via the server's own state list; an
 *  unknown code is shown AS the code (never a guessed name). */
export function stateLabel(code: string | null, states: StateCodeOption[]): string {
  if (code === null || code === '') return '';
  const hit = states.find((s) => s.value === code);
  if (!hit) return code;
  return hit.label.includes('(') ? hit.label : `${hit.label} (${hit.value})`;
}

/** What a document card shows as its in-force value + whether that is the
 *  hold treatment (unset). The entity card carries the server's literal
 *  marker (what the documents print); the others say "Not on record". A key
 *  this screen has not met falls back to the GROUP's own truth (its current
 *  row + on_record), never to a blanket hold. */
export function documentValue(
  key: string, resolved: DocumentConfigPayload['resolved'], group?: DocumentConfigGroup,
): { text: string; hold: boolean } {
  const states = resolved.state_codes;
  switch (key) {
    case 'ENTITY_NAME':
      return resolved.entity_name.on_record
        ? { text: resolved.entity_name.value ?? '', hold: false }
        : { text: resolved.entity_name.value || 'ENTITY NAME NOT ON RECORD', hold: true };
    case 'HOME_STATE_CODE':
      return resolved.home_state_code.on_record
        ? { text: stateLabel(resolved.home_state_code.value, states), hold: false }
        : { text: 'Not on record', hold: true };
    case 'HSN_SAC_CODE':
      return resolved.hsn_sac_code.on_record
        ? { text: resolved.hsn_sac_code.value ?? '', hold: false }
        : { text: 'Not on record', hold: true };
    case 'PAYMENT_TERMS':
      return resolved.payment_terms.on_record
        ? { text: resolved.payment_terms.value ?? '', hold: false }
        : { text: 'Not on record', hold: true };
    default: {
      const current = group?.versions.find((v) => v.is_current);
      return group?.on_record && current
        ? { text: current.value, hold: false }
        : { text: 'Not on record', hold: true };
    }
  }
}

/** A timeline row's value as the card prints it (state codes by name). */
export function versionValueText(
  kind: ValueKind, value: string, states: StateCodeOption[] = [],
): string {
  if (kind === 'state') return stateLabel(value, states);
  if (kind === 'rupees' || kind === 'days') return thresholdValueText(kind, value);
  return value;
}

// ---- client-side validation (instant; the server re-enforces every rule and
// its LOUD 400 renders verbatim under the form) ------------------------------
// The three constants below MIRROR the server's entry rules for instant
// feedback only - document_config.VALUE_MAX (200) + FORMULA_LEADERS, and
// recon_config._parse_value's 4-dp cap. The server is the enforcement point;
// change one side, change the other (registered on PROPAGATION_MAP under
// CONFIG-STORE KEYS).

const RUPEES_RE = /^\d+(\.\d+)?$/;
const DAYS_RE = /^\d+$/;
const FORMULA_LEADERS = ['=', '+', '-', '@'];   // = document_config.FORMULA_LEADERS
export const TEXT_MAX = 200;                     // = document_config.VALUE_MAX
export const RUPEES_SCALE_MAX = 4;               // = recon_config QUANTUM's places

export function validateValue(kind: ValueKind, raw: string): string | null {
  const value = raw.trim();
  switch (kind) {
    case 'rupees':
      if (!RUPEES_RE.test(value)) return 'Enter a number of 0 or more.';
      if ((value.split('.')[1] ?? '').length > RUPEES_SCALE_MAX) return 'Use at most 4 decimal places.';
      return null;
    case 'days':
      if (!DAYS_RE.test(value)) return 'Enter a whole number of days, 0 or more.';
      return null;
    case 'state':
      return value ? null : 'Choose a state.';
    case 'text':
      if (!value) return "Enter a value - leave unset to print 'not on record'.";
      if (FORMULA_LEADERS.includes(value[0])) return 'Must not start with =, +, - or @.';
      if (value.length > TEXT_MAX) return `At most ${TEXT_MAX} characters.`;
      return null;
  }
}

export function validateMonth(raw: string): string | null {
  return /^\d{4}-(0[1-9]|1[0-2])$/.test(raw) ? null : 'Pick the month it takes effect from.';
}
