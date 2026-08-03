# Sprint plan - BLESS: grid load + engine bless + freeze (seam (a) + (c))

> STATUS: **DONE session 62 (2026-08-03)** - executed under Tanish's
> seam-(a)+(c) session sign-off (seam (b) not granted; nothing sent).
> HISTORICAL from here: a record, not instructions. Outcome vs the plan:
> steps 1/3/4/5/6/7/9/10 all landed (2 was s55-historical, 8 skipped per
> D-2); ONE deviation, evidence-forced: step 3's "(integer percent)"
> gloss was WRONG - the books format 98 cells at 1-2 decimals (Life
> renewal displays 0.75/1.50) and the printed PDF cards carry exactly
> those values, so DISPLAYED = each cell's OWN format rendering
> (HALF_UP at its decimals), per the finance rule "% which appears"
> (recorded in BLESS-signoff-ANSWER-LOG.md + restated for signature in
> the package). Proof: 686 non-motor cells x 2744 engine-vs-oracle paise
> comparisons, 0 failures + 14 wired-path spot proofs. Engine region
> FROZEN (freeze_region GREEN, lines 75-364). Grids ACTIVE on the LOCAL
> dev DB only (motor DRAFT); the hosted act + the run site are separate
> sprints. Full evidence: WORKLOG s62.
> (Original brief below, as executed.)
>
> This supersedes nothing. The session-20 candidate engine + the s25 loader /
> proof oracle are the groundwork this sprint activates. The finance-facing
> companion is `correspondence/BLESS-finance-signoff-package-TEMPLATE.md` (the
> signable page); the rounding decision itself is already chased in
> `correspondence/2026-07-23-rounding-concurrence-pooja-DRAFT.md` (Tanish's) and
> the 2026-07-23 broad blocker mail (SENT).

## 0. Drift stamp + first step (a plan is a CLAIM until re-verified)

- Authored at HEAD **447bcb9** (session 52 tip); RE-STAMPED 2026-08-03 (s61
  planning) at HEAD **3220c78** after a full staleness audit. The 447bcb9..
  3220c78 drift on the six core files is EXPLAINED and folded in: commit
  1a0fa3b (s55, D-1 round-at-END applied to engine + oracle + goldens) and
  79dee00 (s54 E2, models.py gained the Document store section; the D2
  section untouched).
- FIRST executor step, before anything else:
  `git diff --stat 3220c78..HEAD -- backend/core/`
  Commits after 3220c78 should be DOCS-ONLY (s61 planning); ANY hit under
  `backend/core/` is a STOP - re-read before proceeding.
- Re-open and re-confirm the live behavior this plan asserts:
  - `engine.py` `compute_amounts` / `compute_from_gross` (the CANDIDATE chain,
    module docstring "Rounding policy" now at ~lines 36-49): grid rate
    GST-INCLUSIVE -> ex-GST base `net x rate/100 / (1 + gst%/100)`, tier
    DROPPED. Rounding is option (a) ROUND-AT-END since s55: full precision
    carried through the chain, each STORED figure quantized ROUND_HALF_UP 2dp
    INDEPENDENTLY from its own full-precision value (D-1, applied under
    sign-off; the exact re-sum property deliberately traded away).
  - `grid_proof.py`: the independent cell-by-cell oracle; the `RATE_REPR_EXACT /
    RATE_REPR_DISPLAYED` switch (OQ-15(d)); it mirrors option (a) since s55.
    NOTE its header still says OQ-15(d) "still open in writing" (~line 23) -
    stale, fix in step 3.
  - `grid_loader.py` `persist_draft`: creates a **DRAFT** RateGridVersion only,
    refuses BLOCKING lints + lossy (>4dp) rates, audits every write. It has NO
    rate-representation switch - see step 3 (real build work).
  - `engine.calculate_for_policy` resolves rates ONLY via the LEGACY flat
    `models.RateGrid` table (`resolve_rate_rows`, engine.py ~109-126);
    `rate_resolver.resolve_rate` (the D2 path the loader feeds) has ZERO
    production callers. See step 6 - the wiring this plan previously omitted.
  - `scripts/freeze_region.py`: `REGIONS` is currently EMPTY (nothing pinned).
- Re-open the evidence (protected read-only): the grid Excels + PDFs under
  `client_data/` - the LOAD SOURCE is now the two JULY books (2026-08-03,
  md5s in the section-2 OQ-10 row), NOT the May-June books which remain on
  disk beside them; `docs/GRID_DRYRUN_LINT_2026-07-14.md` (the May-June
  dry-run; a FRESH July report is step 4's first artifact), and the answer
  logs named in section 2. The grid NUMBERS are authoritative there.

## 1. THE GATE - what this sprint may and may NOT do (NON-NEGOTIABLE)

This IS seam (a) BLESSED CALCULATION LOGIC (it moves real money) AND seam (c)
(it loads real rates + resolves real partners). Re-confirm BOTH seam go-aheads
in writing at session start (every-session rule), then hold this line.

MAY do this sprint (the section-2 gates are all CLOSED IN WRITING as of
2026-08-03; the session sign-off is what remains):
- Build the DISPLAYED rate-representation path (loader display-quantize +
  oracle pin) RED->GREEN (step 3). [The rounding basis itself landed s55.]
- Load the real JULY referral grids as DRAFT, then ACTIVATE them (an explicit,
  audited DRAFT->ACTIVE act), under seam-(c) sign-off (steps 4-5).
- Wire the D2 resolver into `engine.calculate_for_policy` (the seam-(a)
  engine edit, ONE commit, step 6).
- Prove the engine - including the wired production path - cell-by-cell to
  the paise vs the oracle for the real cells (step 7).
- BLESS: pin the engine compute region via `freeze_region.py` (step 9).
- Fill + hand Tanish the finance sign-off package (step 10).
- Motor stays HELD (D-2) - explicitly NOT activated this sprint.

MUST NOT do this sprint:
- NOT start until EVERY section-2 gate is answered IN WRITING (a verbal "yes"
  is not a bless input - the whole point of the gate). If a gate is still open,
  STOP and say so; do the closable subset only if the user explicitly rescopes.
- NO freeze pin on a formula whose rounding basis is still contested.
- NO grid ACTIVATE without the seam-(c) go-ahead + the source-sheet second
  confirmation (OQ-10) that the loaded numbers are the in-force ones.
- NOTHING sent externally (seam (b)); the sign-off package is DRAFTED, Tanish
  human-sends it.
- NO E6 clawback / E7 aggregate (separate seam-(a) epics; see the roadmap).

## 2. Preconditions - the gates that must close IN WRITING first

Cross-referenced to `docs/SPRINT_ROADMAP_POST_DOMAIN_REVIEW.md` section 0 and
the answer logs. Nothing below is the executor's to decide - it is finance's.

| # | Gate | State (2026-07-24) | Blocks |
|---|------|--------------------|--------|
| D-1 | ROUNDING basis: option (a) round-at-END vs (b) round-EACH-figure | **RESOLVED 2026-07-24 -> option (a) round-at-END, ROUND_HALF_UP to 2dp (paise) on the finalized/stored/displayed figure ONLY; intermediates full-precision.** Pooja mail (Deepak concurs), citing "Concord Logic Validation and Spec - Domain Review" Section 15(B); logged `correspondence/2026-07-24-rounding-decision-RECEIVED.md`. This SUPERSEDES Pooja's 2026-07-13 option-(b) approval. **APPLIED session 55 (2026-07-24) under the seam-(a) go-ahead: engine.compute_amounts/compute_from_gross + grid_proof mirror moved to round-at-END RED->GREEN in one commit; golden Case 5 re-derived (2160.50->2160.49); NOT frozen.** | DONE (engine math); the freeze (step 8) still waits on OQ-15d + OQ-10. |
| D-2 | MOTOR rates (OQ-15b): the four diverging Cat-A rates / 85-only rows | **CLOSED 2026-07-29 in the HOLD direction.** Deepak: *"Let's keep Motor on hold for now until we discuss the final grid. Please proceed with the other products so we can stay on track for the 15th."* Pooja: grids differ, they change over time. **NO code change follows** - motor is ALREADY platform-HOLD (OQ-14), so the four diverging cells stay unresolved and motor is simply not activated. Logged `correspondence/2026-07-29-bless-answers-RECEIVED.md`. | Nothing now. Motor ACTIVATION is deferred until finance settles the motor book. |
| OQ-15(d) | RATE REPRESENTATION: EXACT full-precision fraction (e.g. 29.1429%) vs DISPLAYED integer percent (29%) | **CLOSED -> DISPLAYED percent, used as-is.** Answered THREE times consistently: 2026-07-15 domain review ("currently whole-number percents (e.g. 29%), used directly"), Pooja 2026-07-28 ("% which appears. e.g 29% not 29.4%"), Deepak 2026-07-29 ("the round-off option guided by Pooja"). This row previously read OPEN while the WORKLOG bracket + roadmap already read answered - that inconsistency is now resolved. Consequence: set `RATE_REPR_DISPLAYED`; **no RateGridCell.rate widening** (the 233 `rate_exceeds_4dp` dry-run WARNs - 151 in the 85% book + 82 in the 70% book - are derived fractions, not the blessed value); the 85-book PA cells (14.571/12.143) load as their displayed 15/12. CAVEAT recorded: Pooja's reply also carried the opposite option-line pasted UNTICKED - read as quoted residue, read-back confirmation sent 2026-07-29, silence = confirmed. | Nothing now. |
| OQ-10 | Source-sheet SECOND confirmation the loaded grid = the in-force one | **CLOSED 2026-08-03 - finance RE-ATTACHED the in-force files.** Pooja's answer mail (to the Monday mail) attaches the two JULY books - "the applicable grids for July, as the upcoming testing data will also be for the July cycle" - saved to `client_data/` ("...July...70% concod Tanish.xlsx" md5 0e6de6ee9b02de67cb9aa7b12234ab38; "...July...85% _concod Tanish.xlsx" md5 f21131e5ac7ca8c2a23f586212da87fc). First-hand value-diff vs the May-June books: the 70% July book is VALUE-IDENTICAL (0 differing cells, all 6 sheets); the 85% book differs ONLY in 6 deleted margin scratch-notes + 1 label cell (BM2 '=>' -> '5lakh') + 5 REMOVED motor cells (motor is D-2-held anyway). So the non-motor load uses the SAME values the s25 parse specs / dry-run / proof anchors were built against. The mail prose "75% (Regular Partner) Grid" is a MISLABEL of the 70% file (read-back queued, non-blocking). Logged `correspondence/2026-08-03-monday-mail-answers-RECEIVED.md`. **The earlier PARTIAL record (no version stamp; "latest June"; two live readings) is HISTORICAL - superseded by the re-attach.** | Nothing on finance's side. The load itself still needs the seam-(a)+(c) session sign-off. |
| seam-c | Real PARTNER data (the Partner Data sheet + OQ-11 for real partners: type / GST-reg / TDS basis) | **DELIVERED IN DATA 2026-08-03.** The re-attached Sub-Brokers Excel (`client_data/Sub_Brokers_List_23-07-2026_1784794714 (1) (1).xlsx`) adds three columns - `GST Registered` (57 registered / 15 Non-GST), `Status for TDS` (63 Organisation / 9 Individual), `Partner Type` (56 Regular / 16 SAAS) - populated 72/72, GSTIN column consistent with the flag (blank <=> Non-GST). Same fields are promised VIA the API ("you will receive this info through API only") - a FRESH /api/vendors/list sample proving the keys is still a named precondition (the 23-07 sample lacks them), as is the OQ-11 existing-SAAS-at-0% confirm. See `correspondence/2026-08-03-monday-mail-answers-RECEIVED.md`. | Rating REAL partners still waits on: the seam-(c) session sign-off for the load, the OQ-11 residual, the API re-sample. NOT the engine/grid bless itself. |

Scheduling rule: the ENGINE + GRID bless needs D-1 + OQ-15(d) + OQ-10. MOTOR
needs D-2. REAL-PARTNER rating needs the seam-c partner data. These can bless in
that order across separate sprints - do not block the engine on the partner
sheet.

**STATE 2026-07-29:** D-1 done and applied (s55); OQ-15(d) closed; D-2 closed as
a deferral (motor not activated). **The engine + grid bless is one answer away -
OQ-10's "which exact file", chased the same day.** Working target mentioned by
Deepak: "the 15th" (read as 15 Aug 2026; what falls due that day is not stated
and has been asked).

**STATE 2026-08-03 (s61): EVERY FINANCE GATE IS CLOSED for the non-motor
engine + grid bless.** OQ-10 closed by the re-attached July books (see the
gate row - value-identical to the on-disk books for the whole non-motor
scope). What remains is OURS + Tanish's: the seam-(a)+(c) session sign-off,
then steps 1/3-8. The source files for step 4 are the JULY books saved
2026-08-03 (md5s in the gate row) - point `grid_parse_specs.py` at them and
re-run the dry-run lint as the first executor act (structure verified
identical, but the lint re-run on the exact load files is still mandatory).
"The 15th" remains unexplained; the July cycle is the confirmed testing
target.

## 3. The ordered build (red-green; each engine edit is ONE commit)

Do these in order. Steps 1-3 are the money-logic bless; 4-5 the load; 6 the
engine wiring (NEW - the s61 audit found the plan as written would load grids
production compute never reads); 7 the proof; 8 motor (SKIPPED under D-2);
9 the freeze; 10 the package.

1. **Capture the written decisions.** Paste the D-1 / OQ-15(d) / D-2 / OQ-10
   answers into a fresh `correspondence/BLESS-signoff-ANSWER-LOG.md` with the
   source (who/when). All four written sources exist:
   `2026-07-24-rounding-decision-RECEIVED.md` (D-1),
   `2026-07-29-bless-answers-RECEIVED.md` (OQ-15(d) + D-2),
   `2026-08-03-monday-mail-answers-RECEIVED.md` (OQ-10 + the July books'
   md5s + the value-diff proof). This IS the seam-(a) authority for the
   commits. Restate in it: the 70% FILE is authoritative over the mail's
   "75% (Regular Partner)" prose mislabel (read-back queued, non-blocking).

2. **Rounding basis -> engine + oracle. DONE (applied session 55, 2026-07-24)** -
   the engine + oracle now implement option (a) round-at-END; the rest of this
   step is a HISTORICAL record of how it landed. CONFIRMED path: option (a)
   round-at-END (D-1 RESOLVED 2026-07-24 - round-at-END, ROUND_HALF_UP to 2dp on
   the finalized/stored/displayed figure only, intermediates full-precision).
   This WAS the real code change (the engine + oracle did option (b) round-each
   before s55). It landed RED->GREEN in ONE commit under the seam-(a) go-ahead;
   NOT frozen (step 8 still waits on OQ-15d + OQ-10). See WORKLOG s55.
     - RED first: re-derive the golden fixtures in `golden_commission_cases.py`
       to option (a) (carry full precision through gross -> GST/TDS -> final/net,
       quantize [ROUND_HALF_UP, 2dp] ONLY the stored/displayed figures; match the
       client sheet's SUBTOTAL-over-unrounded basis). The suite goes RED.
     - GREEN: edit `engine.py` `compute_amounts` (do NOT `_q` the gross first)
       + `compute_from_gross` (derive from full-precision parts, quantize the
       stored figures ROUND_HALF_UP) so the chain re-sums on the new basis;
       mirror the change in `grid_proof.py` (its option-(b) note + math). GREEN.
     - The fixture re-derivation and the engine edit land in the SAME commit
       (the harness must not protect the old basis - WORKLOG rule 5).
     - Update the engine module docstring "Rounding policy" + `grid_proof.py`
       header to option (a), citing `2026-07-24-rounding-decision-RECEIVED.md`.
     - Confirm the rounding MODE is ROUND_HALF_UP (the mail pins it), not
       banker's/half-even - check the `_q`/quantize call's rounding arg.

3. **Set the rate representation (OQ-15(d)) - REAL BUILD WORK, not
   configuration.** The blessed representation is DISPLAYED (integer percent,
   used as-is). Current state (verified s61): the ORACLE has the
   `RATE_REPR_*` switch but DEFAULTS to `RATE_REPR_EXACT`; the LOADER has NO
   representation switch at all, and under DISPLAYED the 233 exact-fraction
   cells (the `rate_exceeds_4dp` dry-run WARNs: 151 in the 85% book + 82
   in the 70% book - derived fractions in BOTH books)
   would HARD-FAIL `persist_draft`'s lossless->4dp refusal. Build RED->GREEN:
   a display-quantize step in the parse/persist path (each cell's DISPLAYED
   percent becomes the stored rate; the quantize is the BLESSED act, cited to
   OQ-15(d), audited - never a silent truncation), oracle calls pinned to
   `RATE_REPR_DISPLAYED`, and fix the stale `grid_proof.py` header (~line 23
   still says OQ-15(d) "still open in writing"). The old "If EXACT and >4dp:
   STOP" branch is MOOT (DISPLAYED is blessed).

4. **Re-point the parse specs at the JULY books, re-run the dry-run, then
   load DRAFT.** `grid_parse_specs.py` identifies books ONLY by `path_rel`
   filename + structural anchors - NO content pin - and both `path_rel`
   strings still name the MAY-JUNE files, which REMAIN on disk beside the
   July ones; a forgotten re-point would silently lint the OLD files. So:
   (a) edit `BOOK_85`/`BOOK_70` `path_rel` + labels to the July filenames
   EXACTLY as on disk - `client_data/Referral Grids July for Health, Motor,
   Life, SME , Travel  85% _concod Tanish.xlsx` (DOUBLE space before `85%`,
   no `2026_07` token) and `client_data/Referral Grids July for Health,
   Motor, Life, SME , Travel 2026_07 _ 70% concod Tanish.xlsx`; (b) ADD an
   md5 pin per book asserted at parse time (July md5s on record:
   85%=f21131e5ac7ca8c2a23f586212da87fc,
   70%=0e6de6ee9b02de67cb9aa7b12234ab38) - filename-only identification is a
   silent-wrong-book risk this sprint must not carry; (c) re-run
   `manage.py grid_dryrun_lint` (it takes no path argument - it reads the
   specs) -> a fresh `docs/GRID_DRYRUN_LINT_<date>.md`, expecting the 5
   removed 85-book motor D-column values to parse as ABSENT cells and zero
   new anchor findings (the margin-note deletions touch no anchor) - verify,
   don't assume; (d) run `grid_loader.persist_draft` per primary block with
   the inputs the plan previously never named: 70% book -> slab `TYPE_1`
   (Regular), 85% book -> slab `TYPE_2` (SAAS) (the s24-pinned mapping,
   restated in the 2026-08-03 intake), `effective_month=date(2026, 7, 1)`
   (the July cycle finance named). Refuse on ANY blocking lint. DRAFT only;
   nothing resolves yet.

5. **ACTIVATE the drafts (DRAFT -> ACTIVE).** This is an explicit, AUDITED act
   and there is NO activate function today (re-verified s61) - build a small
   audited `activate_version(version, actor)` (DRAFT->ACTIVE, archive the
   superseded ACTIVE inside ONE transaction - the partial-unique
   `uniq_active_rategridversion_key` allows exactly one ACTIVE per
   (product, slab, effective_month)), RED->GREEN tests. The resolver reads
   ACTIVE only.

6. **NEW - WIRE THE D2 RESOLVER INTO THE ENGINE (seam (a) edit, ONE
   commit).** The s61 audit's biggest find: `engine.calculate_for_policy`
   resolves rates ONLY via the legacy flat `models.RateGrid` table, and
   `rate_resolver.resolve_rate` has ZERO production callers - executing
   steps 4-5 alone loads grids production compute NEVER READS (every real
   policy would HOLD "No active referral-grid rate"). Build RED->GREEN:
   `calculate_for_policy`'s non-motor rate resolution consumes
   `rate_resolver.resolve_rate` (ACTIVE D2 versions; map `RateResolution` +
   every `ResolveHoldCategory` into the CalcResult HOLD taxonomy; carry
   basis + applied-rules provenance onto the stored record). Named design
   constraints: (i) the legacy RateGrid table leaves the ENGINE money path
   in the same commit (no dual-source ambiguity - the M2 grids.py
   upload/preview screen keeps reading it until its own D2 migration,
   explicitly out of scope); (ii) `seed_dev_data` currently seeds LEGACY
   RateGrid cells for every demo screen - the same commit must seed
   equivalent ACTIVE D2 versions (synthetic rates, dev-only) or the demo
   regresses to all-HOLD; state which in the session. Sequenced BEFORE the
   freeze (step 9) because it edits exactly the code the freeze pins.
   (iii) THE TRANSACTION-TYPE GATE (GAP-S1h, P0 - verify-pass find, s61):
   code-change-NIL is NOT motor-specific (finance C6 + s24-2.9: 'code
   change' marks the FIRST year of a renewal, which pays NIL, for ANY
   product; the next year arrives as plain 'renewal'). Today
   `engine.is_renewal` matches only the literal 'renewal'
   (engine.py:159-162) and `normalize.normalize_transaction_type` has ZERO
   production callers - so once this step wires real rates, a 'code change'
   or 'Top Up' policy would compute a POSITIVE figure where finance pays
   NIL (or holds). Wire it in the SAME seam-(a) commit, RED->GREEN:
   `calculate_for_policy` consumes `normalize_transaction_type(plan_type)` -
   CODE_CHANGE -> the FORCE_NIL outcome (an explicit NIL record with
   provenance, per the D2 design + WORKLOG GAP-S1h); RENEWAL drives
   is_renewal; FRESH/PORTABILITY normal; None/unrecognised (incl. 'Top Up')
   -> HOLD, never guessed. This lands BEFORE the freeze - freezing without
   it pins the P0 behind the pin.
   SCOPE NOTE: the production calc-RUN site (the thing that calls
   `record_commission` over real consolidated policies, plus the
   DR-2-required calc-run AuditLog write) does NOT exist - only
   seed_dev_data calls it. That is the NEXT sprint
   (docs/SPRINT_ROADMAP_POST_DOMAIN_REVIEW.md "RUN-SITE"), NOT this one:
   this sprint proves the engine correct and frozen; the run site makes it
   fire. Do not silently absorb it here.

7. **Prove the engine cell-by-cell to the paise.** Run `grid_proof.py` over
   the loaded ACTIVE cells for a representative policy per (product,
   partner-type, insurer) cell - and prove the WIRED PRODUCTION PATH (a
   `calculate_for_policy` spot-proof per product against the oracle), not
   just `compute_amounts` in isolation. Every engine figure must equal the
   independent oracle to the paise under the blessed rounding +
   representation. Any mismatch is a STOP (re-open the basis, never coerce).
   CONFIDENTIALITY (s61, previously unflagged): real grid rates are
   finance-confidential client data - proven-cell fixtures must stay
   UNTRACKED or de-identified (the existing `REAL_BACKHALF_ANCHORS`
   de-identify precedent). Do NOT commit real rates + expected payouts into
   the tracked `golden_commission_cases.py` without naming exactly that in
   the seam-(c) sign-off.

8. **Motor - SKIPPED under D-2.** Deepak 2026-07-29: motor stays ON HOLD
   until finance settles the motor book (the July 85% book even removed 5
   motor cells). Motor is already platform-HELD; no code change. When
   finance re-opens it: seed the 1.3 basis matrix live, wire the basis gate
   + FORCE_NIL/code-change path, prove motor cells the same way - as its
   own seam-(a) sprint.

9. **BLESS = FREEZE.** Compute the md5 of the engine compute region and pin
   it in `scripts/freeze_region.py` `REGIONS` (anchor-to-anchor; match the
   file's newline). Region decision (s61, CORRECTED by the verify pass):
   pin from the PAISE/HUNDRED constants block (engine.py ~62) THROUGH
   `calculate_for_policy`'s body END - the region MUST include `_q` (the
   ROUND_HALF_UP quantizer that IS the D-1 rounding mode, ~line 154),
   `is_renewal` + the step-6 transaction-type gate, the step-6 wiring and
   ALL HOLD gating. An earlier draft started at `def compute_from_gross`,
   which left `_q` unpinned - a one-word ROUND_HALF_EVEN edit would then
   have changed every stored figure without tripping the freeze. (The
   end-anchor line is included in the hash; any signature change trips the
   freeze - intended.)
   `python scripts/freeze_region.py` must then report the region GREEN. From
   here any engine-math edit trips the freeze and needs a new seam-(a)
   sign-off (WORKLOG rule 5).

10. **Fill the sign-off package + hand to Tanish.** Complete
   `correspondence/BLESS-finance-signoff-package-TEMPLATE.md` with the
   before/after paise proof against the Master Payout sheet + the frozen
   formula/rate statement + one line restating SAAS = Type 2 = the 85% book
   (the s24/s34-pinned mapping this load makes rate-effective). Tanish
   human-sends it for finance's signature. NOTHING is auto-sent (seam b).

LOCAL-DB-FIRST (previously unflagged): this sprint's real-grid load/activate
targets the LOCAL dev DB. No seed/migration/code built this sprint may carry
real rates to the hosted instance (Render reseeds SYNTHETIC data on every
start - a seed carrying real rates would republish them on every boot).
NAMED TENSION, decided by Tanish not this sprint: Pooja tests on the HOSTED
demo, so for her July-cycle test to show real figures the real grids (+ the
partner load's real partners) must eventually reach the hosted DB as an
EXPLICIT, per-instance seam-(c) act (the audited load/activate acts run
against the hosted API/DB; the free Postgres PERSISTS across redeploys and
is lost only on its ~30-day expiry/recreate - same shape as
SPRINT_PARTNER_LOAD_PLAN S-5.3). Surface it in the sign-off; never let a
seed do it silently.
KEY-COLLISION HAZARD (verify-pass BLOCKER, s61): the step-6(ii) synthetic
D2 seed and the demo scenario BOTH live on the July-2026 keys
(seed_dev_data JUL = 2026-07; grids effective 2026-07) - the SAME
(product, slab, effective_month) keys the real July grids occupy. If real
partners are loaded on the hosted instance while its ACTIVE July versions
are still SYNTHETIC, a future real run there would resolve real policies
against synthetic cells and present plausible WRONG figures as real - the
exact NO SILENT WRONG PAYOUT failure. The hosted real-grids act MUST
archive/supersede the synthetic versions on those keys FIRST, and the
evidence for that act must show WHICH version is ACTIVE per key. Until that
act happens, the hosted instance must not run real calculations at all.

## 4. Evidence checklist (paste outputs AFTER the last edit - no claim unproven)

```
[ ] git diff --stat 3220c78..HEAD -- backend/core/ empty at session start (docs-only since)
[ ] the BLESS-signoff-ANSWER-LOG.md with the written D-1/OQ-15(d)/D-2/OQ-10 sources
[ ] [s55 DONE, historical] engine/oracle rounding RED->GREEN one commit (commit 1a0fa3b)
[ ] step 3: loader display-quantize + oracle RATE_REPR_DISPLAYED, RED->GREEN
[ ] step 4: specs re-pointed at the JULY files + md5 pins asserted; fresh dry-run
    report artifact, 0 blocking lints; book labels/paths in the report say JULY
[ ] step 4: persist_draft output - DRAFT versions (TYPE_1<-70%, TYPE_2<-85%,
    2026-07-01), audited
[ ] makemigrations --check clean (no model drift from activate/wiring, if added)
[ ] step 5: activate_version DRAFT->ACTIVE audited, one-ACTIVE constraint held
[ ] step 6: resolver wired into calculate_for_policy, RED->GREEN, ONE commit;
    seed_dev_data D2-seed decision recorded; legacy RateGrid out of the money path
[ ] step 6(iii): transaction-type gate wired (CODE_CHANGE -> NIL w/ provenance;
    unrecognised incl. 'Top Up' -> HOLD; is_renewal via the normaliser) - tests
    RED->GREEN; GAP-S1h closed BEFORE the freeze
[ ] step 7: grid_proof cell-by-cell - every real cell engine == oracle to the
    paise (pasted), INCLUDING wired-path spot proofs; proven-cell fixtures
    untracked or de-identified
[ ] step 9: python scripts/freeze_region.py -> the engine region GREEN (pin verified)
[ ] full django suite OK; full preship 5 checks 0 failed
[ ] step 10: the filled sign-off package handed to Tanish (NOT auto-sent)
[ ] NO real rate on the hosted instance (local-DB-only line held)
```

## 5. What this sprint deliberately does NOT touch

- E6 cancellation clawback / recovery (GAP-S5a) - no rule, no model; separate.
- E7 partner-period aggregate (50/50 health-hold + advisory min-business) -
  seam (a), releases money; folds near/after this bless as its own sprint.
- BMS Pay commitment grids (D-5) - a rate family we hold no numbers for.
- Any partner-master WRITE path for the real seam-c partner data (that is the
  load-the-72 sprint, `docs/SPRINT_PARTNER_LOAD_PLAN.md` - its field answers
  ARRIVED 2026-08-03; its own gates are the seam-(c) sign-off, the explicit
  SAAS-slab sign-off line (the OQ-11 residual - see that brief's S-3), and
  the API re-sample).
- The production calc-RUN site (calling record_commission over real
  consolidated policies + the DR-2 calc-run audit) - the NEXT sprint after
  this one ("RUN-SITE" in the roadmap); this sprint proves + freezes, the
  run site fires.
