# SPRINT: prove it is real, fix it, prove it is fixed

> Written 2026-08-28 (s105) after Tanish forced four re-checks in one session
> and was right every time. Its scope was set by an INDEPENDENT seven-agent
> adversarial sweep (`wf_84a37f50-205`), not by my own reading - because my
> own reading was wrong three times the same day.
>
> **This sprint's first job is to DELETE work that is not real.** Of the
> problems the s105 plan wanted to fix, several do not exist. Building them
> would have been pure waste on top of pure noise.

## 1. The rule this sprint exists to enforce

Every item below carries THREE gates. No item may skip gate 1.

**GATE 1 - PROVE IT IS REAL (before writing any fix).** A committed probe
that demonstrates the defect by EXECUTING production code on real data, with
a CONTROL - the same probe run against a case that demonstrably works. If the
control also fails, the probe is broken, not the code. **If gate 1 cannot
produce the defect, the item is DROPPED, not built.** Reading the source is
never sufficient: three of today's errors came from reading a fragment and
inferring behaviour.

**GATE 2 - FIX IT.** Ordinary work, under the existing seams.

**GATE 3 - PROVE IT IS FIXED, IN REALITY.** Re-run gate 1's probe unchanged:
it must flip from RED to GREEN. Then `scripts/fix_proof.py` must show the new
test going RED with the fix reverted. Then the full suite. **A "fixed" claim
without gate 1's probe re-run and pasted is a rule violation** - that is
exactly the "claims it out of nowhere" failure being corrected.

Gate 1's probes are committed under `docs/probes/s106/` so the next session
can re-run them instead of trusting this file.

**STATUS, updated 2026-08-28 (s106).** Item **3g is DONE** - two probes
written, both gates 1 and 3 executed on real data, and TWO of its own stated
claims corrected by that execution (see 3g). The other five items have NO
probe yet: treat their specs below as intent, not evidence. Writing each
item's probe is the first task of that item, before any fix.
Item 3g also shipped the first gate that reads live DATA rather than source
(`preship` -> `manage.py check_alias_declarations`), because the defect was
a disagreement between tracked source and live data that no static check
could see.

## 2. PROVEN NOT REAL - delete these from the backlog

Each was in the s105 plan as a problem. Each was tested by an independent
agent that executed the code. Do not build them; do not re-open them without
new evidence.

**2a. U-06 is not a silent-wrong-rate path.** This was ranked the most
dangerous item in the whole plan. Measured on a sandbox copy of the real DB:

- *"health_rate_row carries a generic entry AND a PA refinement for all 39
  insurers"* - **REFUTED. No PA refinement exists on any live table**, May or
  July, for any insurer. The D-23 act did not ship as PA entries; it shipped
  as a guard, and `backend/core/pa_guard.py:14-19` says so in writing.
- *"An August PA policy would price on the ordinary row, silently"* -
  **REFUTED. It HOLDS.** `rate_resolver` does return the ordinary row, but
  the run site re-checks it: `calc_runs._hold_pa_off_row`
  (`calc_runs.py:391-415`) catches it. Fail-safe since s102.
- *"U-06 is the only path to a silently wrong rate"* - **UNVERIFIABLE as
  stated, and unsupported.** Measured across a simulated month rollover:
  **ZERO of 73 real non-motor policies** change rate silently.

**But the U-06 CLASS is real - via a different mechanism, and I undersold it
once before getting it right. See 3g: it is now a P0 build item, not a
deletion.** The severity direction stands (a HOLD, never a silent wrong
rate). What does NOT stand is my follow-up claim that "the alias act is
re-run and restores them" - for nine entries it does not, because they were
never declared.

**2b. There is no "file-format trap" to fix.** The s105 plan claimed the MIS
loader dispatches on file extension and recommended building content-sniffing
with loud refusal. It already does exactly that, and has since s40 under
recorded sprint item **DR-1c**. The three misnamed `.xls` files parse today.

