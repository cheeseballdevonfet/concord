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

So under Q4 as answered, those rows HOLD. That is the safe outcome, not a
wrong payout.

**CORRECTED SAME SESSION, by running the resolver instead of reasoning
about it.** The first version of this note said the rows hold because no
June CHART is loaded. That is not the observed cause. Every one of the 19
real non-motor policies was put through `rate_resolver.resolve_rate` at its
own issue date, read-only, nothing written:

```
RESOLVER OUTCOMES at each policy own issue_date: {(HOLD, 'VERSION'): 19}
B4842729  as_of 2026-06-12 -> HOLD [VERSION]
  "partner 69 has effective-dated slab assignments but NONE effective
   on-or-before 2026-06-12 - the legacy FK is deliberately NOT used once
   the partner is in the dated world"
B4842729  as_of 2026-07-15 -> RESOLVED, rate 0.0000
```

The hold is on the PARTNER SLAB ASSIGNMENT date, at STEP 0, BEFORE the grid
version is ever consulted: 75 of the 76 slab assignments are effective
2026-07-01 (the s63 real partner load), so no partner has a slab in June.

So there are TWO June-effective gaps, not one, and they must both close
before a June-dated policy can be priced:

  1. PARTNER SLAB ASSIGNMENTS effective June (ours - a seam (c) act, and
     the one that actually fires today);
  2. A JUNE RATE CHART effective June (finance's - zero grid versions of
     ANY status are effective before 2026-07-01; all 20 are 2026-07-01).

Loading the June chart ALONE would price nothing. The mail's ask for the
June chart stays correct and necessary - it is simply not sufficient, and
the slab half is our own work, not something to put to the client.

Note also: the hold CATEGORY reads 'VERSION' where the cause is the slab.
The reason text is accurate and loud, so no money is at risk, but the
category label is misleading to anyone triaging by category alone.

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
