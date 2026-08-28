# Motor - two things needed before we can switch it on

> **STATUS: DRAFT, NOT SENT.** For Tanish's own send from his own mail
> (seam (b) - the platform sends nothing). `ask_check` was run; the result
> and every flag are stamped at the bottom of this file.
>
> **Why this mail exists.** Motor is 116 of the 189 July records - the
> biggest block of held money. Measured 2026-08-28: motor is NOT waiting on
> the client for its main rule. It is waiting on US, plus the two narrow
> items below.

## What is deliberately NOT asked (already answered, verified this session)

1. **The OD/TP basis matrix.** Finance gave it 2026-07-06 and re-stated it
   in writing at the s24 sign-off (item 1.3, approved): "PVT CAR = OD Amount
   for Bundle / OD / Package-Comp, Net for TP; Two Wheeler / Commercial
   Vehicle / MISD-PCV = Net Premium Amount for all policy types." OQ-14 is
   CLOSED on that; re-asking would be a rule violation. Verified we can act
   on it: `vehicle_type` is on 115 of 116 motor policies, and all 49
   policies that need an OD amount have one. What is missing is OURS - the
   matrix has never been loaded as config (`MotorBasisRule` = 0 rows) and no
   motor grid version has ever been activated (all four are DRAFT/ARCHIVED).
2. **The May and June motor grids.** Her 11-Aug "same applies for June"
   covers them; both books are on disk and loaded (GRID-1, s104). The 26-Aug
   draft was already corrected once for exactly this re-ask.
3. **The April grid, the PA labelling, the SERNET policy number, the
   recovery amount, and the `0239877316` date** are all in the 26-Aug mail
   and still unanswered. Not repeated here.
4. **Permission to switch motor on.** Deepak's platform-hold (D-03) was
   conditioned on the basis matrix; that condition is met. The mail states
   it as context in one line, not as a request.

## What IS asked, and what rides on it

**Ask 1 - four insurers with no motor category (15 policies).** The motor
grid splits insurers into Cat A and Cat B (Motor sheet, row 4). Measured
against the July book, these four are on neither list, so their policies
resolve no rate and hold: Bajaj Allianz (7 policies), Zuno (5), IndusInd
(2), Universal Sompo (1).

Three of them (Bajaj Allianz, IndusInd, Universal Sompo) ARE on the **SME**
category list as Cat A. **We cannot copy that across**, and this is the
crux of why the ask survives `ask_check`: measured on the live tables,
**Magma, IFFCO Tokio and Chola each sit in a DIFFERENT category on motor
than on SME.** An SME answer therefore does not settle a motor category.
Zuno is on neither list, so it is a wholly new question.

Not in the ask: **Future Generali**, which IS on the motor Cat B list,
spelled "Future Genarali" in the book. That is an alias on our side, not a
question for her.

**Ask 2 - three cells in the Motor sheet we cannot read.** Measured: none
of the three moves money today (0 live policies land on two of them; the
third is a Cat B cell on a Go Digit row, and Go Digit resolves to Cat A).
But each would the moment motor goes live, and one would pay a silent zero.
Asked now, while motor is being prepared, rather than after.

---

## The mail body (this is what gets pasted and sent)

**Subject:** Motor - two things needed before we switch it on

Hi Pooja,

We are getting motor ready to calculate. Two things we need from you first.

**1. Four insurers are not on either motor category list.**

The Motor sheet splits insurers into Cat A and Cat B. These four are on
neither, so we cannot pick a rate for their policies:

| Insurer | July policies |
|---|---|
| Bajaj Allianz | 7 |
| Zuno | 5 |
| IndusInd | 2 |
| Universal Sompo | 1 |

Which category does each fall under on motor?

Three of them are Cat A on the SME grid, but since the categories are set
per grid we did not want to assume that carries to motor. Zuno is not on
either grid. If these are coming in the next monthly grid instead, just say
so and we will wait for it.

**2. Three cells in the Motor sheet we cannot read with confidence.**

| Row | Column | What we see |
|---|---|---|
| 2W-PVT (only TP "Motor Bike" Policy - Go Digit) | Cat B | 0% |
| PCV - 3 Wheeler - Royal Sundaram | Cat B | 0% |
| CV - GCV - HDFC | Cat B | 25%, but the note beside it reads 26% |

