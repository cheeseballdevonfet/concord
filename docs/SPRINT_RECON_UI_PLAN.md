# Sprint plan - S6 UI slice 5: Reconciliation screen (M4), wired end-to-end

> HISTORICAL (DONE session 17; record, not instructions). Details have since
> moved on - e.g. DR-1c (s40) widened the ImportPanel accept to
> .xlsx/.xls/.csv. The ledger is the live state.
> Executor brief for the NEXT unblocked sprint. One sprint per chat. Subagents
> do NOT see CLAUDE.md - every delegation restates the seams
> (docs/DELEGATION_PREAMBLE.txt). Read docs/WORKLOG.md (newest entry) +
> git log -3 FIRST; this doc is the WHAT, the ledger is the live state.

## 0. One-line goal

Wire the built M4 reconciliation engine (insurer MIS -> match vs Master Payout ->
Matched / Mismatch / Not-found -> payout HOLD + carry-forward + release) to a
real Reconciliation screen: an import panel, a per-cycle reconciliation table,
and the cross-cycle hold / carry-forward queue with a release action. This is the
screen that makes the mismatches + holds that Master Payout and the Dashboard
already SURFACE actually get created (import a MIS) and cleared (release a hold).

Spec: docs/UI_STRUCTURE.md screen 6. Backend: backend/core/recon.py (M4 engine,
DONE session 10) + the built `/api/recon/*` endpoints (views.py / serializers.py).

## 1. Scope decisions (confirm with the user at kickoff)

- NO design prototype exists for Reconciliation (only Dashboard / Master Payout /
  Rate Grids had one). Build IN-SYSTEM from the frozen Meadow design system +
  reuse existing components, exactly as Login and Approvals were built. No new
  net component is strictly required (the table + drawer + segmented filter +
  hold-queue list are all established patterns); the one net-new piece is the
  IMPORT panel (a file dropzone + cycle + result summary).
- The record-detail drawer REUSES the shared components/DetailDrawer + ChainView/
  AuditTimeline (session 16) via GET /api/payouts/<id>/ - which ALREADY renders
  the reconciliation summary + variance + the audit timeline. Do NOT build a
  second detail view; a recon-table row opens the same drawer.
