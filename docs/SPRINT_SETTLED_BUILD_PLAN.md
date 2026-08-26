# SPRINT: SETTLED-BUILD (executor brief) - session 101, 2026-08-25

> **Authored 2026-08-25 at Tanish's instruction**, verbatim: *"Build sprint,
> in parallel, on what's already settled - nothing on this list waits for
> her: PAYMENT_TERMS - one config write, done in an hour. Fresh Multi-Year ->
> FRESH at the front door, plus the HDFC Optima Secure row mapping - prices
> the Rs 62,221 policy at 17.5%, exactly her figure. HDFC: every variant row
> agrees on renewal (2.8%) and portability (0), so a rule 'resolve when all
> candidate cells agree' prices both held policies without her defining the
> variants. Seam (a), dossier, your go. SAAS portability = 5% with review -
> the rule the grid can't express. Needs a designed shape. The re-ingest
> chain: 11 partner masters + Star Health + the date correction + a template
> on Partner Name Cleaned -> sandbox dry run -> your go. This is the big one,
> and U-09 (April-June pending rows) is a design question inside it."*
>
> Every act below is a DRY-RUN-DEFAULT script; local applies are mine under
> the go above where the item says so; hosted applies are Tanish's own
> `scripts\hosted_apply.ps1 -Act <script>` run (backup -> dry run -> typed
> APPLY -> backup). Nothing is sent (seam (b) untouched). engine.py has a
> ZERO-line diff (freeze gate).

---

## 0. TWO PREMISES THAT DID NOT SURVIVE MEASUREMENT (read first)

