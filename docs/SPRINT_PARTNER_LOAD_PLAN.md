# Sprint plan - PARTNER LOAD: the real 72-partner master + segments + demo unblock (seam (c))

> STATUS: DONE session 63 (2026-08-03, executed under Tanish's session
> green-flag covering seam (c) AND the explicit SAAS slab line) - HISTORICAL.
> S-0..S-3 landed: segments->TRAVEL (d7105d6), the gstin full-chain carry +
> GSTIN-prefix state decode + stage_subbroker_excel (3496e9e; corrected
> 824be66 - the sheet's GSTIN column carries a literal 'Yes' flag-echo on 6
> rows, so a non-15-char gstin is NEVER stored, left off-record + NOTED),
> assign_partner_slabs (d6c3e74). ACTS on the LOCAL dev DB: 72 staged (all
> NEW, 0 errors), committed via the finance-gated /vendor-sync surface (72
> vendor_partner_created audits, 51 GSTINs + 51 GSTIN-decoded states), slabs
> applied 56xTYPE_1 + 16xTYPE_2 (audited, effective 2026-07-01). REMAINING:
> S-4 aliases (human per-name) + S-5 hosted-demo acts (separate seam-(c)
> call - hosted instance untouched). See the s63 WORKLOG entry.
>
> (Original brief below, authored session 61 off Pooja's answer mail -
> `correspondence/2026-08-03-monday-mail-answers-RECEIVED.md`. It was the
> executor brief for loading BeyondSure's REAL partner master plus the two
> code slices that, with the insurer aliases, let Pooja's real book process
> end to end.)
>
> Every file:line below was verified 2026-08-03 at HEAD 3220c78 (s61
> research + first-hand re-checks); re-verify at session start - a plan is
> a CLAIM until re-verified.

## 0. Source data + authority

