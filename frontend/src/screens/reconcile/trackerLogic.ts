import type { TrackerCell, TrackerMonth } from '../../api/types';
import { dateTimeLabel, dayMonthLabel, indiaDate, monthLabel } from '../../lib/format';
import { G } from '../../lib/glyphs';

// STMT-TRACKER-1 wording, kept pure so it is tested. The four states are
// the server's models.StatementTrackerState; only UPLOADED and PENDING are
// statuses the user sees (chips) - NONE and UNKNOWN are a dash and a reason.

const plural = (n: number, one: string, many: string) => `${n} ${n === 1 ? one : many}`;

/** The small line under a cell's chip (or under its dash). */
export function cellSub(c: TrackerCell): string {
  if (c.state === 'UPLOADED') {
    const when = c.last_upload_at ? ` ${G.middot} ${dayMonthLabel(indiaDate(c.last_upload_at))}` : '';
    return plural(c.files, 'file', 'files') + when;
  }
  if (c.state === 'PENDING') {
    if (c.no_statement) {
      return `No statement recorded ${G.middot} ${dayMonthLabel(indiaDate(c.no_statement.at))}`;
    }
    return plural(c.policies ?? 0, 'policy', 'policies');
  }
  if (c.state === 'UNKNOWN') return 'policy file not consolidated';
  return 'no policy';
}

/** The count under a month's column header. */
export function columnCount(m: TrackerMonth): string {
  if (!m.consolidated) return 'pending not known';
  return `${m.uploaded} of ${m.uploaded + m.pending} in`;
}

/** The summary line for the chosen month. */
export function summaryLine(m: TrackerMonth, monthLong: string): string {
  if (!m.consolidated) {
    return `${monthLong}: ${m.uploaded} uploaded; pending not known - the `
      + `${monthLong.split(' ')[0]} policy file is not consolidated yet.`;
  }
  const ns = m.no_statement > 0
    ? `, ${m.no_statement} of them recorded as no statement` : '';
  return `${monthLong}: ${m.uploaded} uploaded, ${m.pending} pending${ns}.`;
}

/** The sentence in a cell's popover. */
export function popoverText(c: TrackerCell): string {
  if (c.state === 'UPLOADED') {
    const when = c.last_upload_at ? ` on ${dateTimeLabel(c.last_upload_at)}` : '';
    const who = c.last_upload_by ? ` by ${c.last_upload_by}` : '';
    return `${plural(c.files, 'statement file', 'statement files')} read, last${when}${who}. `
      + `${plural(c.rows_read, 'row', 'rows')} read, ${c.rows_matched} matched a record.`;
  }
  if (c.state === 'PENDING') {
    if (c.no_statement) {
      const ns = c.no_statement;
      const who = ns.by ? ` by ${ns.by}` : '';
      const note = ns.note ? `: '${ns.note}'` : '';
      return `No statement recorded on ${dateTimeLabel(ns.at)}${who}${note}. `
        + `${plural(ns.held, 'record', 'records')} on hold until it comes or Finance releases `
        + `${ns.held === 1 ? 'it' : 'them'}.`;
    }
    return `${plural(c.policies ?? 0, 'policy', 'policies')}, no statement uploaded yet.`;
  }
  if (c.state === 'UNKNOWN') {
    return 'The policy file for this month is not consolidated yet, so Concord '
      + 'cannot tell whether a statement is awaited.';
  }
  return 'No policy this month and no statement, so nothing is awaited.';
}

/** "Sep 2026" for a YYYY-MM month. */
export function monthShort(month: string): string {
  return monthLabel(month + '-01');
}

/** The line under the grid for insurers left out. */
export function othersLine(n: number): string {
  if (n <= 0) return '';
  return `${plural(n, 'other insurer', 'other insurers')} in the master had no `
    + 'policy and no statement in these months.';
}
