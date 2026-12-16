# PROPAGATION_MAP - the single-source choice sets and every surface that derives from them

> **Extracted verbatim from CLAUDE.md, session 94 (2026-08-12).** 219 lines of
> the root context file. This is the project's most valuable reference and its
> least appropriate always-loaded text: it is consulted when you TOUCH one of
> these sets, not read every session.
>
> **The rule it serves stays in CLAUDE.md** and still binds:
> the choice sets below are SINGLE SOURCES in `backend/core/models.py`
> (TextChoices + APPROVAL_CHAIN) - every downstream layer (serializers, RBAC,
> UI, reports) IMPORTS them, never redeclares. Before shipping anything that
> adds a member to one of these, ask: "will the freshly built output label,
> count, and style the new thing across ALL of the surfaces listed here?"
>
> Add to this file as you discover new parallel lists. Nothing here is edited.

- FULL-CHAIN PROPAGATION: list every parallel hardcoded list / derived
  surface pair here as you discover them. The choice sets below are SINGLE
  SOURCES in `backend/core/models.py` (TextChoices + APPROVAL_CHAIN) -
  every downstream layer (serializers, RBAC, UI, reports) IMPORTS them,
  never redeclares:
    - product line (ProductLine) -> RateGrid + calc basis + the 6 reports
      + dashboards + notifications + (s107 follow-on 21, OPERABILITY-1 B)
      grid_catalog.catalog()['products'] (the universe, sorted by code) ->
      the Rate Grids screen's product groups and its per-product HOLD lines
      (rateGridsLogic.groupByProduct consumes the payload; the retired
      synthesize.ts PRODUCT_ORDER client-side copy is GONE - do not
      reintroduce one).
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
      + grid_month_load.GRID_LOAD_STAGE_ROLES (Ops/Finance/Admin: stage,
      DRAFT-load, abandon a month load) + GRID_LOAD_ACTIVATE_ROLES
      (Finance/Admin: activate it - the act that changes what the engine
      prices from; s107 follow-on 22, PROPOSAL RBAC "Operations upload,
      Finance approve")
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
      + core.permissions.PORTAL_ROLES + InternalSurface/PortalSurface
      (PARTNER-PORTAL-1, s110: Role.PARTNER is a PORTAL-ONLY member - the DRF
      project DEFAULT is InternalSurface, which refuses a partner login AND
      any partner-LINKED account on every internal endpoint; portal views
      declare PortalSurface; tests_portal sweeps every registered route, so
      a new view is inside the fence by default) + portal.TICKET_RESOLVE_ROLES
      (answer a partner request; = adjustments.ADJUSTMENT_RAISE_ROLES, one
      source) + users.set_partner_link/set_role guards (a linked login may
      only be PARTNER; only PARTNER may carry a link)
      mirrored by frontend
      nav.roles/visibleToRole + the App /audit + /users route guards + the
      App PARTNER branch (a partner login routes to /portal only) - server is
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
      READ-ONLY API surface since OPERABILITY-1 (s107 follow-on 20):
      grid_catalog.py labels them via enum(value).label - imported, never
      redeclared; the loader/screens must do the same
    - THE RESOLVER'S PICK RULE, RESTATED (parallel pair, s107 follow-on 20):
      rate_resolver STEP 1 (latest ACTIVE version, effective_month <= as_of)
      and rate_resolver._latest_active (band schemes / membership tables)
      <-> grid_catalog._resolving_version_ids / _latest_active_ids, the SAME
      rule copied read-only so the catalog never imports the money path. A
      change to one REQUIRES the other; tests_operability_hardening.
      CatalogMeaningTests pins the flagged version to the resolver's own
      applied_rules['version']['id']. Semantics stated on the payload
      (resolving_at, slab_is_active): production resolves each policy at
      its own issue date, and a retired slab HOLDs before STEP 1.
    - motor basis axes (MotorVehicleType / MotorPolicyType, s25) ->
      MotorBasisRule constraints + motor_basis.MATRIX_1_3 + the grid
      loader's basis cross-check lint + the ENGINE's step-8 basis gate
      (live since the s107 motor release) + admin; raw
      Policy.vehicle_type / type_of_policy tokens map to these via
      motor_vehicle_rows.RAW_VEHICLE_TYPES / RAW_POLICY_TYPES - DECLARED
      single-source code data (reviewed like grid_name_maps.PAIRS; the
      s25 plan said "versioned grid DATA" and s107 landed it as declared
      maps instead, recorded here so the two claims cannot coexist).
      PARALLEL-LIST GUARD: every vehicle_row token motor_vehicle_rows can
      emit must exist in grid_parse_specs' motor row vocabulary - pinned
      by tests_motor_release.MotorSpecDeclarationTests
      test_every_emittable_token_is_a_spec_row_token; a spec token rename
      without the map goes RED there, never a silent hold-everything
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
      the money path; on the Calc Config screen only as a visibly separate
      section - D-53); safe code defaults until D-4.
      OPERABILITY-1 (s107 follow-on 20) added the WRITE SURFACE: GET
      /api/recon/config/ (resolved values flagged default-vs-configured +
      per-key version timelines) and POST /api/recon/config/append/, gated
      by recon_config.RECON_CONFIG_EDIT_ROLES (Finance/Admin) which the
      permission matrix derives as `recon_config_edit`; the audit action
      recon_config_created was already in the vocabulary. A new key = the
      enum + KEY_UNITS + _default_for + the screen's field set.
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
      list_filter + seed_dev_data's LEDGER_SEED_PLAN spread. The ledger_*
      audit actions (ledger_payment_recorded / ledger_tds_recorded /
      ledger_gst_recorded, and since LEDGER-UX-1 ledger_payment_added /
      ledger_payment_reset - ledger.LEDGER_AUDIT_ACTIONS is the tuple) join the
      audit set (audit.py SCOPE docstring, pinned by tests_audit_coverage +
      types.ts AuditAction + auditActionMeta + its coverage BROADENED list +
      ledger.LEDGER_HISTORY_LABELS for the drawer trail, which also shows
      clear_rehearsal_ledger's LEDGER_REHEARSAL_CORRECTED). E5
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
      + auditActionMeta + its BROADENED test). DocumentKind declares the two
      outbound artifacts (PAYOUT_ADVICE / PARTNER_MIS) plus the one INBOUND one:
      PARTNER_INVOICE, the partner-SIGNED advice PDF (SIGNED-INVOICE-1, s110 -
      the E3 enforcement point this member was reserved for; migration 0047).
      Its role gate is invoices.SIGNED_INVOICE_UPLOAD_ROLES (Ops/Finance/Admin,
      mirrored to the drawer as can_upload_signed; SignedInvoiceView
      re-enforces); the outbound kinds keep their generate-flow gate. E4 adds
      KYC_* at its enforcement point (no false surface)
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
      + hold_release.py (REL-1, 2026-10-08: THE writer of RELEASED, with
      released_adjustment / released_trigger / released_at / notes; the
      shape constraint accepts a batch OR an adjustment as what pays it)
      + payout_holds.py (derivation writes HELD; RELEASED had no writer
      until REL-1 - Notification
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
    - PARTNER-DOC-FMT-1 (2026-10-08): DocumentConfigKey gained
      ENTITY_ADDRESS / ENTITY_GSTIN / ENTITY_PAN -> document_config's three
      readers + resolved(); invoices.partner_payout_advice `recipient`;
      invoices_export's "Our address / Our GSTIN / Our PAN" lines;
      DocumentModal's recipient block; configSectionLogic DOCUMENT_CARDS +
      DOCUMENT_ORDER (an unknown key still renders from its group) and
      types.ts DocumentConfigPayload.resolved. Partner.pan /
      Partner.registered_address ride partners.COMMERCIAL_FIELDS, the
      detail serializer, the advice `supplier` and the Partners drawer.
    - DOCUMENT PRESENTATION CONFIG (DocumentConfigKey, PAY-4 s97) -> every key
      resolves through document_config.py and NOWHERE else. The s97 addition
      ENTITY_NAME is on this map because its absence is exactly what this map
      exists to prevent: the paying entity's name was a hardcoded literal in
      FOUR places at once - invoices.BRAND (now _brand), the advice recipient
      block, the place-of-supply "missing" sentence (a fourth site the audit's
      own three-site count missed), and DocumentModal.tsx's `?? 'BeyondSure'`
      fallback. Surfaces: invoices._brand + partner_payout_advice.recipient +
      _gst_block's missing-clause -> both document payloads' `brand.company` /
      `company_on_record` -> invoices_export (both workbook titles + both
      sub-titles) -> types.ts MisDocument/PayoutAdviceDocument.brand ->
      DocumentModal's Letterhead + brandnote. An UNSET key renders
      document_config.ENTITY_NOT_ON_RECORD, never a default name - there is no
      conservative guess for who is paying.
      OPERABILITY-1 (s107 follow-on 20) added the WRITE SURFACE: GET
      /api/documents/config/ (resolved values with on_record flags, the
      IndianState choices for the state select, per-key timelines) and
      POST /api/documents/config/append/, gated by document_config.
      DOCUMENT_CONFIG_EDIT_ROLES (Finance/Admin) = permission-matrix row
      `document_config_edit`; the audit action document_config_created was
      already in the vocabulary. The set_document_config command remains
      the CLI twin (same service).
    - PARTNER PAYABILITY (Partner.is_payable + non_payable_reason, s91 switch /
      PAY-7 s97 surfacing; a FIELD PAIR, not a choice enum) -> enforced by
      calc_runs (SKIP_NON_PAYABLE, checked under the row lock before the record
      branch) + invoices.generate_batch (LOUD refusal) -> partners.set_payable
      is the only writer, partners.non_payable_note the SINGLE source of the
      refusal sentence -> surfaced by PartnerListSerializer/PartnerDetail
      (is_payable + non_payable_reason), PayoutRowSerializer.non_payable
      (quoting non_payable_note verbatim), invoices._partner_row + the drawer's
      partner block -> types.ts InvoiceRow.is_payable / NonPayableFlag ->
      InvoiceTable's NON-PAYABLE chip + PayoutTable's NOT PAYABLE chip. It sat
      ENFORCED and INVISIBLE for six sessions (AUD-P6-001): a rule no screen
      shows reads as the platform silently skipping a partner.
    - RULE-PRICED RECORD (s101, D-26 amended; derived off the stored
      applied_rules provenance, not a stored flag) -> rate_rules.flag_for is
      the SINGLE predicate ("a terminal RateRule replaced the grid's answer")
      -> PayoutRowSerializer.rule_priced + CommissionRecordApprovalSerializer
      .rule_priced -> types.ts RulePricedFlag (PayoutRow / ApprovalQueueRow)
      -> PayoutTable's BY RULE chip (.mp-rule, the HOLD hue) + ApprovalReview's
      rule note (.ap-rule-priced). It informs and never blocks: the chain IS
      the review Pooja asked for. Adding a surface that shows a rate must
      show this beside it, or a 5% no grid cell explains reads as a bug.
    - RUN-SITE HOLD GUARDS (calc_runs._run_one, applied AFTER the engine and
      in this order: zero sweep -> zero premium -> twin premium -> Fire
      remark -> multi-year base -> cancellation -> PA row (s102; the two
      premium guards s107 follow-on 45); each guard is ONE predicate module
      - zero_sweep / zero_premium_guard / twin_premium_guard / remark_guard
      / multi_year_guard / cancellation_guard / pa_guard .flag_for - and
      each carries its own HOLD PREFIX + RunSummary counter + as_dict key:
      ZERO PAYOUT HELD FOR REVIEW / ZERO_PREMIUM_HOLD_PREFIX +
      zero_premium_held / TWIN_PREMIUM_HOLD_PREFIX + twin_premium_held /
      F-4 / MULTI_YEAR_HOLD_PREFIX + multi_year_held /
      cancellation_guard.HOLD_PREFIX + cancelled_held / PA_ROW_HOLD_PREFIX
      + pa_row_held). A new guard joins that chain, its
      counter joins RunSummary, and its prefix is documented here. The hold
      reason is rendered verbatim (ChainView / PayoutDrawer), so no frontend
      copy exists to drift. the standing act scripts (s98 / s99 /
      sme_subline) loop over as_dict so every counter prints; the older
      one-off acts (s101 / s102 / s104) hardcode lists that stop at
      pa_row_held - HISTORICAL, not re-touched - and
      `frontend/src/api/types.ts CalcRunSummary` mirrors as_dict INCLUDING
      the guard counters (it did not, for any guard, until the s102
      review). A guard is ALSO re-checked at APPROVE: approvals.
      RUN_SITE_GUARDS (zero premium, twin premium, remark, multi-year,
      cancellation, PA - the zero sweep has its own token-acknowledged belt) runs each flag_for on the record as it is
      NOW and refuses, so a record computed before a guard existed cannot
      collect sign-offs; `RunSiteGuardBeltTests` pins the tuple against
      _run_one's order and `RunSummaryShapeTests` pins as_dict's keys.
    - `Type of Policy` (product_attributes['type_of_policy']) is read by
      THREE layers, each normalising its own way and all case/whitespace
      tolerant: ingestion.TYPE_OF_POLICY_PRODUCT_OVERRIDES (normalize_name,
      exact key), membership match_attrs (casefold + collapsed whitespace,
      s99) and pa_guard (regex, 'accident' anywhere / whole-word PA|GPA).
      Since s102 the override table does NOT list group PA (it is SME
      business, D-37); adding a key there must be matched by the row that
      the target grid's membership table needs, or the policy prices on the
      insurer's ordinary row.
    - AUDITED MONEY EDIT (s102 review, the UI lens): approvals.decide(EDIT)
      replaces a record's money set; until s102 the edited 4% rendered
      exactly like a grid 4% (`4% - SME-2026-07`) with the before/after in
      the history payload and on no screen. ONE verdict,
      approvals.money_edit_for(record) -> `money_edited` on
      PayoutRowSerializer / CommissionRecordApprovalSerializer /
      PayoutDetailSerializer (via inheritance) -> types.ts MoneyEditedFlag
      on PayoutRow + ApprovalRecord -> ChainView (the Referral-rate and
      Net-payable rows say "EDITED at <step>, was <x>"), ChainView.
      ProvenanceNotes (the note block, shared by PayoutDrawer and
      ApprovalReview), PayoutTable (`.mp-edited` chip), ApprovalQueue
      (`.ap-edited-tag`), ApprovalReview.DecisionHistory (the BEFORE ->
      AFTER diff of every EDIT row, `.ap-history-diff`), AND (s102
      follow-on 3 - the round-4 export lens found it missing) the Master
      Payout XLSX export, `reports_export._master_grid_ref` -> column AJ
      'Rate Grid' reads `<label> - by rule <code>` / `<label> - EDITED at
      <step>, was <x>%` (pinned:
      tests_reports.ExportTests.test_master_payout_export_says_when_a_rate_is_an_edit_or_a_rule).
      A surface that shows a figure shows this beside it; the grid label
      stays because the cell is still the provenance. BY DESIGN NOT here:
      the partner-facing payout advice (`invoices.py` 'Rate' column) prints
      the figure paid and nothing about how it was set - internal
      maker-checker provenance never leaves the building on a partner
      document. Rule-priced figures got the same drawer
      treatment (ProvenanceNotes + "by rule <code>" on the chain row) -
      before s102 the payout drawer said `5% - HLT-2026-07` for a rule.
    - THE OVERRIDE LIFECYCLE (s102 follow-on 3, the lifecycle lens):
      approvals.decide refuses the FINAL step's APPROVE by the actor of the
      latest money EDIT (`_latest_money_edit`); re-derives an EDITED
      record's figures with engine.compute_amounts at APPROVE
      (`figures_off_formula`) and refuses any that differ - COUPLING: the
      base is policy.net_premium, as engine.calculate_for_policy uses
      today; a motor OD/TP base (D-03) or a divided multi-year base (MY-1)
      must teach figures_off_formula the same base the day it is built, or
      every such EDITED record is refused at approval; a first-step
      SEND_BACK clears current_step (the record returns to the run; the
      review screen's button says "Send back to calculation" and
      gating.isFirstStep only words it); `_apply_edit` records only fields
      that changed and refuses an EDIT that changes nothing;
      money_edit_for's `before` is the PRE-OVERRIDE figure and an override
      the record no longer carries is not reported. Surfaces that read
      `money_edited` need no change - the dict's shape is the same.
    - ONE CLOCK: every time a screen shows is India time. `lib/format.ts`
      is the one place a screen turns a server timestamp into words
      (indiaTime / indiaDate / dateTimeShort / dateTimeLabel /
      dateTimeFull): a stamp WITH an offset ("Z", "+00:00", "+05:30") is
      converted to Asia/Kolkata, one without is kept as written. A screen
      never slices `x_at.slice(0, 10)` itself (UPLOAD-TIME-UTC-1, s115:
      the upload list read 08:17 for 13:47 IST; pinned by format.test.ts
      "server times read as India time" and trackerLogic /
      gridLoadsLogic / layoutsLogic tests). The server still sends local
      time where it can (timezone.localtime), so the API reads like the
      screen: payouts.audit_timeline (pinned:
      tests_approvals.MoneyEditFlagTests.test_timeline_and_history_share_one_clock),
      ledger._history_event (tests_ledger.test_history_when_is_local_time),
      grid_month_load / template_edits `_when`, statement_rows (pinned:
      tests_statement_rows.IndiaTimeTests). A date the SERVER formats
      (strftime) must localtime first - the screen cannot fix it
      (statement_rows' unmatched report `uploaded`, pinned by
      tests_unmatched_report.test_the_upload_date_is_the_india_date).
      Still UTC on the wire, right on screen through format.ts:
      adjustments, config_service / document_config / recon_config,
      grid_catalog, hold_release, invoices, payouts drawer fields, portal,
      statement_tracker, statement_withdraw, views `last_run_at`. Known
      and left: the audit CSV export (views.py) writes offset-suffixed UTC
      - correct, machine-read, not a screen; notifications show the
      browser's own zone (`toLocaleString`).
    - DOCUMENT COLUMN KINDS (parallel list, NOT a choice enum; s107
      follow-on 19, MOTOR-MIS-1): invoices.py TEXT/INT/MONEY/PERCENT/STATUS/
      TAG are the `kind` vocabulary of every MIS document column ->
      frontend types.ts MisDocColumn.kind (the union MUST list every
      member) -> documentLogic.misCellText/misCellClass (how each kind
      renders: money/percent/tag dash on a held row, tag as the
      monochrome chip, text wraps) -> invoices_export.build_partner_mis_xlsx
      (_MONEY_KINDS get number formats; 'int' right-aligns; anything else
      writes as text, so an UNLISTED kind silently exports as text - add it
      to the export's branches if it needs more). Adding a kind = all four
      sites + a documentLogic test.
    - GRID VERSION STATUS (GridVersionStatus DRAFT/ACTIVE/ARCHIVED; s107
      follow-on 21) -> grid_catalog `status`/`status_label` -> frontend
      types.ts GridVersionStatus union -> rateGridsLogic.statusMeta (the chip
      vocabulary AND the detail banner sentence per status, ONE exhaustive
      switch - TypeScript goes RED on a new member; the banners were moved
      into it after the refuter round found them as bare if-branches) +
      GRID_FILTERS (which statuses get a filter segment: a new status is
      listable but NOT filterable until added). Adding a status = the union
      + statusMeta + (if it deserves a segment) GRID_FILTERS.
    - GRID LOAD STATUS (GridLoadStatus LINTED / REFUSED / DRAFTED /
      ACTIVATED / ABANDONED; s107 follow-on 22, OPERABILITY-1 C) -> the
      GridLoadBatch.status column -> grid_month_load's state machine (which
      status each of stage / load_draft / activate / abandon accepts and
      produces) + allowed_actions (the server-sent per-batch flags the
      screen mirrors) + batch_row's status_label -> the Grid Loads screen's
      chip vocabulary (mockup OPS-C). Adding a status = the enum + the
      state machine + allowed_actions + the screen's meta map. The module's
      AUDIT ACTIONS are the tuple grid_month_load.GRID_LOAD_AUDIT_ACTIONS
      (GRID_LOAD_STAGED / DRAFTED / ACTIVATED / ABANDONED +
      MEMBERSHIP_TABLE_ARCHIVED) -> audit.py SCOPE docstring (pinned by
      tests_audit_coverage) -> types.ts AuditAction -> auditActionMeta.ts
      KNOWN (+ its test list). The refuter round found the first cut had
      written the four codes without registering them - and that
      BAND_SCHEME_SUPERSEDED (LIFE-PPT-1) had slipped the same list;
      both registered s107 follow-on 22. SCREEN (s107 follow-on 23):
      types.ts GridLoadStatus -> gridLoadsLogic.ts `loadStatusMeta`
      (exhaustive switch: chip + head hint + terminal flag; Refused is the
      ONLY red) and `stepsFor` (which timeline the head draws per status).
    - GRID LOAD SHAPES (VOLUME-LOAD-1, 2026-12-15): the layouts the screen
      offers are `grid_month_load.offered_shapes()` = grid_parse_specs
      .DECLARED_SHAPES + grid_slab_specs.VOLUME_SHAPES, in that order.
      A new layout is added to ONE of those two lists and nowhere else.
      How many files a layout takes is `shape_files()` (one, or one per
      `parts` entry) -> the index's `shapes[].files` -> types.ts
      GridLoadFileSlot -> gridLoadsLogic.ts `shapeFiles` -> one dropzone
      per slot; the upload fields are file, file_2 ... up to
      grid_month_load.MAX_FILES. The screen never lists layouts or file
      counts of its own. A grid type made on first stage is declared in
      grid_month_load.SLAB_SEEDS (from grid_slab_specs.VOLUME_SLAB).
    - LINT SEVERITY (grid_loader.SEV_BLOCKING / SEV_WARN / SEV_INFO; s107
      follow-on 23) -> grid_month_load's counts / findings -> types.ts
      LintSeverity -> gridLoadsLogic.ts `SEVERITIES` (list order) +
      `severityMeta` (BLOCKING alone takes the hold treatment); a severity
      the union does not know renders AS its code, never dropped. The
      screen's client-side mirrors: `TEXT_MAX` = grid_month_load.NOTE_MAX
      (500, a note or an abandon reason); the file cap is READ off the
      index (`max_book_bytes`), never hard-coded (`DEFAULT_MAX_BOOK_BYTES`
      only until the index arrives); the .xlsx rule mirrors the loader's
      openpyxl-only read.
    - RECOVERY STATUS + CANCELLATION SOURCE (GAP-S5a R1 / D-61, s107
      follow-on 35; models.RecoveryStatus NOTHING_PAID / OPEN / APPLIED /
      RECOVERED_DIRECT / WRITTEN_OFF and models.CancellationSource
      INSURER_STATEMENT / CLOSURE_SHEET / PARTNER / OTHER) -> both pinned by
      CheckConstraints (recovery_status_valid, cancellation_source_valid) +
      the money-matches-status constraint (NOTHING_PAID carries NULL money,
      every other state carries the paid net); `recoveries.index` ships
      both vocabularies as `statuses` / `sources` so the screen renders
      from the server's list, never its own; `recoveries.totals` groups by
      status (_OWED = OPEN, _CAME_BACK = APPLIED + RECOVERED_DIRECT) - a NEW
      status must be placed in one of those groups or it silently counts
      as neither; the Recovery Amount report's `status` column and the
      dashboard `kpis.recovery` rollup read the same totals(). The run-site
      hold for a cancelled policy is `cancellation_guard.HOLD_PREFIX`,
      re-exported as calc_runs.CANCELLED_HOLD_PREFIX (one string). R2 (s107
      follow-on 36): APPLIED's ONLY writer is invoices.generate_batch via
      recoveries.apply_to_batch (and back to OPEN via unapply_from_batch on
      a re-generate); the audit tuple is FIVE actions (+ RECOVERY_APPLIED /
      RECOVERY_UNAPPLIED, named in audit.py's SCOPE, pinned); the D-35
      flag is a READ (`is_direct_due` against DIRECT_RECOVERY_AFTER_CYCLES,
      shipped on the index as `direct_recovery_after_cycles`) - the index
      row's `direct_due`, the report's `carried` column + status text, and
      totals()'s carried_count / direct_due_count / direct_due_net all read
      it. `_scope(cycle)` is "live in the cycle": its own recovery_cycle OR
      an OPEN row carried in from an earlier one. SCREENS (REC-1, s107
      follow-on 40): the chip vocabulary is `lib/recoveryLogic.
      recoveryStatusMeta` (one function; the label is the server's cell
      text, `loud` = the red D-35 state); the Recovery report's `status`
      column is kind `status` with the text in the cell and `row.loud`,
      rendered by the generic ReportTable through its `statusMeta` prop
      (the payout reports keep payoutStatusMeta); `reports_export` writes
      the cell text for a status column; the dashboard tile reads
      `kpis.recovery` (RecoveryTotals); the record drawer reads
      `PayoutDetail.cancellation / payout_batch / can_record_cancellation`
      (serializers.PayoutDetailSerializer + the view). A NEW status must
      get a chip entry in recoveryStatusMeta or it renders as the neutral
      fallback with its raw code.
    - PAYOUT BATCH AMOUNT PAYABLE (GAP-S5a R2, s107 follow-on 36;
      `PayoutBatch.total_recovered` + the `amount_payable` property = the
      members' net less the recoveries netted in). EVERY surface that states
      what a partner is PAID reads the property, never re-subtracts:
      invoices._partner_row (`recovered` / `recoveries_count` /
      `amount_payable`), build_detail (`net.recovered`, `net.amount_payable`,
      the `recoveries` block), partner_mis_document + partner_payout_advice
      (`recoveries` block via _recovery_block, `amount_payable`; net_payable
      STAYS the members' net and the advice still reconciles to the MIS on
      it), invoices_export (RECOVERY_LABEL / AMOUNT_PAYABLE_LABEL /
      RECOVERY_BLOCK_TITLE on both workbooks), send_log rows, the
      payout_batch_generated audit row, ledger._batch_row (`recovered`,
      `amount_payable`) + index KPIs (recovered_total / payable_total) +
      record_payment's bound, admin.PayoutBatchAdmin.list_display, and the
      frontend LedgerRow / InvoiceRow / InvoiceDetail / PayoutAdviceDocument
      / SendLogRow types with ledgerLogic.settleFigure. Before generation the
      figure is the LIVE selection (recoveries.select_for); after, the
      persisted batch. A new "what is paid" surface must read the property
      and print the deduction beside the net, never a net that silently
      shrank.
    - REQUIRED FIELDS (F-9a, s107 follow-on 37; `ingestion.REQUIRED_FIELDS`)
      -> the front-door gate itself (`ingestion.REQUIRED_CHECKS`, one check
      per member, import-time refusal on drift) -> template_edits (required
      vs optional severity; the proposal payload's `required_fields`) ->
      the ERROR item strings unresolved_names parses for the client export
      (`_FIELD_LABELS`, `_MISSING_PREFIX`). Adding a required field = add
      its check AND its client-facing label, or the export prints the raw
      item verbatim (by design, never swallowed).
    - AGING BUCKETS (F-9b, s107 follow-on 37; `dashboard.AGING_BUCKETS`) ->
      `dashboard._bucket` (returns members only) -> `dashboard._hold_aging`
      -> `reports._pending_payout` (built from the tuple at call time) ->
      the frontend reads labels off the payload (`AgingBucket.bucket`), with
      ONE client-side literal: the `'90+'` emphasis in
      `frontend/src/screens/dashboard/parts.tsx` (AgingBars). Renaming the
      oldest bucket must touch that literal too.
    - TEMPLATE PROPOSAL STATUS (TemplateProposalStatus PROPOSED /
      APPLIED / DISCARDED; s107 follow-on 24, OPERABILITY-1 D) -> the
      TemplateProposal.status column -> template_edits' guarded
      transitions (which status apply / discard accept and produce) +
      allowed_actions (the server-sent per-proposal flags the screen
      mirrors) + proposal_row's status_label -> the Upload layouts
      surface's chip map (mockup OPS-D). Its AUDIT ACTIONS are the tuple
      template_edits.TEMPLATE_AUDIT_ACTIONS (source_template_proposed /
      source_template_proposal_discarded, plus the two the
      ensure_source_template COMMAND also writes -
      source_template_created / source_template_map_updated, deliberately
      shared so one template's history is one story) -> audit.py SCOPE
      (pinned by tests_audit_coverage) -> types.ts AuditAction ->
      auditActionMeta.ts KNOWN (+ its test list).
    - CANONICAL POLICY FIELDS (ingestion.CANONICAL_FIELDS +
      REQUIRED_FIELDS; s107 follow-on 24) -> SourceTemplate.column_map's
      key vocabulary -> template_edits._clean_map (an unknown key is a
      LOUD 400, never a stored key that reads nothing) + the
      required_field_unmapped finding -> the index payload's
      `canonical_fields` / `required_fields` -> the screen's field rows.
      The screen NEVER enumerates the vocabulary; adding a canonical field
      means ingestion only. The
      ATTRIBUTE split rides the same payload (`attribute_fields`, from
      ingestion.ATTRIBUTE_FIELDS): the Upload layouts section MARKS those
      rows and never re-derives which names they are.
    - TEMPLATE PROPOSAL STATUS, SCREEN HALF (s107 follow-on 25) ->
      layoutsLogic.ts `proposalStatusMeta` (exhaustive switch; Applied is
      the only green, and nothing here is red because a discarded proposal
      changed nothing) + `proposalSteps`. The diff's four groups are
      layoutsLogic.DIFF_GROUPS, keyed on template_edits' own diff keys
      (added / repointed / unmapped / settings_changed) - renaming one
      there is a compile error here.
    - LINT SEVERITY, SECOND SPELLING (template_edits.SEVERITIES BLOCKING /
      WARN / INFO) - the same three words as grid_loader's SEV_*, on a
      different surface; the two are deliberately separate constants
      (different modules, different findings) but MUST stay the same three
      words, because one screen vocabulary covers both.
    - RATE BASIS SHORT WORD (RateBasis NET/OD; s107 follow-on 21) -> the
      cells table's rateGridsLogic.BASIS_SHORT / basisShort ('Net' / 'OD';
      an UNKNOWN code prints AS its code, never a silent 'Net') with the
      server's basis_label on the chip title; the Partner Payout MIS prints
      the same word from invoices._base_tag. Both render through the shared
      `.basis-chip` (components.css). Adding a basis = the enum + the two
      short-word sites.
    - CONFIG-STORE KEYS (ReconConfigKey, DocumentConfigKey; s107 follow-on
      21, OPERABILITY-1 A) -> recon_config.history / document_config.history
      (one group per key, key_label = the long statutory label) -> the Calc
      Config screen's configSectionLogic THRESHOLD_CARDS / DOCUMENT_CARDS
      (short card title + unit hint + the INPUT KIND: rupees / days / text /
      state select) + DOCUMENT_ORDER (presentation order) +
      documentValue / thresholdResolvedValue (which `resolved` field carries
      the in-force figure). An UNLISTED key still renders (server label,
      text input, resolved from its current row) but with the long label and
      no unit hint - adding a key = the model choice + the service unit/default
      + the resolved dict + these client maps. ALSO a mirrored pair:
      configSectionLogic.validateValue holds twins of the server's entry
      rules for instant feedback only - TEXT_MAX = document_config.VALUE_MAX
      (200), FORMULA_LEADERS = document_config.FORMULA_LEADERS, and the 4-dp
      cap = recon_config's QUANTUM places; the server is the enforcement
      point and its 400 renders verbatim. Change one side, change the other.
    - THE HEALTH-PA SEGMENT (PA-1 / D-60, s107 follow-on 33) ->
      `normalize.HEALTH_PA_SEGMENT_KEYS` is the ONE home for all four hyphen-spacing variants.
      Readers: `ingestion.SEGMENT_PRODUCT_OVERRIDES` (built from it - the
      row goes to HEALTH), `rate_resolver._raw_input('health_pa_segment')`
      (the TOTAL derived boolean - the row goes to ROW_PA), and the 20
      generated `grid_name_maps._HEALTH_PA_SOURCES` pairs keyed on that
      boolean. A THIRD spelling of the segment is added in normalize and
      nowhere else; a test pins that every key maps to HEALTH at the front
      door and reads True in the resolver.
    - MEMBERSHIP CONDITION KEYS (`MembershipEntry.match_attrs`) now resolve
      through `rate_resolver._raw_input` (s107 follow-on 33): a key may be a
      product_attributes name (as always: type_of_policy, plan_name), a
      Policy FIELD in `_POLICY_FIELDS` (segment, plan_type, insurer, ...) or
      a DERIVED token (health_pa_segment, business_type, vehicle_row). TWO
      CONSEQUENCES for anyone declaring a pair: (a) a product_attributes
      key that COLLIDES with a `_POLICY_FIELDS` name now reads the Policy
      field - none collide today (ATTRIBUTE_FIELDS vs _POLICY_FIELDS are
      disjoint; keep them so); (b) a condition keyed on something that can
      be ABSENT is undecidable for policies lacking it and HOLDS them - key
      on a TOTAL derived boolean where the condition must sit beside every
      insurer's ordinary entry.
    - `Policy.segment` / `IngestionRow.segment` are POPULATED from s107
      follow-on 33 (fallback to the product cell when a layout maps no
      `segment` key; `scripts/pa1_apply.py` backfills history). Surfaces
      that assumed segment is always '' - none found - would now see
      'Motor' / 'Health' / 'SME' / 'Health-Travel' / 'Sme' / 'Health-PA'.
      `_content_sig` compares it, so a book loaded before the backfill and
      re-uploaded after the code change conflicts on every row until the
      backfill runs (loud, correct, the act closes it).
    - CANDIDATE-SET READINGS (s101; WIDENED s107 follow-on 31) -> the
      resolver's `applied_rules['membership_candidates']` + `rate_cell=None`
      on an agreed record -> read by payouts.rate_grid_ref (version from
      applied_rules), zero_sweep._unexplained_provenance (names the readings)
      and remark_guard.resolved_sub_lines (every candidate is a row it was
      priced on); written by grid_membership.add_alias(alternatives=) /
      grid_name_maps.NamePair.alternatives / map_grid_names (both the plan
      and the apply call - the s101 command test caught the apply call
      missing it); SHOWN by admin.MembershipEntryInline (the review found
      it hiding the set as a single-row pin) and map_grid_names --list. A
      surface that shows an entry shows the whole set; a surface that
      assumes "CALCULATED => one rate cell" is wrong since s101.
      **A CANDIDATE SET IS NO LONGER MEMBERSHIP-ONLY (s107 follow-on 31):**
      any dimension whose derivation can enumerate a CLOSED set of readings
      may carry `_DimDerivation.candidates`, and the first non-membership
      one is `vehicle_row` (motor_vehicle_rows.vehicle_row_candidates - the
      Go Digit two-wheeler TP split). Consequences for a surface: the
      `membership_candidates` KEY NAME is stored on live records and stays
      as it is, so read it as "candidate readings", not "a membership
      lookup"; the disagreement HOLD's category now follows the dimension
      KIND (DIMENSION for a derived one, MEMBERSHIP unchanged for s101,
      MATCH when kinds are mixed), so anything keyed on that category must
      accept DIMENSION here; and the per-reading provenance carries
      `reading=` always, `membership=` only for a real membership lookup.
      Adding a candidate set to a NEW dimension means checking each of
      those three. Every
      reader of a table's member values goes through
      MembershipEntry.member_values() (resolver SCOPE universe,
      grid_membership legal tokens / collision check, list_entries).
    - BATCH STALENESS (PAY-1 s97; derived, not stored) -> invoices.batch_drift
      is the SINGLE source, fed by invoices.members_by_batch for whole-cycle
      callers -> invoices.build_index (row drift_reason + the `stale` KPI),
      invoices.build_detail (drift_reason + stage_blocked_reason + can_stage),
      invoices.stage_batch (the REFUSAL), ledger._drift_map -> every ledger row
      + the `stale_count` KPI -> types.ts InvoiceRow.drift_reason /
      LedgerRow.drift_reason / InvoiceKpis.stale / LedgerKpis.stale_count ->
      the Invoices cycle banner + KPI tile + InvoiceTable chip + LedgerTable
      chip. Its weaker sibling invoices.unreconciled_note is cycle-level for
      the banner (InvoiceIndex.unreconciled_reason) and PER-RECORD on each row
      and the drawer; with REQUIRE_RECONCILED_TO_GENERATE on it becomes the
      refusal through invoices._reconcile_block (LEDGER-UX-1) -> generate_batch
      raises it, build_index's row carries reconcile_blocked_reason and
      withholds can_generate (none on a batch that has left, or a non-payable
      partner), build_detail folds it into generate_blocked_reason in
      generate's order after _non_payable_block, the lifecycle and the
      approval -> types.ts InvoiceRow.reconcile_blocked_reason -> the
      InvoiceTable 'not reconciled' caption and the drawer's blocked note.
  Pre-ship question: "will the freshly built output label, count, and style
  the new thing across ALL of the above?"

- ADJ-1 (s109 follow-on 4, 2026-09-14) - partner adjustments:
    - REL-1 (2026-10-08): AdjustmentKind gained HOLD_RELEASE, written
      ONLY by adjustments.create_hold_release for hold_release.release.
      adjustments.RAISABLE_KINDS (the three below) is what the raise form
      and create_draft accept; every surface that PRINTS a kind renders
      the server's kind_label (the table, the drawer, the advice line via
      adjustment_lines.advice_line_label, the partner portal), so the new
      member needs no second list. types.ts AdjustmentKind carries it.
    - AdjustmentKind (REWARD / CORRECTION / OTHER) and AdjustmentStatus
      (DRAFT / IN_CHAIN / RELEASED / REJECTED / ARCHIVED) in models.py ->
      the adjustment_status_valid CheckConstraint (auto via .values), the
      adjustments.index summary strip (iterates the four live statuses),
      the row projection's kind_label / status_label, the admin filters,
      and the SCREEN (built s109 follow-on 6, frontend/src/screens/
      adjustments/): adjustmentsLogic.adjStatusMeta is the tone + glyph per
      status (exhaustive switch; a new member fails the typecheck),
      Adjustments.tsx's SEGMENTS / STRIP name the members for the filter
      and the strip, and every LABEL rendered is the server's kind_label /
      status_label / current_step_label / next.step_label - types.ts
      declares the unions and no label.
    - The chain: an adjustment reuses models.APPROVAL_CHAIN and
      approvals.STEP_ROLE_POLICY unchanged (adjustments.decide gates on
      approvals.can_act; AdjustmentDecision.step is ApprovalStep). Adding a
      chain step or a role member therefore changes adjustments too - the
      same-actor guard and the raiser-never-releases guard read the chain
      by position (adjustments._governing_prior, APPROVAL_CHAIN[-1]).
    - Role -> adjustments.ADJUSTMENT_RAISE_ROLES (Ops / Finance / Admin
      raise, edit and submit a draft) and ADJUSTMENT_ARCHIVE_ROLES (Admin).
    - ticket status (TicketStatus, PARTNER-PORTAL-1 s110) -> AdjustmentTicket
      constraints (status_valid + resolution biconditional: an answered
      ticket carries its answer/answerer/time, an open one none) +
      core.portal (the only writer; audit actions portal_ticket_raised /
      portal_ticket_resolved) + the portal + Adjustments-screen chips +
      types.ts PortalTicket.status.
    - ApprovalDecision -> AdjustmentDecision.decision, restricted to
      APPROVE / REJECT by the adjustmentdecision_approve_or_reject
      CheckConstraint (no EDIT, no SEND_BACK on an adjustment: reject and
      raise again).
    - BUILD NOTE 4 (s109 follow-on 7, 2026-09-15) - the LINE and the FOOT.
      The released adjustment lines are INSIDE the batch's four totals
      (invoices._totals takes them; _adjustment_contribution is their
      contribution shape; an adjustment is referral fee footed with the
      policy rows) -> every reader of the four totals is unchanged and
      whole: the batch, the partner Invoice record, the documents' totals,
      the ledger's tds / tds_due_total, batch_drift's live figure. The 'of
      which' PayoutBatch.total_adjustments (models.py; non-negative AND
      within the net) -> _partner_row (adjustments_total, adjustments_count)
      / build_detail (net.adjustments) / send_log (adjustments) /
      generate_batch (audit keys members_net_payable, total_adjustments,
      adjustments_applied, adjustment_lines) -> ledger._batch_row
      (adjustments) / ledger.index kpis (adjustments_total) -> admin
      PayoutBatchAdmin.list_display -> types.ts InvoiceRow /
      InvoiceDetail.net / SendLogRow / LedgerRow / LedgerKpis -> the
      Invoices drawer's 'Of which adjustments' block, LedgerDrawer 'OF WHICH
      ADJUSTMENTS' + ledgerLogic.hasAdjustment, RecordModals '(incl.
      adjustments)'. The line itself: invoices._adjustment_block (the
      `adjustments` payload on both documents + build_detail; rows carry
      the server's `label`) and _adjustment_mis_row (a MIS ROW with status
      'adjustment', record_id null, adjustment_id set - the generic row
      loop renders it; types.ts MisDocRow.status admits 'adjustment') ->
      the MIS totals label 'Total (N paid + M adjustment(s))' -> the advice
      `referral_fees` + each line above the taxable value ->
      invoices_export (REFERRAL_FEES_LABEL, ADJUSTMENT_BLOCK_TITLE; the MIS
      rows through the generic writer) -> documentLogic.REFERRAL_FEES_LABEL
      (mirrors the export word for word; pinned) + adjustmentBlockHeadline
      -> DocumentModal (both documents). amount_payable stays net -
      recovered; the recovery room stays the MEMBERS' net (D-61) in
      _partner_row / build_detail / partner_mis_document /
      partner_payout_advice / generate_batch / batch_drift. The rate helpers
      _gst_rate / _tds_rate / _tds_basis_label / tds_basis_drift read the
      lines' snapshots too; generate_batch refuses a line whose GST
      registration or TDS basis left the partner master.
    - AdjustmentEntry.payout_batch (models.py; set ONLY by
      adjustment_lines.apply_to_batch / unapply_from_batch, called only
      from invoices.generate_batch inside its transaction on row-locked
      entries (lock_for); the adjustment_batch_only_when_released
      CheckConstraint). core/adjustment_lines.py imports models ONLY and is
      what invoices.py and ledger.py import (the adjustments service
      re-exports its API; importing the service would load engine.py
      transitively through calc_runs / approvals). select_for /
      open_by_partner / applied_on / applied_by_batch / unapplied_for (the
      ONE selection: RELEASED, unprinted, due on or before the cycle,
      oldest first) -> invoices._adjustment_rows (persisted for a non-DRAFT
      batch, live before) / batch_drift's adjustments leg (unprinted while
      a re-generate is possible - not on a SENT / PAID batch, where the
      entry carries; and the stored 'of which' must equal the linked lines)
      fed by open_by_partner + applied_by_batch from build_index and
      ledger._drift_map (never a query per row) -> the row projection's
      `payout_batch` ref + `advice_line_label` (the ONE label,
      adjustment_lines.advice_line_label, passed the printed batch's month
      once linked - printed on both documents, both xlsx, the audit row,
      the drift sentence and the drawer) -> types.ts
      AdjustmentPayoutBatchRef / AdjustmentRow.advice_line_label ->
      AdjustmentDrawer's released-state sentence (two states: printed on a
      batch / awaiting the next payout; prints_on_advice is a fact about
      RELEASED money, not about the gate). Audit:
      adjustments.ADJUSTMENT_AUDIT_ACTIONS (+ adjustment_lines.
      LINE_AUDIT_ACTIONS) is the single source audit.py's SCOPE docstring is
      pinned against (tests_audit_coverage). fix_proof.MONEY_PATH lists
      adjustment_lines.py.

