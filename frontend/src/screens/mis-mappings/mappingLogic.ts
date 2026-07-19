// DR-1b MIS Mapping editor - the PURE screen logic, extracted (like
// usersGating.ts) so the chip rule + save guard are unit-testable and derived
// ONCE for both the table's "Mapped columns" cell and the drawer's target
// rows. The canonical keys mirror recon.MIS_COLUMNS exactly (policy_no /
// insurer / premium / incoming_commission) - the server rejects any other key,
// so these literals must track backend/core/recon.py, never drift.
import { G } from '../../lib/glyphs';
import type { MisMapping } from '../../api/types';

export type CanonicalKey =
  | 'policy_no' | 'insurer' | 'premium' | 'incoming_commission';

export interface CanonicalTarget {
  key: CanonicalKey;
  label: string;   // drawer row label
  abbr: string;    // tiny table-chip label
  srName: string;  // screen-reader name
  tag: 'REQUIRED' | 'CONDITIONAL' | 'OPTIONAL';
  hint: string;
}

/** The exactly-four canonical targets, in render order (spec: no free-form
 *  "add another target" exists). */
export const CANONICAL_TARGETS: CanonicalTarget[] = [
  {
    key: 'policy_no', label: 'Policy number', abbr: 'Policy',
    srName: 'policy number', tag: 'REQUIRED',
    hint: 'The header that holds the policy number.',
  },
  {
    key: 'insurer', label: 'Insurer', abbr: 'Insurer',
    srName: 'insurer', tag: 'CONDITIONAL',
    hint: 'The header that holds the insurer name. Not needed if you pinned '
      + 'an insurer above - then that pinned insurer is used for every row.',
  },
  {
    key: 'premium', label: 'Premium', abbr: 'Premium',
    srName: 'premium', tag: 'OPTIONAL',
    hint: 'The header that holds the premium amount. If unmapped, there is '
      + 'no premium value to match at reconcile.',
  },
  {
    key: 'incoming_commission', label: 'Incoming commission', abbr: 'Comm',
    srName: 'incoming commission', tag: 'OPTIONAL',
    hint: 'The header that holds the commission the insurer paid us. If '
      + 'unmapped, there is no commission value to match at reconcile.',
  },
];

/** The 6.7 chip rule, three tones + mapped:
 *  mapped (calm) / pinned (calm) / unmapped (amber - never reads benign) /
 *  blocking (red - blocks Save). */
export type ChipKind = 'mapped' | 'pinned' | 'unmapped' | 'blocking';

export interface ChipState {
  kind: ChipKind;
  text: string;  // drawer row status line
  sr: string;    // visually-hidden chip text (target + state + header)
}

export function chipFor(
  key: CanonicalKey, rawValue: string, pinned: boolean,
): ChipState {
  const value = rawValue.trim();
  const name = CANONICAL_TARGETS.find((t) => t.key === key)?.srName ?? key;
  if (value) {
    return {
      kind: 'mapped',
      text: 'Mapped ' + G.arrow + ' ' + G.quoteL + value + G.quoteR,
      sr: name + ': mapped to ' + value,
    };
  }
  if (key === 'policy_no') {
    return {
      kind: 'blocking',
      text: 'Required ' + G.dash + ' map this or nothing stages at import.',
      sr: 'policy number: required, not mapped ' + G.dash
        + ' nothing stages at import',
    };
  }
  if (key === 'insurer') {
    if (pinned) {
      return {
        kind: 'pinned',
        text: 'Not needed ' + G.dash + ' pinned insurer used for every row.',
        sr: 'insurer: optional, pinned insurer used for every row',
      };
    }
    return {
      kind: 'blocking',
      text: 'Required ' + G.dash + ' map the insurer column OR pin an '
        + 'insurer above, or every row errors at import.',
      sr: 'insurer: required, not mapped and no insurer pinned ' + G.dash
        + ' every row errors at import',
    };
  }
  return {
    kind: 'unmapped',
    text: 'Unmapped ' + G.dash + ' no value to match at reconcile.',
    sr: name + ': optional, unmapped ' + G.dash
      + ' no value to match at reconcile',
  };
}

