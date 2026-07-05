# Concord Worklog - THE live ledger

> This file is THE single source of truth for live project state: rules,
> setup provenance, external-comms state, backlog, and the session log.
> Every other doc (including CLAUDE.md) defers to it or is stamped
> HISTORICAL. Append new session entries at the TOP of section 6 (the
> session log is the last section of the file; newest entry first inside
> it). Update statuses in sections 2/4/5 in place, always stamped with the
> date + the session-entry label that carries the evidence.
>
> STRUCTURE IS LOAD-BEARING: scripts/context_pack.py and
> scripts/state_line.py parse the '## 0.' and '## 6. Session log' headings
> by regex. Do not renumber or rename them.

## 0. Working model

1. Protected source drops (permanently read-only - never modify, move, or
   delete anything under them): `PROPOSAL.md` and
   `BRD_Automation_of_Commission_Model.docx` (the approved spec +
   requirement), `BeyondSure_Commission_Automation_Platform_Proposal.pdf`
   (original PDF), and `Online data Workings/` (real client data workings).
   Read-only evidence.
2. Full edit/run/test freedom EXCEPT the sign-off seams - explicit user
   approval required EVERY session before touching:
   (a) BLESSED CALCULATION LOGIC - commission engine formulas, referral
       rates, GST/TDS %, partner-tier %, motor OD/TP basis matrix once
       finance-approved (pin via scripts/freeze_region.py when it exists);
   (b) EXTERNAL SENDS - any email / partner or insurer MIS / invoice /
       payout file leaving the platform (Phase-2 direct payout folds in);
   (c) REAL COMMISSION DATA - actual/production payout figures or the live
       DB, vs sample/test fixtures.
   Confirmed by the user in session 2 (see section 3).
3. Evidence over memory: every "done/fixed/passes/verified" claim must be
   followed by pasted command output or a file diff, produced AFTER the
   last edit. No evidence = violation.
4. Static gates (`python scripts/preship.py`) are the always-on proof
   layer. Dynamic verification (build / run / metric re-derivation) must be
   RUN and its output pasted - never claimed unrun, never faked, never
   silently skipped.
5. The harness must not protect the bug: hash freezes are hard correctness
   freezes; numeric count/metric baselines are anti-drift TRIPWIRES that
   may be KNOWN-WRONG and stay sign-off-adjustable. Recalibrating a
   baseline lands in the SAME commit as the fix it acknowledges.
6. If a gate fails or anything is unclear: STOP and say so. Never work
   around a failing check. One sprint per chat.
7. Subagent delegation: subagents skip CLAUDE.md entirely. EVERY delegation
   prompt must restate the constraints that matter (see
   DELEGATION_PREAMBLE.txt), and subagent output is a CLAIM until
   re-verified. Vet protocol: re-open every cited file:line YOURSELF;
   hunt by-design-as-bug, mis-attributed evidence, and duplicates.
8. State moves under the chat: before answering ANY "where are we" question,
   re-read the NEWEST session-log entry below plus `git log --oneline -3`
   FIRST - never answer from the session-start pack (a snapshot) or from
   remembered file contents.

## 1. Setup record (one-time provenance)

- 2026-07-03: repo is the BeyondSure Commission Automation Platform
  ("Concord"). Contents: approved `PROPOSAL.md` (spec), source BRD/PDF
  drops, real `Online data Workings/`, and the dev-system kit
  (scripts/ + docs/). No app code yet.
- Environment facts VERIFIED 2026-07-03: Python 3.12.1
  (`C:\Program Files\Python312\python.exe`), Node v22.13.1, Windows 11,
  PowerShell primary. Console often cp1252 -> authored files ASCII-only.
  Local dev Windows-native: no Docker/WSL/Redis/Celery locally.
- Git: core.autocrlf=false + `.gitattributes` `* -text` set (protects
  byte-level hash checks). core.hooksPath set to scripts/git-hooks.
- Gate birth-certificate: dev-system kit deployed and gates proven to catch
  a seeded violation + pre-commit hook proven to block a bad commit - commit
  da629c7 ("session-1: dev-system kit deployed").

## 2. External-comms / send state (SINGLE HOME - no other doc asserts this)

<Chronological blocks per external interaction. Each block records: what
was sent (exact file paths of body + attachments), when, BY WHOM, the
pre-send verification chain, and a NOW-AWAITING list. Drafts are labeled
"DRAFT, NOT SENT". Every session entry's headline also re-asserts
NOTHING SENT when true, so absence of a send is positively recorded.>

