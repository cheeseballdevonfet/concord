// Payout-cycle helpers. There is no /cycles endpoint yet (a later-sprint wire);
// for now the shell offers a month range around the current cycle. Selecting a
// cycle re-scopes the screen (e.g. Rate Grids' active-vs-scheduled split).

const MONTHS_LONG = ['January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December'];

export const DEFAULT_CYCLE = '2026-07'; // YYYY-MM

/** "2026-07" -> "July 2026" (full period label, as the design shows). */
export function cycleLabelLong(cycle: string): string {
  const [y, m] = cycle.split('-').map((p) => parseInt(p, 10));
  if (!y || !m) return cycle;
  return `${MONTHS_LONG[m - 1]} ${y}`;
}

/** A descending list of YYYY-MM around an anchor (fwd months first). */
export function recentCycles(anchor = DEFAULT_CYCLE, back = 5, fwd = 1): string[] {
  const [y, m] = anchor.split('-').map((p) => parseInt(p, 10));
  const base = y * 12 + (m - 1);
  const out: string[] = [];
  for (let i = fwd; i >= -back; i--) {
    const idx = base + i;
    const yy = Math.floor(idx / 12);
    const mm = (idx % 12) + 1;
    out.push(`${yy}-${mm < 10 ? '0' + mm : mm}`);
  }
  return out;
}

/** First-of-month ISO date for a cycle: "2026-07" -> "2026-07-01". */
export function cycleToDate(cycle: string): string {
  return cycle + '-01';
}
