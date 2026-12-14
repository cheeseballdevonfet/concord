// VOLUME-GRIDS-1: the small pure rules of the Volume Slabs screen. Nothing
// here decides a slab - the server does. This is wording, tone and the one
// client-side check on a typed value.
import type { Condition, ConditionStatus, PartnerMonth, Setting, SlabLine } from './volumeSlabsClient';

export type Tone = 'ok' | 'hold' | 'bad' | 'none';

export function conditionWords(status: ConditionStatus): string {
  switch (status) {
    case 'MET': return 'Met';
    case 'NOT_MET': return 'Not met';
    case 'LEFT_OUT': return 'Left out';
    default: return 'Cannot be checked';
  }
}

export function conditionTone(status: ConditionStatus): Tone {
  switch (status) {
    case 'MET': return 'ok';
    case 'NOT_MET': return 'bad';
    case 'LEFT_OUT': return 'none';
    default: return 'hold';
  }
}

/** A line with no slab to read the grid at is HELD - that is the loud case. */
export function lineHeld(line: SlabLine): boolean {
  return line.paid === null;
}

/** The uplift was earned but taken away (the fresh mix): worth a quiet flag. */
export function lineDropped(line: SlabLine): boolean {
  return line.paid !== null && line.earned !== null && line.paid !== line.earned;
}

export function lineTone(line: SlabLine): Tone {
  if (lineHeld(line)) return 'hold';
  if (lineDropped(line)) return 'bad';
  return line.paid === 'SLAB_NONE' ? 'none' : 'ok';
}

export function productLabel(product: string): string {
  return product.charAt(0) + product.slice(1).toLowerCase();
}

/** "2026-11-01" -> "2026-11", the value a month input holds. */
export function monthValue(iso: string): string {
  return iso.slice(0, 7);
}

/** A month input's "2026-11" -> "2026-11-01"; null when it is not a month. */
export function monthIso(value: string): string | null {
  return /^\d{4}-(0[1-9]|1[0-2])$/.test(value) ? value + '-01' : null;
}

/** The typed value as the server will accept it, or the words to show. A
 *  slab floor is above 0; a share is 0 to 100; at most four decimals. */
export function checkValue(setting: Setting, raw: string): { ok: true; value: string } | { ok: false; error: string } {
  const text = raw.replace(/,/g, '').trim();
  if (text === '') return { ok: false, error: 'Enter a value.' };
  if (!/^\d+(\.\d{1,4})?$/.test(text)) {
    return { ok: false, error: 'Enter a number, at most four decimals.' };
  }
  const n = Number(text);
  if (setting.unit === 'percent') {
    if (n > 100) return { ok: false, error: 'A percent is at most 100.' };
  } else if (n === 0) {
    return { ok: false, error: 'A slab floor is above 0.' };
  }
  return { ok: true, value: text };
}

export function settingsMissing(settings: Setting[]): Setting[] {
  return settings.filter((s) => s.value === null);
}

export function heldCount(partners: PartnerMonth[]): number {
  return partners.reduce((sum, p) => sum + p.lines_held, 0);
}

export function conditionsHeld(conditions: Condition[]): boolean {
  return conditions.some((c) => c.status === 'UNKNOWN' || c.status === 'NOT_MET');
}
