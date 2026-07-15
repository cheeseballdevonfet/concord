# Sprint: Unblocked omnibus (executor brief)

Authored 2026-07-14, USER-APPROVED 2026-07-14 (session 25 follow-up): the
user asked for ALL remaining unblocked items bundled into one sprint, to
be executed in a fresh chat. This brief IS that bundle, adversarially
verified against the ledger + repo before commit (4 checkers; every
finding folded in). It is large; the item order below is the PRIORITY
order and every item is independently landable and committable. If the
chat must split, stamp progress in this brief + the WORKLOG and the next
chat resumes HERE - never re-plan from memory.

If the OQ-15 written answers land mid-sprint: finish/commit the item in
flight, stamp this brief, and STOP - the load+bless sprint (seam (a),
finance-gated) takes priority in its own fresh chat.

## Why this sprint exists

OQ-15 (the sole written load blocker) is with finance. The groundwork
sprint (s25, DONE) landed everything the load+bless step needs. What
remains unblocked: the 7 placeholder S6 screens, the deferred slices of
the 6 BUILT screens, the S5 output surfaces (M6/M7), audit write-coverage
broadening, and plumbing. None depends on an open finance answer; all
read the spec (PROPOSAL / UI_STRUCTURE) + built backends. Building them
now means the platform is demo-complete when the grid loads.

USER DIRECTIVE (unchanged from s24, binding): build ONLY what is pinned
by the spec or a written answer. Anything whose rule is open stays
unbuilt and HOLDs (scope-honest empty states, never invented content).

## Kickoff decisions (ask the user at session start, BEFORE building)

- K-1 WCAG faint-token conflict (frontend/README.md "DECISION NEEDED"):
  --faint/--faint-2 fail AA contrast vs the frozen palette. Resolve
  BEFORE building 7 more screens that would propagate the failure:
  either the --sub substitution for small captions under a signed-off
  exception, or a palette nudge. Record the decision in the tracker.
- K-2 Seam classification confirm: user-initiated Excel DOWNLOADS of
  SYNTHETIC dev data (U-9/U-10 reports/MIS/audit export) are classified
  internal artifacts, not seam-(b) sends (no platform-initiated
  dispatch). Downloads of REAL payout data remain seam (b)/(c) gated.
  Confirm this classification explicitly at session start.

## Scope - priority order; each item cites its source

