import { describe, expect, it } from 'vitest';
import type { PartnerType, ProductLine, RateGridCell } from '../../api/types';
import { countByStatus, synthesizeGrids } from './synthesize';

let seq = 1;
function cell(
  product: ProductLine,
  month: string,
  partner: PartnerType,
  rate: string,
  opts: { archived?: boolean; segment?: string; band?: string } = {},
): RateGridCell {
  return {
    id: seq++,
    product,
    segment: opts.segment ?? 'Comprehensive',
    insurer: 'ICICI Lombard General Insurance Company Limited',
    partner_type: partner,
    sum_insured_band: opts.band ?? '',
    rate,
    effective_month: month + '-01',
    is_archived: opts.archived ?? false,
    created_at: '2026-06-01T00:00:00+05:30',
  };
}

const CELLS: RateGridCell[] = [
  cell('MOTOR', '2026-07', 'TYPE_1', '12'),
  cell('MOTOR', '2026-07', 'TYPE_2', '12'),
  cell('MOTOR', '2026-04', 'TYPE_1', '11.5', { archived: true }),
  cell('HEALTH', '2026-07', 'TYPE_1', '17', { segment: 'Family floater' }),
  cell('HEALTH', '2026-08', 'TYPE_1', '18', { segment: 'Family floater' }),
];

describe('synthesizeGrids', () => {
  const docs = synthesizeGrids(CELLS, '2026-07');
  const byId = Object.fromEntries(docs.map((d) => [d.id, d]));

  it('groups flat cells into per-product-per-month documents', () => {
    expect(docs).toHaveLength(4);
    expect(Object.keys(byId).sort()).toEqual(
      ['HLT-2026-07', 'HLT-2026-08', 'MOT-2026-04', 'MOT-2026-07']);
  });

  it('derives version rank within a product (oldest = v1)', () => {
    expect(byId['MOT-2026-04'].version).toBe(1);
    expect(byId['MOT-2026-07'].version).toBe(2);
  });

  it('classifies status from archive flag + effective month vs cycle', () => {
    expect(byId['MOT-2026-07'].status).toBe('active');   // in force
    expect(byId['MOT-2026-04'].status).toBe('expired');  // archived
    expect(byId['HLT-2026-08'].status).toBe('scheduled'); // future month
    expect(byId['HLT-2026-07'].status).toBe('active');
  });

  it('keeps every partner-type row (rates key by partner type)', () => {
    const motor = byId['MOT-2026-07'];
    expect(motor.rateCount).toBe(2);
    expect(motor.rows.map((r) => r.partnerType).sort())
      .toEqual(['TYPE_1', 'TYPE_2']);
    expect(motor.rows[0].band).toBe('All'); // blank band -> "All"
  });

  it('builds real per-product version history, newest first', () => {
    const hist = byId['MOT-2026-07'].history;
    expect(hist.map((h) => h.version)).toEqual([2, 1]);
    expect(hist[0].effectiveMonth).toBe('2026-07-01');
    expect(hist[1].archived).toBe(true);
  });

  it('never invents a draft state; counts reflect real docs only', () => {
    const counts = countByStatus(docs);
    expect(counts).toEqual({ all: 4, active: 2, scheduled: 1, expired: 1 });
    expect('draft' in counts).toBe(false);
  });

  it('reclassifies scheduled -> active when the cycle advances', () => {
    const future = synthesizeGrids(CELLS, '2026-08');
    const byIdF = Object.fromEntries(future.map((d) => [d.id, d]));
    expect(byIdF['HLT-2026-08'].status).toBe('active');
  });
});

describe('supersession by a newer (non-archived) month', () => {
  // The backend does NOT archive June when July is uploaded (both stay
  // is_archived=false). Only the latest month <= cycle is truly in force -
  // matching engine.resolve_rate_rows. The older month must read 'expired'.
  const CELLS2: RateGridCell[] = [
    cell('LIFE', '2026-06', 'TYPE_1', '20'),
    cell('LIFE', '2026-07', 'TYPE_1', '22'),
  ];
  const docs = synthesizeGrids(CELLS2, '2026-07');
  const byId = Object.fromEntries(docs.map((d) => [d.id, d]));

  it('marks only the latest <= cycle month active; older is superseded', () => {
    expect(byId['LIF-2026-07'].status).toBe('active');
    expect(byId['LIF-2026-06'].status).toBe('expired');
    expect(countByStatus(docs)).toEqual({
      all: 2, active: 1, scheduled: 0, expired: 1,
    });
  });

  it('flags the superseded version in the shared history', () => {
    const hist = byId['LIF-2026-07'].history;
    const v2 = hist.find((h) => h.version === 2)!;
    const v1 = hist.find((h) => h.version === 1)!;
    expect(v2.inForce).toBe(true);
    expect(v2.superseded).toBe(false);
    expect(v1.superseded).toBe(true); // superseded despite is_archived=false
    expect(v1.archived).toBe(false);
  });
});
