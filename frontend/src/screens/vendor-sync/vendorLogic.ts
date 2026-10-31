// DR-3b Vendor Sync Review - the PURE screen logic, extracted (the
// mappingLogic.ts mold) so the status vocabulary, the derived row notes, the
// commit apply/skip prediction and the current-vs-vendor diff rows are
// unit-testable and derived ONCE for the table, the drawer and the commit
// modal. Status tones ride the app's ONE status vocabulary (statusMeta
// precedent) - never new colors; every status carries label + glyph, never
// color alone (WCAG).
import { G } from '../../lib/glyphs';
import type {
  VendorCommitSummary, VendorRow, VendorRowStatus, VendorSyncBatchStatus,
} from '../../api/types';

// ---- status vocabularies ---------------------------------------------------

export interface VendorStatusMeta {
  label: string;
  fg: string;
  bg: string;
  row: string;    // full-row tint (conflict / error rows stand out)
  mark: string;   // left-edge mark color
  glyph: string;  // redundant shape cue
}

/** Row-status meta (mirrors payoutStatusMeta): NEW neutral, MATCHED calm-hold
 *  (something WILL change on commit - amber says "look before you commit"),
 *  CONFLICT + ERROR loud, COMMITTED ok. */
export function vendorRowStatusMeta(status: VendorRowStatus): VendorStatusMeta {
  switch (status) {
    case 'NEW':
      return {
        label: 'New', fg: 'var(--ink)', bg: 'var(--chip-strong)',
        row: 'transparent', mark: 'transparent', glyph: G.plus,
      };
    case 'MATCHED':
      return {
        label: 'Matched', fg: 'var(--hold)', bg: 'var(--hold-bg)',
        row: 'transparent', mark: 'transparent', glyph: G.bullet,
      };
    case 'CONFLICT':
      return {
        label: 'Conflict', fg: 'var(--bad)', bg: 'var(--bad-bg)',
        row: 'var(--bad-row)', mark: 'var(--bad)', glyph: G.triangle,
      };
    case 'ERROR':
      return {
        label: 'Error', fg: 'var(--bad)', bg: 'var(--bad-bg)',
        row: 'var(--bad-row)', mark: 'var(--bad)', glyph: G.times,
      };
    case 'COMMITTED':
      return {
        label: 'Committed', fg: 'var(--ok)', bg: 'var(--ok-bg)',
        row: 'var(--ok-row)', mark: 'var(--ok)', glyph: G.check,
      };
  }
}

/** Batch-status chip meta (the strip cards): Staged amber (awaiting review),
 *  Committed ok, Failed loud. */
export function vendorBatchStatusMeta(status: VendorSyncBatchStatus): {
  label: string; fg: string; bg: string; glyph: string;
} {
  switch (status) {
    case 'STAGED':
      return {
        label: 'Staged', fg: 'var(--hold)', bg: 'var(--hold-bg)',
        glyph: G.doubleBar,
      };
    case 'COMMITTED':
      return {
        label: 'Committed', fg: 'var(--ok)', bg: 'var(--ok-bg)',
        glyph: G.check,
      };
    case 'FAILED':
      return {
        label: 'Failed', fg: 'var(--bad)', bg: 'var(--bad-bg)',
        glyph: G.triangle,
      };
  }
}

// ---- field rendering -------------------------------------------------------

/** gst_registered is TRI-STATE: true / false / null (not supplied). null is a
 *  dash - NEVER rendered as "No" (a fabricated value would misread as vendor
 *  data). */
export function gstLabel(v: boolean | null): string {
  if (v === null) return G.dash;
  return v ? 'Yes' : 'No';
}

/** '' -> an em dash (absent), else the value verbatim. */
export function orDash(v: string | null): string {
  return v === null || v === '' ? G.dash : v;
}

// ---- derived row notes -----------------------------------------------------

/** The table's Reason cell. An authored server reason renders VERBATIM; a
 *  clean row derives a short factual note from status + proposals so "what
 *  will change / what changed" is readable without the drawer. */
/** The state a fill writes, as a display label: the vendor's state NAME, or
 *  (s63) 'from GSTIN' when the code was decoded from the GSTIN's statutory
 *  prefix because no name arrived. */
function stateFillLabel(row: VendorRow): string {
  return row.state || 'from GSTIN';
}