- U-1 FOUNDATION PLUMBING (first - later items consume it).
  (i) Output-contract column capture: od/tp/gst money columns (GAP-S2g
  remaining scope; RATE_GRID_MODEL_DESIGN section 8 - Policy.od_amount/
  tp_amount/gst_amount exist, ingestion never populates them) PLUS the
  remaining s21 A1 contract columns with no typed home (WORKLOG s21
  entry: Customer Name, Login Date, NCB, PT, Lead Status, remark -
  plan name/sub-type already land in product_attributes since s25).
  Additive, capture-when-present, NULL stays NULL -> HOLD/blank, part of
  the content sig. NOTE (OQ-9): Customer Name is PII - dev/synthetic
  capture is un-gated, but flag the production PII/retention question to
  the client before real data lands (OQ-9 is "resolve before/during the
  module it gates" - this is that module).
  (ii) API surfacing of the new + s25 fields (vehicle_type/ppt + (i)) in
  BOTH the payout detail/drawer serializers AND the ingestion row/batch
  serializers (all use explicit field lists today; vehicle_type/ppt are
  surfaced NOWHERE - verified).
  (iii) GAP-S2d guard: an ingested policy-no cell arriving as an Excel
  NUMBER >15 digits has ALREADY lost precision (IEEE double) - route the
  row to validation-error/HELD with a fix-it message (re-export as
  TEXT), never de-dup on a corrupted number. (Template lockdown = OQ-5.)
  (iv) Global top-bar search (UI_STRUCTURE global shell; today a
  disabled stub with no backend): a read-only /api/search/ over
  policy-no / partner / insurer + top-bar wiring.
  (v) GAP-CLONE: harden the turn-end Stop-hook command (clone-only,
  backstopped by pre-commit; low effort, do it while passing).
- U-2 AUDIT WRITE-COVERAGE BROADENING (s18 follow-up). AuditLog writers
  today (verified exhaustively): approvals + the s25 grid-loader /
  motor-basis / slab-assignment writes. NOTHING ELSE writes it. Add
  audited writes for: ingestion (batch created/consolidated), recon (run
  created, import, hold release - release_hold records typed
  released_by/at/note fields on the item but writes NO AuditLog row
  today; add one), CalcConfig changes (feeds U-6), legacy grid upload
  (M2 path). The Audit screen's facets are whole-table dynamic so new
  actions surface automatically (verified in audit.py - still re-verify
  in-browser). Lands BEFORE the screens so their writes are born audited.
- U-3 BUSINESS CLOSURE SCREEN (/closure; spec = UI_STRUCTURE screen 3,
  M1). The front door for real data: upload zone -> staging/validation
  panel (valid/duplicate/error counts, grouped errors that explain the
  fix) -> consolidated table -> consolidate action. The ingestion SERVICE
  is complete; the API needs finishing work this item OWNS: a batch LIST
  endpoint (only detail-by-pk exists), a SourceTemplate list endpoint to
  populate the upload template picker (serializer exists, unrouted), and
  the U-1(ii) serializer widening. Second file-upload screen
  (Reconciliation set the pattern); exercises the s25 S-1 fields
  end-to-end. Connected-sources panel (portal/lead-sheet) is
  scope-honest: rendered as designed but marked not-yet-connected (OQ-3).
- U-4 BUILT-SCREEN DEFERRED SLICES (completes the operational core).
  (i) Approvals EDIT money-override, slice 2 (deferred s16): the
  maker-checker UI over the BUILT decide path (EDITABLE_FIELDS,
  BEFORE->AFTER capture, per-decision Approval row + AuditLog - backend
  complete + tested since s12). Seam-(a)-ADJACENT by design: it edits
  audited money SNAPSHOTS through the sanctioned override path, never
  the engine - restate this in the session and do not widen
  EDITABLE_FIELDS.
  (ii) Bulk actions (spec screen 5 + 7): bulk Approve / Send-back on
  selection wired through approvals.decide per record (backend exists).
  "Put on hold" / "Assign" have NO backend action - explicitly deferred
  (new backend design, not this sprint); render honest disabled
  affordances, never dead buttons.
  (iii) Reconciliation deferred slices (s17): the per-insurer
  column-mapping EDITOR as versioned config DATA (the standing OQ-4
  mitigation - insurer MIS formats are unconfirmed, so mappings must be
  operator-editable, never code) + bulk release for the hold queue.
  (iv) App-wide a11y fix: the PayoutTable + ApprovalQueue mouse-only
  row-open pattern (s18 follow-up) made keyboard-reachable.
  (v) Audit Log CSV export (ledger-noted as an internal download, not
  seam (b) - K-2 covers it).
- U-5 PARTNERS SCREEN (/partners; spec = screen 10). Searchable list +
  detail: canonical name, partner type, GST-registered, TDS basis (2.10
  labels), RM, notification emails, renewal-hold flag; alias management;
  slab-assignment panel showing partner_slabs.slab_for provenance +
  audited assign_slab writes (SYNTHETIC/dev partners only - assigning
  REAL partners stays gated on the Partner Data sheet + the SAAS-at-0%
  disposition). NEW BACKEND this item owns (none exists - verified, no
  /api/partners routes): partner list/detail, alias add/archive, slab
  assignment read+write endpoints, all role-gated server-side. Fold in
  GAP-S2f: clean()/validation rejecting an alias whose normalized_key
  collides with a canonical entity (validate at entry, mirrors GAP-S1f).
  Do NOT touch the PartnerType enum/labels - GAP-S1g is bless-sprint,
  full-chain.
- U-6 CALCULATION CONFIG SCREEN (/calc-config; spec = screen 14).
  DONE session 27: config_service.py (Finance/Admin gate + row-level history
  + append-only audited write reusing calc_config_created + WRITABLE_KEYS
  {GST,TDS} only) + GET /api/config/history/ + POST /api/config/append/ +
  the /calc-config screen (two-step confirm gate, engine-read badges,
  read-only motor matrix). GAP-S1e (<=2dp) + GAP-S1f (qualifier) CLOSED-AT-
  ENTRY; a >=1000 domain guard added (500->400). 582 tests, browser-verified
  finance+viewer, engine byte-identical, NO seam crossed. See WORKLOG s27.
  Versioned money-rules as data. NEW BACKEND this item owns: a
  row-level CalcConfig read endpoint (all versions + qualifiers, for
  history/diff - the existing /api/config/ serves only the resolved
  single-cycle snapshot and stays as-is) + an append-only write endpoint
  (Admin/Finance-gated; a new RBAC gate, single source in backend,
  mirrored by the UI; audited via U-2). Edit flow only ever APPENDS a
  new effective-dated row (never edits in place) behind a confirmation
  dialog ("moves real money"). Fold in GAP-S1f (qualifier validated at
  entry - typo rejected, not just held at calc) AND GAP-S1e (its
  condition goes live with this write path: validate tier/TDS values to
  <=2dp at entry so the 2dp explainability snapshots stay faithful).
  TIER_PCT rows are SHOWN but labelled retained-but-UNREAD since s20
  (scope-honest; keeps the /api/config/ no-false-provenance stance).
  Render the MotorBasisRule matrix READ-ONLY - a DELIBERATE conservative
  deviation from screen 14's edit state (the 1.3 matrix is pinned
  verbatim in writing; matrix editing lands with the bless-adjacent
  config story) - do not "fix" it toward the spec mid-sprint. Post-bless,
  changing a blessed GST/TDS % in production is a seam-(a) sign-off
  event; this endpoint is the audited MECHANISM, not an exemption.
  Engine.py is NOT touched; the screen edits DATA the engine already
  reads via resolve_config.
