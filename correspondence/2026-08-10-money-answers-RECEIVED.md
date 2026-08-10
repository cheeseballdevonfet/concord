# RECEIVED - Pooja: the four money answers (2026-08-10, 11:00 AM)

> Mail from Pooja Shedge to Tanish, cc Rashi, 2026-08-10 11:00 AM, answering
> `correspondence/2026-08-08-june-test-questions-SENT.md` (sent Saturday
> 2026-08-08). Verbatim answers below, then what each one CHANGES.
>
> These are seam (a) answers - they decide real payout figures. Nothing in
> this file has been APPLIED. Applying any of them is a separate act under a
> fresh sign-off.

## Verbatim

**Q1 - TDS rate.** "Per partner rates, as Discussed earlier"

**Q2 - Portability.** "10% was for the specific case."

**Q3 - ICICI Elevate 21.5% vs 26%.** "Yes Tanish as we have 2 slabs 10lakh
below and 10 lakh above. Scenario. Also at some cases we give more to the
partner as a management call. You go by the rule(as per the grid)"

**Q4 - Policies issued before 1 July.** "If the policy is pending from June
and the policy start date is in June, yes it will be paid by the June rule
only."

Closing line: "let me know what more in the pipeline for the queries so that
we can close this asap."

## What each one changes

**Q1 - TDS: per-partner, not a flat 2%.** This is the model the platform
already has (`Partner.tds_basis`, `TdsBasis`), so no engine change - it
UNBLOCKS the three partner creations that were waiting on the rate. The
open sub-question is not the rule but the DATA: her partner sheet carries
Partner Type and GST Status but no TDS column, and the live partner API
returns 2 or 1 per partner. Those need to agree before a real run.

**Q2 - Portability: the grid is right, the 10% was an exception.** Taken
with Q3's "you go by the rule (as per the grid)", the answer is that the
chart governs and the June 10% was a one-off. THIS CLOSES THE ITEM THAT HAD
BEEN CARRIED AS THE BIGGEST MONEY DEFECT. Independently corroborated the
same day: every Portability column in BOTH the July books AND the earlier
May-June books carries a literal 0, so the platform's 58 zero cells are a
faithful load of the client's own chart, not a loading error. The
consequence - health portability rows pay nil - is stated back to her in the
reply so a zero can never be a surprise, but it is a CONFIRMATION, not a
re-ask.

**Q3 - the grid's own SA bands decide; management exceptions are not a
rule.** The platform already models exactly this (`sa_band`
SA_LT_10L / SA_GTE_10L). "You go by the rule" is the general instruction
this whole engine is built on, and it is worth having in writing.

**Q4 - June-dated policies are paid on June rates. THIS ONE OPENS A NEW
BLOCKER.** Verified first-hand against the local database the same day:

- Every rate-grid version that exists, ACTIVE or ARCHIVED, is effective
  **2026-07-01**. There is NO June-effective version anywhere - only the
  July books were ever loaded (s62 BLESS).
- The engine resolves a rate as of the policy's own date
  (`engine.py:265`, `as_of = as_of or policy.issue_date or
  policy.start_date`).
- In the real June closure book, **all 96 consolidated policies carry an
  issue date before 1 July** - 87 in June 2026 and 9 older still
  (Nov 2025 to Mar 2026). None carries a start date at all; the export
  populates only the issue date.

So under Q4 as answered, those rows resolve to no applicable chart and
HOLD. That is the safe outcome, not a wrong payout - but it means the June
chart has to be loaded before any June-dated policy can be priced. The ask
goes into the reply as a request for the June chart, plus how far back to
go for the handful older than June.

One wording note recorded rather than raised: she says "policy START date",
the export gives us an ISSUE date, and no row in the June book carries
both, so the two cannot be compared on real data yet. It does not change
anything today - but if the July export carries both and they straddle
1 July, which one governs is a real question. Flagged for the day the file
lands, not asked now.

## Still open after this mail

Items 1, 2 and 6 to 15 of `2026-08-10-SEND-1-mail-to-pooja.md`. Items 3, 4,
5 and 16 are ANSWERED by the above and have been REMOVED from that mail -
sending them would have re-asked settled questions.
