import type { IngestionRowStatus } from '../../api/types';

// Per-row status presentation for the staging table (U-3). Redundant cues
// (glyph + label + tint class), never colour alone - an ERROR/HELD row must
// be unmissable. Single source for the table chip + the validation summary.
// Glyphs are \u escapes (ASCII-only source, per the preship gate).
export interface RowStatusMeta {
  label: string;
  glyph: string;          // rendered with aria-hidden; label carries meaning
  chipClass: string;
  rowClass: string;
  loud: boolean;          // ERROR / HELD demand attention
}

export const ROW_STATUS_META: Record<IngestionRowStatus, RowStatusMeta> = {
  VALID: {
    label: 'Valid', glyph: '\u2713',
    chipClass: 'cl-chip-ok', rowClass: '', loud: false,
  },
  CONSOLIDATED: {
    label: 'Consolidated', glyph: '\u2713',
    chipClass: 'cl-chip-done', rowClass: '', loud: false,
  },
  DUPLICATE: {
    label: 'Duplicate', glyph: '\u25cb',
    chipClass: 'cl-chip-neutral', rowClass: '', loud: false,
  },
  ERROR: {
    label: 'Error', glyph: '\u25b3',
    chipClass: 'cl-chip-bad', rowClass: 'cl-row-bad', loud: true,
  },
  HELD: {
    label: 'Held', glyph: '\u2016',
    chipClass: 'cl-chip-hold', rowClass: 'cl-row-hold', loud: true,
  },
};

export const ROW_STATUS_ORDER: IngestionRowStatus[] = [
  'VALID', 'CONSOLIDATED', 'DUPLICATE', 'ERROR', 'HELD',
];

// IN-HOUSE-TAG-1 (Pooja, 2026-10-26: "Tirupati should not come under held.
// It should have in house tag to it."). NOT a row status - the row is still
// HELD on the server and stays out of the payout. A calm tag the screen shows
// instead of Held for a row the SERVER flagged in_house (BeyondSure's own
// business): nothing is wrong and there is nothing to do.
export const IN_HOUSE_META: RowStatusMeta = {
  label: 'In-house', glyph: '\u25cb',
  chipClass: 'cl-chip-neutral', rowClass: '', loud: false,
};

/** The presentation for one staged row: In-house when the server tagged it
 *  so, its status otherwise. */
export function rowMeta(r: { status: IngestionRowStatus; in_house?: boolean }): RowStatusMeta {
  return r.in_house ? IN_HOUSE_META : ROW_STATUS_META[r.status];
}
