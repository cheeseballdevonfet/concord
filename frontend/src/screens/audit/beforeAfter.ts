// Build the compact before -> after diff for one audit row. GENERIC by design:
// it never assumes a fixed key set (audit before/after is arbitrary recorded
// JSON). It emits one row per CHANGED key, flattening a nested object one level
// (the EDIT 'fields' money snapshot) so each changed sub-field reads on its own.
// Values are rendered VERBATIM - a recorded money string like "23802.04" is the
// value at that moment, NOT a live figure, so it is shown as-is (never
// reformatted through the money formatter). A null/absent side shows "(none)".

export interface DiffRow { key: string; before: string; after: string; }

// Friendly labels for the keys the approval audit records today. An unknown key
// falls through to itself (honest - never a guessed label).
const FIELD_LABELS: Record<string, string> = {
  status: 'Status',
  current_step: 'Step',
  rate_used: 'Referral rate',
  gross_referral: 'Gross referral',
  gst_amount: 'GST',
  final_referral: 'Final referral',
  tds_pct: 'TDS %',
  tds_amount: 'TDS amount',
  net_payable: 'Net payable',
  hold_reason: 'Hold reason',
  reason: 'Reason',   // DR-2: the mandatory override reason on approval_edit
};

function labelFor(key: string): string {
  return FIELD_LABELS[key] ?? key;
}

function isPlainObject(v: unknown): v is Record<string, unknown> {
  return typeof v === 'object' && v !== null && !Array.isArray(v);
}

function show(v: unknown): string {
  if (v === null || v === undefined) return '(none)';
  if (isPlainObject(v) || Array.isArray(v)) return JSON.stringify(v);
  return String(v);
}

export function buildDiff(
  before: Record<string, unknown> | null | undefined,
  after: Record<string, unknown> | null | undefined,
): DiffRow[] {
  const b = before ?? {};
  const a = after ?? {};
  const rows: DiffRow[] = [];
  const keys = Array.from(new Set([...Object.keys(b), ...Object.keys(a)]));
  for (const key of keys) {
    const bv = b[key];
    const av = a[key];
    if (isPlainObject(bv) || isPlainObject(av)) {
      rows.push(...buildDiff(
        isPlainObject(bv) ? bv : {},
        isPlainObject(av) ? av : {},
      ));
      continue;
    }
    if (show(bv) !== show(av)) {
      rows.push({ key: labelFor(key), before: show(bv), after: show(av) });
    }
  }
  return rows;
}
