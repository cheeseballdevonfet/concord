# Numbered grid answers RECEIVED - Pooja mail (2026-08-07, 12:08 PM)

> To Tanish; cc Rashi, Deepak, Kunal, Srinivas - on HER thread "clarify a
> few points". This answers Tanish's numbered reply of 2026-08-05
> (correspondence/2026-08-05-grid-holds-text-reply-DRAFT.md, questions 1-8;
> her item 1 folds questions 1+2 together). Verbatim below, then what each
> item settles, the applying act, and what stays open. NOTHING is applied
> by this mail alone - every application is a gated act (seam (a) grid/map
> data, seam (c) real DB) with this mail as the written basis. Every code
> fact below was re-verified first-hand this session (file:line cited).
> ASCII transcription: currency symbols and dashes normalised.

## Verbatim

> Hi Tanish,
> Please find the responses below:
>
> 1. Super Top-up and Top-up
> The "Plan Type" column will contain the details for all types of Top-up
> policies. If the cell contains the word "Top-up", the payout should be
> considered under the Fresh category.
>
> Q: If a Super Top-up policy is a renewal, do the Fresh Policy rates
> still apply?
> A: No. In the closure data, Super Top-up policies are received as
> Renewals, so the Renewal payout rates will be applicable.
>
> 2. Life PPT 1-4 as PPT 5
> Q: Does this apply to the July payout as well, or only from August?
> A: It applies to all months, including July.
>
> 3. Fire (SME)
> Q: What decides Preferred/Referred vs. Decline for a policy, and is
> that visible on the sheet?
> A: If the policy is a Fire (Decline) case, it will be explicitly
> mentioned as "Fire (Decline)" in the Plan Type column. All other Fire
> policies should be treated as Preferred/Referred and will be mentioned
> as "Fire Insurance".
>
> 4. CAR/EAR Rs 500 Cr and CPM Rs 10 Cr splits
> Q: Is that the Sum Insured that we already receive on the sheet?
> A: Yes.
>
> 5. HDFC on the Health Grid
> Q: One HDFC policy could fall under multiple rows (Optima Secure, Other
> than Optima Secure, and non-preferred rows). Which column tells us which
> row applies?
> A: The Plan Name column will specify whether the policy is Optima
> Secure. The Plan Type column will indicate whether it is a Fresh or
> Renewal policy.
>
> 6. Life
> Q: Does the closure sheet carry the plan name, and do the spellings
> match the grid?
> A: The closure sheet does contain the plan name; however, the spellings
> may not exactly match those in the grid.
>
> 7. Jewellers Block
> Q: How do we identify a Jewellers Block policy on the sheet?
> A: It will be explicitly mentioned in the "Type of Policy" column.

## What each item settles + the applying act

### 1. Top-up / Super Top-up - THE WRITTEN PIN normalize.py reserved

Settles: recognition rides the Plan Type column (already the typed
Policy.plan_type via the Master Payout template map,
seed_reference_data.py:73 / ingestion.py:364); "Top-up" in the cell =
Fresh category; Super Top-up arrives as a RENEWAL and pays RENEWAL rates.
The renewal answer CLOSES the interaction the 2026-08-05 record left open
and SUPERSEDES that mail's blanket "Super Top-up = Fresh Policy rates"
for the renewal case: the transaction the closure data carries governs.

Platform today: _TRANSACTION_MAP is EXACT-KEY over six spellings
(fresh/portability/port/renewal/code change/code-change,
normalize.py:78-85); every Top-up variant resolves None and HOLDs at the
engine's GAP-S1h gate (engine.py:246-256). The comment at
normalize.py:73-77 reserved exactly this "until finance pins it in
writing" - THIS MAIL IS THE PIN. Because lookup is exact-key, never
substring, the "Super Top-up contains Top-up" trap is structurally
impossible - each spelling is its own entry; her "contains the word"
rule must be transposed into enumerated exact spellings read off the
real file, never built as a contains-rule.

Applying act (GATED, untaken): add the real closure spellings to
_TRANSACTION_MAP - Top-up variants -> FRESH; Super Top-up variants ->
RENEWAL IF the cell actually reads "Super Top-up" (if those rows'
Plan Type literally reads "Renewal" they already rate correctly today
and no entry is needed - which of the two the file does is the first
thing to check on arrival). normalize.py sits OUTSIDE the md5 freeze but
the FROZEN engine consumes this map on the money path, so new entries
are a seam-(a) money-behavior change: fresh sign-off + red-green tests
in the applying session.

