import { describe, expect, it } from 'vitest';
import type { GridCatalogVersion, GridCell, GridProduct } from '../../api/types';
import {
  ALL_SLABS, basisShort, cellMatches, defaultSelection, exactPercent, filterCounts,
  filteredEmptyText, groupByProduct, intervalText, matchesFilter, statusMeta,
} from './rateGridsLogic';

const PRODUCTS: GridProduct[] = [
  { code: 'HEALTH', label: 'Health' }, { code: 'LIFE', label: 'Life' },
  { code: 'MOTOR', label: 'Motor' }, { code: 'SME', label: 'SME' },
  { code: 'TRAVEL', label: 'Travel' },
];

function v(over: Partial<GridCatalogVersion> & { id: number }): GridCatalogVersion {
  return {
    product: 'HEALTH', product_label: 'Health', slab_code: 'TYPE_1',
    slab_label: 'Type 1', slab_is_active: true, effective_month: '2026-07-01',
    status: 'ACTIVE', status_label: 'Active', cell_count: 90,
    archived_cell_count: 0, source_ref: '', note: '', resolving: false,
    created_at: null, ...over,
  };
}

// The spec's synthetic catalog (section 7), July 2026.
const CATALOG = [
  v({ id: 1, resolving: true }),
  v({ id: 2, effective_month: '2026-05-01' }),
  v({ id: 3, slab_code: 'TYPE_2', slab_label: 'Type 2', resolving: true }),
  v({ id: 4, product: 'LIFE', product_label: 'Life', resolving: true, cell_count: 64 }),
  v({ id: 6, product: 'MOTOR', product_label: 'Motor', slab_code: 'TYPE_2', slab_label: 'Type 2',
    effective_month: '2026-08-01', status: 'DRAFT', status_label: 'Draft' }),
  v({ id: 5, product: 'MOTOR', product_label: 'Motor', slab_code: 'TYPE_2', slab_label: 'Type 2',
    resolving: true }),
  v({ id: 7, product: 'SME', product_label: 'SME', effective_month: '2026-04-01',
    status: 'ARCHIVED', status_label: 'Archived' }),
];

describe('filters', () => {
  it('counts the whole catalog per segment', () => {
    expect(filterCounts(CATALOG)).toEqual({ all: 7, resolving: 4, draft: 1, archived: 1 });
  });
  it('resolving is the server flag, not the Active status', () => {
    expect(matchesFilter(CATALOG[1], 'resolving')).toBe(false);   // Active, May, overtaken
    expect(matchesFilter(CATALOG[0], 'resolving')).toBe(true);
  });
  it('names the empty filter', () => {
    expect(filteredEmptyText('draft')).toBe('No draft versions for this cycle.');
  });
});

describe('groupByProduct', () => {
  it('groups in product order, keeps server order inside, and states HOLD per slab', () => {
    const groups = groupByProduct(PRODUCTS, CATALOG, 'all');
    expect(groups.map((g) => g.code)).toEqual(['HEALTH', 'LIFE', 'MOTOR', 'SME', 'TRAVEL']);
    expect(groups[0].items.map((x) => x.id)).toEqual([1, 2, 3]);
    expect(groups[0].holds).toEqual([]);
    // SME: only an archived version -> its slab holds. Travel: nothing at all.
    expect(groups[3].holds).toEqual(['Type 1']);
    expect(groups[4].items).toEqual([]);
    expect(groups[4].holds).toEqual([ALL_SLABS]);
  });
  it('a product with one resolving slab still holds its OTHER slab', () => {
    const june = CATALOG.map((x) => ({ ...x, resolving: x.id === 2 }));
    const health = groupByProduct(PRODUCTS, june, 'all')[0];
    expect(health.holds).toEqual(['Type 2']);
  });
  it('the filter narrows items but never the hold facts', () => {
    const groups = groupByProduct(PRODUCTS, CATALOG, 'archived');
    const sme = groups.find((g) => g.code === 'SME');
    expect(sme?.items.map((x) => x.id)).toEqual([7]);
    expect(sme?.holds).toEqual(['Type 1']);
    expect(groups.find((g) => g.code === 'LIFE')).toBeUndefined();
  });
});

