# DRAFT (NOT SENT) - Finance questions: locking the referral-grid calc rules

> Seam (b) artifact. This is a DRAFT for Tanish to review, edit, and send. It is
> NOT auto-sent by the platform. Reply-to: Pooja Shedge (cc Rashi).
> Purpose: confirm every calculation specific in the two referral-fee grids
> before we lock (freeze) the commission engine - "better confirmed than wrong."

---

**To:** Pooja Shedge
**Cc:** Rashi
**Subject:** Concord - confirming the referral-grid calculation rules before we lock the engine

---

Dear Pooja,

Thank you for the tier clarification and the two referral-fee grids (Type 1 -
85% slab, Type 2 - 70% slab). They answer the main question, and we are now
building the commission engine to match your grids exactly.

Because every rule below moves real money and we intend to *lock* the engine
once it is confirmed, we would rather confirm each specific with you now than
guess. Most of these are quick **confirm / correct** checks - we have written
out our current understanding so you can simply tick or fix each one.

I have grouped them: **Part A** is the core formula (these lock the whole
engine); the later parts are per-grid details.

---

## Part A - The core calculation (the essentials)

**A1. GST-inclusive rates.** We read the grid rates as *inclusive of GST on the
net premium*, so:
- Base referral (before GST) = **Net Premium x Grid Rate / (1 + GST%)**
- For a **GST-registered** partner we then add 18% GST back, so their referral =
  Net Premium x Grid Rate.
- For a **non-GST-registered** partner, no GST is added, so they receive the
  base only - about 15% less than the headline grid rate.

  **Please confirm** this is correct, and specifically that a non-registered
  partner is intended to receive the lower (ex-GST) amount.

**A2. Partner tier is already in the grid.** We read the printed grid cell as the
**final referral rate** for that partner type - i.e. we pick the partner's grid
by their type and read the rate straight off it, with **no further x85% / x70%
multiplication** on top. **Please confirm** (we want to be sure we are not
applying the slab twice).

**A3. TDS.** TDS = 2% for organisations / GST-registered partners, 1% for
individuals (confirmed). Two details to lock:
- Is the 1% vs 2% decided by **GST-registration status**, or by **entity type**
  (individual vs organisation)? And how should we treat an organisation that is
  *not* GST-registered, or a GST-registered individual?
- We compute TDS on the **base (ex-GST) referral**, before GST is added - not on
  the GST-inclusive payable. **Please confirm.**

**A4. Net payable.** Net Payable = (Base + GST) - TDS. **Please confirm.**

**A5. Rounding.** We round each figure (referral, GST, TDS, net) to paise (2
decimals). **Please confirm** this matches how your Master Payout sheet rounds.

---

## Part B - Partner types and the source data

**B1. Slab mapping.** We will treat **Partner Type 1 = 85% slab** (the "085"
grid) and **Partner Type 2 = 70% slab** (the "07" grid), per your email.
**Please confirm this direction** - our earlier project notes had the two the
other way round, and this decides which grid each partner is paid from.

**B2. Future slabs.** When a new partner slab is introduced, will it always come
as its own full grid (like these two)? Any naming convention we should expect?

**B3. Grids as Excel, please.** Could you share the grids as an **Excel file (or
the exact cell values)** rather than PDF? The PDFs are image-style tables and a
few cells do not copy out cleanly (details in Parts C-F). Having the verbatim
values for both types, every product, lets us prove our engine matches yours to
the last paisa before we lock it.

---

## Part C - Health grid

**C1. Sum-Assured boundary.** For the two columns "Rs. 10 Lakhs & More" vs "Rs.
10 Lakhs & Below" - which side does **exactly Rs. 10 Lakhs** fall on?

**C2. SBI / New India / United age matrix.** This block did not extract cleanly.
Please confirm the exact Fresh / Portability / Renewal rates for each cell of:
AGE < 45 & SA >= 10L; AGE 45-59 & SA >= 10L; AGE > 60 and/or SA < 10L. Also: is
"age" the **proposer's** age or the **eldest insured's**, and are the boundaries
45 and 60 inclusive or exclusive (e.g. is age 45 in the "<45" or the "45-59"
band; is 60 in "45-59" or ">60")?

**C3. HDFC variants.** HDFC has five rows (Optima Secure; Other than OS;
Non-Preferred (Deductibles) = 15%; Non-Preferred (Non-Deductibles) Optima Secure;
Non-Preferred (Non-Deductibles) other than OS). How do we tell which variant a
given policy is, from the data we receive? And for "Non-Preferred (Deductibles) =
15%" - which sum-assured band and transaction type does that 15% apply to?

**C4. Portability = 0%.** The Portability column is 0% for every insurer. Do
ported policies genuinely earn no referral fee here, or is portability paid /
handled separately?

**C5. Personal Accident.** PA rates are Fresh 15% / Renewal 12% (Type 1). Your
note also says "Individual Personal Accident policy = 5%". Does the 5% override
the 15/12 for individual PA, and how do we identify an "individual PA" policy?