- STATE (2026-07-03): NOTHING SENT to date. No external interaction has
  occurred. Seam (b) external sends is untouched.

## 3. Standing decisions / answers (settled - never re-ask)

- 2026-07-03 (session 2): PRODUCT NAME = "Concord". Chosen for the
  reconciliation/agreement premise - insurer MIS and internal payout brought
  into concord; every figure agreed, reconciled, approved, defensible.
  Applied to PROJECT_NAME + all docs. (User decision this session.)
- 2026-07-03 (session 2): SIGN-OFF SEAMS confirmed = (a) blessed calculation
  logic, (b) external sends, (c) real commission data. Phase-2 payout
  execution folds under (b). (User decision this session.)
- 2026-07-03 (session 3): STACK LOCKED (resolves PROPOSAL open Q1) = Django
  + Django REST Framework (backend), React + TypeScript (front-end), SQLite
  locally / PostgreSQL in staging+prod, in-process/threaded jobs locally (no
  Celery/Redis; Windows-native, no Docker/WSL), object storage for documents.
  Keep SQL Postgres-compatible. (User decision.)

## 4. Backlog (P0/P1, stable IDs)

<One line per item with a stable ID (BUG-001, F-A1, ...) coined at
discovery. Update in place: append "[DONE <date> + entry label]" when
closed. Every bug follows the lifecycle: REPORTED -> ROOT CAUSE FOUND ->
FIX PLANNED (user approval) -> FIX IMPLEMENTED (diff shown) -> TESTED
(full-corpus before/after) -> CLOSED (docs updated + its class added to
scripts/audit.py). GATE-TRAP note: before fixing a bug the gates enshrine,
list which baselines/sentinels currently lock the WRONG behavior and plan
their recalibration into the same commit.>

- None yet - no app code. Phase-1 module work (M1-M10) has not started.

## 5. TODO (parked - not this sprint)

- OQ-1 RESOLVED 2026-07-03 (session 3): stack = Django+DRF / React+TS /
  SQLite-local -> Postgres-prod (see section 3). OQ-2..9 still parked:
  hosting cloud, portal/lead-sheet data access, insurer MIS format, upload-
  template lockdown, auth/SSO, historical-data migration, motor OD/TP matrix
  sign-off with finance, PII/retention/backup policy. Resolve before/during
  the module each gates.
- PHASE-1 SPRINT SEQUENCE (1 sprint per chat; inside-out - engine first):
  S0 Walking skeleton - Django+DRF scaffold, SQLite, core domain models,
     test harness wired into preship as the behavior gate.
  S1 Calculation engine (M3) - config-driven; golden-tested against the
     existing Master Payout sheet. Seam (a).
  S2 Ingestion + referral grids (M1+M2) - Excel upload, validate, de-dup,
     Business Closure Sheet, versioned grids.
  S3 Reconciliation + Master Payout (M4) - insurer MIS match, HOLD queue,
     carry-forward.
  S4 Approval workflow + audit (M5+M10) - Pooja->Rashi->Deepak->Finance,
     edit/reject/send-back, before/after capture.
  S5 Outputs (M6+M7) - partner MIS, insurer invoices, dashboards, 6 reports.
  S6 Access + delivery (M9+M8+React UI) - RBAC (4 roles), notifications/
     email (seam (b)), AG-Grid review UI.
  Phase 2 (future): partner portal, direct payout/NEFT.

## 6. Session log (append-only, newest first)

### 2026-07-03 (session 3) - STACK LOCKED + PHASE-1 SPRINT PLAN

- HEADLINE: no seam touched (planning + docs only; no code/data changed).
  Baselines HELD BY CONSTRUCTION. preship full run post-edit (see GATES).
  NOTHING SENT. Committed to master as the session-3 commit.
- SIGN-OFF RECORD:
  1. Stack = Django + DRF (backend), React + TS (front-end), SQLite locally
     / PostgreSQL staging+prod, in-process jobs (no Celery/Redis), object
     storage. Resolves PROPOSAL open Q1. (User decision.)
  2. Local dev DB = SQLite with Postgres-compatible SQL; Postgres in prod.
     (User decision.)
- WORK ITEMS:
  - CLAUDE.md: environment section - stack bullet updated from RECOMMENDED
    to LOCKED (Django+DRF / React / SQLite -> Postgres).
  - docs/WORKLOG.md: section 3 standing decision (stack locked); section 5
    OQ-1 marked RESOLVED + Phase-1 sprint sequence S0-S6 recorded; this entry.
