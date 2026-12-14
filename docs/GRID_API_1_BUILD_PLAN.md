# GRID-API-1 - live commission estimate for the Beyond platform: build plan

Date: 2026-12-09. **BUILT 2026-12-14 (D-94): see "As built" at the end; the caller's page is `docs/GRID_API_SPEC.md`.** Source: Pooja's ask
(`correspondence/2026-12-03-pooja-mail-grid-api-RAW.md`), Srinivas's reply
and the field list we sent (`correspondence/2026-12-08-*grid-api*`). Checked
against main at 3a99af8. No timelines or cost here.

## What it is

The Beyond platform's retail journey shows a partner what it will earn on
a quote. Their server sends the quote details to Concord; Concord answers
with the partner's estimated rate and amount, or "not available".

Concord has nothing like this today: the only rate lookup
(`/api/grids/resolve/`) needs a policy already loaded, and every endpoint
takes a staff login only (no API keys).

## The one design choice that matters

**Price the quote with the same engine the monthly run uses.**
`engine.calculate_for_policy` is pure: it reads a policy and returns
figures or a HOLD, and writes nothing. So the API builds an unsaved policy
from the quote and runs it through that function, untouched. The estimate
then follows every gate the run applies (motor OD/TP basis, transaction
type, renewal rules), and cannot drift from what pays. Resolver-only
would skip those gates and overstate.

A HOLD comes back as "not available" with a short reason code. Never a
guess.

## Gates - close before build starts

| # | Gate | Owner | Status |
|---|------|-------|--------|
| G1 | The fields their quote step has, against our list | Srinivas | ANSWERED BY EXAMPLE 2026-12-11: he sent Beyond's lead and product APIs. Missing there: business type, OD premium, PPT |
| G2 | Does every quote carry a partner code | Srinivas | Seen on every lead (`saas_short_code`) |
| G3 | What the partner sees: rate only, or rate and amount; amount before or after GST and TDS | Pooja | Not asked. Recommend rate % and amount before GST and TDS, labelled "Estimated" |
| G4 | Insurer and product names: theirs must match ours | Srinivas | Send IDs or names from our product list (`Concord product list 2026-10-31.xlsx`); an unknown name = "not available" |

## How it works

- **Request:** `POST /api/quote/estimate/`, JSON, the fields in G1. No
  customer name, mobile or email: Concord never needs them.
- **Auth:** an API key in a header, for their server only, never sent to a
  browser. New `ApiClient` table: name, hashed key, active, created by.
  Admin creates and revokes it; the key is shown once.
- **Names:** insurer and product go through the same alias maps the
  uploads use. Unknown = "not available".
- **Pricing:** unsaved policy -> `engine.calculate_for_policy`, plus the
  run-site rules that apply to a quote: multi-year (premium per year, D-25, D-40)
  and zero premium (D-62). Everything else that would hold, holds.
- **Response:** `status` (OK / NOT_AVAILABLE), `rate_pct`, `amount`,
  `grid_version`, `reason` when not available, and `estimated: true`.
- **Who sees it:** the partner, on its own login (D-89). Their portal
  shows each partner only its own figure.
- **Limits:** a rate limit per key; each call counted per day, no
  request bodies stored.

## Build order

Each slice ships with tests that `fix_proof` proves red without the fix.

0. **Spike:** run `calculate_for_policy` on an unsaved policy and prove
   zero database writes. If it needs a saved row anywhere, stop and
   report before going on.
1. **API key:** `ApiClient` model, authentication class, admin screen to
   create and revoke, audit of both.
2. **Endpoint:** validation, name mapping, unsaved policy, engine, the two
   run-site rules, response.
3. **Parity test:** for a sample of real calculated policies (on a sandbox
   copy), the API given the same inputs returns the same rate and amount
   as the run. One mismatch fails the build.
4. **Spec for Srinivas:** one page with fields, a sample request and
   response, every reason code. `scripts/api_contract_check.py` covers it.
5. **Ship:** to their repository and production with the normal deploy
   line; key handed to Srinivas directly, never by mail.

## Seams

- **(a)** Untouched. The API calls the frozen engine and changes no rate
  or formula.
- **(b)** Figures leaving Concord for another system. Go-live needs
  Tanish's sign-off.
- **(c)** The parity test reads real policies: on a sandbox copy, with a
  go.

## As built (2026-12-14)

- `core.quote_api` prices; `core.quote_views` serves `/api/quote/estimate/` (key), `/api/quote/reference/`, `/api/quote/preview/` and `/api/quote/beyond-leads/` (staff), `/api/api-clients/` (Admin); `core.api_clients` holds the keys; `core.beyond_leads` reads Beyond's lead API, read-only.
- Screen: Configure > Grid API (try a quote, Beyond leads, API keys, how to call it).
- Proof: 85 tests in `core/tests_quote_api.py`, each money figure compared with `engine.record_commission` on the same inputs, and a zero-write check. On the local database, 160 real calculated policies put through the API: 154 the same rate and all five figures; 2 are finance overrides (the API gives the grid rate the engine itself resolved); 4 refused where the run paid on a per-policy finance confirmation (3 OD above net, D-79; 1 multi-year). 1,200 live Beyond leads: every lead with a plan answered, 0 errors.
- Deviations from this plan: the answer carries the five figures, not one `amount` (G3 is still open, so nothing is hidden from the caller); the screen was built without a signed-off mockup, on Tanish's go, for a same-day demo.

## Next step

Pushed to both repositories 2026-12-14. Srinivas: pull ac30e6d, migrate,
set `BEYOND_API_TOKEN`; their Admin makes the key
(`docs/GRID_API_DEMO_RUNBOOK.md`). The spec and the four asks were SENT
2026-12-14 (`correspondence/2026-12-14-mail-grid-api-ready-SENT.md`).
Put G3 to Pooja.
