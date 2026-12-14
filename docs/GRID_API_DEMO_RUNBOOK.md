# Grid API - demo and go-live runbook

GRID-API-1 (D-94). Written 2026-12-14. The clip of this demo:
`client_data/grid_api_demo/concord-grid-api-explainer.webm`.

## Demo on this machine (ready now)

The local database is migrated and the Beyond token is in place.

1. Start the backend: `.venv\Scripts\python backend\manage.py runserver`
2. Start the frontend: `npm --prefix frontend run dev`
3. Open `http://localhost:5173`, sign in as an Admin, then click Grid API
   in the left rail (under CONFIG).

Walked start to finish 2026-12-14, every step below. Not covered: typing
the Admin password (the walk used a session made for it).

## Demo order

1. **Try a quote.** Click "Health, fresh, 10 lakh": rate 18%, the five
   figures, the sum step by step, the grid cell it came from.
2. "Car, comprehensive": pays on the OD premium, not the full premium.
3. "Car, OD premium missing": Not available, with the reason. Concord
   does not guess.
4. Scroll down: the exact JSON their server sends and gets back.
5. **Beyond leads.** Live leads from the Beyond platform, each with its
   estimate. The list takes about 7 seconds and shows the last 7 days.
   Open a green row (where the rate came from) and a blue row (why not).
6. **API keys.** The list starts empty. Make a key: shown once. Click
   Copy, then run the call below in PowerShell with the key pasted in:
   "Calls today" goes to 1. Revoke the key: the same call now fails 401.
7. **How to call it.** The fields, the three answers, the reason codes.

The call for step 6 (one line; replace YOUR_KEY):

```
Invoke-RestMethod -Method Post -Uri http://localhost:5173/api/quote/estimate/ -Headers @{'X-API-Key'='YOUR_KEY'} -ContentType 'application/json' -Body '{"partner_code":"XLNC","product":"HEALTH","insurer":"Niva Bupa Health Insurance Company Limited","business_type":"FRESH","net_premium":"19316.21","sum_insured":"1000000"}'
```

It answers status OK, rate 18.00. The curl on the screen is for their
Linux server; it does not paste into PowerShell.

## What to say if asked

- Same figure as the payout run: tested on 160 real calculated policies
  (154 identical to the paisa; the other 6 are finance overrides or
  per-policy finance confirmations a quote cannot have).
- 1,200 live Beyond leads run through it: 0 errors.
- An estimate writes nothing and takes no customer detail.
- Not priced today, by reason: Pocket (no grid), SIBL (in-house), cars
  without an OD premium (the lead API does not carry it).

## Put it on production (their server)

Our Render instance is suspended (unpaid bill), so nothing deploys there.
Production is BeyondSure's own server, fed from their GitHub repository.

1. The code reaches their repository as one commit (the ledger names it).
2. Srinivas pulls it, runs `python manage.py migrate` (one new migration:
   two tables for API keys), rebuilds the front end and restarts.
3. He sets `BEYOND_API_TOKEN` on the server to his own lead API token.
   Without it only the "Beyond leads" tab is off; the API itself works.
4. An Admin there opens Grid API > API keys and makes the key for the
   Beyond platform. It is their key on their server: nothing to hand over.
5. The spec, the clip and these steps went to him by mail 2026-12-14:
   `correspondence/2026-12-14-mail-grid-api-ready-SENT.md`.

## Already done on this machine, still to do on a server

Done locally 2026-12-14, each after a backup, each audited:

- Partner sync from the vendor API: 23 new partners (among them AGS,
  MIGHTY, HOOG, SHUBHAM, EASY, DHRITI, PAY MAASTER).
- Three insurer spellings Beyond uses, added as aliases: "IndusInd General
  Insurance Company Limited", "Niva Bupa Health Insurance Co Ltd",
  "Aditya Birla Health Insurance Co Ltd".

On production both depend on their own master: a partner code or insurer
spelling it does not know answers "not available" with that reason.

## Limits to know

- The calls-a-minute limit is counted per server worker.
- A volume-slab rate (VOLUME-GRIDS-1) is not in the estimate: nothing
  from those grids is loaded.
