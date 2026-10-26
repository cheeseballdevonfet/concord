import type { PartnerMergePlan } from '../../api/types';
import { G } from '../../lib/glyphs';
import { PARTNER_TYPE_OPTIONS, TDS_BASIS_OPTIONS } from '../closure/closureResolveLogic';

// PARTNER-FIX-1: the words the merge form shows for the SERVER's plan. The
// plan (what moves, which money fields differ, every blocker) is computed by
// partners.merge_plan; this only words it - it never decides a merge can go.

const FIELD_LABEL: Record<string, string> = {
  partner_type: 'Partner type',
  gst_registered: 'GST registration',
  tds_basis: 'TDS basis',
};

function valueLabel(field: string, value: unknown): string {
  if (field === 'gst_registered') return value ? 'registered' : 'not registered';
  const options: ReadonlyArray<{ value: string; label: string }> =
    field === 'partner_type' ? PARTNER_TYPE_OPTIONS
      : field === 'tds_basis' ? TDS_BASIS_OPTIONS : [];
  const hit = options.find((o) => o.value === value);
  return hit ? hit.label : String(value);
}

function plural(n: number, one: string, many: string): string {
  return n + ' ' + (n === 1 ? one : many);
}

/** "3 staged rows, 1 policy and 2 aliases move to X." */
export function mergeMovesLine(plan: PartnerMergePlan): string {
  const m = plan.moves;
  const parts = [
    plural(m.staged_rows, 'staged row', 'staged rows'),
    plural(m.policies, 'policy', 'policies'),
    plural(m.aliases, 'alias', 'aliases'),
  ];
  return parts.slice(0, -1).join(', ') + ' and ' + parts[parts.length - 1]
    + ' move to ' + (plan.kept?.name ?? 'the partner kept') + '. '
    + G.quoteL + plan.merged.name + G.quoteR
    + ' becomes one of its spellings, and this partner is deleted.';
}

/** One line per money field that differs: the rows are then paid as the
 *  partner KEPT, so each difference is said before the press. */
export function mergeDifferenceLines(plan: PartnerMergePlan): string[] {
  return Object.entries(plan.differences).map(([field, d]) =>
    (FIELD_LABEL[field] ?? field) + ': ' + valueLabel(field, d.merged)
    + ' here, ' + valueLabel(field, d.kept) + ' on the partner kept '
    + G.dash + ' its rows are paid as the partner kept.');
}

/** "Name (CODE)" for the pick list; the name alone without a code. */
export function partnerOptionLabel(p: { name: string; partner_code: string | null }): string {
  return p.partner_code ? p.name + ' (' + p.partner_code + ')' : p.name;
}
