import { describe, expect, it } from 'vitest';
import type { PartnerDetail } from '../../api/types';
import { changedPayout, formFrom } from './partnerPayoutLogic';

const DETAIL = {
  partner_type: 'TYPE_1', gst_registered: true, tds_basis: 'ORGANISATION',
} as PartnerDetail;

describe('PARTNER-PAY-EDIT: what is sent', () => {
  it('opens on the stored values and sends nothing when nothing moved', () => {
    expect(changedPayout(DETAIL, formFrom(DETAIL))).toEqual({});
  });
  it('sends only the fields that changed', () => {
    const form = { ...formFrom(DETAIL), gstRegistered: false };
    expect(changedPayout(DETAIL, form)).toEqual({ gst_registered: false });
    expect(changedPayout(DETAIL, { ...formFrom(DETAIL), tdsBasis: 'INDIVIDUAL' }))
      .toEqual({ tds_basis: 'INDIVIDUAL' });
    expect(changedPayout(DETAIL, { ...formFrom(DETAIL), partnerType: 'TYPE_2' }))
      .toEqual({ partner_type: 'TYPE_2' });
  });
});