**2c. Motor is not blocked on a client answer.** The OD/TP basis matrix was
answered 2026-07-06, re-stated verbatim and approved at s24 item 1.3, OQ-14
CLOSED. Asking again is a rule violation. See D-03 as corrected.

**2d. "He breaks working things and calls them fixed" - REFUTED for code.**
An agent re-executed the s104 GRID-1 claims: `REAL_BOOKS` has 4 entries,
`tests_grid_mayjun.py` passes, the May-June versions are ACTIVE at
2026-05-01, nothing July moved, and the headline `189 / 62 / Rs 1,86,904.58`
and D-49's `Rs 5,332.31` both reproduce. This session changed **zero** code
(`git diff --name-only f7d278f..HEAD` is docs and correspondence only) and
the frozen region is byte-identical. **The pattern holds on the DOCUMENTATION
side only** - which is item 3a.

## 3. PROVEN REAL - build these, in this order

### 3a. DOC-TRUTH-1 (P0) - the failure that actually bit us

**Proven real, at scale.** The independent sweep found roughly twenty places
where a correction was applied in one file and not propagated, or where a
headline still asserted a superseded number. The worst was a LIVE backlog
item still telling a future session that motor waits on the client - which
would have re-drafted the exact re-ask `ask_check` exists to stop. Four of
today's own corrections had to be corrected again.

This is not a discipline problem, it is a missing check. Build
`scripts/doc_consistency.py`, run it inside preship:

- a **claims register**: quantitative claims that appear in more than one
  doc (motor record counts, parse counts, gate counts, ask counts) declared
  once with their current value; the checker fails when a doc states a
  different number for a registered claim;
- **supersession linting**: a superseded number may appear ONLY inside an
  explicitly marked correction block, never as a bare assertion;
- **cross-reference integrity**: every `D-nn` / `AUD-xxx` / `U-nn` reference
  resolves, and a decision's dependants are listed when it changes.

GATE 1 probe: run it against the tree as of commit `b473fbe` - it must
reproduce the ~20 known stale sites, named. GATE 3: run it against HEAD -
zero. That is a real red-green, not an assertion.

### 3b. GATE-TRUTH-1 (P0) - preship currently reports proof it does not have

**Proven real, and it is the reason a green gate stopped meaning anything.**
On a docs-only session `fix_proof` runs **zero checks** and preship prints
`fix_proof: 0 check(s), 0 failed` then `PRESHIP PASS`. I pasted that as
evidence three times today. It proves nothing about any earlier fix.

Fix: make the summary state its own scope - `fix_proof: NO behavioural change
in this diff - this run RE-PROVES NOTHING` - and have preship's final line
distinguish "gates passed" from "fixes re-proven". Also fix the smaller
inherited error: preship's gates are not "all backend" (the ascii gate and
`audit.py`'s orphan-stylesheet check do read `frontend/src`).

GATE 1 probe: a docs-only tree that prints PASS today. GATE 3: same tree,
output now names the vacuity.

### 3c. CI-1 + FEGATE-1 (P1)

**Proven real by execution.** No `.github` anywhere; `scripts/render_build.sh`
runs `pip install`, `npm ci && npm run build`, `collectstatic` and no tests;
16 frontend test files exist and no gate on any machine runs vitest, tsc or
eslint; the only gate is the pre-commit hook on one laptop.

Build CI running `preship.py` plus `npm run typecheck|lint|test`. GATE 1:
show a deliberately broken frontend test passing the pre-commit hook today.
GATE 3: show CI catching it.

Still UNVERIFIED and to be settled first: whether Render **auto-deploys on
push** (`autoDeploy` appears nowhere in `render.yaml`; the dashboard could
not be read from here). That decides whether an untested push reaches the
client-facing instance automatically. Settle it before sizing this.

### 3d. AUD-B7-002 (P1) - the one real open money defect