- U-7 USERS & ROLES SCREEN (/users; spec = screen 12, M9, Admin).
  DONE session 28: users.py (USER_ADMIN_ROLES Admin-only gate +
  permission_matrix DERIVED from the imported gates - approvals.can_act + the
  *_ROLES tuples, never redeclared - + audited set_active/set_role with self +
  last-active-admin guards) + GET /api/users/ + POST /api/users/<pk>/active/ +
  /role/ (Admin-only, deny-before-write, audited user_activated/deactivated/
  role_changed) + the /users screen (directory w/ inline role change +
  activate/deactivate, two-step confirm dialogs, read-only permissions matrix;
  nav+route Admin-gated). USER kickoff decision widened the write scope to
  activate/deactivate AND role change (spec "edit"). 603 tests, browser-verified
  admin+finance, engine byte-identical, NO seam crossed; 5-lens adversarial
  review, 8 findings folded. The FIRST Admin-only screen. See WORKLOG s28. User
  list (role, status, activate/deactivate) + a read-only permissions
  matrix derived from the SINGLE-SOURCE role gates (STEP_ROLE_POLICY,
  RELEASE_ROLES, VIEW_ROLES - import, never redeclare). New Admin-gated
  endpoints; server is the enforcement point, UI mirrors.
- U-8 NOTIFICATIONS (/notifications; spec = screen 11, M8).
  DONE session 29: models.Notification + NotificationKind/Severity/Status choice
  sets (STAGED the only reachable status; SENT/FAILED declared-but-unread) +
  migration 0014 + notifications.py (emit + feed read/facets + mark_read/all) +
  the emit sites wired (approvals.decide TODO(M8) CLOSED via _notify_decision;
  recon.reconcile_run summary + release_hold; ingestion.consolidate_batch +
  ingest_workbook FAILED) + GET /api/notifications/ + POST <pk>/read/ +
  read-all/ + the /notifications screen (Feed/Send-log tabs, seam-(b) banner,
  filters, unread ack, PayoutDrawer deep-link; nav+route open to all roles).
  630 tests, browser-verified, engine byte-identical, NO seam crossed. See
  WORKLOG s29. In-app feed + send log, backed by a new Notification model. The
  emit call-sites are NEW WORK this item owns (verified: NO hook code exists
  today - only the TODO(M8) comment in approvals.py): author them in recon
  (mismatch outcomes, hold release), ingestion (batch success/failure),
  and the approvals TODO(M8) site, all creating rows as STAGED. SEAM (b)
  BY CONSTRUCTION: NO dispatch path is built - no SMTP, no send button
  that actually sends; email templates/dispatch land with a future gated
  sends sprint.
