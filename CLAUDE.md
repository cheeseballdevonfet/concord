# Concord - Claude Code Context

> Keep this file DELIBERATELY THIN (target: well under 200 lines - longer
> files consume context and reduce adherence; @-imports do NOT save context).
> This file never asserts volatile state (send-state, live counts, "current"
> anything) - live state lives in the ledger. It holds only: the seams, the
> read order, the non-negotiable rules, environment facts, and commands.

Concord is BeyondSure's Commission Automation Platform: one audited web
platform that ingests policy data, applies versioned referral grids, computes
commission (GST / TDS / partner-tier / motor OD-TP), reconciles insurer MIS,
routes records through approvals, and generates partner MIS + invoices. WHAT
to build lives in `PROPOSAL.md`; HOW we work lives here + in the ledger.

## Sign-off seams - explicit user approval EVERY session before touching

- (a) BLESSED CALCULATION LOGIC - the commission engine formulas, referral
      rates, GST/TDS %, partner-tier %, and the motor OD/TP basis matrix once
      finance has signed them off. A blessed number moves real money; a change
      needs sign-off and lands with red-green proof against the source sheets.
      (PINNED since s62: scripts/freeze_region.py REGIONS locks the engine
      compute region; any edit inside trips preship.)
- (b) EXTERNAL SENDS - any email, partner/insurer MIS, invoice, or payout
      file leaving the platform for a partner, insurer, or BeyondSure staff.
      Irreversible and client-visible the moment it is sent. (Phase-2 direct
      payout / NEFT folds in here.)
- (c) REAL COMMISSION DATA - any operation on actual/production partner
      payout figures or the live database, vs sample/test fixtures.

## Read in this order

1. `docs/WORKLOG.md` - THE live ledger: working model, seams, backlog,
   append-only session log. Supersedes every other doc.
2. `docs/FAILURE_MODES.md` - the failure-mode catalog + what is
   machine-enforced vs convention.
3. `DEFINITION_OF_DONE.md` - the 5-step evidence protocol. A
   "done/fixed/verified" claim without pasted evidence is a rule violation.

