// Payout-cycle helpers. There is no /cycles endpoint yet (a later-sprint wire);
// for now the shell offers a month range around the current cycle. Selecting a
// cycle re-scopes the screen (e.g. Rate Grids' active-vs-scheduled split).

const MONTHS_LONG = ['January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December'];

// DELIBERATELY still pinned to the cycle the real data is in - NOT derived
// from the clock. Which cycle a screen should OPEN on while a book is
// mid-ingest is a parked product decision (AUD-E2E-008's fix_sketch parked
// it in s98); silently switching every screen to an EMPTY current month
// would decide it by accident. What AUD-E2E-008 does close is
// REACHABILITY: recentCycles below always extends to the machine's real
// current month, so no month is ever unreachable from the selector.
export const DEFAULT_CYCLE = '2026-07'; // YYYY-MM

/** "2026-07" -> "July 2026" (full period label, as the design shows). */
export function cycleLabelLong(cycle: string): string {
  const [y, m] = cycle.split('-').map((p) => parseInt(p, 10));
  if (!y || !m) return cycle;
  return `${MONTHS_LONG[m - 1]} ${y}`;
}

/** The machine's real current cycle, YYYY-MM. `now` injectable for tests. */
export function currentCycle(now: Date = new Date()): string {
  const m = now.getMonth() + 1;
  return `${now.getFullYear()}-${m < 10 ? '0' + m : m}`;
}

/** A descending list of YYYY-MM around an anchor (newest first). The top of
 * the range is ALWAYS at least the real current month (AUD-E2E-008: with a
 * fixed anchor and fwd=1 the selector could never reach September 2026 -
 * a user could not ask the screen for the month they were living in). */
export function recentCycles(anchor = DEFAULT_CYCLE, back = 5, fwd = 1,
                             now: Date = new Date()): string[] {
  const [y, m] = anchor.split('-').map((p) => parseInt(p, 10));
  const base = y * 12 + (m - 1);
  const [cy, cm] = currentCycle(now).split('-').map((p) => parseInt(p, 10));
  const top = Math.max(base + fwd, cy * 12 + (cm - 1));
  const out: string[] = [];
  for (let idx = top; idx >= base - back; idx--) {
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