- U-9 REPORTS & MIS SCREEN (/reports; spec = screen 9, M7).
  DONE session 31: built to the s30-pinned spec. core/reports.py (six report
  builders + self-describing payload + partner/insurer/product filters + facets;
  imports payouts + dashboard, NOT engine) + core/reports_export.py (openpyxl
  per-report .xlsx + the Master Payout A1b 36-col A..AJ workbook, held/motor money
  -> HOLD marker) + GET /api/reports/{,<key>/,<key>/export/,master-payout/export/}
  + the /reports React screen (SegmentedFilter picker + au-select filters +
  mp-table + payoutStatusMeta chips + PayoutDrawer deep-link + the .placeholder
  Recovery BLOCKED state + Pending aging strip) + nav built:true + route + README
  tracker. TOTALS summed in Python (never DB Sum()). Recovery renders BLOCKED
  (GAP-S5a). 650 tests (20 new), preship 5/0, typecheck/lint/build clean,
  browser-verified all six reports + exports + filters, engine byte-identical
  (md5 9160cd2d...), NO seam crossed. See WORKLOG s31.
  MOCKUP APPROVED session 30 (the in-chat STOP-AND-SIGN-OFF gate PASSED;
  strict-reuse mockup, iterated 3x); WORKLOG s30 PINNED the approved build spec.
  The six BRD
  reports with filter bar (cycle/partner/insurer/product) + result table
  + Excel export (openpyxl download; K-2 classification): Partner Payout
  MIS; Insurance Company Commission; Pending Payout (PROPOSAL: policies
  on hold due to non-receipt of commission from insurers - any aging
  columns are a mockup design choice, not spec-pinned); Error Report
  (mismatch/duplicate/out>in); GST & TDS. The SIXTH (Recovery Amount)
  renders a scope-honest blocked state citing GAP-S5a (no recovery data
  home; no written rule - designing that model is NOT in scope). Also:
  the Master Payout Excel EXPORT to the s21 A1b column contract ("show
  all fields ... as given in the attached Excel"; format workbooks in
  client_data/, READ-ONLY) - U-1(i) feeds the contract columns; columns
  whose money is platform-held (motor) export the HOLD marker, never a
  number. MOCKUP GATE: the report/export layouts are under the same
  UX-charter STOP-AND-SIGN-OFF as U-10 (the s24 follow-up puts ALL
  M6/M7 exports under it) - present mockups in-chat for explicit user
  sign-off BEFORE building. TOTALS RULE (GAP-S1d note + OQ-12(b) exact
  foot-to-the-paise): exported totals sum the per-row Decimals in
  Python - never SQLite Sum().