**Proven real twice, independently.** Nothing compares a stored
`record.tds_pct` against the partner's live basis; `invoices._tds_rate` reads
the snapshot only. A `Partner.tds_basis` edit after calculation leaves the
batch paying the OLD rate while the advice prints the NEW basis label. Worth
about one percentage point of gross per affected record.

GATE 1 probe: on a sandbox copy, calculate a record, flip the partner's
basis, generate, and show the advice label disagreeing with the money. GATE
3: the same probe now refuses LOUD at generate.

### 3e. AUDITFIX-1 (P1) - the register cannot record a fix

**Proven real, with a correction to my own claim.** There is no remediation
field, so a fixed finding still reads `CONFIRMED`. My statement that "only 2
records anywhere carry OPEN" was wrong: **four** carry OPEN; two of them
(AUD-G1-006, AUD-B3-002, both MONEY) are superseded and so retired from the
counts. Correct form: *2 CURRENT records are OPEN*.

Also correct the fix-state partition I published: of the 14 MONEY findings,
three of the four I called "fixed" hold up by execution; **AUD-P3-003 shipped
only half its `fix_sketch`** (the document note landed; the refuse-to-stage
half did not). Add `remediation` (`OPEN` / `FIXED <commit>` / `PARTIAL` /
`CLIENT` / `ACCEPTED`) and a `--report --open` view.

### 3g. ALIAS-DECLARE-1 (P0) - every SME answer Pooja gave us is one book load from vanishing

**Proven real, first-hand, with named live instances and a rupee figure.**
This is the true form of U-06, found by an independent agent while REFUTING
my stated version of it, then re-verified by me directly.

Membership entries arrive two ways: created by the book load, or added by a
one-off audited act applying a client answer. The documented per-month
re-run (`manage.py map_grid_names`) replays only what is DECLARED in
`backend/core/grid_name_maps.py` `PAIRS` - 25 pairs. Measured against the
live audit trail (`MEMBERSHIP_ALIAS_ADDED`, `after_values.source_key`):

| Table | one-off alias acts | NOT in PAIRS |
|---|---|---|
| `health_rate_row` | 22 | 0 |
| `travel_insurer_allowlist` | 1 | 0 |
| `sme_insurer_category` | 4 | **2** |
| `sme_sub_line_map` | 7 | **7** |

