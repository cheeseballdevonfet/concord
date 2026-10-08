// REL-1: the pure helpers of the Renewal holds screen. Nothing here computes
// money or a share - the server sends both as decimal strings; these only
// choose words, glyphs and which rows a filter shows.
import type {
  RenewalHoldPeriodCell, RenewalHoldResult, RenewalHoldRow, RenewalHoldTest,
  RenewalHoldsOverview,
} from '../../api/types';
import { formatMoney } from '../../lib/format';
import { G } from '../../lib/glyphs';

export const NOTE_MAX = 500;

export type HoldFilter = 'ALL' | 'MEETS' | 'DOES_NOT_MEET' | 'RELEASED' | 'CANNOT_TEST';

export interface ResultMeta {
  fg: string; bg: string; glyph: string; border: string; shape: string;
}

/** Word + glyph + shape for each result - never colour alone. */
export function resultMeta(result: RenewalHoldResult): ResultMeta {
  switch (result) {
    case 'MEETS_QUARTER':
    case 'MEETS_YEAR':
      return { fg: 'var(--ok)', bg: 'var(--ok-bg)', glyph: G.check,
        border: '1px solid transparent', shape: '999px' };
    case 'RELEASED':
      return { fg: 'var(--accent)', bg: 'var(--accent-bg)', glyph: G.arrow,
        border: '1px solid transparent', shape: '2px' };
    case 'CANNOT_TEST':
      return { fg: 'var(--hold)', bg: 'var(--hold-bg)', glyph: G.doubleBar,
        border: '1px dashed var(--hold)', shape: '4px' };
    default:
      return { fg: 'var(--sub)', bg: 'transparent', glyph: G.times,
        border: '1px solid var(--border-strong)', shape: '4px' };
  }
}

export function isMeets(result: RenewalHoldResult): boolean {
  return result === 'MEETS_QUARTER' || result === 'MEETS_YEAR';
}

export function visibleRows(rows: RenewalHoldRow[], filter: HoldFilter): RenewalHoldRow[] {
  if (filter === 'ALL') return rows;
  if (filter === 'MEETS') return rows.filter((r) => isMeets(r.result));
  return rows.filter((r) => r.result === filter);
}

/** Money without the rupee sign, or the dash. */
export function bareMoney(value: string | null | undefined): string {
  if (value === null || value === undefined || value === '') return G.dash;
  const s = formatMoney(value);
  return s === G.dash ? s : s.replace(G.rupee, '').trim();
}

/** "31.60" -> "31.6% fresh"; null -> the dash (the cell's note says why).
 *  One decimal - unless one decimal would put the figure on the other side
 *  of the threshold from where the server measured it (29.996 reading
 *  "30.0%" beside "Does not meet"); then the server's own figure is shown. */
export function shareLine(cell: RenewalHoldPeriodCell, threshold = 30): string {
  if (cell.share === null) return G.dash;
  const exact = Number(cell.share);
  const shown = exact.toFixed(1);
  const text = (Number(shown) >= threshold) === (exact >= threshold) ? shown : cell.share;
  return text + '% fresh';
}

export function totalLine(cell: RenewalHoldPeriodCell): string {
  if (cell.share === null) return cell.note;
  return bareMoney(cell.total) + ' total';
}

/** The share exactly as the server measured it, two decimals. */
export function sharePct(test: RenewalHoldTest): string {
  return test.share === null ? G.dash : test.share + '%';
}

export function leftOutLine(test: RenewalHoldTest): string {
  if (test.share === null && !test.empty) return G.dash;
  if (test.below_floor_count === 0) return 'none';
  return test.below_floor_count + ' ' + G.middot + ' ' + bareMoney(test.below_floor_premium);
}

export function testVerdict(test: RenewalHoldTest): { word: string; result: RenewalHoldResult } {
  if (test.met === true) return { word: 'Meets 30%', result: 'MEETS_QUARTER' };
  if (test.met === false) return { word: 'Does not meet', result: 'DOES_NOT_MEET' };
  if (test.empty) return { word: 'No health business', result: 'DOES_NOT_MEET' };
  return { word: 'Cannot be tested', result: 'CANNOT_TEST' };
}

export function cleanNote(value: string): string {
  return value.split(/\s+/).filter(Boolean).join(' ');
}

export function noteError(value: string): string | null {
  const note = cleanNote(value);
  if (!note) return 'Say why this is released.';
  if (note.length > NOTE_MAX) return 'The note is longer than ' + NOTE_MAX + ' characters.';
  return null;
}

export interface StripTile { key: string; label: string; value: string; sub: string }

export function stripTiles(o: RenewalHoldsOverview): StripTile[] {
  const s = o.strip;
  const none = s.partners_with_held === 0;
  return [
    { key: 'partners', label: 'PARTNERS WITH HELD MONEY',
      value: String(s.partners_with_held),
      sub: none ? 'none this year'
        : s.holding_now + ' holding now ' + G.middot + ' '
          + s.released_this_year + ' released this year' },
    { key: 'held', label: 'HELD IN ALL', value: formatMoney(s.held_total),
      sub: none ? 'none held' : 'gross, not yet released' },
    { key: 'meet', label: 'MEET THE 30% NOW', value: String(s.meet_with_held),
      sub: 'with money held ' + G.middot + ' ' + s.meet_in_all + ' meet in all' },
    { key: 'could', label: 'COULD BE RELEASED NOW',
      value: formatMoney(s.could_release),
      sub: s.meet_with_held === 0 ? 'nothing to release' : 'net, after GST and TDS' },
  ];
}

export function emptyFilterLine(filter: HoldFilter, monthLabel: string): string {
  switch (filter) {
    case 'MEETS': return 'No partner meets the 30% as of ' + monthLabel + '.';
    case 'DOES_NOT_MEET': return 'Every listed partner meets the 30% as of ' + monthLabel + '.';
    case 'RELEASED': return 'Nothing has been released this financial year.';
    case 'CANNOT_TEST': return 'Every listed partner can be tested as of ' + monthLabel + '.';
    default: return 'No partner to show.';
  }
}
