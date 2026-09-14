// ADJ-1 Partner Adjustments - the PURE screen logic (the ledgerLogic.ts
// mold): the status vocabulary's tone + glyph, the entry reference, the
// client-side row VIEW (filters), the draft form's field validation and the
// "filters are set" list. Unit-tested beside (adjustmentsLogic.test.ts).
//
// Three rules this module keeps:
//  - Tones ride the app's ONE status vocabulary (--ok / --hold / --bad /
//    --chip / --faint). No new token, no colour as the only cue - a glyph
//    from lib/glyphs and the server's label always ride along.
//  - The LABELS are never redeclared here: the server sends kind_label,
//    status_label, current_step_label, next.step_label and the timeline's
//    step_label off the backend TextChoices (docs/PROPAGATION_MAP.md).
//  - NO MONEY IS COMPUTED HERE. GST / TDS / net are derived by the run site
//    at save; the dialog validates the SHAPE of the typed gross and nothing
//    else, and the screen formats what the server sends.
import { G } from '../../lib/glyphs';
import type { AdjustmentRow, AdjustmentStatus } from '../../api/types';

// ---- status vocabulary -----------------------------------------------------

export interface AdjStatusMeta {
  fg: string;
  bg: string;
  row: string;    // full-row tint (an entry awaiting a signature stands out)
  mark: string;   // left-edge mark colour
  glyph: string;  // redundant shape cue
}

/** Draft neutral (nothing has happened yet); In chain is outstanding on a
 *  signature (hold); Released is closed (ok); Rejected is stopped (bad);
 *  Archived is muted - out of every view but All. */
export function adjStatusMeta(s: AdjustmentStatus): AdjStatusMeta {
  switch (s) {
    case 'DRAFT':
      return {
        fg: 'var(--sub)', bg: 'var(--chip-strong)', row: 'transparent',
        mark: 'transparent', glyph: G.ellipsis,
      };
    case 'IN_CHAIN':
      return {
        fg: 'var(--hold)', bg: 'var(--hold-bg)', row: 'var(--hold-row)',
        mark: 'var(--hold)', glyph: G.arrow,
      };
    case 'RELEASED':
      return {
        fg: 'var(--ok)', bg: 'var(--ok-bg)', row: 'transparent',
        mark: 'transparent', glyph: G.check,
      };
    case 'REJECTED':
      return {
        fg: 'var(--bad)', bg: 'var(--bad-bg)', row: 'transparent',
        mark: 'transparent', glyph: G.times,
      };
    case 'ARCHIVED':
      return {
        fg: 'var(--faint)', bg: 'var(--chip)', row: 'transparent',
        mark: 'transparent', glyph: G.dash,
      };
  }
}

/** The reference a human reads out: ADJ-<cycle>-<id padded to four>. The
 *  id is the server's; the shape is display only. */
export function entryRef(row: Pick<AdjustmentRow, 'id' | 'cycle_month'>): string {
  const ym = row.cycle_month.slice(0, 7);
  const n = String(row.id);
  return 'ADJ-' + ym + '-' + (n.length >= 4 ? n : '0000'.slice(n.length) + n);
}

// ---- the row VIEW ----------------------------------------------------------

export type StatusFilter = 'all' | AdjustmentStatus;

export interface RowFilters {
  status: StatusFilter;
  partnerId: number | null;
  q: string;
  mine: boolean;
}

export const EMPTY_FILTERS: RowFilters = {
  status: 'all', partnerId: null, q: '', mine: false,
};

export function filtersActive(f: RowFilters): boolean {
  return f.status !== 'all' || f.partnerId !== null || f.q.trim() !== '' || f.mine;
}

/** The filters listed back in the filtered-empty state, in the mockup's
 *  wording: "Status: Rejected", "Partner: <name>", "Search: <q>", "Mine: on". */
