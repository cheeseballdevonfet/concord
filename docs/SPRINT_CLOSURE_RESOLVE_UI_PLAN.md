# Sprint plan - Closure resolve actions (the resolve-and-recheck loop's UI)

STATUS: DONE (session 60, 2026-08-03) - HISTORICAL record, not
instructions. All six tasks landed: the three capability flags
(RED->GREEN, per-role derivation test-pinned), the four client methods +
types, the rollup resolve actions (three modals on the RecordModals
recipe + the pure closureResolveLogic module + vitest), the explicit
Re-check act with outcome-toned flashes, browser-verified screenshots
(rollup actions / map picker / VERBATIM create-partner 400 / ok + warn
re-check flashes / viewer read-only), and the ship-live push. The
browser verify caught a REAL centered-modal click-theft (blur-grown
validation re-centered the modal mid-click) - fixed by submit-only
errors + a top-anchored modal; the E5 ledger modals share the old
recipe and are recorded as a follow-up. Full detail: WORKLOG s60.

PLANNING doc (executor brief). Written 2026-08-02 (session 59) immediately
after the master-onboarding backend sprint landed (commit ea58e68 - see the
WORKLOG s59 entry and docs/SPRINT_MASTER_ONBOARDING_PLAN.md, both DONE).
Tanish chose OPTION A the same day ("proceed with recommended steps"):
extend the Business Closure screen with the resolve actions, assembled from
existing production components - the LEGO rule, NO mockup round (this is an
extension of a shipped screen using shipped recipes, not a new screen; the
Mockup-Spec-Protocol stays the route for NEW screens). PLAN, not done -
`docs/WORKLOG.md` stays the live truth. One sprint per chat; this IS the
brief for the next chat.

READ FIRST: `docs/UX_PRINCIPLES.md` (the finish bar - mandatory before any
user-facing build) + `frontend/README.md` (orientation + conformance
tracker).

## 0. Drift stamp + first step (a plan is a CLAIM until re-verified)

Every file:line below was read first-hand on 2026-08-02 at HEAD `ea58e68`.
Code moves. FIRST executor step, before anything else:

```
git log --oneline -3
python scripts/preship.py --fast
```

Then re-open each cited symbol and confirm it still says what this brief
claims. If any anchor has moved, fix this brief before building against it.

## The one-line goal

Put the resolve actions NEXT TO the problem: on the Business Closure
screen's "names the masters do not recognise" rollup, an Operations user
can map a spelling to an existing master, create a missing master, and
re-check the batch - without leaving the screen, without a developer, and
with every refusal rendered verbatim and LOUD.

## Why this sprint, and why now

s59 built the four backend routes; none has a screen. The rollup
(`Closure.tsx:352-383`) already SHOWS exactly which spellings block which
rows - it just offers nothing to DO about them. When the client's Monday
mail brings the three money fields per partner, this screen is how Ops
turns that reply into onboarded partners and freed rows the same day.

## The seam boundary (READ FIRST - this is what keeps the sprint no-seam)

- **(a) BLESSED CALC LOGIC - not touched.** UI + one additive serializer
  change only. engine.py byte-identical; no new module imports it.
- **(b) EXTERNAL SENDS - not touched.** Nothing dispatches.
- **(c) REAL COMMISSION DATA - not touched.** Build and demo against
  seed_dev_data synthetic fixtures. Do NOT create real partners/insurers
  and do NOT load the client workbooks - the real-49 load is a SEPARATE,
  sign-off-gated step even though these screens would make it easy.

## Ground truth (verified 2026-08-02 at ea58e68)

