# Partner Integration BRD - feasibility

Date: 2026-10-30. Checked against Concord's code on main at ff1cc16.
The BRD as received: `correspondence/2026-10-30-brd-partner-integration-RECEIVED.md`.
Nothing is built yet.

## The answer

Most of it can be built, and Concord's calculation does not need to change.

- **Build once their APIs exist:** the policy feed, product list, employee
  list, PAN through the partner API, RM columns in MIS.
- **Can be built, but do not start until gates 1 and 2 below are settled:**
  the 20 to 50 level commission split.
- **Not Concord's work:** the booking API change, the dropdowns on the
  partner's site.
- **Leave for later:** SSO.

## Four things to settle first

1. **Legal - the biggest risk.** Section 40 of the Insurance Act lets
   commission go only to agents and intermediaries. Section 42A bars
   multilevel marketing schemes, and defines them as soliciting through
   persons not authorised, paid or not, including enrolling people into a
   multilevel chain. Commission flowing up 20 to 50 levels sits close to
   that line if any level is not licensed. The licence at risk is
   Shrigoda's. We need a written yes from Shrigoda's compliance officer.
   This is a flag, not legal advice. A 2025 amending Act exists; whether
   it changed these sections is not confirmed here.
2. **Who pays the levels?** The BRD says "automating multi-level
   commission payouts" but not who pays. If the partner pays, Concord
   works out the split and shows it. If BeyondSure pays, every person
   needs PAN, TDS, a payout document and a payment record.
   Recommendation: the partner pays.
3. **Cost.** BRD 9.3 says leadership agrees the cost before work starts.
   None of this is in Phase 1: partner self-service is Phase 2, API
   integration is Future scope (PROPOSAL section 2).
4. **Who builds what.** The BRD does not say, and "core system" is not
   defined. This report reads it as BeyondSure's portal (Srinivas's team),
   and "Excellence" as XLNC. "Tanish Insurance portal" in section 3 looks
   like a transcription slip. Please confirm.

## Item by item

| BRD | Item | Who builds | Fit with Concord | Verdict |
|---|---|---|---|---|
| 2.1 | Employee master | IT; Concord keeps a synced copy | New table. Same pattern as the partner sync | Build after the API |
| 2.2 | Reporting lines, My Teams | IT supplies; Concord stores and shows | New. Needs a dated history, see below | After gates 1, 2 |
| 3 | Booking API parameters, RM tagging | IT and partner | Not Concord. We read the result in the feed | Not ours |
| 4.1 | Product catalog | IT exposes; Concord syncs | Concord has no product table today: free text plus an 886-line name map | Build, with IDs |
| 5.1 | Levels per product (10, 20, 50) | Concord partner portal | First partner-side settings. The portal today only reads, plus tickets | After gates 1, 2 |
| 5.2 | Auto-fill, drag-fill | Concord | Screen work, part of 5.1 | After gates 1, 2 |
| 5.3 | Clone, company default | Concord | Simple | After gates 1, 2 |
| 6.1 | Product rule, then company rule | Concord | Simple. Neither found = hold | After gates 1, 2 |
| 6.2 | Cap alert, margin flag | Concord | The cap is not one number, see below | Build, changed |
| 7.1 | RM columns in MIS | Concord | Policy has no RM field today. New field, then every report and export | Build after the feed |
| 8.1 | Employee API | IT | Concord reads it | Needed |
| 8.2 | Product API | IT | Concord reads it | Needed |
| 8.3 | Leads API | IT | This is the live policy feed: the largest piece on our side | Build after the API |
| 8.4 | Partner / PSP API | IT | Partner sync exists. It reads no PAN or address yet | Build after the API |
| 9.1 | SSO | Partner and Concord | None today, password login only | Later |
| 9.2 | Concord look | Concord | Mockup route: spec, Claude Design, sign-off, build | Yes |
| 9.3 | Cost | Leadership | - | Gate 3 |

The estimated commission on the partner portal (D-89) is not in the BRD
but belongs here. It can run on the figures from each calculation until
the feed arrives.

## Workload we can take off them