- GATES: `python scripts/preship.py` (full) run AFTER the last edit - output
  pasted in-chat. ascii held (PROPOSAL.md sole grandfathered non-ASCII).
  No new sentinels, no bugfix (no RED/GREEN applicable).
- HONESTY NOTE: none.
- VETTED + DROPPED: none (no delegation this session).
- FOLLOW-UP FLAGGED: Sprint 0 (Django+DRF scaffold + core domain models +
  test gate wired into preship) is the NEXT chat's sprint - not started.
  OQ-2..9 still open (section 5).

### 2026-07-03 (session 2) - PROJECT IDENTITY CONFIGURED (name + seams + env)

- HEADLINE: no seam touched - the seams did not exist yet; this session
  DEFINED them. Baselines HELD BY CONSTRUCTION (no code/data changed;
  config + docs only). preship full run post-edit (see GATES). NOTHING SENT.
  Committed to master as the session-2 commit (identity + source-of-record).
- SIGN-OFF RECORD:
  1. Product name = "Concord" (user chose from 4 candidate names).
  2. Sign-off seams = (a) blessed calc logic, (b) external sends,
     (c) real commission data (user multi-select; Phase-2 payout execution
     deferred into seam (b)).
- WORK ITEMS:
  - CLAUDE.md: title -> Concord; filled seams (a/b/c); domain quality rule
    (NO SILENT WRONG PAYOUT -> route to HOLD, never auto-coerce); CONFIG-not-
    code rule; large-file rule; FULL-CHAIN PROPAGATION list (product line /
    role / approval step); Environment (Py 3.12.1, Node 22.13.1, Windows-
    native no-Docker constraint); Codebase map (dev-kit files; app code NOT
    built); rebuild-chain placeholder.
  - docs/WORKLOG.md: title -> Concord; section 0 protected source drops +
    seams; section 1 setup record (env verified 2026-07-03); section 2
    NOTHING SENT state; section 3 standing decisions (name, seams, stack-
    not-locked); section 5 TODO (9 open questions pointer); this entry.
  - scripts/context_pack.py: PROJECT_NAME = 'Concord'; REMINDERS extended
    with three Concord-specific standing rules (HOLD-not-coerce; the seam
    set; config-is-versioned-data + Windows-native local dev).
  - ORGANISATION / GIT: committed PROPOSAL.md (ASCII spec) + the BRD .docx
    + proposal .pdf as the source-of-record. .gitignore extended to EXCLUDE
    `Online data Workings/` (real client PII + financial data - seam (c);
    kept local, never tracked), and 'Online data Workings' added to preship
    EXCLUDE_DIRS so the data folder is never linted.
- GATES: `python scripts/preship.py` (full) run AFTER the last edit - output
  pasted in-chat. ascii_scan held (authored files ASCII-only; PROPOSAL.md
  the sole grandfathered non-ASCII file at 492). No new sentinels. No bugfix
  this session (no RED/GREEN proof applicable).
- HONESTY NOTE: none. (Session-1 entry below is reconstructed from commit
  da629c7 + repo state, not re-run this session.)
- VETTED + DROPPED: none (no delegation this session).
- FOLLOW-UP FLAGGED: stack choice + the 9 open questions unresolved
  (section 5). App scaffolding (Phase 1, M1-M10) not started. CLAUDE.md
  codebase map + rebuild chain remain placeholders until app code lands.

### 2026-07-03 (session 1) - DEV-SYSTEM KIT DEPLOYED

- HEADLINE: no seam (pre-identity, all slots were placeholders). Gates
  proven: seeded violation caught + pre-commit hook blocked a bad commit.
  NOTHING SENT. Committed as da629c7. (Reconstructed from the commit
  message + repo file listing; not re-run in session 2.)
- WORK ITEMS: deployed scripts/ (preship, audit, context_pack, state_line,
  freeze_region, git-hooks/pre-commit) + docs/ (WORKLOG, FAILURE_MODES,
  RULES, DEVELOPMENT_NOTES, LESSONS_FROM_SHIPS, DELEGATION_PREAMBLE) +
  CLAUDE.md + DEFINITION_OF_DONE.md, all as templates with <slots>.
- GATES: birth-certificate proof - a seeded violation was caught and the
  pre-commit hook blocked a bad commit (per commit da629c7).
- FOLLOW-UP FLAGGED: every <slot> was a placeholder - filled in session 2.
