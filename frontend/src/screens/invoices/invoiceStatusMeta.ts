import type { InvoiceBatchStatus } from '../../api/types';
import { G } from '../../lib/glyphs';

// The per-partner batch-row status vocabulary + redundant cues, reusing the
// payout status palette (single design system). Status is NEVER conveyed by
// color alone - the label + glyph carry it too (WCAG). Chips reuse the payout
// vocabulary per the U-10 spec: Generated -> ok green, Staged -> chip-strong
// neutral, Not generated -> chip, On hold -> hold blue.
export interface InvoiceStatusMeta {
  label: string; fg: string; bg: string; glyph: string;
}

export function invoiceStatusMeta(status: InvoiceBatchStatus): InvoiceStatusMeta {
  switch (status) {
    case 'generated':
      return { label: 'Generated', fg: 'var(--ok)', bg: 'var(--ok-bg)', glyph: G.check };
    case 'staged':
      return { label: 'Staged', fg: 'var(--ink)', bg: 'var(--chip-strong)', glyph: G.bullet };
    case 'on_hold':
      return { label: 'On hold', fg: 'var(--hold)', bg: 'var(--hold-bg)', glyph: G.doubleBar };
    case 'not_generated':
      return { label: 'Not generated', fg: 'var(--sub)', bg: 'var(--chip)', glyph: G.bullet };
  }
}