**C6. Code-change cases.** "Any code-change case: renewal payout for the 1st year
is NIL, subsequent renewals as per grid." What marks a case as a "code change" in
the data we receive?

**C7. Care age 60+.** "Renewals for Ages 60 and above = 6%" - this overrides the
Care renewal cell for age 60+ renewals. **Please confirm.**

---

## Part D - Life grid

**D1. Is Life tier-scaled?** The Premium-Paying-Term rate matrix looks **identical
across the Type 1 and Type 2 grids**. Do Type 1 and Type 2 partners get the *same*
life rates, or should they differ (as they do for Health/Motor/SME)?

**D2. PPT bands.** The columns are Premium Paying Term 0, 5, 6, 7, 8, 9, 10-14,
15+. What does the **"0"** column represent (single premium?), and how is PPT
read from a policy?

**D3. Incremental benefit.** The "PLUS" table (quarterly premium slabs -> an extra
0.25% ... 1.75%) - is this **added** to the base grid rate? Is "quarterly premium"
the premium collected in the financial quarter? And it excludes renewals -
confirm.

**D4. Annuity.** RP Annuity products = 1% flat (0.75% for most on renewals). Confirm.

---

## Part E - Motor grid

**E1. OD/TP basis.** For **OD + TP** policies (bundle / comprehensive / package)
the payout is on the **OD component only**; for **TP-only** policies it is on the
net premium. Please confirm this matches the matrix you sent on 6 July (Pvt Car
uses OD for non-TP structures; Two-Wheeler / Commercial / MISD-PCV use Net for
all) - and flag any conflict between the two.

**E2. OD premium in the data.** Computing on the OD component requires the OD and
TP premium split in the source data. Will bundle/comprehensive rows carry OD and
TP separately? (If OD is missing on an OD-basis case, we will HOLD it rather than
guess.)

**E3. Cat A / Cat B insurers.** We read Cat A = Go Digit, Tata, Kotak, Reliance,
HDFC, ICICI; Cat B = Iffco Tokio, New India, United, Chola, Magma, Future
Generali, National. **Please confirm** this membership and where we should source
it if it changes.

**E4. Named-insurer overrides.** Rows like CV-GCV Tata/Reliance = 22%, Go Digit =
30%, Royal = 27%, HDFC = 26%, and 2W TP "Motor Bike" Go Digit = 27% - these
override the Cat A/B cell for that specific insurer. **Please confirm** the
override takes precedence over the category rate.

---

## Part F - SME grid

**F1. Cat A / Cat B definition.** For SME the two columns are not an insurer list
(unlike Motor). What decides Cat A vs Cat B for an SME case (risk grade?
preferred vs referred?)?

**F2. Large cases.** "Cases >= INR 10 Lakh premium: discuss one-to-one." Should
these route to a **manual HOLD** (not auto-paid)? And the threshold is on
**premium** (not sum assured) - confirm.

**F3. Declined / terrorism.** "Declined cases = NIL" and "No payout on terrorism."
How are these flagged in the data we receive, or are they identified by manual
review?

**F4. HDFC catch-all.** "All other policies of HDFC will be 5%" - a default for
HDFC SME lines not explicitly listed. Confirm.

---

## Part G - Cross-cutting adjustments

**G1. EMI / discounted plans.** "Payouts will be lower by 5% absolute on EMI &
Discounted Plans." We read "absolute" as **subtract 5 percentage points** from
the rate (e.g. 29% -> 24%), not multiply by 0.95. **Please confirm.** Two
follow-ups: (a) where in the source data is a policy flagged as EMI / discounted?
(b) when subtracting 5 points would go below zero (e.g. a 2% cell), should we
floor at 0% or HOLD the case?

**G2. Renewal 50/50 hold.** "If the business is only renewals, payout = 50% of
total, remaining 50% held until 7.5% fresh business of the partner's total is
achieved quarterly." We read this as assessed **per partner, per quarter** (not
per policy). Confirm, and what event triggers release of the held 50%?

**G3. Minimum-business eligibility.** "Min 30% fresh / max 70% renewal-porting in
a financial year, and min 7.5% fresh in a quarter." Is this a **hard gate** that
suppresses the partner's referral fee entirely if missed, or advisory? And is it
assessed at quarter-end / financial-year-end?

---

## Part H - Versioning

**H1. Effective month.** These grids are labelled "July 2026." From which month
do they take effect, and do they supersede a specific earlier version? (We apply
the correct grid version by policy date, so we need the effective month for each.)

**H2. Updates.** When rates change, will you send a fresh full grid each time (so
we version and apply the right one by date)?

---

That is the complete set. Wherever the answer is simply "yes, correct," a tick is
perfect; where our reading is off, please point us at the right rule. Once these
are confirmed we can lock the engine and demonstrate every figure re-computing to
the paisa against your Master Payout.

Thanks very much for your help.

Best regards,
TANISH
