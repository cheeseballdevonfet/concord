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
