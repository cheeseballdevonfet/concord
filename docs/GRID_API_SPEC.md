# Concord Grid API - spec for the Beyond platform

One page for the developer who calls it. Built 2026-12-14 (GRID-API-1).
The same lists are live on the Grid API screen, "How to call it" tab.

## The call

```
POST https://<concord-host>/api/quote/estimate/
X-API-Key: <key>            (or  Authorization: Bearer <key>)
Content-Type: application/json
```

- Server to server only. Never put the key in a browser or an app.
- One quote per call, or up to 50: `{"quotes": [ {...}, {...} ]}` returns
  `{"results": [ ... ]}` in the same order.
- Do not send the customer's name, mobile, email, date of birth or PAN.
  Concord does not need them and ignores them.
- The key is made on the Grid API screen (Admin), shown once, and handed
  over directly. Each key has a calls-a-minute limit (default 120).

## Fields

| Field | Type | Needed | What it is |
|-------|------|--------|------------|
| `partner_code` | text | Always | The partner's code, as in Concord's partner list (your `saas_short_code`) |
| `product` | text | Always | `HEALTH`, `MOTOR`, `LIFE`, `SME` or `TRAVEL` |
| `insurer` | text | Always | The insurer's name. A spelling Concord does not know is refused, not guessed |
| `business_type` | text | Always | `FRESH`, `RENEWAL` or `PORTABILITY` |
| `net_premium` | number | Always | Premium before GST |
| `ref` | text | - | Your own reference (the lead code). Sent back as is |
| `policy_date` | date | - | `YYYY-MM-DD`. Picks the grid in force. Blank = today |
| `sum_insured` | number | Health | Rates change at 10 lakh |
| `plan_name` | text | Health, Life | Some insurers pay by plan |
| `insured_age` | whole number | Health | Some insurers pay by age band |
| `policy_term_years` | whole number | Health multi-year | Paid once for 2+ years: priced on premium / term |
| `segment` | text | Health | Send `Health - PA` for personal accident |
| `vehicle_type` | text | Motor | `PVT_4W`, `PVT_2W`, `CV_GCV`, `CV_PCV` (your `Four Wheeler`, `Two Wheeler`, `Goods Carrying Vehicle`, `Passenger Carrying Vehicle` are accepted) |
| `policy_type` | text | Motor | `COMPREHENSIVE`, `OD`, `TP`, `BUNDLE` (your `comprehensive`, `od_only`, `tp_only` are accepted) |
| `od_premium` | number | Motor, cars | A private car OD, bundle or comprehensive policy pays on the OD premium |
| `tp_premium` | number | - | Motor: the third-party premium |
| `passengers` | whole number | Motor PCV | Seating capacity |
| `premium_paying_term` | whole number | Life | Life rates go by PPT |
| `premium_gst` | number | SME | GST on the premium, where the grid needs it |

## The three answers

**OK (HTTP 200)** - priced. Show it labelled "Estimated".

```json
{
  "status": "OK", "estimated": true, "ref": "HE00003-CUS2917-XLNC-NB",
  "partner_code": "XLNC", "product": "HEALTH",
  "insurer": "Niva Bupa Health Insurance Company Limited",
  "business_type": "FRESH", "as_of": "2026-12-14",
  "rate_pct": "18.00",
  "base": {"field": "net_premium", "amount": "19316.21"},
  "commission": {"before_gst": "2946.54", "gst": "530.38",
                 "with_gst": "3476.92", "tds": "58.93",
                 "net_payable": "3417.99"},
  "gst_pct": "18.00", "tds_pct": "2.00",
  "grid": {"slab": "TYPE_2", "effective_month": "2026-07-01"},
  "zero_rate": false, "multi_year": null, "warnings": []
}
```

**NOT_AVAILABLE (HTTP 200)** - readable, but Concord will not price it.
Show no figure.

```json
{
  "status": "NOT_AVAILABLE", "ref": null,
  "reason_code": "OD_PREMIUM_NEEDED",
  "reason": "This motor policy pays on the OD premium: send od_premium.",
  "fields_not_sent": ["od_premium"], "warnings": []
}
```

**INVALID (HTTP 400)** - the request cannot be read.

```json
{"status": "INVALID", "ref": null,
 "errors": {"net_premium": "Must be a number."}, "warnings": []}
```

Also: `401` for a missing or wrong key, `429` when the key's calls a
minute are used up (`Retry-After` says when), `400` with `detail` for a
body that is not a JSON object or a batch over 50.

## Reason codes

| Code | Meaning |
|------|---------|
| `PRODUCT_NOT_COVERED` | Concord has no grid for this product (Pocket today) |
| `PARTNER_UNKNOWN` | The partner code is not in Concord, or two partners share it |
| `PARTNER_NOT_PAYABLE` | The partner is not paid commission (in-house) |
| `INSURER_UNKNOWN` | The insurer spelling is not known. Fixed by adding an alias in Concord |
| `BUSINESS_TYPE_UNKNOWN` | Not `FRESH`, `RENEWAL` or `PORTABILITY` |
| `ZERO_PREMIUM` | Net premium is zero |
| `OD_PREMIUM_NEEDED` | A car OD / comprehensive quote without `od_premium` |
| `OD_ABOVE_NET` | `od_premium` is more than `net_premium` |
| `MOTOR_DETAILS_NEEDED` | Vehicle type or policy type missing or not known |
| `MULTI_YEAR_TERM_NEEDED` | A multi-year quote without `policy_term_years` |
| `MULTI_YEAR_TERM_OUT_OF_RANGE` | Term not 2 to 10 years |
| `RENEWAL_ON_HOLD` | The partner's renewals are on hold |
| `PERSONAL_ACCIDENT` | A personal accident quote: send segment `Health - PA` |
| `NO_GRID_FOR_DATE` | No grid in force on that date |
| `PARTNER_SLAB_MISSING` | The partner has no grid assigned for that date |
| `NOT_IN_GRID` | No rate for this insurer and these details |
| `DETAIL_NEEDED` | A field the grid needs is missing (see `fields_not_sent`) |
| `NO_SINGLE_RATE` | More than one rate fits. Concord does not pick one |
| `HELD_BY_RULE`, `CONFIG_MISSING`, `NOT_PRICEABLE`, `ERROR` | Concord's side. Show no figure |

## What the figure is

The estimate comes from the same engine as Concord's monthly payout run:
`base x rate% / (1 + GST%)` is the commission before GST; GST is added;
TDS is taken on the commission before GST. A quote writes nothing in
Concord. The final payout can still differ: the monthly run also checks
the insurer's statement, cancellations and renewal holds.
