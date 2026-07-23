# Referral grids + commission engine: what is settled, what is blocking us, and what we need to close

**DRAFT, NOT SENT.** Concord never sends anything itself (external sends are a
locked sign-off seam); a human sends. Prepared for Tanish, 2026-07-10, in reply
to finance's answers of the same date.

This is the SINGLE outbound artifact for the 2026-07-10 reply: it folds in the
pre-bless meeting agenda drafted earlier the same session (now deleted - two
near-identical outbound drafts would drift). The section ordering below doubles
as the running order for the meeting.

---

**To:** Pooja (BeyondSure Finance)
**Cc:** Rashi, Deepak
**Subject:** Referral grids + commission engine - 5 blockers to close before we lock, and one attachment that did not come through

---

Hi Pooja,

Thank you - this was exactly the level of detail we needed, and it moved us a
long way. Agreed on the meeting: **we will not lock the engine until the items
in Section 1 are closed.**

Before the questions, two pieces of good news, because they tell you our
reading of your grid is now provably correct.

**Your formula and ours agree exactly.** We took a real row from the Master
Payout sheet you sent - Health, Tata AIG, net premium 38,673, rate 24% - and
recomputed it independently from scratch. We get a gross referral of
7,865.694915..., GST of 1,415.825084..., referral payable of 9,281.52, TDS of
157.313898... and a net payable of 9,124.206101... Those are the same values
your sheet carries, to twelve decimal places. Your note 6 - *"All the above
rates (%) are inclusive of GST and are applicable on the net premium amount"* -
is now implemented exactly as written.

**We will not double-count the partner slab.** We checked 19 cells across your
two grids, and every single one satisfies `085 cell = 07 cell x 85 / 70`. The
slab is already baked into the printed rate, precisely as you said. (Life is
the one exception: its rates are identical in both grids, which matches your
answer on D1.) So we read the printed cell and apply nothing further.

One housekeeping note in the same spirit of getting this right: **we were wrong
about the PDFs.** We told you they were image-style tables that would not copy
out. They do extract - our tooling was at fault. What does *not* extract
reliably is which rate belongs to which row, and that is the problem below.

---

## The one thing blocking everything: the grids as Excel

The referral grids were mentioned as attached twice in your mail - once under
B3, once under C2 - but they did not come through. Only the two format sheets
arrived (Master Payout format, and the Partner MIS reimbursement format), and
both of those were very useful.

This is the single item holding up the engine. We can read your PDFs, but the
row labels and the rate values do not line up when extracted. In the **Motor**
table roughly a third of the rate rows, and in the **Health** table roughly a
quarter, cannot be tied back to their insurer without guessing. To give one
concrete example from the 70% grid: the rates sitting beside the `PA` label
(7.0% / 0.0% / 5.0%) actually belong to the SBI / New India / United 45-59 age
band - PA's real rates are the 12% / 10% on the following line.

**We will not guess a rate.** A guessed cell is a wrong payment on every policy
it touches. With the verbatim cell values we can prove, cell by cell, that our
engine reproduces your Master Payout to the last paisa before anything is
locked.

Could you send the grids as an Excel file, or paste the exact cell values for
both types?

---

## Section 1 - Blockers. The engine cannot be locked until these close.

Each of the five below ends with a **Decision needed** box. They are written so
you can answer them by replying inline - a call would be faster, but nothing
here requires one. There is a fill-in summary at the end of this mail if that is
easier.

Where we have offered options, we genuinely have no preference. We need one
answer, not the best answer.

### 1.1 Which partner type reads which grid?

Your latest mail says **Type 1 = the 70% slab, Type 2 = the 85% slab**. Your
mail of 8 July said the opposite. Please confirm the direction once, in
writing, so we can pin it permanently:

> **Type 1 = 70% = the "07" grid. Type 2 = 85% = the "085" grid.**

Is that correct?

You noted "this does not matter". It does, unfortunately - it decides which
grid every partner is paid from, so a partner on the wrong side is paid the
wrong amount on **every policy, every month**.

**Related, and important:** the questions we sent you on 9 July were written
under the *old* direction. So when you answered "correct" to, for example,
*"PA rates are Fresh 15% / Renewal 12% (Type 1)"*, we can now see from the grid
that 15%/12% is the **085** sheet - which under the new direction is **Type 2**,
not Type 1. We are confident you were confirming the *numbers*. But it means we
cannot safely rely on any of the Type-1/Type-2 *labels* in that thread, and we
would like to re-confirm the labelled rates once the Excel is in.

> **Decision needed 1.1** - Confirm or correct, in writing:
> *"Type 1 = 70% slab = the 07 grid. Type 2 = 85% slab = the 085 grid."*
> And: may we treat every Type-labelled rate in the 9 July thread as
> **unconfirmed** until we re-check it against the Excel?

