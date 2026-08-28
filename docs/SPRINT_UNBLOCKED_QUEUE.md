# SPRINT QUEUE - what we can do WITHOUT the client

> Written 2026-08-28 (s105 planning). Every number in this file was MEASURED
> this session against the real tree and the real database, not recalled.
> Section 8 lists what the measuring CORRECTED - read it before trusting any
> earlier summary of this material, including mine.
>
> One sprint per chat. Section 6 is the NEXT chat. Sections 3-5 are the queue
> behind it, in order.

## 1. Why this queue exists

The platform scored ~58/100 in the s104 assessment. The gap is NOT the
calculation engine - that half is blessed, frozen, independently oracled and
proven to the paise against the client's own sheet. The gap is:

- the **last mile** (a real reconcile, a human approval, an invoice, a send),
- **operability** (a month cannot be run without a developer),
- **regression protection** (no CI anywhere),
- and **motor - 61% of the book - which is NOT waiting on the client.**

> **CORRECTED 2026-08-28, same day this file was written.** The first
> version of this document, and the chat summary that preceded it, both said
> motor was blocked on a client answer for the OD/TP basis matrix. **That is
> wrong.** Finance gave that matrix on 2026-07-06 and re-stated it verbatim
> in writing at the s24 sign-off, where it was approved; OQ-14 is CLOSED.
> Motor is held by THREE gates that are all OURS (section 4A). Asking the
> client for the matrix again would have been a rule violation, and it was
> in my recommendation until it was measured. This is the largest single
> correction in this file - see section 8, item 6.

This queue covers only what needs NOBODY outside this repo. The client asks
are section 7 and travel on their own mail.

## 2. The single most important measured fact

**17 real insurer commission statements arrived on 2026-08-26 and nothing has
been done with them.** Rashi Choudhary, Wed 26 Aug 16:03, logged at
`correspondence/rashimail26aug2026.md`, verbatim: "Please check the inward
commission statements for the month of july 2026". They sit in
`client_data/reincomingcommissionconcord/` - 13 insurers, ~300 data rows.

This matters more than its size, because of what the codebase itself says.
`backend/core/invoices.py:535-545` carries this recorded decision:

    #  1. BEFORE - the cycle has no RECONCILED run. WARNED and recorded on the
    #     audit row ... rather than refused, because no real insurer MIS file
    #     exists yet: a hard refusal today would block every legitimate
    #     generate on a state the client has not yet given us the means to
    #     reach. Flip it the moment one does.

    REQUIRE_RECONCILED_TO_GENERATE = False

The client has now given us the means. The switch is still False. Until a
real reconciliation run exists, the Rs 59,030.59 overpayment path that
AUD-P1-002 recorded stays open BY DESIGN, and we cannot legitimately close
it. Loading these files is the precondition for closing it.

Measured state today: `ReconciliationRun` = **0 rows**. Reconciliation has
never run on real data, anywhere.

## 3. STEP 0 - the safety net (no behaviour changes, ~half a day)

Do this FIRST. It changes no output; it makes every later step provable.
This is the direct answer to "make the system better and not worse".

**0a. CI.** Measured: no `.github` anywhere.
`scripts/render_build.sh` runs `pip install`, `npm ci && npm run build`,
`collectstatic` - **no tests**. The ONLY gate is the pre-commit hook on one
laptop. A push from anywhere else reaches the client-facing instance
untested. Add a workflow running `python scripts/preship.py` plus the
frontend scripts below.

**0b. The frontend is not in the ship gate.** Measured: preship's gates are
ascii / syntax / freeze / behavior / audit_log / fix_proof / audit. There are
**16 frontend test files** (`frontend/src/**/*.test.ts`) and **nothing ever
runs them**. `package.json` already defines `typecheck`, `lint`, `test`.
`npm run build` does run `tsc --noEmit`, but only at Render deploy time - so
a type error is caught after the commit, not before it. Wire the three
scripts into preship (or CI) so a broken frontend test fails the commit.

**0c. The audit register cannot record a fix.** Measured: 126 current
findings, 14 MONEY-severity, all reading `CONFIRMED`. But `CONFIRMED` means
"verified true", NOT "unfixed" - and at least four of the fourteen are
already fixed (section 8). There is no remediation field, so the register
overstates live danger and cannot be used to drive work. Add a
`remediation` field (`OPEN` / `FIXED <commit>` / `CLIENT` / `ACCEPTED`) plus
a `--report --open` view. Cheap, and it is what makes the other 12 findings
actionable instead of alarming.

## 4. STEP 1 - RECON-1: the first real reconciliation (the flagship)

