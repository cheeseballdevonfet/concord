# Sprint plan - RUN-SITE: the production calc run + the name->grid-token mapping data

> STATUS: EXECUTED session 64 (2026-08-04) - S-0..S-6 all landed, NO seam
> crossed; the three GATED acts in section 4 remain UNTAKEN (they need
> Tanish's sign-off, and act 3 additionally needs a real consolidated
> closure book, which does not exist yet). See the WORKLOG s64 entry for the
> evidence. Sections below are the executor brief as written + verified.
>
> Originally: PLAN (authored session 64, 2026-08-04, off the roadmap READY QUEUE
> row 4 - `docs/SPRINT_ROADMAP_POST_DOMAIN_REVIEW.md:25`; adversarially
> verified the same session - 4 refuters, 5 MAJOR + 8 MINOR findings all
> applied, load-bearing citations re-checked first-hand). Executor brief for
> the production calculation run: engine.record_commission over consolidated
> policies + the DR-2 calc-run audit + a Finance/Admin trigger surface + the
> canonical-name -> grid-token mapping MECHANISM and (gated) DATA the s62
> BLESS scoped out. One sprint per chat. Read WORKLOG section 0 + the newest
> session entry + `git log -3` FIRST. File:line refs verified 2026-08-04 at
> HEAD daf0878 - re-verify at session start.

## 0. Seam posture (state it at session start, then hold it)

- The BUILD crosses NO seam. engine.py is NEVER edited - as POLICY, not as
  machine enforcement: the freeze pin (`scripts/freeze_region.py:80-114`)
  finds its anchors by CONTENT and hashes ONLY the span between
  "PAISE = Decimal('0.01')" (line 75) and `def record_commission(` (line
  364, included) - an edit BELOW the span (record_commission's body,
  365-389) or above it would NOT trip the gate. So the rule is discipline:
  zero edits to engine.py, full stop, and S-4 adds an import-surface test
  (calc_runs may import engine.record_commission and nothing else from
  engine). The run service is a NEW module that CALLS record_commission.
  All build tests are synthetic fixtures on the test DB.
- STANDING CAUTION (recon find): `rate_resolver.py` and ALL grid/membership
  DATA are NOT hash-pinned (REGIONS holds exactly one engine.py entry;
  WHOLE_FILE_TRIPWIRES is empty) - a resolver edit or a membership row
  changes blessed-path outcomes with freeze GREEN. This sprint's rule:
  ZERO edits to `rate_resolver.py` and `engine.py`. The mapping rides pure
  DATA plus loader/service/command code.
- THREE GATED ACTS are PREPARED but NOT EXECUTED without Tanish's explicit
  in-session sign-off (roadmap gates column: "seam (a) adjacent + seam (c)");
  they are ORDERED - see section 4:
  (i)  the July RE-LOAD under the corrected spec (archive + grid_load_books
       + grid_activate, the s62 round-2 route) - the ONLY path that flips
       the real SME dimension row (persist_draft is the sole RateDimension
       writer and only grid_load_books calls it; RateDimension rows are
       global per (product, name), so the flip changes live resolution at
       persist time) - real rate-steering on the blessed grids;
  (ii) `map_grid_names --list` (a read of the real tables) then `--apply` -
       real mapping pairs onto the blessed July tables;
  (iii) the first real `run_cycle` - the first real figures. Impossible
       today regardless: no real closure book has been consolidated
       (Pooja's July-cycle test is still future, roadmap:27-41).
- The hosted demo is untouched. The BLESS key-collision guard stands.
- S-5's browser-verify NEVER serves the real `backend/db.sqlite3` (it holds
  the REAL July grids + REAL 72-partner master since s62/s63 - a UI-driven
  run there would BE gated act (iii)). See the S-5 environment guard.

## 1. What exists / what is missing (pinned facts - do not re-derive)

- `engine.record_commission(policy)` exists (engine.py:364-389): bare
  `update_or_create(policy=policy, defaults=...)` rewriting status + all
  money + provenance, NOT current_step / payout_batch / incoming_commission.
  Its ONLY non-test caller is seed_dev_data.py:481. No calc-run service,
  model, command, or endpoint exists anywhere (grep: only ReconciliationRun).
