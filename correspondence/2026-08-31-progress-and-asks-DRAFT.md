# Progress + five asks - reconciliation, statements, motor (2026-08-31)

> **STATUS: SCHEDULED, NOT YET SENT - Gmail 'Send scheduled for Tomorrow,
> 8:00 AM' = 2026-09-03 08:00 IST, To Pooja, Rashi, Deepak, Kunal, Srinivas
> (Tanish's screenshot, 2026-09-02 evening; stamped SENT only when seen).**
> Earlier plan: Tanish will send it 2026-09-01 ~08:00 IST
> (his word, 2026-08-31 evening; the send itself is his act - the
> send-state home, WORKLOG section 2, records the plan and will record
> the send when SEEN). Progress paragraph UPDATED the same evening after
> the live reconcile ran on both instances (s107 follow-on 10) - the
> asks are UNCHANGED; ask_check re-run on the final text, stamp below.
> For Tanish's own send from his own mail
> (seam (b) - the platform sends nothing). Consolidates, per the
> one-mail-a-day rule: the recon stage-1 asks, ASK-MOTOR-1 (the five
> future columns), the motor-category ask (folded verbatim-in-substance
> from `2026-08-28-motor-asks-DRAFT.md`, whose ask_check vetting stands),
> and a nudge on the four open asks of 2026-08-27. Written the day Pooja
> pinged for progress (`2026-08-31-pooja-progress-ping.md`).
>
> **DELIBERATELY LEFT OUT:** (a) the two out-vs-in loss flags from the
> dry run (Care B9410060, Kotak 261873728800's sibling 261880173200) -
> real, but not yet investigated deeply enough to put numbers in front of
> the client (VERIFY BEFORE YOU STATE, client edition); (b) the
> Reliance-file-is-IndusInd question - their own book already files those
> six policies under IndusInd, so asking could read as confusion; it is
> Tanish's internal confirm, and his to raise with her if he wants;
> (c) anything about the OD/TP basis - ANSWERED, never re-asked (D-03).
>
> ask_check STAMP: at the foot of this file.

---

**Subject:** Concord - reconciliation progress + five things we need

Hi Pooja,

A progress note first: reconciliation is now live on the platform. It
reads the insurer commission statements you shared, and the July cycle
has been reconciled against them - the results, including the items
flagged for review, are on the Reconciliation screen. Most statements
read cleanly. Motor is also calculating now: 82 of the 116 July motor
policies price on the approved OD/TP basis, and the biggest block of
the remainder is the category question in item 4 below. The five
things below are what stands between us and full coverage.

**1. Two statements need a re-export.** These two arrived in formats the
platform deliberately does not parse:

- Shriram (`SHRIRAM_2026088_12_2026 4_45_09 PM.xls`) - old binary Excel
- Go Digit (`go digit.xlsb`) - binary workbook

Could we get each as .xlsx or CSV, whenever convenient?

**2. Four insurers have July business but no statement.**

| Insurer | July policies awaiting reconciliation |
|---|---|
| Manipal Cigna | 8 |
| Raheja QBE | 5 |
| Universal Sompo | 2 |
| Bajaj Allianz | 1 |

Could their commission statements be shared when available?

**3. The six motor columns.** Vehicle Make/Model already comes through
and is captured. The other five - Vehicle Age, GVW, Vehicle Zone, Total
Passengers, Vehicle CC - are not in any file we have received so far.
The system is ready for them: the day they appear in the sheet, they are
captured with no change needed on our side. When will they start
appearing in the export?

**4. Four insurers are on neither motor category list.** The Motor sheet
splits insurers into Cat A and Cat B. These four have July policies but
are on neither list, so we cannot pick a rate for them:

| Insurer | July motor policies |
|---|---|
| Bajaj Allianz | 7 |
| Zuno | 5 |
| IndusInd | 2 |
| Universal Sompo | 1 |

Which category does each fall under on motor? Three of them are already
Cat A on the SME grid, but since the categories are set per grid we did
not want to assume that carries to motor. Zuno is not on either grid. If
these are coming in the next monthly grid instead, just say so and we
will pick them up from there.

**5. The four small things from our 27-Aug mail** - the April grid,
spotting a PA policy, the 50% hold in May/June, and the KGM issue date -
whenever you get a chance.

Thanks,
Tanish

---

## ask_check stamp

Command: `python scripts/ask_check.py
correspondence/2026-08-31-progress-and-asks-DRAFT.md`
Run 2026-08-31: **5 asks vs 413 recorded answers, exit 1, 3 flagged
(asks 2, 3, 4). Every flag opened. All three survive.**
**RE-RUN 2026-08-31 evening on the FINAL text** (progress paragraph
updated post-live-reconcile; asks byte-unchanged): **same result - 3 of
5 flagged (2, 3, 4), the identical sources; every survival below
stands.**
**RE-RUN 2026-09-02** (the 09-01 08:00 send slipped; progress paragraph
refreshed to say motor is calculating - 82 of 116 price - since the
release went LIVE on both instances 2026-09-02; asks byte-unchanged):
**same result - 3 of 5 flagged (2, 3, 4), the identical sources; every
survival below stands.**

- **Ask 2** (missing statements) flagged on Pooja's 2026-08-25 line
  asking Rashi to "share the commission statements from the insurance
  company to Tanish" - the index's own status is "STILL OPEN: owed by
  Rashi", and the tool itself classes it "a chase is legitimate". Rashi's
  2026-08-26 drop covered 13 insurers; this ask names exactly the four
  still missing. A follow-up, not a re-ask. SURVIVES.
- **Ask 3** (the five future columns) flagged on Pooja's own 2026-08-27
  request mail - the very mail this ask answers. The index row's own
  remainder says it: "Five of the six are in NO file she has sent...
  Only Vehicle Make/Model exists." Asking WHEN the columns will appear
  is the unanswered half of her own request. SURVIVES.
- **Ask 4** (motor categories) raised the same three flags the
  2026-08-28 draft's stamp vetted, and the vetting stands: (1) "assign
  the categories only as per the grids" is the reason FOR the ask -
  membership comes only from each grid's explicit lists, and these four
  are on neither of the motor book's two row-4 strings, read in full;
  (2) "We will have the categories in the monthly grids" is accommodated
  by the mail's own closing line; (3) "Cat A. added in new grid
  attached" is explicitly SME - and measured, an SME category cannot
  transfer to motor (Magma, IFFCO Tokio and Chola are each motor CAT_B
  but SME CAT_A). SURVIVES.
- Asks 1 (re-exports) and 5 (nudge on the four open 27-Aug asks - a
  reminder of OUR standing questions, not a re-ask of anything answered)
  scored clean.
