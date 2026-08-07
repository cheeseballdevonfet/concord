# June file RECEIVED + "check API once" - WhatsApp, 2026-08-07 afternoon

> Source: Tanish's screenshot (the same thread as the morning's nudge and
> the 1:32 pm engine-lock approval). Two new events after 1:32 pm, both
> acted on in-session the same day.

## Verbatim (screenshot, after the 1:32 pm "approved")

> **Pooja, 1:52 pm:** check API once
> **Pooja, 1:52 pm:** and let me know
> **Pooja, 1:55 pm:** [file: concord testing data.xlsx, 53 kB] this is
> for june
> **Tanish, 3:00 pm** (quoting "check API once"): on it

## Event 1 - THE JUNE FILE ARRIVED

Saved by Tanish to `client_data/concord testing data june.xlsx`
(protected drop). Read-only sniff, headers + counts only (no data read):

- ONE sheet ('Sheet'), 384 data rows + header, 27 columns.
- The shape is the "concord testing data" hybrid (the hosted batch-6
  shape), NOT byte-identical to either seeded template: lowercase
  `policy_no` / `partner` / `insurer` headers (Master Payout says
  'Policy No.' / 'Partner Name' / 'Company Name'), a literal NBSP in the
  `net_premium` header, and TWO insurer-ish columns (`insurer` col B +
  `Company Names` col AA).
- IT CARRIES THE DISCRIMINATOR COLUMNS the 2026-08-07 numbered-answers
  record flagged as the open template question: `Plan Type`, `Plan Sub
  Type`, `Plan Name`, `Type Of Policy` - so Optima-Secure / Top-up /
  Jewellers detection have their inputs on this shape.
- ~~BONUS: `RATE TO POSP` + `AMOUNT TO POSP` columns - the client's own
  expected payout figures per row, a ready-made oracle to reconcile the
  test run against.~~ **CORRECTED 2026-08-07 evening (the test pass):
  those two columns exist but are COMPLETELY EMPTY - no values and no
  formulas (verified both with and without cached-value reads; the only
  non-blank cell in either is the repeated header at sheet row 311). This
  file carries NO expected payouts.** The real oracle arrived separately
  the same evening: `client_data/June Master Payout _V2_after red
  delete.xlsx`, sheet `June Master Payout` - the client's own completed
  working, 242 rows, 202 with a full rate/gross/GST/TDS/net-payable chain.
  See `docs/JUNE_TEST_PASS_2026-08-07.md` finding F-1.

THE LOAD IS NOT TAKEN: per docs/SPRINT_JULY_CYCLE_PLAN.md section 2 the
June test pass is its own gated decision (real data, seam (c); template
mapping for the hybrid headers is part of that act). This file records
the arrival and the shape only.

## Event 2 - the API check ("check API once / and let me know")

Executed in-session; the durable record is docs/PARTNER_DETAILS_API.md
UPDATE 2026-08-07. Headline: the three fields ARE live on the wire (all
73 records), the wire values reconcile with the s63-loaded master 72/72
on type, and the discrepancy/anomaly lists (6 GST flips vs the sheet, 6
TDS disagreements, 21 zero-rate TDS, 1 type-less new partner) live in
the untracked note
`client_data/partner_details_api_check_2026-08-07_notes.md`. The auth
disappearance (endpoint now answers with NO login) is flagged in the
reply draft. Code re-firm: vendor_sync real commercial keys, s68,
RED->GREEN. The reply for Pooja:
`correspondence/2026-08-07-api-check-reply-DRAFT.md`.
