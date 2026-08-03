# Sprint plan - BLESS: grid load + engine bless + freeze (seam (a) + (c))

> STATUS: PLAN (authored session 52, 2026-07-24). This is the executor brief for
> the finance-gated BLESS sprint - the one that makes the platform compute a
> REAL rupee for the first time. It is NOT scheduled: it is blocked on written
> finance decisions (section 2). This doc crosses NO seam by existing; it is the
> ordered, red-green, one-commit plan for WHEN the gates close. One sprint per
> chat. Read WORKLOG section 0 + the newest session entry + `git log -3` FIRST.
>
> This supersedes nothing. The session-20 candidate engine + the s25 loader /
> proof oracle are the groundwork this sprint activates. The finance-facing
> companion is `correspondence/BLESS-finance-signoff-package-TEMPLATE.md` (the
> signable page); the rounding decision itself is already chased in
> `correspondence/2026-07-23-rounding-concurrence-pooja-DRAFT.md` (Tanish's) and
> the 2026-07-23 broad blocker mail (SENT).

## 0. Drift stamp + first step (a plan is a CLAIM until re-verified)

- Authored at HEAD **447bcb9** (session 52 tip).
- FIRST executor step, before anything else:
  `git diff --stat 447bcb9..HEAD -- backend/core/engine.py backend/core/grid_proof.py backend/core/grid_loader.py backend/core/grid_parse_specs.py backend/core/golden_commission_cases.py backend/core/models.py`
  ANY change to those since 447bcb9 is a STOP - re-read before proceeding.
- Re-open and re-confirm the live behavior this plan asserts:
  - `engine.py` `compute_amounts` / `compute_from_gross` (the CANDIDATE chain,
    module docstring lines ~20-46): grid rate GST-INCLUSIVE -> ex-GST base
    `net x rate/100 / (1 + gst%/100)`, gross rounded to paise FIRST, GST+TDS on
    the rounded gross, tier DROPPED. Rounding is option (b) = round-each-figure.
  - `grid_proof.py`: the independent cell-by-cell oracle; the `RATE_REPR_EXACT /
    RATE_REPR_DISPLAYED` switch (OQ-15(d)); it implements option (b) too.
  - `grid_loader.py` `persist_draft`: creates a **DRAFT** RateGridVersion only,
    refuses BLOCKING lints + lossy (>4dp) rates, audits every write.
  - `scripts/freeze_region.py`: `REGIONS` is currently EMPTY (nothing pinned).
- Re-open the evidence (protected read-only): the two grid Excels + PDFs under
  `client_data/`, `docs/GRID_DRYRUN_LINT_2026-07-14.md` (the clean dry-run),
  the answer logs named in section 2. The grid NUMBERS are authoritative there.

## 1. THE GATE - what this sprint may and may NOT do (NON-NEGOTIABLE)

This IS seam (a) BLESSED CALCULATION LOGIC (it moves real money) AND seam (c)
(it loads real rates + resolves real partners). Re-confirm BOTH seam go-aheads
in writing at session start (every-session rule), then hold this line.

MAY do this sprint (only once the section-2 gates are CLOSED IN WRITING):
- Apply the finance-decided rounding basis to `engine.py` + `grid_proof.py`
  RED->GREEN against re-derived golden fixtures, in ONE commit (section 3).
- Load the real referral grids as DRAFT, then ACTIVATE them (an explicit,
  audited DRAFT->ACTIVE act), under seam-(c) sign-off.
- Prove the engine cell-by-cell to the paise vs the oracle for the real cells.
- Activate motor (remove the OQ-8 HOLD) ONLY if D-2 is closed; wire the basis
  gate + FORCE_NIL/code-change transaction types.
- BLESS: pin the engine compute region via `freeze_region.py`.
- Fill + hand Tanish the finance sign-off package (the before/after paise proof).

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
| OQ-15(d) | RATE REPRESENTATION: EXACT full-precision fraction (e.g. 29.1429%) vs DISPLAYED integer percent (29%) | **CLOSED -> DISPLAYED percent, used as-is.** Answered THREE times consistently: 2026-07-15 domain review ("currently whole-number percents (e.g. 29%), used directly"), Pooja 2026-07-28 ("% which appears. e.g 29% not 29.4%"), Deepak 2026-07-29 ("the round-off option guided by Pooja"). This row previously read OPEN while the WORKLOG bracket + roadmap already read answered - that inconsistency is now resolved. Consequence: set `RATE_REPR_DISPLAYED`; **no RateGridCell.rate widening** (the 233 `rate_exceeds_4dp` dry-run WARNs are derived 85% fractions, not the blessed value); the 85-book PA cells (14.571/12.143) load as their displayed 15/12. CAVEAT recorded: Pooja's reply also carried the opposite option-line pasted UNTICKED - read as quoted residue, read-back confirmation sent 2026-07-29, silence = confirmed. | Nothing now. |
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

## 3. The ordered build (red-green; the engine edit is ONE commit)

Do these in order. Steps 1-3 are the money-logic bless; 4-6 the load + proof;
7 the freeze; 8 the package.

1. **Capture the written decisions.** Paste D-1 / OQ-15(d) / (if in scope) D-2 /
   OQ-10 answers into a fresh `correspondence/BLESS-signoff-ANSWER-LOG.md` with
   the source (who/when). This IS the seam-(a) authority for the commit.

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

3. **Set the rate representation (OQ-15(d)).** Configure the loader + oracle to
   the blessed `RATE_REPR_*`. If EXACT and any in-force rate is >4dp: STOP and
   surface the column-precision sub-decision (widen the D2 rate column vs bless
   a 4dp rate rounding) - do not silently truncate a rate (lossy-load guard).

4. **Load the real grids (DRAFT).** Run `grid_loader.persist_draft` per the
   `grid_parse_specs.py` primary blocks for the OQ-10-confirmed in-force
   month/book. Refuse on ANY blocking lint (the loader already does). This
   writes DRAFT versions + audits every write; nothing resolves yet.

5. **ACTIVATE the drafts (DRAFT -> ACTIVE).** This is an explicit, AUDITED act
   and there is NO activate function today (loader only persists DRAFT) - build
   a small audited `activate_version(version, actor)` (DRAFT->ACTIVE, archive
   the superseded ACTIVE for that product/month, write AuditLog) with RED->GREEN
   tests, or extend `persist_draft`'s caller. The resolver reads ACTIVE only.

6. **Prove the engine cell-by-cell to the paise.** Run `grid_proof.py` over the
   loaded ACTIVE cells for a representative policy per (product, partner-type,
   insurer) cell; every engine figure must equal the independent oracle to the
   paise under the blessed rounding + representation. Any mismatch is a STOP
   (re-open the basis, never coerce). Extend the golden anchors with the real
   proven cells.

7. **Motor (only if D-2 closed).** Seed the finance-1.3 basis matrix as live
   (`seed_motor_basis`), wire the resolver basis gate + the engine FORCE_NIL /
   is_renewal / code-change transaction-type path, remove the motor HOLD in
   `calculate_for_policy`, and prove motor cells the same way. If D-2 is open,
   motor STAYS held - do not guess a basis.

8. **BLESS = FREEZE.** Compute the md5 of the engine compute region and pin it
   in `scripts/freeze_region.py` `REGIONS` (anchor-to-anchor over
   `compute_amounts` + `compute_from_gross`; pick stable anchor lines, match the
   file's newline). `python scripts/freeze_region.py` must then report the
   region GREEN. From here any engine-math edit trips the freeze and needs a new
   seam-(a) sign-off (WORKLOG rule 5).

9. **Fill the sign-off package + hand to Tanish.** Complete
   `correspondence/BLESS-finance-signoff-package-TEMPLATE.md` with the
   before/after paise proof against the Master Payout sheet (what the rounding
   decision changed, row by row) + the frozen formula/rate statement. Tanish
   human-sends it for finance's signature. NOTHING is auto-sent (seam b).

## 4. Evidence checklist (paste outputs AFTER the last edit - no claim unproven)

```
[ ] git diff --stat 447bcb9..HEAD on the six core files reviewed at start
[ ] the BLESS-signoff-ANSWER-LOG.md with the written D-1/OQ-15(d)/(D-2/OQ-10) sources
[ ] engine/oracle: RED (fixtures re-derived) then GREEN, ONE commit  [only if D-1=(a)]
[ ] makemigrations --check clean (no model drift from an activate field, if added)
[ ] the loader dry-run/real-load output: DRAFT versions created, 0 blocking lints
[ ] the activate step: DRAFT->ACTIVE audited; resolver now returns the real cells
[ ] grid_proof cell-by-cell: every real cell engine == oracle to the paise (pasted)
[ ] python scripts/freeze_region.py -> the engine region GREEN (pin verified)
[ ] full django suite OK; full preship 5 checks 0 failed
[ ] the filled sign-off package handed to Tanish (NOT auto-sent)
```

## 5. What this sprint deliberately does NOT touch

- E6 cancellation clawback / recovery (GAP-S5a) - no rule, no model; separate.
- E7 partner-period aggregate (50/50 health-hold + advisory min-business) -
  seam (a), releases money; folds near/after this bless as its own sprint.
- BMS Pay commitment grids (D-5) - a rate family we hold no numbers for.
- Any partner-master WRITE path for the real seam-c partner data (that is the
  load-the-72 sprint, gated on the sub-broker field answers).
