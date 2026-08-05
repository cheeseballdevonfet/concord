# Partner Details API - the vendor/partner master source (A-1)

Captured 2026-07-23 from a real call Tanish ran. This is the durable record of
the endpoint, its real shape, and - importantly - what it does NOT carry. No
credentials and no partner values live in this file (both are sensitive). The
raw sample lives OUT of git at
`client_data/partner_details_api_sample_2026-07-23.json` (client_data/ is
gitignored real-data, seam (c)).

## Endpoint

```
GET https://www.insurance.beyondsure.in/api/vendors/list?page=<N>
```

* **Auth:** a browser SESSION cookie pair - `XSRF-TOKEN` + `beyondsure_session`
  (Laravel). These EXPIRE; Tanish supplies a fresh pair when a pull is needed.
  Never commit the cookie values.
* **Shape:** matches the roadmap's assumed `/api/vendors/list` on-ramp - so it
  flows into `core/vendor_sync.py` (stage -> classify -> Finance/Admin commit).

## Envelope + pagination (real)

```json
{ "status": true,
  "message": "Vendor list fetched successfully",
  "response": [ {record}, ... ],
  "pagination": { "current_page": 1, "per_page": 15, "total": 72, "last_page": 5 } }
```

* The list is under **`response`** (NOT one of our provisional ENVELOPE_KEYS).
* **72 partners total, 15 per page, 5 pages.** A full load must walk `?page=1..5`.

## Record fields (18) and how they map to our Partner model

| API field | Type | Maps to Partner | Note |
|---|---|---|---|
| `short_code` | str | **partner_code** | the PRIMARY KEY Pooja is standardising on |
| `organization_name` | str | **name** | the partner/firm name (NOT the `name` field) |
| `name` | str | contact person | a human contact, not the org |
| `state` | str | **state_code** (via name->GST-code map) | partner state - feeds place-of-supply / IGST |
| `email` | str | email | |
| `mobile` | str | (contact) | |
| `address` | str | (contact) | |
| `sales_manager` | str | rm / relationship manager | |
| `business_category` | str | -- | CRM TIER (values seen: Silver / Gold) - NOT the Regular/SAAS partner type, NOT the 70/85 slab. Do not confuse. |
| `posp_count` | int | -- | number of POSPs under the partner |
| `employee_count_free` | int | -- | |
| `grace_days` | str | -- | |
| `agreement_signed_status` | bool | -- | 13/15 true in the sample |
| `status` | bool | active flag | |
| `id` | str | -- | Laravel-ENCRYPTED opaque id (~200 chars); likely the key for a per-partner detail call |
| `domain_url`, `logo_url`, `created_at` | str | -- | metadata |

## THE GAP - what this API does NOT carry

The three fields that steer rating and tax - the ones a partner cannot be
created without (`vendor_sync.REQUIRED_FOR_CREATE`) - are **entirely absent**:

* **GST status** (registered / non-GST) - NO field. (A literal "gst" substring
  appears somewhere in a value/URL, but there is no GST key on any record.)
* **Partner type** (Regular / SAAS) and **slab** (70 / 85) - NO field.
* **TDS** basis - NO field.

Also absent: **GSTIN**, PAN, TAN.

### Why this matters

* Pooja's 22 July mail said the API "contains the required partner information,"
  including GST status. **The `/api/vendors/list` payload does not.** Either a
  richer endpoint / a per-partner detail call exists (the encrypted `id` hints
  at `/api/vendors/{id}`), or GST/type/TDS must come from the separate
  **Partner Data sheet** (still owed, promised 24 July).
* **This API alone cannot create rateable partners.** It can seed IDENTITY -
  partner_code + org name + state (the last is a real win for the IGST /
  place-of-supply work). The commercial terms must be joined in from elsewhere.
* Our design already fails safe: a NEW partner missing partner_type /
  gst_registered / tds_basis is staged but **commit-BLOCKED with a reason** -
  never created with a guessed value (NO SILENT WRONG PAYOUT).

## Re-firming the mapping - DONE s49 (2026-07-23)

