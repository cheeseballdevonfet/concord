# Pre-bless meeting - agenda

**DRAFT, NOT SENT.** Concord never sends anything itself (seam (b)); a human
sends. Prepared for Tanish following finance's 2026-07-10 reply, in which
finance asked: *"please lets have a meeting before you lock the engines."*

Agreed. We will not freeze the calculation engine until the items in Section A
are closed. Below, "the grid" means the July-2026 referral grids; "the sheet"
means the two Excels sent on 10 July.

---

## Before the meeting - one request

**Please send the referral grids as an Excel file (or the exact cell values).**

They were mentioned as attached twice in the last mail (under B3 and C2), but
only the two format sheets came through - the grids themselves were not
attached.

This is the single thing blocking us. We can read the PDFs, but in the Motor
table about a third of the rate rows, and in the Health table about a quarter,
do not line up with their row labels when extracted - so we would have to
*guess* which rate belongs to which insurer. We will not guess a rate. With the
verbatim cell values we can prove our engine matches yours to the last paisa
before anything is locked.

---

## Good news first - two things are now proven

1. **Your formula and ours agree exactly.** We took a real row from the Master
   Payout sheet you sent (Health, Tata AIG, net premium 38,673, rate 24%) and
   recomputed it independently. We get 7,865.694915... gross, 1,415.825084...
   GST, 9,281.52 payable, 157.313898... TDS, 9,124.206101... net payable - the
   same values your sheet carries, to twelve decimal places.

2. **We will not double-count the partner slab.** We checked 19 cells across
   both grids: every one satisfies `085 cell = 07 cell x 85 / 70`. The slab is
   already baked into the printed rate, exactly as you said. (Life is the one
   exception - its rates are identical in both grids, which matches your answer
   to D1.)

---

## Section A - money-critical. We cannot lock the engine until these close.

**A1. Which partner type reads which grid?**
Your last mail says Type 1 = the 70% grid, Type 2 = the 85% grid. Your mail of
8 July said the opposite. Please confirm the direction once, in writing, so we
can pin it: **Type 1 = 70% = the "07" grid; Type 2 = 85% = the "085" grid.**
Is that right?

*(This decides which grid every partner is paid from, so "it does not matter"
is unfortunately not an option for us - a partner on the wrong grid is paid the
wrong amount on every single policy.)*

**A2. What are "Regular" and "SAAS" in the Master Payout sheet?**
Your live sheet's `Partner Type` column contains `Regular` and `SAAS`, not
Type 1 / Type 2. Every `SAAS` row shows a 0% rate and zero payout.

- Are `Regular`/`SAAS` a *separate* attribute from the 70%/85% slab, or the
  same thing?
- Does a `SAAS` partner always earn zero referral fee?
- Can a partner be, say, `Regular` **and** on the 85% slab?

*(We must get this exactly right. Our current model has a partner type
labelled "Type 2 (SaaS)" which, under A1, is the **highest**-paying slab. If
someone mapped a real SAAS partner onto it, we would pay them 85% where you pay
them zero.)*

**A3. Rounding - your sheet and our engine disagree by one paisa.**
You confirmed "we round each figure to paise". Your sheet actually keeps the
full unrounded number and only *displays* two decimals; its totals add up the
unrounded values. We currently round the gross referral first and take GST and
TDS from the rounded figure.

On the 7 real rows you sent, 5 differ by one paisa - sometimes ours is higher,
sometimes lower:

| Row | Ours | Yours |
|---|---|---|
| Master Payout, Health 24% | 9,124.20 | 9,124.21 |
| Partner MIS, Health 5% | 891.42 | 891.43 |
| Partner MIS, Motor 15% | 89.81 | 89.80 |
| Partner MIS, SME 12% | 2,112.40 | 2,112.39 |

Which is authoritative?
- **(a)** Round only at the end, like your sheet. Matches you exactly; but an
  individual partner's MIS rows may not visibly add up to the total.
- **(b)** Round each figure to paise, like we do now. Every row a partner sees
  foots exactly; you and we differ by up to a paisa per row.

**A4. TDS - the two edge cases.**
You confirmed TDS is decided by individual vs organisation, not by GST
registration, and that it is taken on the base referral before GST. Two cases
the answer did not reach:

- An **organisation that is not GST-registered** - 1% or 2%?
- A **GST-registered individual** - 1% or 2%?

**A5. Motor - which premium does the rate multiply?**
Two of your documents disagree, and this changes the payout by a large factor:

- The **grid** (Motor note 5, in both grids) says: *"For OD + TP policies, the
  payout will be calculated only on the OD component. For TP-only policies, it
  will be calculated on the net premium."* No mention of vehicle class.
- Your **6 July** matrix says: Private Car uses OD for bundle/OD/comprehensive,
  but **Two-Wheeler, Commercial and MISD-PCV use Net Premium for everything**.

Which applies? Specifically: for a **two-wheeler comprehensive** policy, do we
pay on the OD component or on the net premium?

*(Until this is answered, every motor policy stays on HOLD - we will not guess.)*

**A6. Is the grid document the rule, or is current practice the rule?**
There are at least four places where the written grid and what you actually do
diverge. You have already told us two of them:

| The grid says | You told us |
|---|---|
| "Individual Personal Accident Policy will be 5%" | all PA is paid 15% fresh / 12% renewal |
| "Payouts will be lower by 5% absolute on EMI & Discounted Plans" | "we have not done this so far" |
| 50% held "until we get 7.5% Fresh business out of partner's total ... quarterly" | "if the partner does any fresh policy in that quarter, we usually release" |
| "Referral Fees **shall be paid only** wherein there is Minimum 30% Fresh ..." | (unknown whether enforced) |

We can build either, but not both. **When the grid and practice disagree, which
one should the platform follow?**

