# Finance reply - grid + calculation rules (received 2026-07-10)

INBOUND record. This is a log of what finance answered, what it settles, and
what it changes. It is NOT an outbound draft and NOTHING was sent.

- Reply to: `correspondence/2026-07-09-finance-grid-modelling-questions-DRAFT.md`
  (sent by Tanish 2026-07-09).
- From: BeyondSure finance (Pooja).
- Attachments received into `client_data/` (protected read-only drop):
  - `Master Payout Sheet format.xlsx`
  - `Partner MIS Final Reimbursement MIS_format 2026.xlsx`
- Attachments PROMISED but NOT received: the referral grids as Excel
  (promised twice: B3 "added in the email", C2 "Added Referral rates in the
  Excel format"). No grid workbook exists anywhere on disk. See BLOCKER-1.
- Closing line of the reply: "please lets have a meeting before you lock the
  engines as you said".

Seams: (a) blessed calc logic NOT touched - the engine remains a session-20
CANDIDATE, unfrozen, no grid loaded. (b) NOTHING sent. (c) real commission
data was READ from the protected drop only; only de-identified figures appear
below.

---

## 1. Headline

The reply CONFIRMS the two session-20 candidate corrections (GST-inclusive
divisor; partner tier baked into the grid), and the candidate engine now
reproduces a REAL client production payout row to ~1e-12. Three things then
went the other way: the partner-type -> slab mapping is FLIPPED again
(reversing ledger OQ-10), the live sheet's `Partner Type` column turns out to
hold `Regular`/`SAAS` rather than Type 1/Type 2 with SAAS earning ZERO, and
our per-paise rounding disagrees with the client's sheet on 5 of 7 real rows.
The grid Excel never arrived, so nothing can be blessed to the paisa yet.

---

## 2. Independent verification done this session (not from the reply's prose)

The two grid PDFs DO extract cleanly with `pdftotext -layout`. Our earlier
claim that they are "image-style tables" was WRONG and is retracted. That let
several answers be checked against the source rather than against prose.

1. REAL-DATA PROOF OF THE CANDIDATE FORMULA. Master Payout row 2
   (de-identified: Health, Tata AIG, GST-registered org partner, net premium
   38,673, grid rate 24%, TDS 2%). Recomputing with the session-20 candidate
   chain reproduces the client's own cached values:

       gross   = 38673 * 0.24 / 1.18 = 7865.6949152542375   (client 7865.694915254238)
       gst     = gross * 0.18        = 1415.8250847457628   (client identical)
       payable = gross + gst         = 9281.52              (client identical; == net * rate exactly)
       tds     = 0.02 * gross        = 157.31389830508473   (client 157.31389830508476)
       net     = payable - tds       = 9124.206101694916    (client identical)

   This is a stronger proof than the synthetic goldens: it is the client's
   real production arithmetic.

2. THE GRID ITSELF STATES THE FORMULA. The same note on every product
   sheet (numbered 6 on Health, 3 on Motor, 10 on SME, 5 on Travel and
   Life - corrected 2026-09-14; this log first said "note 6 of every
   product section"), in BOTH grids: "All the above rates (%) are inclusive of GST and are
   applicable on the net premium amount." This is A1 / G1, verbatim, from the
   authoritative source.

3. THE TIER IS PROVABLY BAKED IN. Across 19 unambiguously-paired cells,
   `printed_085_cell == round_half_up(rate_07_cell * 85 / 70)` holds 19/19
   (Health, PA, Travel, Motor, SME). The two grids are ONE insurer commission
   pre-scaled two ways, so a separate `x tier` factor would double-count.
   This confirms A2 / G2 without relying on the reply.
   OPERATIONAL RULE: the 085 cells are ROUNDED (24.0 * 85/70 = 29.1429 printed
   as 29). NEVER derive one grid from the other; always read the printed cell.
   A future grid drop that violates the 85/70 relation is either a deliberate
   override or a typo - surface it, never guess.

4. LIFE IS THE EXCEPTION. All 30 Life rate-rows are IDENTICAL across the two
   grids. That confirms D1 from the source. The 85/70 scaling check above must
   therefore EXCLUDE Life or it will false-positive.

5. E1 IS ANSWERED BY THE GRID, NOT BY THE EMAIL. Motor grid note 5, in BOTH
   grids: "For OD + TP policies, the payout will be calculated only on the OD
   (Own Damage) component. For TP-only policies, it will be calculated on the
   net premium." There is NO vehicle-class carve-out. This CONFLICTS with the
   2026-07-06 matrix (Pvt Car = OD for non-TP structures; Two-Wheeler /
   Commercial / MISD-PCV = Net for all). Independently, all three Motor rows
   in the Partner MIS Excel compute on the OD column (`=P*K/1.18`), including
   rows typed `Comprehensive`.

6. INSURER CATEGORY IS PER-PRODUCT. Chola, Iffco Tokio and Magma are Cat B in
   the Motor grid but Cat A in the SME grid. Cat A/Cat B is therefore NOT a
   global insurer attribute; it is a per-product, per-month grid dimension.
   The SME grid's Cat B column header reads "United India, New India" - both
   PSU insurers - which means F1's "private limited vs PSU companies" refers
   to INSURERS, not to the insured entity. Our F1 question was premised on a
   misreading of the PDF and should be re-asked plainly.

7. HOW MUCH OF THE GRID IS SAFELY TRANSCRIBABLE. Share of rate-bearing lines
   in the 07 grid whose row LABEL did not extract onto the same line, so the
   label->rate binding would have to be guessed:

       Travel   3 lines,  0 orphaned   (0.0%)
       Life    40 lines,  5 orphaned  (12.5%)
       SME     29 lines,  5 orphaned  (17.2%)
       Health  23 lines,  6 orphaned  (26.1%)
       Motor   22 lines,  8 orphaned  (36.4%)

   This is a LOWER bound - a line can carry both a label and rates and still
   be misaligned (in the 07 grid the "7.0% / 0.0% / 5.0%" sitting next to the
   `PA` label actually belongs to SBI's 45-59 band; PA's real rates are the
   "12.0% / 10.0%" on the following line). Guessing a rate row moves real
   money, so the verbatim Excel is a HARD blocker, not a convenience.

8. ROUNDING DIVERGES ON REAL ROWS, WITH A SIGN THAT FLIPS. The engine rounds
   the gross to paise first and derives GST/TDS from the rounded gross; the
   client's sheet keeps full precision and rounds only for display. Against
   the 7 real rows in the two attachments:

       row                          engine      client     delta
       MasterPayout r2 Health 24%   9124.20     9124.21    -0.01
       PartnerMIS   r3 Health 10%    758.13      758.13     0.00
       PartnerMIS   r4 Health  5%    891.42      891.43    -0.01
       PartnerMIS   r5 Motor 15%      89.81       89.80    +0.01
       PartnerMIS   r6 Motor 15%    1429.90     1429.90     0.00
       PartnerMIS   r7 Motor 15%   12176.16    12176.17    -0.01
       PartnerMIS   r8 SME   12%    2112.40     2112.39    +0.01

   5 of 7 rows diverge, in BOTH directions, so the error does not cancel over
   a partner MIS. The client answered "Correct" to a rounding premise ("we
   round each figure to paise") that their own sheet does not implement: its
   totals are `SUBTOTAL(9, ...)` over UNROUNDED cells.

---

## 3. Decision table

Status legend: CONFIRMED = matches our build. CORRECTED = we must change.
NEW = new requirement. PARTIAL = partly answered. UNANSWERED = no answer or a
different question answered. CONTRADICTION = the sources disagree.

### Part A - core calculation

| Item | Topic | Answer | Status | Impact |
|---|---|---|---|---|
| A1 | Base = Net x Rate / (1+GST%); registered adds GST back; non-registered gets ex-GST base | "correct" / "Correct" | CONFIRMED | Candidate G1 correct. Also reproduced against a real row and grid note 6. `gst_pct` stays REQUIRED for every partner (the divisor always needs it). |
| A1b | "we have to show all fields in the final partner MIS and master payout sheet" | stated | NEW | Output contract for the unbuilt S5/M6-M7: render EVERY column, including an explicit `0.00` GST for non-registered partners. |
| A2 | Tier already in the grid; no further x85%/x70% | "correct ... applying the rate directly from the referral Grids" | CONFIRMED | Candidate G2 correct. Independently proven 19/19 by the 85/70 scaling check. |
| A3 | TDS 2% org / 1% individual; decided by entity type; taken on the ex-GST base | "Correct"; "TDS decided based on the (individual /organisation criteria)"; "Correct" | CONFIRMED (rate + base) / PARTIAL (edge cases) | Engine already keys TDS off `partner.tds_basis`, a field independent of `gst_registered` - the money path is right. The two edge cases asked (an organisation that is NOT GST-registered; a GST-registered individual) were answered by a sentence that breaks off mid-clause. Still open. |
| A3b | Enum label conflates the two axes | n/a | CORRECTED | `TdsBasis.ORGANISATION` is labelled "Organisation / GST-registered" and `Partner.gst_registered` help_text says it "affects TDS basis". Both are wrong per A3. Label/doc defect only, but a live data-entry hazard: an ops user coding a non-GST-registered organisation could set `tds_basis=INDIVIDUAL` and pay 1% TDS instead of 2%. |
| A4 | Net Payable = (Base + GST) - TDS | "Please refer to the Excel" | CONFIRMED | The Excel formulas say exactly this: `S=Q+R`, `U=T*Q`, `V=S-U`. |
| A5 | Round each figure to paise; matches your Master Payout sheet | "Correct" | CONTRADICTION | Their sheet does NOT round intermediates. 5 of 7 real rows differ by +/- 1 paisa, signed. Must be settled before the engine is frozen. Seam (a). |

### Part B - partner types and source data

| Item | Topic | Answer | Status | Impact |
|---|---|---|---|---|
| B1 | Slab -> type direction | "This does not matter. For reference, we will set 70% slab partners to be Partner Type 1, 85% Slab to be Partner Type 2." | CORRECTED (BLOCKER) | This is the OPPOSITE of ledger OQ-10 (resolved 2026-07-08 as T1=85 / T2=70). New truth: TYPE_1 = 70% = the `..._07_...` grid; TYPE_2 = 85% = the `..._085_...` grid. It emphatically DOES matter - it decides which grid pays a partner. OQ-10 is re-opened and re-resolved. Nothing has been loaded, so no money has moved. |
| B1b | Our own question set used the OLD mapping | n/a | CONTRADICTION | Every "(Type 1)" label in the 2026-07-09 questions was written under T1=85. When finance answered "correct" to "PA is Fresh 15% / Renewal 12% (Type 1)", the source shows 15/12 is the **085** grid, i.e. Type **2** under the new mapping. They confirmed the NUMBERS, not the LABELS. Re-confirm every type-labelled rate at the meeting. |
| B2 | Future slabs, naming | "Currently We have Type1, Type2 ... will connect with the management" / "more slabs can be added in future so this needs to be dynamic" | NEW | A 2-value `TextChoices` enum does not satisfy "dynamic". Slabs must become versioned DATA. |
| B3 | Send the grids as Excel | "added in the email." | UNANSWERED (BLOCKER) | Not attached. See BLOCKER-1. |

### Part C - Health

| Item | Topic | Answer | Status | Impact |
|---|---|---|---|---|
| C1 | Which side does exactly Rs.10L fall on | "in 'Rs. 10 Lakhs & More'" | CONFIRMED | Boundary is inclusive on the >= side. But `RateGrid.sum_insured_band` is dead metadata today - the resolver never reads it. See BUILD-5. |
| C2 | SBI/New India/United age matrix; is "age" the proposer's or eldest insured's; are 45/60 inclusive | "Added Referral rates in the Excel format" | UNANSWERED (BLOCKER) | The Excel never arrived, and the age-basis and inclusivity sub-questions were not addressed at all. These insurers cannot be rated. |
| C3 | How to tell which of the five HDFC variants a policy is; what the 15% applies to | "in plan type we have Optima secure as a plan type." | PARTIAL | Identifies 1 of 5. "Other than OS", "Non-Preferred (Deductibles) = 15%", and both "Non-Preferred (Non-Deductibles)" variants remain unidentifiable from source data. The 15% band/transaction-type question is unanswered. |
| C4 | Portability = 0% real? | "yes it has earned 0 commission for now ... we have kept that in our grid too" | CONFIRMED | An explicit 0% rate must stay distinguishable from a MISSING rate (0% -> pay 0.00; missing -> HOLD). |
| C5 | Does "Individual PA = 5%" override the 15/12? | "all PA cases are handled as Fresh(15% and renewal 12%), not as individual PA case" | CONFIRMED (rule is dead) | Simplifies the build. NOTE the grid note 8 still says "Individual Personal Accident Policy will be 5%" - a written rule that is not practised. See the doc-vs-practice pattern below. |
| C6 | What marks a "code change" case | "'code change' is mentioned in the data under Plan type." | NEW (silent-wrong-payout risk) | `engine.is_renewal` matches only the exact string `renewal`, so `plan_type='code change'` is treated as NOT a renewal, the rate resolver ignores `plan_type` entirely, and a code-change policy would compute a POSITIVE referral where the rule requires NIL for the first-year renewal. No live money moves today (synthetic grids only), but the code has zero code-change awareness. |
| C7 | Care renewals age 60+ = 6% | "Will discuss this in meet" | UNANSWERED | Plus two observations from the source: the note sits under the WHOLE health table, not the Care row, so it may be grid-wide; and it reads 6% in BOTH grids, i.e. it does NOT follow the 70/85 scaling that every other cell follows. Both need confirming. |

### Part D - Life

| Item | Topic | Answer | Status | Impact |
|---|---|---|---|---|
| D1 | Is Life tier-scaled? | "life rate for Type 1 and Type 2 grids are same." | CONFIRMED | Proven independently: 30/30 Life rate-rows identical across the grids. Life is the one product exempt from the 85/70 scaling. |
| D2 | What is the PPT "0" column; how is PPT read | "0 means within 1 year. We will discuss more in Meet" | PARTIAL | "How PPT is read from a policy" unanswered. `Policy` has no PPT field at all, so Life cannot be rated today. The bands are 0,5,6,7,8,9,10-14,15+ - PPT 1,2,3,4 have NO column; such a policy must HOLD. |
| D3 | PLUS incremental table: additive? what is "quarterly premium"? excludes renewals? | "We will discuss more in Meet" | UNANSWERED | The source header answers one third of it: "Incremental Referral Fee (Except Renewals)". The other two remain open. This is a partner-QUARTER aggregate; see AGG-1. |
| D4 | RP Annuity = 1% flat, 0.75% on renewals | (no answer at all) | UNANSWERED | And our premise was WRONG. The grid shows Tata AIG RP Annuity at 1.0% for PPT 0 but 4.0% for PPT 5..15+; Bajaj Allianz at 0.75% with a 1.50% renewal; SBI Life at 0.0%. "1% flat" is not correct. Must be re-asked from the Excel. |

### Part E - Motor

| Item | Topic | Answer | Status | Impact |
|---|---|---|---|---|
| E1 | OD/TP basis; flag any conflict with the 6-July matrix | (no answer at all) | CONTRADICTION (BLOCKER) | Answered by grid note 5 in BOTH grids - OD component for OD+TP, net premium for TP-only, with NO vehicle-class carve-out - which CONFLICTS with the 2026-07-06 matrix that sends Two-Wheeler / Commercial / MISD-PCV to Net for all. The Partner MIS Excel's three Motor rows all compute on OD, but they look like private car only, so they do not settle the other vehicle classes. Motor stays HOLD. |
| E2 | Will bundle/comprehensive rows carry OD and TP separately? | "correct. Source data will have OD and TP values." | CONFIRMED | `Policy.od_amount` / `tp_amount` exist. But `Policy` carries NO vehicle type, which is the axis the basis matrix keys on. See BUILD-7. |
| E3 | Confirm Cat A / Cat B membership; where sourced if it changes | "It changes based on the insurance companies' rates. It can change on month on month basis as well." | NEW (membership NOT confirmed) | Category is month-versioned grid DATA, not a static insurer attribute. And per-PRODUCT: Chola / Iffco Tokio / Magma are Cat B in Motor and Cat A in SME. |
| E4 | Do named-insurer overrides beat the category cell? | "correct... And this rates are not static." | CONFIRMED | Precedence: named insurer > category > default. The D2 design supports this. |

### Part F - SME

| Item | Topic | Answer | Status | Impact |
|---|---|---|---|---|
| F1 | What decides SME Cat A vs Cat B? | "cat A will be all the private limited companies, and Cat B will be PSU companies in SME." | PARTIAL / our question was wrong | The SME grid's Cat B header literally reads "United India, New India" - PSU INSURERS. So Cat A/B is an insurer list here too, exactly like Motor, and our question's premise ("not an insurer list, unlike Motor") was a misreading. Re-ask plainly: does "companies" mean the insurer, or the insured entity? |
| F2 | Should >= INR 10 Lakh premium cases HOLD? Is the threshold on premium? | "Need to discuss this, I did not understand this." | UNANSWERED | Their own SME note 3 says: "Please discuss one to one on email only for the payout on cases above INR. 10 Lakh Premium and above with SIBL Team". So the threshold IS on premium and the case IS manual. Re-ask in plain words. |
| F3 | How are declined / terrorism cases flagged? | "Will discuss this further in meet." | UNANSWERED | SME notes 2 and 4 state the rules ("No payout on terrorism"; "Declined cases will earn Zero (NIL) Referral Fee"); only the data flag is missing. Must HOLD. |
| F4 | "All other policies of HDFC will be 5%" | "we will discuss ... further in meet." | UNANSWERED | The grid does say "Note : All other Policies under of HDFC will be 5%". Only confirmation is missing. |

### Part G - cross-cutting

| Item | Topic | Answer | Status | Impact |
|---|---|---|---|---|
| G1 | EMI/discounted "lower by 5% absolute" = subtract 5 points? where flagged? floor or HOLD? | "this is manual flagging"; "floor to 0"; "these conditions are there in the grid but we have not done this so far during our commission. Will discuss this more in the meet" | PARTIAL | The core interpretation (-5 percentage points vs x0.95) was never explicitly confirmed. And the rule has NEVER been applied in practice. A manual flag that changes money must be audited like the approvals money-override. |
| G2 | 50/50 renewal hold: per partner per quarter? what releases the held 50%? | "Payout of hold policies will be given on a quarterly basis. If the partner does any fresh policy in that quarter, we usually release the hold payout." | CONTRADICTION | The written grid rule (note 9) says the 50% is held "until we get 7.5% Fresh business out of partner's total business quartely". "Any fresh policy" and "7.5% of the partner's total" are different tests and pay differently. Also: our engine currently HOLDs 100% of such a record, where the rule says pay 50% now. |
| G3 | Min 30% fresh / max 70% renewal-porting per FY; min 7.5% fresh per quarter - hard gate or advisory? | "Will discuss this further in meet." | UNANSWERED | The grid's wording is hard: "Referral Fees shall be paid only wherein there is Minimum 30% Fresh ...". If it IS a gate it retroactively suppresses a whole FY of referral fees. Quarters are defined in the grid (note: Apr-Jun, Jul-Sep, Oct-Dec, Jan-Mar; financial quarters only). |
| AGG-1 | (derived) | n/a | NEW | D3, G2 and G3 all need the SAME missing primitive: a per-partner, per-period (quarter / financial year) aggregate assessed at period close. The platform is strictly per-policy today. |

### Part H - versioning

| Item | Topic | Answer | Status | Impact |
|---|---|---|---|---|
| H1 | Effective month; supersedes which version? | "July 1st to 31st July. Will discuss this further in meet." | CONFIRMED (granularity) | Grid version granularity = calendar month. Skipped-month behaviour still open. |
| H2 | Fresh full grid each time? | "yes we share it on a monthly basis ... if there are no changes in the grid we still share the same grid" | CONFIRMED | A full grid arrives monthly even when unchanged. `RateGrid.effective_month` + archive-and-supersede already models this. |

---

## 4. The two Excels as an output contract

The client explicitly said (A1): "we have to show all fields in the final
partner MIS and master payout sheet. As given in the attached Excel." Treat
the column lists as a contract for the unbuilt M6/M7 outputs.

- Master Payout: 36 columns (A..AJ). Partner MIS: 22 columns (A..V), in two
  layouts (GST-registered and non-GST-registered) that differ ONLY in the GST
  column being a hardcoded `0`.
- Fields with NO typed home on `Policy`/`Partner` today: Customer Name, Plan
  Name, Plan Sub Type, Login Date, Vehicle No, Vehicle Make/Model, Vehicle
  Type, Fuel Type, NCB, PT, PPT, Lead Status, "Rational if changes in the
  policy / remark", the live `Partner Type` value, and `GST Non GST Status`.
- Two of these are not cosmetic: **PPT** keys the Life grid, and **Vehicle
  Type** keys the motor OD/TP basis matrix. Motor and Life cannot be rated
  from our current schema even after the formula is blessed.
- The Master Payout's money columns are NOT computed in that sheet. They are
  `XLOOKUP`s into an external workbook (`May Master Payout V2_ after red data
  delete.xlsx`), joined on **Customer Name** - a non-unique, human-typed, PII
  key, with a `"Not Found"` string fallback. This VALIDATES our policy-number
  based dedup key in `backend/core/normalize.py`.
- Row totals use `SUBTOTAL(9, ...)` over UNROUNDED cells. Our engine stores
  rounded per-row money, so "sum of rounded rows" will not always equal their
  "round of the sum". Ties into A5.

### The live `Partner Type` column does not contain Type 1 / Type 2

It contains `Regular` and `SAAS`. A `SAAS` partner's referral rate, gross,
GST, TDS amount and net payable are all **0** (its TDS % still shows 2%).
Meanwhile our `PartnerType.TYPE_2` is labelled `'Type 2 (SaaS)'` and, under
the corrected B1 mapping, TYPE_2 is the **85% slab - the highest payout**.

That is the overpayment trap: an operator cued by the `(SaaS)` label maps a
real SAAS partner onto TYPE_2 and the platform pays them the top slab where
they must be paid zero. Slab and commercial model are two orthogonal
dimensions sourced from different columns, and the model currently welds them
together.

---

## 5. The doc-vs-practice pattern

Four separate places where the written grid rule and the actual practice
diverge, two of them confirmed by finance in this very reply:

1. `Individual Personal Accident Policy will be 5%` (grid note 8) - finance:
   all PA is handled at 15%/12%, never as individual PA. (C5)
2. `Payouts will be lower by 5% absolute on EMI & Discounted Plans` (grid
   note 7) - finance: "we have not done this so far during our commission". (G1)
3. The 50/50 hold release: grid says 7.5% of the partner's total; finance says
   any fresh policy in the quarter. (G2)
4. The minimum-business gate: the grid's wording is mandatory; whether it is
   enforced is unknown. (G3)

**This must be settled as a principle, not case by case: is the grid document
the specification, or is current practice the specification?** Concord will
implement whichever is named, but it cannot implement both.

---

## 6. Blockers to the engine bless (seam (a))

The client themselves gated the freeze on a meeting. These must all be true
before the engine can be blessed and frozen:

- **BLOCKER-1** The verbatim grid Excel. Promised twice, never attached. Over
  a third of Motor and a quarter of Health rate lines cannot be bound to their
  row label from the PDF without guessing.
- **BLOCKER-2** The Type 1 / Type 2 <-> 70% / 85% direction pinned IN WRITING
  (it has now flipped twice), and the `Regular` / `SAAS` map defined with an
  explicit "SAAS pays zero" rule.
- **BLOCKER-3** The rounding method chosen, with red-green proof against the
  real rows.
- **BLOCKER-4** Motor E1 resolved: grid note 5 versus the 6-July matrix. Until
  then motor stays HOLD.
- **BLOCKER-5** TDS decoupled from GST registration in the labels, and the two
  edge cases answered.
- **BLOCKER-6** D4 answered, and C2 / C3 / C7 / D2 / D3 / F2 / F3 / F4 either
  answered or those policies HOLD.
- **BLOCKER-7** The D2 dimensional grid model actually BUILT. The shipped
  `RateGrid` keys a single scalar rate and the resolver reads only
  product/segment/insurer/partner_type/effective_month - `sum_insured_band` is
  never read - so the confirmed >=10L boundary, the Fresh/Portability/Renewal
  axis, the HDFC variants and the age matrix cannot be resolved at all.
- **BLOCKER-8** The meeting held.

Until then the formula stays a CANDIDATE behind golden fixtures: no freeze, no
grid load, no enum flip. Exactly where session 20 left it.
