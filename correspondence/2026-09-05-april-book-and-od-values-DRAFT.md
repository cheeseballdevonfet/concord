# Reply to Pooja's 03-Sep answers - the April book, and three OD values (2026-09-05)

> **STATUS: DRAFT, NOT SENT.** For Tanish's own send from his own mail
> (seam (b) - the platform sends nothing). Reply-all on the thread of her
> 2026-09-03 17:53 answers
> (`2026-09-03-pooja-answers-RAW.md` / `-ANSWER-LOG.md`).
>
> **WHY EACH ITEM IS HERE.** Item 1 ANSWERS a question SHE asked us, so it
> is not an ask at all. Item 2 is the ONE new ask: her answer 5.1 delivered
> the book but her sentence ("the April grid") and the file's own name
> (AMJ = April-May-June) disagree, and the two readings carry different
> rates. Item 3 is a data correction on her own sheet values, first
> measured 2026-08-31 (MOTOR-OD-DATA-1) and re-measured on the live
> database today - it has never been put to her, and the backlog says it
> rides with the next batch rather than going alone.
>
> **DELIBERATELY LEFT OUT:**
> (a) The Go Digit two-wheeler TP question (GODIGIT-2WTP-1). Measured
>     today before writing: all SIX held policies are XLNC, TYPE_2, and on
>     the 85% book BOTH candidate rows read 27.0000 - so her answer would
>     not change a rupee of them. It only bites on the 70% book (22% vs
>     23%), where no such policy exists yet. Asking now would spend her
>     attention on a rule that changes nothing today; it also looks
>     releasable from our side (see the ledger).
> (b) The four missing insurer statements and the six motor columns - both
>     ANSWERED on 03-Sep. Re-asking either is a rule violation.
> (c) The 50% May/June hold - answered (5.3); it is our config change, not
>     her question.
> (d) Anything about layouts, categories or the platform's internals.
>
> **ask_check STAMP:** at the foot of this file.

---

**Subject:** Re: Concord - the April book, and three motor OD values

Hi Pooja,

Thank you - that clears all five. Your Cat A answer is already in: Bajaj
Allianz, Zuno, IndusInd and Universal Sompo now price on the motor grid, so
fifteen more July policies have moved from held to calculated.

Three small things.

**1. The two statements - yes, converting them is exactly what we need.**
If each is opened in Excel and saved as .xlsx (File > Save As), or exported
as CSV, the platform reads them as they are. Nothing else is needed from
your side, and no change is needed at ours.

**2. The April book - which months does it cover?** The file you attached
is named *Referral Grids AMJ ... 2026_07*, and AMJ reads as April-May-June.
It is not the same book as the May-June one you sent earlier - a couple of
examples: in the attached book Manipal Cigna and Iffco Tokio share a single
row at 18% below 10 lakhs, where the May-June book lists Manipal separately
at 22%; and on motor, four-wheeler TP-only reads 32% against 30%. Since the
rates differ, we would rather ask than assume: does the attached book apply
to **April only**, with the May-June book taking over from May? Or does it
cover all three months?

**3. Three motor policies where the OD amount looks GST-inclusive.** On
these three, the OD amount is exactly 1.18 times the net premium:

| Policy | Insurer | OD amount | Net premium |
|---|---|---|---|
| 2302208785952800000 | HDFC ERGO | 15,598.00 | 13,219.00 |
| 2302208792083300000 | HDFC ERGO | 3,892.00 | 3,298.00 |
| D280319913 | Go Digit | 8,016.83 | 6,793.92 |

An OD policy is paid on the OD amount, so taking these figures as they
stand would pay more than it should. Could the OD values be corrected at
your end? The three are held until then - nothing has been paid on them.

Thanks,
Tanish

---

## ask_check stamp

Command: `python scripts/ask_check.py
correspondence/2026-09-05-april-book-and-od-values-DRAFT.md`
Run 2026-09-05: **3 asks vs 421 recorded answers, exit 1, 2 flagged (asks
2 and 3). Every flag opened at its own file:line and read. Both survive.**

- **Ask 2** (which months the April book covers) flagged at score 10 on
  HER OWN 03-Sep answer 5.1 - the very answer this asks about. The index
  row's own remainder IS the question: it records that the file is named
  AMJ, that its Health and Motor differ from the May-June book, and that
  "WHICH MONTHS IT GOVERNS is unanswered and decides real rates". Asking
  the unanswered half of her own answer is a follow-up, not a re-ask.
  SURVIVES.
- **Ask 3** (three OD amounts that look GST-inclusive) flagged three
  times, all on shared tokens (net / premium / policy / motor / hdfc /
  ergo), none on the subject:
  (a) `pooja_reply_mail_recieved_25aug2026.md:21` is her answer to our
      ask 6 - a multi-year HEALTH policy priced at 17.5% on the full net
      premium. Nothing about a motor OD amount.
  (b) `2026-07-11-finance-reply-blockers-ANSWER-LOG.md:73` is row 1.3,
      the motor OD/TP BASIS matrix ("Motor grids are sometimes tricky").
      That settles WHICH figure the rate applies to - OD for PVT-car
      bundle/OD/comp, net for TP. This ask is not about the basis; it is
      that the OD FIGURE ITSELF carries GST. Her matrix is the reason a
      wrong OD value matters, not an answer to it.
  (c) `2026-08-11-consolidated-open-asks-ANSWER-LOG.md:124` is row 21,
      multi-year tenure. Unrelated.
  SURVIVES.
- Ask 1 is not an ask at all - it answers a question SHE put to us - and
  scored clean.
