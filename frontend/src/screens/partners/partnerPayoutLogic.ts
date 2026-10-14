// PARTNER-PAY-EDIT - the pure half of "Edit payout details" on the partner
// drawer. The server (partners.update_partner_commercials) validates again,
// audits every real change and returns the recompute warning; this only
// works out which of the money fields the form actually changed.
import type { PartnerDetail, PartnerType, TdsBasis } from '../../api/types';

export interface PayoutForm {
  partnerType: PartnerType;
  gstRegistered: boolean;
  tdsBasis: TdsBasis;
}

export interface PayoutChanges {
  partner_type?: PartnerType;
  gst_registered?: boolean;
  tds_basis?: TdsBasis;
}

/** The form as it opens: the partner's values as stored. */
export function formFrom(detail: PartnerDetail): PayoutForm {
  return {
    partnerType: detail.partner_type,
    gstRegistered: detail.gst_registered,
    tdsBasis: detail.tds_basis,
  };
}

/** Only the fields that differ from what is stored - a field left as it was
 *  is not sent, so the audit row names only what really moved. */
export function changedPayout(detail: PartnerDetail, form: PayoutForm): PayoutChanges {
  const out: PayoutChanges = {};
  if (form.partnerType !== detail.partner_type) out.partner_type = form.partnerType;
  if (form.gstRegistered !== detail.gst_registered) out.gst_registered = form.gstRegistered;
  if (form.tdsBasis !== detail.tds_basis) out.tds_basis = form.tdsBasis;
  return out;
}
