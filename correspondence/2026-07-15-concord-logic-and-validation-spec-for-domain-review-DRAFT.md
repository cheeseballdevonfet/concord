# Concord Commission Platform - Logic, Validation and Flagging Specification (for domain review)

**Status: DRAFT, prepared for internal + domain-expert review. Not a public
document.** Prepared by Tanish, 2026-07-15. Nothing in the platform sends
anything by itself; this file is for your senior to read and forward to the
finance / insurance domain experts who can confirm or correct the business
logic below.

**Purpose.** This document lays out, in plain language, every business rule the
platform currently uses: how it reads and validates the Excel data, how it
computes commission, how it decides to *flag* or *hold* something instead of
paying it, and how it reconciles our figures against insurer statements. The
goal is that a real domain expert can check each rule against actual market
practice, so that (a) we catch anything wrong or risky *before* it is blessed
and moves money, (b) we enhance the pipeline with rules we have not modelled,
and (c) there are no surprises on either side about what the system does and
does not do.

Where a rule is only a *candidate* (built and proven against test data, but not
yet signed off by finance), or *not yet built*, or *deliberately held pending a
finance answer*, that is called out explicitly. Please treat those flags as the
most important part of the document.

---

## 0. How to read and mark up this document

- Every logic section ends with **"Please confirm"** questions written for a
  domain expert. Those are the specific things we need verified. The single
  consolidated list is in Section 15 - if the experts only have time for one
  pass, that is the list to work through.
- Three words are used precisely throughout:
  - **HOLD** = the system refuses to produce a number and surfaces the item to
    a human with a written reason. It never guesses.
  - **BLESSED** = a number or formula finance has signed off in writing, after
    which it is frozen and cannot change without a fresh sign-off.
  - **CANDIDATE** = built and proven against test data, but not blessed.
- The guiding principle behind almost every rule is **"no silent wrong
  payout"**: an explicit failure, hold, or flag always beats a plausible guess.
  If the experts disagree with any *specific* hold, that is exactly the kind of
  feedback we want.

---

## 1. Executive summary and current state

Concord ingests policy data, applies versioned referral grids, computes
commission (with GST, TDS, partner-tier and motor OD/TP handling), reconciles
against insurer statements, routes records through a maker-checker approval
chain, and produces reports and (soon) partner MIS and invoices.

**The single most important thing to understand: the platform does not yet
compute or pay a single rupee of real commission.** Everything built so far
runs on synthetic / test data only. The reasons are deliberate and are covered
in Sections 4 and 14:

1. The **commission formula is a candidate, not blessed.** It is proven to
   reproduce finance's own Master Payout figures to the paise on test rows, but
   it has not been formally signed off or frozen.
2. **No real rate grid has been loaded.** The referral grids arrived as
   finance's live working Excel files, and four written questions about them
   (Section 14, "OQ-15") remain open. Until those close in writing, no rate
   loads. A read-only loader has parsed both real grid books in a dry run (751
   cells, zero blocking errors) but has written nothing.
3. **Motor is entirely on hold.** The OD-vs-TP premium-basis matrix is agreed on
   paper but not yet wired into the money path, so every motor policy holds
   rather than risk a payout that could be wrong by a factor of roughly seven
   (Section 7).

So what a reviewer is checking today is the **logic and the rules**, not live
numbers. That is intentional: we want the logic verified before it is blessed.

---

## 2. What is done, what remains, what is blocked

### 2a. Built and working (on test data)

| Area | What it does | Status note |
|------|--------------|-------------|
| Commission engine | Computes gross referral, GST, TDS, net payable per policy | Formula is CANDIDATE (not blessed / frozen) |
| Excel ingestion ("Business Closure") | Reads a policy workbook, validates, de-duplicates, resolves names, stages to Policy records | Built; runs on test files |
| Rate-grid data model + rate resolver | Selects exactly one rate for a policy, or holds | Built + tested; NO real grid loaded, no production caller yet |
| Grid Excel loader + independent proof oracle | Parses a real grid book, lints it, proves the math independently | Built; DRY-RUN only, zero rows persisted |
| Motor OD/TP basis matrix | The agreed OD-vs-net rule per vehicle/policy type | Built as config; engine does NOT read it yet |
| Reconciliation engine | Matches insurer MIS against our payout; holds mismatches; carries them across cycles | Built + tested |
| Approval workflow + audit log | 4-step maker-checker sign-off; append-only audit trail | Built + tested |
| UI screens (about a dozen) | Dashboard, Master Payout, Rate Grids, Approvals, Reconciliation, Audit Log, Business Closure, Partners, Calculation Config, Users & Roles, Notifications, Reports & MIS | Built; all on synthetic data |

### 2b. Remaining to build

