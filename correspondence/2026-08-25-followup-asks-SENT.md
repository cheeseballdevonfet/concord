# Follow-up to Pooja's 25-Aug answers - the few lines still needed

> **STATUS: SENT 2026-08-25 (evening) by Tanish**, from his own mail - a
> human send; seam (b) untouched. Confirmed in-session, verbatim "mail sent
> rn". Send-state home: `docs/WORKLOG.md` section 2. Answers land as a
> dated `...-ANSWER-LOG.md`.
>
> **Every ask below is either a CONTESTED item (two of her own answers or
> figures disagree, and the mail quotes both) or something that appears
> only in her 25-Aug sheet.** Nothing she has answered is re-asked; the
> `ask_check` stamp is below. Figures measured 2026-08-25 on the attachment
> (`Master payout July __to be shared for Tanish.xlsx`) and the loaded July
> book; see `2026-08-25-pooja-answers-ANSWER-LOG.md`.
>
> **RECHECK 2026-08-25 added items 7 and 8** (BIKI BANERJEE contested between
> her 11-Aug answer and this sheet; the April-June pending rows' grid month).
>
> **DELIBERATELY NOT HERE:** motor (she said "we will discuss this more" -
> Deepak's), the 60+ scope (she asked for a call - book it, do not mail),
> insurer statements (owed by Rashi, tagged by her), the GNC GSTIN (the
> partner owes it, she said so), the HDFC row definitions (the call she
> already accepted covers it). The 50% release threshold and the recovery
> rate are asked, briefly, because they were in her own words left half
> answered.
>
> **Tone check:** it reports her own sheet back to her and asks which
> figure to use. It does not say she contradicted herself.
>
> **ask_check STAMP:** see the foot of this file.

---

**Subject:** Re: Concord - your July working, and a few figures to confirm

Hi Pooja,

Thank you - the file and the answers close nearly everything. Your working
matches ours on 38 of the 40 policies we had priced, to the paise on 31 of
them. A few points remain, all from the sheet itself.

**1. Policy 0239922493 - Group Personal Accident, Tata AIG, Money2me,
Rs 30,508.** Your 19 August message said a PA policy takes the health grid's
Personal Accident section, which on Money2me's grid is 15%. The sheet has 5%
against it. Which rate should we use for July?

**2. Policy 0239921479 - Group Mediclaim, Tata AIG, Nuarch, Rs 1,63,669.**
The sheet has 4%. Money2me's Group Mediclaim policy (0239922157) is at 6%,
the Tata AIG line on their grid, and the Tata AIG line on Nuarch's grid is
5%. Should Nuarch's be 4% or 5%?

**3. Policy 4011/E/448187453 - Professional Indemnity, ICICI Lombard,
Bluegrid, Rs 30,000.** The sheet has 15%; the liability line on Bluegrid's
grid reads 12%. Which should we use?

**4. Two rows we cannot place.** The SERNET Financial Services row (Star
Health, renewal, Rs 38,825) has no policy number - could you send it? And
the three "Adjustment" rows at the foot of the sheet (XLNC 719.12, Nuarch
1,145.00, Prithvi Money blank) - what are they adjusting, so we record them
correctly?

**5. Multi-year policies going forward.** For 2800000046893900 000 we will
apply 17.5% on the full premium, as you said. For the next multi-year
policy, should we take the full premium the same way, or divide by the
tenure as on 11 August? If it depends on how the insurer pays, we will
simply hold each one for you to confirm.

**6. Two small ones for later, no rush.** On recovery - is the amount
recovered the full payout we made on that policy? And on the 50% release -
your 11 July note said even one fresh health policy in the quarter releases
it, and the grid note says 7.5% of quarterly fresh business; which one
should Concord test against?

**7. BIKI BANERJEE.** Your 11 August note put this under Tirupati with
no payout; the July sheet has it as a Regular partner with two motor
policies at 15%. Which applies?

**8. The rows marked "pending/adjustments" at the foot of the sheet** -
policies from April to June being paid in July. Should they take the grid
of the month they were issued in, or July's grid?

Thank you,
TANISH

---

> **ask_check STAMP - re-run 2026-08-25 after the recheck added items 7-8:
> `python scripts/ask_check.py` on this file, exit 1, "5 of 8 asks look
> already answered: 1, 2, 5, 6, 7". Each flag opened and read:**
>
> | ask | flagged against | why it stays |
> |---|---|---|
> | 1 | 08-19 "PA policy will take health Grid PA section" (AMBIGUOUS - her 08-25 sheet says 0.05); 08-14 "For Tata AIG, it will be the Tata AIG line" (NARROW - GPA was our reading) | CONTESTED between her 08-19 words and her 08-25 sheet (R-5); the ask quotes both and asks which. |
> | 2 | 08-14 "Tata AIG line" (NARROW, x2); 08-19 PA line (AMBIGUOUS) | The Tata AIG line IS what we applied (5%); her sheet has 4% (R-6). The ask quotes the line back and asks which figure. |
> | 5 | 08-25 "entire net premium... 17.5" (AMBIGUOUS - this policy only); 08-11 "divided by the tenure" (NARROW); 08-12 "added a description and a Remark Column" (NARROW) | CONTESTED rule (C-04). The ask states July as settled and asks only about the NEXT policy. |
> | 6 | 07-10 "any fresh policy in that quarter, we usually release" (AMBIGUOUS vs grid note 7.5%); 07-11 "even one fresh Health policy" (AMBIGUOUS); 08-05 5-lakh chat (NARROW) | Known CONTESTED pair (one policy vs 7.5%); the ask quotes both readings. |
> | 7 | 08-11 "correct" to "Tirupati and the Biki Banerjee employee business carry no partner payout" (scored ANSWERED, x2) | **Deliberately kept.** It IS answered on 08-11 - and her 08-25 sheet answers it the OTHER way (Regular / Non-GST, two motor policies at 15%). That is the CONTESTED case: the ask names both and asks which applies (C-05). Not a re-ask. |
>
> Asks 3, 4 and 8 raised no flag: the 15% figure, the SERNET / Adjustment
> rows, and the April-June pending rows' grid month exist only in the 08-25
> sheet (the 07-11 "carry the previous month's grid forward" answer is the
> missing-month case and did not score).
