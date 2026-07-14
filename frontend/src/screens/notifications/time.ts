// Compact relative time for the feed / send log ("3m ago"), with an absolute
// fallback past a week. Browser-side only (Date.now is fine here - the
// deterministic-time rule applies to backend workflow scripts, not UI code).
export function fmtWhen(iso: string): string {
  const then = new Date(iso).getTime();
  if (Number.isNaN(then)) return iso;
  const secs = Math.round((Date.now() - then) / 1000);
  if (secs < 45) return 'just now';
  const mins = Math.round(secs / 60);
  if (mins < 60) return mins + 'm ago';
  const hrs = Math.round(mins / 60);
  if (hrs < 24) return hrs + 'h ago';
  const days = Math.round(hrs / 24);
  if (days < 7) return days + 'd ago';
  return new Date(iso).toLocaleDateString();
}

/** Humanise a provenance entity_type: 'ReconciliationRun' -> 'Reconciliation
 *  run'. Splits CamelCase; an unknown type still renders sensibly. */
export function humanEntity(entityType: string): string {
  if (!entityType) return '';
  const spaced = entityType.replace(/([a-z])([A-Z])/g, '$1 $2');
  return spaced.charAt(0).toUpperCase() + spaced.slice(1).toLowerCase();
}
