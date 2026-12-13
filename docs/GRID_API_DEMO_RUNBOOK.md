# Grid API - demo and go-live runbook

GRID-API-1 (D-94). Written 2026-12-14. The clip of this demo:
`client_data/grid_api_demo/concord-grid-api-explainer.webm`.

## Demo on this machine (ready now)

The local database is migrated and the Beyond token is in place.

1. Start the backend: `.venv\Scripts\python backend\manage.py runserver`
2. Start the frontend: `npm --prefix frontend run dev`
3. Open `http://localhost:5173`, sign in as an Admin, Configure > Grid API.

## Demo order

1. **Try a quote.** Click "Health, fresh, 10 lakh": rate 18%, the five
   figures, the sum step by step, the grid cell it came from.
2. "Car, comprehensive": pays on the OD premium, not the full premium.
3. "Car, OD premium missing": Not available, with the reason. Concord
   does not guess.
4. Scroll down: the exact JSON their server sends and gets back.
5. **Beyond leads.** Live leads from the Beyond platform, each with its
   estimate. Open a green row (where the rate came from) and a blue row
   (why not).
6. **API keys.** Make a key: shown once. Show the call counts. Revoke one.
7. **How to call it.** The fields, the three answers, the reason codes.

## What to say if asked

- Same figure as the payout run: tested on 160 real calculated policies
  (154 identical to the paisa; the other 6 are finance overrides or
  per-policy finance confirmations a quote cannot have).
- 1,200 live Beyond leads run through it: 0 errors.
- An estimate writes nothing and takes no customer detail.
- Not priced today, by reason: Pocket (no grid), SIBL (in-house), cars
  without an OD premium (the lead API does not carry it).

## Put it on a server

1. `git push origin main` (the deploy runs the migration itself).
2. Set the environment variable `BEYOND_API_TOKEN` on the server to the
   token from Srinivas's mail of 2026-12-11. Without it only the "Beyond
   leads" tab is off; the API itself works.
3. Sign in as Admin, Grid API > API keys > make a key for "Beyond
   platform". Copy it once. Hand it to Srinivas directly, not by mail.
4. Send him `docs/GRID_API_SPEC.md` with the draft
   `correspondence/2026-12-14-mail-grid-api-ready-DRAFT.md`.

## Already done on this machine, still to do on a server

Done locally 2026-12-14, each after a backup, each audited:

- Partner sync from the vendor API: 23 new partners (among them AGS,
  MIGHTY, HOOG, SHUBHAM, EASY, DHRITI, PAY MAASTER).
- Three insurer spellings Beyond uses, added as aliases: "IndusInd General
  Insurance Company Limited", "Niva Bupa Health Insurance Co Ltd",
  "Aditya Birla Health Insurance Co Ltd".

On a server both are still to do: the partner sync by the usual hosted
apply, the three aliases on your word (three audited rows).

## Limits to know

- The calls-a-minute limit is counted per server worker.
- A volume-slab rate (VOLUME-GRIDS-1) is not in the estimate: nothing
  from those grids is loaded.
