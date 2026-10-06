// UPLOAD-MONTH-GUARD-1 - the pure wording of ingestion.month_check.
//
// The SERVER counted how a batch's dated rows sit against the month it was
// uploaded for, and it HOLDS every row issued after that month ended. This
// module only WORDS those numbers into the one banner the screen shows - it
// never re-reads a date and never decides what is held.
//
// Why a banner at all: the row reasons already say it, 300 times. The person
// needs to be told ONCE, at the top, that the file is in the wrong month and
// where to put it (2026-10-06: an August file loaded into July).
import type { MonthCheck } from '../../api/types';
import { cycleLabelLong } from '../../lib/cycles';

export interface MonthWarning {
  /** 'bad' = the file is in the wrong month; 'hold' = a person decides. */
  tone: 'bad' | 'hold';
  title: string;
  text: string;
}

function rowsWord(n: number): string {
  return n === 1 ? '1 row' : `${n} rows`;
}

function monthLabel(firstOfMonth: string): string {
  return cycleLabelLong(firstOfMonth.slice(0, 7));
}

export function monthWarning(
  check: MonthCheck | null | undefined, cycleMonth: string,
): MonthWarning | null {
  if (!check) return null;
  const theirs = monthLabel(cycleMonth);
  const dated = check.in_month + check.earlier + check.later;

  if (check.later > 0) {
    const title = `${check.later} of ${rowsWord(dated)} with a date `
      + `${check.later === 1 ? 'was' : 'were'} issued after ${theirs} ended `
      + '- held, not loaded';
    const months = check.later_months
      .map((m) => `${monthLabel(m.month)}: ${rowsWord(m.rows)}`)
      .join(', ');
    const several = check.later_months.length > 1;
    // MOST of the file is dated later: the file is in the wrong month, and
    // it is the file of the month most of those rows are dated in.
    if (check.later * 2 > dated) {
      const most = check.later_months.reduce(
        (a, b) => (b.rows > a.rows ? b : a), check.later_months[0]);
      const right = monthLabel(most.month);
      return {
        tone: 'bad',
        title,
        text: `This looks like ${right}'s file`
          + (several ? ` (${months})` : '')
          + `. Choose ${right} at the top of the screen and upload it there.`,
      };
    }
    // A FEW stray rows: the file is in its month, these rows are not (the
    // real August file carries six rows dated 1 September).
    return {
      tone: 'hold',
      title,
      text: 'The rest of the file is in its month. If these dates are right, '
        + (several
          ? `load those rows with their own months' files (${months}); `
          : `load those rows with ${monthLabel(check.later_months[0].month)}`
            + "'s file; ")
        + 'if a date is wrong, correct it in the file and upload again.',
    };
  }

  if (check.in_month === 0 && check.earlier > 0) {
    return {
      tone: 'hold',
      title: `No policy in this file was issued in ${theirs}`,
      text: `All ${rowsWord(check.earlier)} with a date are from earlier `
        + `months. If this is late business for ${theirs}, carry on. If the `
        + 'file belongs to another month, do not consolidate - choose that '
        + 'month at the top of the screen and upload it there.',
    };
  }
  return null;
}

/** The message at the TOP of the screen right after an upload, when the
 * file itself is in the wrong month - or null, and the usual staged-counts
 * message stands. A few stray rows do not take over that message; the
 * banner on the batch says them. */
export function wrongMonthFlash(
  check: MonthCheck | null | undefined, cycleMonth: string,
  filename: string,
): string | null {
  const w = monthWarning(check, cycleMonth);
  if (!w || w.tone !== 'bad') return null;
  return `${filename || 'The workbook'} is in the wrong month: ${w.title}. `
    + w.text;
}