- RECON-1 policy-number WRAP (s109 follow-on 5, 2026-09-14):
    - MisColumnMapping.policy_no_prefix / policy_no_suffix (models.py) ->
      recon.policy_no_wrap_of (the ONE reader) -> recon._classify_mis_cell
      (the ONE application site, reached by reconcile_workbook, the merged
      reconcile_statement_sources and recon_dryrun._simulate_staging) ->
      recon.save_mapping (validates: text, <= 20 chars, no spaces) and
      recon._mapping_snapshot (audited shape) -> MisColumnMappingSerializer
      (read shape; the MIS Mappings editor screen does not edit the two
      fields - a declared layout sets them through recon_apply_mappings,
      whose no-op comparison includes them) -> recon_statement_maps
      declarations ('policy_no_prefix' / 'policy_no_suffix', optional) and
      build_mapping_from_decl. Adding a third wrap shape (a regex, a
      column-derived core) means touching every site in this line.
- LATE-RELEASE-1 the CARRY (s113, 2026-10-05) - which payout pays a record:
    - payout_carry.sheets (the ONE derivation; payout_carry.sheet for one
      partner) -> invoices._sheet -> build_index / build_detail /
      partner_mis_document / partner_payout_advice / generate_batch /
      stage_batch, and ledger._drift_map. A new builder that pays or foots
      a partner's cycle reads the sheet - never payouts.scope_for_cycle
      filtered by partner, which no longer says what a payout pays.
    - the payload keys: `carried_in` {count, net, from, held_back, note,
      rows} on the index row, the drawer, the MIS and the advice;
      `carried_forward` {count, waiting, paid_later, net, note, rows} on
      the index row, the drawer and the MIS; the MIS row marker `carried`
      {cycle, label}. Renderers: InvoiceTable.tsx, InvoiceDrawer.tsx,
      DocumentModal.tsx (types CarriedIn / CarriedForward in
      api/types.ts), invoices_export (CARRIED_BLOCK_TITLE, both
      workbooks). The label 'Carried from <Month YYYY>' has ONE source:
      payout_carry.carried_label.
    - the waiting list: payout_carry.waiting_rows -> reports._pending_payout
      (rows keep their TRUE display status) and dashboard.build_dashboard
      (`kpis.waiting_payout`, first rows of needs_attention).
    - the way out of the re-list belt: policy_facts.CARRY_DISTINCT ->
      scripts/confirm_policy_fact.py `carry_distinct`.
    - deliberately NOT carry-aware (they report a cycle's own business):
      dashboard figures, reports, partner_period, zero_sweep, the Master
      Payout list, recon.
- STMT-TRACKER-1 statement tracker states (s114, 2026-10-26):
    - models.StatementTrackerState (UPLOADED / PENDING / NONE / UNKNOWN,
      derived on read, never stored - no column, no migration) ->
      statement_tracker.tracker (the ONE derivation) -> GET
      recon/statement-tracker/ -> api/types.ts TrackerState ->
      screens/reconcile/trackerLogic.ts (wording) + StatementTracker.tsx
      (chips: only UPLOADED and PENDING are statuses; NONE and UNKNOWN are
      a dash and a reason). "No statement recorded" is a line under
      PENDING, read from recon.NO_STATEMENT_FILENAME runs - never a state.
      A new member needs all five sites.
- STMT-ROWS-VIEW-1 statement row results (s114, 2026-10-26):
    - models.StatementRowResult (UNREAD / CONFLICTING / REPEATED /
      NO_RECORD / TOTAL_LINE / MATCHED, derived on read from the stored
      InsurerMisRowStatus, ERROR split by recon.NO_POLICY_REASON - never
      stored) -> statement_rows.row_result + statement_rows._row_counts
      (the two derivations; keep them in step) -> GET recon/uploads/ and
      recon/uploads/<id>/ -> api/types.ts RowResult ->
      screens/reconcile/uploadsLogic.ts (ROW_RESULT labels, FILTER_ORDER) +
      StatementUploads.tsx. The import line's split (recon.mis_error_split,
      importSummary.ts) reads the same NO_POLICY_REASON.
    - the upload's list result (FAILED / NOTHING_READ / SOME_NOT_READ /
      RECONCILED / NO_STATEMENT) -> statement_rows.summary ->
      uploadsLogic.UPLOAD_RESULT.