export function rowNote(row: VendorRow): string {
  if (row.reason) return row.reason;
  if (row.commit_blocked_reason) return row.commit_blocked_reason;
  const proposals = row.diff.proposals ?? {};
  if (row.status === 'NEW') {
    // s63: unresolvable sources are noted on NEW rows too - an unusable
    // GSTIN (gstin_note) or state source (state_note) leaves that field
    // unset at create, and the note says so.
    const parts = ['Creates a new partner on commit.'];
    if (row.diff.gstin_note) parts.push(row.diff.gstin_note + '.');
    if (row.diff.pan_note) parts.push(row.diff.pan_note + '.');
    if (row.diff.address_note) parts.push(row.diff.address_note + '.');
    if (row.diff.state_note) parts.push(row.diff.state_note + '.');
    return parts.join(' ');
  }
  if (row.status === 'MATCHED') {
    const parts: string[] = [];
    if (proposals.code_fill) {
      parts.push('Will fill empty code: ' + proposals.code_fill + '.');
    }
    if (proposals.alias_add) {
      parts.push('Will add alias: ' + proposals.alias_add + '.');
    }
    if (proposals.gstin_fill) {
      parts.push('Will fill GSTIN: ' + proposals.gstin_fill + '.');
    }
    if (proposals.pan_fill) parts.push('Will fill PAN.');
    if (proposals.address_fill) parts.push('Will fill address.');
    if (proposals.state_fill) {
      parts.push('Will fill state: ' + stateFillLabel(row)
        + ' (' + proposals.state_fill + ').');
    }
    if (row.diff.gstin_note) parts.push(row.diff.gstin_note + '.');
    if (row.diff.pan_note) parts.push(row.diff.pan_note + '.');
    if (row.diff.address_note) parts.push(row.diff.address_note + '.');
    if (row.diff.state_note) parts.push(row.diff.state_note + '.');
    return parts.length ? parts.join(' ') : 'Nothing to change.';
  }
  if (row.status === 'COMMITTED') {
    const parts: string[] = [];
    if (proposals.code_fill) parts.push('Code filled: ' + proposals.code_fill + '.');
    if (proposals.alias_add) parts.push('Alias added.');
    if (proposals.gstin_fill) {
      parts.push('GSTIN filled: ' + proposals.gstin_fill + '.');
    }
    if (proposals.pan_fill) parts.push('PAN filled.');
    if (proposals.address_fill) parts.push('Address filled.');
    if (proposals.state_fill) {
      parts.push('State filled: ' + stateFillLabel(row)
        + ' (' + proposals.state_fill + ').');
    }
    if (parts.length) return parts.join(' ');
    // match_basis stays '' on a row staged NEW - after commit that means the
    // partner was CREATED; a clean matched row was accepted unchanged.
    return row.match_basis === '' ? 'Partner created.' : 'Committed unchanged.';
  }
  return '';
}

// ---- commit prediction (the modal's apply / skip lists) --------------------
// DERIVED client-side from the rows already loaded (spec Build note 2). The
// POST returns the authoritative summary - the flash renders from THAT.

export interface ApplyItem {
  kind: 'create' | 'code_fill' | 'alias_add' | 'state_fill' | 'gstin_fill'
    | 'pan_fill' | 'address_fill';
  text: string;
}
export interface SkipItem {
  sourceIndex: number;
  status: VendorRowStatus;
  reason: string;
}
export interface CommitPlan {
  apply: ApplyItem[];
  skip: SkipItem[];
  creates: number;
  codeFills: number;
  aliasAdds: number;
  stateFills: number;
  gstinFills: number;
  panFills: number;
  addressFills: number;
}