**Nine entries per month are applied but undeclared - and they are precisely
the client's own SME answers:** `Care Health Insurance Ltd` and `IndusInd
General Insurance` -> `CAT_A` (**D-18**, note "Pooja 2026-08-14"), and all
seven `sme_sub_line_map` rows encoding **D-15** (Fire Preferred/Referred),
**D-16** (Tata AIG GMC) and **D-37** (group PA -> `GMC_GPA_GTLI`).

**Exposure, measured:** 10 of 13 SME records price today, carrying
**Rs 45,162.46** of net payable - about a quarter of the cycle's
Rs 1,86,904.58 - and every one resolves through `sub_line` + `category`.

**DONE 2026-08-28 (s106). All three gates passed. Two of this section's own
claims were WRONG and are corrected below - both found by executing the
premise instead of re-reading it, which is the whole point of gate 1.**

**CORRECTION 1 - "on the next month's book load all nine vanish".** Only
TWO vanish on a book load alone. `sme_insurer_category` comes FROM the book,
so a new month recreates it without the aliases; `sme_sub_line_map` is
PLATFORM-AUTHORED (`create_mapping_table`), so a book load does not recreate
it at all and the resolver keeps serving the previous month's table. All
nine vanish only when the book load is followed by the per-month table
create the operator actually performs (s102 did it for July, s104 for May).
That is the realistic case, so the Rs 45,162.46 figure stands - but the
mechanism named here did not, and a fix aimed at the stated mechanism would
have been aimed at the wrong half.

**CORRECTION 2 - "and those records HOLD".** The already-calculated July
records are NOT affected, in either scenario. A policy resolves at its own
as_of and therefore keeps its own month's tables (D-43). What holds is NEXT
month's equivalent business. Measured on the same July book as the proxy:
scenario A costs Rs 935.07 across 4 policies (all IndusInd), scenario B
costs the full Rs 45,162.46 across 10.

The severity direction is unchanged and was right: a HOLD, never a silent
wrong rate. A recorded, paid-for client answer silently leaves the platform,
and the likeliest recovery path is someone re-asking Pooja something she
already answered - the exact failure `ask_check` exists to prevent.

**GATE 1 - TWO PROBES, both committed under `docs/probes/s106/`.**

`alias_declare_probe.py` (read-only) diffs the live `MEMBERSHIP_ALIAS_ADDED`
audit trail against `PAIRS`:

    .venv\Scripts\python docs\probes\s106\alias_declare_probe.py

It exited **1 (RED)** naming 18 undeclared entries across the two loaded
months (9 per month). CONTROL: `health_rate_row` (22 aliases) and
`travel_insurer_allowlist` (1) must report 0 undeclared, else it prints
`*** PROBE BROKEN ***` and exits 2. It also refuses a clean result if the
audit trail is empty or its payload shape changed.

`book_load_loss_probe.py` tests the PREMISE, which the first probe cannot:
it loads the same books at 2026-08-01 on a **sandbox copy**, activates them,
runs `map_grid_names --apply`, and re-resolves every SME and HEALTH policy
through the production resolver, under both scenarios above. It writes, so
it refuses to run against `backend/db.sqlite3` and re-asserts the live
connection's path after Django starts:

    copy backend\db.sqlite3 %TEMP%\sandbox.sqlite3
    .venv\Scripts\python docs\probes\s106\book_load_loss_probe.py --db %TEMP%\sandbox.sqlite3

**A FUNNEL IN BOTH PROBES, found and fixed BEFORE the fix was declared.**
Both keyed "is it declared?" on `(table, source_key)` alone. Three of the
nine entries share one source_key (Tata AIG maps to three sub-lines by
`type_of_policy`), so declaring one of the three would have flipped both
probes GREEN with two client answers still undeclared - a gate passing on
exactly the fix it exists to check. Declaration is now keyed on the full
signature: table, source_key, the value SET, and match_attrs.

**GATE 2 - FIX.** The nine are declared in `grid_name_maps.PAIRS`
(`_SME_S106_CATEGORY`, `_SME_S106_SUB_LINE`), each carrying the client
answer it encodes. The two stale TODO blocks in that module were corrected
in the same change: one still said IndusInd and Care Health were "STILL
OPEN, and NOT ours to guess", two weeks after D-18 answered it - which is
how a settled question gets re-asked. The other named the wrong
`source_field` for `sme_sub_line_map` ('segment'; the live table keys on
'insurer'), a piece of prose that had already misled one version of this
sprint's own probe.
The gate is `grid_membership.undeclared_live_aliases` plus
`manage.py check_alias_declarations`, wired into **preship** (a real gate,
every turn) and into `map_grid_names --apply` (the operator's own monthly
path, which now refuses to report a clean apply while a live answer is
undeclared). It reads the audit trail and the tables TOGETHER: a book-created
row needs no declaration because the next book brings it back; only what a
human applied has no other way home.

**GATE 3 - PROVEN, by re-running gate 1's probes unchanged.**
`alias_declare_probe.py` exits **0 (GREEN)**, control still passing.
`book_load_loss_probe.py` exits **0 (GREEN)**: 34 of 34 applied aliases
survive BOTH scenarios and Rs 0 stops pricing, against 2-of-9 / Rs 935.07
and 9-of-9 / Rs 45,162.46 before. `scripts/fix_proof.py` red-proves all four
behavioural files independently (6 checks, 0 failed). Full preship: 8 checks,
0 failed, 1799 tests. The preship gate itself was red-proven by reverting
`grid_name_maps.py` to HEAD and watching it FAIL naming the entries, then
restoring the file and confirming the md5.

**STILL OWED - HOSTED.** Everything above is the local database. Hosted
carries the same nine applied aliases and the same code once this ships, so
it should read clean, but that has NOT been measured. One read-only run of
`manage.py check_alias_declarations` against the hosted database settles it;
it touches the live database, so it needs Tanish's go (seam (c)).

### 3f. MOTOR-HOLDTEXT-1 (P2) - a stale message that reads as a client blocker

**Proven real.** All 116 motor records carry hold text citing the superseded
`OQ-8` and reading as though finance owes us the OD/TP answer. It is the
single most likely way this error gets re-learned. Reword when motor is
released (it is a money-path string; treat as part of the motor sprint).

## 4. RECON-1 and MOTOR - re-scoped, not re-planned

Both stay in the queue behind this sprint, but their sizes changed:

**RECON-1 is bigger than the s105 plan said.** "13 of 17 parse" is true and
says nothing about usability: via the generic header aliases, **0 of 17 files
yield an `incoming_commission` value**, and **7 of the 13 that parse yield no
canonical column at all**. Only 6 `MisColumnMapping`s are seeded, covering 7
of the 17 files. The per-insurer column mapping is not a detail after the
container layer - it IS the work, for every file. Two files (care, IFFCO
TOKIO) also land on a Summary sheet or blank header row under default
settings.

**MOTOR is bigger too.** Beyond the five gates in D-03, loading
`MotorBasisRule` is necessary but not sufficient: **both matrix axes are
unmappable from a real policy.** `vehicle_type` reads `PVT - 4W` / `PVT - 2W`
/ `CV - GCV` and **0 of 116 are `MotorVehicleType` members**; policy type
arrives in eight raw spellings. Two vocabulary maps are missing on top of the
`vehicle_row` derivation and the motor aliases.

## 5. THE BIGGEST UNVERIFIED THING - hosted

**Every agent flagged the same gap: nothing above was measured on the hosted
instance.** All of it is the local `backend/db.sqlite3`. Hosted is the client
venue (D-01) and carries the real book. s104 claims hosted reads the same
`189 / 62 / Rs 1,86,904.58 / 22 partners`, and that claim has not been
re-verified this session.

So the first act of the next chat is a read-only hosted parity check -
record counts, priced count, net total, partner count, grid versions, and
`motor_insurer_category` membership - against these local numbers. Until that
runs, treat every figure in this plan as LOCAL-ONLY. Do not repeat them as
platform-wide facts.

## 6. Order

1. Hosted parity read. **NOT DONE** - and the "(read-only, no sign-off
   needed)" this line used to carry was wrong: CLAUDE.md seam (c) covers
   "any operation on ... the live database", reads included. It needs
   Tanish's go like any other seam-(c) act. Folded into it now: one
   read-only `manage.py check_alias_declarations` against hosted, which
   settles whether hosted carries undeclared aliases too.
2. **3g ALIAS-DECLARE-1 - DONE 2026-08-28 (s106).** Nine declarations plus
   a live-data gate, three gates passed, two of its own claims corrected by
   execution.
3. **3a DOC-TRUTH-1** and **3b GATE-TRUTH-1** - until these exist, no other
   "fixed" claim in this repo can be trusted, including this sprint's own.
   3b just earned a second piece of evidence: the plan's own probe command
   carried a literal BEL byte (`s106lias_...` ate the ``), so the
   command could not run, and the ascii gate never saw it because it only
   checks bytes above 0x7F. A control byte in an authored file is exactly
   the class that gate should own.
4. 3c CI-1 / FEGATE-1 (settle the auto-deploy question first)
5. 3d AUD-B7-002, 3e AUDITFIX-1
6. Then RECON-1 (section 4), then MOTOR as its own briefed sprint

Items 3a and 3b come before the money defect deliberately. The money path is
in good shape and has been all along; what failed today was the machinery for
knowing whether a claim is true.