describe('defaultSelection', () => {
  it('opens on the first resolving version in product order', () => {
    expect(defaultSelection(PRODUCTS, CATALOG)).toBe(1);
  });
  it('falls back to the first version when nothing resolves, then to nothing', () => {
    const none = CATALOG.map((x) => ({ ...x, resolving: false }));
    expect(defaultSelection(PRODUCTS, none)).toBe(1);
    expect(defaultSelection(PRODUCTS, [])).toBeNull();
  });
});

describe('statusMeta', () => {
  it('carries a TEXT label for every status', () => {
    expect(statusMeta('ACTIVE').label).toBe('Active');
    expect(statusMeta('DRAFT').label).toBe('Draft');
    expect(statusMeta('ARCHIVED').label).toBe('Archived');
  });
  it('the detail banner lives in the same exhaustive switch: none for Active', () => {
    expect(statusMeta('ACTIVE').banner).toBeNull();
    expect(statusMeta('DRAFT').banner).toMatch(/never resolved against until activated/);
    expect(statusMeta('DRAFT').banner).toMatch(/Grid Loads/);
    expect(statusMeta('ARCHIVED').banner).toMatch(/history only/);
  });
});

describe('exactPercent', () => {
  it('shows the DISPLAYED rate exactly - never rounded to one decimal', () => {
    expect(exactPercent('9.75')).toBe('9.75%');
    expect(exactPercent('11.25')).toBe('11.25%');
    expect(exactPercent('0.0001')).toBe('0.0001%');
    expect(exactPercent('12')).toBe('12%');
  });
  it('a missing rate is a dash, not a zero', () => {
    expect(exactPercent(null)).toBe(String.fromCharCode(0x2014));
    expect(exactPercent('')).toBe(String.fromCharCode(0x2014));
  });
});

describe('basisShort', () => {
  it('short words for the two known codes; an unknown code shows as itself', () => {
    expect(basisShort('NET')).toBe('Net');
    expect(basisShort('OD')).toBe('OD');
    expect(basisShort('GROSS')).toBe('GROSS');
  });
});

describe('intervalText', () => {
  it('brackets say inclusivity; an open end is said', () => {
    expect(intervalText({ label: 'PPT_5', lower: '1', lower_inclusive: true,
      upper: '5', upper_inclusive: true })).toBe('[1, 5]');
    expect(intervalText({ label: 'PPT_15_PLUS', lower: '15', lower_inclusive: true,
      upper: null, upper_inclusive: false })).toBe('[15, open)');
    expect(intervalText({ label: 'SA_LT_10L', lower: '0', lower_inclusive: true,
      upper: '1000000', upper_inclusive: false })).toBe('[0, 10,00,000)');
    expect(intervalText({ label: 'x', lower: null, lower_inclusive: false,
      upper: '2.5', upper_inclusive: true })).toBe('(open, 2.5]');
  });
});

describe('cellMatches', () => {
  const cell: GridCell = {
    id: 1, key: { business_type: 'FRESH', sa_band: 'SA_LT_10L' },
    key_signature: 'business_type=FRESH|sa_band=SA_LT_10L', rate: '12', basis: 'NET',
    basis_label: 'Net premium', specificity: 7, is_archived: false, note: '',
  };
  it('matches tokens, dimension names and dim=token pairs, case-insensitively', () => {
    expect(cellMatches(cell, '')).toBe(true);
    expect(cellMatches(cell, 'fresh')).toBe(true);
    expect(cellMatches(cell, 'sa_band=SA_LT')).toBe(true);
    expect(cellMatches(cell, 'renewal')).toBe(false);
  });
});
