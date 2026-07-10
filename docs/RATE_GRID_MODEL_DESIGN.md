# Rate-grid dimensional data-model + resolver design (D2)

> STATUS: BUILT session 22 (GAP-S2h closed) - the data layer + resolver + tests
> exist: `backend/core/models.py` (D2 section), `backend/core/rate_resolver.py`,
> `tests_rate_model.py` / `tests_rate_resolver.py`. STILL TRUE: no grid load, no
> bless, no freeze, no PartnerType flip, motor platform-held, NO production
> caller - the load/bless sprint remains finance-gated (loader preconditions =
> WORKLOG GAP-S2i; build deviations/additions = the session-22 WORKLOG entry).
> The section-7 corrections below are folded into the build.
>
> (Original status: DESIGN-ONLY deliverable D2 of the DESIGN-FIRST engine
> re-bless, session 20, seam (a) NOT crossed - see
> `docs/SPRINT_ENGINE_REBLESS_PLAN.md`. It specifies HOW the real referral
> grids (transcribed in `correspondence/2026-07-08-pooja-referral-grids-
> reply.md`, authoritative source `client_data/`) are represented and resolved
> once finance blesses the rules and supplies verbatim sheets.)
>
> Companion deliverables this sprint: D1 = the candidate arithmetic fix (drop
> tier, GST-inclusive `/(1+GST%)` divisor) proven RED->GREEN behind golden
> fixtures in `backend/core/engine.py`; D3 = the finance question set
> (`correspondence/2026-07-09-finance-grid-modelling-questions-DRAFT.md`). Every
> open question below cross-references D3.

## 0. Core principle carried into the model