`vendor_sync` is now RE-FIRMED to this real payload (proven RED->GREEN,
docs/SPRINT_VENDOR_RESYNC_PLAN.md, WORKLOG s49). What landed:

* `ENVELOPE_KEYS` accepts **`response`** (the earlier provisional names stay as
  fallbacks; exactly one recognised list or a LOUD failure - unchanged rule).
* `_parse_item` reads the real identity keys: `short_code` -> vendor_code,
  `organization_name` -> name, `sales_manager` -> rm, `email`, and a NEW
  `VendorRow.state`. The record's human `name` is a CONTACT and is deliberately
  NOT read as the org (it survives in `raw`).
* **State wire-through:** on commit the state NAME maps to the statutory GST
  code via `models.state_code_for_name` (built from the IndianState labels) and
  fills `Partner.state_code` when the partner has none - additively, audited
  as `vendor_state_assigned`, feeding the s47 place-of-supply / IGST work. An
  unrecognised state name is HELD ('' -> state_code unset) with a LOUD note,
  never guessed into a code.
* **The GAP stays SAFE:** `REQUIRED_FOR_CREATE` is unchanged
  (partner_type / gst_registered / tds_basis). The API carries none of these,
  so a NEW partner from this source stages but is commit-BLOCKED - identity +
  state load; the money fields join in later from the Partner Data sheet / a
  per-partner detail endpoint (still owed). NO SILENT WRONG PAYOUT.

Still open (separate, later): the **paginated live LOAD** of the real 72
(walk `?page=1..5`) is a seam-(c) real-data run needing a fresh sign-off, and
sourcing the absent GST/type/TDS remains a finance input (asked 2026-07-23).

## UPDATE 2026-08-03 - the GAP is ANSWERED in principle, unverified on the wire

Pooja's 2026-08-03 answer mail (logged
`correspondence/2026-08-03-monday-mail-answers-RECEIVED.md`) closes the
sourcing question: the missing three fields now EXIST as columns in the
sub-broker Excel given to their IT team - `GST Registered` (explicit; no
GSTIN inference), `Partner Type` (Regular / SAAS; the Business Category
tier nomenclature is RETIRED), `Status for TDS` (Organisation / Individual)
- and *"This details are used in the API so you will receive this info
through API only."* The re-attached Excel
(`client_data/Sub_Brokers_List_23-07-2026_1784794714 (1) (1).xlsx`) is
verified populated 72/72 with clean binary vocab and a GSTIN column
consistent with the flag.

**What does NOT change yet:** our 2026-07-23 API sample predates the change
and carries none of these keys, so `vendor_sync`'s provisional commercial
keys and the `REQUIRED_FOR_CREATE` commit-block STAND until a FRESH
`/api/vendors/list` pull shows the real key names/values. Re-firming
`_parse_item` to unverified key names would be a guess - the next pull
(cookie pair from Tanish) settles it.

## UPDATE 2026-08-05 - fresh pull AFTER "active by now": schema UNCHANGED

Pooja on chat 2026-08-05 ("Did you not received it yet? / it was supposed
to be active by now") prompted a fresh one-page pull the same morning
(Tanish ran the curl himself, cookies from his live session; raw sample
OUT of git at `client_data/partner_details_api_sample_2026-08-05.json`).
Verified result, schema only:

* Envelope + pagination IDENTICAL (status true, list under `response`,
  72 total / 15 per page / 5 pages).
* Record schema = the SAME 18 keys as 2026-07-23. **GST Registered /
  Partner Type / Status for TDS are STILL ABSENT** - no gst/tds/type/
  slab-named key on any page-1 record.

So the 2026-08-03 "through API only" promise is NOT on the wire yet -
either the IT change is undeployed, or the fields ride a different
endpoint (the encrypted `id` detail-call hint stands). Asked back on chat
same morning: has the update gone live, or which API carries the three
fields; one sample response is the ask. `vendor_sync`'s provisional
commercial keys + the `REQUIRED_FOR_CREATE` commit-block STAND unchanged.
