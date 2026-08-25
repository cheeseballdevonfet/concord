# Consolidated query mail - every open question, in one place

> **STATUS: SENT by Tanish** (his own mail - a human send; seam (b)
> untouched), between 2026-08-19 and 2026-08-25. The send was stamped LATE,
> on 2026-08-25, on the evidence of Pooja's item-by-item reply
> (`pooja_reply_mail_recieved_25aug2026.md`); the send-state home is
> `docs/WORKLOG.md` section 2. Her answers are triaged in
> `2026-08-25-pooja-answers-ANSWER-LOG.md`.
>
> **Suggested recipients:** Pooja, cc Rashi and Deepak (item 1 is Deepak's,
> item 17 is Rashi's).
>
> **DO NOT PASTE THIS FILE INTO GMAIL. Paste
> `2026-08-19-consolidated-queries-PASTE.html`** (open in a browser, Ctrl+A,
> Ctrl+C), or `-PASTE.txt` for a plain-text send. `-PASTE.md` is the same
> body as clean markdown, for reading and editing - it carries the same
> scrollbar caveat as this file if it is RENDERED and pasted. Pasting a RENDERED markdown
> page drags the renderer's own wrapper along - a div with a fixed width and
> `overflow:auto` - so the body lands in its own scrolling box on top of
> Gmail's. The PASTE files set no width/height/overflow/white-space and use no
> pre, code or table tags, so nothing can carry a scrollbar. This markdown
> stays the source of record; regenerate the PASTE files from it if the body
> changes.
>
> **EVERY FIGURE MEASURED FIRST-HAND** off the loaded July book
> (`Tanish_July_test Files.xlsx`, md5 `797364752b9b07768ad4d1b08ccab81a`) and
> the two July grid books. Where local and hosted differ by the one Go Digit
> motor policy `D260866247` (Rs 9,817, MMPL - Naman Pansari), the **HOSTED**
> number is quoted, to stay consistent with the 14-Aug and 15-Aug mails.
>
> **Tone:** every item ASKS. Nothing explains how the platform works, corrects
> anyone's terminology, or points out that an earlier answer conflicted.

---

## REVISION 2 (2026-08-19, after an adversarial verification sweep)

Revision 1 had thirteen asks. A 22-agent sweep re-read the whole
correspondence record against each one, with a skeptic trying to break every
"already answered" claim, plus two completeness critics. **I re-verified every
finding below first-hand before changing a word** - opening each cited file at
each cited line - because a subagent claim is a claim.

### THREE OF MY OWN ASKS WERE RE-ASKS. She had answered them on 2026-08-11.

The answers are in `correspondence/11jul2026_mail.md` - **the filename says
July, the mail is 2026-08-11 21:29** (its header reads "Tue, Aug 11, 9:29 PM";
2026-07-11 was a Saturday). That misleading name is why I missed it, and why
the 15-Aug mail missed it too.

| Was asked as | Her answer, verbatim, 2026-08-11 | What is ACTUALLY still open |
|---|---|---|
| "Fresh Multi-Year - full premium or one year's share?" (old ask 5) | item 21: *"will come under Fresh. And the net premium will be divided by the tenure of the policy(e.g Tenure). Will be provided to you under the remark"* | **the tenure NUMBER** for `2800000046893900 000`. `PT` and `PPT` are empty on all 252 rows and the promised remark column is not in our copy. Now ask 6. |
| "Zero-rate portability - pay nothing, or is there a rate?" (old ask 3) | item 17: *"Portability. As I mentioned in earlier mails, it was a special case. By rule it will be 0 only. Special case will be handled partner to partner basis."* | **only whether management has confirmed**, so the three can close. Her 08-12 line put them on hold "for now ... if management confirms". Now ask 4, trimmed to that. |
| "GSTIN and state for GNC" (old ask 9) | item 6: *"these yet to be updated in our API. Few confirmed GST are 'Arya Chanakya Securities And Commodities', ' Clement Rosario'. Other details are yet to be received from sales to confirm it."* | **whether GNC is GST-registered AT ALL** - now a money question, see below. Now ask 9. |

### FOUR NEW ASKS, each one money that is about to move or is missing

Every figure re-measured this session, not taken from the sweep.

1. **The book we ran July from may be the wrong sheet.** The workbook has two
   visible sheets. We loaded `Master Final Sheet` (252 rows) because she named
   it. `final Sheet` holds **266 rows - 14 policies that are not in the sheet
   we ran**, Rs 3,81,830.19 of net premium. Ten are Tirupati (no payout,
   D-04), but **four belong to paying partners**: Panam Capital Market LLP x2
   (Rs 10,552 + Rs 1,159), Bonvista Financial Services (Rs 2,246) and Abchlor
   Technology Solutions (Rs 33,771.19) - **Rs 47,728.19 that may simply be
   missing from July.** `final Sheet` is also the ONLY sheet carrying
   `Policy Start Date`, the column her own June-dated-policy rule keys on.
   Verified by opening both sheets and diffing the policy numbers.
2. **Seven health renewals may be priced too high.** Both July grid books
   carry the note verbatim: **"Note: Renewals for Ages 60 and above = 6%"**,
   and the health grid has a live `age_sa_band` dimension. **No policy in the
   July book carries a customer age** - measured, 0 of 143. So seven health
   renewals (Rs 2,57,976 premium, 6 paying partners) are priced at 8.0%, 10.0%
   and 10.5% today, and if any of those insureds is 60 or over the correct
   rate is 6%. They sit inside the 40 policies already approved and ready to
   pay. The scope half WAS answered, ambiguously, on 2026-07-11:
   *"Unless explicitly mentioned otherwise, it will remain 6% for all
   insurers. (where categories are not mentioned in the grid)"* - that
   trailing parenthesis reads either as an aside or as a restriction, and the
   ledger flagged it for one confirming line that was never sent. So the mail
   QUOTES her sentence back and asks which reading it is, rather than
   re-asking the question.
3. **We may be adding GST to a partner that is not registered.** GNC Online
   Services Private Limited prices one July record (`35018302202600`) with
   **Rs 926.94 of GST added**, because our master holds `gst_registered=True`.
   Her 11-Aug answer names GNC as one of the partners whose GST status is
   unconfirmed, and their own 7-Aug API data showed it as Non-GST.
4. **We may be deducting the wrong TDS.** Her 11-Aug item 7, verbatim:
   *"Until then, we will be giving them 1%."* - for six named partners we hold
   at 2%. One of them, **Clement Rosario, is live in the July payout** and is
   deducted at `tds_pct 2.00` (Rs 36.19). Small in rupees today; it is an
   instruction on record that we have not applied.

Plus one softer addition: their own July working. `RATE TO POSP` and
`AMOUNT TO POSP` exist as columns and are **empty on all rows of both
sheets** (verified). For June their filled-in figures are what let us check
the engine to the paise; for July there is no independent check at all behind
Rs 1,40,967.90.

### CHECKED AND DELIBERATELY LEFT OUT

- **PSU health age rows (a claimed Rs 85,477)** - STALE. Measured: the July
  book has no SBI, New India, United India or National policy at all. Not a
  July question.
- **A claimed "Rs 11,155.75 already withheld from 6 partners"** - does NOT
  hold locally: `CommissionHold` is **0 rows**, though `RENEWAL_HOLD_PCT` (50)
  is live and effective 2026-07-01. It may be true on hosted, which I cannot
  read from here, so no number is quoted anywhere in the mail.
- **Cap2H Technology, Dhan Ensure IMF, Insurance Mantri** - the other three
  partners with unconfirmed GST. None is in the July payable set, so no
  document goes out for them this month. Held for the next round.
- **Form 16 format, the downloadable master ledger, the invoice spec
  O-1..O-9, the BeyondSure logo** - all genuinely open and all product-scope
  with no July money. They belong in a scope conversation, not in a mail whose
  first section is "what is holding July money".
- **The pre-2026 GST/TDS config gap, and the two remaining Care Health travel
  geographies** - Rs 0 today on the live book, by measurement.
- Already answered, so never re-asked: `Kalparuksha (GM Finance)`;
  `BIKI BANERJEE` (her own 10-Aug sheet, column F: *"This is a employee
  business thus this will come under Tirupati"*); the seven partner names she
  spelled out on that same sheet; the D-4 recon tolerance; D-15..D-19; SME
  `Rollover` and Shriram (0 July rows); life annuity and Life PLUS (no life
  business at all); `Flexasst`.

## ask_check STAMP - run 2026-08-19, all 17 asks cleared

`python scripts/ask_check.py correspondence/2026-08-19-consolidated-queries-PASTE.md`
-> exit 1, **11 of 17 asks flagged** against the 375-row
`docs/CLIENT_ANSWER_INDEX.jsonl`. Every flag was opened at its cited
`file:line` and read. **None is a re-ask.** What each flag actually was:

| Ask | Flagged because | Verdict on reading it |
|---|---|---|
| 2 | she names the `Partner naming` sheet | She gives the LOCATION, never the values, and our copy has no such sheet. The ask is the FILE. STANDS. |
| 3 | shares words with her June duplicate-policy answer | **Checked first-hand:** `11jul2026_mail.md:38` answers item 12 - SEVEN policies appearing twice in the JUNE file under two partners. Different month, different problem, nothing to do with which SHEET July runs from. STANDS. |
| 4 | "Hold policy for review for now" | That is the rule, and D-26 registers it. The ask is only whether management has now confirmed. STANDS. |
| 5 | the Optima-Secure / Plan Type answer | Settles ONE of three axes; preferred and deductible remain, and she offered a call. STANDS. |
| 6 | the divide-by-tenure rule | D-25. The ask is the tenure NUMBER, which she promised "under the remark" in a file we do not have. STANDS. |
| 8 | the 6% note answered AMBIGUOUSLY | Exactly why the mail QUOTES her sentence back instead of asking cold. STANDS as reworded. |
| 9 | "yet to be received from sales to confirm it" | That IS the answer - GNC is unconfirmed - which is what makes adding GST to it a live risk. STANDS. |
| 11 | two Kolkata answers on record | The index carries the Mumbai one too (`27ABHCS7367M1ZI`, AMBIGUOUS). C-01 is genuinely CONTESTED, and the rule is to ask for the one confirming line. STANDS. |
| 15 | "Keep it separate for now." | **Checked first-hand and it changed the record:** our sent mail ends at "Is that one policy or two?", so those words are HERS (D-27). But they are an INTERIM handling - on 2026-08-12 she said her team is reviewing and she would revert. A status chase is exactly right. STANDS. |
| 16 | Deepak's "cancellation clawback first" | A PRIORITY, not a rule. Zero rows in 375 give any clawback mechanics. STANDS. |
| 17 | "any fresh policy in that quarter" vs grid note 9's 7.5% | Two different release tests that pay differently - which is precisely what ask 17 puts to Rashi. STANDS. |

Six asks (1, 7, 10, 12, 13, 14) drew no match at all.

---

**Subject:** Concord - all our open points in one place

Hi Pooja,

Thank you for the two answers this morning - the PA line and policy
7700057776 are both clear and we have taken them in.

You asked for everything we are waiting on in one mail, so here it is. Some of
these you may have seen before; they are repeated only so nothing is sitting
in a separate thread. Deepak and Rashi are copied for the two that are theirs.

The first seven are what is holding July money.

## Holding July money

**1. Motor - 94 policies, about Rs 4.78 lakh.** The largest block, on hold as
you asked, Sir. Whenever you would like to take up the motor grid, we are
ready from our side.

**2. The latest July file - 23 rows, about Rs 6.3 lakh.** You mentioned a
"Partner naming" sheet, and separately a Description and a Remark column. The
copy we are working from has four sheets - "Master Final Sheet", "final
Sheet", "Sheet1 (2)" and "Sheet1" - and none of those three. Could you send
the latest file across? The partners waiting on it are: Leaz9, LKP, Vishal
Jain, Vishal Arora, Mona Aswin Jain, Law Accumen, MMPL - Naman Pansari, SOUTH
POINT, Finoglobin Financial Services, Amar Goenka and Rajesh Thadani. For each
we need the partner type, GST registration, TDS and slab.

**3. Which sheet should we be running July from?** We used "Master Final
Sheet", which has 252 rows. The same file has a "final Sheet" with 266 rows -
14 policies that are not in the sheet we ran, about Rs 3.82 lakh. Ten are
Tirupati, but four are for partners you do pay: two Panam Capital policies,
one Bonvista and one Abchlor, about Rs 47,700 between them. Should those four
be part of July, or are they deliberately out?

**4. Three health portability policies - about Rs 94,000.** Policies
100077229600 (ICICI Lombard), 37617957202600 (Niva Bupa) and B9410060 (Care
Health). You have told us the rule is zero, and to hold them for review until
management confirms. Has management been able to confirm? Once they do, all
three can close.

**5. Two HDFC ERGO health policies - about Rs 88,000.** One is 2856 2087 9206
0300 000, portability, sum assured 15 lakh, plan name "Optima Secure". The
other is 2856 2055 1857 5703 000, renewal, sum assured 25 lakh, and its plan
name is blank in the file. Which row of the health grid should each take? You
had offered a call on the HDFC ERGO split - happy to do that whenever it suits
you, it may be quicker than mail.

**6. One number we are missing - the tenure of policy 2800000046893900 000**
(HDFC ERGO, "OPTIMA SECURE PLUS", Rs 62,221). You told us a multi-year policy
counts as Fresh and the net premium is divided by the tenure. We have applied
that; what we cannot find is the tenure itself - the PT and PPT columns are
blank on every row. How many years is this one?

**7. One row we cannot read - Rs 60,618.** Policy 12-8453-0000012384-11 under
Param Investopedia; its issue date is written 15-072026. Could you confirm the
correct date?

## Three things worth checking before we pay

These are policies that are already priced and ready, so we would rather ask
than assume.

**8. Are any of these seven health renewals for a customer aged 60 or above?**
The grid note says renewals for ages 60 and above are 6%, and the file does
not carry customer age, so we have priced them at their normal grid rates -
66192105 and 7000264409-02 (Jericho Ventures), 36481800202601 (Bluegrid),
B8460492 (Clement Rosario), 35212925202601 (Prithvi Money), 36871913202601
(Plantrich) and 36706943202601 (Param Investopedia). Also, on that note -
your reply of 11 July said it stays 6% for all insurers, "where categories are
not mentioned in the grid". Should we read that as every insurer, or only the
ones whose grid rows do not carry categories?

**9. Is GNC Online Services Private Limited GST registered?** We hold it as
registered and are adding GST to its July payout, but your note of 11 August
listed it among the ones still to be confirmed with sales. If it is
registered, could you send the GSTIN and registered state - and Arya
Chanakya's too, whenever the partner shares it?

**10. TDS for the six partners you mentioned on 11 August.** You said they
would be at 1% until the API is revised. We are holding them at 2%, and one of
them - Clement Rosario - is in the July payout. Should we move them to 1% for
this cycle?

## For the payout documents

**11. Which GST registration should the documents carry** - the Kolkata one or
the Mumbai one? We have both on file and want to print the right one.

**12. Payment terms.** What should the payout advice state - for example
"payable within 30 days of receipt"? It is the last field on the document we
do not have.

## Also open

**13. The July commission statements from the insurers.** If they have come
in, could you send them across in whatever form they arrive?

**14. Is there a July working from your side we could check against?** In the
June file the rate and amount columns were filled in, and we used them to
confirm our figures matched yours. In the July file both columns are blank.

**15. Any update on the policy number that came through with two different
customer names?** Your team was checking it.

## Two rules for the months ahead - no rush on these

**16. Cancellation and recovery.** When a policy cancels after the partner has
already been paid, how should it be handled? Four things would let us build
it: what starts the recovery, at what rate, which cycle it is recovered from,
and what happens when that partner has no further business to recover from.

**17. Releasing the 50% held for renewal-only partners.** Rashi Sir, a few
things on this: does the fresh policy have to be a health policy, does a
portability case count as fresh, and can a fresh policy in a later quarter
release an older hold? Is the threshold any one fresh policy, or the 7.5% of
quarterly business the grid note mentions - and is it measured by premium or
by number of policies? Also the 5 lakh sum insured you mentioned - is that on
the fresh policy, and does exactly 5 lakh qualify?

Once the first seven come back, July is complete.

Thank you,
TANISH
