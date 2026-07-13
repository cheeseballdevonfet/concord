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
      (Pin with scripts/freeze_region.py once the engine exists.)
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
ANY user-facing build task), `docs/UI_STRUCTURE.md` (screens + per-screen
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
parallel-track groundwork sprint - ONLY answer-pinned features while the
OQ-15 follow-up is out; USER-APPROVED s24 as THE next sprint, all
unblocked items bundled, NOT yet run - read it FIRST in the build chat),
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
NO write; scope-honest - AuditLog holds ONLY approval events today, broadening
write-coverage to recon/ingestion/config is a documented follow-up),
`frontend/README.md` (frontend orientation + the design-handoff
conformance tracker - read before any UI build task).

HISTORICAL docs are stamped HISTORICAL at the top - records, not
instructions; never orient on them.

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
      recon.RELEASE_ROLES (release gate) + audit.VIEW_ROLES (audit-view gate,
      Admin/Finance) mirrored by frontend nav.roles/visibleToRole + the App
      /audit route guard - server is the enforcement point, the UI mirrors
    - approval step (ApprovalStep / APPROVAL_CHAIN: Pooja->Rashi->Deepak->
      Finance) -> approvals.py state machine + CommissionRecord.current_step
      pointer + Approval records + send-back + per-step queue endpoint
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
  building screens. Polish serves clarity: the UI renders every figure + its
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
| `scripts/git-hooks/pre-commit` | Runs FULL preship before every commit. |
| `backend/concord/` | Django project (settings/urls/wsgi) - SQLite local, Postgres-compatible. |
| `backend/core/models.py` | SOURCE OF TRUTH: domain entities + single-source choice sets (import, never redeclare). |
| `backend/core/engine.py` | Commission engine (M3, seam (a)) - pure/config-driven. Money formula is a session-20 CANDIDATE (drop-tier + GST-inclusive /(1+gst%) divisor), proven RED->GREEN behind golden fixtures, NOT finance-blessed or frozen. Edit only with seam-(a) sign-off. |
| `backend/core/rate_resolver.py` | D2 single rate resolver over the dimensional grid model (GAP-S2h, s22): STEPS 0-6 + basis gate -> exactly one cell/rule outcome or a categorized HOLD (ResolveHoldCategory). Computes NO money, writes NO rows, has NO production caller; reads engine.resolve_config read-only (engine byte-identical, seam (a) uncrossed). Activation/loading = the finance-gated bless sprint (WORKLOG GAP-S2i). |
| `backend/core/normalize.py` | S2 pure name/policy-no normalisers + dedup-key (no Django imports). |
| `backend/core/ingestion.py` | S2 M1: parse/validate/resolve/de-dup Excel -> IngestionRow staging -> consolidate to Policy. |
| `backend/core/grids.py` | S2 M2: rate-grid upload (archive-and-supersede) + rate preview (reuses engine, never edits it). |
| `backend/core/recon.py` | S3 M4: insurer-MIS parse -> stage -> match vs Master Payout (3 checks) -> HOLD queue + carry-forward + release. Reads CommissionRecord only (seam (a) untouched). Release is Finance/Admin-gated (can_release / RELEASE_ROLES single source; S6 s17). |
| `backend/core/approvals.py` | S4 M5+M10: Pooja->Rashi->Deepak->Finance sign-off state machine (enqueue/decide: APPROVE/REJECT/SEND_BACK/EDIT) + STEP_ROLE_POLICY RBAC + audited money override. Writes Approval + AuditLog; never computes a payout (seam (a) untouched). S6: `overview(user)` read aggregation (chain + per-step counts via queue_for_step + my_steps/owner-roles from STEP_ROLE_POLICY) for the Approvals screen. |
| `backend/core/payouts.py` | S6 M3 read projection for the Master Payout sheet: the COMPOSITE display-status SINGLE SOURCE (calc HOLD x latest ReconciliationItem MatchResult + payout-hold -> reconciled/hold/mismatch/calculated) + reconciliation summary + real audit timeline + cycle scope. Read-only; recomputes NO money; does NOT import engine.py (seam (a) untouched). |
| `backend/core/dashboard.py` | S6 Dashboard read AGGREGATION (spec screen 2): counts/sums over the cycle's CommissionRecords + recon + approvals for KPIs + charts + needs-attention. REUSES payouts.display_status/scope (single source); payable totals sum only reconciled+calculated so held/motor is never folded in (rolls up as an on-hold count). Read-only; recomputes NO money; does NOT import engine.py (seam (a) untouched). |
| `backend/core/audit.py` | S6 M10 Audit Log READ service: the view-role gate (VIEW_ROLES/can_view, Admin/Finance - single source) + filter builder + whole-table facets + page limits for `/api/audit/`. Read-only; recomputes NO money; does NOT import engine.py (seam (a) untouched). |
| `backend/core/{serializers,views,urls,admin}.py` | DRF surfaces + admin for health / M1 / M2 / M3 payouts (`/api/payouts/*`) / M3 dashboard (`/api/dashboard/`) / M4 / M5 (incl. S6 `/api/approvals/overview/`) / M10 audit (`/api/audit/`, read-only, paginated, Admin/Finance-gated) + (S6) session auth (`/api/auth/*`) + read-only calc config (`/api/config/`, reads engine.resolve_config; engine byte-identical). |
| `backend/core/tests*.py` | Behavior suite (IS the preship gate): tests, tests_engine, tests_ingestion, tests_grids, tests_recon, tests_approvals, tests_api_s2, tests_api_s3, tests_api_s4, tests_api_approvals_overview, tests_api_payouts, tests_api_dashboard, tests_api_audit, tests_api_shell (auth+config), tests_rate_model, tests_rate_resolver (+ golden_commission_cases). |
| `backend/core/management/commands/` | seed_reference_data (insurer master + template) + ingest_workbook (local M1 CLI) + recon_demo (M4 demo) + seed_dev_data (S6 SYNTHETIC UI fixtures: users/config/grids + a create-once Master Payout scenario run through engine->approvals->recon; dev-only). |
| `backend/core/migrations/` | Schema truth for the DB - always generated, never hand-edited. |
| (M6-M10 outputs/UI) | M5 approvals + M10 audit DONE (S4). M6/M7 outputs (S5) NOT YET BUILT. S6 UI: AppShell + Login + Rate Grids + Master Payout + Dashboard + Approvals + Reconciliation + Audit Log DONE (sessions 13-18; Approvals is the first write-from-UI, Reconciliation the first file-upload-from-UI, Audit Log the first role-view-gated screen); other 7 screens are honest placeholders. |
| `frontend/` | React + TS UI (Vite), SCAFFOLDED (session 13). AppShell (rail+topbar+router+theme) + Login + Rate Grids (`/api/grids/`) + Master Payout (`/api/payouts/`, session 14) + Dashboard (`/api/dashboard/`, session 15, the landing screen) + Approvals (`/api/approvals/*`, session 16, the first write-from-UI screen) + Reconciliation (`/api/recon/*`, session 17, the first file-upload-from-UI screen: import panel + reconciliation table + cross-cycle hold queue with a Finance/Admin-gated release; row drawer reuses PayoutDrawer) + Audit Log (`/api/audit/`, session 18, the first role-view-gated screen: Admin/Finance-only append-only compliance timeline with action/entity/actor/date filters + an expandable before->after diff; row deep-links to PayoutDrawer); shared `components/` DetailDrawer + ChainView/AuditTimeline (the Master Payout drawer + Approvals review pane + Reconciliation + Audit Log row drawers render the derivation identically). look from `design-reference/`, content from spec/backend. Toolchain: npm run dev/build/typecheck/lint/test. Consumes the DRF API; conforms to the proposal-built backend, never the reverse. See `frontend/README.md`. |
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