| Item | What it is | Why not yet |
|------|-----------|-------------|
| Partner MIS + Invoices (screen "U-10") | Partner-facing reimbursement statements + insurer/partner invoices | Needs its own document-mockup sign-off first (it is one step from an external send) |
| Grid load + bless + freeze | Load the real grids, prove the engine to the paise, then freeze the numbers | Blocked on the finance answers in Section 14 |
| Partner-period aggregate layer | The 50/50 renewal hold and the minimum-fresh-business gate (both need totals across a quarter/year, which the engine does not do today) | Needs finance to define the triggers |
| Recovery / cancellation clawback | Negative commission when a policy is cancelled | No data model and no written recovery rule yet (the Recovery report renders a "blocked" state on purpose) |
| New product layer (from the 2026-07-14 demo) | Partner-to-company billing, a partner portal with KYC, an accounting ledger, cancellation clawback | Captured for a follow-up brief; sequenced after the current work |

### 2c. Blocked, waiting on a finance decision

These are covered in full in Section 14. In short: which month each grid Excel
governs; four motor rates that disagree between the Excel and the earlier PDFs;
whether to use exact fractional rates or displayed rounded percentages; the
disposition of "SAAS"-labelled partners currently paid zero; the 50/50 renewal
release trigger; and the partner name-to-type mapping sheet.

---

## 3. The four ground rules the whole system obeys

Every section below is an application of these four rules. They are worth
stating once because they explain *why* the system behaves conservatively.

1. **No silent wrong payout.** A missing or ambiguous rate, a reconciliation
   mismatch, an unresolved motor basis, a broken data row, or an unknown partner
   is routed to a surfaced HOLD with a written reason - never coerced into a
   number, never defaulted to zero, never silently dropped. A blank in a source
   grid means "no rule defined here, ask a human"; an explicit 0 means a genuine
   0% payout. The two are kept distinct on purpose.

2. **Config, not code.** No rate, GST %, TDS %, partner-tier %, or motor basis
   is hardcoded. Every one lives as versioned, audit-logged DATA. Finance/ops
   can change a rate without a software release, and every change is recorded.

3. **Versioned, effective-dated, audited.** Every rate and config value is
   stamped with the month it takes effect. You never edit a value in place - you
   archive the old one and insert a new one. A policy is always rated against
   the values that were in force on the policy's own date. Every change writes an
   audit entry.

4. **Three sign-off seams.** Three categories of action are locked behind an
   explicit human sign-off and cannot happen by accident: **(a)** blessing or
   changing the calculation logic and rates; **(b)** any external send (an
   email, a partner/insurer MIS, an invoice, a payout file); **(c)** operating
   on real production commission data rather than test fixtures. As of today,
   seam (a) is uncrossed (nothing blessed), seam (b) is untouched (nothing ever
   sent), and seam (c) is untouched (all data synthetic).

---

## 4. The commission calculation (the money formula)

This is the heart of the platform and the most important thing to verify. It is
a **candidate** formula: proven cell-for-cell against finance's own Master
Payout on test rows, but not yet blessed or frozen.

### 4a. The per-policy chain

For one policy, in this order:

```
gross referral = net premium  x  grid referral rate %  /  (1 + GST%)
GST amount     = gross referral x GST%     (added only if the partner is GST-registered)
final referral = gross referral + GST amount
TDS amount     = gross referral x TDS%     (taken on the ex-GST gross referral)
net payable    = final referral - TDS amount
```

Two things in this chain are deliberate and are the crux of what needs
verifying:

- **(G1) The grid rate is treated as GST-INCLUSIVE.** The printed grid rate is
  assumed to already include GST on the net premium, so the engine divides it
  back out by `(1 + GST%)` to get the ex-GST base. This divisor is applied to
  **every** partner, GST-registered or not. A GST-registered partner then has
  GST added back on top; a non-registered partner does not (so they net roughly
  GST% below the headline grid rate). Because the divisor is always needed, a
  missing GST% is a HOLD even for a non-registered partner. This interpretation
  comes from finance note 6 ("all rates are inclusive of GST and applicable on
  the net premium") and was checked against the real May-2026 Master Payout
  pivot - but it awaits formal sign-off.

- **(G2) The separate partner-tier multiplier (70% / 85%) has been dropped.**
  The tier is now baked into which grid a partner reads: each partner type reads
  its own grid, and the printed cell IS the final rate. Multiplying by a tier
  factor again would double-count. (We verified this on 19 cells across the two
  grids: every "085" cell equals the matching "07" cell x 85 / 70.)

- **TDS base.** TDS is taken on the **ex-GST gross referral**, not on the
  GST-inclusive payable. This matched the real Master Payout pivot but is a
  prime item for domain verification (Section 194H practice).

### 4b. A worked example (please hand-check)

Non-GST-registered partner, SME, net premium Rs. 118,000, grid rate 10%, GST
18%, TDS 2% (organisation):

```
gross referral = 118000 x 10% / 1.18   = 10,000.00
GST amount     = 0.00                    (partner not GST-registered)
final referral = 10,000.00
TDS amount     = 10,000.00 x 2%          = 200.00
net payable    = 10,000.00 - 200.00      = 9,800.00
```

A real anchor from finance's own Master Payout (Health, Tata AIG, net premium
38,673, rate 24%, GST-registered) computes as: gross 7,865.69, GST 1,415.82,
final 9,281.51, TDS 157.31, net 9,124.20. This agrees with finance's sheet to
within one paise; the sheet rounds only at the very end (net 9,124.21), whereas
the engine rounds each figure (finance approved rounding each figure to paise on
2026-07-13, so the engine figures are the reference).