export function filterSummary(
  f: RowFilters, statusLabel: (s: AdjustmentStatus) => string,
  partnerName: (id: number) => string,
): string[] {
  const out: string[] = [];
  if (f.status !== 'all') out.push('Status: ' + statusLabel(f.status));
  if (f.partnerId !== null) out.push('Partner: ' + partnerName(f.partnerId));
  if (f.q.trim()) out.push('Search: ' + G.quoteL + f.q.trim() + G.quoteR);
  if (f.mine) out.push('Mine: on');
  return out;
}

/** Client-side row view over the cycle's rows. ARCHIVED rides only under
 *  All (or its own segment); the search matches partner, reason and the
 *  typed policy number, case-insensitively. */
export function visibleRows(
  rows: AdjustmentRow[], f: RowFilters, myUserId: number | null,
): AdjustmentRow[] {
  const q = f.q.trim().toLowerCase();
  return rows.filter((r) => {
    if (f.status !== 'all' && r.status !== f.status) return false;
    if (f.partnerId !== null && r.partner.id !== f.partnerId) return false;
    if (f.mine && (myUserId === null || r.raised_by?.id !== myUserId)) return false;
    if (q) {
      const hay = (r.partner.name + ' ' + r.reason + ' ' + r.linked_policy_no)
        .toLowerCase();
      if (!hay.includes(q)) return false;
    }
    return true;
  });
}

// ---- the draft form --------------------------------------------------------

export const REASON_MIN = 10;
export const REASON_MAX = 500;
export const EVIDENCE_MAX = 200;
export const POLICY_NO_MAX = 100;
export const NOTE_MAX = 500;
export const REJECT_NOTE_MIN = 10;
/** The server's per-entry ceiling (adjustments.PER_ENTRY_LIMIT). */
export const PER_ENTRY_LIMIT = '1000000.00';

export interface DraftForm {
  partner_id: string;       // '' until chosen
  kind: string;             // '' until chosen
  gross_amount: string;     // as typed
  linked_policy_no: string;
  reason: string;
  evidence_ref: string;
}

export const EMPTY_DRAFT: DraftForm = {
  partner_id: '', kind: '', gross_amount: '', linked_policy_no: '',
  reason: '', evidence_ref: '',
};

export type DraftErrors = Partial<Record<keyof DraftForm, string>>;

/** Strip Indian grouping and spaces from a typed amount; the server's
 *  Decimal parser rejects commas. Pure string work - no arithmetic. */
export function normalizeGross(raw: string): string {
  return raw.replace(/[,\s]/g, '');
}

/** Two decimals at most, positive, under the ceiling - checked on the
 *  STRING, never by floating point. Mirrors adjustments._gross; the server
 *  re-enforces. */
export function grossProblem(raw: string): string | null {
  const v = normalizeGross(raw);
  if (v === '') return 'Enter an amount greater than zero, to two decimals.';
  if (!/^\d+(\.\d{1,2})?$/.test(v)) {
    return 'Enter an amount greater than zero, to two decimals.';
  }
  if (/^0+(\.0{1,2})?$/.test(v)) {
    return 'Enter an amount greater than zero, to two decimals.';
  }
  const [ip, fp = ''] = v.split('.');
  const [lp, lf = ''] = PER_ENTRY_LIMIT.split('.');
  const over = ip.replace(/^0+/, '').length > lp.length
    || (ip.replace(/^0+/, '').length === lp.length
      && (ip.replace(/^0+/, '') > lp
        || (ip.replace(/^0+/, '') === lp && fp.padEnd(2, '0') > lf)));
  if (over) return 'Above the per-entry limit; split it or ask Finance.';
  return null;
}

