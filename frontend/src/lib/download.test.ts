import { describe, expect, it } from 'vitest';
import { filenameFromDisposition } from './download';

describe('filenameFromDisposition (LEDGER-UX-1)', () => {
  it('reads the two names the server gives the payout documents', () => {
    // invoices.py _store_generated_document / views.py InvoiceDocumentExportView
    expect(filenameFromDisposition(
      'attachment; filename="concord-payout-advice-12-2026-07.xlsx"'))
      .toBe('concord-payout-advice-12-2026-07.xlsx');
    expect(filenameFromDisposition(
      'attachment; filename="concord-partner-mis-12-2026-07.xlsx"'))
      .toBe('concord-partner-mis-12-2026-07.xlsx');
  });

  it('reads an unquoted name', () => {
    expect(filenameFromDisposition('attachment; filename=advice.xlsx'))
      .toBe('advice.xlsx');
  });

  it('prefers the RFC 5987 form when both are sent', () => {
    expect(filenameFromDisposition(
      "attachment; filename=\"plain.xlsx\"; filename*=UTF-8''r%C3%A9sum%C3%A9.xlsx"))
      .toBe('r\u00e9sum\u00e9.xlsx');
  });

  it('falls back to the plain name when the encoded one is malformed', () => {
    expect(filenameFromDisposition(
      "attachment; filename=\"plain.xlsx\"; filename*=UTF-8''bad%E0%A4"))
      .toBe('plain.xlsx');
  });

  it('is null when no name is given - the caller never invents one', () => {
    expect(filenameFromDisposition(null)).toBeNull();
    expect(filenameFromDisposition(undefined)).toBeNull();
    expect(filenameFromDisposition('')).toBeNull();
    expect(filenameFromDisposition('attachment')).toBeNull();
    expect(filenameFromDisposition('attachment; filename=""')).toBeNull();
  });
});
