# Mail to Srinivas - why each Grid API field is needed - DRAFT

> **STATUS: DRAFT, NOT SENT.** Tanish asked for a one-line reason per field
> for Srinivas (2026-12-09), following `2026-12-08-mail-grid-api-fields-reply-SENT.md`.
>
> **What each line rests on, checked in the code 2026-12-09:** partner code
> -> slab (D-11, `partner_slabs.slab_for`); insurer / product / plan ->
> `rate_resolver` dimensions (insurer, segment, plan_name, deductible plan
> D-82); fresh / renewal / port -> `business_type` (D-26 port pays zero);
> date -> `engine.py:279` issue date, else start date, picks the grid
> version; net premium -> the base (`engine.py:11`); sum insured + age ->
> health `age_sa_band` / `health_age_band`; vehicle + policy type ->
> `motor_vehicle_rows` and the OD/TP basis (D-03); OD premium -> PVT car OD
> base (D-03); premium paying term -> life `ppt_band`; policy term ->
> `multi_year_base` (D-25, D-40). Policy term was NOT in the sent list: new.
> No asks, so ask_check has nothing to score.

**Subject:** Re: Request to Share Grid API for Beyond Platform - Online Retail Journey

Hi Srinivas,

Why each field is needed:

- Partner code: the rate depends on the partner's slab.
- Insurer: every rate grid is per insurer.
- Product: picks the grid (Health, Motor, Life, SME, Travel).
- Plan name: some plans pay a different rate, e.g. deductible plans.
- Fresh, Renewal or Port: each pays a different rate.
- Policy date: picks the grid in force on that date.
- Net premium: the amount the rate is applied to.
- Sum insured (health): health rates change by sum insured band.
- Insured's age (health): some health rates change by age band.
- Vehicle type (motor): car, two-wheeler and commercial have different rates.
- Policy type (motor): OD, TP or Package decides the rate and its base.
- OD premium (motor): car OD and Package pay on the OD premium, not net.
- Premium paying term (life): life rates change by paying term.
- Policy term in years (one more): a multi-year policy is paid per year.

Regards,
Tanish