The lowest-scoring area (35/100) scores low purely because no real insurer
file has ever been loaded. The file is on disk.

### 4a. The format problem, measured file by file

`backend/core/recon.py:156` parses with `openpyxl.load_workbook` only.
openpyxl reads OOXML only. Running it against all 17 files:

| Bucket | Count | Files |
|--------|-------|-------|
| True `.xlsx`, opens today | 6 | ABHI, IFFCO TOKIO, MAGMA, NIVA BUPA, TATA, care |
| `.csv`, plain text | 4 | ICICI cycle 1, ICICI cycle 2, kotak, reliance |
| Named `.xls`, ACTUALLY OOXML | 3 | roal week 3, roal week 4, royal week 2 |
| Named `.zip`, ACTUALLY gzip TSV | 2 | both hdfc |
| Genuinely legacy OLE2/BIFF `.xls` | 1 | SHRIRAM |
| Genuinely binary `.xlsb` | 1 | go digit |

**Every file that fails today fails because its EXTENSION LIES.** The three
"royal" files are ordinary OOXML workbooks with a wrong suffix - openpyxl
refuses them on the name alone. The two hdfc `.zip` files are gzip streams
(magic `1f 8b`) whose gzip header even carries the real inner name
(`202607_193_BC100104.xls`), and the decompressed payload is TAB-SEPARATED
TEXT with a proper header row (`Policy_Num`, `Commission_perct`,
`TOTAL_COMM`, `COMM_OD_PERCT`, ...). Three layers of misnaming on one file.

Measured result of dispatching on CONTENT (magic bytes) instead of
extension: **15 of 17 parse with NO new dependency.** Only SHRIRAM (needs
`xlrd`) and go digit (needs `pyxlsb`) require a library, and neither is in
`backend/requirements.txt` today (measured: only openpyxl is present).

**The design conclusion, which follows from the project's own rule:** the
reader must sniff content and dispatch on it, and must REFUSE LOUDLY on an
unrecognised magic - never guess from the suffix and never half-parse. A
file whose name lies is exactly the shape that produces a silent wrong
number. Adding the 2 libraries is a separate, later call; 15 files is enough
to prove the path.

### 4b. What reconciliation actually needs

`recon.MIS_COLUMNS = ('policy_no', 'insurer', 'premium',
'incoming_commission')` - only **four fields** per row. This is a mapping
problem, not a modelling problem. The 13 insurers use 38-63 columns each, so
the work is one column-map per insurer, expressed as versioned DATA
(`source_templates` / recon mappings), never as code. `recon.save_mapping`
already exists and is role-gated.

### 4c. Sequencing, and the seam

Reconciling touches real commission data - **seam (c)**. So RECON-1 splits:

1. **MEASURE (no sign-off needed): zero writes.** Parse all 15 readable
   files, map the four columns per insurer, and produce a dry-run match
   report against the loaded July cycle: matched / NOT_FOUND / premium
   mismatch / commission mismatch, per insurer, with rupee totals. Nothing
   is written to the database. This is the deliverable that tells us whether
   the platform's July figures agree with what the insurers actually paid -
   and it is the first time that question will ever have been asked.
2. **APPLY (needs an explicit seam-(c) go):** stage the runs, reconcile,
   record the outcome. Local first, then hosted via
   `scripts/hosted_apply.ps1`, ending with an export + `db_backup.py` per the
   three-day recovery rule.

Proof of done: the match report footed two ways (parsed rows vs stored
records), and every NOT_FOUND explained by name rather than left as a count.

## 4A. MOTOR - the biggest block of money, and it is OURS

116 of 189 July records, Rs 9,35,554 of premium. Every one currently reads
the same hold: *"Motor is platform-held until finance settles the motor book
(D-2; OD/TP basis matrix OQ-8)"* - a message that names a question the
client answered seven weeks ago. **The hold text is stale, and it is what
made me believe motor was client-blocked.**

**The rule, settled and approved (s24 item 1.3, verbatim):** "PVT CAR = OD
Amount for Bundle / OD / Package-Comp, Net for TP; Two Wheeler / Commercial
Vehicle / MISD-PCV = Net Premium Amount for all policy types."

**What we already hold, measured 2026-08-28:**

| Input the matrix needs | State |
|---|---|
| `vehicle_type` on the policy | present on **115 of 116** (1 blank) |
| `od_amount` where the OD basis applies | **49 of 49** - every one |
| Vehicle vocabulary | 3 tokens: `PVT - 4W` (49), `PVT - 2W` (64), `CV - GCV` (2) |

**The three gates, all ours:**