| Fact | Where |
|---|---|
| The rollup panel (display-only today): per-name list + row counts, insurers + partners partitions | `frontend/src/screens/closure/Closure.tsx:352-383` (memo at `:179-194`) |
| The consolidate action + outcome-toned flash pattern to mirror | `Closure.tsx:133-153` (flash tone rule `:42-46`, s57) |
| `canConsolidate` gates on status+counts ONLY - this screen has NO client role mirror today | `Closure.tsx:205-206` |
| Backend routes (all s59, all tested): POST `/api/insurers/` create; POST `/api/insurers/<pk>/aliases/`; POST `/api/partners/` create; POST `/api/ingestion/batches/<pk>/revalidate/` | `backend/core/urls.py` (insurer-list / insurer-alias-add / partner-list / ingestion-revalidate) |
| Partner alias-map route (pre-existing U-5 - the rollup's map-to-existing-partner act reuses it) | POST `/api/partners/<pk>/aliases/`, `views.PartnerAliasView` |
| revalidate response = full batch detail + `revalidated` {changed, transitions, before_counts, after_counts} | `backend/core/views.py` IngestionRevalidateView; `ingestion.revalidate_batch` |
| Server gates (single sources; the UI MIRRORS, server enforces): `ingestion.CLOSURE_ROLES`+`can_close_business` (revalidate), `insurers.INSURER_EDIT_ROLES`+`can_edit_insurers`, `partners.PARTNER_EDIT_ROLES`+`can_edit_partners` | `backend/core/ingestion.py` / `insurers.py` / `partners.py` |
| NO client methods exist yet for the four new routes (verified by grep) | `frontend/src/api/client.ts` |
| Typed-input modal recipe (capture-phase focus trap, rupee input, confirm/cancel lock-in-flight) - the create-partner form's precedent | `frontend/src/screens/ledger/RecordModals.tsx` (E5, s52) |
| Insurer picker precedent (reads `api.getInsurers()`) | `frontend/src/screens/mis-mappings/MappingDrawer.tsx` (DR-1b) |
| Server error text is rendered VERBATIM (ApiError.message) - the backend's refusals are authored to be shown | `Closure.tsx:147-149` pattern; house rule |
| Ledger's `can_edit` server-sent-flag pattern (the role-mirror precedent to copy) | `backend/core/ledger.py` index() + `/api/ledger/` payload; `LedgerDrawer` "View only" note |

## Design decisions already made (do not re-litigate)

1. **No mockup round.** Tanish approved option A explicitly (2026-08-02).
   Assemble from: the rollup panel, `SegmentedFilter`, the RecordModals
   typed-input recipe, the MappingDrawer picker recipe, the vs/ur confirm
   recipe, outcome-toned flashes. Invent nothing new visually; Meadow
   tokens only.
2. **Explicit re-check, never automatic.** After a resolve act the user
   clicks "Re-check batch" (or is offered it in the success flash) - a
   human act, mirroring Consolidate. NO auto-revalidate on modal close:
   Ops may want to resolve five names first, then re-check once.
3. **Server-sent capability flags, not a client-side role list.** Add
   `can_revalidate` / `can_edit_insurers` / `can_edit_partners` to the
   batch-detail payload (IngestionBatchDetailSerializer, additive - the
   ledger `can_edit` pattern), derived by calling the imported gates.
   The UI hides/disables on the flags with a "view only"-style note;
   the server stays the enforcement point. Never redeclare a role tuple
   in TS.
4. **The refusal renders verbatim.** A create-partner 400 ("Missing
   required field(s): partner_type...") is the product speaking - show it
   in the modal, never soften or rewrite it. NO SILENT WRONG PAYOUT
   extends to presentation.

## Tasks (in order; each RED->GREEN where it has behavior)

### 1. Backend: capability flags on the batch detail (small, additive)

`IngestionBatchDetailSerializer` gains `can_revalidate` /
`can_edit_insurers` / `can_edit_partners`, computed from the request user
via the IMPORTED gates (serializer context carries the request; follow the
ledger index() precedent). Tests: flags derive per role (VIEWER all-false,
OPERATIONS true/true/true, etc.); payload shape pinned. No gate logic is
restated - each flag calls the single-source `can_*` function.

### 2. client.ts + types.ts

New methods: `createInsurer`, `addInsurerAlias`, `createPartner`,
`revalidateBatch`. New types: the create payloads, `RevalidateSummary`
(changed / transitions / before_counts / after_counts) and
`RevalidateResponse extends IngestionBatchDetail`; `IngestionBatchDetail`
gains the three flags. Keep the comments honest about what is gated.

### 3. The rollup actions (Closure.tsx + a new closureResolve module)

Per unresolved-INSURER name: two actions - "Map to existing..." (picker
modal over `api.getInsurers()`, MappingDrawer recipe; confirm shows
"spelling X -> insurer Y") and "Add as new insurer..." (confirm modal,
name prefilled with the raw spelling, editable). Per unresolved-PARTNER
name: "Map to existing..." (picker over `api.getPartners()` reusing the
U-5 alias route) and "Create partner..." (RecordModals-recipe form: name
prefilled; partner_type + tds_basis selects sourced from existing enums in
types.ts; gst_registered as an explicit two-state choice with NO default
preselected - the user must choose, mirroring the backend's refusal-first
posture; optional partner_code / state_code / gstin). Every modal: buttons
lock in flight, server 400 rendered verbatim inline, success = flash +
the name disappears from the rollup only after a re-check (see 4).
Extract any derived logic (action availability, payload assembly) into a
pure `closureResolveLogic.ts` + vitest - the mappingLogic/ledgerLogic
pattern.

### 4. The re-check act

A "Re-check batch" button on the rollup header (and offered in each
resolve-success flash), visible when `can_revalidate` and the batch is
VALIDATED; disabled-with-reason otherwise (CONSOLIDATED note mirrors the
existing consolidated-note style). On success: outcome-toned flash from
`revalidated` ("Freed N rows: HELD->VALID x3..." ok-toned; "Nothing
changed - the masters still do not know these names" warn-toned when
changed=0 and holds remain), then refresh the detail (the response IS the
refreshed detail - use it, do not refetch).

### 5. Verification (the browser-verification memory applies)

vitest for closureResolveLogic; typecheck + eslint; the django suite for
task 1; THEN render the screen headlessly (playwright-core recipe in the
browser-verification memory, finance/Finance123!) and screenshot: the
rollup with actions, one open modal, a post-recheck flash. Verify the
screens yourself before claiming done - the user wants to see corrected
screens.

### 6. Ship it live (the client is testing the hosted demo)

Tanish's directive 2026-08-02: the loop must be LIVE for client testing.
After the DoD is green and committed: `git push origin main` - Render
auto-deploys the connected repo (render.yaml, s42; the hosted instance
stays synthetic-only by construction: the start command reseeds
seed_dev_data). Verify the deploy actually landed (the SPA bundle hash at
https://concord-81gy.onrender.com changes / the new UI renders; free-tier
cold start can take a minute). A push that deploys our own synthetic demo
is infrastructure, not a seam-(b) send - but confirm nothing in the diff
dispatches anything before pushing, as always.

## Out of scope (later / gated)

- Loading the real 49 partners / ~30 insurers - seam (c), separate step,
  needs the Monday-mail answers AND explicit sign-off in that session.
- Bulk import; a dedicated onboarding screen (option B - only if this
  slice proves insufficient); any grid/bless work; E8.
- Editing an EXISTING partner's money fields (still no route ON PURPOSE -
  a partner_type change is a rate change; finance-gated).

## DoD

```
[ ] task-1 serializer flags RED->GREEN (paste the RED)
[ ] vitest green incl. new closureResolveLogic tests; typecheck + eslint clean
[ ] django suite green; engine.py zero-line diff; makemigrations --check clean
[ ] browser-verified screenshots of: rollup actions, create-partner modal
    with a verbatim server refusal, post-recheck outcome flash
[ ] VIEWER sees the rollup read-only (flags false -> no actions), server
    still 403s if forced
[ ] full python scripts/preship.py exit 0 - paste the summary
[ ] WORKLOG session entry + this doc stamped with the outcome
```
