# June oracle book + the API answers - 2026-08-07 evening

Two inbound items during the June test pass session, both from Tanish's
screenshots / pastes. Recorded verbatim where quoted; nothing applied
without its own gated act.

## 1. Srinivas Mahindrakar (IT) - mail, 3:41 pm

Answering the four asks in `2026-08-07-api-check-reply-DRAFT.md`:

> Hello Tanish,
>
> Please find the update.
> Onboarding process stated - so details are not updated yet.
> @Pooja Please check and share the updated sheet
> @Pooja Please check and share the updated sheet
> After deployment on production will add IP restriction, only for
> white-listed IP the API will access.

NO ATTACHMENT (confirmed by Tanish 2026-08-08). Despite the "Please find
the update" opening, the mail carried no file - the message text IS the
whole update. Recorded so a later read does not go looking for a sample
or a doc that never existed.

Reading, item by item:

- **ask 1 (the type-less new partner) + ask 2 (what `tds_percentage_rate`
  0 means): ANSWERED.** "Onboarding process started - so details are not
  updated yet" = the zeros are NOT-YET-FILLED, not a real value. This
  CONFIRMS the s68 code posture in writing: `vendor_sync` treats rate-0 as
  basis-unset with a LOUD note and keeps such a partner commit-BLOCKED
  rather than guessing. No code change follows.
- **ask 3 (the 6 GST + 6 TDS sheet-vs-API discrepancies): ROUTED TO
  POOJA** - she is to share the updated sheet. Pooja separately signalled
  the same on WhatsApp at 3:46 pm ("yes I have updated the GST to IT. Let
  me check with them."). Still pending: which source wins on each of the
  twelve.
- **ask 4 (the endpoint answers with NO login): ACKNOWLEDGED + a fix
  named** - IP whitelisting on production.

**CONSEQUENCE WE OWE THEM:** if only whitelisted IPs may call the API,
OUR server's outbound address must be on their allowlist before the
platform can ever pull from it. Tanish to ask Srinivas to flag when
whitelisting goes live; the address to send is a Render-side fact to
confirm at that point (the free tier's outbound addressing must be checked
first-hand, not assumed).

## 2. Pooja - WhatsApp, 4:36-5:01 pm

- 4:37 pm: **"I need to use clean data? Or will current data also work?"**
  Answered (Tanish, 5:00 pm): current data works, send it exactly as it
  is - the system reads the raw file and flags what it cannot match
  instead of guessing. THE TEST PASS PROVES THIS: her raw file parsed
  with zero cleanup; every unmatched name became a named HOLD, never a
  guess (`docs/JUNE_TEST_PASS_2026-08-07.md` section 1).
- 5:01 pm: a screenshot of the **Staging & validation screen** - she is
  on the hosted platform live, looking at the unresolved-names rollup with
  the Map-to-existing / Add-as-new actions, and asks **"I will have to map
  it? right?"** Answer given: yes, and it is one-time per NAME, not per
  file; Map-to-existing = same company spelt differently, Add-as-new =
  genuinely not in the master; the system will not choose between them
  because a wrong match is a wrong payout. Flagged to her as a real catch:
  `HDFC Life Smart Pension Plus` and `ICICI Pru iProtect Smart Plus` are
  PLAN names sitting in the company column.
- 5:01 pm: re-sent `concord testing data.xlsx` saying "I am using above
  data". Saved as `client_data/concord testing data7aug2026.xlsx` -
  **byte-identical (md5 `455ba104337bd797d5261c0db39617b6`) to the June
  file already in hand**, so the test-pass findings apply to exactly the
  file she is uploading.

## 3. The June oracle book

`client_data/June Master Payout _V2_after red delete.xlsx` (33.5 MB, 14
sheets) - the client's own June working. Sheet `June Master Payout` holds
242 rows, 202 with a complete computed chain (`Referal rates.` /
`Gross Referral fee.` / `GST.` / `Referral fee Payable.` / `TDS %.` /
`TDS.` / `NET PAYABLE (INCL- OF GST).`). 216 of its policy numbers also
appear in the testing file, so it grades that file's rows.

Its arithmetic IS the blessed chain: gross = net x rate / 1.18, GST on
top, TDS on the gross, net = payable - TDS. The engine reproduced it to
the paise (report section 4).

Also inside: a **`Partner Data` sheet** (119 rows: Partner Name / RM /
Partner Type / GST Status / Email) - very likely the "updated sheet"
Srinivas asked Pooja for. NOT loaded, NOT compared this session; the
partner-master reconciliation stays its own gated act.

**Open questions this book raises for finance** (report F-2/F-4/F-5): the
flat 2% TDS across all 202 rows, the portability cell that prices to zero
where June paid 10%, and the ICICI "Elevate" 21.5% vs 26% gap.
