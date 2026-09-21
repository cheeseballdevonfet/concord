// SEARCH-1 (Tanish's demo feedback, 2026-09-21): per-screen search. Every
// listing screen filters its OWN loaded rows with this one helper, so "what
// does search match" has a single answer (case-insensitive substring over
// the fields that screen names - policy numbers, partners, insurers). It is
// a row VIEW: counts, KPIs and totals stay whole-cycle, and it never
// re-fetches or recomputes anything.

/** True when every-blank query, else when ANY named field contains the
 *  query, case-insensitively. Null/undefined fields never match. */
export function matchesQuery(
  query: string,
  fields: Array<string | number | null | undefined>,
): boolean {
  const q = query.trim().toLowerCase();
  if (!q) return true;
  return fields.some((f) => f !== null && f !== undefined
    && String(f).toLowerCase().includes(q));
}
