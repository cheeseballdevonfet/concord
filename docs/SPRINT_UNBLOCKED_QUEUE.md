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
> Motor is held by gates that are all OURS (section 4A). Asking the client
> for the matrix again would have been a rule violation, and it was in my
> recommendation until it was measured. **A SECOND re-check the same day
> then found that my correction was itself over-optimistic** - I said 101
> of 116 records could price; the true figure is ZERO, because two further
> gates (a missing `vehicle_row` derivation and unauthored motor aliases)
> were missed on the first pass. See section 8, items 6 and 8.

This queue covers only what needs NOBODY outside this repo. The client asks
are section 7 and travel on their own mail.

## 2. The single most important measured fact

**17 real insurer commission statements arrived on 2026-08-26 and nothing has
been done with them - and 13 of them parse with the code exactly as it
stands** (measured by running `recon.parse_mis_workbook` on all 17; see 4a,
which corrects this document's first, wrong account of the format problem). Rashi Choudhary, Wed 26 Aug 16:03, logged at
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

### 4a. The format problem - CORRECTED, I was wrong twice here

> **The first version of this section was substantially WRONG.** It said
> `recon.py` "parses with openpyxl only", that **7 of 17** files fail, that
> every failure is caused by a lying file extension, and it recommended
> building content-sniffing with loud refusal. I had grepped ONE line
> (`openpyxl.load_workbook` at `recon.py:156`) and inferred the behaviour
> instead of running the function. Running it gives a different answer.

**`recon.parse_mis_workbook()` - the real function, run on all 17:
13 PARSE today, 4 fail.**

| Outcome | Count | Files |
|---|---|---|
| Parses today, no change needed | 13 | ABHI, IFFCO TOKIO, MAGMA, NIVA BUPA, TATA, care, ICICI x2, kotak, reliance, **roal wk3, roal wk4, royal wk2** |
| gzip-compressed TSV - loud refusal | 2 | both hdfc |
| Legacy OLE2 `.xls` - loud refusal | 1 | SHRIRAM |
| Binary `.xlsb` - fails in openpyxl | 1 | go digit |

**The three misnamed "royal/roal `.xls`" files already parse.** They are
OOXML with a wrong suffix, and the loader does not care, because it
already sniffs bytes.

**The "design conclusion" I proposed ALREADY EXISTS**, under a recorded
decision. `parse_mis_workbook`'s own docstring: *"DR-1c: the on-disk
container is byte-SNIFFED, never inferred from the filename - real XLSX
opens via openpyxl; delimited TEXT (the real HDFC tab-separated-despite-
.xls and ICICI CSV shapes) reads via misfile into the same sheet-like
rows; a genuine OLE2 legacy .xls or any other container is a LOUD
ValueError, never a guessed parse."* `misfile.sniff_kind` classifies on
leading bytes only. It even anticipates the exact HDFC shape. Recommending
we build this was recommending we build what is already there.

**The real gap is narrow, and the refusals are already correct:**

- **gzip (2 hdfc files) - the only genuine code gap, and it is small.**
  `sniff_kind` knows ZIP, OLE2 and TEXT; a gzip stream (`1f 8b`) falls to
  TEXT, hits NUL bytes and raises the loud "unrecognised binary file
  format". Correct behaviour, not a bug. Add a gzip branch that
  decompresses and re-sniffs, and the existing TSV path handles the rest -
  **no new dependency.** (The payload is tab-separated text with a proper
  header: `Policy_Num`, `Commission_perct`, `TOTAL_COMM`, `COMM_OD_PERCT`.)
- **SHRIRAM (legacy OLE2) and go digit (`.xlsb`)** would each need a new
  library (`xlrd`, `pyxlsb`; neither is in `backend/requirements.txt`).
  **Adding them may be the wrong call.** The existing refusal already tells
  the sender what to do - *"re-export the statement as .xlsx or as CSV /
  tab-separated text"* - and asking two insurers to change an export is
  cheaper and safer than carrying two more binary parsers on the money
  path. Decide it deliberately; do not default to adding dependencies.

So RECON-1 is SMALLER than this document first claimed: 13 files are
readable with no code change at all, and the work is the per-insurer
column mapping (4b), not the container layer.

### 4b. What reconciliation actually needs

`recon.MIS_COLUMNS = ('policy_no', 'insurer', 'premium',
'incoming_commission')` - only **four fields** per row. This is a mapping
problem, not a modelling problem. The 13 insurers use 38-63 columns each, so
the work is one column-map per insurer, expressed as versioned DATA
(`source_templates` / recon mappings), never as code. `recon.save_mapping`
already exists and is role-gated.

### 4c. Sequencing, and the seam

Reconciling touches real commission data - **seam (c)**. So RECON-1 splits:

1. **MEASURE (no sign-off needed): zero writes.** Parse the 13 files that
   already parse, map the four columns per insurer, and produce a dry-run match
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

> **TWO MOTOR COUNTS APPEAR IN THIS DOCUMENT AND BOTH ARE RIGHT -
> they count different things.** Measured 2026-08-29 against the live
> local database: **116** is every motor record in the July run (and
> every motor policy loaded - the two happen to be equal). **107** of
> those carry a July `issue_date`, which is the population a probe run
> at July dating actually touches, so section 8's "0 of 107 July
> policies" is not in conflict with the 116 here. The s105 handoff
> called this pair a mismatch and left it as a test case for
> `scripts/doc_consistency.py`. THE CHECKER CANNOT CATCH THIS CLASS
> and should not be stretched to: neither value is retired, so there
> is nothing to register. Two live numbers for two differently-defined
> sets is an AMBIGUITY, and the fix for an ambiguity is to say what
> each one counts - here, once, in writing.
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

**The gates, all ours - FIVE of them, not the three this section
listed.** `docs/DECISIONS.md` D-03 is the authority and its count was
corrected twice on 2026-08-28, the second time after an independent
re-check: (1) `rate_resolver`'s OWN motor refusal, (2) the engine
hold - and it is the ENGINE gate that returns first on the production
money path, (3) no ACTIVE motor grid version, (4) `vehicle_row` is
underivable from any policy, (5) `motor_insurer_category` resolves
for no policy. The three below are this section's ORIGINAL list, left
as written so the correction is visible rather than tidied away.
Note that `MotorBasisRule` being empty - item 1 below - is the
WEAKEST of the gates by D-03's own reading, because the matrix
already lives in code as `motor_basis.MATRIX_1_3`.

1. `MotorBasisRule` = **0 rows.** The answered matrix has never been loaded
   as versioned config.
2. **No motor grid version is ACTIVE** - all four are DRAFT (2) or ARCHIVED
   (2), all at 2026-07-01.
3. The engine's motor hold sits in the **frozen compute region**, so
   releasing it is a seam-(a) act needing fresh sign-off. The acts are
   ALL OURS: matrix load, activate, frozen-region edit. CORRECTED
   2026-08-29 - this line used to read "D-03 records this as four
   acts: grid answer + matrix load + activate + frozen-region edit",
   and it was WRONG twice over. D-03 says no such thing (that phrasing
   came from the s76 audit entry), and there is no client "grid
   answer" outstanding: the OD/TP basis matrix was answered
   2026-07-06 and re-stated verbatim at the s24 sign-off, so asking
   for it again is a re-ask.

**CORRECTED the same day - an earlier version of this section said "15 of
116 hold, the other 101 could price". That is FALSE: NO motor policy can
price today.** Two further gates, both OURS and both unrelated to the
client, were missed on the first pass and found only by resolving a real
policy through the production path:

4. **`vehicle_row` has no `source_ref` and nothing derives it.** The MOTOR
   `vehicle_row` `RateDimension` is `match_kind=EXACT` with an EMPTY
   `source_ref` - unlike every other dimension (health `rate_row` ->
   `health_rate_row`, SME `sub_line` -> `sme_sub_line_map`, motor
   `category` -> `motor_insurer_category`). `grep` finds `vehicle_row` only
   in `grid_parse_specs.py`, which builds cells FROM the book. So
   `rate_resolver._raw_input(policy, '')` returns absent and **every** motor
   policy holds on it. Mapping 3 vehicle types x 8 `type_of_policy`
   spellings -> the 20 grid tokens is a real money-path BUILD, not a config
   load.
5. **`motor_insurer_category` resolves for 0 of our 12 motor insurers.**
   Its `source_key`s are book shorthand ("Go Digit", "Tata") with EMPTY
   `alternatives`; policies carry canonical names ("Go Digit General
   Insurance Limited"). `grid_name_maps.PAIRS` has 25 entries and **none
   for motor** - the alias act was never authored for it. The mechanism
   exists (`map_grid_names`), the pairs do not.

`MotorBasisRule` being empty is the WEAKEST gate, not the first: the matrix
already lives in code as `motor_basis.MATRIX_1_3`, `grid_loader` lints the
book against it, and the stored cells already carry the right basis (only
`PVT4W_OD_BUNDLE_COMP` is OD, all others NET).

**What genuinely still needs the client:** the motor category for 4
insurers - Bajaj Allianz (7 July policies), Zuno (5), IndusInd (2),
Universal Sompo (1) - verified absent from BOTH of the book's own row-4
list strings, read in full. Necessary but nowhere near sufficient. Drafted
at `correspondence/2026-08-28-motor-asks-DRAFT.md`; `ask_check` run, every
flag opened, and the draft's SECOND ask was deleted as wrong (see below).

**Sequencing note:** this is a seam-(a) sprint and must not be folded into
RECON-1, and it is now sized as a BUILD (the `vehicle_row` derivation plus
the motor alias pairs), not a config load. MOTOR-ZERO-1 is downgraded to
hygiene: the stored 0-rate cell is `CAT_B | PVT2W_TP_MOTORBIKE_GODIGIT`, the
row is Go-Digit-specific, and Go Digit is a **CAT_A** insurer, so no policy
can reach it; its CAT_A twin is correctly stored at 27.0000. The other two
cells I had flagged are non-issues: in the JULY book `PCV - 3 Wheeler -
Royal Sundaram` and `CV - GCV - HDFC` Cat B are **blank** (absent -> holds,
correct), and the parser read their Cat A TEXT rates correctly
(`PCV_3W_ROYAL_SUNDARAM` 18.0000, `CV_GCV_HDFC` 26.0000).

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

## 6. THE NEXT CHAT - REVISED TWICE, and this is the settled call

**STEP 0 (all three items), then RECON-1 stage 1 (MEASURE only).**
Send the motor mail the same day. **Motor is the sprint AFTER, with its
own brief.**

This flipped twice in one session, so the reasoning is recorded rather
than just the answer:

- v1 said RECON-1, believing motor was client-blocked.
- v2 said MOTOR, on finding the basis matrix was answered and assuming
  motor was a config load away - **that version claimed 101 of 116 could
  price, which was false.**
- v3 (this one) is back to RECON-1 first, because motor turned out to need
  a real BUILD: a `vehicle_row` derivation that does not exist in any
  form, plus motor alias pairs that were never authored. That is a
  money-path design decision (how 3 vehicle types x 8 `type_of_policy`
  spellings collapse onto 20 grid tokens) and it deserves its own
  measured brief, not a corner of another sprint.

Order within the chat:

1. **Step 0** - half a day, no behaviour change, and it serves BOTH the
   reconciliation work and the motor sprint behind it.
2. **RECON-1 stage 1** - parse the 13 statements that already parse, map the four
   `MIS_COLUMNS` per insurer as versioned DATA, and produce a dry-run match
   report against the July cycle with ZERO writes. Needs no seam sign-off,
   runs start to finish without waiting on anyone, and ends by answering
   for the first time whether our July figures agree with what 13 insurers
   say they paid.
3. **Send the motor mail** (`correspondence/2026-08-28-motor-asks-DRAFT.md`)
   - one ask, and it has lead time, so it should not wait for the motor
   sprint to start.

Not in the next chat, deliberately: the two extra parser libraries, the
RECONGATE-1 flip (needs a real recon run first), the motor build, U-06,
and every operability surface.

## 7. Client asks - CORRECTED

**Already sent 2026-08-26 and still unanswered - do NOT re-ask any of
these:** the April grid book; the SERNET row's policy number; the recovery
amount; the PA labelling (C-06); and the issue date for `0239877316`.

**NOT a client ask - it is answered:** the motor OD/TP basis matrix. See
section 4A.

**Drafted, ready for Tanish to send:**
`correspondence/2026-08-28-motor-asks-DRAFT.md` - a SINGLE ask: the four
insurers with no motor category (15 policies). The second ask about three
Motor-sheet cells was DELETED as wrong in all three items (section 8, item
8b).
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
2. **[SUPERSEDED by item 10 - this item was itself wrong.]** It read: "15 of
   17 need no new library at all, and the real defect is
   dispatch-on-extension." Both halves are wrong. The real function parses
   **13 of 17 today**, and dispatch-on-extension is NOT the defect - the
   loader already byte-sniffs under DR-1c. The only genuine gap is gzip.
3. **[SUPERSEDED by item 10 - the "file-format trap" was not a trap.]** It
   claimed the three OOXML-named-`.xls` files would be wrongly judged
   unreadable. They parse fine TODAY, precisely because the loader sniffs
   bytes. The lesson stands in a different form: I would have sent a wrong
   ask had I planned off my own reading of ONE grepped line - which is what
   item 10 records.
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
   gates that are all ours (section 4A). **[This item originally continued
   "and 101 of its 116 records could price with no client input at all" -
   that is FALSE, see item 8; the true figure is ZERO.]** Found only by opening the
   ledger instead of trusting D-03's summary line - which still reads
   "until finance settles the OD/TP basis matrix", and the engine's live
   hold text on all 116 records still cites the superseded "OQ-8".
7. **What the client genuinely still owes on motor is 15 policies, not
   116** - four insurers with no motor category. Two of the three
   questioned motor grid cells have ZERO live policies on them, and
   MOTOR-ZERO-1's stored zero is unreachable (it is a CAT_B cell on a Go
   Digit row; Go Digit resolves CAT_A).

8. **SECOND RE-CHECK, same session, prompted by Tanish asking again -
   THREE more of my claims were wrong.** (a) "101 of 116 motor records can
   price with no client input" is FALSE; **no** motor policy can price,
   because the `vehicle_row` dimension has no `source_ref` and nothing
   derives that token from a policy, and `motor_insurer_category` resolves
   for 0 of 12 insurers (book shorthand keys, empty `alternatives`, no
   motor pairs in `grid_name_maps`). (b) The motor mail's SECOND ask was
   wrong in all three of its items and has been deleted - the "HDFC 25 vs
   26" was me comparing the Cat A text against the May-June stale Cat B
   formula, and in the July book those Cat B cells are simply BLANK. (c) I
   framed `MotorBasisRule = 0 rows` as a primary gate; it is the weakest,
   since the matrix already lives in `motor_basis.MATRIX_1_3` and the
   stored cells already carry the correct basis.
9. **What held up under the second check:** the matrix IS answered -
   re-verified at the PRIMARY source this time
   (`correspondence/2026-07-11-pooja-blocker-answers-reply.md:87`, her own
   words plus a full 4x4 table, indexed `completeness: FULL`), not the
   ledger bracket I first relied on; the motor hold IS inside the frozen
   region (`engine.py:239`, region lines 75-364); `vehicle_type` 115/116
   and `od_amount` 49/49; no ACTIVE motor version; and the four insurers
   ARE genuinely absent from both of the book's row-4 list strings, read in
   full - so that one ask stands.

10. **THIRD re-check, prompted by Tanish again ("i still dont trust ur
    numbers.. now even ur code is lying"). He was right a third time, and
    this round found a bug in MY OWN PROBE as well as in my claims.**
    (a) **RECON-1's whole format premise was wrong.** `recon.py` does NOT
    parse with openpyxl only and does NOT dispatch on extension: it
    byte-sniffs under a recorded decision (**DR-1c**) and refuses unknown
    containers LOUDLY. Running the real function: **13 of 17 parse today**,
    not 10, and the three misnamed "royal .xls" files are among them. The
    "design conclusion" this document proposed already exists in the code.
    I had grepped one line and inferred behaviour instead of executing it -
    the same mistake as the motor one, in a different module.
    (b) **"Every motor policy holds on `vehicle_row`" was imprecise.** What
    actually happens today is that `resolve_rate` refuses at its OWN
    `hold_category=PLATFORM` motor gate - a THIRD motor hold, in the
    resolver, distinct from the engine's, which I had not named. The
    `vehicle_row` failure is the NEXT wall, not the current one. The
    conclusion (motor needs a build) is unchanged; the statement was wrong.
    (c) **A probe bug of my own:** the first insurer-category sweep used
    `setdefault` on the first policy seen per insurer, silently mixing
    issue dates across month-versioned membership tables - it reported Tata
    AIG as both `CAT_A` and `None` in two runs. Re-run with the date
    controlled and a CONTROL group (SME, which demonstrably prices): **SME
    12 of 13 resolve `CAT_A`** (the one failure is a 2025-dated policy
    predating the table) while **motor is 0 of 107 July policies**, each
    naming the missing insurer. The motor finding survives; the first
    version of the probe did not deserve to be believed.

**Method note.** Items 6-8 and 10 were all found the same way: by refusing
to let a SUMMARY stand for a SOURCE, and - item 10 - by running a CONTROL:
the same probe against data that demonstrably works, so a broken probe
cannot masquerade as a finding. Any claim about what code DOES must come
from executing it, never from reading a fragment of it. D-03 and D-48 summarised a client answer and
got it backwards; my own first motor pass summarised "the inputs are
present" as "it can price" without resolving one policy through the
production path. Both times the fix was to run the real code path or open
the real file. Every quantitative claim in this file has now been produced
that way.