Flag for the sign-off (consequences of her instruction, stated never
silent): (i) a health Top-up mapped FRESH becomes a canonical-FRESH
defeater of the partner's E7 50/50 renewal hold (payout_holds.py:213-216
- one Top-up releases that partner's whole renewal withholding);
(ii) a Super Top-up mapped RENEWAL becomes a 50/50-hold candidate
(payout_holds.py:201-206) and trips the legacy partner
renewal_hold_flag full hold where set (engine.py:260-262); (iii) the
gate exists because a code-change could hide behind an unreadable token
- mapping Top-up into a PAYING member asserts none does.

### 2. Life PPT 1-4 = PPT 5 slab, ALL months incl. July - CONFIRMED

Settles: the roadmap's "July applicability to confirm" caveat
(SPRINT_ROADMAP_POST_DOMAIN_REVIEW.md GRID-HOLD block) - now in writing
for July.

Platform today: the loaded July Life ppt_band has the DELIBERATE 1-4 gap
(PPT_5 = [5,5]; grid_parse_specs.py:296-321), so PPT 1-4 Life FRESH
policies HOLD at band derivation. FRESH-only: the renewal table's single
column keys no ppt_band (grid_parse_specs.py:328-331).

Applying act (GATED, untaken): a grid-DATA change, no engine edit -
widen PPT_5's lower bound to 1 (or add a second [1,4] interval labeled
PPT_5; same-label unions are legal, models.py:2148-2152) in the tracked
spec, archive the active July LIFE ppt_band BandScheme (persist_draft
LOUD-refuses a differing live scheme, grid_loader.py:818-843; NO archive
service exists yet - the applying sprint defines that audited act), then
re-load. add_alias CANNOT do this - BAND dimensions have no membership
table (grid_membership writes MembershipEntry rows only). Seam (a) +
seam (c) on the real table; the s62 Life bless evidence is superseded by
the re-load, so a fresh proof (grid_proof oracle) is owed in the same
act. Correct the stale Policy.ppt help_text (models.py:600-607 still
records the old "PPT 0-4 bin to the 0 band" position; models.py is over
the 1000-line script-edit rule) in the same act. Month scoping: a future
month's book re-load must carry the corrected bands or PPT 1-4 reverts
to HOLD.

### 3. Fire (SME) - decidable, encoding choice + a gate consequence

Settles: "Fire (Decline)" appears VERBATIM in the Plan Type column;
every other Fire policy is Preferred/Referred and reads "Fire
Insurance". Both target tokens exist (FIRE_PREFERRED_REFERRED /
FIRE_DECLINE, grid_parse_specs.py:462-463).

Two consequences to design around in the applying sprint:
- ENCODING CHOICE: the declared sme_sub_line_map's source_field is
  'segment' (grid_parse_specs.py:483-500) and match_attrs read ONLY
  product_attributes (rate_resolver.py:262) - but her discriminator
  lives in the typed plan_type field. Either author the table with
  source_field='plan_type' (legal - plan_type is in _POLICY_FIELDS -
  but then EVERY SME row must be Plan-Type-decidable), or map the
  physical Plan Type column into a product_attributes key so
  match_attrs can see it (a template-authoring decision). Unverified
  until the file: whether the segment column itself already
  distinguishes the two Fire rows (then plain 1:1 entries suffice).
- GATE CONSEQUENCE (verified first-hand): the GAP-S1h transaction gate
  is product-independent (engine.py:246-256). If an SME row's Plan Type
  cell reads "Fire Insurance" / "Fire (Decline)" - product descriptors,
  not transactions - the policy HOLDs at the gate before rate
  resolution ever runs. Her answers 1+5 use Plan Type for
  Top-up/Fresh/Renewal (health), answer 3 for product descriptors
  (SME): the column is polysemous by product line. How SME rows satisfy
  (or are routed around) the transaction gate is an applying-sprint
  design point, settled against real file values - never guessed.

### 4. CAR/EAR 500 Cr + CPM 10 Cr = Sum Insured - source confirmed, no consumer yet

Settles: the deciding figure is Policy.sum_insured, captured today
(typed Decimal, optional; ingestion.py:368, models.py:590-591).

NOT consumable yet: the SME block declares NO BAND dimension
(_SME_DIMENSIONS = sub_line/category/insurer only,
grid_parse_specs.py:482-515), match_attrs cannot express a range, and
the size splits are baked into distinct row tokens. Applying act needs a
spec re-declaration (a sum_insured BandScheme - the Health sa_band
precedent, grid_parse_specs.py:135-146) + the gated re-load, OR
finance's word that segments already distinguish size. Boundary gap to
pin with finance: the book rows read "SA < 500Cr" vs "SA > 500Cr" -
EXACTLY 500 Cr falls in neither (a band gap is an explicit HOLD); same
for whether "upto 10Cr" is inclusive (mirror of the Health exactly-10L
ruling). These four rows stay HELD for the July run - correct.

