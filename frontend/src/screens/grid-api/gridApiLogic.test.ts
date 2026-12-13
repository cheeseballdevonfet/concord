import { describe, expect, it } from 'vitest';
import {
  EMPTY_FORM, SAMPLES, applySample, buildRequest, curlFor, isoDay,
  leadOutcome, publicAnswer,
} from './gridApiLogic';
import type { QuoteAnswer } from './gridApiClient';

describe('buildRequest', () => {
  it('sends only filled inputs, and only the ones the product shows', () => {
    const body = buildRequest({
      ...EMPTY_FORM, partner_code: ' XLNC ', product: 'HEALTH',
      insurer: 'Acme', net_premium: '19316.21', sum_insured: '1000000',
      vehicle_type: 'PVT_4W', od_premium: '500',
    });
    expect(body).toEqual({
      partner_code: 'XLNC', product: 'HEALTH', insurer: 'Acme',
      business_type: 'FRESH', net_premium: '19316.21',
      sum_insured: '1000000',
    });
  });

  it('keeps money as text and sends whole numbers as numbers', () => {
    const body = buildRequest({
      ...EMPTY_FORM, product: 'MOTOR', net_premium: '14250.50',
      od_premium: '9800', passengers: '7',
    });
    expect(body.net_premium).toBe('14250.50');
    expect(body.od_premium).toBe('9800');
    expect(body.passengers).toBe(7);
  });

  it('passes a mistyped whole number through for the server to refuse', () => {
    const body = buildRequest({ ...EMPTY_FORM, insured_age: 'forty' });
    expect(body.insured_age).toBe('forty');
  });
});

describe('samples', () => {
  it('a sample replaces the quote but keeps the partner and the date', () => {
    const form = applySample(
      { ...EMPTY_FORM, partner_code: 'XLNC', policy_date: '2026-12-14',
        plan_name: 'left over' },
      SAMPLES[2]);
    expect(form.partner_code).toBe('XLNC');
    expect(form.policy_date).toBe('2026-12-14');
    expect(form.plan_name).toBe('');
    expect(form.product).toBe('MOTOR');
    expect(form.od_premium).toBe('9800');
  });
});

describe('what the caller sees', () => {
  const answer: QuoteAnswer = {
    status: 'NOT_AVAILABLE', ref: null, warnings: [],
    reason_code: 'INSURER_UNKNOWN', reason: 'Not on the list.',
    detail: 'internal words',
  };

  it('the public answer drops the staff-only detail', () => {
    expect(publicAnswer(answer)).not.toHaveProperty('detail');
    expect(answer.detail).toBe('internal words');
  });

  it('the curl line never carries a real key', () => {
    const line = curlFor('https://concord.example', { partner_code: 'XLNC' });
    expect(line).toContain('https://concord.example/api/quote/estimate/');
    expect(line).toContain('X-API-Key: YOUR_KEY');
    expect(line).toContain('{"partner_code":"XLNC"}');
  });

  it('a lead outcome is the rate, the reason, or not ready', () => {
    expect(leadOutcome(null)).toEqual({ tone: 'none', text: 'No plan picked yet' });
    expect(leadOutcome({ status: 'OK', ref: null, warnings: [], rate_pct: '18.00' }))
      .toEqual({ tone: 'ok', text: '18.00%' });
    expect(leadOutcome(answer)).toEqual({ tone: 'hold', text: 'Not on the list.' });
    expect(leadOutcome({ status: 'INVALID', ref: null, warnings: [],
      errors: { net_premium: 'Must be a number.' } }).text)
      .toBe('Unreadable: net_premium');
  });
});

describe('isoDay', () => {
  it('is the local calendar day, counted back across a month end', () => {
    const today = new Date(2026, 11, 3, 23, 30);
    expect(isoDay(today)).toBe('2026-12-03');
    expect(isoDay(today, 6)).toBe('2026-11-27');
  });
});