| The BRD asks | We ask instead | They save | Why it is more accurate |
|---|---|---|---|
| Keep product names spelled the same in every system | Send `insurer_id` and `product_id` from one catalog | No name matching, ever | An ID cannot be misspelled. An unknown ID holds |
| Mandatory RM mobile on every employee and booking | Use the RM code already in their data ("Name (CODE)"). Mobile is only a cross-check | No mobile backfill for Concord | A number gets reused or shared. A code does not. A mismatch holds |
| Partner sets a % per level, under a rate it cannot easily see | Partner enters each level's share of its commission, adding to 100% | No rate look-ups, and no redoing it when a grid changes | It cannot go over the cap, and a rate change needs no new setup |
| A rule per product | Company default first, product rules only for exceptions | Most of the data entry | Fewer rows to get wrong |
| Track hierarchy changes themselves | Send only today's reporting line. Concord takes a dated snapshot | No history on their side | Old policies stay on the chain they sold under |
| Four separate API designs | One pattern, a copy of `/api/vendors/list` | One spec, written once | One validator for all four |
| Customer email and mobile on each record | Leave them out of Concord's feed | Less personal data to protect | Concord never uses them |
| SSO now | Normal login first, RM details through the API | The partner's team skips an SSO build for now | Fewer moving parts at launch |
| Pooja's monthly Business Closure file | After two clean months the API replaces it. Excel stays as a fallback | The monthly file, name mapping, re-uploads | No more Excel faults: cut policy numbers, wrong month, spellings |
| PAN sheet from Pooja | POSP details in the partner API | Compiling sheets by hand | One source, refreshed on each pull |

## How it fits Concord

- **The split sits after the calculation.** What BeyondSure pays the
  partner stays exactly as it is. The frozen engine is not touched.
- **The cap is not one number.** BRD 6.2 assumes one rate per product, "30%".
  Concord's rate differs by policy: sum insured, age, vehicle, category,
  OD or net. So a cap check at setup cannot be exact. Shares of the
  commission avoid the problem. If they insist on % of premium, the check
  has to run per policy at calculation, and flag each one over.
- **Rules are versioned data,** dated like the grids. A policy uses the
  rule in force on its issue date.
- **The chain is frozen on each policy.** A later team change moves no
  old money.
- **Anything missing holds, with the reason:** unknown product, RM not
  found, no rule, broken chain, a level with no licence ID.
- **Cancellations reverse the split** the same way they reverse the
  partner's commission.
- **Shadow first.** The feed runs beside Pooja's file for two months and
  the two are compared. The file retires only when they match.
- **Estimates stay apart from month-end records** and are labelled
  Estimated. The engine's calculate step writes nothing, so this works.
  Today the portal shows partners signed figures only; D-89 changes that
  on purpose, and it needs sign-off as a client-visible change.
- **Keys on every API.** The partner API answers with no login today. PAN
  must not go on an open URL.
- **Hosted has no scheduled jobs today.** Automatic pulls need one.
- **Concord has no API keys of its own.** It logs in by session only. If a
  partner system must pull FROM Concord, that is extra work, and each such
  feed counts as an external send (seam b).

## Build order

**Track A - no legal risk.**

1. Agree the API contract below with Srinivas. Nothing else starts
   without it.
2. Partner / POSP sync: PAN, GSTIN, address (clears the 16 partners).
3. Product catalog sync, IDs into Concord.
4. Policy feed in shadow mode, plus the scheduled pull.
5. Employee sync, RM on policies, RM columns in MIS.
6. Estimated commission on the portal.

**Track B - only after gates 1 and 2.**

7. Split rules: levels, shares, company default, clone.
8. Setup screen and My Teams (mockup sign-off first).
9. Split calculation, partner statement, RM and level MIS.

## Built ahead of the APIs

- **Partner sync reads address and PAN** (`core/vendor_sync.py`). PAN fills
  the day it is on the API. Address: on the 2026-10-26 pull every partner in
  Concord already has one, so it helps only new partners.
- **API checker** (`scripts/api_contract_check.py`, contract in
  `core/api_contract.py`). Run it on the first test link.
- **Product list for IT** (`scripts/product_list_export.py`, `core/product_list.py`).

Building that list showed Concord does not price every line by product.
Health and travel depend on the insurer, HDFC ERGO health excepted, so IT
needs a product ID that matters only for life, SME, motor and HDFC ERGO.

## What we need from IT: the API contract

All four APIs: an API key, the `/api/vendors/list` envelope and paging, an
`updated_since` filter, dates as YYYY-MM-DD, amounts as plain numbers.

| API | Fields Concord needs |
|---|---|
| Policy (Leads) | `lead_id` (never changes), `policy_no`, `status`, `insurer_id`, `product_id`, `partner_code`, `rm_code`, `segment`, `plan_type`, `vehicle_type`, `net_premium`, `od_amount`, `tp_amount`, `gst_amount`, `sum_insured`, `ppt`, `customer_age`, `customer_name`, `issue_date`, `start_date`, `end_date`, `updated_at` |
| Product | `insurer_id`, `insurer_name`, `product_id`, `product_name`, `segment`, `active` |
| Employee | `employee_code`, `name`, `mobile`, `partner_code`, `reports_to_code`, `posp_id` if licensed, `active` |
| Partner / POSP | what `/api/vendors/list` sends today, plus `pan`, `gstin`, `address` |

Her sample today has no OD, TP, PPT or age. This table went to Srinivas
as `correspondence/2026-10-30-whatsapp-srinivas-api-contract-SENT.md`.
