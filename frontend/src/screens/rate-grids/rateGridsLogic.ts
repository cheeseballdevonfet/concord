// Pure logic for the Rate Grids catalog screen (OPERABILITY-1 slice B). The
// server already decides WHICH version resolves (rate_resolver STEP 1,
// restated read-only in grid_catalog); this module only groups, filters,
// counts and formats what it was sent. Nothing here invents a status.
import type {
  BandInterval, GridCatalogVersion, GridCell, GridProduct, GridVersionStatus,
} from '../../api/types';
import { DASH } from '../../lib/format';

export type GridFilter = 'all' | 'resolving' | 'draft' | 'archived';

export const GRID_FILTERS: { key: GridFilter; label: string }[] = [
  { key: 'all', label: 'All' },
  { key: 'resolving', label: 'Resolving' },
  { key: 'draft', label: 'Draft' },
  { key: 'archived', label: 'Archived' },
];

export function matchesFilter(v: GridCatalogVersion, f: GridFilter): boolean {
  switch (f) {
    case 'all': return true;
    case 'resolving': return v.resolving;
    case 'draft': return v.status === 'DRAFT';
    case 'archived': return v.status === 'ARCHIVED';
  }
}

export function filterCounts(versions: GridCatalogVersion[]): Record<GridFilter, number> {
  const counts: Record<GridFilter, number> = { all: 0, resolving: 0, draft: 0, archived: 0 };
  for (const f of GRID_FILTERS) counts[f.key] = versions.filter((v) => matchesFilter(v, f.key)).length;
  return counts;
}

export function filteredEmptyText(f: GridFilter): string {
  const label = GRID_FILTERS.find((x) => x.key === f)?.label.toLowerCase() ?? f;
  return `No ${label} versions for this cycle.`;
}

/** One product's list group: its versions that pass the filter (server order
 *  kept: slab, newest month first) and the slabs whose policies HOLD for the
 *  cycle because NO version resolves for them. A product with no version at
 *  all holds for every slab. The hold facts ignore the filter - they are
 *  about the cycle, not the view. */
export interface ProductGroup {
  code: string;
  label: string;
  items: GridCatalogVersion[];
  holds: string[];
}

export const ALL_SLABS = 'All slabs';

export function groupByProduct(
  products: GridProduct[], all: GridCatalogVersion[], filter: GridFilter,
): ProductGroup[] {
  return products.map((p) => {
    const mine = all.filter((v) => v.product === p.code);
    const items = mine.filter((v) => matchesFilter(v, filter));
    const holds: string[] = [];
    if (mine.length === 0) {
      holds.push(ALL_SLABS);
    } else {
      const slabs = new Map<string, string>();
      for (const v of mine) if (!slabs.has(v.slab_code)) slabs.set(v.slab_code, v.slab_label);
      for (const [code, label] of slabs) {
        if (!mine.some((v) => v.slab_code === code && v.resolving)) holds.push(label);
      }
    }
    return { code: p.code, label: p.label, items, holds };
  }).filter((g) => g.items.length > 0 || g.holds.length > 0);
}

/** The version the screen opens on: the first RESOLVING one in product order,
 *  else the first version at all, else nothing. */
export function defaultSelection(
  products: GridProduct[], versions: GridCatalogVersion[],
): number | null {
  for (const p of products) {
    const hit = versions.find((v) => v.product === p.code && v.resolving);
    if (hit) return hit.id;
  }
  for (const p of products) {
    const hit = versions.find((v) => v.product === p.code);
    if (hit) return hit.id;
  }
  return versions[0]?.id ?? null;
}

/** Everything the screen says per status, in ONE exhaustive switch (a new
 *  GridVersionStatus member is a compile error here, never a silent gap):
 *  the chip vocabulary from the locked design guide (Active = ok, Draft =
 *  neutral chip, Archived = muted chip; text always, never colour alone) and
 *  the detail banner's sentence (null = no banner). */
export interface StatusMeta { label: string; fg: string; bg: string; banner: string | null; }
export function statusMeta(status: GridVersionStatus): StatusMeta {
  switch (status) {
    case 'ACTIVE':
      return { label: 'Active', fg: 'var(--ok)', bg: 'var(--ok-bg)', banner: null };
    case 'DRAFT':
      return { label: 'Draft', fg: 'var(--ink)', bg: 'var(--chip-strong)',
        banner: 'never resolved against until activated. Activation is an audited act on the Grid Loads screen.' };
    case 'ARCHIVED':
      return { label: 'Archived', fg: 'var(--faint)', bg: 'var(--chip)',
        banner: 'history only. Nothing resolves against this version.' };
  }
}

/** The DISPLAYED rate (D-08) exactly as the server sent it, with a percent
 *  sign - NEVER through formatPercent, which rounds to one decimal and would
 *  misstate 9.75% as 9.8% on the one screen whose job is to show the truth.
 *  A missing rate is a dash, not a zero. */
export function exactPercent(rate: string | null | undefined): string {
  if (rate === null || rate === undefined || rate === '') return DASH;
  return rate + '%';
}

/** Short word for a RateBasis code on the cells table; an UNKNOWN code shows
 *  AS its code (never silently 'Net'). Registered on PROPAGATION_MAP. */
export const BASIS_SHORT: Record<string, string> = { NET: 'Net', OD: 'OD' };
export function basisShort(code: string): string {
  return BASIS_SHORT[code] ?? code;
}

function boundText(value: string): string {
  const n = Number(value);
  return Number.isFinite(n) ? n.toLocaleString('en-IN', { maximumFractionDigits: 4 }) : value;
}

/** "[1, 5]", "[15, open)", "(open, 10,00,000)" - inclusivity as brackets,
 *  an open end SAID, numbers grouped Indian-style (never rounded). */
export function intervalText(iv: BandInterval): string {
  const lower = iv.lower === null ? '(open'
    : (iv.lower_inclusive ? '[' : '(') + boundText(iv.lower);
  const upper = iv.upper === null ? 'open)'
    : boundText(iv.upper) + (iv.upper_inclusive ? ']' : ')');
  return lower + ', ' + upper;
}

/** Client-side cell search: against the signature and every "dim=token". */
export function cellMatches(cell: GridCell, q: string): boolean {
  const needle = q.trim().toLowerCase();
  if (!needle) return true;
  if (cell.key_signature.toLowerCase().includes(needle)) return true;
  return Object.entries(cell.key).some(([k, v]) => (k + '=' + v).toLowerCase().includes(needle));
}

/** The marker's help text: what "Resolving" means and its caveat. */
export function resolvingTitle(cycleLong: string): string {
  return `In force at 1 ${cycleLong}. Each policy resolves at its own issue date, `
    + 'so a policy issued the month before may price on the previous version.';
}
