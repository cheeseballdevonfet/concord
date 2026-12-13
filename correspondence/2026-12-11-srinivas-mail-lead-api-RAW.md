# Srinivas, mail - the Beyond lead API and product API

Source: one email screenshot, transcribed by Claude on 2026-12-14, shared
by Tanish ("heres the apis"). Thread: Request to Share Grid API for Beyond
Platform - Online Retail Journey. From Srinivas Mahindrakar, Fri
2026-12-11 11:52, to Tanish's mailbox, Pooja, Tanish, Rashi, Deepak.
Nothing was sent by the platform.

**The bearer token in the mail is NOT transcribed.** It is a live secret.
It is kept outside the repo history, in the gitignored file
`client_data/beyond_api_token.txt` (local) and belongs in the
`BEYOND_API_TOKEN` environment variable on a server.

## The mail

> Hello Tanish,
>
> Please find the lead API, in this you will get all lead and Products
>
> curl --location 'https://www.insurance.beyondsure.in/api/products?category=life&page=1' \
> --header 'Authorization: Bearer [REDACTED]'
>
> curl --location 'https://www.insurance.beyondsure.in/api/leads?from=2025-10-01&upto=2026-12-11&page=3' \
> --header 'Authorization: Bearer [REDACTED]'

## Read (Claude, 2026-12-14) - checked first-hand, both calls answer 200

- This is the reverse of what the thread asked for: Pooja (2026-12-03)
  asked us to share the Grid API FROM Concord. Srinivas sent Beyond's own
  two read APIs instead, so we can see what a lead and a product look like.
  It answers our field question by example.
- `GET /api/products?category=<life|health|motor>&page=N`: 15 a page.
  Fields: product_name, sub_product_name, company_name, product_type,
  insurer {id, name, short_name}, product_type_details {name,
  product_code}.
- `GET /api/leads?from=&upto=&page=N`: 15 a page, date-filtered (checked:
  one day returns that day's leads only). Fields used by Concord:
  unique_code, saas_short_code (the partner code), product_category,
  plan_name, net_premium, sum_insured, insurer {name, short_name} (null
  until a plan is picked), product_type {name, product_code}, lead_status,
  created_at. It also carries customer name, contact, email, date of birth
  and PAN: Concord reads none of them into a screen, a log or the database.
- NOT in the lead API: the OD premium, the premium paying term, a port
  flag, an explicit business type. The lead code mostly ends `-NB`; other
  endings were seen (`NBM`, `TP`, `PO`, `RN02`, and random three-letter
  ones). Concord maps `NB` to fresh and `RN` to renewal and guesses
  nothing else.

## What was built on it

GRID-API-1, the same day: `docs/GRID_API_1_BUILD_PLAN.md`,
`docs/GRID_API_SPEC.md`. The lead API feeds the staff-only "Beyond leads"
check on the Grid API screen (`core.beyond_leads`), read-only.

## Measured on live leads, 2026-12-14 (aggregates only, nothing stored)

1,200 leads (2026-10-01 to 2026-12-14, the newest 80 pages). 830 had no
plan picked. Of the 370 with a plan: 156 priced, 214 not available, 0
errors. The 214: Pocket product 93 (no grid); partner SIBL 44 (in-house,
D-04); partner code not in Concord 31 (AGS 15, MIGHTY 3, HOOG 3, SHUBHAM
3, EASY 2, TEST 2, INSJITO 2, DHRITI 1); OD premium not in the lead API
18; business type not readable from the code 12; insurer spelling not
known 10 (IndusInd General Insurance Company Limited 5, Niva Bupa Health
Insurance Co Ltd 4, Aditya Birla Health Insurance Co Ltd 1); motor detail
missing 6.

Measured again the same day, after the local partner sync (23 partners
from the vendor API) and three insurer aliases: 1,200 leads, 370 with a
plan, 182 priced, 188 not available, 0 errors. The 188: Pocket 93; SIBL
44; OD premium 23; business type 14; motor or SME detail 12; partner code
INSJITO 2 (the vendor list gives Insurance JITO the code VICTRY).
