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
- and **61% of the book** gated on one client answer (motor OD/TP).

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

## 6. THE NEXT CHAT

**STEP 0 (all three items) + STEP 1 stage 1 (MEASURE only).**

Why together: step 0 is half a day, touches no behaviour, and gives step 1 a
gate to be proven against. Why stop at "measure": the parse-and-match report
needs no seam sign-off, so the next chat can run start to finish without
waiting on anything, and it ends by putting a real number in front of you -
does the platform's July computation agree with what 13 insurers say they
paid? The apply is then a separate, gated act with that number already known.

Not in the next chat, deliberately: the two extra parser libraries, the
switch flip, U-06, and every operability surface.

## 7. Client asks (not this queue - one mail, run through ask_check.py)

Motor OD/TP basis matrix (116 of 189 records, Rs 9,35,554 premium - the
single biggest unlock); the April grid book; SME sub-line rows for Tata AIG
"Workman Insurance" and ICICI Lombard "Group Mediclaim" (Rs 2,83,064.41,
SME-SUBLINE-1); PA labelling; the issue date for `0239877316`; and what the
monthly insurer-MIS feed actually is - format, sender, cadence - now that we
have seen 17 real files in 6 different shapes. Four asks are already sent and
unanswered; do not send two mails in a day.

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

Nothing in sections 3-6 rests on a claim that was not re-checked against the
tree or the database this session.