### 5. HDFC - ONE of three row axes answered (partial)

Settles: plan_name (product_attributes['plan_name'], captured from the
Master Payout 'Plan Name' column, ingestion.py:61) decides Optima Secure
vs not - the plan_family leg of the model's expected discriminator
triplet {plan_family, preferred, deductible} (models.py:2223-2238). The
Plan Type Fresh/Renewal half confirms the ALREADY-WIRED business_type
COLUMN axis (rate_resolver derives it from plan_type;
grid_parse_specs.py:87-92) - it is not a row discriminator.

STILL UNDECIDABLE - two of the five-row split's three axes: preferred
vs non-preferred (rows 16/17 vs 18/19/20) and deductible vs
non-deductible (18 vs 19/20). With only her answer, an Optima Secure
policy is still row 16 OR 19, a non-OS policy row 17 OR 18 OR 20 - so
NO complete pair set is authorable; partial pairs would manufacture
AMBIGUOUS/UNDECIDABLE holds or, written one-sidedly, silently wrong
money. Also: match_attrs has no negation, so "other than OS" needs
every real non-OS spelling enumerated exactly (byte-exact, type-strict
equality). HDFC health rows stay an expected hold family for the July
run; the preferred/deductible ask goes WITH the real held cases once
the file lands (real policies, not hypotheticals - the same route as
the SME cases list).

### 6. Life plan names - on the sheet, spellings will differ

Settles: plan name IS on the closure sheet; spellings will NOT exactly
match the grid - exactly the shape life_plan_alias was built for
(source_field plan_name; the 24 book tokens in
grid_parse_specs._LIFE_PLAN_ROWS; unmatched -> HOLD, then map).

Applying act (GATED, untaken): read the real spellings off the July
file -> add_alias pairs -> map_grid_names dry-run -> apply. Month-scoped
per table. Caveat: only Master-Payout-shaped uploads capture plan_name -
the Customer Report template maps NEITHER plan_name NOR type_of_policy
(seed_reference_data.py:44-54); which shape the real closure book rides
resolves on arrival.

### 7. Jewellers Block - recognisable, still cannot pay

Settles: named VERBATIM in the "Type of Policy" column ->
product_attributes['type_of_policy'] (captured today, ingestion.py:61 /
seed_reference_data.py:81).

Applying act: an sme_sub_line_map entry with
match_attrs={'type_of_policy': '<verbatim value>'} - the exact shape
tests_grid_membership.py:598-628 exercises. TWO caveats: (i) the
jewellers row's cells key the EXACT insurer dimension over book tokens
(IFFCO_TOKIO / ICICI_LOMBARD, grid_parse_specs.py:508-514) which a
canonical master name can never equal and no alias can bridge (EXACT
dims consult no membership table; pinned by
tests_grid_membership.py:630-650) - so a Jewellers policy still HOLDs
after the mapping until that dimension is re-worked, a separate act;
(ii) sibling discipline: if Jewellers rows share a segment value with a
plain mapping (e.g. Misc), ALL siblings of that source key need
match_attrs or the resolver AMBIGUATES both ways.

## Rollup

NOW AUTHORABLE for the July cycle (each its own gated act, real file
values in hand first): Top-up/Super Top-up map entries (seam-(a)
sign-off + red-green), the Life PPT band widen (seam (a)+(c), re-proof
owed), Fire routing (once the encoding choice is made), the Jewellers
recognition entry, Life plan aliases.

STILL HELD REGARDLESS (correct, by design): CAR/EAR + CPM size splits
(no consuming mechanism yet), the HDFC five-row split (two axes
unanswered), the GMC triple (GMC_GPA_GTLI vs TATA_AIG_GMC vs HDFC_GMC -
the insurer is a model field match_attrs cannot read), the remaining
SME segments (per-segment word owed - the numbered real-cases list goes
to Pooja once the closure file arrives, per the 2026-08-05 reply), all
MOTOR (Phase 2).

FOLLOW-UPS TO CARRY into the real-cases list (not a new mail now - the
file lands Mon/Tue and real cases beat hypotheticals): HDFC preferred /
deductible axes; exactly-500Cr and upto-10Cr-inclusive boundaries; the
E7 interaction flags from item 1; whether SME Plan Type values double as
transaction types anywhere.