1. `MotorBasisRule` = **0 rows.** The answered matrix has never been loaded
   as versioned config.
2. **No motor grid version is ACTIVE** - all four are DRAFT (2) or ARCHIVED
   (2), all at 2026-07-01.
3. The engine's motor hold sits in the **frozen compute region**, so
   releasing it is a seam-(a) act needing fresh sign-off (D-03 records this
   as four acts: grid answer + matrix load + activate + frozen-region edit).

**What genuinely still needs the client - and it is small:** 4 insurers have
no motor category (Bajaj Allianz 7 policies, Zuno 5, IndusInd 2, Universal
Sompo 1 = **15 of 116**). Those hold; the other **101 could price**. Drafted
at `correspondence/2026-08-28-motor-asks-DRAFT.md`, `ask_check` run and every
flag opened.

**Sequencing note:** this is a seam-(a) sprint and must not be folded into
RECON-1. It also inherits MOTOR-ZERO-1 - but measured, that is hygiene not
live risk: the stored 0-rate cell is `CAT_B | PVT2W_TP_MOTORBIKE_GODIGIT`,
and Go Digit resolves to **CAT_A**, so no live policy reaches it. Two of the
three questioned cells have **0 policies** on them today.

## 5. STEP 2-4 - the queue behind RECON-1

**STEP 2 - the belts RECON-1 unlocks.** Only legitimate once a real
RECONCILED run exists:
- Flip `REQUIRE_RECONCILED_TO_GENERATE` to True. Closes AUD-P1-002's
  Rs 59,030.59 path. Measure first how many existing batches it would refuse
  (the D-20 method), and state the number before flipping.
- **AUD-B7-002, still genuinely open** (measured: nothing compares a stored
  `tds_pct` to the partner's live basis; `invoices._tds_rate` reads the
  snapshot only). A `Partner.tds_basis` edit after calculation leaves the
  batch paying the OLD rate while the advice prints the NEW basis label.
  Add a generate-time belt that refuses LOUD on drift - peer of the existing
  50/50 chain belt. Worth ~1 percentage point of gross per affected record.

**STEP 3 - U-06, before the August book is loaded.** This is
calendar-driven, and it is the only path in the system to a SILENTLY WRONG
RATE rather than a hold. `MembershipTable`s are per month and refinements do
not carry forward. That was fail-safe while a missing entry meant a HOLD;
after the D-23/PA act it is not - `health_rate_row` now carries a generic
entry AND a PA refinement for all 39 insurers, so a new month's table starts
with the generic entries only and **an August PA policy prices on the
insurer's ordinary row, silently**. The ledger (s99) records two candidate
shapes: refuse the load when a superseded table carried refinements, or
carry refinements only (never plain aliases) forward under their own audit
action. This changes the grid publish path, so the shape is a decision, not
a build - it needs picking before it is written.

**STEP 4 - operability, so a month runs without a developer.** The
structural gap. Today a new grid book, a changed column layout or a new
insurer mapping is each a code edit. Concretely: the D2 dimensional grid has
no API route at all (the `/rate-grids` screen still reads the LEGACY flat
model the engine does not use); there is no write surface for source
templates; and the cycle selector is hardcoded
(`frontend/src/lib/cycles.ts:8` `DEFAULT_CYCLE = '2026-07'`, `recentCycles`
offers `fwd=1`, so **September is unreachable** - AUD-E2E-008, one of only
two OPEN findings). The cycle fix is an hour; the grid and template surfaces
are the real sprint.

## 6. THE NEXT CHAT - REVISED once motor turned out to be ours

**STEP 0 (all three items), then MOTOR (section 4A).**

This is a change from this file's first version, which put RECON-1 next.
Motor is 61% of the book, the rule is settled and approved, and every input
it needs is already on the policies. It is simply the largest amount of
money the platform can start computing correctly, and nothing outside this
repo is holding it.

Order within the chat:

1. **Step 0 first** - half a day, no behaviour change. It matters MORE here
   than it did before, because motor is a **seam-(a)** sprint that ends in a
   frozen-region edit. Going into that with CI and a red-proof gate is worth
   the half day.