export function commitPlan(rows: VendorRow[]): CommitPlan {
  const apply: ApplyItem[] = [];
  const skip: SkipItem[] = [];
  for (const row of rows) {
    if (row.status === 'CONFLICT' || row.status === 'ERROR') {
      skip.push({
        sourceIndex: row.source_index, status: row.status, reason: row.reason,
      });
      continue;
    }
    if (row.status === 'NEW') {
      if (row.commit_blocked_reason) {
        skip.push({
          sourceIndex: row.source_index, status: row.status,
          reason: row.commit_blocked_reason,
        });
      } else {
        apply.push({ kind: 'create', text: 'Create: ' + row.name });
      }
      continue;
    }
    if (row.status === 'MATCHED') {
      const proposals = row.diff.proposals ?? {};
      if (proposals.code_fill) {
        apply.push({
          kind: 'code_fill',
          text: 'Fill code ' + proposals.code_fill + ' on '
            + (row.matched_partner ?? row.name),
        });
      }
      if (proposals.alias_add) {
        apply.push({
          kind: 'alias_add',
          text: 'Add alias ' + proposals.alias_add + ' to '
            + (row.matched_partner ?? row.name),
        });
      }
      if (proposals.gstin_fill) {
        apply.push({
          kind: 'gstin_fill',
          text: 'Fill GSTIN ' + proposals.gstin_fill + ' on '
            + (row.matched_partner ?? row.name),
        });
      }
      if (proposals.pan_fill) {
        apply.push({
          kind: 'pan_fill',
          text: 'Fill PAN on ' + (row.matched_partner ?? row.name),
        });
      }
      if (proposals.address_fill) {
        apply.push({
          kind: 'address_fill',
          text: 'Fill address on ' + (row.matched_partner ?? row.name),
        });
      }
      if (proposals.state_fill) {
        apply.push({
          kind: 'state_fill',
          text: 'Fill state ' + stateFillLabel(row) + ' ('
            + proposals.state_fill + ') on '
            + (row.matched_partner ?? row.name),
        });
      }
    }
    // COMMITTED rows: nothing to do (a committed batch shows no commit bar).
  }
  return {
    apply,
    skip,
    creates: apply.filter((a) => a.kind === 'create').length,
    codeFills: apply.filter((a) => a.kind === 'code_fill').length,
    aliasAdds: apply.filter((a) => a.kind === 'alias_add').length,
    stateFills: apply.filter((a) => a.kind === 'state_fill').length,
    gstinFills: apply.filter((a) => a.kind === 'gstin_fill').length,
    panFills: apply.filter((a) => a.kind === 'pan_fill').length,
    addressFills: apply.filter((a) => a.kind === 'address_fill').length,
  };
}

function count(n: number, word: string): string {
  return n + ' ' + word + (n === 1 ? '' : 's');
}

function addresses(n: number): string {
  return n === 1 ? '1 address' : n + ' addresses';
}

/** The commit bar's prediction sentence ("Committing will create 1 partner,
 *  fill 1 code, add 1 alias; 2 rows will be skipped."). */
export function commitBarSentence(plan: CommitPlan): string {
  const parts: string[] = [];
  if (plan.creates) parts.push('create ' + count(plan.creates, 'partner'));
  if (plan.codeFills) parts.push('fill ' + count(plan.codeFills, 'code'));
  if (plan.aliasAdds) parts.push('add ' + count(plan.aliasAdds, 'alias'));
  if (plan.gstinFills) parts.push('fill ' + count(plan.gstinFills, 'GSTIN'));
  if (plan.panFills) parts.push('fill ' + count(plan.panFills, 'PAN'));
  if (plan.addressFills) parts.push('fill ' + addresses(plan.addressFills));
  if (plan.stateFills) parts.push('fill ' + count(plan.stateFills, 'state'));
  const head = parts.length
    ? 'Committing will ' + parts.join(', ')
    : 'Committing will apply no changes';
  const tail = plan.skip.length
    ? '; ' + count(plan.skip.length, 'row') + ' will be skipped.'
    : '.';
  return head + tail;
}

/** The success flash, rendered from the AUTHORITATIVE server summary (never
 *  the client-side prediction). */
export function commitFlash(summary: VendorCommitSummary): string {
  return 'Committed: ' + count(summary.created, 'partner') + ' created, '
    + count(summary.code_filled, 'code') + ' filled, '
    + count(summary.gstin_filled, 'GSTIN') + ' filled, '
    + (summary.pan_filled ? count(summary.pan_filled, 'PAN') + ' filled, ' : '')
    + (summary.address_filled ? addresses(summary.address_filled) + ' filled, ' : '')
    + count(summary.state_filled, 'state') + ' filled, '
    + (summary.aliases_added === 1 ? '1 alias' : summary.aliases_added + ' aliases')
    + ' added; ' + summary.skipped.length + ' skipped.';
}

// ---- the drawer's current-vs-vendor table ---------------------------------

export interface DiffRow {
  field: string;                 // display label
  current: string;               // partner-master value (dash when unknown)
  vendor: string;                // what the vendor sent (dash when absent)
  highlight: 'differs' | 'fill' | null;
}

function diffValue(v: string | boolean | null): string {
  if (typeof v === 'boolean') return v ? 'Yes' : 'No';
  return orDash(v);
}

/** The FIELD / PARTNER MASTER / VENDOR SENT rows. The master's value is only
 *  KNOWN for a field the classifier recorded in `diff` (plus the matched
 *  name); anything else is an honest dash - this screen never fetches or
 *  guesses partner state (NOT a partner editor). */
