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

**Q2 - Portability: NOT CLOSED. The first reading of this answer was wrong
and is retracted here.**

The first version of this note said her answer closed the portability item:
the grid governs, the 10% was a one-off, health portability pays nil. It
cited as corroboration that "every Portability column in BOTH the July books
AND the earlier May-June books carries a literal 0". That corroboration was
worthless - the May-June book and the July book are THE SAME BOOK (a
cell-by-cell diff of the 70% pair gives 0 differences across all six
sheets), so checking one against the other is checking a source against
itself.

An adversarial review found the artifact that actually matters, and it was
verified first-hand. Her June payout workbook
(`client_data/June Master Payout _V2_after red delete.xlsx`) carries a sheet
`Rate Chart Health` holding the lookup her June payout ran off. Its seven
portability keys:

```
Regular_f<10LPortability   -> 0
SAAS_b2>10LPortability     -> n
Regular_a>10LPortability   -> 0
Regular_b1>10LPortability  -> 0
Regular_f>10LPortability   -> 0
SAAS_a>10LPortability      -> 0.05
Large_a>10LPortability     -> 0.13
```

TWO CONSEQUENCES, both money.

FIRST: her own chart PAYS portability on two combinations (SAAS category a
over 10L at 5%, Large category a over 10L at 13%) where the Referral Grids
book we loaded shows nil. The two charts disagree, so "go by the grid"
does not settle which grid.

SECOND, and sharper: the disputed Care case reads **"n"**, not 0. Our own
model rule is explicit that an absent source rate is "NO CELL AT ALL, never
a 0-cell" (models.py RateGridCell). So the client's own record of that exact
case says NO RATE - which must HOLD and be surfaced, not pay 0.00. Her
"10% was for the specific case" is entirely consistent with that: the key
had no rate, so a human decided one.

Her answer therefore explains the 10% but does NOT authorise paying nil
across the board. The reply now ASKS which chart governs and states that
portability policies will be HELD until she answers - never paid at zero on
our own inference.

Standing risk while this is open: a zero rate resolves as RESOLVED, and the
engine returns status CALCULATED with an empty hold reason - a record that
looks finished. `manage.py zero_sweep` is the only thing that would surface
it, and it is a report nobody is required to open, not a gate.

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