### 4c. Rounding

Every money figure is rounded to paise (2 decimal places) using "round half up"
(a figure ending in exactly .xx5 rounds up, not banker's rounding). The gross
referral is rounded first; GST and TDS are then taken on that already-rounded
gross; final and net are sums/differences of already-rounded parts. The effect
is that every figure a partner sees adds up exactly. (Finance confirmed rounding
each figure to paise on 2026-07-13.)

### 4d. When the engine refuses to compute (the HOLD gates)

Before computing, the engine checks a series of conditions in order and HOLDs
(produces no number, records a reason) if any fails:

1. The product is **Motor** -> HOLD (basis matrix not yet wired in; Section 7).
2. A **renewal for a renewal-hold partner** -> HOLD (the 50/50 release split is
   not modelled yet; Section 14).
3. **No policy date** (issue or start) -> HOLD (cannot pick which month's
   rate/config applies).
4. **Net premium missing or negative** -> HOLD. (Zero is allowed and yields
   0.00; negative is a data error.)
5. **No rate found** in the grid, or **more than one** rate matches -> HOLD
   (not-found vs ambiguous).
6. **GST% or TDS% missing** for this policy's month/basis -> HOLD.
7. **A negative rate, GST% or TDS%** -> HOLD (refuses to emit a negative
   payout).

Only if all gates pass does it write a "calculated" figure. A held record stores
NULL money plus the reason; the database physically rejects any half-written
figure.

### 4e. Config resolution

GST% and TDS% are not constants - they are looked up from a versioned config
table for the policy's month. TDS% is keyed by the partner's entity type
(organisation vs individual). If the value in force is missing, the policy holds
rather than defaulting. Only GST% and TDS% are editable through the Calculation
Config screen today, and edits are append-only and audited, validated at entry
(a value must be a clean non-negative number, at most 2 decimal places, under
1000, effective on the first of a month).

### 4f. Please confirm (domain experts)

- Is the grid referral rate genuinely **GST-inclusive**, so dividing by
  `(1 + GST%)` is correct? Or should the rate apply directly to net premium with
  GST added on top? (This divisor changes every payout by roughly 15-18%.)
- Is **TDS correctly taken on the ex-GST gross referral** rather than on the
  GST-inclusive payable? Confirm against your actual practice.
- Is the TDS rule a **pure entity test** - 2% for organisations (GST-registered
  or not), 1% for individuals - with GST registration affecting only whether GST
  is re-added, never the TDS rate?
- Should a **non-GST-registered partner** really receive the base with GST
  divided out but nothing added back (netting roughly GST% below the headline
  rate)?
- Is the **partner-tier percentage (70/85) correctly removed** and baked into
  each partner's grid instead? Do your current grid sheets already have the tier
  baked in?
- Is **round-half-up to paise, rounding gross first**, the convention you want,
  versus rounding only at the very end?

---

## 5. The Excel ingestion wizard and data validation (the front door)

This is where a monthly policy workbook ("Business Closure") becomes clean
Policy records the engine can read. Its whole job is to let through only fully
resolved, unambiguous rows and to surface everything else with a reason.

### 5a. How columns are read

Which spreadsheet column feeds which internal field is defined by a **per-source
template** (a saved column map), not hardcoded. A template maps human-named
fields (policy number, product, insurer, partner, net premium, vehicle type,
PPT, and so on) to whatever header labels that insurer's file actually uses. The
standard Master Payout layout, for reference, puts vehicle type in column N and
PPT in column R - but the real binding is per-template data, so each insurer's
file can differ.

Two loud refusals at parse time: if a named sheet is missing or the header row
is past the end of the sheet, the file is rejected; and if the file has two
columns with the same header label that the template maps to, the whole file is
refused as ambiguous rather than silently reading the wrong one.

### 5b. The validation ladder (each row, in this order)

| Step | Check | Outcome if it fails |
|------|-------|---------------------|
| 0 | Policy number arrived as an Excel *number* longer than 15 digits | **ERROR** - Excel has already corrupted the trailing digits; re-export the column as text |
| 1 | The five required fields are present and parseable: **policy number, product, insurer, partner, net premium** | **ERROR** listing the missing/invalid ones |
| 2 | The insurer name resolves to the master list (exact match, then aliases) | **HELD** - "add it to the master or an alias, then re-ingest" |
| 2 | The partner name resolves to the master list | **HELD** - never auto-created (a typo must not mint a new partner with a guessed rate) |
| 3 | Same business identity as an earlier row this batch, or an existing policy | Identical content -> **DUPLICATE** (skipped); any difference -> **HELD** identity conflict |
| 4 | Clean, unique, fully resolved | **VALID** -> becomes a Policy |

Fields that are deliberately **optional**: segment, plan type, sum insured, and
issue date. A missing issue date is allowed here and simply causes a HOLD later
at calculation time (no date = cannot pick the rate version) - never a fabricated
date.

### 5c. The de-duplication identity

Two rows are "the same policy" if canonical insurer + normalised policy number +
issue date all match. A renewal carries a new issue date, so it gets a distinct
identity and is allowed as a separate policy. An exact re-upload collides on the
same identity and is caught as a duplicate.

When two rows share an identity, they are a benign **duplicate** only if *all*
consolidatable content matches (partner, product, segment, plan type, net
premium, sum insured, vehicle type, PPT, the variant discriminators, OD/TP/GST
amounts, and the provenance fields). **Any** difference is a surfaced identity
**conflict** (held for a human), never a silent first-wins overwrite.

### 5d. How individual cells are parsed (conservatively)

- **Amounts**: numeric cells pass through; text cells are stripped only of
  commas, the letters "INR", and the rupee sign, then parsed. Anything else
  fails safely to an ERROR - never a guessed magnitude or a flipped sign.
- **Dates**: several Indian/ISO formats are tried, day-first (so 03-04-2026 is 3
  April). Unparseable -> blank (and the policy holds at calc, never a made-up
  date).
- **PPT / Policy Term**: accepted only as whole, non-negative years. A
  fractional value (7.5) is NOT rounded into a neighbouring band - it is left
  blank and the policy holds.
- **Product**: must match a known product line by name; an unknown product is
  treated as a missing required field (ERROR), never defaulted.

### 5e. Please confirm (domain experts)

- Is the de-dup identity (**insurer + policy number + issue date**) correct? Do
  all renewals in real files carry a *distinct* issue date, so a renewal is
  never mistaken for a duplicate? Are two genuinely different policies ever
  sharing the same insurer + number + date?
- Are **policy number, product, insurer, partner, net premium** the right hard
  requirements for *every* product line, or do some products need more mandatory
  fields at intake?
- Unknown insurer/partner names are **held for a human**, never auto-created and
  never fuzzy-matched. Is the alias table being actively maintained, and is that
  manual load acceptable?
- Day-first dates are assumed. Do any files ever use US month-first dates (which
  would misparse into a wrong but valid-looking date)?
- Are there money formats we would wrongly reject - parentheses for negatives,
  lakh/crore notation, trailing CR/DR?
- Should a re-upload that differs only in vehicle type / PPT / a variant flag /
  OD-TP-GST / a remark really HOLD for review rather than overwrite?

---

## 6. Rate grids and how one rate is chosen

The commission engine today uses a simple, flat rate grid (product + segment +
insurer + partner type -> one rate). Alongside it, a richer **dimensional grid
model and resolver** has been built and tested but is not yet live (no real grid
is loaded, and nothing in production calls it yet). This section describes the
richer resolver because that is what the real grids will use once blessed.

### 6a. The core idea: dimensions are data

One resolver and one rate table serve all five product lines (Health, Motor,
Life, SME, Travel). Every per-product difference - which axes a grid varies on
(rate row, sum-insured band, age band, PPT band, insurer category, business
type), how each is derived, the thresholds, the vocabularies, the special
override rules - is stored as versioned, audited data, not code. Finance/ops can
add a slab or change a band by publishing new data, without a release.

### 6b. How a rate is resolved (or held)

For one policy, in order:

1. **Motor is refused outright** (held) pending the OD/TP basis reconciliation.
2. A **policy date** and a **valid net premium** are required (else hold).
3. The partner's **slab** is resolved (which grid they read; Section 8).
4. The single **active grid version** for that product + slab, effective
   on-or-before the policy date, is selected (draft/archived grids are never
   used; another slab's grid is never borrowed).
5. **GST% and TDS%** must exist in config (else hold).
6. **Override rules** are evaluated in strict priority order: force-hold gates
   (e.g. an SME case over Rs. 10 lakh that must go to a human), force-nil rules
   (terrorism / declined / first-year code-change = 0%), flat rate overrides,
   and additive percentage-point modifiers (e.g. EMI -5 points).
7. If no override fires, the **most specific matching grid cell** is chosen. If
   two cells tie on specificity, the system **holds** rather than pick one.
8. A final **basis gate** ensures an OD-based rate has a usable OD amount.

Every resolved rate carries a full provenance trail: which dimension was
derived, from where, which version/rule fired, and the before/after rate.

### 6c. The "explicit unknown, never a guess" details

- A **blank or dash** in a grid means "no cell exists here" -> hold. An explicit
  **0** means a genuine 0% payout. They are never conflated.
- A numeric value that falls **in a gap between defined bands** is "unknown" ->
  hold; it is never binned into the nearest band. (Bands can be intentionally
  non-contiguous, e.g. the Life PPT 1-4 gap.)
- **Insurer category (Cat A / Cat B) is a per-product, per-month grid
  dimension**, NOT a fixed property of the insurer, because the same insurer can
  be Cat B in Motor and Cat A in SME in the same month.
- A rule that *could* apply but whose deciding input is missing is **undecidable
  -> hold**, never silently skipped (this closes an auto-pay leak on
  terrorism/declined cases).

Every hold is tagged with one of twelve categories (version, dimension,
membership, band, match, override-input, rule-gate, modifier, basis, config,
guard, base, platform) plus a written reason, so a reviewer always knows exactly
why.

### 6d. Please confirm (domain experts)

- Should **every per-slab grid cell already be the final commission rate** for
  that partner tier (no further multiplier downstream)?
- Is a **dash on the referral sheet always "not defined / route to a human"**,
  never "pay zero", for every product?
- When two cells or two rules **tie**, is **holding** the right behaviour, or is
  there a documented tie-break you would expect (most recent, most specific on a
  named axis)?
- Which products have **deliberate band gaps** (e.g. Life PPT 1-4, the sum-assured
  = 10L boundary), where a gap genuinely means "not defined" versus where you
  would expect the nearest band?
- Does **insurer category truly vary by product and change month to month**?
- Should a rate pushed **below 0% by a modifier** hold (current behaviour) or
  clamp to 0%?

---

## 7. Motor: OD vs TP premium basis (the "seven times the money" question)

In motor, the premium splits into an Own-Damage (OD) part and a Third-Party (TP)
part; together they make the net premium. Whether a rate is applied to just the
OD slice or to the whole net premium can change a payout roughly seven-fold. So
the platform will never infer this - finance pinned an explicit matrix (item 1.3,
approved 2026-07-13), which is built as versioned config but **not yet wired into
the money path**. Until it is, every motor policy holds.

The agreed matrix (OD = rate applies to the OD component; Net = applies to the
whole net premium):

| Vehicle type | Bundle | OD policy | Package / Comprehensive | TP only |
|--------------|:------:|:---------:|:-----------------------:|:-------:|
| Private Car | OD | OD | OD | Net |
| Two Wheeler | Net | Net | Net | Net |
| Commercial Vehicle | Net | Net | Net | Net |
| MISD / PCV | Net | Net | Net | Net |

So the only cells that use the OD component are Private Car under Bundle,
OD-policy and Package/Comprehensive; everything else uses net premium. An unknown
vehicle type, an unknown policy type, or a missing cell resolves to "no basis" ->
hold, never a guessed basis.

**Please confirm (domain experts):**

- Is the matrix correct cell by cell - in particular, should a standalone-OD
  policy on a **two-wheeler or commercial vehicle** really rate on **net**
  rather than OD?
- Are **these four vehicle types** the complete and correct set, or are
  categories missing (GCV vs PCV split, taxi, three-wheeler, tractor)?
- The system recognises **only two answers - OD component or full net**. Are
  there real cases that should rate on the TP premium alone, or on a base OD
  excluding add-ons / NCB? If so, the two-value model is insufficient.
- Should the basis ever depend on the **insurer, product, or transaction type
  (new vs renewal)**, or is vehicle type x policy type genuinely the only thing
  that matters?

---

## 8. Partner slabs (which grid a partner reads)

Partners are not fixed to one commission band forever - finance confirmed slabs
are dynamic (a partner can move between, say, 70% and 85% over time). So the
platform keeps a **dated history** of slab decisions and rates each policy
against the slab that was in force on the policy's own date.

The rule: if a partner has any dated slab assignments, those are authoritative,
and the most recent one effective on-or-before the policy date wins. If the
partner has dated rows but none applies on-or-before that date (e.g. a February
policy for a partner whose earliest decision is dated March), the system
**refuses to rate it** and holds - it will not borrow a later decision. Only a
partner with no dated rows at all falls back to a single legacy pointer; if even
that is empty, it holds. Every assignment is audited; corrections are made by
archiving the wrong row and inserting a corrected one, never by editing in place.

**Note:** no real partner has been assigned a slab yet - the partner
name-to-type mapping sheet is still owed from finance (Section 14).

**Please confirm (domain experts):**

- Is it correct that **slab changes are never retroactive** (a policy dated
  before a slab change is rated on the old band)?
- When a partner's policy predates their first recorded slab decision, should it
  **hold**, or should a defined "onboarding" slab apply?
- Should slab changes always take effect on the **first of a month**, or do they
  ever take effect mid-month?

---

## 9. Reconciliation against insurer MIS (the flagging engine)

This is the control that checks the insurer actually paid us what our own figures
say the deal is worth. It **only flags** - it computes no payout and changes no
blessed figure. It reads an insurer's MIS statement, matches each row against our
Master Payout, and holds anything that does not confirm.

### 9a. The three checks

Each of our payout records is looked up against the staged insurer rows by
**canonical insurer + policy number**, and three checks decide the outcome:

1. **Policy exists in the MIS?** If there is no insurer row for this policy ->
   **NOT_FOUND**, held.
2. **Premium matches?** The insurer-reported premium must equal our net premium
   **exactly** - any non-zero difference (even one paisa) is a mismatch. The
   exact rupee variance is recorded and shown.
3. **Margin positive?** The commission we receive from the insurer ("incoming")
   must be **strictly greater** than what we pay the partner ("outgoing", defined
   as net payable). If incoming is less than or equal to outgoing, that is a
   loss / zero-margin flag.

A record is **MATCHED (clean)** only if the premium matches exactly AND incoming
strictly exceeds outgoing. Anything else is a **MISMATCH** and is held with a
reason naming each failing check. Critically, a check that *cannot be confirmed*
(missing insurer premium, missing incoming figure, or an outgoing that has not
been computed because the record is still held upstream) is left blank and
**held** - never coerced into a pass.

### 9b. Two ambiguity guards (also hold)

- **Conflicting insurer rows:** if more than one MIS row matches one policy with
  *differing* amounts, it is ambiguous -> held. (Identical duplicate rows are
  collapsed and are fine.)
- **Shared policy identity:** if more than one of our payout records shares the
  same insurer + policy number this cycle (e.g. a renewal reusing the number) and
  an insurer row exists, a single receivable cannot be attributed to one of them,
  so all such records hold - to prevent double-counting one receivable onto two
  payouts.

### 9c. Hold lifecycle and release

Every non-matched outcome opens a payout hold that behaves as a cross-cycle
queue. If a held record is held again in a genuinely new cycle, a
"cycles-carried" counter increments and it keeps its original "first held" date;
a same-cycle re-run (e.g. re-uploading a corrected MIS) does not inflate the
counter. Re-reconciling supersedes the prior open hold, so there is at most one
open hold per record. A hold is cleared only by an explicit **release**, which is
restricted to **Finance and Admin** roles (deliberately separated from the
Operations role that imports the MIS, because a release moves money past a known
discrepancy). Every import, reconcile and release is audited.

The insurer MIS file format is not yet locked, so columns are matched by a
best-effort alias list by default, with an operator-editable per-insurer column
mapping available when a known layout is named.

### 9d. Please confirm (domain experts)

- Check 2 uses **exact equality** on premium (zero tolerance - even 1 paisa
  mismatches). Do real insurer statements reconcile to the exact rupee, or should
  there be a small rounding tolerance before flagging?
- Check 3 requires incoming **strictly greater** than outgoing; an exact
  break-even (incoming == outgoing) is flagged as zero-margin. Is holding a
  zero-margin deal correct, or should equality be acceptable?
- Is **net payable** the right "outgoing" figure to compare against the insurer
  receivable, given the insurer's incoming figure may itself be gross?
- The insurer MIS "premium" column may be labelled net or gross. We compare it
  against our **net** premium. Which basis should reconciliation standardise on?
- Insurer MIS often lags issuance by a cycle. Should a **not-yet-reported policy
  (NOT_FOUND)** be a softer "pending" state rather than the same hold as a real
  mismatch?
- Is there an **aging threshold** (a hold older than N cycles) that should be
  escalated, and who is accountable when a hold ages unreleased?

---

## 10. Approval workflow and audit trail

Once a figure is computed, the record travels a fixed four-stage maker-checker
chain and advances one stage per sign-off:

**Operations check -> Review -> Approve -> Finance release** (the BRD names these
Pooja -> Rashi -> Deepak -> Finance, but the code treats them as *stages*, so
staffing is a user assignment, not a code change).

At each stage an approver can: **Approve** (advance one stage; the final approve
marks the record approved and ready for payout); **Reject** (kill it
permanently); **Send back** (return it exactly one stage for rework - refused at
the first stage); or **Edit** (a fully-audited money correction on one record,
which does not advance it - a correction is not a sign-off, and it never touches
the engine formula).

Who may act: today the **Operations** role owns the first two stages and
**Finance** owns the last two; an **Admin** is universal. A money edit may only
touch a whitelisted set of seven money fields, and after an edit the record is
re-checked so it can never be left with a partial money set. Every enqueue and
decision writes an append-only audit entry with before/after values.

**Please confirm (domain experts):**

- Is the four-stage route correct, and should each of the middle stages (Review,
  Approve) be performed by a **different person/role** than the stages next to
  them (true segregation)? Today the same role can sign two consecutive stages,
  and Admin can act at any stage.
- Is a **manual per-record money override by an approver** an accepted control,
  and are the right roles allowed to do it?
- Is a **permanent reject** (never revivable) correct, or is there a real need to
  resubmit a rejected record? (Hold is the separate "defer to a later cycle"
  state.)

---

## 11. Reports, dashboard status, and how held money is shown

The reporting layer is strictly read-only: it re-adds figures the engine already
stored and never recomputes money. Two rules matter for verification.

**Composite status.** Every screen shows one shared status per payout row,
computed by strict precedence: a calc-level HOLD always wins (money blank); then
an open reconciliation hold shows "mismatch" (a variance) or "hold" (insurer row
not found yet); a clean or released reconciliation shows "reconciled"; a computed
but not-yet-reconciled figure shows "calculated".

**Held money is never folded into totals.** Only "reconciled" and "calculated"
records sum into the headline Net Payable / Gross / GST / TDS figures. Held and
mismatched records appear only as an on-hold *count*, plus (where a computed
figure exists but is withheld) a separate on-hold *amount*. A held record with no
computable figure (e.g. an unresolved motor policy) is counted but never summed.
Report totals are added up in code over the visible rows (so a total always ties
back to its lines), never via a database sum. In the Master Payout export, a
held record's money columns print the literal text "HOLD", never a number.

The six BRD reports are: Partner Payout MIS; Insurance Company Commission (out
vs in margin, with unreceived commission shown as a dash and an "Awaiting MIS"
count); Pending Payout (aged exceptions); Error Report (mismatch / commission
loss / duplicate, each with a reason); GST & TDS; and Recovery Amount - which
renders a deliberate **blocked** state because there is no cancellation/clawback
data model or written recovery rule yet.

**Please confirm (domain experts):**

- Is a **"calculated but not yet reconciled"** figure correctly included in the
  headline Net Payable, or should the headline reflect only reconciled amounts?
- Should a partner be counted as **"cleared"** only when *every* one of its
  records this cycle is reconciled (all-or-nothing), or do you release a
  partner's clean records while others are held?
- Are the **aging buckets 0-30 / 31-60 / 61-90 / 90+ days** the right convention?
- Is keying the payout period to the **ingestion-batch month** (rather than a
  policy booking/effective date) correct?

---

## 12. Notifications / event flagging

When something noteworthy happens - a reconciliation mismatch, a hold release, a
business-closure file consolidated or failed, or an approval decision - the
platform records an in-app notification so a human sees it. This is
**notice-only**: there is no email/SMS path at all. Every notification is
"staged" (captured for the feed), never "sent". The vocabulary reserves "sent"
and "failed" for a future, separately-signed-off delivery feature that does not
exist yet. This is how the external-send seam stays uncrossed by construction.

**Please confirm (domain experts):**

- Are the eight event types the complete set you need surfaced, or are there
  others (a TDS threshold breach, a GST config change, an insurer overpayment)?
- Which of these events must eventually be **emailed**, and to whom?

---

## 13. Access control (roles) and audit coverage

Four roles drive all access: **Admin, Operations, Finance, Viewer** (new users
default to Viewer - least privilege). Each privileged action is gated at the one
place it is performed (reconciliation release = Finance/Admin; config edits =
Finance/Admin; user administration = Admin only; audit-log viewing =
Admin/Finance; and so on). The on-screen permission matrix is **computed from
the real gates**, so it can never claim a permission the system does not actually
enforce. User administration carries guardrails so the platform cannot lock
itself out (no self-deactivate, and the last active admin cannot be removed).

**Scope-honesty note:** the audit log today records **approval-workflow events
and user-administration events only**. Reconciliation imports, data ingestion,
rate-grid loads, and config changes are audited in their own service logs but are
a documented follow-up for the *unified* audit screen. A reviewer looking at that
screen today sees a genuine but partial trail.

**Please confirm (domain experts):**

- Is **Admin-only** correct for user administration (the action that can grant
  another account money-moving authority)?
- Is **Admin + Finance** the right audience for the audit log, or do
  auditors/compliance need a dedicated read-only role?
- Given today's audit trail covers approvals + user admin but not
  recon/ingestion/grid/config, which of those missing event types must be
  captured **before go-live** for your compliance needs?

---

## 14. The open finance decisions that block go-live

These are the items only finance / the business can settle. Nothing real loads or
pays until they close in writing. (Several were already sent to finance; this is
the current state.)

1. **Which month does each grid Excel govern?** No cell inside either workbook
   names a month; the filenames say May/June and the earlier PDFs said July.
2. **Four motor rates disagree** between the current Excel and the earlier July
   PDFs (e.g. commercial GCV 20% vs 9%; PCV 4-6 seater 35% vs 15%) - is the Excel
   the deliberate current rate or a working edit? Same question for three rows
   present only in the 85% book and an 85%-only SME grid block.
3. **Is the hidden "Large Partner" grid a real third tier in use**, and is the
   hidden "Life Regular" sheet in force?
4. **Exact fractional rate (29.142857%) or displayed rounded percent (29%)?**
   (Money rounding is settled; this is about the rate value itself, and it moves
   every payout.)
5. **"SAAS"-labelled partners paid zero today** - going forward do they pay 0%,
   the 70% grid, or the 85% grid? (Finance's own two rules collide for exactly
   this population, so it needs an explicit answer.)
6. **The 50/50 renewal hold** - what exactly releases the held 50% in a quarter:
   any fresh policy in that segment, or 7.5% fresh of the partner's total?
7. **The minimum-business gate** (30% fresh yearly / 7.5% fresh quarterly) - is
   it enforced or advisory, and assessed at quarter-end or financial-year-end?
8. **Annuity rates and the Life "PLUS" incremental benefit** - confirm from the
   Excel, or scrap.
9. **Declined / terrorism cases (NIL)** - is there a data column/flag, or is it a
   manual review each cycle?
10. **The Partner Data sheet** (partner name -> partner type mapping) is needed so
    partners load from your record, not a guess.
11. Two boundary questions: on a **multi-member health policy, whose age** picks
    the band (eldest?), and is the **SME Rs. 10-lakh review threshold** measured
    on premium (not sum assured)?

---

## 15. Consolidated list for your domain experts (the ask)

If the experts do only one thing, this is it. Grouped by theme. The full context
for each is in the section named.

**A. The money formula (Section 4)**
1. Grid rate GST-inclusive, so divide by (1 + GST%)? (Biggest single assumption.)
2. TDS on the ex-GST gross referral? And TDS a pure entity test (2% org / 1%
   individual), independent of GST registration?
3. Non-registered partner nets roughly GST% below the headline rate - intended?
4. Partner tier fully removed and baked into the grid - do your grids already
   bake it in?
5. Round half up to paise, gross rounded first?

**B. Data intake and identity (Section 5)**
6. De-dup identity = insurer + policy number + issue date; do renewals always
   carry a distinct issue date?
7. Are policy number / product / insurer / partner / net premium the right hard
   requirements for every product?
8. Manual alias mapping for unknown names (no auto-create, no fuzzy match) - is
   the alias table maintained and the load acceptable?

**C. Rate selection and holds (Section 6)**
9. Is a dash always "route to a human" and an explicit 0 always "pay zero"?
10. When rates/rules tie, is HOLD right, or is there a documented tie-break?
11. Does insurer category really vary by product and change month to month?

**D. Motor (Section 7)**
12. Confirm the OD/TP matrix cell by cell; is the four-vehicle-type set complete;
    is two-value (OD or net) sufficient?

**E. Reconciliation (Section 9)**
13. Exact premium match, or a rounding tolerance?
14. Strictly-greater margin (hold zero-margin), or accept break-even?
15. Is net payable the right "outgoing" to compare against insurer receivable?
16. Should NOT_FOUND (insurer lag) be a softer state than a real mismatch?
17. Is there a hold-aging escalation threshold you expect?

**F. Approvals, controls and audit (Sections 10, 13)**
18. Do the middle approval stages need distinct approvers (true segregation)? Is
    Admin-universal acceptable?
19. Is a per-record money override an accepted control?
20. Which currently-unaudited events (recon / ingestion / grid / config) must be
    on the compliance trail before go-live?

**G. The open business decisions (Section 14)**
21. Items 1-11 in Section 14 - especially the grid month, the four disputed motor
    rates, exact-vs-rounded rate, the SAAS-at-zero disposition, the 50/50 release
    trigger, and the Partner Data sheet.

---

*Prepared by Tanish for BeyondSure. This document describes the platform's
current logic on synthetic/test data; no real commission has been computed or
paid, and nothing has been sent from the platform. Corrections and additions
from your domain experts are exactly what we are looking for - the aim is to fix
anything wrong before the calculation logic is blessed and moves real money.*
