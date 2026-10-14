// HOLD-CONFIRM-1 - the pure half of the "Confirm nil" / "Pay on this OD"
// dialog in the record drawer.
//
// The SERVER decides what a held record can be confirmed as and who may do
// it (core/hold_confirm.py), and writes every word of the option. This
// module only cleans and checks the reason before it is sent, and works out
// which options are still on offer - it never decides that a hold can be
// cleared.
import type { HoldConfirmOption, HoldConfirmOutlook } from '../../api/types';

/** Whitespace collapsed, as the server reads it. */
export function cleanReason(raw: string): string {
  return raw.split(/\s+/).filter(Boolean).join(' ');
}

/** null when the reason will be accepted, else the line under the field. */
export function reasonError(raw: string, min: number, max: number): string | null {
  const text = cleanReason(raw);
  if (text.length === 0) return 'Give the reason - who decided it and where it is written.';
  if (text.length < min) return `A little more - at least ${min} characters.`;
  if (text.length > max) return `Keep it to ${max} characters.`;
  return null;
}

/** The options still on offer: the server's list, less what was confirmed
 *  in this drawer since the payload was read. */
export function openOptions(
  outlook: HoldConfirmOutlook | null | undefined, done: string[],
): HoldConfirmOption[] {
  if (!outlook || !outlook.can_confirm) return [];
  return outlook.options.filter((o) => done.indexOf(o.kind) === -1);
}

/** The "already confirmed" lines: the server's, plus this drawer's own. */
export function recordedLines(
  outlook: HoldConfirmOutlook | null | undefined, doneMessage: string | null,
): string[] {
  const lines = (outlook?.recorded ?? []).slice();
  if (doneMessage) lines.push(doneMessage);
  return lines;
}

/** MY-1: null when the typed term will be accepted, else the line under the
 *  field. Whole years only, within the server's range - the server checks
 *  again and also against the file's PT. */
export function termError(raw: string, min: number, max: number): string | null {
  const text = raw.trim();
  if (text === '') return 'Give the policy term in years.';
  if (!/^[0-9]+$/.test(text)) return 'Whole years only, for example 3.';
  const n = Number(text);
  if (n < min || n > max) return `Between ${min} and ${max} years.`;
  return null;
}
