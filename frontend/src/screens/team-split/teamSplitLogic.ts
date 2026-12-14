// HIER-1: the pure helpers behind the Team Split screens. No fetch, no DOM -
// so the tree order, the 100% check and "who may do what to a rule" are
// tested on their own (teamSplitLogic.test.ts).
import type { Flags, Rule, RuleLine, TeamRow } from './teamSplitClient';

/** Shares are compared in ten-thousandths of a percent, as whole numbers, so
 *  33.3333 + 33.3333 + 33.3334 is exactly 100 and 0.1 + 0.2 is never 0.3000001. */
const SCALE = 10000;
const PCT = /^\d{1,3}(\.\d{1,4})?$/;

/** A typed share as ten-thousandths, or null when it is not a share. */
export function pctUnits(text: string): number | null {
  const t = text.trim();
  if (!PCT.test(t)) return null;
  const [whole, frac = ''] = t.split('.');
  const units = Number(whole) * SCALE + Number((frac + '0000').slice(0, 4));
  return units > 100 * SCALE ? null : units;
}

export function unitsLabel(units: number): string {
  const whole = Math.trunc(units / SCALE);
  const frac = String(units % SCALE).padStart(4, '0').replace(/0+$/, '');
  return frac ? whole + '.' + frac : String(whole);
}

export interface TotalState {
  units: number;         // the sum of every readable line
  label: string;         // '95.5'
  unreadable: number;    // lines that are not a share
  exact: boolean;        // exactly 100 and every line readable
  gap: string;           // '4.5 short' | '2 over' | ''
}

export function totalState(lines: { share_pct: string }[]): TotalState {
  let units = 0;
  let unreadable = 0;
  for (const line of lines) {
    const u = pctUnits(line.share_pct);
    if (u === null) unreadable += 1; else units += u;
  }
  const diff = 100 * SCALE - units;
  return {
    units, label: unitsLabel(units), unreadable,
    exact: unreadable === 0 && diff === 0,
    gap: diff === 0 ? '' : diff > 0 ? unitsLabel(diff) + ' short' : unitsLabel(-diff) + ' over',
  };
}

export function levelName(level: number): string {
  return level === 0 ? 'Partner' : 'Level ' + level;
}

/** A share trimmed for reading: '30.0000' -> '30', '33.3340' -> '33.334'. */
export function pctLabel(text: string): string {
  const u = pctUnits(text);
  return u === null ? text : unitsLabel(u);
}

/** The segments of the share bar: one per line with a share above zero. */
export function shareSegments(lines: RuleLine[]): { level: number; pct: number; label: string }[] {
  return [...lines]
    .sort((a, b) => a.level - b.level)
    .map((ln) => ({ level: ln.level, units: pctUnits(ln.share_pct) ?? 0, raw: ln.share_pct }))
    .filter((s) => s.units > 0)
    .map((s) => ({ level: s.level, pct: s.units / SCALE, label: pctLabel(s.raw) }));
}

export interface TreeRow extends TeamRow { depth: number; }

/** The team in reading order: each active member directly under the one they
 *  report to. Switched-off members follow, flat. A member whose parent is not
 *  in the list (bad data) is shown at the top level rather than dropped. */
export function treeOrder(rows: TeamRow[]): TreeRow[] {
  const active = rows.filter((r) => r.active);
  const codes = new Set(active.map((r) => r.code));
  const kids = new Map<string, TeamRow[]>();
  const tops: TeamRow[] = [];
  for (const row of active) {
    if (row.parent_code && codes.has(row.parent_code) && row.parent_code !== row.code) {
      const list = kids.get(row.parent_code) ?? [];
      list.push(row);
      kids.set(row.parent_code, list);
    } else {
      tops.push(row);
    }
  }
  const byCode = (a: TeamRow, b: TeamRow) => a.code.localeCompare(b.code, 'en', { numeric: true });
  const out: TreeRow[] = [];
  const seen = new Set<string>();
  const walk = (row: TeamRow, depth: number) => {
    if (seen.has(row.code)) return;       // a loop in bad data: stop, never spin
    seen.add(row.code);
    out.push({ ...row, depth });
    for (const kid of (kids.get(row.code) ?? []).sort(byCode)) walk(kid, depth + 1);
  };
  for (const top of tops.sort(byCode)) walk(top, 0);
  for (const row of active) if (!seen.has(row.code)) walk(row, 0);
  for (const row of rows.filter((r) => !r.active).sort(byCode)) out.push({ ...row, depth: 0 });
  return out;
}