export function diffRows(row: VendorRow): DiffRow[] {
  const d = row.diff;
  const proposals = d.proposals ?? {};
  const out: DiffRow[] = [];

  out.push({
    field: 'name',
    current: orDash(row.matched_partner),
    vendor: orDash(row.name),
    highlight: null,
  });

  if (d.partner_code) {
    out.push({
      field: 'code',
      current: diffValue(d.partner_code.current),
      vendor: diffValue(d.partner_code.vendor),
      highlight: 'differs',
    });
  } else if (proposals.code_fill) {
    out.push({
      field: 'code',
      current: G.dash + ' empty',
      vendor: proposals.code_fill,
      highlight: 'fill',
    });
  } else {
    out.push({
      field: 'code',
      current: row.match_basis === 'code' ? orDash(row.vendor_code) : G.dash,
      vendor: orDash(row.vendor_code),
      highlight: null,
    });
  }

  out.push({
    field: 'type',
    current: d.partner_type ? diffValue(d.partner_type.current) : G.dash,
    vendor: d.partner_type
      ? diffValue(d.partner_type.vendor) : orDash(row.partner_type),
    highlight: d.partner_type ? 'differs' : null,
  });
  out.push({
    field: 'gst_registered',
    current: d.gst_registered ? diffValue(d.gst_registered.current) : G.dash,
    vendor: d.gst_registered
      ? diffValue(d.gst_registered.vendor) : gstLabel(row.gst_registered),
    highlight: d.gst_registered ? 'differs' : null,
  });
  out.push({
    field: 'tds_basis',
    current: d.tds_basis ? diffValue(d.tds_basis.current) : G.dash,
    vendor: d.tds_basis
      ? diffValue(d.tds_basis.vendor) : orDash(row.tds_basis),
    highlight: d.tds_basis ? 'differs' : null,
  });
  // GSTIN (s63) - only when the vendor sent one. A recorded differing value
  // is a DIFFERS conflict entry; a blank master value is a FILL
  // (proposals.gstin_fill); otherwise shown verbatim.
  if (row.gstin || d.gstin) {
    out.push({
      field: 'gstin',
      current: d.gstin
        ? diffValue(d.gstin.current)
        : (proposals.gstin_fill ? G.dash + ' empty' : G.dash),
      vendor: d.gstin ? diffValue(d.gstin.vendor) : orDash(row.gstin),
      highlight: d.gstin ? 'differs' : (proposals.gstin_fill ? 'fill' : null),
    });
  }
  // PAN and address (PARTNER-DOCS-SYNC-1) - read like the GSTIN, when sent.
  if (row.pan || d.pan) {
    out.push({
      field: 'pan',
      current: d.pan
        ? diffValue(d.pan.current)
        : (proposals.pan_fill ? G.dash + ' empty' : G.dash),
      vendor: d.pan ? diffValue(d.pan.vendor) : orDash(row.pan),
      highlight: d.pan ? 'differs' : (proposals.pan_fill ? 'fill' : null),
    });
  }
  if (row.registered_address) {
    out.push({
      field: 'address',
      current: proposals.address_fill ? G.dash + ' empty' : G.dash,
      vendor: row.registered_address,
      highlight: proposals.address_fill ? 'fill' : null,
    });
  }
  // State (place of supply) - when the vendor sent a name OR (s63) a
  // state_fill was decoded from the GSTIN's statutory prefix. A recognised
  // source with an empty master state is a FILL (proposals.state_fill = the
  // code); an unrecognised one carries no code (the state_note alert
  // explains) - never a guessed code.
  if (row.state || proposals.state_fill) {
    out.push({
      field: 'state',
      current: proposals.state_fill ? G.dash + ' empty' : G.dash,
      vendor: proposals.state_fill
        ? stateFillLabel(row) + ' (' + proposals.state_fill + ')' : row.state,
      highlight: proposals.state_fill ? 'fill' : null,
    });
  }
  return out;
}

/** The drawer sub-line: "payload row #2 - matched by code VC-100". */
export function drawerSub(row: VendorRow): string {
  let sub = 'payload row #' + row.source_index;
  if (row.match_basis) {
    sub += ' ' + G.middot + ' matched by ' + row.match_basis;
    if (row.match_basis === 'code' && row.vendor_code) {
      sub += ' ' + row.vendor_code;
    }
  }
  return sub;
}
