import { describe, expect, it } from 'vitest';
import {
  DASH, MINUS, dateTimeFull, dateTimeLabel, dateTimeShort, formatCompactINR,
  indiaDate, indiaTime,
} from './format';

// formatCompactINR is the Dashboard's tile/axis money formatter (Indian scale).
// A null / unparseable value must be a dash - never a fabricated 0 (NO SILENT
// WRONG PAYOUT). Full paise stay on the detail surfaces (formatMoney), tested
// only for the abbreviation boundaries here. R is the rupee glyph built from its
// code point so this source stays ASCII (preship gate); the output carries it.
const R = String.fromCharCode(0x20b9);

describe('formatCompactINR', () => {
  it('abbreviates crores to 2dp', () => {
    expect(formatCompactINR('16608050')).toBe(R + '1.66 Cr');
    expect(formatCompactINR('10000000')).toBe(R + '1.00 Cr');
  });

  it('abbreviates lakhs to 2dp', () => {
    expect(formatCompactINR('2567000')).toBe(R + '25.67 L');
    expect(formatCompactINR('100000')).toBe(R + '1.00 L');
  });

  it('groups whole rupees below a lakh', () => {
    expect(formatCompactINR('8420')).toBe(R + '8,420');
    expect(formatCompactINR('99999')).toBe(R + '99,999');
    expect(formatCompactINR('0')).toBe(R + '0');
  });

  it('renders a negative with a true minus', () => {
    expect(formatCompactINR('-400')).toBe(MINUS + R + '400');
  });

  it('returns a dash for null / empty / unparseable (never a fake 0)', () => {
    expect(formatCompactINR(null)).toBe(DASH);
    expect(formatCompactINR('')).toBe(DASH);
    expect(formatCompactINR('n/a')).toBe(DASH);
  });
});

// UPLOAD-TIME-UTC-1: some endpoints send UTC ("Z", "+00:00"), others India
// time ("+05:30"). Every screen shows India time either way. The Reconcile
// upload list got "2026-11-20T08:17:30Z" for an upload at 13:47 IST and
// showed 08:17.
describe('server times read as India time', () => {
  it('converts a UTC stamp', () => {
    expect(dateTimeShort('2026-11-20T08:17:30Z')).toBe('20 Nov, 13:47');
    expect(dateTimeShort('2026-11-20T08:17:30.123456+00:00')).toBe('20 Nov, 13:47');
  });

  it('leaves a stamp already in India time as it is', () => {
    expect(dateTimeShort('2026-11-20T13:47:30+05:30')).toBe('20 Nov, 13:47');
    expect(dateTimeShort('2026-11-20T13:47:30.5+0530')).toBe('20 Nov, 13:47');
  });

  it('converts any other offset', () => {
    expect(dateTimeShort('2026-11-20T03:17:00-05:00')).toBe('20 Nov, 13:47');
  });

  it('moves the date when India is past midnight', () => {
    expect(dateTimeShort('2026-11-20T18:30:00Z')).toBe('21 Nov, 00:00');
    expect(dateTimeShort('2026-11-20T20:00:00Z')).toBe('21 Nov, 01:30');
    expect(dateTimeLabel('2026-11-20T20:00:00Z')).toBe('21 Nov 2026');
    expect(dateTimeFull('2026-12-31T19:00:00Z')).toBe('01 Jan 2027, 00:30');
    expect(indiaDate('2026-11-20T18:30:00Z')).toBe('2026-11-21');
    expect(indiaDate('2026-11-20T18:29:59Z')).toBe('2026-11-20');
  });

  it('keeps a stamp with no offset, a bare date and other text as written', () => {
    expect(dateTimeShort('2026-07-07T12:14:00')).toBe('07 Jul, 12:14');
    expect(dateTimeFull('2026-07-07T12:14:00')).toBe('07 Jul 2026, 12:14');
    expect(dateTimeShort('2026-07-07')).toBe('07 Jul');
    expect(dateTimeLabel('2026-07-07')).toBe('07 Jul 2026');
    expect(dateTimeFull('2026-07-07')).toBe('07 Jul 2026');
    expect(indiaTime('not a date')).toBe('not a date');
    expect(dateTimeShort('not a date')).toBe('not a date');
  });
});