- The per-insurer COLUMN-MAPPING UI (the spec's "per-insurer column mapping") is
  DEFERRED. The backend parses via SourceTemplate / a header-alias parser
  (OQ-4 interim); this slice imports with the existing parser + optional
  sheet-name / header-row inputs. A mapping editor is a later slice.

## 2. Seam posture (THE headline - the THIRD write-from-UI area; still NO seam)

Master Payout is read-only; Approvals writes workflow decisions (slice 4); this
slice writes RECONCILIATION state: an import RUNS a reconciliation (stages MIS
rows + creates ReconciliationItems + sets payout holds) and a release CLEARS a
hold. Hold the seams - none is touched, but the posture MUST be stated in every
delegation:

- (a) BLESSED CALC - UNTOUCHED. Reconciliation READS CommissionRecord and
  computes RECON deltas only (variance = incoming MIS - outgoing payout; the
  out-basis is the finance-confirmed net_payable). It never computes or
  recomputes a payout; recon.py does NOT import engine.py and engine.py stays
  byte-identical (paste md5 772a22713bee94ddba8a30ccad90b305 before + after). The
  UI recomputes nothing - it renders server-computed variances + results.
- (b) EXTERNAL SENDS - NOTHING SENT. The spec's "notify Financial Operations" on
  a mismatch / carry-forward is M8 (seam (b)) - a documented hook that fires
  nothing today; this slice triggers no email / MIS / invoice / payout. Leave the
  hook untouched. The import / reconcile / release are INTERNAL state writes.
- (c) REAL DATA - SYNTHETIC seed_dev_data only. Uploading a REAL insurer MIS or
  reconciling REAL production payouts would itself be seam (c); the dev build
  imports the seed's synthetic MIS scenario. A real-MIS upload path is gated
  behind seam (c) sign-off.

NO SILENT WRONG PAYOUT is the load-bearing invariant here: a MISMATCH / NOT_FOUND
/ premium-variance is surfaced LOUD and routes the record to a payout HOLD - never
auto-coerced to a "reconciled" number. The release of a hold is an ACCOUNTABLE
action (records released_by + released_at + note, GAP-S3c); the UI must make the
reason visible and never let a held figure read as payable.

## 3. Backend deliverable (small - most already exists)

Assess whether ONE small read addition is warranted; otherwise reuse as-is.

- ALREADY BUILT, reuse as-is:
  * `POST /api/recon/upload/` (multipart: file + cycle_month + optional
    sheet_name + header_row_index) -> stages the MIS + reconciles the cycle's
    default scope -> returns the run + a report. (views.ReconciliationUploadView)
  * `GET /api/recon/runs/` (list, newest first) + `GET /api/recon/runs/<id>/`
    (detail: mis_rows + items). (ReconciliationRun[Detail]Serializer)
  * `GET /api/recon/holds/` -> the OPEN hold / carry-forward queue, oldest
    first-held first (ReconciliationItemSerializer).
  * `POST /api/recon/items/<id>/release/` {note?} -> release an OPEN held item
    (200 / 400 if not open / 404). Records released_by + released_at.
  * `GET /api/payouts/<id>/` -> the drawer's derivation + reconciliation + audit.
- CANDIDATE small addition (decide in-sprint, mirror the Approvals overview
  pattern - a read-only convenience, NO model change): the Reconciliation screen
  is CYCLE-oriented (top-bar cycle), but `/api/recon/runs/` is not cycle-filtered.
  Add a `?cycle=YYYY-MM` filter to ReconciliationRunListView (like the other
  cycle endpoints) so the screen can fetch "this cycle's runs" and show the
  latest; OR add a tiny `/api/recon/summary/?cycle=` that returns the latest run
  + its item counts + the cycle's hold count. Prefer the smaller change; keep
  `makemigrations --check` clean (NO model change expected).
- Tests: extend tests_api_s3.py for any new read (cycle filter / summary) -
  per-cycle scoping, empty-cycle -> empty, auth required. The upload / reconcile
  / release write paths are ALREADY covered by tests_api_s3 + tests_recon; add
  only the gaps the UI surfaces.

## 4. Frontend deliverable (src/screens/reconcile/)

- Reconcile.tsx - orchestrator: cycle-scoped (useOutletContext cycle, like Master
  Payout). Fetch the cycle's latest run (+ its items) + the hold queue; loading /
  error / empty (pre-import) states. Landing state when no run exists for the
  cycle = the IMPORT panel foregrounded ("No reconciliation run for <cycle> yet").
- ImportPanel.tsx (net-new) - a file dropzone (accept .xlsx) + the cycle (from
  the top bar) + optional sheet-name / header-row inputs + a Reconcile button.
  On success show the run REPORT summary (rows staged, matched / mismatch /
  not-found counts) and refresh the table + hold queue. A parse / validation
  failure is a LOUD, specific error (the backend returns why). This is the FIRST
  file-upload-from-UI - see the client.ts note in section 8.
- ReconTable.tsx - the per-run reconciliation table (dense-table pattern +
  StatusBadge). Columns (spec 6): policy / partner / Master-Payout value
  (outgoing) / insurer-MIS value (incoming) / variance / result
  (Matched / Mismatch / Not-found) / hold reason. Exception rows (mismatch /
  not-found / on-hold) get the row tint + left mark + LOUD result badge (reuse the
  statusMeta vocabulary). A null/withheld figure renders as a dash, never a
  fabricated number. Click a row -> the shared DetailDrawer (getPayout(id)).
- HoldQueue.tsx - the cross-cycle carry-forward queue (/api/recon/holds/): one row
  per OPEN held item, aged by first_held_cycle / cycles_carried, with the hold
  reason + a Release action (a confirm + optional note -> POST release ->
  refetch). Release is accountable: surface who/when after release. Gate the
  Release action behind a role if the spec requires (reviewer/finance) - if so,
  read the gate from the user role (useAuth), consistent with the deny-by-default
  server (the release endpoint is IsAuthenticated; confirm whether a role gate is
  wanted, else any authed user may release as today).
- Segmented filter (reuse SegmentedFilter): All / Matched / Mismatch /
  Not-found (over the run's items), counts over the full run scope (never shrink).
- States (spec screen 6): pre-import (no run -> import panel), mismatches queue
  (filter), all-reconciled (a clean run -> a calm "all N reconciled" state),
  loading, error. Make hold/mismatch LOUD; a clean run should feel resolved.
- Wiring: nav reconcile built:true; /reconcile route (already a placeholder ->
  swap to the real screen). The Master Payout drawer's + Dashboard's hold /
  mismatch affordances MAY deep-link here (assess; do not duplicate the release
  flow). Consume the API via api/client.ts (add getReconRuns / getReconRun /
  getHoldQueue / releaseHold + a MULTIPART uploadRecon) + api/types.ts shapes
  (ReconRun / ReconItem / InsurerMisRow / the report).
- Reuse inventory: DetailDrawer + ChainView/AuditTimeline (the row drawer),
  SegmentedFilter, StatusBadge, statusMeta vocabulary, the dense-table CSS
  pattern, format.ts, cycles, glyphs.

## 5. Non-goals / deferred (surface honestly, do not half-build)

- Notifications / email on a mismatch or carry-forward (M8, seam (b)) -> later;
  leave the hook. The spec's "notify Financial Operations" is NOT wired.
- The per-insurer column-mapping editor -> later slice (import uses the existing
  parser + sheet/header inputs this slice).
- Bulk release (release many holds at once) -> later.
- A real-insurer-MIS upload path (seam (c)) -> gated behind sign-off; dev imports
  the synthetic seed MIS.
- Editing / re-running a specific historical run's mapping -> later.

## 6. seed_dev_data (synthetic, seam (c))

seed_dev_data ALREADY runs a reconciliation for the JUL cycle (a clean match, a
premium variance -> MISMATCH, an out>=in loss -> MISMATCH, one NOT_FOUND ->
payout hold; calc-HOLD records out of scope). Reuse it. Tune ONLY if the screen
needs a second run or a multi-cycle carry-forward to demo the aging column (e.g.
a hold that carries from a prior cycle) - keep it create-once + idempotent, no new
real data. Note: session-16's browser verification advanced some approval records;
a fresh seed on a clean DB reproduces the documented distribution.

## 7. Gates (same bar as session 16; DO NOT ship without)

- Full `python scripts/preship.py` -> 5 checks, 0 failed, AFTER the last edit.
- engine.py md5 UNCHANGED (paste before + after: 772a22713bee94ddba8a30ccad90b305).
- `makemigrations --check --dry-run` clean (NO model change expected).
- New backend tests green (any read addition); full django suite green.
- Frontend: tsc, eslint 0, vitest (add a unit test for any pure helper - e.g. a
  recon-status-meta or variance-format helper), vite build - all green.
- Browser-verify the REAL round-trip in dark + light: IMPORT the seed MIS for a
  cycle -> the table populates with Matched / Mismatch / Not-found; a NOT_FOUND /
  mismatch shows a LOUD hold + no fabricated figure; RELEASE a held item ->
  it leaves the OPEN hold queue and records released_by/at. No console errors.
  (Playwright/system Chrome; remove playwright-core after.)
- ASCII-only authored source; ONE sprint; no seam touched without sign-off;
  nothing sent externally.

## 8. Risks / watch-items

- FIRST file-upload-from-UI: the multipart POST must NOT set Content-Type
  manually (let the browser set the multipart boundary) - client.ts currently
  hard-sets application/json + JSON.stringify; add a SEPARATE multipart path that
  sends FormData, omits Content-Type, and STILL sends the X-CSRFToken header
  (non-GET). Verify against the vite proxy (changeOrigin:false, session 16 - the
  CSRF Origin fix already applies to multipart POSTs too).
- Cycle-vs-run scoping: a cycle can have MULTIPLE runs. Decide the screen shows
  the LATEST run for the cycle (newest created_at) - state it, and make the hold
  queue explicitly CROSS-CYCLE (carry-forward is not cycle-scoped, like the
  Approvals queue is work-to-do). Do not conflate the two.
- NO SILENT WRONG PAYOUT: a released hold leaves payout_hold=True and only flips
  hold_state to RELEASED (session-14 finding) - the table must key "cleared" on
  hold_state, NOT the sticky payout_hold flag, so a released record shows a clean
  state, and display_status stays consistent with Master Payout.
- The "notify" temptation: the spec lists "notify Financial Operations" - it is
  seam (b) and NOT wired; if a button is shown it must be an honest disabled /
  staged affordance, never a live send.
- Reconcile is DESTRUCTIVE-ish (re-running import restages + re-reconciles):
  confirm the backend's re-run semantics (a new run vs supersede) and surface it
  honestly; do not let a re-import silently double-count or lose a prior hold's
  carry-forward lineage.
- Role gate on Release: confirm with the user whether release is reviewer/finance-
  only (spec implies a reviewer approves the release). If gated, read the role
  from useAuth (server stays the enforcement point).
