# Sprint plan - S4 APPROVAL WORKFLOW + AUDIT (M5 + M10)

> Executor brief for a FRESH chat. Build the Pooja -> Rashi -> Deepak ->
> Finance sign-off chain (edit / reject / send-back) on top of the calculated
> records, with a complete before/after audit trail. PURE BACKEND. Touches NO
> sign-off seam: it routes and signs off records, it does NOT compute money
> (engine.py stays byte-identical), sends nothing, and runs on fixtures only.
> One sprint per chat. Read WORKLOG section 0 + git log -3 FIRST.
>
> WHY THIS SPRINT NOW: the engine re-bless (the higher-leverage sprint) is
> BLOCKED - it needs finance's answer on WHERE the 70/85% partner tier sits
> (the SPRINT_ENGINE_REBLESS_PLAN section 4 rule: "prefer the re-bless unless
> Q1/Q2 are unconfirmed" - and the tier Q1 is unconfirmed, pending Pooja
> Shedge's reply to correspondence/2026-07-06-finance-tier-clarification.md).
> S4 has ZERO dependency on that answer, so it is the right unblocked fill.

## 0. Drift stamp + first step (FM-9)

- Authored at HEAD **e7b43ee** (the S4 prep commit lands on top of it).
- FIRST executor step, before anything else:
  `git diff --stat e7b43ee..HEAD -- backend/core/models.py backend/core/recon.py backend/core/serializers.py backend/core/views.py`
  ANY change to those since e7b43ee is a STOP - re-read before proceeding.
- Re-read THIS plan against the live code (a plan is a CLAIM until re-verified).
  Re-open and confirm each shape section 3 names still holds:
  CommissionRecord (no current-step field), Approval, AuditLog, ApprovalStep /
  APPROVAL_CHAIN / ApprovalDecision, Role, CommissionStatus (no REJECTED), and
  recon.py's `default_scope_for_cycle` (it scopes CALCULATED/APPROVED records).

## 1. Seam posture (RE-CONFIRM at session start)

- **Seam (a) blessed calc logic: NOT TOUCHED.** S4 never computes or recomputes
  a payout. engine.py MUST be byte-identical start to finish - record its md5
  before and after (session-10 value 772A22713BEE94DDBA8A30CCAD90B305; re-derive,
  do not trust this prose). The ONE intersection is the EDIT decision (section
  4 D4): a human editing a computed figure is a maker-checker OVERRIDE, audited
  and loud - it does not change the engine.
- **Seam (b) external sends: NOT TOUCHED.** Approval events will one day fire
  notifications (M8) - OUT OF SCOPE here; leave a hook + TODO, send nothing.
- **Seam (c) real commission data: NOT TOUCHED.** Synthetic in-memory fixtures
  only, exactly like tests_recon / tests_api_s3. No production DB, no real payout
  figures. (A manual money EDIT on REAL data would be seam (c) - not in this
  sprint's fixtures-only scope.)
- No seam sign-off is required to build S4. If any step would touch one, STOP.

## 2. What the spec requires (the WHAT - do not re-derive)

PROPOSAL section 6 (approval chain) + the M5/M10 milestone rows (section 4):
```
Calculated record -> Pooja (Operations) -> Rashi (Review) -> Deepak (Approve)
                  -> Finance (Release)
Per step, an approver can:  EDIT data | REJECT the record | SEND it BACK
  (send-back can route a record back up the chain for rework)
Every action recorded: WHO acted, the decision, comments, and BEFORE/AFTER
values - a complete, defensible history (M10 audit & compliance).
```
- M5 = Approval Workflow (the state machine + decisions + RBAC).
- M10 = Audit & Compliance (timestamped change tracking, old-vs-new values,
  approval/rejection history). The audit surfaces already EXIST (section 3).
- Reconciliation link (PROPOSAL section 6): a record failing recon is kept on
  payout HOLD "until manual approval" - S4 must not let a HOLD record silently
  enter the approve chain (a HOLD has NULL money; it is not an approvable payable).

## 3. Current state - what EXISTS vs what S4 BUILDS (verified at e7b43ee)

EXISTS (Sprint-0 scaffolding - import, never redeclare):
- `Role` (ADMIN/OPERATIONS/FINANCE/VIEWER, default VIEWER) on the custom
  `User` model - backend/core/models.py ~199-205. The RBAC foundation.
- `ApprovalStep` (OPERATIONS/REVIEW/APPROVE/RELEASE) + `APPROVAL_CHAIN` list
  (the canonical order - the state machine DERIVES from it) - models.py ~41-58.
- `ApprovalDecision` (APPROVE/REJECT/SEND_BACK/EDIT) - models.py ~168.
- `Approval` model (policy FK, step, actor, decision, comment, before_values,
  after_values JSON, timestamp) - models.py ~769. The per-decision audit row;
  before/after is already shaped for EDIT capture.
- `AuditLog` - append-only (model layer blocks update/delete/bulk paths),
  actor/action/entity_type/entity_id/before/after/timestamp - models.py ~882.
- `CommissionStatus` (CALCULATED/HOLD/APPROVED) - models.py ~112.
- `CommissionRecord` (status, money fields, the GAP-S1c money constraint) -
  models.py ~451. NOTE: it has NO current-step / assignee field yet.
- DRF pattern to MIRROR: class-based APIViews, project-wide `IsAuthenticated`
  default (only /health is AllowAny), grouped urls.py, `request.user` as the
  actor - see views.py + urls.py (the M4 recon views are the closest template).

MISSING (this sprint builds it): there is NO approvals/workflow module (no
`backend/core/approvals.py`), no state machine, no per-step queues, no RBAC
gating, no decision endpoints. The models are furniture; the behaviour is unbuilt.

## 4. BLOCKING design decisions - settle at KICKOFF, do not guess

Each changes behaviour materially. Recommendations given; confirm before coding.

- **D1 - GAP-S4a: the missing terminal REJECTED status.** `ApprovalDecision`
  has REJECT but `CommissionStatus` has no REJECTED to land it (WORKLOG GAP-S4a:
  "conformant-but-lossy vs PROPOSAL section 8; resolve with M5"). REJECT (kill)
  is distinct from SEND_BACK (rework up the chain).
  RECOMMEND: ADD `CommissionStatus.REJECTED` (terminal). Mapping REJECT->HOLD is
  lossy (cannot tell "killed" from "retry next cycle"). FULL-CHAIN (section 6).
- **D2 - RBAC: which role acts at which step.** The 4 STEPS (OPERATIONS/REVIEW/
  APPROVE/RELEASE) do NOT map 1:1 to the 4 ROLES (ADMIN/OPERATIONS/FINANCE/
  VIEWER) - REVIEW and APPROVE have no role. The ApprovalStep docstring's intent
  is "steps are stages, not people; approvers are User assignments." Wrong
  gating = the wrong person releases a payout (security-sensitive).
  RECOMMEND: a step->allowed-roles POLICY MAP (config-not-code spirit), ADMIN
  universal; gate every decision endpoint by it. Who legitimately holds REVIEW
  and APPROVE authority (Rashi / Deepak's role) is a BUSINESS answer - if
  unclear, fold a one-line question into the ops thread rather than hardcode.
  Do NOT invent a role silently. (Role is a single-source choice set - if roles
  are added, that is FULL-CHAIN: new migration for the field choices + admin +
  tests.)
- **D3 - current-step tracking.** CommissionRecord has no workflow pointer.
  RECOMMEND: add `current_step` (ApprovalStep, nullable) + define the
  transitions - a CALCULATED record enters at APPROVAL_CHAIN[0]; APPROVE
  advances to the next step; the final step's APPROVE sets status=APPROVED
  (terminal); SEND_BACK moves to a prior step; REJECT sets status=REJECTED
  (D1). Prefer a stored pointer over deriving from Approval history (queryable
  per-step queues). FULL-CHAIN: migration + serializer + admin.
- **D4 - EDIT scope + the money-override nuance.** Define the editable-field
  WHITELIST for an EDIT decision. If a money field is editable it is a manual
  override of a blessed figure: it does NOT touch engine.py (seam (a) is the
  ENGINE, not a per-record human correction), but it MUST (i) write
  Approval.before/after + an AuditLog row, (ii) re-run the GAP-S1c money
  constraint so an edit cannot persist an invalid money shape, (iii) be
  surfaced LOUDLY. RECOMMEND: start with a narrow whitelist; treat a money edit
  as the audited maker-checker escape hatch, never a silent mutation.

## 5. Build plan (once D1-D4 answered)

- **models:** `CommissionStatus.REJECTED` (D1); `CommissionRecord.current_step`
  (D3); any Role additions (D2). Regenerate ONE migration; never hand-edit it.
- **approvals.py (new, the M5 engine):** pure-ish state machine that derives
  order from `APPROVAL_CHAIN` (import it - never hardcode the sequence).
  Functions: enqueue (CALCULATED -> current_step = first step; refuse HOLD),
  and a single `decide(record, actor, decision, comment, edits)` that validates
  the actor's role against the step policy (D2), applies APPROVE / REJECT /
  SEND_BACK / EDIT, writes the `Approval` row + `AuditLog`, and moves
  current_step / status. Every non-allowed action is a LOUD refusal, never a
  silent no-op (NO SILENT WRONG PAYOUT extends to routing: a record never
  advances or pays on an unauthorized or ambiguous action).
- **DRF surfaces (mirror the M4 recon views):** a per-step queue endpoint
  (`/approvals/queue/?step=`), a record's approval history endpoint, and a
  `/approvals/records/<id>/decide/` action endpoint (actor = request.user).
  serializers + admin (Approval inline on the record; AuditLog read-only).
- **audit (M10):** reuse `Approval` (per decision, before/after for EDIT) and
  `AuditLog` (broad append-only trail). Do NOT add a parallel audit store.

## 6. FULL-CHAIN propagation (per CLAUDE.md - propagate or STOP)

- `APPROVAL_CHAIN` / `ApprovalStep` -> the state machine ONLY (single source).
- `Role` (+ any additions) -> the step->role policy, RBAC gates, admin, tests,
  and (if members added) a migration altering the `User.role` choices.
- `CommissionStatus.REJECTED` -> (a) `commissionrecord_status_valid` constraint
  (auto via CommissionStatus.values - verify); (b) the GAP-S1c money constraint
  (DECIDE: REJECTED is exempt like HOLD, so a rejected record needs no money
  set); (c) serializers + admin filters; (d) **recon**: re-open
  `recon.default_scope_for_cycle` - a REJECTED record must fall OUT of the
  payout + recon scope (it is neither CALCULATED nor APPROVED, so likely
  already excluded - CONFIRM and add a test); (e) future UI/reports labels.
- `ApprovalDecision` -> the `decide()` handler (single source).

## 7. RED/GREEN + tests (the behaviour suite IS the preship gate)

- New `tests_approvals.py` (engine) + `tests_api_s4.py` (endpoints + RBAC),
  mirroring tests_recon / tests_api_s3 (synthetic fixtures, IsAuthenticated).
- Prove the machine: full happy path Operations->...->Release => APPROVED;
  SEND_BACK returns to the prior step; REJECT => REJECTED terminal; an EDIT
  captures before/after; a wrong-role actor is REFUSED; a HOLD record cannot
  enter the chain. Where a fix guards a bug, show RED (neuter the guard ->
  failure) then GREEN, like the session-10 recon fixes.
- Re-run the recon suite + `manage.py recon_demo` to prove REJECTED/current_step
  did not break M4. Recalibrate any numeric baseline in the SAME commit.

## 8. Gates + DoD

- `python scripts/preship.py` (FULL) = 0 failed AFTER the last edit; paste it.
- `manage.py test core` green (new tests included); `makemigrations --check`
  clean (the new migration committed).
- engine.py md5 unchanged (paste before/after). Nothing sent. Fixtures only.
- Adversarial review (the find->refute Workflow, FM-9 vet: read journal.jsonl
  first-hand; subagent output is a CLAIM). Fix, re-verify, record honestly.
- DEFINITION_OF_DONE 5 steps; WORKLOG session entry (append at top of section 6);
  update GAP-S4a status in section 4 to DONE with the evidence label.

## 9. Out of scope / deferred (do NOT build here)

- M6/M7 outputs (partner MIS, invoices, dashboards, the 6 reports) = S5. They
  consume approved figures - premature until the engine is re-blessed + seeded.
- M8 notifications = separate; leave an approval-event hook + a TODO, send nothing.
- The engine re-bless itself = its own sprint behind the finance sign-off
  (SPRINT_ENGINE_REBLESS_PLAN). S4 neither needs nor touches it.
