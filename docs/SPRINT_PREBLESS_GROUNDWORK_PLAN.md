# Sprint: Pre-bless groundwork (executor brief)

> STATUS: DONE session 25 (2026-07-14) - HISTORICAL record, not
> instructions. All six items landed; evidence in the WORKLOG session-25
> entry. Deliverables: migration 0010 (Policy.vehicle_type/ppt +
> IngestionRow staging + MotorBasisRule + PartnerSlabAssignment + the
> S-5 label fixes); core/motor_basis.py + core/partner_slabs.py +
> core/grid_loader.py + core/grid_parse_specs.py + core/grid_proof.py;
> seed_motor_basis / seed_partner_slabs / grid_dryrun_lint commands; the
> real-book DRY-RUN report docs/GRID_DRYRUN_LINT_2026-07-14.md (751
> cells, 0 BLOCKING); suite 419 -> 482 green. NO grid loaded, engine
> byte-identical, nothing sent, real books read-only.

Authored 2026-07-13, USER-APPROVED 2026-07-14 (session 24 follow-up): this
IS the next sprint, with ALL unblocked answer-pinned items bundled (S-6
promoted from stretch to committed scope). If the sprint must split
mid-chat, S-3 (loader + lint + proof harness) is the critical path and
ships first - it is what turns the OQ-15 reply into a same-day
load+bless.

## Why this sprint exists

Finance answered and approved every s21 blocker (2026-07-11 reply, ingested
+ verified s24). The OQ-15 follow-up mail is drafted and Tanish sends it
2026-07-13/14. Its answers gate ONLY two things: loading the REAL grid
numbers (which cells are in force) and assigning REAL partners. Everything
else that the approved answers pin can be built NOW, in parallel with the
wait - so that when the OQ-15 reply lands, load + proof + bless is a short
step instead of a sprint.

USER DIRECTIVE (2026-07-13, binding for this sprint): build ONLY features
whose rules are CONFIRMED IN WRITING AND APPROVED. Nothing speculative,
nothing that an OQ-15 answer could force us to revert or rework. Anything
whose rule is still open stays unbuilt (and the affected policies HOLD).

## Scope - every item cites the written answer that pins it

