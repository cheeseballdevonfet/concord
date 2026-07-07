# Sprint plan - S6 UI slice 4: Approvals screen (M5), wired end-to-end

> Executor brief for the NEXT unblocked sprint. One sprint per chat. Subagents
> do NOT see CLAUDE.md - every delegation restates the seams
> (docs/DELEGATION_PREAMBLE.txt). Read docs/WORKLOG.md (newest entry) +
> git log -3 FIRST; this doc is the WHAT, the ledger is the live state.

## 0. One-line goal

Wire the built M5 approval chain (Operations -> Review -> Approve -> Finance
release) to a real Approvals screen: a per-step work queue + a record-review pane
with the full derivation and the sign-off actions. This is the screen that makes
the STAGED Approve / Send-back buttons already sitting in the Master Payout
drawer and the Dashboard "Needs attention" actually act.

Spec: docs/UI_STRUCTURE.md screen 7. Backend: backend/core/approvals.py (state
machine, DONE session 12) + backend/core/views.py approval endpoints.

## 1. Scope decisions (locked with the user, session 15)

- EDIT (money-override maker-checker) is DEFERRED to slice 2. This sprint ships
  the sign-off flow only: APPROVE / REJECT / SEND_BACK. The money override is the
  one seam-(a)-adjacent surface (an audited human override of a computed figure,
  NOT an engine change) and gets its own focused slice.
- NO design prototype exists for Approvals (only Dashboard / Master Payout / Rate
  Grids had one). Build IN-SYSTEM from the Meadow design system + reuse existing
  components, exactly as the Login screen was built. The chain STEPPER is the one
  net-new component; build it in the frozen Meadow tokens. No mockup round-trip.

## 2. Seam posture (THE headline - this is the FIRST write-from-UI screen)

Every prior wired screen (Rate Grids, Master Payout, Dashboard) is READ-ONLY.
Approvals is the first that WRITES: APPROVE / REJECT / SEND_BACK POST to the
existing `decide` endpoint, which moves current_step / status and appends
Approval + AuditLog rows. Hold the seams:

- (a) BLESSED CALC - UNTOUCHED. Approvals never computes or recomputes money;
  engine.py is NOT imported by any new code and stays byte-identical (paste md5
  before + after). The sign-off flow only moves a workflow pointer; it writes no
  money field. (The money-override EDIT is slice 2, and even that is an audited
  human override re-validated by the backend, never an engine/formula change.)
- (b) EXTERNAL SENDS - NOTHING SENT. `decide` carries a TODO(M8) notification
  hook that fires nothing today; the screen triggers no email / MIS / invoice /
  payout. Leave the hook untouched.
- (c) REAL DATA - SYNTHETIC seed_dev_data only. A decision on real production
  records would itself be seam (c); the dev build acts on fixtures.

RBAC: STEP_ROLE_POLICY (single source in approvals.py) governs who may act at
each step. The SERVER enforces it (403 on a wrong-role decide); the UI gates
actions for UX only and NEVER re-declares the policy - it reads it from the new
overview endpoint (see 3). NO SILENT WRONG PAYOUT extends to routing: a refused
action is a LOUD 403/400 surfaced to the user, never a silent no-op.

## 3. Backend deliverable (small - most already exists; NO model change)

ONE new read-only endpoint; everything else is already built and tested (S4).

- NEW `GET /api/approvals/overview/` -> the chain + per-step in-flight counts +
  which steps the CURRENT user may act on. Read-only aggregation over
  CommissionRecord.current_step + approvals.can_act (STEP_ROLE_POLICY /
  APPROVAL_CHAIN - imported, never redeclared). Shape:
  ```
  {
    "chain": [
      {"step": "OPERATIONS", "step_label": "Operations check",
       "count": <CALCULATED records at this step>, "actionable_by_me": true},
      {"step": "REVIEW",   ...}, {"step": "APPROVE", ...},
      {"step": "RELEASE",  ...}
    ],
    "me": {"role": "FINANCE", "role_label": "Finance"},
    "my_steps": ["APPROVE", "RELEASE"],
    "total_in_flight": <n>
  }
  ```
  Counts mirror approvals.queue_for_step (status=CALCULATED AND current_step=step)
  and are GLOBAL / cross-cycle - the approval queue is work-to-do, not a cycle
  view (the backend queue is not cycle-filtered; match it). IsAuthenticated
  default. NO model change -> makemigrations --check stays clean.
- ALREADY BUILT, reuse as-is: `GET /api/approvals/queue/?step=<ApprovalStep>`
  (the per-step records), `POST /api/approvals/records/<id>/decide/`
  {decision, comment} (APPROVE/REJECT/SEND_BACK -> 200 / 403 / 400),
  `GET /api/approvals/records/<id>/history/` (who/what/when + before/after), and
  `GET /api/payouts/<id>/` for the full derivation-chain / reconciliation /
  audit breakdown the review pane shows.
- Tests: a new tests_api_approvals_overview.py (or extend tests_api_s4.py)
  mirroring the M4/M5 read-view pattern - per-step counts, my_steps varies by
  role (ops -> OPERATIONS/REVIEW; finance -> APPROVE/RELEASE; admin -> all;
  viewer -> none), actionable_by_me flags, auth required. The decide write path
  (advance / reject / send-back / RBAC 403 / bad-transition 400) is ALREADY
  covered by tests_api_s4.py; add only the gaps the UI surfaces.