/** Text search over code, name, designation and who they report to. */
export function matchesMember(row: TeamRow, query: string): boolean {
  const q = query.trim().toLowerCase();
  if (q === '') return true;
  return [row.code, row.name, row.designation, row.parent_code ?? '', row.parent_name ?? '']
    .some((v) => v.toLowerCase().includes(q));
}

export interface RuleActions {
  edit: boolean; submit: boolean; discard: boolean; copy: boolean; decide: boolean;
  /** Why this Admin cannot approve it, when that is the only thing stopping them. */
  decideBlocked: string | null;
}

/** What the signed-in user may do to a rule. A mirror of core/hier_rules.py -
 *  the server refuses anything this gets wrong. */
export function ruleActions(rule: Rule, flags: Flags, meId: number | null): RuleActions {
  const open = rule.status === 'DRAFT' || rule.status === 'REJECTED';
  const mine = meId !== null && (rule.created_by_id === meId || rule.submitted_by_id === meId);
  const waiting = rule.status === 'SUBMITTED';
  return {
    edit: flags.can_manage && open,
    submit: flags.can_manage && open,
    discard: flags.can_manage && open,
    copy: flags.can_manage && (rule.status === 'APPROVED' || rule.status === 'SUPERSEDED'),
    decide: flags.can_approve && waiting && !mine,
    decideBlocked: flags.can_approve && waiting && mine
      ? 'You wrote or sent this rule. A different Admin approves it.' : null,
  };
}

/** The rule in force today for each scope, newest start date first. */
export function inForce(rules: Rule[], today: string): Set<number> {
  const best = new Map<string, Rule>();
  for (const rule of rules) {
    if (rule.status !== 'APPROVED' || rule.effective_from > today) continue;
    const key = (rule.insurer_id ?? 0) + '|' + (rule.product ?? '');
    const have = best.get(key);
    if (!have || rule.effective_from > have.effective_from
      || (rule.effective_from === have.effective_from && rule.version_no > have.version_no)) {
      best.set(key, rule);
    }
  }
  return new Set([...best.values()].map((r) => r.id));
}

export function todayIso(now: Date = new Date()): string {
  const y = now.getFullYear();
  const m = String(now.getMonth() + 1).padStart(2, '0');
  const d = String(now.getDate()).padStart(2, '0');
  return y + '-' + m + '-' + d;
}

/** A change-history value in a few words: the fields that differ. */
export function changeWords(before: Record<string, unknown> | null,
  after: Record<string, unknown> | null): string {
  const flat = (v: unknown): string => {
    if (v === null || v === undefined || v === '') return 'none';
    if (typeof v === 'object') {
      return Object.entries(v as Record<string, unknown>)
        .filter(([, x]) => x !== null && x !== '' && typeof x !== 'object')
        .map(([k, x]) => k.replace(/_/g, ' ') + ' ' + String(x)).join(', ') || 'none';
    }
    return String(v);
  };
  const a = after ?? {};
  const b = before ?? {};
  const parts: string[] = [];
  for (const key of Object.keys(a)) {
    if (key === 'partner' || key === 'by' || key === 'usernames') continue;
    const now = flat(a[key]);
    const was = key in b ? flat(b[key]) : null;
    if (was !== null && was === now) continue;
    const name = key.replace(/_/g, ' ');
    parts.push(was !== null ? name + ': ' + was + ' to ' + now : name + ': ' + now);
  }
  return parts.slice(0, 6).join(' ; ');
}
