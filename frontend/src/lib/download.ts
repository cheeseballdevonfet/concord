// LEDGER-UX-1 (s109 follow-on 9): a downloaded document keeps the name the
// SERVER gave it. The Invoices screen used to compose its own and named the
// payout advice 'concord-tax-invoice-...' - contradicting D-07 (the
// instrument is a payout advice, not a tax invoice) in the one place a finance
// user sees a file name. The server names both documents (the frozen copy's
// stored filename, the live preview's Content-Disposition), so the browser
// reads that name and never composes one.

/** The filename a Content-Disposition header names, or null when it names
 *  none. RFC 6266: an RFC 5987 `filename*` wins over a plain `filename`. */
export function filenameFromDisposition(
  header: string | null | undefined,
): string | null {
  if (!header) return null;
  const star = /filename\*\s*=\s*([^']*)'[^']*'([^;]+)/i.exec(header);
  if (star) {
    try {
      const value = decodeURIComponent(star[2].trim());
      if (value !== '') return value;
    } catch {
      // A malformed percent-escape: fall back to the plain parameter.
    }
  }
  const plain = /(?:^|;)\s*filename\s*=\s*(?:"([^"]*)"|([^;]*))/i.exec(header);
  if (!plain) return null;
  const value = (plain[1] ?? plain[2] ?? '').trim();
  return value === '' ? null : value;
}

/** Hand the browser a blob to save under `filename`. */
export function saveBlob(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}
