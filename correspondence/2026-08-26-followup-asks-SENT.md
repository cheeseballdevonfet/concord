# Reply to Pooja's 26-Aug answers - five things still needed

> **STATUS: SENT 2026-08-26 (afternoon) by Tanish from his own mail**, reply-all
> to Pooja's 09:56 answers (seam (b) untouched; in-session, verbatim "ys so
> this one is sent.."). The five-ask body below is what went out.
>
> **What her 26-Aug mail closed:** all eight asks of 25-Aug have an answer
> (`pooja_followup_questions_answers_recieved_26aug2026.md`, indexed in
> `docs/CLIENT_ANSWER_INDEX.jsonl`, recorded as D-37..D-44). Nothing
> answered there is asked again. The five asks below are each something
> an answer NEEDS and did not carry, a place where two of her own
> answers point different ways (the mail quotes both and asks which), or
> a sheet value the platform cannot read:
>
> 1. Item 8 says the April-June pending rows take their own month's grid.
>    Her 11-Aug answer already covers JUNE ("same applies for June" - the
>    same two sheets) and the May-June books are on disk, value-identical
>    to July's on the non-motor cells (verified 2026-08-03). So May and
>    June are OUR act (versions effective those months); only APRIL has no
>    grid and no answer. The first draft of this mail asked for all three -
>    caught on review (the 08-11 answer index row scored below the flag).
> 2. Item 4 answered what the Adjustment rows are, but the SERNET row's
>    policy number (asked in the same item) was not sent.
> 3. Item 6 answered "go by the grid rule" to a two-part question; the
>    grid has no cancellation clause, so the recovery AMOUNT half is read
>    back to her as a confirmation, not re-asked open.
> 4. CONTESTED (C-06): the "Health-PA" SEGMENT has two readings - 3 Aug
>    "Health - PA ... should use the Travel Grid" (a segment mapping, live
>    in `ingestion.SEGMENT_PRODUCT_OVERRIDES`) vs 19/26 Aug "PA takes the
>    health policy" grid PA section (and finance 10 Jul C5: all PA is the
>    health block's Fresh 15 / Renewal 12 - the grid's "Individual PA = 5%"
>    note is dead and is NOT asked). The only Health-PA row in July is
>    Tirupati's (no payout), so nothing rides on it yet; the next one from a
>    paying partner would. The ask also covers HOW such a row is labelled,
>    which the platform cannot guess from a marketing plan name (the s102
>    silent-pay lens: `pa_guard` cannot see "Personal Protect").
> 5. NEW on the round-4 cross-read (2026-08-26): one pending row on her
>    25-Aug sheet - policy `0239877316`, Tata AIG Group Personal Accident,
>    Mega Financial Services - Sandeep Indrakant Gandhi HUF, Rs 30,427.97 - carries the word "June"
>    as its issue date. It stages ERROR on every re-ingest rehearsal (row
>    262) and was never raised with her (`grep 0239877316 correspondence/`
>    finds nothing). Without a real date it cannot load, whatever grid
>    month it takes (D-43).
>
> **Tone check:** asks only; no correcting, no explaining our design.
>
> **ask_check STAMP:** see the foot of this file.

---

**Subject:** Re: Concord - thank you, five small things

Hi Pooja,

Thank you - that settles everything from the July sheet. Five small things
so we can finish the pending rows:

**1. The April grid.** For the pending rows we will use the grid of the
month each policy was issued in, as you said. For June, your 11 August note
says the same two sheets apply; for May we would use the May-June books you
sent unless you tell us May was different. For April we have nothing - was
a separate April grid in force, or the same books? If separate, could you
send it.

**2. The SERNET Financial Services row** (Star Health, renewal, Rs 38,825)
still has no policy number on the sheet. Could you send it when convenient?

**3. Recovery on a cancellation** - by "go by the grid rule" we understand
that the full referral we paid on that policy is recovered in the next
cycle. Please say if that is not what you meant.

**4. The "Health-PA" segment.** The July sheet has one row with segment
"Health-PA" (Tirupati, so no payout). Your 3 August note put "Health - PA"
on the travel grid; your reply of 26 August says "PA takes the health
policy".
For the next "Health-PA" row from a paying partner, which of the two
applies - the travel grid, or the health grid's PA section? And so we can
recognise them: will an individual PA policy always carry that segment, or
can it appear only by its plan name?

**5. One pending row's date.** The row for policy 0239877316 (Tata AIG
Group Personal Accident, Mega Financial Services - Sandeep Indrakant Gandhi HUF, Rs 30,427.97) has
"June" in the issue-date column. Could you send the actual date, so it
takes the right month's grid?

Thank you,
TANISH

---

> **ask_check STAMP - 2026-08-26, re-run after the review rewrite (the
> first draft asked for the May/June grids - a re-ask of her 11-Aug "same
> applies for June", scored below the flag; caught by the review, not the
> tool) and again after ask 5 was added on the round-4 cross-read:
> `python scripts/ask_check.py` on this file, exit 1, "5 of 5 asks look
> already answered". Every flag opened and read:**
>
> | ask | flagged against | why it stays |
> |---|---|---|
> | 1 | 08-26 item 8 "respective month's grid" (NARROW; remainder: the grids are not on the platform) | Her rule is stated back, not re-asked; May/June are OUR act (the 08-11 answer + the May-June books); the ask is APRIL only, which no answer covers (`grep -ri april correspondence/` finds no grid answer). |
> | 2 | 08-26 item 4 (NARROW; remainder: the SERNET policy number was not sent) | Asked 08-25 in the same item, not supplied; the adjustment half is not re-asked. |
> | 3 | 08-25 item 16 and 08-26 item 6 "go by the grid rule." (both NARROW; remainder: the amount) | Read back as a confirmation of one reading ("the full referral paid"), not an open question; the grid has no cancellation clause to "go by". |
> | 4 | 08-03 "All three segment variations ... Health - PA -- should use the Travel Grid" (AMBIGUOUS - quote back); 08-07 HDFC plan-name answer and 08-05 50/50 chat (keyword noise: 'plan name' / 'policy', unrelated) | The CONTESTED case (C-06): the 08-03 answer was to the 07-30 ask that offered exactly "Travel grid, or the Health grid with a different row?" for this segment, and she chose Travel; her 08-26 "There are 2 policies: PA takes the health policy, GPA takes SME Grid" can be read as her ruling on the same segment row (the July sheet holds exactly one `Health-PA` row and one GPA row). Two answers about one row: the mail quotes both and asks which; it cites her 26-Aug words, not the 19-Aug GPA answer. Finance's 10-Jul C5 (PA = the health block 15/12, the 5% note dead) is NOT re-asked - the first draft's "grid note says 5%" line was removed for that reason. |
| 5 | 08-14 "For Tata AIG, it will be the Tata AIG line", 08-19 "PA policy will take health Grid PA section", 08-26 item 1 (keyword noise: Tata AIG / Group Personal Accident) | None of the three is about a DATE; the row's issue date reads the word "June" on her sheet and no answer anywhere carries the real date (`grep 0239877316 correspondence/` is empty). Which grid it then takes is settled (D-37 row, D-43 month) and is not re-asked. |