Reference (consult when relevant): `PROPOSAL.md` (approved spec - the WHAT),
`docs/RULES.md` (incident-derived rules), `docs/DEVELOPMENT_NOTES.md`
(tooling quirks), `docs/LESSONS_FROM_SHIPS.md` (ship lessons + pre-ship
checklist), `docs/UX_PRINCIPLES.md` (the end-user finish bar - read before
ANY user-facing build task), `docs/MOCKUP_SPEC_PROTOCOL.md` (the mockup
workflow - I write the feature/structure/state SPEC, Claude Design applies the
locked look, the user signs off, I wire it back from production components;
specs live in `docs/mockup-specs/`; the paste-ready operating prompt for any
UI chat is `docs/LEGO_UI_PROMPT.md`, portable edition beside it), `docs/UI_STRUCTURE.md` (screens + per-screen
content spec - the WHAT of the UI), `docs/SPRINT_1_PLAN.md` (executor brief
for the calc-engine sprint), `docs/SPRINT_ENGINE_REBLESS_PLAN.md` (executor
brief - DONE session 20: the DESIGN-FIRST re-bless landed the candidate formula
[drop tier + config-derived /(1+gst%)] RED->GREEN behind golden fixtures ONLY +
retired tier_pct_used full-chain, NO freeze/load/enum-flip; HISTORICAL now),
`docs/RATE_GRID_MODEL_DESIGN.md` (the D2 spec - dimensional grid data-model +
one resolver + precedence + HOLD taxonomy + per-product dimensions; BUILT
session 22: models.py D2 section + `core/rate_resolver.py` + tests, NO grid
loaded/blessed/frozen and NO production caller - the load/bless sprint stays
finance-gated, seam (a); loader preconditions = WORKLOG GAP-S2i),
`docs/SPRINT_PREBLESS_GROUNDWORK_PLAN.md` (executor brief for the
parallel-track groundwork sprint - DONE session 25: S-1..S-6 landed
(Policy vehicle_type/ppt + ingestion capture, motor basis matrix config,
Excel->D2 loader + GAP-S2i lint + independent proof oracle + the
real-book DRY-RUN report docs/GRID_DRYRUN_LINT_2026-07-14.md,
transaction-type normaliser, TDS label decouple, effective-dated
PartnerSlabAssignment); NO grid loaded, engine byte-identical;
HISTORICAL now),
`docs/SPRINT_UNBLOCKED_OMNIBUS_PLAN.md` (executor brief for the unblocked
omnibus sprint - IN PROGRESS across chats (WORKLOG s26/s27/s28/s29): U-1..U-8 +
U-4-part-2a BUILT + committed (engine byte-identical); U-6 Calc Config
DONE s27 (GAP-S1e/S1f closed-at-entry); U-7 Users & Roles DONE s28 (the FIRST
Admin-only screen; permissions matrix derived from the gates); U-8 Notifications
DONE s29 (in-app feed + send log over a new Notification model; emit sites in
recon/ingestion/approvals - the M8 TODO closed; STAGED-only, NO dispatch, seam
(b) by construction). U-9 Reports & MIS DONE s31 (six BRD reports + openpyxl
exports + the /reports screen; reports.py/reports_export.py read payouts+dashboard,
NOT engine; totals summed in Python; Recovery renders BLOCKED per GAP-S5a; engine
byte-identical, exports = K-2 internal artifacts). U-10 Partner MIS+Invoices
DONE s33 - THE OMNIBUS IS COMPLETE (every spec'd screen U-1..U-10 is built).
The last U-4 slice (MIS column-mapping EDITOR UI) is DONE s36 as DR-1b:
/mis-mappings, the FIRST Mockup-Spec-Protocol screen (+ read-only
`/api/insurers/`). A 2026-07-14 stakeholder demo added a NEW
product-layer scope - partner-> company billing / partner PORTAL+KYC /
accounting LEDGER / cancellation CLAWBACK - captured for a follow-up brief
(WORKLOG s26 + demo-remarks memory). WHAT'S NEXT after the omnibus is planned
in docs/SPRINT_ROADMAP_POST_DOMAIN_REVIEW.md),
`docs/SPRINT_ROADMAP_POST_DOMAIN_REVIEW.md` (post domain-review sprint queue,
planned s34 off correspondence/2026-07-15-domain-review-ANSWER-LOG.md: the
no-seam DR-1..DR-5 buildable queue [recon hardening / audit broadening / vendor
sync / de-dup+customer / approval segregation] + gating decisions D-1..D-4 +
the vendor-API sample A-1; then the finance-gated BLESS sprint, then the
mockup-gated product layer E1-E7. Formula core CONFIRMED; OQ-15 a/c/d + OQ-11
answered; a rounding CONFLICT [D-1] opened. DR-1 DONE s35/s36 + DR-1c on-disk
formats s40 [misfile.py byte-sniff: TSV-as-.xls + CSV import; all six real
statements dry-parse]; DR-2 DONE s37
[override reason mandatory + full event-set surfaced; calc-run audit = a
bless-sprint requirement]; s37 also seeded the TATA AIG MIS mappings off the
new real statement - a FIFTH insurer format, docs/INSURER_MIS_FORMATS.md 2b.
RE-PLANNED s61 [2026-08-03, Pooja's answer mail closed EVERY finance gate]:
the LIVE queue is THE READY QUEUE at the top of that doc - 1 BLESS DONE s62
[docs/SPRINT_BLESS_PLAN.md, HISTORICAL: July books loaded md5-pinned under
the s62 seam-(a)+(c) sign-off, DISPLAYED = per-CELL-format rendering (the
"integer percent" gloss was evidence-corrected), D2 resolver + GAP-S1h wired,
686 cells proven to the paise, engine region FROZEN, sign-off package FILLED
untracked awaiting Tanish's send; LOCAL DB only - the hosted act + run site
are separate], 2 PARTNER LOAD DONE s63
[docs/SPRINT_PARTNER_LOAD_PLAN.md, HISTORICAL: segments->TRAVEL + gstin
full-chain + GSTIN-prefix state decode + the real 72 COMMITTED to the LOCAL
master under the s63 seam-(c) green-flag incl. the explicit SAAS line, slabs
56xTYPE_1/16xTYPE_2 audited; S-4 aliases + S-5 hosted-demo acts remain op
items], 3 ADVICE FOOT DONE s65
[docs/SPRINT_ADVICE_FOOT_PLAN.md, HISTORICAL: the outbound documents foot
via an explicit signed rounding_adjustment line (advice vertical identity +
MIS totals-row cross-foot; one-paisa-per-row bound -> LOUD 400; net is the
anchor, never adjusted; engine byte-identical)], 4 RUN-SITE
[docs/SPRINT_RUN_SITE_PLAN.md, BUILT s64: the calc-run site + the DR-2
calc-run audit + the name->grid-token mapping MECHANISM; the three GATED
acts (July re-load for the SME dim flip / real mapping pairs / the first
real run) are all UNTAKEN and the run also awaits a real closure book],
5 E7 HOLD SIDE DONE s66 [docs/SPRINT_E7_5050_PLAN.md section 8: the 50/50
HEALTH renewal hold derives at batch generation (CommissionHold +
payout_holds.py; half of GROSS, GST/TDS on the paid half; renewal-only
composition; missing pct = LOUD refusal); RELEASE unbuilt pending Rashi's
Q2 answers; gated acts untaken (real-DB pct append / first real
generate)], 6 HOSTED-REAL BUILD DONE s67
[docs/SPRINT_HOSTED_REAL_PLAN.md + docs/HOSTED_REAL_RUNBOOK.md: seed off
the hosted boot path + real-data refusal, bootstrap_users, the
retire_dev_fixtures archive/cleanup act, hosted hardening; acts 1-5
EXECUTED s68 (runbook EXECUTION STATUS block + WORKLOG s68 = the
record); act 6 = the named NEXT SPRINT, docs/SPRINT_JULY_CYCLE_PLAN.md
(gated on the closure book + DB durability)]),
`docs/SPRINT_S4_APPROVALS_PLAN.md` (executor
brief for the S4 approval-workflow + audit sprint - DONE session 12),
`docs/SPRINT_S6_UI_PLAN.md` (executor brief for the S6 React UI build -
design = LOOK only, spec = ALL content, no seam touched; slices done:
Rate Grids s13, Master Payout s14, Dashboard s15),
`docs/SPRINT_APPROVALS_UI_PLAN.md` (executor brief for the Approvals screen
(M5 UI) - the FIRST write-from-UI screen; DONE session 16: sign-off flow
(APPROVE/REJECT/SEND_BACK) wired to the built decide endpoint, EDIT money-
override deferred to slice 2), `docs/SPRINT_RECON_UI_PLAN.md` (executor brief
for the Reconciliation screen (M4 UI) - DONE session 17: import an
insurer MIS + the reconciliation table + the cross-cycle hold/carry-forward
queue with a release action; the FIRST file-upload-from-UI; no seam touched -
recon reads CommissionRecord, never computes a payout, the M8 notify stays a
hook), `docs/SPRINT_AUDIT_UI_PLAN.md` (executor brief for the Audit Log screen
(M10 UI) - DONE session 18: a read-only, filterable, paginated append-only
compliance timeline over models.AuditLog, Admin/Finance view-gated; NO seam +
NO write; the s18 scope-honesty note [approvals-only] was CLOSED by U-2
[writers broadened to ingestion/recon/grid/config, tests_audit_coverage] +
DR-2 s37 [every production action surfaced with authored labels; EDIT money
override now REQUIRES a reason, recorded on the audit row; calc-run audit =
a bless-sprint requirement, no run site exists]),
`frontend/README.md` (frontend orientation + the design-handoff
conformance tracker - read before any UI build task).

HISTORICAL docs are stamped HISTORICAL at the top - records, not
instructions; never orient on them.

**AUDIT COMPLETE (s72-s85, closed 2026-08-11).** `docs/SPRINT_SYSTEM_AUDIT_PLAN.md`
is HISTORICAL: every lettered phase DONE (H closed s84) AND the mandatory
second pass DONE (s85 - 0 findings overturned across all 96 records, 7
superseded for a wrong internal claim). Corrected s91e: this block used to
say "ONLY the mandatory second pass remains", which had been untrue since
s85 and would have sent a session off to re-run a finished pass. What
remains is not audit work but the POST-AUDIT ACTION QUEUE - open findings
are the queue, and `python scripts/audit_log.py --report` is the only
authority on which are still open (1 OPEN verdict: AUD-C4-002, awaiting
Pooja). Its log is `docs/audit-2026-08/FINDINGS.jsonl`
(append-only; read it with `python scripts/audit_log.py --report`, never from
memory). The s72 read-gate was MET s77 (2026-08-10): Tanish read the findings
digest and gave a recorded go (WORKLOG s77, verbatim) - build/load work resumed
for the acts ENUMERATED in `docs/SPRINT_DEMO_READY_PLAN.md` ONLY, in his chosen
order (apply mappings -> test -> the audit verifies the applied state). Client
sends, the July-run `--apply` and any payout generate on real data still each
need their own fresh per-act sign-off.

## Non-negotiable working rules

- Evidence over memory: verify against real files/outputs AFTER the last
  edit and paste the output. Subagent output is a CLAIM until re-verified;
  every delegation prompt restates the seams (subagents do not see this
  file) - use `docs/DELEGATION_PREAMBLE.txt`.
- NO SILENT WRONG PAYOUT: an explicit failure or HOLD always beats a
  plausible guess. A reconciliation mismatch, a missing/ambiguous rate, or
  an unresolved motor OD/TP basis routes to HOLD and is surfaced - never
  auto-coerced to a number, never silently defaulted. Suggest a correction;
  a human applies it. (This IS the proposal's core risk mitigation: every
  figure must be explainable and defensible.)
- CONFIG, NOT CODE: rates, GST %, TDS %, tier % and the motor basis matrix
  are versioned + audit-logged DATA, never hardcoded constants - so
  finance/ops adjust them without a release and every change is auditable.
- ASCII only in authored files (preship ascii_scan enforces a shrink-only
  baseline; `PROPOSAL.md` is the sole grandfathered non-ASCII file).
- Large-file edit rule: any authored source file over 1000 lines is edited
  via script, never the interactive Edit tool; after each such edit verify
  brace/paren balance + 0 NUL bytes + md5, and syntax-check any edit near
  EOF. (IN FORCE since s22: `backend/core/models.py` and
  `backend/core/tests_rate_resolver.py` are both over the line - recount,
  never trust prose.)
- FULL-CHAIN PROPAGATION: list every parallel hardcoded list / derived
  surface pair here as you discover them. The choice sets below are SINGLE
  SOURCES in `backend/core/models.py` (TextChoices + APPROVAL_CHAIN) -
  every downstream layer (serializers, RBAC, UI, reports) IMPORTS them,
  never redeclares:
    - product line (ProductLine) -> RateGrid + calc basis + the 6 reports
      + dashboards + notifications
    - user role (Role) -> RBAC scopes + UI gates + audit-log actor set +
      approvals.STEP_ROLE_POLICY (the step->role map the decide/submit
      endpoints gate on; adding a role member is a User.role migration too) +
      recon.RELEASE_ROLES (release gate) + recon.MAPPING_EDIT_ROLES +
      recon.MIS_UPLOAD_ROLES (insurer-MIS import gate, Ops/Finance/Admin,
      s71 - an import cannot mint a figure but it CAN hold records and
      stop a payout, so it is a write; deliberately NOT the same set as
      RELEASE_ROLES, which is the s17 segregation: whoever imports the
      MIS must not release the holds it created) +
      partners.PARTNER_EDIT_ROLES / SLAB_ASSIGN_ROLES (U-5; PARTNER_EDIT_ROLES
      also gates the s88 COMMERCIAL CORRECTION route -
      partners.update_partner_commercials + PATCH /api/partners/<pk>/ - whose
      correctable set is the single source partners.COMMERCIAL_FIELDS and whose
      per-field validators are the SAME _validate_* functions create_partner
      calls, never a second copy) +
      config_service.CONFIG_EDIT_ROLES (config-write gate, Finance/Admin, U-6)
      + grids.GRID_UPLOAD_ROLES (rate-grid upload gate, Finance/Admin - the M2
      grid write is money-steering config, peer to config; s55, closed a
      battle-test auth hole)
      + ingestion.CLOSURE_ROLES (business-closure upload AND consolidate AND
      re-validate gate, Operations/Finance/Admin - the front door writes the
      Policy rows money is later computed on; s57, closed the LAST ungated
      write surface: the fixture had been staging as a VIEWER and passing;
      s59 added the third act, staged-batch re-validate)
      + insurers.INSURER_EDIT_ROLES (insurer create + alias-map gate,
      Operations/Finance/Admin, s59 master onboarding - peer to
      PARTNER_EDIT_ROLES; the picker still never auto-creates)
      + audit.VIEW_ROLES (audit-view gate, Admin/Finance) + users.USER_ADMIN_ROLES
      (Users&Roles screen gate, Admin-only, U-7) + invoices.INVOICE_GENERATE_ROLES
      (partner payout generate/stage gate, Finance/Admin, U-10) +
      ledger.LEDGER_EDIT_ROLES (payment/TDS/GST ledger record gate, Finance/Admin,
      E5)
      + calc_runs.CALC_RUN_ROLES (the CALCULATION-RUN gate, Finance/Admin, s64
      RUN-SITE - the run MINTS every figure downstream shows; mirrored by the
      Master Payout Run-calculation action off the server-sent can_run_calc on
      the /api/payouts/ payload)
      mirrored by frontend
      nav.roles/visibleToRole + the App /audit + /users route guards - server is
      the enforcement point, the UI mirrors. The U-7 permissions MATRIX is
      DERIVED from ALL these gates (users.permission_matrix imports + calls each;
      approvals via can_act for ADMIN-universality) - never a redeclared copy;
      adding a new role-gate means adding a capability row there too
    - approval step (ApprovalStep / APPROVAL_CHAIN: Pooja->Rashi->Deepak->
      Finance) -> approvals.py state machine + CommissionRecord.current_step
      pointer + Approval records + send-back + per-step queue endpoint +
      (DR-5 s43) approvals.prior_step_approval = the same-actor-guard single
      source, mirrored by the queue/decide serializer (prior_signer /
      same_actor_blocked) + the Approvals screen's server-sent-verdict note
      (the UI NEVER rederives the rule) + (GAP-DR5a s44) overview's per-step
      identity-aware blocked_for_me count, worded client-side ONLY by
      gating.queueCountLine/stepMetaLabel (server numbers, never a rederived
      verdict)
    - commission status (CommissionStatus incl. terminal REJECTED) ->
      status_valid constraint (auto via .values) + GAP-S1c money constraint
      (MONEY_REQUIRED_STATUSES: CALCULATED/APPROVED only; HOLD+REJECTED exempt)
      + recon.default_scope_for_cycle (REJECTED excluded) + serializers + admin
      filters + future UI/report labels (S5/S6, NOT yet built)
    - partner type (PartnerType) -> RateGrid key (selects WHICH grid; the tier is
      baked into the per-type grid rate. The separate tier percent was RETIRED
      from the engine money path in the session-20 candidate re-bless)
    - config key (ConfigKey) -> CalcConfig rows (GST/TDS/renewal-hold %; TIER_PCT
      retained but UNREAD since session 20) + engine resolver (engine.py) + admin
    - recon status sets (MatchResult / InsurerMisRowStatus / HoldState /
      ReconciliationRunStatus) -> recon engine (backend/core/recon.py) +
      ReconciliationItem/InsurerMisRow/Run + hold queue + serializers + admin
    - D2 grid choice sets (GridVersionStatus / DimensionMatchKind / RateBasis /
      RateRuleOutcome + TERMINAL_RULE_OUTCOMES / ResolveHoldCategory) -> D2
      model constraints + rate_resolver.py hold categories/outcomes + admin;
      NO API/UI surface yet - the bless sprint's loader/serializers/screens
      must import these, never redeclare
    - motor basis axes (MotorVehicleType / MotorPolicyType, s25) ->
      MotorBasisRule constraints + motor_basis.MATRIX_1_3 + the grid
      loader's basis cross-check lint + the bless-sprint resolver/engine
      basis gate + admin; raw Policy.vehicle_type tokens map to these via
      versioned grid DATA, never code
    - transaction types (normalize.TRANSACTION_TYPES, s25 - pure module,
      no Django imports) -> future grid business_type vocabularies + the
      bless-sprint engine FORCE_NIL/is_renewal wiring; unrecognised values
      return None -> HOLD downstream, never guessed into a member
    - partner slab source (s25): PartnerSlabAssignment rows are
      AUTHORITATIVE over the legacy Partner.partner_slab FK -
      partner_slabs.slab_for is the ONLY resolution point (the D2
      resolver imports it; never read the FK directly for rating)
    - notification kind/severity/status (NotificationKind / NotificationSeverity
      / NotificationStatus, U-8) -> notifications.emit call-sites (recon /
      ingestion / approvals) + NotificationSerializer labels + the /notifications
      feed's notifMeta glyph x tone map + types.ts unions. STAGED is the ONLY
      status current code writes; SENT/FAILED are declared for the future send-log
      vocabulary and NEVER reached (no dispatch path exists - seam (b)).
      DR-1 added RECON_HOLD_AGED (recon.escalate_aged_holds emit site, STAGED)
    - recon thresholds (ReconConfigKey: PREMIUM_TOLERANCE / HOLD_SLA_DAYS, DR-1)
      -> recon_config resolver (recon.py Check 2 tolerance + escalate_aged_holds
      SLA) + ReconConfig rows + admin. DISTINCT from the engine ConfigKey (never
      the money path / Calc Config screen); safe code defaults until D-4
    - composite payout display status (payouts.py: reconciled/hold/mismatch/
      pending/calculated, DR-1 added PENDING for NOT_FOUND) -> Master Payout +
      Dashboard + Reports + recon table via payouts.display_status/FILTER_SEGMENTS
      + statusMeta/reconStatusMeta + types.ts PayoutDisplayStatus (single source)
    - vendor sync choice sets (VendorSyncBatchStatus / VendorRowStatus, DR-3)
      -> vendor_sync.py stage/classify/commit + VendorSyncBatch/VendorRow +
      serializers + admin + the DR-3b review screen (/vendor-sync, BUILT s41:
      types.ts VendorSyncBatchStatus/VendorRowStatus unions + the
      vendorLogic.ts vendorRowStatusMeta/vendorBatchStatusMeta maps import
      them - single source, never redeclared); vendor_sync.VENDOR_COMMIT_ROLES
      (Finance/Admin commit gate) joins
      the role-gate list above + users.permission_matrix ('vendor_commit' row)
      + the /vendor-sync commit bar (mirrors the list endpoint's server-sent
      can_commit, never a redeclared role list); vendor_sync.
      VENDOR_IMPORT_ROLES (Ops/Finance/Admin stage gate, s87 AUD-E3-002 -
      staging cannot touch the master but IS a write surface, peer to
      MIS_UPLOAD_ROLES; deliberately broader than the commit set) likewise:
      matrix 'vendor_import' row + the import button/panel mirror the
      server-sent can_import;
      the FIVE vendor_* audit actions are in types.ts AuditAction +
      auditActionMeta (vendor_state_assigned joined s49). The payload key map
      lives ONLY in vendor_sync (ENVELOPE_KEYS + _parse_item) - RE-FIRMED s49
      to the real /api/vendors/list (envelope `response`; identity short_code/
      organization_name/sales_manager/state/email; the human `name` is a
      CONTACT, deliberately unread). The three commercial keys RE-FIRMED s68
      to the real wire (2026-08-07, docs/PARTNER_DETAILS_API.md UPDATE):
      partner_type Regular/SAAS -> TYPE_1/TYPE_2, GST_registered exact-string
      -> bool, tds_percentage_rate 2/1 -> TdsBasis per finance 2.10 with 0 ->
      basis unset + LOUD note (a NEW partner missing a reconstructable value
      stays commit-BLOCKED, never guessed); legacy provisional spellings stay
      accepted as fallbacks, real-vs-legacy disagreement = ERROR. A
      VendorRow.state field carries the state name; on commit it
      maps via models.state_code_for_name (name->IndianState code, unknown held
      '' never guessed) and additively fills Partner.state_code (feeding
      place-of-supply) - a set state is never overwritten. The paginated live
      LOAD of the real 72 stays a separate seam-(c) step (not yet run)
    - document/place-of-supply sets (IndianState / DocumentConfigKey, s47)
      -> Partner.state_code + DocumentConfig rows + document_config resolver +
      invoices.place_of_supply/_gst_block + the payout-advice payload +
      invoices_export + types.ts SupplyDisposition + DocumentModal's three GST
      shapes (the UI renders the SERVER's disposition, never inferring
      intra-vs-inter from which amounts are non-null) + seed_dev_data's
      three-disposition partner spread. document_config_created joins the audit
      action set (types.ts AuditAction + auditActionMeta + its coverage test)
    - the OUTBOUND INSTRUMENT (invoices.INSTRUMENT_DOC_TYPE / _TITLE / _LABEL /
      _NO_PREFIX, s47 - finance-confirmed PAYOUT ADVICE): every label, the
      xlsx builder name, the TS PayoutAdviceDocument type and the drawer's
      document list flow from these four constants. NO back-compat alias
      exists ON PURPOSE - an alias would recreate the parallel-list problem
      this rule prevents. The URL segment stays 'invoice' (a generic slot)
    - payment-ledger sets (LedgerPaymentStatus / TdsDepositStatus /
      GstDepositStatus, E5) -> PaymentLedgerEntry constraints (amount-present-
      when-PAID/PARTIAL via LEDGER_PAID_STATUSES; NA-only-for-non-GST via the
      SNAPSHOTTED gst_registered - a cross-relation check is impossible) +
      ledger.py service (index/record_* reference models.X.MEMBER, never a
      literal) + the record-endpoint dict labels (models.X(v).label) + admin
      list_filter + seed_dev_data's LEDGER_SEED_PLAN spread. The three ledger_*
      audit actions (ledger_payment_recorded / ledger_tds_recorded /
      ledger_gst_recorded) join the audit set (audit.py SCOPE docstring +
      types.ts AuditAction + auditActionMeta + its coverage BROADENED list). E5
      SCREEN (s52, /ledger): the three sets are MIRRORED as types.ts unions
      (LedgerPaymentStatus / TdsDepositStatus / GstDepositStatus) whose tone+glyph
      map is ledger/ledgerLogic.ts (paymentStatusMeta / tdsStatusMeta /
      gstStatusMeta) - the human LABEL is NOT redeclared, the screen renders the
      server's *_status_label (single source stays the backend TextChoices).
      The drawer's compliance-history timeline rides AuditEvent.kind='ledger'
      (ChainView.auditDot maps it ok-toned), built SERVER-side by
      ledger.compliance_history + embedded on each row (NOT a client /api/audit/
      fetch - that is Admin/Finance-gated while the ledger is all-roles-view).
    - document-store sets (DocumentKind / DocumentStorageBackend, E2 s54) ->
      models.Document constraints (document_bytes_locatable) + core.documents
      (store/load switch on DocumentStorageBackend via
      settings.CONCORD_DOCUMENT_STORAGE) + admin; the document_stored audit
      action joins the audit set (audit.py SCOPE docstring + types.ts AuditAction
      + auditActionMeta + its BROADENED test). DocumentKind declares ONLY the two
      outbound artifacts produced today (PAYOUT_ADVICE / PARTNER_MIS); E3/E4 add
      PARTNER_INVOICE / KYC_* at their enforcement points (no false surface). NO
      role gate this sprint (the write is inside the already-gated generate flow;
      the read is inside the already-authenticated export endpoint) - E3/E4 add
      DOCUMENT_*_ROLES + a documents endpoint when a screen lands
    - payout BATCH LIFECYCLE (PayoutBatchStatus, s88 slices 1+2) -> TWO derived
      sets in invoices.py, both over the same enum and deliberately different:
      _DOCS_BUILT_STATUSES (GENERATED/STAGED/SENT/PAID - a frozen document
      exists to serve) and _SETTLED_BATCH_STATUSES (STAGED/SENT/PAID - the
      payout LEFT THE BUILDING). invoices.batch_acted_on is the SINGLE SOURCE
      for "this money has already moved" (settled status OR a ledger payment /
      TDS / GST deposit); invoices.regenerate_block (re-generate refusal,
      mirrored by can_generate + generate_blocked_reason + the row's
      generate_blocked_reason + the InvoiceTable 'locked' chip) and
      approvals.batch_lock_reason (EDIT/REJECT refusal, mirrored by the queue
      serializer's batch_locked/_reason + ApprovalReview's disabled buttons)
      BOTH wrap it - never a second copy of the rule. s88 slice 5 adds the
      WAY OUT, without which those two refusals are a trap: staging was
      TERMINAL (nothing moved a batch back, no un-link action exists), so
      invoices.withdraw_batch takes STAGED -> GENERATED (audited
      payout_batch_withdrawn; refused once a settlement is recorded) and BOTH
      guards release themselves, because batch_acted_on stops being true the
      moment the status leaves STAGED - there is no second switch
    - payout-hold sets (HoldKind / HoldStatus, E7 s66) -> CommissionHold
      constraints (kind/status validity, held_amount > 0, 0 < hold_pct <=
      100, the RELEASED-evidence biconditional, one-active-hold-per-record)
      + payout_holds.py (derivation writes HELD; RELEASED is declared
      vocabulary with NO writer until the release sprint - Notification
      SENT/FAILED precedent) + admin. The UI renders the SERVER's
      kind_label/figures (types.ts PayoutHold5050 / DocRenewalHold /
      MisDocRow.hold / InvoiceRow.held_5050_* - projections, never a
      redeclared vocabulary). payout_hold_created joins the audit action
      set (audit.py SCOPE + types.ts AuditAction + auditActionMeta
      hold-toned + the BROADENED coverage list); payout_hold_released
      joins ONLY with the release sprint (no false surface). The config
      key rides config_service READ_PAYOUT status ('Payout layer: live' -
      never 'Engine: live' for a key the frozen engine only resolves)
    - MONEY-SHAPE FIELD SET (parallel list, NOT a choice enum):
      approvals._MONEY_SHAPE_FIELDS mirrors the CommissionRecord GAP-S1c
      CheckConstraint field set in models.py - adding a required money field to
      one REQUIRES the other (commented at both ends).
  Pre-ship question: "will the freshly built output label, count, and style
  the new thing across ALL of the above?"
- UI/UX IS A FIRST-CLASS DELIVERABLE (user directive): every end-user-facing
  surface (S5 outputs/dashboards, S6 React UI, partner-facing MIS/invoices)
  must be high-fidelity, visually rich, and aesthetic - smooth purposeful
  motion, ONE icon set, ONE design-token system, every state designed.
  Research best practice, then get a high-fidelity mockup SIGNED OFF before
  building screens. The mockup ROUTE is fixed (`docs/MOCKUP_SPEC_PROTOCOL.md`):
  I author the feature/structure/state/data/behavior SPEC (the WHAT, grounded in
  the real backend + existing components) into `docs/mockup-specs/`; the user
  pastes it into Claude Design, which applies the LOCKED look and returns a
  single self-contained static-HTML mockup showing every state; the user signs
  it off; I then REBUILD it in-app from production components (never porting the
  mockup's raw code). Polish serves clarity: the UI renders every figure + its
  provenance and makes HOLD/mismatch LOUD; presentation reclassifies nothing.
  Full charter: `docs/UX_PRINCIPLES.md`.
- One sprint per chat. If a gate fails or anything is unclear: STOP and
  say so; never work around a failing check.

## Environment (verified 2026-07-03 - re-verify, don't trust prose)

- Python 3.12.1 at `C:\Program Files\Python312\python.exe` (invoke `python`).
  Node v22.13.1. Platform: Windows 11, PowerShell primary (git-bash also
  available). Console often cp1252 - keep authored files ASCII.
- STACK (locked session 3, resolves open Q1): Django + DRF (backend),
  React + TS (front-end), SQLite locally / PostgreSQL in staging+prod,
  in-process/threaded jobs locally (Windows-native: NO Docker/WSL/Redis/
  Celery), object storage for documents. Keep SQL Postgres-compatible.
- Backend deps live in the project venv `.venv` (NOT the system python):
  invoke `.venv\Scripts\python`. Pin record: `backend/requirements.txt`
  (Django 5.2 LTS + DRF). Local dev DB: `backend/db.sqlite3` (gitignored;
  schema truth = tracked migrations).
- git: core.autocrlf=false + `.gitattributes` `* -text` (protects hash
  freezes) - never re-enable line-ending conversion. Hooks:
  core.hooksPath=scripts/git-hooks (pre-commit runs FULL preship).
  Never use --no-verify.

## Gates + commands

```
python scripts/preship.py            # full static gates - after every edit batch
python scripts/preship.py --fast     # skips audit subprocess (turn-end speed)
python scripts/audit.py              # bug-class checks + baselines directly
python scripts/freeze_region.py      # frozen-region status
python scripts/context_pack.py       # session-start pack (also manual)
```

App chain (all fast; no heavy-step user-OK rules needed yet):

```
python scripts/behavior_gate.py                        # django suite via the gate (also runs inside preship)
.venv\Scripts\python backend\manage.py test core -v 2  # suite directly (seconds)
.venv\Scripts\python backend\manage.py makemigrations  # after model edits
.venv\Scripts\python backend\manage.py migrate         # apply to local SQLite
.venv\Scripts\python backend\manage.py runserver       # dev server (http://127.0.0.1:8000)
```

CAUTION: bare `manage.py test` discovers from the CWD - run it from
`backend/` or pass the `core` app label; the behavior gate does this right.

For metric/per-item questions on large generated MIS/exports: build a query
index (sqlite) with per-source md5 freshness stamps; --query must REFUSE a
stale index. NEVER read the large artifacts into context.

## Codebase map (line counts deliberately omitted - regenerate, never trust prose)

| File | Purpose |
|------|---------|
| `PROPOSAL.md` | Approved solution proposal - the WHAT (spec). |
| `CLAUDE.md` | This file - seams, rules, environment, commands. |
| `docs/WORKLOG.md` | THE live ledger (working model, decisions, session log). |
| `docs/UX_PRINCIPLES.md` | End-user finish bar - the UI/UX charter (S5/S6). |
| `docs/UI_STRUCTURE.md` | Screens + per-screen content/state spec (the WHAT of the UI). |
| `docs/SPRINT_1_PLAN.md` | Executor brief for S1 (calc engine, seam (a)). |
| `scripts/preship.py` | Static gate harness (ascii/syntax/freeze/behavior/audit). |
| `scripts/behavior_gate.py` | Preship behavior gate: runs the django suite (exit 0/1/2 contract). |
| `scripts/audit.py` | Bug-class checks + numeric baselines. |
| `scripts/context_pack.py` | SessionStart context pack. |
| `scripts/state_line.py` | Per-prompt [state] live-state line. |
| `scripts/freeze_region.py` | Frozen-region + whole-file md5 guard. |
| `scripts/db_backup.py` | s71 slice F: dump the DB **and prove it restores** - dumpdata, then loaddata into a throwaway sqlite, then compare per-model row counts and FAIL on any difference (a dump nobody has restored is not a backup). pg_dump is NOT installed on this box, so the runbook's original recipe cannot run here. Captures the dump as BYTES under PYTHONIOENCODING=utf-8: `dumpdata --output` writes the Windows console encoding, and the client's U+00A0 header made the first real dump undecodable by loaddata. REFUSES to write inside the repo (a real dump carries real partner identities). |
| `scripts/git-hooks/pre-commit` | Runs FULL preship before every commit. |
| `render.yaml` + `scripts/render_build.sh` | Render deploy (s42): ONE web service serves API + built SPA same-origin (WhiteNoise) + Postgres. Web service = FREE tier (sleeps when idle); the DATABASE is on the paid Basic-256mb plan since 2026-08-11 (256 MB RAM / 0.1 CPU / 1 GB storage, recorded in render.yaml), which cleared the act-0 durability gate and the 2026-08-19 expiry. The instance is BLUEPRINT MANAGED, so render.yaml's `plan:` is load-bearing - change it in the dashboard and that file together. Recovery = point-in-time over the past 3 DAYS + on-demand exports retained 7 days, so THREE DAYS is the window to notice a mistake (take an export right after the first real run). Watch the 1 GB: documents default to DB storage, so every generated advice/MIS is bytes inside that database. HOSTED-REAL (s67): startCommand = migrate + bootstrap_users + gunicorn - the seed is OFF the boot path (test-pinned; a wake can never reset real passwords) and seed_dev_data REFUSES a DB with real-data markers unless --force-synthetic. docs/HOSTED_REAL_RUNBOOK.md is the ordered procedure (its EXECUTION STATUS block + the ledger hold live act state; the remaining acts stay gated). GitHub remote: private repo (origin; deploy-on-push). |
| `backend/concord/` | Django project (settings/urls/wsgi) - SQLite local, Postgres-compatible. |
| `backend/core/models.py` | SOURCE OF TRUTH: domain entities + single-source choice sets (import, never redeclare). |
| `backend/core/engine.py` | Commission engine (M3, seam (a)) - pure/config-driven and FROZEN since s62 (BLESS, 2026-08-03): the compute region (constants+_q through calculate_for_policy, lines pinned in scripts/freeze_region.py REGIONS) is md5-locked - ANY edit inside trips preship and needs a fresh seam-(a) sign-off + recompute in the same commit. Formula: drop-tier + GST-inclusive /(1+gst%) divisor; ROUNDING round-at-END ROUND_HALF_UP to paise, each stored figure quantized INDEPENDENTLY (D-1, s55). Rates resolve via the D2 grid ONLY (rate_resolver over ACTIVE versions; legacy RateGrid is out of the money path - grids.py keeps it for the M2 preview). GAP-S1h gate wired: code change -> explicit NIL w/ provenance; unrecognised/blank plan_type -> HOLD. Proven s62: 686 real July cells x 2744 engine-vs-oracle paise comparisons, 0 failures. |
| `backend/core/rate_resolver.py` | D2 single rate resolver over the dimensional grid model (GAP-S2h, s22): STEPS 0-6 + basis gate -> exactly one cell/rule outcome or a categorized HOLD (ResolveHoldCategory). Computes NO money, writes NO rows; reads engine.resolve_config read-only. SINCE s62 (BLESS) this IS the production rate source: engine.calculate_for_policy consumes resolve_rate (lazy import - cycle) for every non-motor, non-code-change policy. s25: STEP 0 resolves the slab via partner_slabs.slab_for. s62: 'ppt' joined _POLICY_FIELDS (Life ppt_band bins Policy.ppt); 'business_type' is a DERIVED input (canonical transaction token via normalize, absent when unrecognised -> HOLD where it matters). |
| `backend/core/normalize.py` | S2 pure name/policy-no normalisers + dedup-key (no Django imports). s25: + normalize_token (vehicle-type trivial canon) + the TRANSACTION_TYPES single source (CODE_CHANGE distinct; unrecognised -> None -> HOLD). |
| `backend/core/misfile.py` | DR-1c (s40): PURE on-disk MIS container sniff (no Django imports) - leading BYTES decide (never the filename): ZIP=XLSX / OLE2=LOUD-unsupported / else delimited text (utf-8-sig->cp1252 ladder, NUL+UTF-16 guards, tab-vs-comma majority vote, csv.reader) -> sheet-like row tuples. Consumed ONLY by recon.parse_mis_workbook; unrecognisable content is a LOUD ValueError, never a guessed parse. |
| `backend/core/source_templates.py` | s71 LAUNCH-BLOCKERS: the inbound closure-export column layouts as TRACKED DATA. TWO layouts since s90, keyed by name in TRACKED, deliberately COEXISTING (the client's export is not a stable format): JULY_HEADERS (s90, verified first-hand against client_data/'Tanish_July_test Files.xlsx' md5 79736475... - same 23 FIELDS as June, four LABELS moved: policy_no/insurer/partner/net_premium; sheet PINNED to 'Master Final Sheet' because the workbook also holds 'final Sheet' with 14 MORE policies, so sheet ORDER is not a contract; `partner` reads column B 'Partner Name' [the client's CLEANED name, which already folds the SIBL spellings into in-house 'Tirupati'] and NOT column C 'Partner Name raw' - a one-line wrong-payout fork, since col C would resolve 8 SIBL rows to the PAYABLE master partner id=9. Pinned by a test). NOT merged into June's map: the two genuinely conflict (neither file carries the other's spellings, matching is byte-exact), June's row is the source_template FK of two CONSOLIDATED batches under on_delete=PROTECT, and re-pointing a template a real book was parsed with is what --update-map exists to make loud. HYBRID_HEADERS - the 23 pairs of the client's real JUNE export, recovered read-only from the local sqlite and re-verified first-hand against client_data/'concord testing data june.xlsx' md5 455ba104...). It existed as ONE ROW of a developer's local database and nowhere else, so the hosted instance could not read the client's file at all. Provenance rides IN the module: column B is LABELLED 'insurer' and holds CUSTOMER names (the file's SECOND header block at sheet row 311 proves it - column AA 'Company Names' is the insurer), the net-premium header carries a LEADING NON-BREAKING SPACE that ingestion's own .strip() normalises away, and customer_name is deliberately UNMAPPED (PII, OQ-9). Headers match BYTE-EXACT (ingestion._get), so a 'tidied' value matches nothing and holds every row - do not normalise them. Pure data: imports NOTHING (not even models); computes no money (seam (a) untouched). Write path = the `ensure_source_template` command. |
| `backend/core/ingestion.py` | S2 M1: parse/validate/resolve/de-dup Excel -> IngestionRow staging -> consolidate to Policy. s25 (S-1, GAP-S2g): captures vehicle_type (col N) + ppt (col R, integral-only) + the HDFC discriminator columns into product_attributes; new fields are part of the duplicate-vs-conflict content sig. s57: + CLOSURE_ROLES / can_close_business (Operations/Finance/Admin, the single source gating BOTH the upload and the consolidate views - the front door writes the Policy rows money is later computed on) + unresolved_masters(batch) (the SERVER-side onboarding rollup: which insurer / partner spellings the masters do not know + the rows waiting on each, partitioning the HELD rows exactly; the Closure screen WORDS it and never rederives the classification) + the product ERROR now NAMES the offending value and distinguishes blank from unrecognised. s59 (master onboarding): + revalidate_batch (the resolve-and-recheck loop - re-runs _resolve_and_dedup, the SHARED staging steps 2-4, over the STORED staged fields; no re-parse, VALIDATED-only [CONSOLIDATED = LOUD refusal, desync], ERROR rows never re-run [a name fix cannot repair source data], idempotent, audited per run) + _sig_money paise-normalised content sigs (a sub-paise parse artifact is unstorable in the 2dp columns so it is NOT a conflict; review-confirmed s59 fix - real one-paise differences still HELD). |
| `backend/core/motor_basis.py` | S-2 (s25): the finance-1.3 motor OD/TP basis matrix as versioned+audited MotorBasisRule config + resolve_motor_basis (unknown/missing -> None -> BASIS hold) + MATRIX_1_3 (pure, DB-free cross-check source). Engine does NOT read it (motor platform-held until bless). |
| `backend/core/partners.py` | s91: + THE PAYABILITY SWITCH - `set_payable` over the new `Partner.is_payable` / `non_payable_reason` (a partner whose policies still ingest, report and reconcile but NEVER earn). It closes what `inhouse_entities` structurally cannot: that module guards CREATES and ALIASES, while master id=9 'BeyondSure Private Limited' ALREADY EXISTED as payable with 18 consolidated June policies. Deleting is the wrong tool (the policies are real source data); the flag is TRACEABLE (one audited `partner_payable_changed` row per flip, before->after, with a reason the DB constraint `partner_non_payable_has_reason` makes mandatory) and REVERSIBLE (the same call with is_payable=True clears the reason and restores computation - proven on the money path, not just the flag). Enforced at exactly TWO points, both refusing rather than fabricating a zero: `calc_runs.classify` (the MINT point, checked FIRST - before the record, because every record-state guard returns early on `record is None`, which IS the in-house shape) and `invoices.generate_batch` (the PAY point, since records can predate the switch). `non_payable_note` is the single source both quote. Reporting/recon deliberately NOT gated - "not paid" must never become "disappeared". U-5 partner-master read services + the PARTNER_EDIT_ROLES / SLAB_ASSIGN_ROLES gates + audited alias add/remove + create_partner (the three money fields MANDATORY). s88 slice 4: + the AUDITED COMMERCIAL CORRECTION route - update_partner_commercials over COMMERCIAL_FIELDS (partner_type / gst_registered / tds_basis / state_code / gstin), validated by the _validate_* functions create_partner also calls (EXTRACTED, never copied), ONE AuditLog row per correction with before->after (partner_commercials_updated), a no-op writes nothing, and a money-steering change returns a recompute WARNING naming the stale cycles - it never re-derives (that is seam (a)). Identity (name / partner_code) is deliberately NOT correctable here. Computes NO money; does NOT import engine.py. |
| `backend/core/partner_slabs.py` | S-6 (s25): effective-dated slab assignment - slab_for (assignment rows AUTHORITATIVE, no cross-arm fallback; legacy FK only for partners with no rows) + audited assign_slab. Consumed by rate_resolver STEP 0. NO real partner assigned. |
| `backend/core/vendor_sync.py` | DR-3 (s39): vendor/partner sync - the real-data on-ramp. stage_payload (parse a /api/vendors/list-shaped payload -> VendorSyncBatch/VendorRow staging + classify NEW/MATCHED/CONFLICT/ERROR; partner_code match FIRST, then ingestion.resolve_partner_detail name/alias semantics; Partner master untouched) + commit_batch (Finance/Admin VENDOR_COMMIT_ROLES, audited, additive-only: create/NULL-code-fill/alias-add; a changed code/gst/type/tds is a CONFLICT NEVER applied; stale-staging flips to CONFLICT; re-commit refused; additive state_code fill via models.state_code_for_name, s49). RE-FIRMED s49 to the REAL /api/vendors/list: envelope `response`, identity keys short_code/organization_name/sales_manager/state/email (the record's human `name` is a CONTACT, unread); the commercial keys re-firmed s68 to the real wire (partner_type Regular/SAAS, GST_registered exact-string, tds_percentage_rate 2/1 -> TdsBasis per finance 2.10, 0 -> unset; a NEW partner missing a reconstructable value stays commit-BLOCKED, never guessed). VendorRow.state carries the state name; commit maps it to Partner.state_code (unknown held '' never guessed). No live fetch (paginated real load = a separate seam-(c) step); computes NO money; does NOT import engine.py. |
| `backend/core/grid_loader.py` | S-3 (s25, GAP-S2i): declarative Excel->D2 block parser (fractions, text-rates, dash=ABSENT, hidden sheets, category lists, anchor checks) + the (a)-(g) machine lints + motor-basis cross-check + persist_draft (DRAFT only, refuses BLOCKING + lossy rates, audits every write). Real books: dry-run only. |
| `backend/core/grid_parse_specs.py` | S-3 (s25): per-book parse specs for the two REAL May-June grid books, every anchor verified first-hand (motor rows DIFFER per book); non-primary blocks ENUMERATED with OQ-15 reasons, never guessed in force. |
| `backend/core/grid_proof.py` | S-3 (s25): the INDEPENDENT cell-by-cell money oracle (no engine import, AST-enforced) - finance-written chain + rounding (b), rate representation EXACT/DISPLAYED as the OQ-15(d) config switch; proven against golden cases + real back-half anchors. |
| `backend/core/grids.py` | S2 M2: rate-grid upload (archive-and-supersede) + rate preview over the LEGACY flat RateGrid - since s62 the engine money path is the D2 grid, so this table feeds ONLY the M2 screen/preview (its own _resolve_rate_rows, moved out of engine.py; D2 migration of the screen = a future slice). Upload is still a money-steering config write -> GRID_UPLOAD_ROLES / can_upload_grid (Finance/Admin, single source; s55). |
| `backend/core/insurers.py` | s59 master onboarding: insurer write services + INSURER_EDIT_ROLES / can_edit_insurers (Ops/Finance/Admin, single source - peer to PARTNER_EDIT_ROLES). add_alias (map a spelling to an EXISTING insurer; GAP-S2f collision discipline incl. inactive-canonical shadowing + dead-alias-to-inactive-insurer, all LOUD) + create_insurer (audited human create; fail-safe: a new insurer has no grid rows so its policies HOLD at rate resolution - creating one can never mint a rate). Supersedes the DR-1b "no write route" pin as an EXPLICIT act; picker auto-creation stays banned. Computes NO money; does NOT import engine.py (seam (a)). |
| `backend/core/recon.py` | S3 M4: insurer-MIS parse -> stage -> match vs Master Payout (3 checks) -> HOLD queue + carry-forward + release. Reads CommissionRecord only (seam (a) untouched). Release is Finance/Admin-gated (can_release / RELEASE_ROLES single source; S6 s17). DR-1 (s35): Check 2 uses a configurable tolerance (recon_config, default 0 = exact -> byte-identical); a per-insurer mapping's pinned insurer is the row default when a MIS has no insurer column; first_held_at is stamped/carried + `escalate_aged_holds` STAGES RECON_HOLD_AGED past the SLA (seam (b), STAGED-only). DR-1c (s40): parse_mis_workbook byte-sniffs the container via misfile.py - real XLSX + HDFC-style TSV-as-.xls + ICICI-style CSV all read through one shared header/row pipeline; text+pinned-sheet or unsupported containers = LOUD ValueError -> run FAILED. |
| `backend/core/document_config.py` | s47 (finance ask 7/8, 2026-07-22): the versioned+audited OUTBOUND-DOCUMENT presentation resolver (HOME_STATE_CODE / HSN_SAC_CODE / PAYMENT_TERMS over models.DocumentConfig) - a THIRD config layer, distinct from the engine ConfigKey (seam (a), never the money path) AND from ReconConfigKey: these decide only what a document PRINTS. NO safe code default ON PURPOSE (there is no defensible guess for "which state are we registered in") - unset resolves to None and the document prints "Not on record". append_config validates LOUDLY at entry (unknown key / empty value / non-statutory state code). Write path today = the `set_document_config` command; no screen yet. |
| `backend/core/recon_config.py` | DR-1 (s35): the versioned+audited RECON-layer threshold resolver (PREMIUM_TOLERANCE / HOLD_SLA_DAYS over models.ReconConfig) - DISTINCT from the engine ConfigKey (never the money path, never on the Calc Config screen). Safe code defaults (tolerance 0, SLA 7d) until finance sets a value (D-4). Computes NO money; does NOT import engine.py. |
| `backend/core/approvals.py` | s88 slice 2: + batch_lock_reason - decide() REFUSES an EDIT or a REJECT on a record whose payout batch has already been acted on (wraps invoices.batch_acted_on via a function-local import so the layering is not inverted; APPROVE/SEND_BACK stay open - they move no money; a DRAFT/GENERATED unsettled batch locks nothing, since re-generating picks the correction up). S4 M5+M10: Pooja->Rashi->Deepak->Finance sign-off state machine (enqueue/decide: APPROVE/REJECT/SEND_BACK/EDIT) + STEP_ROLE_POLICY RBAC + audited money override (EDIT reason MANDATORY + recorded on the audit row, DR-2 s37). DR-5 (s43, D-3): SAME-ACTOR guard in decide - the human whose LATEST prior-step APPROVE moved the record here cannot APPROVE it (403; distinct PERSON per consecutive sign-off, roles unchanged, Admin NOT exempt - a different Admin may sign; REJECT/SEND_BACK/EDIT stay open to the prior signer; no recorded prior signature = no guard). prior_step_approval = the single source (serializer + UI mirror it, never rederive). Writes Approval + AuditLog; never computes a payout (seam (a) untouched). S6: `overview(user)` read aggregation (chain + per-step counts via queue_for_step + my_steps/owner-roles from STEP_ROLE_POLICY) for the Approvals screen; GAP-DR5a (s44): each entry also carries the identity-aware `blocked_for_me` (per-record via prior_step_approval, prefetched; 0 where the role gate already excludes; first step always 0) so the queue-header/stepper counts cannot overstate what THIS user may sign. |
| `backend/core/config_service.py` | U-6 (s27): Calc Config screen services (engine-free). CONFIG_EDIT_ROLES gate (Finance/Admin) + history() (versioned CalcConfig grouped by (key,qualifier); is_current mirrors resolve_config) + motor_matrix() (pinned 1.3 matrix READ-ONLY + loaded flag) + append_config() (append-only, supersede-by-archive, audited via calc_config_created; GAP-S1f qualifier + GAP-S1e <=2dp + first-of-month + >=1000 domain, all LOUD-at-entry; WRITABLE_KEYS is DERIVED - every key whose _ENGINE_STATUS is READ or READ_PAYOUT, i.e. {GST_PCT, TDS_PCT, RENEWAL_HOLD_PCT} today, NOT a literal pair; RETIRED/unread keys shown read-only, no false provenance. Corrected s89: the old "{GST,TDS} only" prose predated E7 adding RENEWAL_HOLD_PCT as READ_PAYOUT and would have sent someone hunting for a write route that already exists). Recomputes NO money; edits the DATA engine.py reads (seam (a) untouched). |
| `backend/core/payouts.py` | S6 M3 read projection for the Master Payout sheet: the COMPOSITE display-status SINGLE SOURCE (calc HOLD x latest ReconciliationItem MatchResult + payout-hold -> reconciled/hold/mismatch/calculated) + reconciliation summary + real audit timeline + cycle scope. Read-only; recomputes NO money; does NOT import engine.py (seam (a) untouched). |
| `backend/core/dashboard.py` | s88 slice 3 (HOLD-AWARE): every payable figure - KPIs, payout-by-partner, commission-by-insurer, EVERY point of the trend series - now foots from payout_holds.contribution via _cycle_view/_contrib_sum, the same function invoices._totals foots a real batch with; a partner whose hold plan REFUSES leaves the payable totals and rolls up as ON HOLD with the refusal sentence verbatim in the needs-attention feed (never overstated, never silently dropped); + the renewal_hold {count, held_amount} KPI rollup. S6 Dashboard read AGGREGATION (spec screen 2): counts/sums over the cycle's CommissionRecords + recon + approvals for KPIs + charts + needs-attention. REUSES payouts.display_status/scope (single source); payable totals sum only reconciled+calculated so held/motor is never folded in (rolls up as an on-hold count). Read-only; recomputes NO money; does NOT import engine.py (seam (a) untouched). |
| `backend/core/audit.py` | S6 M10 Audit Log READ service: the view-role gate (VIEW_ROLES/can_view, Admin/Finance - single source) + filter builder + whole-table facets + page limits for `/api/audit/`. Read-only; recomputes NO money; does NOT import engine.py (seam (a) untouched). |
| `backend/core/reports.py` | s88 slice 3 (HOLD-AWARE): Partner Payout MIS + GST/TDS foot from payout_holds.contribution (_hold_view/_contrib_sum); the MIS gained a 'Withheld (50/50)' column and the GST/TDS taxable base is the PAID half (Q3); a refused partner's row is all dashes with its OWN reason named in the note (_blocked_note - each partner's cause, since the remedies differ). U-9 (s31) M7 Reports & MIS READ service: the six BRD report builders (Partner Payout MIS / Insurance Company Commission / Pending Payout / Error Report / GST & TDS / Recovery-BLOCKED-per-GAP-S5a) as self-describing column/row/totals payloads + partner/insurer/product filters + facets. REUSES payouts (scope/status/recon projection) + dashboard (PAYABLE_STATUSES + aging buckets); totals summed in PYTHON (never DB Sum(), GAP-S1d/OQ-12b). Recomputes NO money; does NOT import engine.py (seam (a) untouched). |
| `backend/core/reports_export.py` | U-9 (s31) openpyxl exports: per-report .xlsx (from the reports.py payload; totals row = the Python sum) + the Master Payout A1b 36-column (A..AJ) workbook (anchored letters verified vs the s21 answer-log; a HELD/motor computed-money column exports the HOLD marker, never a number). K-2 internal artifacts; does NOT import engine.py. |
| `backend/core/invoices.py` | s88 slice 1 (THE LIFECYCLE GUARD): batch_acted_on = the single source for 'this money already moved' (STAGED/SENT/PAID, or a ledger payment / TDS challan / GST deposit); regenerate_block refuses a re-generate on it OR on a run_no>1 supplementary batch, generate_batch denies BEFORE reading the scope with the batch row locked, and can_generate/generate_blocked_reason mirror it so no button 400s. s88 slice 5: + withdraw_batch (STAGED -> GENERATED, Finance/Admin, audited, refused once a settlement is recorded) + withdraw_block / can_withdraw - the way OUT of staging, which was terminal and made the slice-1/2 refusals a dead end. Without it a re-generate silently re-footed a staged, emailed, PAID batch AND deleted the frozen bytes of the advice that was sent. U-10 (s33) M6 Partner MIS & Invoices service (engine-free). INVOICE_GENERATE_ROLES gate (Finance/Admin, single source) + build_index/build_detail (per-partner batch rows: generated/staged/not_generated/on_hold over payouts scope) + partner_mis_document + partner_payout_advice (s47: the instrument finance CONFIRMED 2026-07-22 - a payout advice, not a tax invoice/credit note; place_of_supply resolves intra CGST+SGST / inter IGST / UNKNOWN = split WITHHELD loudly, never assumed - the amount and the net are identical under all three; net RECONCILES to the MIS net; CGST/SGST split exact; non-GST partner shows no GST lines) + generate_batch/stage_batch (audited; on-hold partner REFUSED = LOUD, NO SILENT WRONG PAYOUT; stage = STAGED only, NO dispatch = seam (b)) + send_log. s66 (E7): every builder derives ONE payout_holds plan per partner scope - totals sum per-record CONTRIBUTIONS (paid-half figures for 50/50-held records), both documents print the hold blocks, generate persists the holds in-transaction, and a REFUSED plan renders dash totals + the LOUD reason (never a 500, never an overstated figure). Totals summed in Python (never DB Sum()). Does NOT import engine.py (seam (a) untouched); all writes synthetic/dev (seam (c)). |
| `backend/core/invoices_export.py` | U-10 (s33) openpyxl exports: the Partner Payout MIS .xlsx (held rows export the HOLD marker) + the Partner Tax Invoice .xlsx (from the invoices.py payloads). s66: both workbooks print the E7 hold provenance (advice gross-before-hold -> Less: withheld -> taxable; MIS per-policy withheld block). K-2 internal artifacts; does NOT import engine.py. |
| `backend/core/payout_holds.py` | E7 s66: the 50/50 HEALTH renewal-hold derivation + persistence (engine-free, vars() no-engine-import pin). derive_holds = ONE pure plan per partner scope (Q1 composition: only canonical FRESH health defeats; candidates = payable HEALTH renewals) -> HoldSplit per record (paid_gross = q(G x (100-pct)/100) HALF_UP, held = G - paid EXACT; the paid half re-derives its OWN GST/TDS round-at-END - gst% resolved engine-free at the record's engine as_of, tds% from the record snapshot; a CHAIN-CONSISTENCY BELT refuses stored figures >1 paisa off the re-derivation, protecting audited EDIT overrides). Predicate-fires + pct-unset = LOUD ValueError -> 400, never silent full pay. apply_holds persists CommissionHold rows inside the generate transaction (supersede-on-regenerate; payout_hold_created audited per hold; a RELEASED hold on any member REFUSES re-generate - double-pay guard). RELEASE IS NOT BUILT (Q2 with Rashi); record money never touched. Consumed by invoices.py (totals = per-record contributions) + payouts.payout_hold_5050 (the drawer projection). |
| `backend/core/ledger.py` | E5 accounting ledger (engine-free): a per-payout COMPLIANCE record of what happened AFTER approval - payment made / TDS deposited to govt / GST deposited by a GST-registered partner. LEDGER_EDIT_ROLES gate (Finance/Admin, single source) + index() read projection over PayoutBatches (KPIs + one row per batch, totals summed in PYTHON) + audited record_payment/record_tds_deposit/record_gst_deposit (LOUD-at-entry: no payment on a DRAFT/NULL-total batch, PAID==net / PARTIAL<net, a reference is REQUIRED - recorded never generated; TDS challan + GST period required; non-GST partner CANNOT record a GST deposit). RECORDS facts, computes NO money (reads the batch totals the invoices service already footed; does NOT import engine.py - seam (a)) and EXECUTES no payment (a manual mark-paid, NEVER an NEFT - seam (b)); all writes synthetic/dev (seam (c)). s52: + compliance_history / _history_map (the drawer timeline, from real ledger_* AuditLog rows in the shared AuditEvent shape; embedded per row since /api/audit/ is Admin/Finance-gated) + a `history` key on _batch_row. The SCREEN is BUILT (frontend/src/screens/ledger/, /ledger). |
| `backend/core/calc_runs.py` | s91: SKIP_NON_PAYABLE joins SKIP_REASONS - `classify` checks `policy.partner.is_payable` FIRST, before the record is read, and `_run_one` re-checks it under the row lock (select_related now joins 'partner'). It is the only skip reason that is about WHOSE BOOK the policy is rather than the record's state, and the only one that fires on a policy with NO record - the exact shape the client's in-house rows arrive in each cycle, which every other guard waved through. s64 RUN-SITE: THE PRODUCTION CALC-RUN SITE (the DR-2 requirement, previously an audited event with no site - engine.record_commission had ONE non-test caller, the dev seed). run_cycle(cycle) sweeps the cycle's consolidated policies (scope = policy.ingestion_batch.cycle_month, the payouts.scope_for_cycle path) and calls the BLESSED engine per policy. THE CLOBBER MATRIX is the point: a bare update_or_create would reset an APPROVED record to CALCULATED (destroying the sign-off - enqueue would re-accept it), resurrect a REJECTED one, overwrite an audited EDIT override, or move money under a footed payout batch - so every such state is SKIPPED with a counted reason, and the guards are re-checked INSIDE a per-policy row lock immediately before the write (a scan-time-only check is a check-then-act race against approvals.decide / enqueue / invoices.generate_batch). NOT one long transaction - one short one per policy, so a concurrent approval never blocks behind the sweep. Recon nuance: MATCHED items / released holds are human-verified evidence and protect the record; MISMATCH/NOT_FOUND/PENDING recompute and count `recon_stale` (a blanket any-item skip would be a one-way ratchet forbidding fix-mapping -> recompute -> re-reconcile). Writes ONE calc_run_executed AuditLog row per run (entity 'CommissionCycle'/'YYYY-MM', before/after status counts + the summary). NO auto-enqueue (submission stays a human act). CALC_RUN_ROLES (Finance/Admin) single source. Imports record_commission from engine and NOTHING else (pinned by an import-surface test) - seam (a) untouched. |
| `backend/core/grid_membership.py` | s64 RUN-SITE: the canonical-name -> grid-token MAPPING service. The D2 resolver matches a policy value BYTE-EXACT against MembershipEntry.source_key, and the s62 load stored the RATE BOOKS' short spellings - so real policies (carrying the master's canonical name / a real plan spelling) match nothing and HOLD. add_alias writes the bridge as versioned+audited DATA (an extra source_key -> an EXISTING member token; MEMBERSHIP_ALIAS_ADDED, distinct from the loader's MEMBERSHIP_ENTRY_CREATED so book-loaded vs human-mapped provenance stays tellable apart). NEVER mints a token (member_value must be in the owning dimension's closed vocabulary, else an existing member value), append-only (no edit/delete - supersede by re-loading a corrected table), and LOUD-refuses every ambiguity: no active table, blank inputs, a source_key equal to a member value (the resolver's vocabulary-collision), a same-(source_key,attrs) twin pointing elsewhere, and a plain-vs-plain conflict (which IS the resolver's AMBIGUOUS hold written by hand). Attr-discriminated siblings ARE legal (the HDFC-variant shape) but come back with a WARNING that attr-missing policies now HOLD undecidable. + create_mapping_table (platform-authored tables like sme_sub_line_map) + list_entries (read what is loaded, to author the next pairs). Month-scoped by construction: aliases do NOT auto-carry into a new month's table (re-run per month - an operating rule, not a silent carry). Imports models only. |
| `backend/core/grid_name_maps.py` | s64 RUN-SITE: the DECLARED mapping pairs as tracked data + provenance (map_grid_names prints the why in its dry-run). ONLY pairs whose BOTH sides come from tracked sources (grid_parse_specs' anchor-verified book row labels x canonical insurer names from seed_reference_data OR, since s78, the audited insurer-master creates off Pooja's filled sheet). EXCLUSIONS are stated, never silent: every HDFC health row (the book splits ONE insurer across five rows by plan/preferred/deductible while the master holds one canonical name - a name-only pair would pin every HDFC policy to one arbitrary row's rate), ROW_PA, and the SBI/New-India/United cluster (note: National Insurance is a DIFFERENT insurer from New India - do not map it there). Travel allowlist / SME category / Life plan spellings / the SME segment->sub-line table are named TODO blocks with their owners - unmapped means HOLD, which is the safe failure. s90 (July prep) added FOUR pairs and PAIRS is no longer HEALTH-only: Aditya Birla + Magma HDI + Zurich Kotak -> health rows, and the FIRST TRAVEL pair (Care -> ALLOWED off the loaded C6 allowlist). Each promoted a former exclusion and says why in its provenance - notably Zurich Kotak, whose "rides mail item 4h" note was STALE (item 4h was answered by Pooja's 2026-08-10 sheet fill, recorded as AuditLog id=1882: the master itself aliases 'Kotak Mahindra General Insurance Company Limited' -> Zurich Kotak, so the pair bridges a spelling over an identity we already assert). ROW_SBI_NI_UNITED stays excluded but its REASON changed: New India is now in the master, so the blocker is the CUSTOMER-AGE band (ACTIVE dimension, no BandScheme, no closure file carries age) plus open mail item 25 - mapping it would turn a clear unknown-insurer hold into an age-band hold, which looks like progress and is not. |
| `backend/core/documents.py` | E2 (s54): the document / object-storage SEAM over models.Document - the FIRST durable byte store. store()/load()/latest_for_batch(); the physical backend is config-not-code (settings.CONCORD_DOCUMENT_STORAGE, default DB = bytes in the blob column [durable on Render-free's ephemeral disk]; FILESYSTEM = content-addressed default_storage; a future S3 swaps default_storage via STORAGES with no service change) and RECORDED per row on Document.storage_backend. store() is @transaction.atomic + LOUD-at-entry (unknown kind / empty filename / empty-or-non-byte data) + supersede=True (deletes the batch's prior same-kind docs so growth is bounded) + audits document_stored (sha256 + size - the content hash the parse-and-discard uploads never captured). Consumed by invoices.generate_batch (persists the frozen payout advice + partner MIS) + views.InvoiceDocumentExportView (serves the frozen copy). Computes NO money; imports models ONLY (does NOT import engine.py - seam (a)); storing a K-2 internal artifact is NOT dispatching it (seam (b)); synthetic/dev only (seam (c)). NO role gate / API endpoint this sprint (the write rides the already-gated generate flow; the read the already-authed export) - E3/E4 add DOCUMENT_*_ROLES + a screen. |
| `backend/core/users.py` | U-7 (s28): Users & Roles services (engine-free). USER_ADMIN_ROLES gate (Admin-only, single source) + permission_matrix() (a READ-ONLY capability x role grid DERIVED by calling the IMPORTED gates - approvals.can_act for ADMIN-universality, the *_ROLES sets for the rest - never a redeclared policy) + list_rows() + audited set_active()/set_role() with LOUD guardrails (no self-deactivate/self role-change; last-active-admin protected). Writes user_activated/user_deactivated/user_role_changed AuditLog rows; administers people, computes NO money, does NOT import engine.py (seam (a) untouched); dev/synthetic User rows only (seam (c)). |
| `backend/core/notifications.py` | U-8 (s29): Notifications service (engine-free). emit() STAGES one notification (the ONLY status current code writes - seam (b), NO dispatch path) + apply_filters/facets (feed read + unread/staged totals) + mark_read/mark_all_read (an in-app ack, NOT audited). Callers (recon/ingestion/approvals emit sites) own their wording; this owns the emit/read plumbing. Computes NO money; does NOT import engine.py (seam (a) untouched). |
| `backend/core/{serializers,views,urls,admin}.py` | DRF surfaces + admin for health / M1 / M2 / M3 payouts (`/api/payouts/*`) / M3 dashboard (`/api/dashboard/`) / M4 / M5 (incl. S6 `/api/approvals/overview/`) / M10 audit (`/api/audit/`, read-only, paginated, Admin/Finance-gated) + (S6) session auth (`/api/auth/*`) + read-only calc config (`/api/config/`, reads engine.resolve_config; engine byte-identical) + (U-6) calc-config screen: `/api/config/history/` (versioned rows, all roles view) + `/api/config/append/` (append-only, Finance/Admin, audited, LOUD-at-entry validation) + (U-7) Users & Roles: `/api/users/` (directory + derived permissions matrix) + `/api/users/<pk>/active/` + `/api/users/<pk>/role/` (all Admin-only, audited, guarded, deny-before-write) + (U-8) Notifications: `/api/notifications/` (feed + facets, paginated, all authenticated roles) + `/api/notifications/<pk>/read/` + `/api/notifications/read-all/` (in-app ack; STAGED-only, NO send route - seam (b)) + (U-9) Reports & MIS: `/api/reports/` (picker index + facets) + `/api/reports/<key>/` (one report payload) + `/api/reports/<key>/export/` + `/api/reports/master-payout/export/` (.xlsx downloads, IsAuthenticated, K-2 internal artifacts; a BLOCKED report export is a LOUD 400) + (U-10) Partner MIS & Invoices: `/api/invoices/` (per-partner batch index + KPIs, all roles view) + `/api/invoices/send-log/` + `/api/invoices/partner/<id>/` (drawer) + `/api/invoices/partner/<id>/<mis|invoice>/` (document preview) + `/api/invoices/partner/<id>/<mis|invoice>/export/` (.xlsx, K-2) + `/api/invoices/partner/<id>/generate/` + `/api/invoices/partner/<id>/stage/` + `/api/invoices/partner/<id>/withdraw/` (all Finance/Admin, audited; on-hold partner = LOUD 400; stage = STAGED-only, NO dispatch route - seam (b); withdraw takes a STAGED batch back to GENERATED so it can be corrected, and is a LOUD 400 once a settlement is recorded - declared BEFORE the `<slug:doc>` catch-all so it is not swallowed as a document slug) + (DR-1b s36 + s59) `/api/insurers/` (ACTIVE insurer master read - the mapping editor's pinned-insurer picker) + the s59 master-onboarding writes: POST `/api/insurers/` create + `/api/insurers/<pk>/aliases/` alias-map (both insurers.INSURER_EDIT_ROLES-gated, audited, collision = LOUD 400) + POST `/api/partners/` create (PARTNER_EDIT_ROLES; the three REQUIRED_FOR_CREATE money fields mandatory, missing = LOUD 400 naming them) + `/api/ingestion/batches/<pk>/revalidate/` (CLOSURE_ROLES; re-runs name resolution over STAGED rows). s60: the batch DETAIL payload carries `can_revalidate`/`can_edit_insurers`/`can_edit_partners`, derived per request by CALLING the imported gates (the ledger `can_edit` pattern) - the Closure resolve-UI hides/disables on them, the write views stay the enforcement point. An unknown insurer in an upload/picker is still HELD never auto-created - the write routes are explicit human acts (the mapping list/create/update routes are `/api/recon/mappings/*`, DR-1a) + (DR-3 s39) Vendor sync: `/api/vendors/sync/` (batch list + can_commit) + `/api/vendors/sync/import/` (stage a payload file/JSON body - staging only) + `/api/vendors/sync/<pk>/` (rows + classification) + `/api/vendors/sync/<pk>/commit/` (Finance/Admin, audited, additive-only; conflict/error rows skipped LOUDLY; re-commit = 400) + (E5) Payment ledger: `/api/ledger/` (KPI row + one row per payout batch + filter counts + role-aware can_edit, all roles view) + `/api/ledger/batch/<pk>/payment/` + `/api/ledger/batch/<pk>/tds/` + `/api/ledger/batch/<pk>/gst/` (Finance/Admin, audited, deny-before-write 403; LOUD 400 on a DRAFT batch / missing reference / bad amount / non-GST GST-deposit; records a fact, executes no payment - seam (b)). |
| `backend/core/tests*.py` | Behavior suite (IS the preship gate): tests, tests_engine, tests_ingestion, tests_grids, tests_recon, tests_approvals, tests_api_s2, tests_api_s3, tests_api_s4, tests_api_approvals_overview, tests_api_payouts, tests_api_dashboard, tests_api_audit, tests_api_shell (auth+config), tests_notifications (U-8: emit + all 5 emit sites + feed API), tests_reports (U-9: six report builders + Python-summed totals + motor HOLD marker + Recovery BLOCKED + filters + .xlsx export load-back + auth + no-engine-import), tests_invoices (U-10: index status classification + generate foots + on-hold REFUSED + MIS held-excluded + tax-invoice reconciles + CGST/SGST split + non-GST no-GST-lines + stage STAGED-only + GAP-S5b constraints RED->GREEN + .xlsx load-back + role gate + permission-matrix row + no-engine-import), tests_rate_model, tests_rate_resolver, tests_normalize, tests_ingestion_s1, tests_motor_basis, tests_partner_slabs, tests_grid_loader, tests_grid_proof (+ golden_commission_cases), tests_recon_dr1 (DR-1: tolerance + pending + SLA escalation + recon_config + the 6 per-insurer mappings exercised in each file's TRUE on-disk container + the hold-queue sla_aged contract), tests_recon_formats (DR-1c: misfile sniff/decode/split + text-statement reconcile incl. quoted-comma + LOUD unsupported containers + .csv/.xls-named API uploads), tests_vendor_sync (DR-3: stage/classify matrix + conflict-never-applied + additive commit + gate + matrix row + no-engine-import), tests_ledger (E5: the 2 CheckConstraints RED->GREEN [amount-present-when-PAID/PARTIAL; NA-only-for-non-GST biconditional] + audited record_payment/tds/gst with LOUD-at-entry guards + index classification + Python-summed KPIs + role gate 403 + permission-matrix row + no-engine-import), tests_master_onboarding (s59: insurer alias/create + partner create [each REQUIRED_FOR_CREATE field individually missing = LOUD 400 + nothing written; gst_registered=False is a value] + revalidate [idempotent + audited-per-run + CONSOLIDATED/FAILED refused + ERROR stays ERROR + alias->revalidate HELD->VALID end-to-end + sub-paise-not-a-conflict/one-paise-still-held] + anon/VIEWER-nothing-written gates + permission-matrix rows + no-engine-import), tests_grid_membership (s64: the four GREEN-at-birth mapping-gap PINS [canonical-name vs book-spelling -> the exact per-family hold] + add_alias flipping each to RESOLVED + the refusal matrix + attr-discriminated siblings legal-with-warning + month targeting + the map_grid_names dry-run/apply/abort-whole-on-refusal + the SME segment->sub-line e2e incl. the size split that HOLDs without its discriminator), tests_calc_runs (s64: THE CLOBBER MATRIX - approved/rejected/in-chain/batched/matched-reconciled/released-hold all byte-identical after a run, ALL 8 guards proven load-bearing by neutering them; the write-time locked re-check beating a simulated scan-time race; unmatched-recon recompute + recon_stale; cycle scoping; the calc_run_executed audit shape; role gate 403/401 nothing-written; matrix row; the engine-free command dry-run; a non-object body is a LOUD 400 not a 500; the engine import-surface pin), tests_payout_holds (E7 s66: the S-0 today's-truth pins REWRITTEN into the hold expectations [the sprint's RED->GREEN] + the 5 CommissionHold constraints + the Q1 composition matrix [fresh-health defeats; travel-fresh/portability/blank/other-partner never; explicit-0 holds nothing] + the Q3 split to the paise [odd paisa partner-favorable; gross identity exact; non-GST zero-GST; record money untouched] + the consistency belt [override refuses, 1-paisa drift tolerated] + supersede/RELEASED-refuses-regenerate/audit provenance + both documents incl. xlsx load-backs + the drawer payout_hold API + the no-engine-import pin), tests_hold_aware_aggregates (s88 slice 3: plans_for_scope + the KPI/chart/series/report figures at their CONTRIBUTION + the per-partner refusal path on every surface + a no-holds regression pin), tests_partner_corrections (s88 slice 4: each field corrected+audited, every refusal shape with nothing written, the no-op silence, the recompute warning, the matrix row), tests_partner_payability (s91: the payability switch - defaults + the DB reason constraint RED->GREEN, the audited flip in BOTH directions [reversibility asserted as behaviour], the no-op silence, over-long reason refused not truncated, the calc-run guard incl. the S-0 pin that a record-less policy WOULD have computed + preview counts + a real run writing NO record + guard proven load-bearing by neutering it, the invoices refusal naming the reason with no zero document fabricated, reporting NOT gated, the command matrix, the no-engine-import pin), tests_source_templates (s71: the tracked hybrid map's 23 pairs + every key a real CANONICAL_FIELD + customer_name deliberately absent + ensure_source_template's dry-run default / create+audit / additive merge / operator-added key never removed / a CHANGED key REFUSES without --update-map with nothing written / --update-map audits before->after / actor attribution / unknown template + unknown actor LOUD / no-engine-import), tests_hosted_real (s67: the S-0 pins [seed resets demo creds every run / one cycle_month = one summed sheet / non-ARCHIVED version blocks the load key] + the seed real-data refusal + bootstrap_users [validation matrix, atomicity, no-password-anywhere] + retire_dev_fixtures [dry-run writes nothing, apply deletes+archives exactly, real-marker survival, abort-whole belts incl. real-MIS-run + real-demo-template-upload] + the boot-path pin [startCommand never seeds] + hardening [10h session, SSL-redirect branch both ways, 11th login = 429, XFF spoof cannot mint keys]). |
| `backend/core/management/commands/` | seed_reference_data (insurer master + Customer-Report + Master-Payout templates) + ingest_workbook (local M1 CLI) + recon_demo (M4 demo) + seed_dev_data (S6 SYNTHETIC UI fixtures; dev-only; E5: also generates the payable partners' payout batches + a PaymentLedgerEntry spread across every payment/TDS/GST state) + seed_motor_basis (the 1.3 matrix config) + seed_partner_slabs (the 1.1 slab definitions, NO partner assignment) + grid_dryrun_lint (READ-ONLY real-book parse+lint -> report artifact; never writes the DB) + seed_mis_mappings (DR-1: the 6 per-insurer MIS column maps [Care/HDFC/ICICI/Go-Digit + TATAx2 s37], audited, idempotent) + escalate_aged_holds (DR-1: the RECON-SLA hold-aging sweep) + sync_vendors (DR-3: stage+classify a vendor payload FILE - staging only, commit stays the role-gated API act) + set_document_config (s47: the ONLY write path for DocumentConfig - append-only, audited, LOUD on a bad key / state code / non-first-of-month) + map_grid_names (s64: apply the declared canonical-name->grid-token pairs via grid_membership.add_alias - DRY-RUN default printing per-pair would-add/no-op/REFUSAL/undecidable-warning + the provenance, --apply ABORTS whole before writing if ANY pair refuses, --list prints the in-force tables for authoring the next pairs) + run_calc_cycle (s64: the calc run - DRY-RUN default classifies scope + protected records WITHOUT calling the engine once; --apply runs calc_runs.run_cycle) + bootstrap_users (s67: real-account provisioning from the CONCORD_BOOTSTRAP_USERS env JSON - no-op absent var, whole-payload validation before any write, audited user_bootstrapped, no credential ever logged) + retire_dev_fixtures (s67: the synthetic cleanup + EXPLICIT grid-archive act - DRY-RUN default, FK-safe delete by the seed's own identity only, abort-whole belts against real data, prints the BLESS key-collision table) + set_partner_payable (s91: THE PAYABILITY SWITCH - DRY-RUN default, --off REQUIRES --reason, --on clears it, --list prints every non-payable partner, a no-op writes no audit row, and the dry-run prints the money already attached BEFORE the operator commits) + ensure_source_template (s71: put a TRACKED source_templates.py layout into this database - DRY-RUN default, create-by-name then ADDITIVE key merge, a CHANGED existing key REFUSES unless --update-map and prints before -> after per key [a template quietly re-pointed at another column mis-prices a whole book], audited source_template_created / source_template_map_updated, --list prints the tracked layouts). |
| `backend/core/migrations/` | Schema truth for the DB - always generated, never hand-edited. |
| (M6-M10 outputs/UI) | M5 approvals + M10 audit DONE (S4). M7 Reports & MIS output DONE (U-9, s31: six reports + openpyxl exports); M6 Partner MIS/Invoices DONE (U-10, s33: per-partner payout batches + the partner MIS + self-billing tax invoice + generate/stage-for-send + openpyxl exports). S6 UI: AppShell + Login + Rate Grids + Master Payout + Dashboard + Approvals + Reconciliation + Audit Log DONE (sessions 13-18; Approvals is the first write-from-UI, Reconciliation the first file-upload-from-UI, Audit Log the first role-view-gated screen) + Business Closure (U-3) + Partners (U-5) + Calculation Config (U-6) + Users & Roles (U-7, the first Admin-only screen) + Notifications (U-8, the in-app feed + send log; STAGED-only, seam (b) by construction) + Reports & MIS (U-9, the first export-download screen; K-2 internal artifacts) + Invoices (U-10, the LAST screen; per-partner payout batches + the two branded outbound documents [Partner MIS + self-billing Tax Invoice] + generate/stage; on-hold partner CANNOT generate, stage = STAGED-only seam (b)). EVERY spec'd screen is now built. |
| `frontend/` | React + TS UI (Vite), SCAFFOLDED (session 13). AppShell (rail+topbar+router+theme) + Login + Rate Grids (`/api/grids/`) + Master Payout (`/api/payouts/`, session 14) + Dashboard (`/api/dashboard/`, session 15, the landing screen) + Approvals (`/api/approvals/*`, session 16, the first write-from-UI screen) + Reconciliation (`/api/recon/*`, session 17, the first file-upload-from-UI screen: import panel + reconciliation table + cross-cycle hold queue with a Finance/Admin-gated release; row drawer reuses PayoutDrawer) + Audit Log (`/api/audit/`, session 18, the first role-view-gated screen: Admin/Finance-only append-only compliance timeline with action/entity/actor/date filters + an expandable before->after diff; row deep-links to PayoutDrawer) + Business Closure (`/api/ingestion/*`, U-3; s60 resolve actions: the unresolved-names rollup carries per-name Map-to-existing / create-master modals [the RecordModals recipe under cl-rm-, TOP-anchored so validation growth never re-centers it mid-click - the s60 click-theft find] + the EXPLICIT Re-check act over the s59 revalidate route [never automatic; outcome-toned flash]; actions hide/disable on the server-sent capability flags, pure logic in closureResolveLogic.ts + vitest) + Partners (`/api/partners/*`, U-5) + Calculation Config (`/api/config/*`, U-6) + Users & Roles (`/api/users/*`, U-7 s28, the first ADMIN-only screen: directory + audited activate/deactivate + role reassignment, all confirm-gated + guarded, and a read-only permissions matrix derived from the server gates; nav + route Admin-gated, server-enforced) + Notifications (`/api/notifications/*`, U-8 s29: an in-app feed + send log over staged platform events, Feed/Send-log tabs + a LOUD seam-(b) "no dispatch" banner + read/unread ack + a PayoutDrawer deep-link; STAGED-only, nav open to all roles) + Reports & MIS (`/api/reports/*`, U-9 s31, the first export-download screen: the six BRD reports behind a SegmentedFilter picker + partner/insurer/product au-select filters + one generic self-describing table + payoutStatusMeta chips + a PayoutDrawer row deep-link + Excel export per report + the Master Payout A1b workbook; Recovery renders a scope-honest .placeholder BLOCKED state per GAP-S5a; exports = K-2 internal artifacts, nav open to all roles) + Invoices (`/api/invoices/*`, U-10 s33, the LAST screen: per-partner payout batches [KPI row + All/Ready/On-hold segmented filter + Batches/Send-log tabs + mp-style table] with a shared DetailDrawer, and the two branded OUTBOUND documents [Partner Payout MIS + self-billing Tax Invoice] rendered as pages behind Preview - the one piece with no in-app equivalent [BeyondSure TEXT wordmark placeholder]; generate + stage-for-send are Finance/Admin [ur-style confirm modal, LOUD seam-(b) "nothing dispatched"], an on-hold partner CANNOT generate + a held policy is an em-dash row excluded from the total [NO SILENT WRONG PAYOUT], the tax-invoice net reconciles to the MIS net; nav open to all roles) + MIS Mappings (`/api/recon/mappings/*` + `/api/insurers/`, DR-1b s36, the FIRST Mockup-Spec-Protocol screen: the per-insurer MIS column-mapping editor - All/Active/Archived SegmentedFilter, the four-target chip rule [mapped/pinned calm, optional-unmapped AMBER, required-unmapped RED blocks Save] derived ONCE in mappingLogic.ts for table + drawer, DetailDrawer editor [create=edit form; viewers get it read-only], archive/restore ONLY via a confirmed is_active-ONLY PATCH [no hard delete, no Active toggle]; writes mirror recon.MAPPING_EDIT_ROLES [Operations/Finance/Admin], server-enforced; nav open to all roles) + Vendor Sync (`/api/vendors/sync/*`, DR-3b s41, the SECOND Mockup-Spec-Protocol screen: the staged vendor-payload review - JSON import panel [staging only; Ops/Finance/Admin since s87, the button+panel mirror the server-sent can_import] + newest-first batch strip [Staged/Committed/Failed cards] + 5 count chips + All/New/Matched/Conflict/Error/Committed SegmentedFilter + the 10-column rows table [conflict/error rows LOUD; authored reasons verbatim, derived notes italic] + a DetailDrawer row drawer [current-vs-vendor diff w/ DIFFERS+FILL highlights, additive proposals, raw payload JSON] + the apply/skip commit confirm [mm-modal recipe; skip-list ALWAYS shown; both buttons lock in flight]; the commit bar mirrors the server-sent can_commit [Finance/Admin], other roles get the "Review only" note; vendorLogic.ts = the pure derived-once logic [vendorRowStatusMeta/commitPlan/diffRows] + vendorLogic.test.ts; NOT a partner editor - conflicts resolve on Partners; nav open to all roles) + Payment Ledger (`/api/ledger/*`, E5 s52, the THIRD Mockup-Spec-Protocol screen: the per-payout settlement log - a 5-tile KPI row + All/Paid/Pending/Partial SegmentedFilter + a dense table [Partner / Net / Payment / TDS / GST, three status tracks as chips over their evidence, outstanding-payment rows status-tinted] + a DetailDrawer with three tracks each showing recorded evidence OR a record action [read-only once done, DISABLED-with-reason when NA, offered while owed] + the compliance-history AuditTimeline + a "View payout derivation" deep-link; three record MODALS [payment/TDS/GST] = the vs/ur confirm recipe EXTENDED with the first typed-input fields in the app [capture-phase focus trap so Escape closes the modal not the drawer under it; a rupee-prefixed amount input that GROUPS for display + strips before send; PAID prefills the net]; ledgerLogic.ts = the derived-once tone/glyph + composite-status + client money-validation [+ ledgerLogic.test.ts]; records mirror the server-sent can_edit [Finance/Admin], other roles get the "View only" note; NO pay/send/recalc affordance - seam (b) by construction, the reference is TYPED; nav open to all roles); shared `components/` DetailDrawer + ChainView/AuditTimeline (the Master Payout drawer + Approvals review pane + Reconciliation + Audit Log row drawers render the derivation identically). look from `design-reference/`, content from spec/backend. Toolchain: npm run dev/build/typecheck/lint/test. Consumes the DRF API; conforms to the proposal-built backend, never the reverse. See `frontend/README.md`. |
| `frontend/design-reference/` | Received design handoff (DESIGN_GUIDE + README + UI_INVENTORY + `.dc.html` prototypes + assets) = the SINGLE visual source of truth. ASCII-exempt; do NOT port support.js. |

## End-of-session checklist

```
[ ] Temp files deleted (no temp_*, *.bak, debug_*)
[ ] WORKLOG.md updated: session entry appended, statuses updated in place
[ ] Other docs updated ONLY if their content actually changed
[ ] DEFINITION_OF_DONE.md 5-step protocol executed per completed task
[ ] python scripts/preship.py (full) exit 0 - paste the summary
[ ] No seam touched without sign-off; nothing sent externally
[ ] Commit through the pre-commit hook (never --no-verify)
```