## 4. Frontend deliverable (src/screens/approvals/)

- Approvals.tsx - orchestrator: fetch overview + the selected step's queue;
  role-aware; loading / error / empty states. Landing step = the user's first
  actionable step (or the first step for a viewer/admin).
- ChainStepper.tsx (NET-NEW, in Meadow tokens) - the 4-step chain
  (Operations -> Review -> Approve -> Finance release) with a per-step count
  badge; the user's actionable steps are emphasised, others muted; click a step
  -> load its queue. Build from the existing timeline/dot + accent language; no
  new color, one icon set.
- ApprovalQueue.tsx - the per-step records table. Reuse the dense-table pattern +
  StatusBadge; columns policy / partner / product / net payable / current step;
  click a row -> review pane.
- Review pane - REUSE the Master Payout drawer's derivation-chain + audit-timeline
  rendering. Extract a shared ChainView (the calc-chain rows) + reuse the audit
  timeline so Master Payout and Approvals render the chain identically (refactor:
  re-verify Master Payout after extracting). The pane adds the APPROVAL history
  (from /history) and the action bar.
- Actions: Approve / Reject / Send-back, gated to my_steps (server still
  enforces). Reject + Send-back REQUIRE a comment/reason (spec: "sent-back with
  reason"); Approve comment optional. After a decision: refetch overview + queue
  (counts move) and advance/close the pane. A 403/400 shows a LOUD, specific
  message (never a silent failure).
- States (spec screen 7): empty queue ("nothing awaiting <step>"),
  awaiting-others (a step NOT in my_steps -> read-only, "awaiting <role>"),
  sent-back (history surfaces the SEND_BACK decision + reason), loading, error.
- Wiring: nav approvals built:true; /approvals route (already a placeholder ->
  swap to the real screen); Master Payout drawer's + Dashboard's staged action
  buttons deep-link here (do NOT duplicate the decide flow in two places).
- Reuse inventory: SegmentedFilter, StatusBadge, the drawer/scrim + timeline +
  calc-chain CSS, format.ts, glyphs, cycles. Consume the API via api/client.ts
  (add getApprovalOverview / getApprovalQueue / decideApproval / approvalHistory)
  + api/types.ts shapes.

## 5. Non-goals / deferred (surface honestly, do not half-build)

- EDIT money override -> slice 2 (locked above).
- Bulk actions on the queue (approve many at once) -> later.
- Notifications / email on a decision (M8, seam (b)) -> later; leave the hook.
- Reconciliation screen (M4 UI) + Audit Log screen (M10 UI) -> separate slices.
- The enqueue/submit action (a CALCULATED record ENTERING the chain) is a
  Master-Payout / Business-Closure concern; the Approvals screen ACTS on records
  already in the chain. Wire submit only if it falls out cleanly.

## 6. seed_dev_data (synthetic, seam (c) - optional tune)

The scenario already advances records 0..N steps (the `advance` column), so the
queues have real content across steps. Tune the advance values only if a step
would otherwise be empty, so each step demos at least one actionable record.
Create-once + idempotent as today. No new real data.

## 7. Gates (same bar as session 15; DO NOT ship without)

- Full `python scripts/preship.py` -> 5 checks, 0 failed, AFTER the last edit
  (paste the summary).
- engine.py md5 UNCHANGED (paste before + after: 772a22713bee94ddba8a30ccad90b305).
- `makemigrations --check --dry-run` clean (NO model change expected).
- New backend tests green (overview endpoint); full django suite green
  (currently 260 -> more).
- Frontend: tsc, eslint 0, vitest (add a ChainStepper / role-gating unit test),
  vite build - all green.
- Browser-verify a REAL decision advancing the chain, in dark + light: log in as
  `ops` -> act on an Operations-step record -> it advances to Review; log in as
  `finance` -> act on a Release-step record -> status APPROVED. Confirm a
  wrong-role user sees the action gated (and the server 403 is handled). No
  console errors. (Playwright/system Chrome; remove playwright-core after.)
- ASCII-only authored source; ONE sprint; no seam touched without sign-off;
  nothing sent externally.

## 8. Risks / watch-items

- FIRST write-from-UI: POST needs the CSRF header (client.ts already sends
  X-CSRFToken on non-GET - verify). Prefer REFETCH after a decision over
  optimistic state (server is the truth for counts + next step).
- RBAC drift: the UI gate MUST come from overview.my_steps (server policy), never
  a client-side copy of STEP_ROLE_POLICY. A verify pass should try a wrong-role
  decide and confirm the 403 is surfaced.
- ChainView extraction must NOT regress the Master Payout drawer - re-verify it
  (the slide-in + the held-record chain halting at "unresolved") after refactor.
- Role switching in the demo (finance / ops / admin / viewer) - verify at least
  two roles see the correct actionable steps.
- Terminal states: an APPROVED / REJECTED record leaves the chain (current_step
  cleared) - it must drop OUT of every step queue and the overview counts.
```
