# Sprint plan - VENDOR RE-SYNC: re-firm the intake to the REAL partner API

> HISTORICAL - DONE session 49 (2026-07-23). All tasks 1-6 landed RED->GREEN:
> ENVELOPE_KEYS accepts `response`; identity keys re-firmed
> (short_code/organization_name/sales_manager/state/email); new
> VendorRow.state (migration 0021) + models.state_code_for_name; commit fills
> Partner.state_code additively (vendor_state_assigned audit); the commercial
> gap stays commit-BLOCKED. Full-chain propagated to the /vendor-sync review
> screen + audit meta. Backend 829 tests + frontend 103 tests + preship all
> green; engine byte-identical. See WORKLOG s49. Kept as the record of what
> was built; the paginated live LOAD of the real 72 remains a separate
> seam-(c) step. Do NOT re-execute.

Executor brief. One sprint, one chat. Written 2026-07-23 (session 48) after the
real `/api/vendors/list` sample landed (A-1 list-shape now KNOWN). NOT started
this session on purpose - the vendor re-sync is its own sprint.

## Seams (restate in any delegation - subagents do NOT see CLAUDE.md)

- (a) BLESSED CALC LOGIC - untouched. `vendor_sync.py` computes NO money and
  does NOT import `engine.py`. Keep it that way.
- (b) EXTERNAL SENDS - untouched. No dispatch, no live fetch added here.
- (c) REAL COMMISSION DATA - the real sample lives OUT of git at
  `client_data/partner_details_api_sample_2026-07-23.json` (gitignored). Build
  and TEST against a SYNTHETIC fixture that mirrors the real envelope/keys.
  Do NOT commit real partner PII. Do NOT load the real 72 into any DB without a
  fresh session sign-off.

## Ground truth (read FIRST)

- `docs/PARTNER_DETAILS_API.md` - the real endpoint, the 18 fields, the field
  map, and THE GAP (no GST status / partner type / slab / TDS in the payload).
- `backend/core/vendor_sync.py` - the PROVISIONAL contract to re-firm
  (`PAYLOAD_KEYS`, `ENVELOPE_KEYS`, `REQUIRED_FOR_CREATE`, `_MATERIAL_LABELS`).
- `backend/core/tests_vendor_sync.py` - the suite that must go RED then GREEN.

## Goal

Make the real `/api/vendors/list` payload flow through stage -> classify ->
review -> commit CORRECTLY, and carry each partner's STATE through to
`Partner.state_code` (feeding the s47 place-of-supply / IGST work). Keep the
commercial-terms gap SAFE: a partner the API cannot fully describe is staged and
VISIBLE, never rated on a guess.

## Tasks

1. **ENVELOPE_KEYS** - add `response` (the real list wrapper). A bare list still
   accepted. Exactly one recognised list or a LOUD failure - unchanged rule.
2. **PAYLOAD_KEYS** - re-firm to the real keys:
   - `short_code` -> `vendor_code` (the partner_code / primary key)
   - `organization_name` -> `name` (the firm; NOT the API's `name`, which is a
     human contact)
   - `sales_manager` -> `rm`
   - `email` -> `email`
   - `state` -> a NEW `VendorRow.state` field (string, as sent)
   - Everything else (mobile, address, business_category=Silver/Gold CRM tier,
     posp_count, agreement_signed_status, id, ...) stays in `raw` and surfaces
     at review. Do NOT invent a partner_type from business_category.
3. **State wire-through** - on commit, map the state NAME to the statutory GST
   code (`models.IndianState`) and fill `Partner.state_code` when currently
   unset (additive, like partner_code fill). An UNRECOGNISED state name ->
   leave `state_code` None + a LOUD note; never guess a code. Needs a
   name->code lookup (add to `models`/a small map beside `IndianState`;
   single source, imported not redeclared).
4. **The commercial gap stays blocked** - `REQUIRED_FOR_CREATE` remains
   `(partner_type, gst_registered, tds_basis)`. The API carries NONE of these,
   so a NEW partner from this source is staged but commit-BLOCKED with the
   existing reason. That is correct (NO SILENT WRONG PAYOUT) - do not relax it
   to make the import "work". The commercial terms join in later from the
   Partner Data sheet or a per-partner detail endpoint (still OWED - see below).
5. **Migration** - one migration for `VendorRow.state`. Generated, not
   hand-edited.
6. **Tests (RED first)** - extend `tests_vendor_sync.py` with a SYNTHETIC
   fixture shaped exactly like the real payload (envelope `response`,
   `pagination`, the real keys, values fabricated). Cover: `response`-envelope
   parse; `short_code`/`organization_name`/`sales_manager` mapping; `state`
   staged + filled to `state_code` on commit; unknown state-name held None;
   a NEW row missing partner_type/gst/tds still commit-BLOCKED; no-engine-import
   guard still green.

## Out of scope (separate, later)

- The **paginated live fetch/load** (walk `?page=1..5`) against the real 72 -
  that is a seam-(c) real-data run, its own step with a fresh sign-off.
- Resolving WHERE GST status / partner type / TDS come from (detail endpoint vs
  Partner Data sheet) - an OPEN INPUT owed from finance (asked in the
  2026-07-23 reply to Deepak). This sprint does not need the answer; it makes
  identity+state loadable and keeps the money fields safely blocked until it
  arrives.

## Done = evidence protocol

Tests RED then GREEN (paste both), full django suite OK, `python
scripts/preship.py` 0 failed, migration applied on a fresh DB. Engine
byte-identical (assert `engine.py` untouched + not imported). WORKLOG session
entry + statuses updated. Commit through the pre-commit hook.