- U-10 PARTNER MIS & INVOICES SCREEN (/invoices; spec = screen 8, M6).
  MOCKUP APPROVED session 32 (the partner-facing STOP-AND-SIGN-OFF gate PASSED;
  v1..v4 - brand-corrected [Concord in-app only; BeyondSure doc branding ON HOLD,
  a build-time drop-in] + interactive verbatim-production-shell mockup); WORKLOG
  s32 PINS the build spec. Invoice scope decision (user): PARTNER referral invoice
  ONLY - the spec's "insurer commission invoice" is DEFERRED (per-insurer
  aggregation, new model work), a U-10 non-goal. The BUILD is the next fresh chat.
  Partner-facing DOCUMENTS - STOP-AND-SIGN-OFF: present high-fidelity
  document mockups (partner MIS to the A1b contract + invoice) IN-CHAT
  for explicit user sign-off BEFORE building generation. Then: generate
  per-partner payout MIS (paid-out policies only, spec-pinned) +
  invoice, preview, and STAGE for send - staged only,
  confirmation-gated, nothing dispatched (seam (b)). Generation USES
  PayoutBatch, so GAP-S5b lands HERE (its own trigger is "when batch
  generation is built"): constrain non-DRAFT status to non-NULL totals
  + add the supplementary-run escape hatch (sequence/run-no replacing
  bare unique(month,partner)). U-9's TOTALS RULE applies. All generation
  against SYNTHETIC/dev data (seam (c)).

Screens follow the established slice pattern: look from
design-reference/ (the frozen visual authority), content from
UI_STRUCTURE + the built backend, UX_PRINCIPLES finish bar, every state
designed, frontend nav.roles/route guards mirror server gates.
Browser-verify each screen; update the frontend/README.md conformance
tracker per screen.

## Non-goals - blocked or gated; building these would cross a seam or risk rework

- Loading/blessing/freezing REAL grid rows -> OQ-15 in writing (then its
  own fresh-chat sprint using the s25 loader + proof harness).
- Assigning REAL partners to slabs -> Partner Data sheet + SAAS-at-0%.
- ANY engine.py change (motor basis gate, FORCE_NIL/code-change wiring,
  PartnerType/GAP-S1g re-binding, GAP-S2c dimensional keying) - seam (a),
  bless sprint. Engine stays byte-identical; re-verify md5 at session end.
- Actual outbound dispatch of email/MIS/invoice/payout - seam (b).
- The 50/50 release trigger + partner-quarter-segment aggregate
  (GAP-S1j) - with Rashi; renewal-hold records keep HOLDing.
- Recovery/cancellation data model (GAP-S5a) - no written rule; the
  report slot stays scope-honest.
- Rate Grids compare/diff + the legacy grid screen's write actions -
  deferred to the D2 bless-sprint grid screens (building them against
  the legacy flat model now is guaranteed rework).
- "Put on hold" / "Assign" bulk actions - no backend action exists;
  needs its own design (see U-4(ii)).
- Annuity rates, declined/terrorism flagging - with management; affected
  policies HOLD. F4 HDFC-other-5% - still open, carried as a one-line
  confirm in the OQ-15 follow-up mail (finance). Life PLUS - may be
  scrapped.
- Insurer-side broker grids (OQ-16) - user scope decision pending;
  log-only until decided.
- GAP-S2e migration backfill - deferred to OQ-7/first populated deploy.

## Seams for the executing session

Re-confirm all three at session start (every-session rule) + the K-2
download classification. This sprint is designed to cross NONE:
(a) engine.py byte-identical (md5 before/after); the U-4(i) EDIT slice
touches money SNAPSHOTS only, through the s12-built audited override;
(b) nothing sent - notifications and documents are STAGED with no
dispatch path built; (c) client_data/ + Online data Workings/ read-only;
all DB writes synthetic/dev (seed_dev_data fixtures). U-6's config-write
endpoint writes versioned+audited DATA rows in the dev DB only.

## Definition of done

Per item: tests green (RED->GREEN for new validation/lints/services),
migrations additive, full preship exit 0 pasted, browser-verify every
screen (playwright method per memory) with screenshots reviewed, WORKLOG
GAP statuses updated in place (GAP-S1e, GAP-S1f, GAP-S2d guard, GAP-S2f,
GAP-S2g remaining, GAP-S5b, GAP-CLONE, audit-coverage follow-up), session
entry appended, DEFINITION_OF_DONE.md 5-step per completed task, commit
through the pre-commit hook. U-9 and U-10 each require their recorded
in-chat mockup sign-off before their build starts; K-1/K-2 decisions
recorded at kickoff.