- THE RE-RUN HAZARD (drives S-4's guards): a bare re-run CLOBBERS -
  an APPROVED record flips back to CALCULATED/HOLD with its signed-off money
  rewritten (re-enqueueable from scratch, approvals.py:208-215 would accept
  it); a REJECTED record is resurrected; a mid-chain record's audited EDIT
  override (approvals.py:312-315) is silently overwritten, and a
  CALCULATED->HOLD flip strands current_step (decide then refuses,
  approvals.py:268-271); a payout-batch member's money changes under footed
  batch totals (invoices.py:757-772); a record already reconciled has its
  outgoing figure changed under the ReconciliationItem that snapshotted it
  (outgoing_commission set in _reconcile_one's result dicts,
  recon.py:404-417, persisted at 501-502).
- Cycle scope: Policy has NO cycle field; membership rides
  `policy.ingestion_batch.cycle_month` (payouts.scope_for_cycle,
  payouts.py:236-247). Fixture/manual policies with NULL ingestion_batch are
  outside every cycle scope BY DESIGN - the run inherits that.
  ingestion.consolidate_batch (ingestion.py:809-879) is the only production
  Policy writer.
- Approval entry: `approvals.enqueue` (approvals.py:195-228) refuses
  non-CALCULATED / double-enqueue; actor=None is system-exempt. The run
  does NOT auto-enqueue (decision, S-4).
- DR-2 requirement (verbatim): audit.py:50-52 "when the calc-run
  orchestration lands, its audit write is a REQUIREMENT of that build."
- AUDIT-CHAIN DRIFT (S-1 closes it; arithmetic re-verified EXACTLY by the
  refuter pass - 51 backend writer actions vs 47 union members, the diff is
  precisely these four): RATE_DIMENSION_SOURCE_CHANGED (grid_loader.py:737),
  BAND_SCHEME_CREATED (:840), RATE_GRID_VERSION_ARCHIVED (:921),
  RATE_GRID_VERSION_ACTIVATED (:930) - absent from types.ts AuditAction
  (types.ts:537-561), auditActionMeta KNOWN, the BROADENED test list, and
  the audit.py SCOPE docstring. audit.py:23-25 still claims grid ACTIVATION
  "does not exist yet" - stale since s62.
- THE MAPPING GAP, per family (verified first-hand in grid_parse_specs.py;
  the resolver matches str(policy value) BYTE-EXACT against
  MembershipEntry.source_key - rate_resolver.py:261-265 - and the loader
  stored the books' own short spellings as source_keys):
  - HEALTH `rate_row`: MEMBERSHIP over table `health_rate_row`,
    source_field `insurer` (specs:80-86, 183-190). Policy.insurer carries
    the master CANONICAL name (ingestion.py:830-834; models.py:553-559,577)
    which never equals book spellings like the B-column labels (specs:57-67).
    FIX = new MembershipEntry rows source_key=canonical name -> existing
    ROW_* member_value; zero resolve-time code. EXCLUSION: the FOUR
    loadable ROW_HDFC_* variant rows + ROW_PA + ROW_HDFC_NONPREF_DEDUCT
    are NOT canonical-name-mappable - the book distinguishes HDFC variants
    by plan/preferred/deductible, never by insurer name, the loaded table
    has NO HDFC entries (specs:183-190 lists B7-B29 without B16-B20), and
    the master carries ONE HDFC canonical - a name-only pair would steer
    every HDFC health policy to one arbitrary variant row's rate. Those
    rows wait on the discriminator answers (section 5 ask; scope-out
    section 6). SBI/NI/United pairs ARE authorable (their hold stays BAND
    on the never-loaded age_sa_band scheme - correct, fail-safe).
  - TRAVEL `insurer_allowed`: REQUIRED MEMBERSHIP over
    `travel_insurer_allowlist` -> 'ALLOWED' (specs:198-224). Same fix.
    NEVER map an insurer the book's C6 list does not carry - the allowlist
    exists to refuse them (specs:199-203).
  - LIFE `life_plan_key`: MEMBERSHIP over `life_plan_alias`, source_field
    `plan_name` = product_attributes['plan_name'] (specs:265-276, 333-338).
    Real plan spellings are unbounded ops data arriving with real Life
    books - S-2 lands the mechanism; NO pairs are guessable now.
  - SME `sub_line`: EXACT over product_attributes['sme_sub_line'] which
    NOTHING writes (specs:482-490). DESIGN DEPARTURE, recorded: the spec
    comment and RATE_GRID_MODEL_DESIGN.md:331 envisioned an INGESTION-time
    segment normaliser WRITING that attribute; this brief instead
    re-declares the dim MEMBERSHIP over a NEW platform-authored table
    (source_field `segment`, S-3) - resolve-time versioned DATA. Rationale:
    zero resolver code, the mapping stays live-versioned instead of frozen
    into consolidated rows (re-mappable without re-consolidation), and the
    resolver already treats versioned tables as authoritative over stale
    attrs (rate_resolver.py:424-450). The departure is deliberate; note it
    in the WORKLOG entry.
  - SME `category`: SCOPE over `sme_insurer_category` (specs:491-494) -
    canonical-name alias entries, same mechanism as health (verified: a
    SCOPE alias resolves via the group token at group weight; no
    concrete-token collision with the CAT_A/CAT_B universe).
  - SME jewellers `insurer` EXACT dim (specs:495-501): SCOPED OUT
    (section 6) - jewellers-block policies HOLD, fail-safe; the jewellers
    cells DID load (GRID_DRYRUN_LINT_2026-08-03.md:195-196) but other SME
    rows are unaffected once sub_line derives (a derivable sub_line
    mismatches the jewellers cell definitively - rate_resolver.py:561-563).
- Alias legality: MembershipEntry supports many source_keys -> one
  member_value AND same-source_key siblings discriminated by match_attrs
  (uniqueness is (table, entry_signature) where the signature includes the
  attrs JSON - models.py:2100-2154; the model docstring's HDFC triplet IS
  this shape). The ONLY writer today is grid_loader.persist_draft
  (get_or_create per entry; existing rows survive a re-load,
  grid_loader.py:742-785; nothing deletes entries on activate). Tables are
  per (product, name, effective_month): aliases DO NOT auto-carry into a
  new month's table (rate_resolver.py:185-187 picks one latest table).
  Month-carry is an OPERATING RULE this sprint (re-run the command per
  month), not a loader feature.
- LOADER GAP (S-3 depends): persist_draft updates an existing dimension's
  token_vocabulary and source_ref (audited) but has NO match_kind update
  branch (grid_loader.py:701-740) - the SME re-declaration needs one,
  audited, RED-first.
- Surface: Master Payout's toolbar action cluster `mp-toolbar-actions`
  (MasterPayout.tsx:230-244) and its empty state whose copy ALREADY says
  "then calculate" with no affordance (MasterPayout.tsx:195-217; the empty
  state is an early return BEFORE the toolbar - the run modal must live at
  the component top level so both branches can open it, which the refuter
  pass confirmed workable). /api/payouts/ sends NO capability flag today
  (views.py:729-733; adding one breaks no consumer - client.ts:176 +
  MasterPayout.tsx:24 only); the ledger `can_edit` pattern is the template
  (ledger.py:358-363 stub + views.py:1833-1837 fill + Ledger.tsx:176
  mirror). Gated-POST template: InvoiceGenerateView (views.py:1262-1284;
  deny-before-write 403, cycle via query param + _parse_month, service owns
  atomic+audit). Confirm-modal recipe: Users ConfirmDialog
  (Users.tsx:194-278) / VendorSync CommitConfirm (VendorSync.tsx:557-599).
  MOCKUP GATE: this is an in-place addition assembled from production
  components on an existing screen - the DR-1a precedent (WORKLOG s35
  "small in-place additions, NO new screen") applies; record the judgment
  in the session and offer Tanish the call. No new screen is built.

## 2. Slices (S-1..S-5 each RED->GREEN, full preship, its own commit)

### S-0 - pin today's HOLD behavior (GREEN-at-birth pins, NOT a RED)

Synthetic tests (new `tests_calc_runs.py` or extend tests_rate_resolver)
mirroring the REAL shapes with FAKE names: a policy whose insurer is a
"canonical" spelling while the membership entry carries a "book" spelling
-> assert the exact ResolveHoldCategory + reason per family (HEALTH/LIFE
blocked-cell MEMBERSHIP hold, TRAVEL required-dim MEMBERSHIP hold, SME
DIMENSION/MEMBERSHIP hold). These tests PASS from birth ON PURPOSE - they
are executable pins of the gap, not a RED (the RED->GREEN contract applies
to S-1..S-5; the evidence for S-0 is the pin run pasted). S-2/S-3 add the
alias rows in-fixture and flip the same policies to RESOLVED. No real
names, no real rates.

### S-1 - close the s62 audit-chain drift (independent, do it first)

RED: extend the auditActionMeta coverage test's BROADENED list + a backend
assertion enumerating grid_loader's audit strings. GREEN: add the four
actions to types.ts AuditAction (47 -> 51), auditActionMeta KNOWN (the
Record type makes a missing entry a compile error), the BROADENED test
list, and the audit.py SCOPE docstring; REWRITE the stale audit.py:23-25
sentence (activation EXISTS since s62, audited). No behavior change.
Case check (refuter-verified): DATA-family actions are UPPERCASE,
service/workflow actions lowercase - the four join the UPPERCASE family;
the meta test constrains LABELS, not codes.

### S-2 - the membership alias mechanism + command

New `backend/core/grid_membership.py` (engine-free; imports models only):
- `add_alias(product, table_name, source_key, member_value, actor=None,
  note='', match_attrs=None, as_of=<month>)` -> targets the latest active
  MembershipTable (product, name, effective_month<=as_of). @transaction.atomic.
  LOUD refusals, never guessed: no active table; blank inputs; source_key
  equal to ANY member_value in the table (the scope vocabulary-collision
  refusal, rate_resolver.py:354-362 + lint_membership_disjoint discipline,
  grid_loader.py:448-476); an entry with the SAME (source_key, match_attrs)
  signature and a DIFFERENT member_value (the entry_signature twin); a
  PLAIN (attrs-empty) entry beside an existing plain entry for the same
  source_key with a different member_value (guaranteed resolver
  AMBIGUOUS). EXPLICITLY LEGAL: same source_key with different
  member_values discriminated by match_attrs - the models.py HDFC-triplet
  shape; the command's dry-run WARNS that an attr-discriminated sibling
  flips attr-MISSING policies to UNDECIDABLE holds (fail-safe by design,
  rate_resolver.py:267-291 - surface it, never hide it).
  member_value MUST be in the token_vocabulary of the active
  RateDimension(s) whose source_ref names this table; if no dim carries a
  vocab, it must equal an EXISTING member_value in the table; neither ->
  refuse (an alias points at an existing token, never mints one). NOTE the
  ordering dependency this creates on the real DB: sme_sub_line_map
  entries are only addable AFTER gated act (i) flips the dim (until then
  no dim's source_ref names that table) - by construction, correct.
  Identical existing pair -> idempotent no-op (reported, not an error).
  Audit: NEW action `MEMBERSHIP_ALIAS_ADDED` (distinct from the loader's
  MEMBERSHIP_ENTRY_CREATED so book-loaded vs platform-mapped provenance is
  distinguishable), after_values incl. table/month/source_key/member_value/
  match_attrs/note. Full-chain registration (types.ts union -> 52, KNOWN,
  BROADENED, audit.py SCOPE Configuration Changes bullet).
- `create_mapping_table(product, name, source_field, effective_month,
  actor=None, note='')` for platform-authored tables (S-3's
  sme_sub_line_map): refuses an existing (product,name,month) live table or
  a blank/illegal source_field; audits via the existing
  MEMBERSHIP_TABLE_CREATED action (it IS one).
- Command `map_grid_names` (assign_partner_slabs mold,
  assign_partner_slabs.py:40-56): DRY-RUN DEFAULT printing per-pair
  would-add / idempotent-skip / refusal / undecidable-sibling WARN,
  `--apply`, `--actor` (resolved to a User, else CommandError), `--note`
  (sign-off reference), `--month`. Pairs come from the DECLARATIVE tracked
  module `backend/core/grid_name_maps.py` (S-3). Also `--list <product>`:
  prints the active tables' entries (source_key -> member_value) so the
  gated session can author the remaining pairs against what the July load
  actually stored - running --list against the REAL DB is part of gated
  act (ii).
Tests: the refusal matrix incl. the legal-discriminator case; vocab
validation; idempotency; month targeting; the S-0 synthetic holds flip to
RESOLVED after add_alias; audit rows asserted; module import surface
(models only). Frontend suite + typecheck run this slice (types.ts edit).

### S-3 - the SME mechanism + the July pair data module

- Spec change (grid_parse_specs.py): `sub_line` -> match_kind MEMBERSHIP,
  source_ref `sme_sub_line_map` (vocab unchanged - the cells' tokens stay
  valid; the dim row is global per (product,name) so the REAL flip happens
  only at gated act (i)'s re-load, never from this slice's code/tests).
  RED first: a test re-persisting the SME spec block against an existing
  EXACT dim row proves persist_draft leaves match_kind stale; then add the
  audited match_kind update branch to persist_draft (peer of the
  source_ref branch, grid_loader.py:728-740; action
  RATE_DIMENSION_KIND_CHANGED, full-chain -> union 53) and go GREEN.
- `grid_name_maps.py`: the tracked declarative pairs, ONLY what tracked
  sources support: HEALTH canonical-name -> ROW_* pairs derived from the
  spec's B-column labels (specs:57-67) x seed_reference_data.INSURERS
  canonical names, each pair commented with its book-label provenance,
  EXCLUDING every HDFC row and ROW_PA (section 1 exclusion - the
  discriminators are a section-5 ask; a name-only HDFC pair would be
  silently wrong money). Travel / SME-category / Life / SME sub-line
  entries are NOT authorable from tracked sources - the module declares
  them as named TODO blocks with WHO supplies them (sections 4-5). NO real
  partner data, NO rates - insurer canonical names are already tracked in
  seed_reference_data.py.
- Synthetic end-to-end SME test: create the mapping table + entries
  (incl. one match_attrs discriminator case, e.g. the CAR/EAR size split)
  -> a segment-bearing SME policy resolves via resolve_rate; a
  jewellers-sub_line policy still HOLDs (scope-out pinned as a test).
  Frontend suite + typecheck run this slice (types.ts edit).

### S-4 - the run service + API + audit (the DR-2 closure)

New `backend/core/calc_runs.py` (imports engine.record_commission and
NOTHING else from engine - pinned by an import-surface test):
- `CALC_RUN_ROLES = (Role.FINANCE, Role.ADMIN)` + `can_run_calc(user)` -
  the single source; joins the CLAUDE.md role-gate list, users.py
  _capabilities ('calc_run' row over the imported tuple, users.py:73-162)
  + the tests_api_users checks dict + a per-feature matrix test.
- `run_cycle(cycle_month, actor, note='') -> summary`. CONCURRENCY DESIGN
  (refuter MAJOR applied): NOT one whole-cycle transaction. Per policy:
  open a SHORT @transaction.atomic, `select_for_update` the
  CommissionRecord row (create-path needs no lock - the OneToOne unique
  constraint makes a losing race an IntegrityError to catch and re-read),
  RE-CHECK ALL GUARDS INSIDE THE LOCK, then engine.record_commission -
  guards are enforced at WRITE time, not classification time, so a
  concurrent enqueue/decide/generate_batch commit between scan and write
  can never be clobbered (approvals.decide is itself atomic,
  approvals.py:235; SQLite's single-writer makes the race theoretical
  locally - Postgres prod is the design target). A mid-run crash leaves
  completed policies computed (each atomic, idempotent re-run completes
  the remainder); the summary + audit row are written at the end in their
  own atomic block and reflect what ACTUALLY happened.
  - cycle_month first-of-month LOUD (models.require_first_of_month,
    models.py:1664-1673).
  - Scope: Policy.objects.filter(ingestion_batch__cycle_month=cycle_month)
    (the payouts.scope_for_cycle path; NULL-batch fixtures excluded by
    design), stable order, select_related commission_record.
  - PER-POLICY GUARDS - SKIP, never touch, each with a counted reason:
    status APPROVED; status REJECTED; current_step != '' (in-chain);
    payout_batch_id not NULL (batched); recon EVIDENCE that a human
    verified or acted on - any ReconciliationItem MATCHED, or any released
    hold (released_at set). Records whose only recon items are
    MISMATCH/NOT_FOUND/PENDING and unreleased ARE recomputed and counted
    `recon_stale` in the summary (the flash + command output urge
    re-running reconciliation - the items now describe superseded
    figures). RATIONALE (refuter finding applied): reconcile_run creates
    an item for EVERY scoped record incl. NOT_FOUND (recon.py:459-465,
    501-502) and re-recon only recreates them - a blanket any-item skip
    would be a one-way ratchet forbidding the exact
    fix-mapping -> recompute -> re-reconcile loop this sprint enables;
    matched/released evidence must never silently change, unmatched
    evidence is superseded LOUDLY.
  - SAFE SET (recomputed): no CommissionRecord yet, or status in
    (CALCULATED, HOLD) with blank step + NULL batch + no matched/released
    recon evidence.
  - Summary: cycle, scope count, computed {calculated, hold}, transitions
    {new, calculated->hold, hold->calculated, unchanged}, skipped {reason:
    count} + capped id list per reason, recon_stale count. Totals summed
    in PYTHON.
  - ONE AuditLog row (the DR-2 write): action `calc_run_executed`,
    entity_type 'CommissionCycle', entity_id 'YYYY-MM' (CharFields,
    models.py:1272-1273; the audit screen's facets are dynamic and
    non-record entities render as plain text - precedent-safe),
    before_values = pre-run status counts, after_values = the summary +
    note; actor required at the API, None allowed from the command.
    Full-chain -> union 54. REWRITE audit.py:50-52: the requirement is
    now MET, name the action.
  - NO auto-enqueue (submission stays the human Approvals act - enqueue's
    system exemption deliberately unused; seed_dev_data's auto-advance is
    demo fixture behavior, not policy). NO new NotificationKind (section 6).
- View `PayoutRunView` POST `/api/payouts/run/?cycle=YYYY-MM`
  (InvoiceGenerateView mold; 'run' cannot collide with payouts/<int:pk>/):
  deny-before-write 403 via can_run_calc; bad/missing cycle or service
  ValueError -> LOUD 400; returns the summary. PayoutListView payload
  gains `can_run_calc` (ledger fill pattern, views.py:1833-1837). urls.py
  route beside the payouts routes.
- Command `run_calc_cycle --cycle YYYY-MM [--apply] [--actor] [--note]`:
  dry-run DEFAULT lists scope + guard classification WITHOUT calling the
  engine (all guards are pure record state - verified; it previews WHO
  would compute, never figures); --apply runs run_cycle.
Tests (tests_calc_runs.py): every guard skips + counts (an APPROVED, a
REJECTED, an in-chain, a batched, a MATCHED-reconciled, a released-hold
record - assert byte-identical after the run); a MISMATCH-reconciled
record IS recomputed + recon_stale counted; safe set recomputes;
hold->calculated flip counted; write-time guard re-check (simulate the
race: enqueue between scan and write inside the test where feasible, else
unit-test the locked re-check path directly); audit row shape;
first-of-month refusal; role gate 403 + anon 401 + VIEWER 403 with
NOTHING written; matrix row; API summary; command dry-run writes nothing;
import-surface test. Frontend suite + typecheck run this slice (types.ts
edit).

### S-5 - the Master Payout in-place trigger (LEGO, no new screen)

- Toolbar: a `Run calculation` button in mp-toolbar-actions, rendered only
  when `can_run_calc` (server-sent; UI mirrors, never rederives). Confirm
  modal (Users ConfirmDialog recipe) lives at component top level so the
  empty state (early return, MasterPayout.tsx:195-217) can open it too:
  cycle readout + current counts line + the sentence "Computes referral
  figures for every policy in <cycle>. Approved, in-chain, batched and
  verified-reconciled records are never touched." Both buttons lock in
  flight.
- Outcome flash: pure helper `frontend/src/screens/master-payout/
  runLogic.ts` + runLogic.test.ts (the xLogic mold): summary -> one
  sentence incl. LOUD skip reasons + a recon_stale re-reconcile prompt; a
  nonzero hold count renders amber, never buried. REFETCH CAUTION (refuter
  find): the reloadTick effect NULLs data (full-screen loading return,
  MasterPayout.tsx:49-75, 185-193) and clears bulkMsg (line 55) - the run
  flash must either be EXEMPT from that effect's reset list or the
  refetch must be in-place (vendor-sync mold, VendorSync.tsx:231-249);
  do not lose the outcome to the reload blank.
- types.ts: PayoutListResponse.can_run_calc + CalcRunSummary + the
  AuditAction additions (already landed slice-by-slice).
- ENVIRONMENT GUARD (refuter MAJOR applied): browser-verify runs against a
  THROWAWAY sqlite - a scratch DB file (settings/env override, executor's
  choice) migrated + seeded ONLY by seed_dev_data synthetic fixtures; the
  REAL backend/db.sqlite3 is NEVER served during S-5 (a UI run against it
  would be gated act (iii) without sign-off). Verify per the standing
  headless method (finance login; wait out the BrandSplash; screenshot
  toolbar + modal + outcome + a VIEWER login - seeded viewer exists,
  seed_dev_data.py:46 - showing NO button). The s63 lesson: Write the
  driver file outright. Frontend suite + typecheck run this slice.

### S-6 - wrap

WORKLOG session entry (incl. the SME design-departure note); roadmap row 4
status flip; CLAUDE.md codebase-map rows for calc_runs.py /
grid_membership.py / grid_name_maps.py + the calc_run role gate joins the
full-chain list; docs/UI_STRUCTURE.md Master Payout section gains the run
action/modal/flash/empty-state (per the s43 precedent);
frontend/README.md conformance tracker updated; DEFINITION_OF_DONE per
task; full preship; temp files deleted; commits through the hook.

## 3. Ordering + independence

S-0 -> S-1 -> S-2 -> S-3 -> S-4 -> S-5 -> S-6. S-1 is independent (do
first, keeps later unions clean). S-4 does not depend on S-2/S-3 (a run
over unmapped policies produces HOLDs - correct and demonstrable), but
building mapping first makes the synthetic end-to-end (map -> run ->
CALCULATED) provable in S-4's tests.

## 4. The gated acts (PREPARED THIS SPRINT, EXECUTED ONLY ON SIGN-OFF, IN ORDER)

> STATUS 2026-08-04 (post-sprint, Tanish's explicit go): act (2) is
> PARTLY EXECUTED - the six tracked HEALTH canonical-name pairs are
> applied to the real July table (6 MEMBERSHIP_ALIAS_ADDED rows, actor
> `finance`, note "s64 gated act 2 - Tanish sign-off 2026-08-04");
> everything the pairs deliberately exclude still HOLDs. Acts (1) and (3)
> remain UNTAKEN - (1) is deliberately HELD until finance answers the SME
> segment question so the re-load + re-proof happens once rather than
> twice; (3) additionally waits on a real consolidated closure book.

1. JULY RE-LOAD under the corrected spec: archive the active July versions
   + `grid_load_books` + `grid_activate` (the s62 round-2 route, which the
   s62 session ran under its seam sign-off). This applies the SME
   dimension flip (match_kind/source_ref) to the real DB - without it the
   real SME dim keeps reading the never-written attr and NO sme_sub_line
   data can even be entered (S-2's vocab rule finds no dim naming the
   table). Seam (a)-adjacent + (c).
2. `map_grid_names --list` against the real DB, author the remaining July
   pairs (travel allowlist spellings, sme_insurer_category, any health
   cluster members present in the master), create sme_sub_line_map +
   entries once finance supplies the segment table, then
   `map_grid_names --apply --actor <user> --note <sign-off ref>`.
   PARTLY DONE 2026-08-04: `--list` read the five in-force tables
   (health_rate_row 22 entries, life_plan_alias 24, motor_insurer_category
   15, sme_insurer_category 16, travel_insurer_allowlist 8) and the six
   declared HEALTH pairs applied whole (dry-run 0 refused -> `--apply`;
   health_rate_row 22 -> 28 entries; re-run reports 6 already present, so
   the command is idempotent). The ICICI pair's REVIEW-BEFORE-APPLY flag
   was cleared first-hand against the master: exactly ONE active ICICI
   entity exists (ICICI Lombard; no ICICI Prudential general row), so the
   book's "ICICI" row is unambiguous within the master. A read-only
   resolver probe (unsaved Policy objects, no rows written) then showed
   each of the six canonical names resolving to its intended row against
   the real July HEALTH grid, while HDFC ERGO and a made-up insurer both
   still HOLD [MEMBERSHIP] - the exclusions hold, nothing is guessed.
   STILL OWED: the travel allowlist / sme_insurer_category / Life
   spellings pairs and sme_sub_line_map, all awaiting section-5 answers.
3. The first real `run_cycle` - waits for BOTH the sign-off AND a real
   consolidated closure book (none exists yet). Expectation notes for that
   day live in the roadmap (SAAS slab line; E7 50/50 health renewal not
   yet built - July HEALTH shows 100%; hosted demo needs its synthetic
   grids archived first).

## 5. What finance/ops still owe (asks to queue, not blockers to the build)

- The SME segment -> sub-line table (incl. Fire preferred-vs-decline and
  CAR/CPM size splits - segment alone cannot decide; match_attrs
  discriminators or their explicit word that a segment value maps 1:1).
- The HEALTH HDFC discriminators - which policy attributes distinguish
  Optima-Secure vs other-than-OS vs preferred vs non-preferred vs
  deductible (FIVE variant rows incl. ROW_PA share one canonical insurer
  name); until answered ALL HDFC health rows stay unreachable, fail-safe.
- Real Life plan_name spellings (arrive with the first real Life book; the
  alias route then absorbs them per-name).
- The jewellers-block insurer spellings mapping (scoped out, section 6).

## 6. Scoped OUT (deliberate, documented)

- HEALTH ROW_PA + ALL ROW_HDFC_* rows - unreachable pending the
  discriminator answers (section 5); a name-only pair would be silently
  wrong money. Those policies HOLD loudly.
- SME jewellers `insurer` EXACT dim mapping - jewellers-block policies
  HOLD loudly; other SME rows unaffected once sub_line derives.
- Auto-carry of alias entries into a NEW month's membership tables - the
  command is re-run per month (operating rule); a loader carry feature is
  a future slice.
- A calc-run NotificationKind (full-chain add deferred; the audit row is
  the DR-2 requirement and the payout screen shows the result instantly).
- Auto-enqueue into approvals; any run history MODEL (the audit rows ARE
  the run history; the /audit screen filters them dynamically,
  audit.py:53-54).
- The M2 legacy-grid preview screen's insurer-string join (grids.py) - the
  D2 mapping does not serve it; its D2 migration stays a future slice.
- Any hosted-demo act.

## 7. Evidence protocol

Every slice: paste the pin/RED run and the GREEN run (S-0 is pins-only by
design, say so in the evidence), `python scripts/preship.py` (full, exit 0)
before each commit, `makemigrations --check` clean (no model change is
planned - S-2/S-3 are data + service code; a migration appears ONLY if a
helptext/constraint edit proves necessary), and frontend `npm run test` +
`npm run typecheck` for EVERY slice that touches frontend files
(S-1, S-2, S-3, S-4, S-5 - preship has no frontend gate, so these are
explicit per-slice steps). Subagent output is a CLAIM - re-verify per the
vet protocol. No real partner name, GSTIN, or rate in any tracked file,
test, or log line of this sprint.
