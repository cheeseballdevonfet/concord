# Follow-up to Pooja's 25-Aug answers - the few lines still needed

> **STATUS: DRAFT - NOT SENT.** Seam (b): the platform dispatches nothing.
> Goes from Tanish's own mail, or not at all.
>
> **Every ask below is either a CONTESTED item (two of her own answers or
> figures disagree, and the mail quotes both) or something that appears
> only in her 25-Aug sheet.** Nothing she has answered is re-asked; the
> `ask_check` stamp is below. Figures measured 2026-08-25 on the attachment
> (`Master payout July __to be shared for Tanish.xlsx`) and the loaded July
> book; see `2026-08-25-pooja-answers-ANSWER-LOG.md`.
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

**Subject:** Re: Concord - your July working, and five figures to confirm

Hi Pooja,

Thank you - the file and the answers close nearly everything. Your working
matches ours on 38 of the 40 policies we had priced, to the paise on 31 of
them. Five points remain, all from the sheet itself.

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

Thank you,
TANISH

---

> **ask_check STAMP - run 2026-08-25, `python scripts/ask_check.py` on this
> file, exit 0 (advisory), "4 of 6 asks look already answered: 1, 2, 5, 6".
> Each flag opened and read:**
>
> | ask | flagged against | why it stays |
> |---|---|---|
> | 1 | 08-14 "For Tata AIG, it will be the Tata AIG line" (NARROW - GPA was our reading, index says so); 08-19 "PA policy will take health Grid PA section" (AMBIGUOUS - her 08-25 sheet says 0.05) | CONTESTED between her 08-19 words and her 08-25 sheet; the ask quotes both and asks which. |
> | 2 | 08-14 "Tata AIG line" (NARROW, x2) | The Tata AIG line IS what we applied (5%); her sheet has 4%. The ask quotes the line back and asks which figure. |
> | 5 | 08-25 "entire net premium... 17.5" (AMBIGUOUS - settles this policy only); 08-11 "divided by the tenure" (NARROW); 08-12 "added a description and a Remark Column" (NARROW) | CONTESTED rule (C-04). The ask states the July answer as settled and asks only about the NEXT policy. |
> | 6 | 07-10 "if the partner does any fresh policy in that quarter, we usually release" (AMBIGUOUS vs grid note 7.5%); 07-11 "even one fresh Health policy... we will release" (AMBIGUOUS); 07-15 "it's advisory" (score 6, a different topic - the domain-review tolerance) | Known CONTESTED pair (one policy vs 7.5%); reworded to quote both readings and ask which. The 07-15 hit is a keyword collision on "quarterly business", not this question. |
>
> Asks 3 and 4 raised no flag: the 15% figure and the SERNET / Adjustment
> rows exist only in the 08-25 sheet.