- STMT-WITHDRAW-1 who may withdraw (s114, 2026-10-26): Finance / Admin, or
  the uploader - statement_withdraw.can_withdraw (MIS_UPLOAD_ROLES) and
  batch_retire.can_retire (ingestion.CLOSURE_ROLES); both screens read the
  server's `can`, and users._capabilities states the uploader clause.
- HIER-1 team split (2026-12-14, D-96):
    - user role (Role) gained MEMBER -> migration 0054 (User.role choices,
      User.member FK) -> permissions.PORTAL_ROLES (PARTNER, MEMBER: the
      default InternalSurface refuses both) + permissions.MemberSurface
      (the ONLY class that lets a member in) -> views._user_payload
      (member_id, member_code) -> users.py (portal_access is PARTNER only;
      the matrix row member_access; set_role and set_partner_link refuse a
      MEMBER account; _row.member_code) -> api/types.ts Role + Me + UserRow
      -> App.tsx (a MEMBER gets /me and /me/team and nothing else) ->
      screens/users/usersGating.ts + UserTable.tsx (a member row: role
      fixed, never offered as a role option). A member account is made ONLY
      by hier_reports.make_logins. Tests that pin the role set:
      tests.py, tests_grid_month_load.py, tests_api_users.py,
      tests_master_onboarding.py.
    - who may do what: hier_team.HIER_EDIT_ROLES (Ops, Admin; also the
      partner's own login on its own team) + HIER_ADMIN_ROLES (Admin:
      switch on, model, logins) + hier_split.SPLIT_RUN_ROLES (the edit
      roles, staff only) + hier_rules.can_approve (an Admin who neither
      wrote nor sent the rule) -> users.py matrix rows hier_edit /
      hier_admin / hier_run -> each API answer's `can` block ->
      teamSplitLogic.ruleActions + the panels. The screens read the
      server's `can`; they declare no role list.
    - models.SplitModel (GENERIC / XLNC) -> HierarchySetup.split_model ->
      hier_team._setup_dict (label) -> teamSplitClient.SplitModelValue ->
      TeamWorkspace ModelDialog + TeamSplit SwitchOnDialog + RulesPanel
      (the insurer and product pickers show for XLNC only).
    - models.SplitUnfilledTo (PARTNER / SELLER) -> SplitRule.unfilled_to
      (required, no default) -> hier_rules.rule_dict (label) ->
      hier_split.split_amounts -> RulesPanel RuleDialog radio.
    - models.SplitRuleStatus (DRAFT / SUBMITTED / APPROVED / REJECTED /
      SUPERSEDED) -> hier_rules (every transition) -> rule_dict status +
      label -> teamSplitLogic.ruleActions + inForce -> RulesPanel chips.
    - models.SplitStatus (ESTIMATED / FINAL / HOLD / CANCELLED / REVERSED)
      -> hier_split.run (the ONE writer) -> cycle_summary.by_status (every
      member, in order) -> SplitsPanel filter chips + status chip ->
      MemberStatement chip -> hier_reports splits / statement workbooks.
    - models.SplitHoldCode (seven codes) -> hier_split.run -> PolicySplit
      .hold_code -> cycle_summary.holds (label) -> SplitsPanel hold panel
      and row detail -> the splits workbook. A new code needs a test in
      tests_hier and nothing in the UI (it prints the server's label).
    - models.SplitLineKind (SHARE / UNFILLED / ROUNDING / REVERSAL) ->
      hier_split (lines) -> cycle_rows line label + reading order ->
      SplitsPanel detail table -> member_statement (a member never gets a
      ROUNDING line; it is the partner's).
    - audit actions `hier_*` (16): the constants in hier_team / hier_rules
      / hier_split / hier_reports -> hier_reports.ACTION_LABELS (the
      Changes tab and the changes workbook) -> api/types.ts AuditAction ->
      screens/audit/auditActionMeta.ts KNOWN. A new action needs all four.
    - the seller code: ingestion.ATTRIBUTE_FIELDS 'seller_code' ->
      policy.product_attributes['seller_code'] ->
      hier_split.SELLER_ATTRIBUTE. Ops map the column in the template
      editor; nothing else names the key.
    - the team Excel: hier_team.HEADER_ALIASES (what an upload reads) +
      TEMPLATE_HEADERS (what the template and the team download write).
      Keep them in step; tests_hier reads the template back.
- VOLUME-GRIDS-1 volume slabs (2026-12-14, D-98):
    - models.CommitmentSlab (SLAB_NONE / SLAB_2L / SLAB_5L / SLAB_10L) ->
      volume_slabs.SLAB_ORDER + SLAB_FLOORS (the floor setting each slab
      reads) -> the `commitment_slab` rate dimension's vocabulary
      (grid_slab_specs.COMMITMENT_SLAB_DIMENSION) -> every slab column of
      a slab book -> rate_resolver._derive_commitment_slab -> month_view
      `slabs` + each line's earned / paid label -> the Volume Slabs
      screen (it prints the server's label; it declares no slab list).
    - models.VolumeConfigKey (seven keys) -> VolumeConfig.key ->
      volume_slabs.KEY_NAMES (the plain name; a test refuses a key with
      none) + SLAB_FLOORS + the condition checks -> config_at (an unset
      key holds) -> settings_view -> the screen's settings table and Set
      dialog. A new key needs a name, a reader in volume_slabs and a test.
    - who may set a value: volume_slabs.VOLUME_CONFIG_EDIT_ROLES (Finance,
      Admin) -> can_edit_volume_config -> VolumeSettingAppendView ->
      users.py matrix row volume_config_edit -> the payload's `can_edit`
      -> the Set / Change links. The screen declares no role list.
    - audit action `volume_config_created`
      (volume_slabs.VOLUME_CONFIG_AUDIT_ACTION) -> api/types.ts
      AuditAction -> screens/audit/auditActionMeta.ts.
    - the dimension name `commitment_slab`: volume_slabs.DIMENSION ->
      rate_resolver._raw_input + _derive_dimension -> a slab book's
      dimension source_ref. One string, read in three places.
    - the base grid type (D-105): grid_slab_specs.BASE_SLAB_CODES
      (VOL_85 -> TYPE_2) + volume_slabs.BASE_GRID_PRODUCTS (Life, SME,
      Travel) -> volume_slabs.base_grid_slab (active, non-volume, same
      share) -> rate_resolver STEP 1 `applied['grid_from']`. Nothing
      else reads them.
    - PartnerSlab.is_volume -> volume_slabs.slab_for_policy (only such a
      partner reads the month) -> month_view `on_volume_grid`.
    - the screen: shell/nav.ts `volumeslabs` -> shell/icons.tsx ->
      App.tsx route /volume-slabs -> screens/volume-slabs/.