/** Chip tones ride the app's ONE status vocabulary (statusMeta precedent):
 *  ok-green, neutral chip, amber HOLD tone, red bad tone - never new colors. */
export const CHIP_TONES: Record<ChipKind, {
  fg: string; bg: string; glyph: string;
}> = {
  mapped: { fg: 'var(--ok)', bg: 'var(--ok-bg)', glyph: G.check },
  pinned: { fg: 'var(--sub)', bg: 'var(--chip)', glyph: G.dash },
  unmapped: { fg: 'var(--hold)', bg: 'var(--hold-bg)', glyph: G.doubleBar },
  blocking: { fg: 'var(--bad)', bg: 'var(--bad-bg)', glyph: G.triangle },
};

/** Active / Archived row-status chip (the app's status-chip vocabulary). */
export function mappingStatusMeta(isActive: boolean) {
  return isActive
    ? { label: 'Active', fg: 'var(--ok)', bg: 'var(--ok-bg)', glyph: G.check }
    : {
      label: 'Archived', fg: 'var(--sub)', bg: 'var(--chip)',
      glyph: G.bullet,
    };
}

// ---- the editor form ------------------------------------------------------

/** The drawer form value. headerRow is the UI's 1-BASED row as typed (the
 *  server stores 0-based; the conversion lives ONLY in formFromMapping /
 *  formToWrite so no other layer ever sees a mixed basis). */
export interface MappingForm {
  name: string;
  insurerId: number | null;  // null = Generic (no insurer / shared layout)
  sheet: string;
  headerRow: string;
  map: Record<CanonicalKey, string>;
}

export function blankForm(): MappingForm {
  return {
    name: '', insurerId: null, sheet: '', headerRow: '1',
    map: { policy_no: '', insurer: '', premium: '', incoming_commission: '' },
  };
}

export function formFromMapping(m: MisMapping): MappingForm {
  return {
    name: m.name,
    insurerId: m.insurer_id,
    sheet: m.sheet_name,
    headerRow: String(m.header_row_index + 1),
    map: {
      policy_no: m.column_map.policy_no ?? '',
      insurer: m.column_map.insurer ?? '',
      premium: m.column_map.premium ?? '',
      incoming_commission: m.column_map.incoming_commission ?? '',
    },
  };
}

export function headerRowValid(headerRow: string): boolean {
  return /^\d+$/.test(headerRow.trim()) && Number(headerRow.trim()) >= 1;
}

export function isPinned(form: MappingForm): boolean {
  return form.insurerId !== null;
}

/** The client-side save guard (a usable-mapping rule - the server enforces
 *  role / unique name / canonical keys, NOT policy-required; see the spec's
 *  Build note 3): name present, header row >= 1, policy_no mapped, and
 *  insurer either mapped or pinned. */
export function saveBlocked(form: MappingForm): boolean {
  return !form.name.trim()
    || !headerRowValid(form.headerRow)
    || !form.map.policy_no.trim()
    || (!isPinned(form) && !form.map.insurer.trim());
}

/** The write body for POST/PATCH. Only NON-BLANK map entries are sent (an
 *  absent canonical key = unmapped, per the model contract); is_active is
 *  NEVER included here - archiving is a standalone flag write. */
export function formToWrite(form: MappingForm) {
  const columnMap: Record<string, string> = {};
  for (const t of CANONICAL_TARGETS) {
    const v = form.map[t.key].trim();
    if (v) columnMap[t.key] = v;
  }
  return {
    name: form.name.trim(),
    insurer_id: form.insurerId,
    column_map: columnMap,
    sheet_name: form.sheet.trim(),
    header_row_index: Number(form.headerRow.trim()) - 1,
  };
}

export function isDirty(form: MappingForm, orig: MappingForm): boolean {
  return JSON.stringify(form) !== JSON.stringify(orig);
}
