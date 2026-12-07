// Payout-cycle helpers. The shell asks GET /api/cycles/ which cycles hold a
// book and opens on the newest one (OPEN-ON-MONTH-1). Selecting a cycle
// re-scopes the screen (e.g. Rate Grids' active-vs-scheduled split).
//
// Why the app opens where it does. It used to open on a pinned July 2026:
// AUD-E2E-008 kept the pin so the app would never open on an EMPTY month,
// and the clock alone would have done exactly that. The server now names
// the newest month whose book is IN (policies consolidated, never a future
// month), so the app follows the data and still never opens on an empty
// month. With no book at all it opens on last month - the month work is
// normally done for (October's book is worked in November).

const MONTHS_LONG = ['January', 'February', 'March', 'April', 'May', 'June',
  'July', 'August', 'September', 'October', 'November', 'December'];

const CYCLE_RE = /^\d{4}-(0[1-9]|1[0-2])$/;

/** True for a well-formed YYYY-MM cycle. */
export function isCycle(value: unknown): value is string {
  return typeof value === 'string' && CYCLE_RE.test(value);
}

/** "2026-07" -> "July 2026" (full period label, as the design shows). */
export function cycleLabelLong(cycle: string): string {
  const [y, m] = cycle.split('-').map((p) => parseInt(p, 10));
  if (!y || !m) return cycle;
  return `${MONTHS_LONG[m - 1]} ${y}`;
}

function fromIndex(idx: number): string {
  const yy = Math.floor(idx / 12);
  const mm = (idx % 12) + 1;
  return `${yy}-${mm < 10 ? '0' + mm : mm}`;
}

function toIndex(cycle: string): number {
  const [y, m] = cycle.split('-').map((p) => parseInt(p, 10));
  return y * 12 + (m - 1);
}

/** The machine's real current cycle, YYYY-MM. `now` injectable for tests. */
export function currentCycle(now: Date = new Date()): string {
  return fromIndex(now.getFullYear() * 12 + now.getMonth());
}

/** The cycle before the machine's current one: "2027-01" -> "2026-12". */
export function previousCycle(now: Date = new Date()): string {
  return fromIndex(now.getFullYear() * 12 + now.getMonth() - 1);
}

/** The cycle the app opens on: the server's newest month with a book, or
 * last month when there is none (or the answer is not a cycle). */
export function openingCycle(latest: unknown, now: Date = new Date()): string {
  return isCycle(latest) ? latest : previousCycle(now);
}

/** A descending list of YYYY-MM around an anchor (newest first). The top of
 * the range is ALWAYS at least the real current month (AUD-E2E-008: with a
 * fixed anchor and fwd=1 the selector could never reach September 2026 -
 * a user could not ask the screen for the month they were living in). */
export function recentCycles(anchor: string, back = 5, fwd = 1,
                             now: Date = new Date()): string[] {
  const base = toIndex(anchor);
  const top = Math.max(base + fwd, toIndex(currentCycle(now)));
  const out: string[] = [];
  for (let idx = top; idx >= base - back; idx--) out.push(fromIndex(idx));
  return out;
}

// How far back the selector reaches from the opening month: a year. Every
// month with a book is added on top, however old.
const SELECTOR_BACK = 12;

/** The month selector's list: a year back from the opening month up to the
 * real current month, plus every month the server says holds a book,
 * newest first, each once. A book's month never drops out of reach however
 * old it gets. */
export function selectorCycles(opening: string, bookMonths: unknown[],
                               now: Date = new Date()): string[] {
  const all = new Set(recentCycles(opening, SELECTOR_BACK, 1, now));
  for (const m of bookMonths) if (isCycle(m)) all.add(m);
  return [...all].sort().reverse();
}

/** First-of-month ISO date for a cycle: "2026-07" -> "2026-07-01". */
export function cycleToDate(cycle: string): string {
  return cycle + '-01';
}
