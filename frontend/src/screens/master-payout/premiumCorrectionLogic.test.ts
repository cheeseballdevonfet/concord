import { describe, expect, it } from 'vitest';
import type { PremiumCorrectionOutlook } from '../../api/types';
import { amountError, changedFigures } from './premiumCorrectionLogic';

const OUT: PremiumCorrectionOutlook = {
  can_correct: true, blocked: null, net_premium: '30000.00', od_amount: '4420.28',
};

describe('PREM-FIX-SCREEN: the typed amount', () => {
  it('must be a plain amount', () => {
    expect(amountError('')).toBe('Enter the amount.');
    expect(amountError('abc')).toMatch(/plain amount/);
    expect(amountError('-5')).toMatch(/plain amount/);
    expect(amountError('1.234')).toMatch(/plain amount/);
  });
  it('accepts whole and two-decimal amounts, with grouping commas', () => {
    expect(amountError('25000')).toBeNull();
    expect(amountError('25,000.50')).toBeNull();
  });
});

describe('PREM-FIX-SCREEN: what is sent', () => {
  it('sends only the figures that changed', () => {
    expect(changedFigures(OUT, '25000', '4420.28')).toEqual({ net_premium: '25000' });
    expect(changedFigures(OUT, '30000.00', '3416.10')).toEqual({ od_amount: '3416.10' });
    expect(changedFigures(OUT, '30,000', '')).toEqual({});
  });
  it('sends an OD where none is stored', () => {
    expect(changedFigures({ ...OUT, od_amount: null }, '30000', '3416.1'))
      .toEqual({ od_amount: '3416.1' });
  });
});
