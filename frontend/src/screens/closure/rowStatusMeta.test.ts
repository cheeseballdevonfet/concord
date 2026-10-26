import { describe, expect, it } from 'vitest';
import { IN_HOUSE_META, ROW_STATUS_META, rowMeta } from './rowStatusMeta';

// IN-HOUSE-TAG-1: a held row the server tagged in_house reads In-house -
// calm, not loud - and every other row keeps its status presentation.
describe('rowMeta', () => {
  it('shows In-house for a row the server tagged, never Held', () => {
    const meta = rowMeta({ status: 'HELD', in_house: true });
    expect(meta).toBe(IN_HOUSE_META);
    expect(meta.label).toBe('In-house');
    expect(meta.loud).toBe(false);
  });

  it('keeps the status presentation for every untagged row', () => {
    expect(rowMeta({ status: 'HELD', in_house: false })).toBe(ROW_STATUS_META.HELD);
    expect(rowMeta({ status: 'HELD' })).toBe(ROW_STATUS_META.HELD);
    expect(rowMeta({ status: 'VALID', in_house: false })).toBe(ROW_STATUS_META.VALID);
  });
});