### 1.2 What are "Regular" and "SAAS"?

Your live Master Payout sheet has a `Partner Type` column, and it contains
`Regular` and `SAAS` - not Type 1 and Type 2. Every `SAAS` row shows a 0% rate
and a zero payout (though the TDS % column still shows 2%).

- Are `Regular` / `SAAS` a **separate attribute** from the 70%/85% slab, or the
  same thing under another name?
- Does a `SAAS` partner **always** earn zero referral fee?
- Can a partner be `Regular` **and** on the 85% slab? Can a `SAAS` partner have
  a slab at all?

We are asking bluntly because of the risk. Our system currently has a partner
type labelled "Type 2 (SaaS)" which, under 1.1, is the **highest-paying** slab.
If anyone mapped a real SAAS partner onto it, we would pay them 85% where you
pay them nothing. Until you confirm the mapping, our system will refuse to
calculate for any partner whose commercial model it does not recognise, rather
than pay a number.

> **Decision needed 1.2** - Answer three things:
> (a) Is `Regular`/`SAAS` a **separate attribute** from the 70/85 slab, or the
> same thing?
> (b) Does a `SAAS` partner **always** earn a zero referral fee?
> (c) Please send the `Partner Data` sheet (or just the partner name -> type
> mapping), so we load partners from your record rather than from a guess.

### 1.3 Motor: which premium does the rate multiply?

Two of your own documents disagree, and the gap between them is large.

- **Your grid** (Motor note 5, present in *both* the 70% and 85% grids) says:
  *"For OD + TP policies, the payout will be calculated only on the OD (Own
  Damage) component. For TP-only policies, it will be calculated on the net
  premium."* No mention of vehicle class.
- **Your matrix of 6 July** says: Private Car uses OD for bundle / OD /
  comprehensive, but **Two-Wheeler, Commercial and MISD-PCV use Net Premium for
  everything**.

Those give very different payouts. Using a real row from the Partner MIS sample
you sent us - net premium 4,450, split as OD 609 and TP 3,841, at a 15% rate:

| Basis | Gross referral fee |
|:---|---:|
| On the **OD component** (609) | **77.42** |
| On the **net premium** (4,450) | **565.68** |

**Seven times the money, on the same policy.** On your sample the Motor rows all
compute on the OD column - but they all appear to be private car, so they do not
settle two-wheelers, commercial vehicles or PCV.

So, concretely: **for a two-wheeler comprehensive policy, do we pay on the OD
component or on the net premium?** And the same for commercial vehicles and PCV.

Until this is answered, every motor policy stays on hold in our system. We would
rather hold a payment than pay seven times too much. We will not guess a basis.

> **Decision needed 1.3** - For each vehicle class (private car, two-wheeler,
> commercial, PCV/MISD), state whether an **OD+TP policy** pays on the **OD
> component** or on the **net premium**. If the grid's note 5 is simply correct
> for all classes, say so and we will treat the 6 July matrix as superseded.

### 1.4 Rounding: your sheet and our engine differ by one paisa

You confirmed "we round each figure to paise". Looking at your sheet, it
actually keeps the full unrounded number and only *displays* two decimals - and
its totals add up the unrounded values. We currently round the gross referral to
paise first, then take GST and TDS from that rounded figure.

On the seven real rows you sent, five differ by one paisa. Sometimes we are
higher, sometimes lower:

| Row | Our engine | Your sheet |
|:---|---:|---:|
| Master Payout, Health 24% | 9,124.20 | 9,124.21 |
| Partner MIS, Health 5% | 891.42 | 891.43 |
| Partner MIS, Motor 15% | 89.81 | 89.80 |
| Partner MIS, SME 12% | 2,112.40 | 2,112.39 |

Because the difference changes sign, it does not wash out across a partner's
statement. Which do you want as authoritative?

- **(a) Round only at the very end**, as your sheet does. We match you exactly.
  The trade-off: the rows on a partner's MIS may not visibly add up to the
  printed total.
- **(b) Round each figure to paise**, as we do now. Every row a partner sees
  foots exactly, and each figure is defensible on its own. The trade-off: we
  differ from your sheet by up to a paisa per row.

We have no strong preference. We do need one answer, and we will implement it
with a before/after proof against your sheet.

If it helps: the reason a paisa matters is that the platform's job is to compare
our figure against yours and flag the difference. If every row differs by a
paisa, every row raises a flag, and a real error becomes impossible to spot
among them.

> **Decision needed 1.4** - Choose **(a) round only at the end** (we match your
> sheet exactly) or **(b) round each figure to paise** (every row a partner sees
> foots exactly).

### 1.5 Is the grid document the rule, or is current practice the rule?

