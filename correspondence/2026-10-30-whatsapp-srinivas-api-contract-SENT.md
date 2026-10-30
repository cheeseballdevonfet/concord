# WhatsApp to Srinivas - the four APIs, what Concord needs - SENT

> **STATUS: SENT by Tanish on WhatsApp, to Srinivas, 2026-10-30 (in chat:
> "sent both messages"). The platform sent nothing (seam (b)).** The list is the API contract of
> `docs/BRD_PARTNER_INTEGRATION_FEASIBILITY.md`. That report is internal: it
> carries the legal flag and the cost, and neither is in this message. The
> message promises no date and no build.
>
> This carries the API asks of the earlier api-inputs draft (fields, date,
> connection, changes). That draft never went out (Tanish, 2026-10-30) and
> is now `2026-10-30-whatsapp-pooja-followups-SENT.md`, Pooja's items only.
>
> **ask_check, run 2026-10-30: 3 asks vs 491 recorded answers - no ask
> matched a recorded answer (exit 0).**

## The message (copy from the next line to the end)

Hi Srinivas, here is what Concord needs from the four APIs.

All four: same format as /api/vendors/list, with an API key, an updated_since filter, dates as YYYY-MM-DD and amounts as plain numbers.

Policy (Leads): lead_id (must never change), policy_no, status, insurer_id, product_id, partner_code, rm_code, segment, plan_type, vehicle_type, net_premium, od_amount, tp_amount, gst_amount, sum_insured, ppt, customer_age, customer_name, issue_date, start_date, end_date, updated_at

Product: insurer_id, insurer_name, product_id, product_name, segment, active

Employee: employee_code, name, mobile, partner_code, reports_to_code, posp_id if licensed, active

Partner / POSP: what /api/vendors/list sends today, plus pan, gstin, address

Concord does not need customer email or mobile, so please leave them out.

The partner API answers without a login today, so please add the key before PAN goes on it.

**1. Fields:** can all of these be sent? If any cannot, which ones?

**2. Changes:** which status values are there, and how does a cancellation or a changed policy show?

**3. Timing:** when can we get the first test link?
