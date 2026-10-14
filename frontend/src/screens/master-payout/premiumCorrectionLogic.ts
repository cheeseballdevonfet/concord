// PREM-FIX-SCREEN - the pure half of the "Correct premium" dialog. The
// server validates again and decides whether the correction is allowed; this
// only checks what was typed and works out which figures changed.
import type { PremiumCorrectionOutlook } from '../../api/types';

/** null when the typed amount will be accepted, else the line under it. */
export function amountError(raw: string): string | null {
  const text = raw.trim().replace(/,/g, '');
  if (text === '') return 'Enter the amount.';
  if (!/^[0-9]+(\.[0-9]{1,2})?$/.test(text)) {
    return 'A plain amount, for example 25000 or 25000.50.';
  }
  return null;
}

/** The figures that differ from what is stored, as the server takes them
 *  (commas dropped). An empty OD field means "leave the OD as it is". */
export function changedFigures(
  outlook: PremiumCorrectionOutlook, net: string, od: string,
): { net_premium?: string; od_amount?: string } {
  const out: { net_premium?: string; od_amount?: string } = {};
  const n = net.trim().replace(/,/g, '');
  if (n !== '' && !sameAmount(n, outlook.net_premium)) out.net_premium = n;
  const o = od.trim().replace(/,/g, '');
  if (o !== '' && !sameAmount(o, outlook.od_amount)) out.od_amount = o;
  return out;
}

function sameAmount(typed: string, stored: string | null): boolean {
  if (stored === null) return false;
  return Number(typed).toFixed(2) === Number(stored).toFixed(2);
}