This is the question we would most like to settle, because it decides several
others at once. There are at least four places where your written grid and your
actual practice diverge - and you told us about two of them yourselves:

| Your grid says | You told us |
|:---|:---|
| "Individual Personal Accident Policy will be 5%" | all PA is paid 15% fresh / 12% renewal |
| "Payouts will be lower by 5% absolute on EMI & Discounted Plans" | "we have not done this so far during our commission" |
| 50% is held "until we get 7.5% Fresh business out of partner's total business quartely" | "if the partner does any fresh policy in that quarter, we usually release the hold payout" |
| "Referral Fees **shall be paid only** wherein there is Minimum 30% Fresh Premium Business..." | (we do not know whether this is enforced) |

We can build either. We cannot build both, and we should not have the system
quietly follow one while your team follows the other.

**When the grid and current practice disagree, which should the platform
follow?** If the answer is "practice", we would suggest the grid be updated at
the next monthly issue so the document a partner receives matches what they are
actually paid.

> **Decision needed 1.5** - Which is authoritative: **the grid document**, or
> **current practice**? And, for each of the four rows in the table above,
> confirm which rule we should implement.

---

## Section 2 - Needed before Motor, Life and SME can be paid at all

### 2.1 Two fields we do not receive today

To pick the right rate we need two things that are not in the data we get:

- **PPT (Premium Paying Term).** Your Life grid's columns are 0, 5, 6, 7, 8, 9,
  10-14, 15+. Where does PPT come from on a policy record? And **what rate
  applies to a policy with PPT of 1, 2, 3 or 4** - there is no column for those.
- **Vehicle Type** (private car / two-wheeler / commercial / PCV). This is the
  axis the motor question in 1.3 turns on. Your Master Payout format has the
  column, so we assume it is available.

### 2.2 Life annuity rates - and a correction from us

Our question D4 was not answered, and looking again, **our own assumption in it
was wrong**. We had written "RP Annuity products = 1% flat". Your grid shows:

- Tata AIG RP Annuity: 1% at PPT 0, but **4%** from PPT 5 onwards
- Bajaj Allianz RP Annuity: 1% at PPT 0, then **0.75%**, with a **1.50%** renewal
- SBI Life RP Annuity: **0%**

Please confirm the annuity block from the Excel so we take it from your figures,
not from our misreading.

### 2.3 The SBI / New India / United age matrix

Three bands - under 45; 45-59; 60 and above. Please confirm the cells from the
Excel, and tell us:

- Is "age" the **proposer's** age, or the **eldest insured's**?
- Is a person aged exactly **45** in the "under 45" band or the "45-59" band?
- Is a person aged exactly **60** in the "45-59" band or the "60 and above" band?

### 2.4 HDFC health - five variants, one identifier

You told us Optima Secure appears in Plan Type, which handles one of the five.
How do we tell the other four apart from the data: "Other than OS",
"Non-Preferred (Deductibles)", "Non-Preferred (Non-Deductibles) Optima Secure",
and "Non-Preferred (Non-Deductibles) other than OS"?

And the "Non-Preferred (Deductibles) = 15%" row - which sum-assured band and
which transaction type does that 15% apply to?

### 2.5 SME Cat A / Cat B - the insurer, or the customer?

Your answer said *"Cat A will be all the private limited companies, and Cat B
will be PSU companies in SME."* Your SME grid's Cat B column header reads
"United India, New India" - which are insurers.

So: does Cat A / Cat B describe **the insurance company**, or **the customer's
company type**? (For Motor it is clearly the insurance company.)

### 2.6 Cat A / Cat B changes monthly - and differs by product

You said the membership "can change on month on month basis". We also noticed
that **Chola, Iffco Tokio and Magma are Cat B in your Motor grid but Cat A in
your SME grid.**

So we plan to treat the category as part of *each month's grid, per product* -
never as a fixed property of an insurer. Is that right? And will every monthly
grid carry the full category lists, so we always have them?

### 2.7 Large SME cases - our question F2, restated plainly

Apologies, our earlier wording was unclear. Your own SME grid, note 3, says:

> *"Please discuss one to one on email only for the payout on cases above INR.
> 10 Lakh Premium and above with SIBL Team"*

What we are asking is simply:

- When an SME policy's **premium** is 10 lakh or more, should our system **stop
  and wait for a human decision** rather than pay it automatically?
- Is that 10-lakh threshold measured on the **premium** (not the sum assured)?

### 2.8 Declined and terrorism cases

Your grid says declined cases earn NIL and there is no payout on terrorism.
**How do we recognise these in the data you send us?** Is there a column or a
flag, or is it a manual review each cycle?

### 2.9 Code-change cases

You told us "code change" appears under Plan Type - thank you, that is what we
needed. The rule is that the first-year renewal pays NIL and later renewals pay
per grid. **How do we tell a first-year code-change renewal from a later one?**