- S-1 GRID-RESOLUTION FIELDS ON POLICY (GAP-S2g). Add typed
  `Policy.vehicle_type` and `Policy.ppt` + ingestion column mapping
  (Master Payout format: N = Vehicle Type, R = PPT) + normalisation.
  Pinned by: 1.3 (the vehicle-class matrix - approved verbatim; vehicle
  type is its key) and 2.1 (PPT = premium-paying years; PPT 0,1,2,3,4 ->
  the "0" band, i.e. Life PPT bands [0,5) [5,6) [6,7) [7,8) [8,9) [9,10)
  [10,15) [15,inf)). Also capture the HDFC variant discriminator columns
  at ingestion when present (2.4: "All this will come in the Lead Sheet
  data"). Unknown/missing values stay NULL and resolve to HOLD - never
  guessed. Additive migration only.
- S-2 MOTOR OD/TP BASIS MATRIX AS VERSIONED CONFIG. Pinned by: 1.3 -
  PVT CAR = OD for Bundle/OD/Package-Comprehensive, Net for TP;
  Two-Wheeler / Commercial / MISD-PCV = Net for ALL policy types. CONFIG
  NOT CODE: a versioned, audited data surface consumed by the D2
  resolver's basis gate; unknown vehicle type -> HOLD (basis category).
  engine.py is NOT touched; motor stays platform-HOLD until the bless
  sprint wires the engine. This lands the RULE so the bless sprint only
  flips the switch.
- S-3 EXCEL -> D2 LOADER + LINT + PROOF HARNESS (GAP-S2i). The big one.
  (i) A loader that parses a grid workbook into D2 rows (GridVersion in a
  DRAFT/unblessed state), handling the real books' quirks found s23/s24:
  formula-derived 85-book cells (exact fractions), rates stored as TEXT in
  row labels ("Go Digit - 27%"), hidden sheets, per-product category
  lists, band headers. (ii) The GAP-S2i machine-lint (a)-(g): vocabulary
  cross-validation, membership disjointness, modifier priority, rule-basis
  guard, dimension-edit audit, AuditLog write coverage for grid writes,
  gross-premium proxy note. (iii) A cell-by-cell red-green proof harness
  that derives expected money from grid rates under rounding (b) (OQ-12,
  approved - the engine's current behaviour), PARAMETRIZED on rate
  representation (exact-fraction vs displayed-percent) so OQ-15(d) is a
  config switch, not rework. TESTED AGAINST SYNTHETIC FIXTURES that mirror
  the real books' structure. The REAL books get a READ-ONLY DRY-RUN lint
  REPORT only (parse -> lint -> report artifact; NO rows persisted) -
  "NO grid loaded" stays true until OQ-15 closes in writing.
- S-4 TRANSACTION-TYPE NORMALISER (GAP-S1h, ingestion side). A canonical
  transaction-type set in normalize.py that captures 'code change' as its
  own value (2.9: the Lead Sheet marks later years plain 'renewal', so
  'code change' appears only in the first, NIL year). Unrecognised
  transaction types stay distinct (-> HOLD downstream). The ENGINE wiring
  (FORCE_NIL, is_renewal changes) is NOT in scope - that is seam (a) and
  lands in the bless sprint.
- S-5 TDS LABEL DECOUPLING (A3b). Pinned by 2.10: TDS = 2% for ALL
  organisations (with or without GST), 1% for individuals - pure entity
  test. Fix `TdsBasis.ORGANISATION`'s "Organisation / GST-registered"
  label + `Partner.gst_registered` help_text ("affects TDS basis" is
  wrong). Label/doc only; the money path already keys off tds_basis and
  does not change. models.py is over the 1000-line bar: SCRIPT-EDIT ONLY
  (verify balance + 0 NUL + md5 after).
- S-6 PARTNERSLAB DYNAMIC GROUNDWORK (promoted from stretch to committed
  scope, user 2026-07-14). Pinned by 1.1: types are
  dynamic (more may come; partners can move slabs) -> effective-dated
  slab assignment as DATA (the D2 PartnerSlab table exists since s22).
  Groundwork = seed/validation/assignment plumbing with synthetic
  partners ONLY. NO real partner assignment (Partner Data sheet +
  the SAAS-at-0% disposition are still owed), NO PartnerType enum
  re-binding (that is bless-sprint, full-chain).

## Non-goals - open answers; building these now would risk rework

- Loading/blessing/freezing REAL grid numbers -> OQ-15 items 1-4 (month,
  diverging motor Cat-A cells + 85-only rows + the Partner SME Grid block,
  Large Partner / Life_Regular, exact-vs-displayed rates).
- Assigning REAL partners to types -> Partner Data sheet + the existing
  SAAS-at-0% disposition (0/70/85) confirm.
- The 50/50 partial-pay + partner-quarter-segment aggregate (GAP-S1j) ->
  the release trigger is with Rashi; the min-business gate has three
  unanswered sub-asks; Life PLUS may be scrapped. Renewal-hold records
  keep HOLDing 100% - correct per NO SILENT WRONG PAYOUT.
- Annuity rates (management), declined/terrorism flagging (management),
  F4 HDFC-other-5% - affected policies HOLD.
- ANY change to backend/core/engine.py - seam (a). Byte-identical this
  sprint; re-verify md5 at session end.

## Seams for the executing session

Re-confirm all three at session start (every-session rule). This sprint
crosses NONE: (a) engine byte-identical, nothing blessed, no real grid
rows persisted (dry-run report only); (b) nothing sent; (c) real client
files read-only (openpyxl probes sanctioned per s23/s24 precedent),
synthetic fixtures for all writes.

## Definition of done

Migrations + tests green (RED->GREEN for the normaliser, lint rules, and
proof harness); full preship exit 0 pasted; the real-book DRY-RUN lint
report produced and reviewed in-session; WORKLOG session entry + GAP
statuses updated; DEFINITION_OF_DONE.md 5-step per task.

## Deliberately NOT bundled (still unblocked, but separate sprints)

- S5 outputs (M6/M7): the Partner MIS + Master Payout exports to the
  CONFIRMED column contract (s21 A1b: "show all fields ... as given in the
  attached Excel"; the two format workbooks are in client_data/). Zero
  dependency on OQ-15, but end-user/partner-facing, so the UX charter
  applies - a high-fidelity mockup must be SIGNED OFF before exports/
  screens are built. That design step can run in parallel with this
  sprint; the build is its own sprint. Note: S-1's new fields (PPT,
  vehicle type) are prerequisites for several contract columns, another
  reason this groundwork sprint goes first.
- The 7 remaining S6 UI placeholder screens: spec-driven, not
  answer-dependent; they keep their one-slice-per-sprint pattern.
- Audit write-coverage broadening (recon/ingestion/config writes ->
  AuditLog, the s18 follow-up): stays backlog; the GRID-table audit
  coverage that GAP-S2i(f) requires IS in scope here via S-3.
