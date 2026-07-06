// Pure synthesis: the backend serves FLAT rate CELLS (one row per
// product/segment/insurer/partner_type/band/rate/month), but the Rate Grids
// screen presents versioned grid DOCUMENTS. This module derives those
// documents WITHOUT fabricating anything the backend doesn't have:
//   - a grid = all cells sharing (product, effective_month)
//   - version = rank of the effective_month within the product (oldest = v1)
//   - status  = active | scheduled | expired, derived from is_archived +
//     the effective month vs the selected cycle (NO invented "draft" state)
//   - history = the product's real versions (created dates), no fake authors
// Where the design's fake "Basis" column stood, we surface the real per-cell
// partner_type dimension instead (the backend keys rates by partner type).
import type { PartnerType, ProductLine, RateGridCell } from '../../api/types';

export type GridStatus = 'active' | 'scheduled' | 'expired';

export interface SynthRateRow {
  sub: string;
  insurer: string;
  partnerType: PartnerType;
  partnerTypeLabel: string;
  band: string;
  rate: string;
  archived: boolean;
}

export interface SynthVersion {
  version: number;
  effectiveMonth: string;
  createdAt: string;
  archived: boolean;
  inForce: boolean;    // the version the engine actually applies this cycle
  superseded: boolean; // archived, or an older <= cycle version now overtaken
}

export interface GridDocument {
  id: string;
  product: ProductLine;
  productLabel: string;
  effectiveMonth: string;
  version: number;
  status: GridStatus;
  rows: SynthRateRow[];
  rateCount: number;
  createdAt: string;
  history: SynthVersion[];
}

const PREFIX: Record<ProductLine, string> = {
  MOTOR: 'MOT', HEALTH: 'HLT', LIFE: 'LIF', SME: 'SME', TRAVEL: 'TRV',
};
const PRODUCT_LABEL: Record<ProductLine, string> = {
  MOTOR: 'Motor', HEALTH: 'Health', LIFE: 'Life', SME: 'SME', TRAVEL: 'Travel',
};
const PARTNER_TYPE_LABEL: Record<PartnerType, string> = {
  TYPE_1: 'Type 1', TYPE_2: 'Type 2',
};
export const PRODUCT_ORDER: ProductLine[] =
  ['MOTOR', 'HEALTH', 'LIFE', 'SME', 'TRAVEL'];

export function productLabel(p: ProductLine): string {
  return PRODUCT_LABEL[p] ?? p;
}

function min(a: string, b: string): string {
  return a < b ? a : b;
}

/** Synthesize grid documents from flat cells, classified against `cycle`
 *  (YYYY-MM). Documents are returned newest-effective-month first. */
export function synthesizeGrids(
  cells: RateGridCell[],
  cycle: string,
): GridDocument[] {
  const cycleDate = cycle + '-01';

  // Distinct effective months per product -> version numbers (oldest = 1).
  const monthsByProduct = new Map<ProductLine, Set<string>>();
  for (const c of cells) {
    if (!monthsByProduct.has(c.product)) {
      monthsByProduct.set(c.product, new Set());
    }
    monthsByProduct.get(c.product)!.add(c.effective_month);
  }
  const versionOf = new Map<string, number>(); // `${product}|${month}` -> v
  const historyByProduct = new Map<ProductLine, SynthVersion[]>();
  // The in-force month per product = the LATEST non-archived month on-or-before
  // the cycle. This mirrors the blessed engine (engine.resolve_rate_rows applies
  // only the latest effective month <= as_of): the backend does NOT archive a
  // prior month when a new one is uploaded, so classifying every past
  // non-archived month "active" would wrongly show two live grids per product.
  const activeMonthByProduct = new Map<ProductLine, string | undefined>();
  for (const [product, monthSet] of monthsByProduct) {
    const months = [...monthSet].sort(); // ascending
    let activeMonth: string | undefined;
    for (const month of months) {
      if (month > cycleDate) continue;
      const nonArchived = cells.some(
        (c) => c.product === product && c.effective_month === month
          && !c.is_archived);
      if (nonArchived && (!activeMonth || month > activeMonth)) {
        activeMonth = month;
      }
    }
    activeMonthByProduct.set(product, activeMonth);

    const versions: SynthVersion[] = [];
    months.forEach((month, i) => {
      versionOf.set(product + '|' + month, i + 1);
      const monthCells = cells.filter(
        (c) => c.product === product && c.effective_month === month);
      const archived = monthCells.every((c) => c.is_archived);
      versions.push({
        version: i + 1,
        effectiveMonth: month,
        createdAt: monthCells.reduce(
          (acc, c) => min(acc, c.created_at), monthCells[0].created_at),
        archived,
        inForce: activeMonth !== undefined && month === activeMonth,
        superseded: archived
          || (activeMonth !== undefined && month < activeMonth),
      });
    });
    versions.reverse(); // newest first for the timeline
    historyByProduct.set(product, versions);
  }

  // Group cells into documents by (product, effective_month).
  const docs = new Map<string, RateGridCell[]>();
  for (const c of cells) {
    const key = c.product + '|' + c.effective_month;
    if (!docs.has(key)) docs.set(key, []);
    docs.get(key)!.push(c);
  }

  const out: GridDocument[] = [];
  for (const [key, group] of docs) {
    const first = group[0];
    const hasActive = group.some((c) => !c.is_archived);
    const currentCells = hasActive
      ? group.filter((c) => !c.is_archived)
      : group; // fully-superseded doc still shows its (archived) rows

    // active ONLY if this is the product's in-force month; an older
    // non-archived month that a newer one has overtaken is 'expired'
    // (superseded), matching what the engine actually applies.
    let status: GridStatus;
    if (!hasActive) status = 'expired';
    else if (first.effective_month > cycleDate) status = 'scheduled';
    else if (first.effective_month === activeMonthByProduct.get(first.product)) {
      status = 'active';
    } else status = 'expired';

    const rows: SynthRateRow[] = currentCells
      .map((c) => ({
        sub: c.segment || productLabel(first.product),
        insurer: c.insurer,
        partnerType: c.partner_type,
        partnerTypeLabel: PARTNER_TYPE_LABEL[c.partner_type] ?? c.partner_type,
        band: c.sum_insured_band || 'All',
        rate: c.rate,
        archived: c.is_archived,
      }))
      .sort((a, b) =>
        a.sub.localeCompare(b.sub)
        || a.insurer.localeCompare(b.insurer)
        || a.partnerType.localeCompare(b.partnerType)
        || a.band.localeCompare(b.band));

    out.push({
      id: PREFIX[first.product] + '-' + first.effective_month.slice(0, 7),
      product: first.product,
      productLabel: productLabel(first.product),
      effectiveMonth: first.effective_month,
      version: versionOf.get(key) ?? 1,
      status,
      rows,
      rateCount: rows.length,
      createdAt: group.reduce(
        (acc, c) => min(acc, c.created_at), first.created_at),
      history: historyByProduct.get(first.product) ?? [],
    });
  }

  // Newest effective month first, then product order, then version desc.
  out.sort((a, b) =>
    b.effectiveMonth.localeCompare(a.effectiveMonth)
    || PRODUCT_ORDER.indexOf(a.product) - PRODUCT_ORDER.indexOf(b.product)
    || b.version - a.version);
  return out;
}

export type StatusCounts = Record<'all' | GridStatus, number>;

export function countByStatus(docs: GridDocument[]): StatusCounts {
  const counts: StatusCounts = { all: docs.length, active: 0, scheduled: 0, expired: 0 };
  for (const d of docs) counts[d.status] += 1;
  return counts;
}
