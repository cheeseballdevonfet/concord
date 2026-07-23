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

## Re-firming the mapping (next focused task - NOT yet done)

`vendor_sync.PAYLOAD_KEYS` / `ENVELOPE_KEYS` are still the PROVISIONAL A-1
guess. Against the real payload they need:

* `ENVELOPE_KEYS` must include **`response`**.
* `code` -> **`short_code`**; `name` -> **`organization_name`**;
  `rm` -> **`sales_manager`**; add **`state`**.
* Decide how to source the absent GST/type/TDS (detail endpoint vs Partner Data
  sheet) before a partner can be committed as rateable.

This is a contained code change (constants + `tests_vendor_sync`), no seam
touched (vendor_sync computes no money, sends nothing). Left for its own pass so
it lands proven RED->GREEN, not rushed.