---

## Section B - needed before Motor, Life and SME can be paid at all

**B1. Data we do not currently receive.**
To pick the right rate we need two fields that are not in the data today:

- **PPT (Premium Paying Term)** - the Life grid's columns are 0, 5, 6, 7, 8, 9,
  10-14, 15+. Where does PPT come from on a policy? And what rate applies to a
  policy with **PPT of 1, 2, 3 or 4** - there is no column for those.
- **Vehicle Type** (private car / two-wheeler / commercial / PCV) - this is
  what decides the motor OD-vs-Net question in A5.

**B2. Life annuity rates.** Our question D4 was not answered, and our own
assumption was wrong. We had written "RP Annuity = 1% flat". The grid shows
Tata AIG at 1% for PPT 0 but **4%** for PPT 5 and above; Bajaj Allianz at
0.75% with a 1.50% renewal; SBI Life at 0%. Please confirm the annuity block
from the Excel.

**B3. The SBI / New India / United age matrix.** Three bands (under 45; 45-59;
60 and above). Please confirm from the Excel, and tell us:
- Is "age" the **proposer's** age or the **eldest insured's**?
- Is a person aged exactly **45** in the "under 45" band or the "45-59" band?
- Is a person aged exactly **60** in the "45-59" band or the "60 and above" band?

**B4. HDFC health - five variants, one identifier.** You told us Optima Secure
appears in Plan Type. How do we tell the other four apart from the data:
"Other than OS", "Non-Preferred (Deductibles)", "Non-Preferred (Non-Deductibles)
Optima Secure", and "Non-Preferred (Non-Deductibles) other than OS"? And the
"Non-Preferred (Deductibles) = 15%" row - which sum-assured band and which
transaction type does that 15% apply to?

**B5. SME Cat A / Cat B - insurer or customer?** Your answer said "Cat A will
be all the private limited companies, and Cat B will be PSU companies". Your
SME grid's Cat B column header reads "United India, New India" - which are
insurers. So: does Cat A/Cat B describe **the insurance company**, or **the
customer's company type**? (For Motor it is clearly the insurer.)

**B6. Cat A / Cat B changes monthly.** You said membership "can change on month
on month basis". We also noticed Chola, Iffco Tokio and Magma are Cat B in the
Motor grid but Cat A in the SME grid. So we will treat the category as part of
each month's grid, per product - not as a fixed property of an insurer. Is that
right, and will each monthly grid always carry the full category lists?

**B7. Large SME cases - restating our question F2 plainly.**
Your SME grid, note 3, says: *"Please discuss one to one on email only for the
payout on cases above INR. 10 Lakh Premium and above with SIBL Team."*

What we are asking is simply:
- When an SME policy's **premium** is 10 lakh or more, should our system
  **stop and wait for a human decision** instead of paying it automatically?
- And is that 10-lakh threshold measured on the **premium** (not the sum
  assured)?

**B8. Declined and terrorism cases.** The grid says declined cases earn NIL and
there is no payout on terrorism. **How do we recognise these in the data you
send us** - is there a column, or is it a manual review?

**B9. Code-change cases.** You said "code change" appears under Plan Type. The
rule is that the first-year renewal pays NIL, later renewals pay per grid.
**How do we tell a first-year code-change renewal from a later one?**

---

## Section C - can be deferred, but must be logged

**C1. Age 60+ renewals = 6%.** The note sits underneath the whole health table,
not against the Care row. Does it apply to **every insurer's** health renewals,
or only Care? Also: it reads 6% in **both** grids, whereas every other cell
differs between the 70% and 85% grids. Is 6% genuinely the same for both
partner types?

**C2. The Life "PLUS" incremental benefit.** The table header says "(Except
Renewals)", which answers one part. Still open:
- Is the extra 0.25%-1.75% **added to** the base grid rate?
- Is "Quarterly Insurance Premium" the premium the **partner** collected in
  that financial quarter (Apr-Jun, Jul-Sep, Oct-Dec, Jan-Mar)?
- A quarterly premium of exactly Rs. 50,000 - does it fall in the "Upto
  Rs. 50,000" band or the "Rs. 50,000 - Upto Rs. 1.00 Lakhs" band?

**C3. The 50/50 renewal hold and the minimum-business gate.** These, and the
PLUS table above, all depend on totalling a partner's business over a quarter
or a financial year. Our platform currently calculates one policy at a time, so
this is new machinery. Before we build it:
- The 50% hold: assessed **per partner per quarter**, not per policy - correct?
- What exactly releases the held 50%: **any** fresh policy in the quarter, or
  **7.5% of the partner's total business** being fresh (as the grid says)?
- The 30%-fresh / 70%-renewal test: is it a **hard gate** that suppresses the
  partner's entire referral fee if missed, or an advisory target? And is it
  assessed at quarter end or financial-year end?

**C4. EMI / discounted plans.** You said this is flagged manually, and that a
rate should floor at 0%. We still need the core reading confirmed: "lower by 5%
absolute" means **subtract 5 percentage points** (so 29% becomes 24%), rather
than multiply by 0.95 (which would give 27.55%). Correct?

Since it is a manual flag that changes money, we will record who set it and
when, in the audit log.

**C5. Grid versioning.** Confirmed: a full grid arrives monthly, effective for
that calendar month, even when nothing changed. One question: if a month's grid
never arrives, should we **hold** that month's policies, or carry the previous
month's grid forward?

---

## What we will do straight after the meeting

1. Load the verbatim grid Excel and prove, cell by cell, that our engine
   reproduces your Master Payout figures to the paisa.
2. Only then freeze the calculation logic.

Nothing is paid, and no grid is loaded, until both are done.

Thanks & regards,
TANISH