export function validateDraft(form: DraftForm, payable: boolean | null,
  nonPayableReason: string | null): DraftErrors {
  const e: DraftErrors = {};
  if (!form.partner_id) {
    e.partner_id = 'Choose a partner. The partner must already exist in the master.';
  } else if (payable === false) {
    e.partner_id = 'Partner is marked non-payable: ' + G.quoteL
      + (nonPayableReason || 'no reason recorded') + G.quoteR
      + ' (partner master). Choose another partner.';
  }
  if (!form.kind) e.kind = 'Choose a kind.';
  const g = grossProblem(form.gross_amount);
  if (g) e.gross_amount = g;
  const reason = form.reason.trim();
  if (reason.length < REASON_MIN) {
    e.reason = 'Say why in at least ' + REASON_MIN + ' characters.';
  } else if (reason.length > REASON_MAX) {
    e.reason = 'Keep the reason under ' + REASON_MAX + ' characters.';
  }
  if (form.evidence_ref.trim().length > EVIDENCE_MAX) {
    e.evidence_ref = 'Keep the reference under ' + EVIDENCE_MAX + ' characters.';
  }
  if (form.linked_policy_no.trim().length > POLICY_NO_MAX) {
    e.linked_policy_no = 'Keep the policy number under ' + POLICY_NO_MAX
      + ' characters.';
  }
  return e;
}

export function hasErrors(e: DraftErrors): boolean {
  return Object.keys(e).length > 0;
}

/** The mockup's footer sentence under a form with errors. */
export function unansweredLine(e: DraftErrors): string {
  const n = Object.keys(e).length;
  if (n === 0) return '';
  return (n === 1 ? 'One field is' : n + ' fields are')
    + ' unanswered. Save wakes when ' + (n === 1 ? 'it is.' : 'they are.');
}

/** A draft compared with what the server holds: which fields changed. */
export function changedFields(form: DraftForm, row: AdjustmentRow): Partial<DraftForm> {
  const out: Partial<DraftForm> = {};
  if (String(row.partner.id) !== form.partner_id) out.partner_id = form.partner_id;
  if (row.kind !== form.kind) out.kind = form.kind;
  if (normalizeGross(row.gross_amount ?? '') !== normalizeGross(form.gross_amount)) {
    out.gross_amount = normalizeGross(form.gross_amount);
  }
  if ((row.linked_policy_no || '') !== form.linked_policy_no.trim()) {
    out.linked_policy_no = form.linked_policy_no.trim();
  }
  if (row.reason !== form.reason.trim()) out.reason = form.reason.trim();
  if ((row.evidence_ref || '') !== form.evidence_ref.trim()) {
    out.evidence_ref = form.evidence_ref.trim();
  }
  return out;
}

export function formFromRow(row: AdjustmentRow): DraftForm {
  return {
    partner_id: String(row.partner.id),
    kind: row.kind,
    gross_amount: row.gross_amount ?? '',
    linked_policy_no: row.linked_policy_no || '',
    reason: row.reason,
    evidence_ref: row.evidence_ref || '',
  };
}

/** The reject note: required, ten characters; the button wakes at ten. */
export function rejectNoteProblem(note: string): string | null {
  const n = note.trim().length;
  if (n >= REJECT_NOTE_MIN) {
    return n > NOTE_MAX ? 'Keep the note under ' + NOTE_MAX + ' characters.' : null;
  }
  const left = REJECT_NOTE_MIN - n;
  return (left === 1 ? 'One more character' : left + ' more characters')
    + ' ' + G.dash + ' a rejection is read by the person who raised it.';
}

/** The next-signer cell: the step and who may sign it, from the server. */
export function nextSignerLabel(row: AdjustmentRow): { head: string; sub: string } {
  if (row.status === 'IN_CHAIN' && row.next) {
    return { head: row.next.step_label, sub: row.next.role_labels.join(' / ') };
  }
  if (row.status === 'DRAFT') return { head: G.dash, sub: 'not submitted' };
  if (row.status === 'RELEASED') return { head: G.dash, sub: 'released' };
  if (row.status === 'REJECTED') return { head: G.dash, sub: 'rejected' };
  return { head: G.dash, sub: 'archived' };
}

export interface KindOption { value: string; label: string }

/** A percentage EXACTLY as the server sent it ('18.125' -> '18.125%'),
 *  never parsed, never rounded (formatPercent rounds to one decimal, which
 *  would misstate a 18.125 config). Null / '' is a dash. */
export function pctLabel(v: string | null | undefined): string {
  if (v === null || v === undefined || v === '') return G.dash;
  return v + '%';
}