2. **Motor, as four gated acts** (D-03's own decomposition): load the matrix
   as `MotorBasisRule` config -> map the three vehicle tokens to the
   matrix's classes -> activate a motor grid version -> the frozen-region
   edit. **Each needs your explicit seam-(a) go**, and the four-insurer
   answer is NOT a prerequisite - those 15 policies simply keep holding
   while the other 101 price.
3. **Send the motor mail** (`correspondence/2026-08-28-motor-asks-DRAFT.md`)
   at the start, so the 15 can be closed whenever she replies.

**RECON-1 moves to the chat after**, unless the insurer statements become
urgent for a payout run - it is still the flagship for the reconciliation
score, and step 0 serves it equally well.

Not in the next chat, deliberately: the two extra parser libraries, the
RECONGATE-1 flip (it needs a real recon run first), U-06, and every
operability surface.

## 7. Client asks - CORRECTED

**Already sent 2026-08-26 and still unanswered - do NOT re-ask any of
these:** the April grid book; the SERNET row's policy number; the recovery
amount; the PA labelling (C-06); and the issue date for `0239877316`.

**NOT a client ask - it is answered:** the motor OD/TP basis matrix. See
section 4A.

**Drafted, ready for Tanish to send:**
`correspondence/2026-08-28-motor-asks-DRAFT.md` - the four insurers with no
motor category (15 policies) and the three unreadable Motor-sheet cells.
`ask_check` exit 1; all flags opened and answered in the file (every one was
about the SME grid, and motor categories provably differ from SME ones -
Magma, IFFCO Tokio and Chola are each motor CAT_B but SME CAT_A).

**Still to draft, not yet sent:** SME sub-line rows for Tata AIG "Workman
Insurance" and ICICI Lombard "Group Mediclaim" (Rs 2,83,064.41,
SME-SUBLINE-1); and what the monthly insurer-MIS feed actually is - format,
sender, cadence - now that we have seen 17 real files in 6 different shapes.

Do not send two mails in a day.

## 8. WHAT THE MEASURING CORRECTED (read this one)

The s104 GRID-1 brief shipped with five wrong claims that only measuring
caught. Same discipline here. These are things I said or implied BEFORE
measuring this session, and what is actually true:

1. **"14 confirmed money findings" overstated the danger.** `CONFIRMED` in
   this register means "verified true", not "unfixed". Measured status of
   the 14: **AUD-P1-001 is FIXED** (the leading backtick - `normalize.
   normalize_policy_no` strips the text marker, and 0 of 189 stored policies
   carry one); **AUD-P3-003 is FIXED** (the zero-rupee document now carries a
   server-authored note with an explained / under-review split,
   `invoices.py:1005`); **AUD-E2E-005 and AUD-E2E-011 were FIXED in s98**;
   **AUD-P1-002 is BUILT BUT SWITCHED OFF** by a stated decision, not
   missing. Five of the six client-blocked ones are genuinely blocked. Only
   **AUD-B7-002** is an open, unblocked, buildable money defect.
2. **I said the reconciliation loader would need a rewrite for these files.**
   Wrong emphasis - 15 of 17 need no new library at all, and the real defect
   is dispatch-on-extension, which is a smaller and much better-defined fix.
3. **I did not know the file-format trap existed.** Three files are OOXML
   wearing an `.xls` name; two are gzip TSV wearing a `.zip` name. Had the
   sprint started from the file names, it would have concluded that 7 files
   were unreadable and asked the client to resend them. That would have been
   a wrong ask, and it is exactly the failure the "a filename is not
   contents" rule exists to stop.
4. **I said `render_build.sh` runs no tests.** True, but I first looked for
   it at the repo root, where it does not exist - it is at
   `scripts/render_build.sh`. The conclusion held; the evidence I would have
   cited was wrong.
5. **"No CI" is confirmed and is worse than it sounds** - not just missing
   test automation, but 16 existing frontend test files that no gate on any
   machine has ever executed.
6. **THE BIG ONE - I said motor was blocked on the client, and it is not.**
   Both the first version of this file and the chat answer before it named
   "the motor OD/TP basis matrix" as the single biggest client-blocked item
   and recommended a mail asking for it. Finance PROVIDED that matrix on
   2026-07-06 and re-stated it verbatim in writing at the s24 sign-off,
   where it was approved (OQ-14 CLOSED). Sending that ask would have been
   the exact rule violation `ask_check` exists to prevent. Motor is held by
   three gates that are all ours (section 4A), and 101 of its 116 records
   could price with no client input at all. Found only by opening the
   ledger instead of trusting D-03's summary line - which still reads
   "until finance settles the OD/TP basis matrix", and the engine's live
   hold text on all 116 records still cites the superseded "OQ-8".
7. **What the client genuinely still owes on motor is 15 policies, not
   116** - four insurers with no motor category. Two of the three
   questioned motor grid cells have ZERO live policies on them, and
   MOTOR-ZERO-1's stored zero is unreachable (it is a CAT_B cell on a Go
   Digit row; Go Digit resolves CAT_A).

Nothing in sections 3-7 rests on a claim that was not re-checked against the
tree or the database this session.