- THE SHEET: `client_data/Sub_Brokers_List_23-07-2026_1784794714 (1) (1).xlsx`
  (protected drop, read-only; attached to Pooja's 2026-08-03 mail). 72 data
  rows; the three NEW columns verified populated 72/72 with clean binary
  vocab: `GST Registered` ('GST Registered' 57 / 'Non-GST' 15),
  `'Status for TDS  '` (TRAILING SPACES in the header - 'Organisation' 63 /
  'Individual' 9), `Partner Type` ('Regular' 56 / 'SAAS' 16). GSTIN column
  is consistent with the flag (blank <=> Non-GST). Also present: Organization
  Name, Short Code, Email ID of Partner, Sales Manager, GSTIN, PAN/CIN/bank
  columns (no Partner-model home; sensitive - never committed), and NO State
  column ('Status' is an active flag, not a state; header verified
  first-hand s61 - the intake log's "identity + state" phrase was MY error,
  corrected s61 with a dated note; state rides the API or the GSTIN,
  see S-1). Executor: re-probe the header row FIRST anyway (a plan is a
  CLAIM).
- AUTHORITY: the 2026-08-03 answer mail (partner fields explicit; API
  nomenclature the standard; Business Category RETIRED) + the s24-pinned
  type mapping (Regular = TYPE_1 = 70% slab; SAAS = TYPE_2 = 85% slab,
  restated in the intake log) + s34 (SAAS going forward = 85%, direction
  confirmed; the historical SAAS-at-0% rows are a data-migration note, not
  a rule).
- The API will carry these fields eventually ("through API only") - but the
  2026-07-23 sample does NOT. The Excel is the load source NOW; the API
  re-sample re-firms `vendor_sync` later (docs/PARTNER_DETAILS_API.md).

## 1. THE GATE

- Committing the real 72 into the Partner master is **seam (c)** (real
  commission data). Re-confirm the sign-off at session start. Staging +
  code slices S-0..S-2 are buildable without it; the COMMIT (S-3) and the
  hosted-demo acts (S-5) are gated.
- Slab/type assignment steers WHICH grid pays a partner (money-steering,
  Finance/Admin-gated). The type mapping is finance-pinned (above); do not
  re-derive it.
- THE SAAS SLAB LINE (OQ-11 residual - verify-pass find, s61): the s61
  intake pins the 16 SAAS partners' slab binding as a PRE-LOAD CONFIRM
  (their historical rows were paid 0; s34 confirmed SAAS = 85% GOING
  FORWARD but the population question was never signed). Resolution: the
  SAAS assignment happens ONLY under an explicit sign-off line (S-3 splits
  the bulk assignment accordingly); it is NOT silently absorbed and NOT a
  new mail to finance - the BLESS sign-off package already carries the
  SAAS = Type 2 = 85% statement for signature.
- Seam (a) untouched: nothing here imports engine.py. Seam (b) untouched:
  nothing dispatched.
- NO SILENT WRONG PAYOUT: any row whose vocabulary does not match the
  expected tokens EXACTLY stages as ERROR (never guessed); any conflict
  with an existing Partner surfaces as CONFLICT (never applied).

## 2. The slices, in order

### S-0 Segment mapping: Health-Travel / Health-PA -> TRAVEL (code, no seam)

Finance 2026-08-03 (ask 3): the sheet's three segment variants -
`Health-Travel` (21 rows), `Health - Travel` (8), `Health-PA` (1) - take
the TRAVEL grid. Today these tokens ERROR at ingestion ("unknown product
line", the s57 root cause iii). Build RED->GREEN: the product mapping
(ingestion's map_product path) recognises the three tokens -> ProductLine
TRAVEL, cited to the answer mail. The bare token `Health` stays HEALTH (the
mail's leading "Health" is read as a clipped transcription; a read-back is
queued - if finance ever contradicts, that is a new decision, not this
slice). Tests: the three tokens -> TRAVEL; `Health` unchanged; an
unrecognised segment still ERRORs LOUDLY.

### S-1 The Excel on-ramp: stage through vendor_sync (code, no seam)

DECISION (recommended, from the s61 inventory): reuse the ENTIRE
vendor-sync staging->review->commit discipline rather than invent a
parallel loader or fire 72 raw POSTs. Neither existing on-ramp carries
every field today - `vendor_sync` commit drops GSTIN (vendor_sync.py:404-413
creates without it; GSTIN survives only in `raw`), while
`partners.create_partner` drops email - so S-1 is:

- A new management command `stage_subbroker_excel` (pattern:
  sync_vendors.py - stage only, never commit): reads the native Excel
  READ-ONLY, maps the vocabulary IN-PLATFORM (reviewable, tested code -
  never an ad-hoc conversion script): 'Regular'->TYPE_1, 'SAAS'->TYPE_2
  (PartnerType.values, models.py:63-67); 'GST Registered'->true,
  'Non-GST'->false; 'Status for TDS' uppercased -> TdsBasis.values
  (ORGANISATION/INDIVIDUAL pass as-is, models.py:70-77); header matched
  stripped (the trailing-spaces header). ANY unrecognised token -> that row
  stages ERROR with the offending value named. Builds the envelope
  (`{'response': [...]}`) and calls `vendor_sync.stage_payload` - which
  already reads the three money keys ('type'/'gst_registered'/'tds_basis',
  vendor_sync.py:153-178) and the identity keys (short_code ->
  partner_code, organization_name -> name, email, sales_manager -> rm).
  The record's human Name/First/Last are CONTACT fields - deliberately
  unread (the standing vendor_sync rule).
- ADDITIVE vendor_sync change: carry `gstin` - _parse_item reads it,
  VendorRow stores it (NEW model field + migration), commit sets it on
  CREATE and additively fills a BLANK gstin on MATCHED (a DIFFERING gstin =
  surfaced, never applied - the material-conflict discipline,
  vendor_sync.py:251-273). <=15 chars validation mirrors partners.py:196-199.
  FULL-CHAIN (verify-pass find: the review surface is fixed-shape and would
  silently hide gstin): the gstin proposal/diff propagates through
  VendorRowSerializer (serializers.py:575-581 has no gstin today), types.ts
  `proposals` (currently exactly {code_fill; alias_add; state_fill}),
  vendorLogic.ts commitPlan + diffRows, and the VendorRowDrawer proposal
  block - so what the commit will WRITE is what the review SHOWS. Tests
  RED->GREEN + a vendorLogic vitest.
- STATE (the Excel has NO State column): derive `state_code` from the
  GSTIN's FIRST TWO DIGITS for GST-registered partners - that is the
  STATUTORY encoding (models.py:196-199 documents it; IndianState is the
  single source), a deterministic decode, NOT an inference. Non-GST
  partners (blank GSTIN) get NO state -> place-of-supply stays WITHHELD
  (the safe s47 disposition) until the API's `state` field fills it
  additively later. An out-of-range two-digit code -> state unset + the
  row NOTED (never guessed).

### S-2 Review on screen (no NEW screen)

The staged batch renders on the EXISTING /vendor-sync review screen
(DR-3b): classification chips, per-row diffs, conflict/error rows LOUD -
including the S-1 gstin surface propagation (without it the review would
not show everything the commit writes; that propagation is S-1 code, this
slice adds none beyond it). Expected on the real sheet: most rows NEW (the
demo master holds 6 synthetic partners); collisions with synthetic names
surface as MATCHED/CONFLICT and are resolved by eye before commit.

### S-3 COMMIT the 72 (seam (c) - the gated act)

`commit_batch` (Finance/Admin, VENDOR_COMMIT_ROLES) with the seam-(c)
sign-off recorded in the session. Additive-only semantics already proven
(create / NULL-code-fill / alias-add / blank-state-fill + the new
blank-gstin-fill). Every write audited (vendor_partner_created etc.).
AFTER commit: `assign_slab` per partner via a NEW small audited bulk
command (dry-run first, then apply; Finance/Admin SLAB_ASSIGN_ROLES;
first-of-month effective_month=2026-07-01), SPLIT IN TWO per the GATE's
SAAS line: (i) Regular partners -> slab TYPE_1 under the general seam-(c)
sign-off; (ii) SAAS partners -> TYPE_2 ONLY under the explicit SAAS
sign-off line (OQ-11 residual). If that line is not given, SAAS partners
stay slab-UNASSIGNED - their policies HOLD at STEP 0
(rate_resolver.py:668-672), the safe failure, and nothing is guessed.
NOTE the coupling for the sign-off: partner_type becomes rate-effective
the moment real grids activate (the legacy engine keyed rates by
partner_type directly, engine.py:113-119; the D2 path via slab assignment)
- so committing types + slabs IS a rate decision, covered by the
finance-pinned mapping and restated in the BLESS sign-off package.

### S-4 Upload-spelling aliases (op-first, bulk optional)

Her book's 49 partner spellings resolve to the 72 canonical names via
PartnerAlias (resolve_partner_detail: name -> alias -> None/HELD,
ingestion.py:120-136). Route: the Closure resolve-and-recheck UI
(map-to-existing per name - human-confirmed, audited). NOTE (verify-pass
correction): the book's `Partner Name Cleaned` column does NOT supply this
mapping mechanically - the upload template already READS that column as
the partner name, so the 49 unresolved spellings ARE the cleaned names;
the cleaned-name -> 72-master Organization-Name link is exactly the
judgment each alias act supplies. There is no safe bulk seed; the
human-per-name route is the route (a wrong alias mis-rates every policy
under that name).

### S-5 The hosted-demo acts (op checklist, seam (c) call per act)

Sequence for freeing batch #6 (384 rows, 344 HELD) on the demo:
1. Insurer aliases via the resolve UI - the IT-canonical Care/HDFC
   insurers ALREADY EXIST verbatim in the seeded master
   (seed_reference_data.py: 'Care Health Insurance Ltd', 'HDFC ERGO
   General Insurance Company Limited'); health-brand spellings alias to
   the GENERAL companies per the confirmed mapping. 'Liberty Health' has
   NO seeded Liberty company -> create_insurer first (CONFIRM the exact
   IT-canonical Liberty name with Pooja before creating - no audited
   rename route exists). A new insurer has no grid rows so it can never
   mint a rate (fail-safe).
2. Expect rows to RE-CLASSIFY insurer-HELD -> partner-HELD (the insurer
   branch fires first) until the partner load (S-3) reaches the demo.
3. Loading REAL partners onto the HOSTED demo is its own seam-(c) call
   (real data on a shared test server). Persistence facts (verify-pass
   correction): the free Postgres PERSISTS across redeploys (seed_dev_data
   is idempotent-additive, it never wipes) - loaded real partners survive
   until the ~30-day DB expiry/recreate, at which point the load re-runs
   from the gitignored staging payload (document that recreate->reload
   procedure). State BOTH facts in the sign-off ask: the data persists
   LONGER than a redeploy, and is lost only on DB recreate. Pooja tests
   THERE, so this call is effectively required for her July-cycle test -
   surface it explicitly to Tanish, never assume it. See also the BLESS
   plan's KEY-COLLISION HAZARD: no real calculation may run on the hosted
   instance while its ACTIVE July grid versions are synthetic.
4. Re-check batch -> rows free; consolidate is a SEPARATE CLOSURE_ROLES
   act writing real Policy rows - flag it in the same sign-off.

## 3. Explicitly OUT of scope

- Rating/paying anyone (no engine import anywhere in this sprint; rates
  flow only after the BLESS sprint).
- A partner field-EDIT route (PartnerDetailView is GET-only today;
  serializers.py:503-508 already notes the edit path is "its own small
  sprint"). If a money-field CORRECTION is needed post-commit, that sprint
  moves up - do not hand-edit via Django admin (unaudited).
- The vendor-API re-firm (needs the fresh sample carrying the three new
  keys - blocked on Tanish's cookie pair; PARTNER_DETAILS_API.md).
- PAN / CIN / bank / address / agreement-date capture (no Partner-model
  home; deliberately NOT added this sprint - a model change for fields
  nothing consumes yet is speculative surface).
- Deciding the SAAS rate question OURSELVES - the s34 rule (SAAS = 85%
  going forward) is finance's; this sprint only ever applies it under the
  explicit sign-off line (GATE + S-3), else SAAS stays safely HELD. The
  historical SAAS-at-0% rows in THEIR sheets remain their data-migration
  note either way.

## 4. Evidence checklist (paste outputs AFTER the last edit)

```
[ ] S-0: three segment tokens -> TRAVEL RED->GREEN; bare Health unchanged; unknown still ERRORs
[ ] S-1: stage_subbroker_excel on the real sheet -> 72 staged rows, vocabulary
    mapped, 0 silent coercions (any ERROR rows named + explained)
[ ] S-1: gstin carried on create + blank-fill only (differing = conflict, test)
[ ] S-1: state derived from GSTIN digits only for GST-registered (test incl.
    out-of-range code -> unset + noted)
[ ] S-2: /vendor-sync renders the batch; classification counts pasted
[ ] S-3: seam-(c) sign-off RECORDED, then commit output + audit rows; 72 in
    the Partner directory (screen check)
[ ] S-3: bulk slab assignment dry-run THEN apply output; assignments audited;
    the Regular/SAAS SPLIT honoured (SAAS applied ONLY with its sign-off line,
    else left unassigned + HELD proven); spot-check slab_for on one Regular +
    one SAAS partner
[ ] S-4/S-5: demo acts logged in WORKLOG section 2 (what was done, by whom)
[ ] makemigrations --check clean (or the migration listed); full suite OK;
    preship 5 checks 0 failed
[ ] NOTHING committed to git from client_data; no real value in any fixture
```

## 5. Sizing + dependencies

- S-0 + S-1 + S-2: ~half a sprint of code, no seam, buildable immediately.
- S-3 + S-5: acts, not builds - need the seam-(c) session sign-off.
- Independent of the BLESS sprint (either order works). BOTH must land
  before Pooja's July-cycle test produces real figures; only the RUN-SITE
  sprint (roadmap) makes the engine actually fire on her book.
