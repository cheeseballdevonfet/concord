# Closure file timing + API status - chat (2026-08-05)

> Channel: WhatsApp, Tanish <-> Pooja (screenshots supplied in-session,
> session 65). Two operational answers plus the API verification we ran on
> the back of them.

## Verbatim

Tanish (yesterday 8:50/8:51 pm):

> Hi Pooja, when can we expect the July closure file? The moment it comes
> we can run the calculation and show you real numbers.

> Also any update on the API sample with the three new fields (GST
> Registered / Partner Type / TDS status)? Just need one sample response
> to verify

Pooja (today 9:44 am):

> We are currently making the July closure file. So this week. But we can
> test on the June file if you want to test things further.

> (replying to the API question) Did you not received it yet?

> it was supposed to be active by now

## What this settles / triggers

- JULY CLOSURE FILE: being prepared, expected THIS WEEK (w/c 2026-08-03).
  This is the critical-path inbound for the 15th: ingest -> map -> re-load
  (RUN-SITE gated act i) -> calculate -> approve -> generate all sit
  behind it.
- JUNE FILE OFFERED for testing. Worth taking (the calc-run site has never
  seen a real closure book; June would flush mapping gaps early). Loading
  it is REAL commission data - a seam-(c) gated act to be taken
  deliberately when the file arrives, not on receipt.
- API: Pooja believes the three-field update is already live ("supposed to
  be active by now"). VERIFIED SAME MORNING it is not: a fresh one-page
  pull of /api/vendors/list (Tanish ran the curl; raw sample gitignored at
  client_data/partner_details_api_sample_2026-08-05.json) shows the SAME
  18-key schema as 2026-07-23 - GST Registered / Partner Type / Status for
  TDS still absent. Reply sent asking IT to confirm live-status or name
  the endpoint that carries them; one sample response is the ask. Until it
  lands: vendor_sync commercial keys stay PROVISIONAL, new-partner commit
  stays BLOCKED (fail-safe, NO SILENT WRONG PAYOUT).