### 2.10 TDS - two edge cases

You confirmed TDS is decided by individual vs organisation, not by GST
registration, and is taken on the base referral before GST is added. Two cases
the answer did not quite reach:

- An **organisation that is not GST-registered** - 1% or 2%?
- A **GST-registered individual** - 1% or 2%?

---

## Section 3 - Lower priority, but we need them on record

**3.1 Age 60+ renewals = 6%.** The note sits underneath the whole health table
rather than against the Care row. Does it apply to **every insurer's** health
renewals, or only Care? Also, it reads 6% in **both** grids, whereas every other
cell differs between the 70% and 85% sheets. Is 6% genuinely the same for both
partner types?

**3.2 The Life "PLUS" incremental benefit.** Your table header says "(Except
Renewals)", which answers one part. Still open:

- Is the extra 0.25% - 1.75% **added on top of** the base grid rate?
- Is "Quarterly Insurance Premium" the premium the **partner** collected in that
  financial quarter (Apr-Jun, Jul-Sep, Oct-Dec, Jan-Mar)?
- A quarterly premium of exactly Rs. 50,000 - does it fall in the "Upto
  Rs. 50,000" band or the "Rs. 50,000 - Upto Rs. 1.00 Lakhs" band?

**3.3 The 50/50 renewal hold and the minimum-business gate.** These, and the
PLUS table above, all depend on totalling a partner's business across a quarter
or a financial year. Our platform calculates one policy at a time today, so this
is genuinely new machinery for us - we would rather build it once, correctly.

- The 50% hold: assessed **per partner per quarter**, not per policy - correct?
- What exactly releases the held 50%: **any** fresh policy in the quarter (as
  you described), or **7.5% of the partner's total business** being fresh (as
  the grid says)? See 1.5.
- The 30%-fresh / 70%-renewal test: is it a **hard gate** that suppresses the
  partner's entire referral fee if missed, or an advisory target? And is it
  assessed at quarter end, or at financial-year end?

**3.4 EMI / discounted plans.** You confirmed this is flagged manually and that
a rate should floor at 0%. We still need the core reading confirmed: *"lower by
5% absolute"* means **subtract 5 percentage points** - so 29% becomes 24% -
rather than multiply by 0.95, which would give 27.55%. Correct?

Since it is a manual flag that changes money, we will record who set it and
when, in the audit trail.

**3.5 Grid versioning.** Confirmed: a full grid arrives monthly, effective for
that calendar month, even when nothing has changed. One question - if a month's
grid never arrives, should we **hold** that month's policies, or carry the
previous month's grid forward?

---

---

## The short version - you can reply straight into this block

If the rest is too long, this is all we need to unblock the engine. Everything
else can follow.

```
0. Grids as Excel (or the cell values), both types:  [ attached / to follow on ____ ]

1. Type 1 = 70% = "07" grid, Type 2 = 85% = "085" grid:   [ correct / wrong, it is: ____ ]
   Treat Type-labelled rates in the 9 July thread as unconfirmed: [ yes / no ]

2. Regular vs SAAS is a SEPARATE attribute from the 70/85 slab: [ yes / no ]
   A SAAS partner always earns zero referral fee:              [ yes / no ]
   Partner Data sheet (partner -> type):                        [ attached / to follow ]

3. For an OD+TP policy, the payout is calculated on:
     Private car     [ OD component / net premium ]
     Two-wheeler     [ OD component / net premium ]
     Commercial      [ OD component / net premium ]
     PCV / MISD      [ OD component / net premium ]

4. Rounding:  [ (a) round only at the end / (b) round each figure to paise ]

5. When the grid document and current practice disagree, follow:
                [ the grid document / current practice ]
   Individual PA 5%:            [ apply / do not apply ]
   EMI & discounted -5 points:  [ apply / do not apply ]
   Held 50% releases on:        [ any fresh policy / 7.5% fresh of total ]
   Min 30% fresh / 7.5% quarterly gate: [ hard gate / advisory ]
```

---

## What happens once these close

1. You send the grids as Excel.
2. We load them and prove, cell by cell, that our engine reproduces your Master
   Payout figures to the paisa.
3. **Only then** do we lock the calculation logic, and freeze it so it cannot
   change without a fresh sign-off from you.

Nothing is paid and no grid is loaded until steps 1 and 2 are done. Everything
our engine cannot resolve with certainty - a missing rate, an ambiguous motor
basis, an unknown partner type - is held and shown to a human, never quietly
defaulted to a number.

We are happy to take all of this over email - the boxes above are written to be
answered in a reply. If you would rather talk it through, Section 1 is five
questions and should take about half an hour on a call; Sections 2 and 3 can
follow in writing afterwards. Whichever is less work for you.

Thanks & regards,
TANISH
