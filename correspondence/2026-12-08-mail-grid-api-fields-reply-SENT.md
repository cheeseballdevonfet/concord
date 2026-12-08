# Mail to Srinivas (reply all) - the fields the Grid API needs - SENT

> **STATUS: SENT by Tanish, 2026-12-08, on his word ("sent"). The sent mail
> itself was not seen.** Reply-all to Srinivas's mail of 2026-12-08
> 17:33 (`2026-12-08-srinivas-mail-grid-api-details-RAW.md`), who asked for
> details on our ask 1.
>
> **What each line rests on:** the fields are what the rate lookup reads,
> `backend/core/rate_resolver.py` `_raw_input` / `_POLICY_FIELDS` (insurer,
> product, plan_type -> fresh/renewal/port, sum_insured, start_date, ppt,
> net_premium, od_amount, product_attributes plan_name, insured age via
> health_age_band, vehicle_type + type_of_policy via motor_vehicle_rows);
> the partner code picks the slab (D-11). Ask 2 of the sent mail had no
> answer, so it is asked again.
>
> **ask_check:** see the stamp at the bottom.

**Subject:** Re: Request to Share Grid API for Beyond Platform - Online Retail Journey

Hi Srinivas,

Sure. Concord needs these fields with each quote:

- Partner code
- Insurer
- Product: Health, Motor, Life, SME or Travel
- Plan name
- Fresh, Renewal or Port
- Policy start date
- Net premium
- Health: sum insured, insured's age
- Motor: vehicle type, policy type (OD, TP or Package), OD premium
- Life: premium paying term

Example:
{ "partner_code": "XLNC", "insurer": "Care Health", "product": "Health", "plan_name": "Care Supreme", "business_type": "Fresh", "start_date": "2026-12-08", "net_premium": 25000, "sum_insured": 1000000, "insured_age": 42 }

Concord replies with the partner's rate (%) and amount (Rs), or "not available".

Please send what your quote screen has against this list.

**1. Partner code:** does every quote carry one?

Regards,
Tanish

---
ask_check stamp: run 2026-12-08 - 1 ask vs 507 recorded answers, no ask matched a recorded answer (exit 0). Age wording follows Pooja 2026-07-11: "the person who is insured".