NO SILENT WRONG PAYOUT. Every no-match, ambiguous match, underivable dimension,
missing membership, or undecidable override routes to an explicit HOLD with a
reason - never a guessed, defaulted, or coerced number. The design's job is to
make that guarantee STRUCTURAL: the resolver can only ever return (a) exactly
one blessed cell/rule outcome, or (b) a HOLD. There is no third "best guess"
branch. This strengthens - never weakens - the current engine's `0 rows / >1
rows -> HOLD` behaviour.

Config-not-code: every rate table, dimension membership (insurer -> group), band
threshold, and cross-cutting rule is versioned, audit-logged DATA. Adding a
partner slab or moving an insurer between categories is a data change, not a
release.

## 1. Why the current RateGrid cannot represent the real grids

`backend/core/models.py` `RateGrid` is a SINGLE SCALAR `rate` keyed by a FIXED
column set `(product, segment, insurer, partner_type, sum_insured_band,
effective_month)`, and `engine.resolve_rate_rows` does an EXACT-EQUALITY filter
on `segment + insurer + partner_type`; `sum_insured_band` is DEAD metadata the
resolver never reads. It cannot express any of the five real grids:

- HEALTH: Fresh/Portability/Renewal x SA-band x an age sub-matrix, insurer
  CLUSTER rows (10 insurers sharing one rate), HDFC's 5 orthogonal variants.
- LIFE: Premium-Paying-Term band x plan-variant x Fresh/Renewal, PLUS a separate
  additive quarterly-premium slab bonus.
- MOTOR: Cat A/B x vehicle-class x OD/TP with a per-cell OD-vs-net basis and
  named-insurer overrides that beat the category.
- SME: Cat A/B x segment/sub-line with named-insurer overrides and sub-line-
  specific SA bands.
- TRAVEL: flat per partner slab (the ONLY grid the current model already fits).

It also has: no wildcard / "applies-to-all" semantics (an exact segment match
FALSELY HOLDs a Travel policy carrying `segment='International'`); no most-
specific-match precedence (named-insurer-beats-category is inexpressible); no
membership indirection (insurer -> rate_row / Cat A/B); no numeric-to-band
binning as data; and a 2-value `PartnerType` enum that cannot hold N dynamic
slabs. The design below supersedes it while keeping the SAME archive-and-
supersede audit discipline.

## 2. The generic dimensional model (8 tables, additive - nothing deleted)

All tables mirror the existing convention: first-of-month `effective_month`
DateField version key, `is_archived`/`status`, PARTIAL-unique-where-active,
`DecimalField` percents (never float), PROTECT FKs, a provenance note.

1. **PartnerSlab** - makes the N partner slabs DATA, not the 2-value enum.
   `code` (unique, e.g. `TYPE_1`), `label`, `slab_pct` (Decimal, e.g. 85.00 -
   AUDIT/INFORMATIONAL ONLY, never a multiplier), `is_active`, `ordering`.
   `Partner.partner_slab = FK(PartnerSlab, PROTECT)` eventually replaces the
   `partner_type` CharField (kept as a shim through the migration window). Adding
   a 3rd slab = INSERT one row + publish its grid version(s): pure data. The slab
   selects WHICH grid; the resolved cell IS the final rate (tier baked in).

2. **RateGridVersion** - the publish envelope; one whole grid (= one PDF page for
   one slab) is published/superseded atomically. `product`, `partner_slab`
   (FK PROTECT), `effective_month`, `status` {DRAFT, ACTIVE, ARCHIVED},
   `source_ref` (which PDF/sign-off), `note`. Partial-unique
   `(product, partner_slab, effective_month) WHERE status=ACTIVE`. No active
   version for the partner's slab -> HOLD (never borrow another slab's grid).

3. **RateDimension** - a per-product catalog that makes the DIMENSION SET itself
   data, so one cell table + one resolver serve all five products. `product`,
   `name` (business_type, sa_band, age_band, rate_row, insurer_scope,
   vehicle_class, policy_structure, life_plan_key, ppt_band, category, segment,
   sub_line), `match_kind` {EXACT, MEMBERSHIP, BAND, SCOPE}, `source_ref` (which
   Policy field / product_attributes key / MembershipTable / BandScheme),
   `specificity_weight` (how much a concrete match on this axis adds to
   precedence), `is_required` (required-and-underivable -> HOLD), `ordering`.

4. **RateGridCell** - the multi-dimensional replacement for `RateGrid.rate`.
   `version` (FK PROTECT), `key` (JSONField `{dimension_name: token}`; a
   dimension OMITTED from key == ANY/wildcard = "applies to all"),
   `key_signature` (TextField, deterministic canonical serialization, carries the
   unique index because jsonb is not portably unique-indexable), `rate`
   (Decimal(9,4) - the FINAL rate for this slab; an explicit 0 is a real 0.00
   payout, a source dash `-` is NO cell, never a 0-cell), `basis` {NET, OD}
   (which premium component the rate multiplies), `specificity` (cached sum of
   matched dimension weights), `note`. Partial-unique `(version, key_signature)
   WHERE active`; Check `rate >= 0`.

5. **BandScheme + BandInterval** - numeric field -> discrete band label as
   VERSIONED data (threshold + inclusivity is data, not a constant; supports
   NON-CONTIGUOUS bands so a value in no interval routes to HOLD).
   BandScheme: `product`, `dimension_name` (sa_band | age_band | ppt_band |
   quarterly_premium_band), `source_field`, version fields. BandInterval:
   `scheme` (FK), `label`, `lower`/`lower_inclusive`, `upper`/`upper_inclusive`,
   `ordering`. Houses the SA 10L boundary + which side exactly-10L falls, age
   45/60 edges, the 8 PPT bands INCLUDING the deliberate 1-4 gap, the Life
   quarterly-premium bands, and SME CAR-EAR 500Cr / CPM 10Cr.

6. **MembershipTable + MembershipEntry** - canonical token -> group token maps
   (the Motor Cat A/B analogue, generalized), versioned + audit-logged.
   MembershipTable: `product`, `name` (health_rate_row | motor_insurer_category |
   sme_named_insurer | travel_insurer_allowlist | life_plan_alias | hdfc_variant),
   version fields. MembershipEntry: `table` (FK), `source_key` (canonical insurer
   / raw plan / composite), `match_attrs` (JSONField for composite keys, e.g.
   HDFC {plan_family, preferred, deductible}), `member_value`. A source token
   with NO active entry -> HOLD (no silent group-default).

7. **RateRule** - the cross-cutting OVERRIDE/GATE + MODIFIER layer above the base
   grid (ordered, versioned). `product`, `priority` (lower = higher precedence),
   `condition` (JSONField, ANDed predicates over policy fields + derived tokens),
   `required_inputs` (inputs that MUST be present to DECIDE; any missing while the
   rule could apply -> HOLD), `outcome_type` {FORCE_HOLD, FORCE_NIL, FORCE_RATE,
   RATE_DELTA}, `outcome_value`, `reason`, `is_terminal`, version fields. Houses:
   terrorism=NIL, declined=NIL, code-change-1st-year-renewal=NIL (FORCE_NIL);
   Individual-PA=5%, Care-renewal-age>=60=6% (FORCE_RATE); SME premium>=10L=manual
   (FORCE_HOLD); EMI/discounted -5pp (RATE_DELTA); the Life FRESH quarterly
   additive (RATE_DELTA, band-derived).

8. **CommissionRecord (extend, not replace)** - add `rate_cell =
   FK(RateGridCell, PROTECT, null)` for provenance on new calcs; KEEP the
   `rate_grid` FK for legacy/historical rows; add `applied_rules` (JSONField)
   snapshotting which RateRule/MembershipTable/BandScheme versions fired.
   `rate_used` stays the final applied rate (tier baked in).

## 3. The single resolver algorithm

`resolve_rate(policy, as_of) -> one rate row or HOLD(reason)`. One resolver
serves all five products; per-product differences live entirely in DATA
(RateDimension / MembershipTable / BandScheme / RateRule).

- **STEP 0 - pre-flight** (existing HOLDs kept): `as_of = as_of or
  policy.issue_date or start_date`; none -> HOLD. `net_premium` missing/negative
  -> HOLD. Partner has no slab -> HOLD.
- **STEP 1 - select the grid version**: latest ACTIVE `RateGridVersion` for
  `(product, partner_slab)` with `effective_month <= as_of`. None -> HOLD (never
  borrow another slab's grid).
- **STEP 2 - resolve config**: GST% (REQUIRED for every partner - the grid rate
  is GST-inclusive so the base always divides by `(1+gst%)`) and TDS% by
  `partner.tds_basis`, from CalcConfig at `as_of`. Either missing -> HOLD.
- **STEP 3 - evaluate OVERRIDE RULES** (RateRule for this product, ascending
  priority). For each: first test `required_inputs` - if the rule COULD apply but
  a decisive input is absent (code-change 1st-vs-subsequent unknown; PA
  individual/group unknown; Care-renewal age missing; terrorism-eligible segment
  with no terrorism flag; EMI decision needed but flag absent and "absent ==
  standard" not finance-confirmed) -> HOLD immediately. Then test `condition`.
  First matching TERMINAL rule wins: FORCE_HOLD -> HOLD(reason); FORCE_NIL ->
  base_rate=0.00, `modifiers_skipped=True`; FORCE_RATE(x) -> base_rate=x, skip the
  grid lookup. Non-terminal RATE_DELTA rules (EMI -5pp, Life additive) are
  COLLECTED, not applied yet.
- **STEP 4**: if a terminal FORCE_NIL/FORCE_RATE fired, jump to STEP 6 with that
  base_rate; else do the base grid lookup.
- **STEP 5 - base grid lookup (most-specific dimension-vector match)**:
  - 5a. Build the policy DIMENSION VECTOR from the product's RateDimension rows.
    Per `match_kind`: EXACT reads a Policy field / product_attributes key
    (required-and-missing -> HOLD, e.g. blank business_type -> HOLD, never default
    Fresh); MEMBERSHIP maps the canonical token via the active MembershipTable
    (no entry -> HOLD); BAND bins the numeric field via the active BandScheme
    (NULL -> HOLD; value in no interval -> HOLD, e.g. PPT 1-4; unconfirmed
    boundary side -> HOLD, e.g. SA==10L); SCOPE presents the set {concrete insurer
    token, its mapped category token}.
  - 5b. A cell MATCHES iff for every dimension in `cell.key`, the cell token is
    ANY or equals the policy value (SCOPE: cell token IN the policy's set).
  - 5c. `specificity(cell) = sum of specificity_weight over non-ANY dimensions`
    (concrete-insurer scope > category scope > ANY). Select max specificity.
  - 5d. 0 matching cells -> HOLD no-match (a dash is an absent cell, never 0).
    >1 cells tied at top specificity -> HOLD ambiguous. NAMED-CELL GUARD: if a
    strictly higher-specificity named cell exists for this insurer but the policy
    could not derive the extra dimension it needs -> HOLD (never fall through to a
    group default). Exactly one -> `base_rate = cell.rate`, `basis = cell.basis`.
- **STEP 6 - modifiers** (skipped entirely if `modifiers_skipped`): (a) Life
  FRESH additive - if business_type=FRESH add the quarterly-premium-band bonus
  (base undefined/aggregate-unavailable or >5L band -> HOLD); (b) EMI/discounted
  -5pp ABSOLUTE - `rate = rate - 5`. Underflow (<0) -> clamp-to-0 OR HOLD per a
  finance-set `EMI_UNDERFLOW_POLICY` config flag; never a silent negative.
- **STEP 7 - basis + money chain** (the D1 arithmetic, unchanged): `money_base =
  od_amount if basis==OD else net_premium`; basis==OD and od_amount NULL/<=0 ->
  HOLD (never fall back to net). Then `gross = money_base * rate / (1+gst%)`; GST
  re-added only if GST-registered; TDS on the ex-GST gross. Negative resolved
  rate/config anywhere -> HOLD (defence in depth).

OUTPUT: one RateGridCell (or a firing RateRule) + the final rate + the
`applied_rules` provenance snapshot; else a HOLD with a specific reason.

## 4. Override precedence (most-specific / most-conservative first)

PARTITION (applied first, not an override): `product` selects the grid family;
`partner_slab` selects WHICH grid (cell = final rate, NO x tier multiplier);
`effective_month` selects the version.

1. **FORCE_HOLD gates** (highest): SME premium >= threshold -> SIBL manual; AND
   any rule whose decisive input is missing while it could apply. Surfacing to a
   human beats guessing a fork.
2. **FORCE_NIL terminal overrides**: terrorism = NIL, declined = NIL, code-change
   1st-year-renewal = NIL. Beat any grid cell AND the EMI modifier.
3. **FLAT terminal overrides** (named exceptions that REPLACE the cell):
   Individual-PA = 5% (beats the PA row), Care renewal age>=60 = 6% (beats the
   Care renewal cell).
4. **Most-specific base cell**: named-insurer / named-plan cell (Motor GCV Go
   Digit; HDFC 5-variant; SME Tata AIG GMC / HDFC GMC; Life GPP Flexi; Health
   single-insurer row) beats a category/family cell (Cat A/B; Par-and-Non-Par;
   10-insurer cluster) beats a catch-all. Named-cell guard applies.
5. **Explicit cell values** (not overrides): Portability = 0% for every listed
   Health row, and blessed 0% cells (Pure-Term PPT-0; HDFC non-pref other-than-OS
   SA<10L Fresh) are REAL 0.00 payouts; a source dash `-` is an ABSENT cell
   (-> HOLD), never 0.
6. **Additive modifier** (Life FRESH only): the quarterly-premium-band bonus is
   ADDED (percentage points) to the resolved base cell.
7. **EMI/discounted -5pp ABSOLUTE modifier**: applied LAST, after base+additive;
   skipped when the result is already NIL/0; underflow -> clamp-to-0 or HOLD per
   the finance policy flag.
8. **Basis + money chain** (arithmetic, not selection): OD-vs-net component, the
   GST-inclusive divisor, GST re-added only for registered partners, TDS on the
   ex-GST gross.

## 5. HOLD taxonomy (the spine of NO SILENT WRONG PAYOUT)

- VERSION: no issue/start date; no ACTIVE version for the partner's (product,
  slab); partner has no slab.
- DIMENSION (EXACT): a required dimension blank/unrecognised (business_type not in
  {FRESH,PORTABILITY,RENEWAL}; vehicle_class or policy_structure unmappable; SME
  sub_line unmapped or "undisclosed/referred").
- MEMBERSHIP: insurer unresolved to the master; or resolves but has NO active
  membership entry (rate_row / Cat A|B / life_plan_key / HDFC variant / travel
  allowlist); ambiguous life-plan mapping; Jewellers-Block insurer outside {Iffco
  Tokio, ICICI Lombard}; an online-channel Life policy against an "(Ex. Online)"
  row with no online row.
- BAND: numeric source NULL (SA NULL; age missing for SBI/NI/United or a Care
  renewal; PPT missing); value in NO interval (PPT 1-4); unconfirmed boundary
  (SA exactly 10L).
- MATCH: 0 cells (dash = absent, never 0); >1 cells tied at top specificity;
  named-cell guard fires.
- OVERRIDE-INPUT: a cross-cutting rule could apply but its decisive input is
  missing.
- MODIFIER: EMI -5pp underflow < 0 (unless finance directs clamp); EMI flag
  absent and "absent==standard" unconfirmed; Life additive base undefined or
  premium > 5L.
- BASIS: basis==OD but od_amount NULL/<=0 (never fall back to net).
- CONFIG: GST% missing (needed for the divisor for EVERY partner); TDS% missing.
- GUARD: negative resolved rate/TDS/GST. BASE: net_premium missing/negative.
- PLATFORM: Motor stays HOLD platform-wide until the OD/TP basis matrix is
  finance-blessed (the model is designed but not activated - OQ-8).

## 6. Per-product dimension sets

### 6.1 HEALTH
- Dimensions: `rate_row` (MEMBERSHIP: single-insurer rows; a 10-insurer CLUSTER
  sharing one rate; the {Aditya Birla, Liberty} pair; the SBI/NI/United age-matrix
  cluster; HDFC's 5 variants; the PA sub-product), `business_type`
  (FRESH/PORTABILITY/RENEWAL), `sa_band` (>=10L | <10L), `age_band` (only for
  SBI/NI/United always, and Care renewals).
- Resolver key: `(HEALTH, partner_slab, version, rate_row, business_type,
  sa_band, age_band)`; `age_band` blank = "all ages".
- Special: Portability = 0% every listed row (explicit zero, not HOLD); HDFC
  non-pref other-than-OS SA<10L Fresh = genuine 0%; Individual-PA = 5% overrides
  the PA 15/12 row; Care renewal age>=60 = 6%; code-change 1st-yr renewal = NIL.
- Key ingestion needs: insured AGE; transaction-type normaliser (capture
  Portability distinctly); HDFC variant triplet; PA individual-vs-group flag;
  code-change + renewal-year; insurer -> rate_row membership; SA/age band schemes.
- Open Qs (D3 Part C): C1 SA==10L side; C2 SBI/NI/United age cells + whose age +
  45/60 inclusivity; C3 HDFC variants + the 15% deductibles cell; C4 Portability
  intent; C5 Individual-PA + ported-PA; C6 code-change marker; C7 Care 60+.

### 6.2 LIFE
- Dimensions: `insurer` (life carrier - DISTINCT legal entity from same-brand
  general insurer), `life_plan_key` (MEMBERSHIP: Term Ex-Online; Bajaj
  SPG/SPGROP/ETOUCH; Par & Non-Par; GPP Flexi; RP Annuity), `business_type`
  (FRESH uses the PPT vector; RENEWAL uses a flat PPT-independent rate),
  `ppt_band` (0,5,6,7,8,9,10-14,15+; the 1-4 gap -> HOLD), plus a SEPARATE
  additive quarterly-premium-band bonus (FRESH only).
- Resolver key (base): `(LIFE, partner_slab, insurer, life_plan_key,
  business_type, ppt_band)`; renewal row uses a RENEWAL sentinel for ppt_band.
  Final FRESH rate = base + quarterly_bonus; final RENEWAL rate = renewals_rate.
- Special: Pure-Term PPT-0 = 0% (blessed zero); "(Ex. Online)" rows EXCLUDE online
  policies; Fresh vs Renewal is a ~40x delta (32% vs 0.75%) so a blank
  business_type must HOLD, never default Fresh.
- Key ingestion needs: a LIFE plan/product column + LifePlanAlias map + channel;
  Premium-Paying-Term (years) + band-mapper; strict Life business_type map; add
  LIFE carriers to the Insurer master as distinct entities.
- Open Qs (D3 Part D): D1 is Life tier-scaled at all (PPT matrix identical
  T1/T2); D2/L2 PPT "0" meaning + the 1-4 gap; D3/L3 the additive base (per-policy
  vs partner-quarter aggregate; >5L); L4 renewals keying; L5 EMI applies to Life.

### 6.3 MOTOR (stays HOLD this sprint - OQ-8)
- Dimensions: `insurer_scope` (SCOPE: named-insurer OR its mapped Cat A/B),
  `vehicle_class` (~10 classes), `policy_structure` (OD_PKG | TP_ONLY) - which
  ALSO fixes `basis` (OD component vs net premium).
- Resolver key: `(MOTOR, partner_slab, scope, vehicle_class, policy_structure,
  version) -> {rate, basis}`.
- Special: named-insurer overrides beat category and are category-independent
  (GCV Go Digit=30/25, Tata/Reliance=22, Royal=27, HDFC=26; 2W-TP "Motor Bike" Go
  Digit); Royal Sundaram is in NEITHER Cat list -> reachable only via named rows;
  a dash Cat B cell is absent -> HOLD; PCV passenger boundary (6 in both labels)
  must be made exclusive.
- Key ingestion needs: vehicle-type column + normaliser; cover-type/structure
  column; PCV passenger-count; insurer -> Cat A/B membership map; reliable
  od_amount population; EMI flag.
- BLOCKING conflict (D3 Part E, OQ-8): the 2026-07-08 grid note says universally
  "OD+TP -> OD component; TP-only -> net", but the 2026-07-06 finance paraphrase
  restricted OD-basis to Pvt Car (2W/CV/PCV = net for all). Reconcile against the
  verbatim source before activating motor.

### 6.4 SME
- Dimensions: `category` (Cat A/B - NOT an insurer list here; the assigning rule
  is UNDEFINED), `segment` (7 canonical groups), `sub_line` (the grid row),
  `insurer` (named overrides + Jewellers restriction), `sa_band` (CAR-EAR 500Cr;
  CPM 10Cr; else unbanded).
- Resolver key: `(SME, partner_slab, category, segment, sub_line, insurer,
  sa_band, version)`.
- Special: Tata AIG GMC=6 / HDFC GMC=9 named overrides (no Cat B cell); HDFC-other
  wildcard=5% (loses to HDFC GMC); Jewellers only {Iffco Tokio, ICICI Lombard}
  with a Cat B > Cat A INVERSION (load verbatim); terrorism=NIL; declined=NIL
  (distinct from the Fire-Decline=5% grid row); premium>=10L -> manual HOLD; no
  Fresh/Renewal split.
- Key ingestion needs: an SME sub-line taxonomy + segment normaliser; the Cat A/B
  source/rule (BLOCKED on defining it); terrorism + decline flags; an
  sme_insurer_allowlist; SA-band boundary data.
- Open Qs (D3 Part F): F1 what defines Cat A/B; F2 >=10L basis + per-policy vs
  per-case; F3 declined/terrorism flagging; F4 HDFC catch-all; plus the >=10L-vs-
  NIL precedence and the Fire-Decline-vs-declined distinction.

### 6.5 TRAVEL (already fits the current model)
- Dimensions: `partner_slab` alone drives the rate (T1=12%, T2=10%); `insurer`
  is a MEMBERSHIP gate over a closed 8-insurer allowlist (flat rate; unlisted ->
  HOLD).
- Resolver key: `(TRAVEL, partner_slab, insurer, version)`; segment and
  sum_insured_band stay blank (non-keying).
- Special: no NIL gates; EMI -5pp applies (12->7, 10->5) once the flag exists; do
  NOT port Health's Portability=0% rule; geography is informational only (set
  `segment=''` at ingestion so the exact-match resolver does not falsely HOLD).
- Open Qs (D3 Part B/G): is the 8-insurer list closed; do renewals pay the same;
  the EMI flag source.

## 7. Known design corrections to close BEFORE the bless/load sprint

An adversarial completeness critic (independent agent) verified that none of the
four transcription `[CONFIRM]` cells are silently resolved (each is an explicit
open question + HOLD, and grid loading is gated on the Type1/Type2 slab-direction
reconfirmation). It surfaced real defects to fix in the spec before any load:

1. **Disjunctive age-SA matrix (STRUCTURAL, highest priority).** The
   SBI/NewIndia/United third row is `AGE>60 AND/OR SA<10L` - a DISJUNCTION
   (transcription line 112-113). The single-field `age_band` BandScheme + the
   conjunctive (pure-AND) cell match cannot express it; a naive age_band x sa_band
   decomposition leaves combinations like (age 45-59 & SA<10L) matching no cell or
   double-matching. FIX: model these three insurers with a joint 2-D (age x SA)
   sub-matrix band or an explicit sub-matrix cell set, and define the HOLD/route
   behaviour for every (age, SA) combination.
2. **Blanket SA-band-NULL -> HOLD over-holds PA.** "Every Health row is SA-banded"
   is false: the PA row (15/12), Individual-PA (5%), Care, and {Aditya Birla,
   Liberty} carry NO SA band. FIX: scope the SA-band requirement PER-ROW (a cell
   that leaves `sa_band=ANY` must not trip a NULL-SA HOLD).
3. **SME >=10L basis leakage (NON-HOLD LEAK).** The net-vs-gross basis is
   unconfirmed, yet the design routes >=10L on `net_premium` only - a policy with
   net<10L but gross>=10L would AUTO-COMPUTE instead of going to the manual SIBL
   HOLD. FIX: until the basis is blessed, HOLD if EITHER net>=10L OR gross>=10L.
4. **SME declined-status has no HOLD-until-present symmetry.** Terrorism holds
   until its flag is ingested, but a declined case with no decline flag would be
   auto-paid the positive rate. FIX: give decline-status the same HOLD-until-
   present rule as terrorism.
5. **EMI-skip-on-zero wording.** Reconcile: the -5pp is skipped when the result is
   already NIL/0 (including an explicit base-cell 0 like Portability), NOT only
   when a FORCE_NIL fired - otherwise a Portability=0 + EMI flag spuriously HOLDs.
6. **Versioning granularity.** Version at the GRID level (RateGridVersion); cells
   carry NO `effective_month` (the earlier per-cell sketches did - drop that).
7. **Life "category" ambiguity.** Transcription line 146 ("insurer + category")
   is read as plan_category (Term/Savings/Annuity), not a hidden Cat A/B axis;
   surface this as an explicit confirm.

## 8. Ingestion (M1/M2) is a framework change, not new columns

VERIFIED against the code: `Policy.product_attributes` exists as a JSONField
(`backend/core/models.py:423`) and `Policy` has `od_amount` (407) and
`sum_insured` (418) - BUT `backend/core/ingestion.py` uses a fixed
`CANONICAL_FIELDS` set (line 31) and NEVER writes `product_attributes` (it stays
`{}` for every ingested policy); `gst_amount` is likewise not ingested. So every
new dimension homed in `product_attributes` (Motor vehicle_class/policy_structure/
EMI, HDFC variant triplet, PA individual flag, Life PPT/plan/channel, insured
age, terrorism/decline flags) needs the M1 column-map framework EXTENDED, plus
per-dimension normalisers and label-maps, and a product-aware insurer resolver
(so a general-insurance carrier never resolves into the Life grid). Until a given
field is captured, its dependent policies HOLD-until-present. This is a
prerequisite work-stream for the bless/load sprint, tracked here so it is not
mistaken for a trivial add.

## 9. Postgres-compatibility notes

Keep SQL Postgres-compatible (SQLite local / Postgres staging+prod), mirroring
the current RateGrid/CalcConfig patterns. `key` is JSONField (jsonb on Postgres,
JSON1 on SQLite); because jsonb is not portably UNIQUE-indexable, the UNIQUE
constraint is on the derived `key_signature` TextField. Uniqueness uses PARTIAL
unique indexes `WHERE status=ACTIVE` (Django `UniqueConstraint(condition=...)` -
the same technique as the existing active-grid constraint). Percents are always
DecimalField (exact paise); `effective_month` is a first-of-month DateField.
PROTECT FKs for anything a CommissionRecord references. The most-specific-match
resolver reads all active cells of ONE (product, slab, version) - tens to low-
hundreds of rows - and ranks in Python, so no DB-specific window/lateral features
are needed. No Postgres-only types (arrays/enums/ranges); every vocabulary is
table rows.

## 10. Scope boundary

This document is DESIGN ONLY. Building the tables, writing the resolver, loading
any real grid, seeding config, flipping the PartnerType enum, or freezing the
engine are all a SUBSEQUENT finance-gated sprint, blocked on: (a) finance's
answers to the D3 question set, (b) the verbatim T1/T2 per-product source sheets
(ideally as Excel), and (c) the corrections in section 7 folded into the built
model. Nothing here moves money or crosses seam (a); the candidate arithmetic
(D1) stays behind golden fixtures with no freeze and no production path.