For the first two, is the referral genuinely nil for that combination, or is
the rate simply not filled in?

For the third, which is right - 25% or 26%?

None of these three changes any July payout as things stand, so there is no
rush at your end. We are asking now because they would matter the moment
motor goes live, and we would rather have your answer than assume one.

Thanks,
Tanish

---

## ask_check result - RUN, exit 1, every flag opened

Command: `python scripts/ask_check.py
correspondence/2026-08-28-motor-asks-DRAFT.md`
Result: **2 asks checked against 413 recorded client answers; 1 ask flagged
with 3 candidate answers. Exit 1.** Ask 2 drew no flag.

All three flags landed on Ask 1, and **all three are about the SME grid,
not motor.** Each was opened and read before this draft was finalised:

1. `correspondence/2026-07-11-finance-reply-blockers-ANSWER-LOG.md:85`
   (item 2.5, score 7) - "All the categories in the grid that have different
   names are insurance companies", plus **"Please follow the grids and
   assign the categories only as per the grids."**
   **Does not answer the ask - it is the reason FOR the ask.** Her own
   instruction is that membership comes only from each grid's explicit
   lists and is never derived. These four insurers are on no motor list, so
   the only compliant move is to ask. The same log's item 2.6 records
   category membership as per-product, per-month grid DATA.
2. `correspondence/11jul2026_mail.md:61` (mail dated 2026-08-11, score 7) -
   item 23, "IndusInd and Shriram on SME - we do not see rates for these in
   the grid; what rate applies? --- Cat A. added in new grid attached."
   **Explicitly SME.** Does not speak to motor.
3. `correspondence/14aug2026_pooja_answers_mail.md:15` (score 7) - item 4,
   which names its own scope: "**the SME grid** splits insurers into
   Category A and Category B ... --- It will come under Cat A. (will be
   added in Grid going forward)". **Explicitly SME.** Does not speak to
   motor.

**Why the ask survives all three, measured not argued:** on the live
membership tables, three insurers carry a DIFFERENT category on motor than
on SME - Magma, IFFCO Tokio and Chola are each motor CAT_B but SME CAT_A.
An SME category therefore cannot be transferred to motor as a matter of
fact, not just of caution. Zuno appears on neither grid's list at all.

### Second run, after the rationale was written (exit 1, 3 flags)

Re-running scored Ask 1 HIGHER (11), because the checker was matching my own
justification text in the mail body. Two of the three flags were new and
both were opened:

4. `correspondence/2026-07-11-pooja-blocker-answers-reply.md:200` (score 11)
   - **we already put the Chola / IFFCO Tokio / Magma divergence to her on
   2026-07-11** and she answered "Yes. We will have the categories in the
   monthly grids." The PRINCIPLE (per-product, per-month, read from the
   grid) is settled and this draft relies on it - but it gives no category
   for these four insurers. **This flag improved the mail:** explaining the
   divergence back to her is re-telling her own July answer, which is
   teaching, not asking. That sentence was cut to one short clause, and a
   line was added offering the answer she may actually prefer - "if these
   are coming in the next monthly grid, say so and we will wait."
5. `correspondence/2026-07-10-finance-reply-grid-calc-rules-ANSWER-LOG.md:185`
   (item E3, score 9) - "It changes based on the insurance companies' rates.
   It can change on month on month basis as well." The log's own status on
   that row is **"NEW (membership NOT confirmed)"**. Confirms the ask.

**Considered and deliberately not relied on:** the same log's item E4 -
"named-insurer overrides beat the category cell" ("correct... And this rates
are not static"), giving precedence named insurer > category > default. All
three cells in Ask 2 sit on NAMED-insurer rows, so E4 arguably makes their
Cat B value irrelevant and points at the Cat A figure beside each (Go Digit
27%, Royal Sundaram 18%, HDFC "26%"). That is a DERIVATION on the money
path, which the no-silent-wrong rule forbids acting on. The cells still
literally read 0%, and under D-08 a 0% cell is a real zero. So Ask 2 stands
as written - "genuinely nil, or not filled in?" - and E4 is recorded here so
a later session does not re-derive it and think it settled.

Residual noted honestly: if she replies "same as SME for all four", that is
a valid answer and closes it - the point of the ask is that we did not
assume it.