**P-1. "Every HDFC variant row agrees on renewal (2.8%) and portability
(0)" is true of FOUR rows, not five.** The loaded TYPE_1 book (version 16,
90 cells) carries RENEWAL 2.8000 / PORTABILITY 0.0000 on
`ROW_HDFC_OPTIMA_SECURE`, `ROW_HDFC_OTHER_THAN_OS`,
`ROW_HDFC_NONPREF_NONDEDUCT_OS`, `ROW_HDFC_NONPREF_NONDEDUCT_OTHER` - and a
FIFTH row, `ROW_HDFC_NONPREF_DEDUCT`, loaded as a single **15.0000 ANY cell**
(no business_type, no sa_band: grid_parse_specs row 18, finance 2.4 "It
applies to both", recorded PARTIAL on 2026-07-11). Read honestly, that cell
is a candidate reading at 15% for BOTH held policies (measured on the live
DB 2026-08-25). So the agree-or-hold rule, built correctly, HOLDS them - but
the hold now names the ONE missing fact ("is this a deductible plan?")
instead of today's nonsense reason ("candidate cell ROW_MANIPAL_CIGNA").
What DOES price: the multi-year policy (plan `OPTIMA SECURE PLUS`, her own
17.5%), and the Bonvista PORTABILITY policy (plan `Optima Secure` - the book
labels rows 16 and 19 "Optima Secure" and row 19 "Non Deductibles", so an
OS-named plan is a two-row candidate set that agrees at 0 -> it moves to
the same ZERO-REVIEW hold as the other Regular portability rows). The
Jericho RENEWAL (plan blank, 25L) stays held: with no plan name nothing on
record separates it from a deductible plan. **Her own working prices BOTH
blank-plan HDFC renewals at 2.8%** - Jericho `2856 2055 1857 5703 000`
(1,623.81) and Vishal Jain `2800000005674001000` (909.72) - so when the
variant-definition call happens, that is the figure to cite: the hold is
the platform declining to ASSUME what her sheet assumed.

**P-2. The U-09 collision is LOCAL-ONLY.** The pending rows that collide
at de-dup - **10 of them, measured** (the s100 log said 11; a first draft of
this brief carried that; the rehearsal counted 152 vs 142 DUPLICATE with
the June batches kept vs retired) - collide with the JUNE TEST batches
(6/7, `concord testing data june.xlsx`, 210 policies, 0 commission records
ever). Hosted never loaded
June, so on hosted every pending row simply enters the July batch and
HOLDs on "no ACTIVE grid on-or-before <its own date>" - loud, correct,
waiting on follow-up item 8. The sandbox dry run below is run TWICE
(as-is, and with the June test batches retired) so the local decision is a
measured one.

---

## 1. Seams + discipline

- (a) engine.py: NOT touched (freeze gate). rate_resolver / normalize /
  grid_membership / ingestion / calc_runs / payouts ARE money-path files:
  each change carries a `docs/FIX_DOSSIER.md` entry, red-proven by
  `scripts/fix_proof.py` (preship). Tanish's go for the seam-(a) acts is the
  quote above ("Seam (a), dossier, your go").
- (b) nothing dispatched. (c) real-data writes: local applies under the go;
  hosted applies are his hosted_apply runs; the re-ingest waits for his go
  AFTER the sandbox dry run ("sandbox dry run -> your go").
- Every act: dry-run default, DATABASE TARGET banner, before/after snapshot
  of every July record, "did anything else move?" diff, exit non-zero on
  surprise. Hosted ends with export + db_backup (3-day window).

---

## 2. ACT A - PAYMENT_TERMS (D-30) - `scripts/s101_payment_terms.py`

Value `Payable within 30 days of receipt` (our 19-Aug wording; Pooja
2026-08-25 item 12 verbatim "yes payable within the 30 days."), effective
2026-07-01, via `document_config.append_config` (audited,
`document_config_created`). Refuses if the resolved value already equals
it (no second row) or if a DIFFERENT active value exists (a change is a
human decision, not this script's). No code change. Local: applied by me.
Hosted: `.\scripts\hosted_apply.ps1 -Act s101_payment_terms.py`.

## 3. ACT B - Fresh Multi-Year -> FRESH at the front door (seam a)

- `normalize._TRANSACTION_MAP` gains the client's token `fresh multi-year`
  (+ the hyphen/space trivial-noise variants, the `code-change` precedent)
  -> FRESH. D-25 first half ("will come under Fresh", 2026-08-11) +
  2026-08-25 "as per the fresh grid rate". `normalize.is_multi_year(plan_type,
  plan_sub_type)` is the SINGLE predicate for the multi-year FLAG (the
  25-Aug file also carries `Plan Sub Type` = `MULTI- YEAR ` on
  `7700057776`, D-24).
- THE BASE IS CONTESTED (C-04: full premium vs divide-by-tenure). Shipping
  the FRESH half alone would price the NEXT multi-year policy at full
  premium with nothing to look at - question 5 says that is not shippable.
  So a run-site guard (`core/multi_year_guard.py`, the remark_guard shape,
  applied in `calc_runs._run_one` after the zero sweep) HOLDs any
  CALCULATED multi-year record whose policy does not carry an explicit,
  audited per-policy base confirmation `product_attributes['concord:
  multi_year_base'] = 'FULL_PREMIUM'`. The July policy gets that
  confirmation in ACT C's script (her 25-Aug words for THIS policy). When
  C-04 settles, the guard is retired or the tenure lands as data - either
  is a code change with its own dossier, never a config row that relaxes a
  refusal (CONFIG_BOUNDARY rule).
- `ingestion._content_sig` / `_policy_sig` / `_row_sig` compare CLIENT
  attributes only (`concord:`-prefixed keys are platform-authored and never
  part of the client's row), so the confirmed policy stages as DUPLICATE on
  re-ingest instead of an identity conflict.
- Prediction (local, after ACT C): `2800000046893900 000` CALCULATED,
  rate 17.5000, gross 9,227.69, GST 1,660.98, TDS 184.55, **net 10,704.12**
  (her figure). Every other record unchanged by this act alone.

## 4. ACT C - HDFC: candidate-set membership + the Optima Secure refinements (seam a)

- **The general rule** (`rate_resolver._membership_lookup` /
  `_base_cell_lookup`): when a source token maps to MORE THAN ONE group and
  nothing on the policy decides between them, the policy is priced ONLY if
  every candidate reading resolves to the same rate and basis; otherwise it
  HOLDs (MEMBERSHIP) naming each reading's outcome. Refinement (s99) still
  ranks first; undecidable entries whose values fall OUTSIDE the candidate
  set still block (UNDECIDABLE). An agreed reading records
  `applied_rules['membership_candidates']` and `rate_cell=None` (no single
  cell is the truth); `payouts.rate_grid_ref` and `zero_sweep`'s
  provenance read the version/readings from `applied_rules` instead of
  pretending a cell.
- **Data shape**: `MembershipEntry.alternatives` (JSON list, migration
  0031) - one entry, a SET of member values; the unique signature is
  unchanged (source_key + match_attrs). `grid_membership.add_alias(...,
  alternatives=)` validates every value; `grid_name_maps.NamePair` carries
  them; `map_grid_names` passes them through.
- **HDFC declarations** (grid_name_maps, provenance on each):
  1. `HDFC ERGO General Insurance Company Limited` -> the five HDFC rows
     (candidate set; the book splits one insurer five ways and nothing on
     a policy row picks one).
  2. `... WHEN plan_name = OPTIMA SECURE PLUS` -> `ROW_HDFC_OPTIMA_SECURE`
     (Pooja 2026-08-25: 17.5% for `2800000046893900 000` = TYPE_1
     FRESH / SA_GTE_10L on exactly that row).
  3. `... WHEN plan_name = Optima Secure` -> {`ROW_HDFC_OPTIMA_SECURE`,
     `ROW_HDFC_NONPREF_NONDEDUCT_OS`} (the two rows the book labels
     "Optima Secure"; row 19's own label puts OS under Non-Deductibles).
  Test `test_declared_pairs_exclude_every_hdfc_row` is RECALIBRATED: no
  PLAIN single-row HDFC pair may exist; HDFC appears only as the full
  candidate set or a plan-conditioned refinement.
- Also declared: `Star Health and Allied Insurance Co Ltd` -> `ROW_CLUSTER_9`
  (book row B22 lists Star Health; the master learns the insurer in ACT E).
- Script `scripts/s101_rate_acts.py` (steps: migrate -> HDFC entries ->
  SAAS rule (ACT D) -> multi-year confirmation (ACT B) -> run_cycle ->
  whole-cycle diff). Prediction (local): `2800000046893900 000` -> 17.5000 /
  10,704.12; `2856 2087 9206 0300 000` (portability, OS) -> CALCULATED 0 ->
  ZERO PAYOUT HELD FOR REVIEW (same state as Abchlor's); `2856 2055 1857
  5703 000` (renewal, plan blank) -> HOLD, the reason as the resolver
  writes it: `[MEMBERSHIP] AMBIGUOUS membership: rate_row='HDFC ERGO
  General Insurance Company Limited' maps to a candidate set and the
  readings do not price identically - ROW_HDFC_NONPREF_DEDUCT -> 15.0000;
  ROW_HDFC_NONPREF_NONDEDUCT_OS -> 2.8000; ROW_HDFC_NONPREF_NONDEDUCT_OTHER
  -> 2.8000; ROW_HDFC_OPTIMA_SECURE -> 2.8000; ROW_HDFC_OTHER_THAN_OS ->
  2.8000. No cell is chosen between rows the data cannot tell apart;
  confirm which row this policy belongs to.`

## 5. ACT D - SAAS portability 5% with review (D-26 amended) - designed shape

- The grid says 0 on every PORTABILITY cell of both books; the rule depends
  on the SLAB, which a RateRule could not see. `rate_resolver._rule_input`
  gains the derived input `partner_slab` (partner_slabs.slab_for, the same
  resolution STEP 0 already made) - a rule can now condition on it.
- DATA: RateRule HEALTH `PORTABILITY_SAAS_5`, priority 10, condition
  `{business_type: PORTABILITY, partner_slab: TYPE_2}`, FORCE_RATE 5.0000,
  effective 2026-07-01, reason = Pooja 2026-08-25 verbatim. Written by the
  audited `rate_rules.create_rule` service (RATE_RULE_CREATED). Regular
  portability stays grid 0 -> zero-review hold (D-26's own disposition; not
  changed here).
- "Review before the final payout": the approval chain IS the review, and
  the reviewer must SEE that the figure came from a rule. A record priced by
  a terminal RateRule carries `rule_priced` on the payout row + approval
  queue (single source `rate_rules.flag_for`, the zero_payout pattern) ->
  `types.ts RulePricedFlag` -> a `BY RULE` chip on PayoutTable + the
  ApprovalReview pane quoting the rule's reason verbatim. PROPAGATION_MAP
  gains the entry.
- Prediction (local): `B9410060` (XLNC, 27,958) -> 5.0000, gross 1,184.66,
  net **1,374.21** (her figure to the paise); `37617957202600` (XLNC,
  31,962) -> 5.0000, gross 1,354.32, net **1,571.01** (she left it
  uncomputed; the first draft of this line said 1,570.82 - my hand
  arithmetic multiplied wrongly, the sandbox run corrected it). Partners
  stay 15 (XLNC already priced).

## 6. ACT E - the re-ingest chain - `scripts/s101_july_reingest.py`

Steps, each printed with counts, in ONE transaction that rolls back without
`--apply` (and on any surprise):
1. **Partner masters** from the 25-Aug file's own columns (D-29): CREATE 10
   (Leaz9 - Examinous / LKP / Vishal Jain / Law Accumen = Regular, GST,
   TDS 2%; Mona Aswin Jain / Vishal Arora / SOUTH POINT / Finoglobin
   Financial Services / Amar Goenka / Rajesh Thadani = Regular, Non-GST,
   TDS 2%), each with a TYPE_1 slab assignment effective 2026-07-01 and
   `gst_registered=True` + blank GSTIN for the four (the GSTINs are asked).
   ALIAS, not create: `Kalparuksha (GM Finance)` -> partner 53
   `Kalpavruksh Financial Services (GM Finance)`; `SERNET Financial
   Services Pvt. Ltd. (SERNET)` -> partner 66; `XLNC` -> partner 69;
   `LEAZ9` + `Leaz9 - Examinous` -> the new Leaz9; `Amar Goenka - Komal
   Goenka` -> the new Amar Goenka. NOT created: `BIKI BANERJEE` (C-05,
   contested), `Tirupati` (in-house, the guard refuses; rows HOLD).
2. **Star Health**: `insurers.create_insurer('Star Health and Allied
   Insurance Co Ltd')` + the ROW_CLUSTER_9 pair (ACT C's declaration).
3. **Template**: tracked layout `Client closure export (25-Aug 2026 July
   book)` = the July map with `partner <- 'Partner Name Cleaned'`, sheet
   `Sheet1`, customer_name UNMAPPED (U-08), remark <- 'Remark' (absent in
   this file -> '' like batch 8). Created through ensure_source_template's
   own code path (audited).
4. **Date correction (D-34)**: a corrected COPY of the book is written
   OUTSIDE `client_data/` (`%USERPROFILE%\concord-backups\Master payout
   July - corrected-15-07-2026.xlsx`), ONE cell changed (`'15-072026'` ->
   `15-07-2026` on `12-8453-0000012384-11`), source md5 + cell + before/
   after on an AuditLog row (`PRE_INGEST_CELL_CORRECTED`), and the batch's
   `original_filename` names the copy.
5. **Ingest + consolidate** the copy as a new July batch; print the
   staging table by status and by reason; prediction: the 143 known
   policies + the 11 June collisions stage DUPLICATE, the 84 Tirupati + 2
   BIKI rows HELD (unresolved), 3 Adjustment + 1 SERNET (no policy number)
   ERROR/HELD, and the rest VALID -> consolidated.
6. **run_cycle** on July; whole-cycle before/after diff; the new policies'
   statuses by hold reason (the April-June ones on "no ACTIVE grid
   on-or-before", U-09).
7. `--retire-june-tests` variant: retires batches 6 and 7 first (the
   retire_ingestion_batch belts: 0 commission records, 0 approvals; plus
   the act's own guards - June cycle, the June test filename, a LOCAL
   sqlite target) so the 10 colliding pending rows enter July. Both variants are run on a SANDBOX COPY
   (`--sandbox <path>`) and pasted below; Tanish picks.

Sandbox: a byte copy of `backend/db.sqlite3` in the scratchpad, reached via
`DATABASE_URL=sqlite:///<copy>`; the banner must print the copy's path
before any write.

### 6.1 MEASURED on the sandbox, 2026-08-25 (both variants; full output in the WORKLOG s101 entry)

Two things the plan above did not know, both found by the platform's own
guards on the first run, both now in the act:
- **The book carries `GST` twice** (col 24 = the premium's GST, which the map
  reads and batch 8 carried on 39 motor rows; col 35 = her EMPTY template
  block). `parse_workbook` refused the duplicate mapped header - correctly -
  so the corrected copy also renames the empty duplicate, audited beside
  the date cell (`header_disambiguated` on the same AuditLog row).
- **Bajaj Allianz had no `health_rate_row` pair**, so the date-corrected
  renewal `12-8453-0000012384-11` held. The s78 exclusion said "map it when
  a health row actually carries it"; one now does, so
  `Bajaj Allianz General Insurance Company Limited -> ROW_BAJAJ_ALLIANZE`
  joined `_HEALTH_S101` and the rate act. Her 8% / 4,767.25 = that cell.

**Prediction vs measurement (step 5 above said 143 + 11 DUPLICATE, 86
HELD, 4 ERROR):** measured 152 DUPLICATE (142 of batch 8's 143 + 10 June
collisions), 87 HELD (86 + one identity conflict the plan did not predict:
the parked PA policy, below), 5 ERROR (the plan missed `0239877316`, whose
issue date is the word `June`). Both misses are the loud kind.

**Variant A (June test batches kept):** 280 rows -> 152 DUPLICATE (142
known + 10 June collisions), 86 HELD unresolved partner (84 Tirupati, 2 BIKI
BANERJEE), 1 HELD identity conflict (`0239922493`, the PA policy: the s99
front door now re-points its row to HEALTH while the stored policy is still
SME - the PA act is parked on R-5, so the row waits and the policy is
untouched) [SUPERSEDED 2026-08-26: the s99 re-pointing was removed (D-37,
group PA is SME business) and the row now stages DUPLICATE - see the
SETTLED paragraph below], 5 ERROR (3 `Adjustment` rows with no policy number, the SERNET
row with no policy number, `0239877316` whose issue date is the word
`June`), **36 VALID -> consolidated**. Recompute: **nothing pre-existing
moved**; 36 new records = 12 CALCULATED, 17 motor holds, 1 `Top Up`
(unrecognised plan type), 1 HDFC AMBIGUOUS (Vishal Jain's renewal, plan
blank - the deductibles reading), 5 April-June rows holding on
`[VERSION] partner N has effective-dated slab assignments but NONE
effective on-or-before <its date>` (every slab assignment is effective
2026-07-01, so the slab check fires before the grid check - still U-09, still
loud). **All 12 priced records match her working on rate AND net to the
paise.** Cycle 143 -> 179 records, CALCULATED 43 -> 55, payable net
154,617.24 -> 180,217.23, partners with a priced record 22.

**Variant B (`--retire-june-tests` first):** batches 6 and 7 retired (96 +
114 policies, 0 commission records, the belts pass); 142 DUPLICATE, 46
VALID -> consolidated; **14 CALCULATED, all 14 matching her rate and net**;
the June-dated pending rows now enter July and HOLD on the slab date
(U-09); cycle 143 -> 189, CALCULATED 43 -> 57, payable net -> 180,796.90.
Nothing pre-existing moved.

**Recommendation on U-09 (local half):** retire the June test batches
locally (variant B) so local mirrors hosted, which never loaded June; the
April-June rows then sit in the July batch HELD on their own date until
follow-up item 8 answers which grid month they take. The client half stays
asked. **SETTLED 2026-08-26: Tanish's go for variant B; Pooja's item 8
"they should take the respective month's grid" (D-43) - the rows stay held
until the April-June grids are on the platform. Re-rehearsed the same day
after the s102 GPA correction: the PA row stages DUPLICATE (no identity
conflict any more), 46 consolidated, 14/14 matching her rate and net - the
full log is in the WORKLOG s102 entry.**

---

## 7. Gates before commit

- `python scripts/fix_proof.py` green on every money-path file (revert each
  -> new tests RED); dossier entries for rate_resolver, normalize,
  grid_membership, ingestion, calc_runs, payouts, zero_sweep.
- Full `python scripts/preship.py` exit 0; `makemigrations --check` clean;
  frontend typecheck + lint + vitest green (the chip).
- Every prediction in sections 3-6 measured on the sandbox and pasted in the
  WORKLOG entry; a prediction that misses is a finding, not a footnote.
