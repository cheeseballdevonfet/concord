# Sprint plan - S6 UI slice 6: Audit Log screen (M10), wired end-to-end

> Executor brief for the NEXT unblocked sprint. One sprint per chat. Subagents
> do NOT see CLAUDE.md - every delegation restates the seams
> (docs/DELEGATION_PREAMBLE.txt). Read docs/WORKLOG.md (newest entry) +
> git log -3 FIRST; this doc is the WHAT, the ledger is the live state.

## 0. One-line goal

Wire the built append-only M10 AuditLog into a real Audit Log screen (spec
screen 13): a filterable, read-only compliance timeline - who did what to which
entity, when, with the before/after snapshot. It is the cleanest possible slice:
a PURE READ over an existing, model-enforced append-only table. No seam is
touched; nothing is computed, sent, or mutated.

Spec: docs/UI_STRUCTURE.md screen 13. Backend: backend/core/models.py AuditLog
(append-only; written today by approvals.py). This is the compliance surface the
per-record drawer timeline only samples; the screen shows the whole ledger.

## 1. Scope decisions (confirm with the user at kickoff)

- NO design prototype exists for Audit Log. Build IN-SYSTEM from the frozen
  Meadow design system + reuse existing components, exactly as Login, Approvals
  and Reconciliation were built. No net-new component is required (a dense table
  + filter pills + an expandable before/after diff are established patterns).
- HONEST CONTENT SCOPE (state this LOUDLY - do not oversell the screen).
  AuditLog TODAY holds ONLY approval-workflow events: approvals.py writes
  approval_enqueue / approval_approve / approval_reject / approval_send_back /
  approval_edit rows on entity_type='CommissionRecord' (grep confirms
  AuditLog.objects.create lives ONLY in approvals.py). Reconciliation,
  ingestion, grid-upload and config changes are NOT yet written to AuditLog:
  recon keeps its OWN typed accountability (ReconciliationItem.released_by/at +
  hold lifecycle), and the Master Payout drawer's payouts.audit_timeline
  RECONSTRUCTS recon/calc events from the domain models, NOT from AuditLog. So
  this screen faithfully renders what AuditLog contains - currently the approval
  chain's decisions + their before/after EDIT snapshots. BROADENING audit WRITE
  coverage (recon release, ingestion, config edits -> AuditLog) is a documented
  FOLLOW-UP, NOT this sprint: it touches write paths across modules and is out of
  scope. The screen must read honestly ("approval decisions" today), never imply
  events it does not hold.
- ROLE GATE on VIEW (confirm): the full cross-entity audit log is a compliance
  surface. Recommend ADMIN + FINANCE may view it (mirrors the Reconciliation
  release-gate pattern: a server-side role set + a UI gate off useAuth, server
  the enforcement point); Operations/Viewer are denied. Decide at kickoff; if
  ungated, it stays behind the IsAuthenticated default like the other reads.
- PAGINATION is MANDATORY (not optional): the audit log is append-only and
  grows UNBOUNDED. The endpoint MUST paginate and the UI MUST page/lazy-load;
  never fetch-all (mirrors the "never read large generated artifacts into
  context" rule, applied to the API surface). Newest-first by default.

## 2. Seam posture (THE headline - the cleanest slice yet; NO seam, NO write)

This slice adds ONE read endpoint + one screen over an append-only table. Hold
the posture in every delegation:

- (a) BLESSED CALC - UNTOUCHED. Nothing imports or invokes engine.py; no money
  is computed or recomputed. The screen renders recorded before/after values
  verbatim. engine.py stays byte-identical (paste md5
  772a22713bee94ddba8a30ccad90b305 before + after as a formality).
- (b) EXTERNAL SENDS - NOTHING SENT. No email / MIS / invoice / export leaves
  the platform. (A CSV/PDF export of the log is a possible LATER slice and would
  be an internal download, not seam (b) - but it is a NON-GOAL here.)
- (c) REAL DATA - SYNTHETIC seed_dev_data only. The seed's approval advances
  already write real AuditLog rows; the screen renders those. No production
  audit data is read (that DB would itself be seam (c)).

NO SILENT WRONG PAYOUT / integrity note: the audit log RECLASSIFIES nothing and
FABRICATES nothing - it is a verbatim window onto recorded rows. The AuditLog
model already FORBIDS update/delete/bulk_update at the ORM layer (append-only);
the UI must MIRROR that - it must never present an edit, delete, or "correct"
affordance, which would imply a mutability the system deliberately denies. A row
with no before/after (a non-EDIT action) shows the action alone, never a guessed
diff.

## 3. Backend deliverable (small - ONE read endpoint + serializer)

- NEW: `GET /api/audit/` (AuditLogListView) - the filtered, paginated,
  newest-first audit trail. Filters (all optional, AND-combined):
  * `entity_type` (e.g. CommissionRecord), `entity_id` (exact),
  * `actor` (username; NULL actor = system),
  * `action` (exact, e.g. approval_approve),
  * `since` / `until` (date or datetime range on timestamp).
  Paginate (DRF PageNumberPagination or an explicit limit/offset with a total
  count + next marker); default page size ~50; DEFAULT ORDER newest-first
  (override the model's oldest-first Meta ordering in the view's queryset).
  Deny-by-default per the chosen role gate (a wrong role -> 403, before any
  data is read); else IsAuthenticated.
- NEW: `AuditLogSerializer` (id, actor username, action, entity_type,
  entity_id, before_values, after_values, timestamp). before/after are raw JSON
  passed through verbatim (money kept as exact-decimal strings as recorded).
- CANDIDATE small addition (decide in-sprint, prefer the smaller change): a
  facets helper so the UI's filter dropdowns show only actions/entity_types that
  actually occur - either a tiny `/api/audit/facets/` (distinct actions +
  entity_types + actors) OR fold a `facets` block into the list response meta.
  If skipped, the UI offers the known approval action set + a free-text
  entity_id box. Keep `makemigrations --check` clean (NO model change expected -
  this is read-only over the existing AuditLog).
- Tests (tests_api_audit.py, new): newest-first ordering; each filter scopes
  correctly (entity_type/entity_id/actor/action/date range) + combined;
  pagination (page size, total, next); before/after JSON passthrough; a NULL
  actor renders as system; auth + the role gate (403 for a denied role,
  deny-before-read); NO write route exists (the append-only model is never
  exposed to POST/PUT/PATCH/DELETE).

## 4. Frontend deliverable (src/screens/audit/)

- Audit.tsx - orchestrator: fetch page 1 with the active filters; loading /
  error / empty states; pagination (a "Load more" appender or numbered pages -
  a load-more list reads well for a timeline). NOT cycle-scoped (the audit log
  is global history, like the Approvals queue - it does not read the top-bar
  cycle).
- FilterBar - the filter controls: entity type + action (pill toggles or a
  small select over the facets/known set), an actor filter, a date-range, and a
  free-text entity_id search. Counts/among-scope where cheap; a filter that
  yields nothing shows an honest empty state with a clear-filter action.
- AuditTable - the dense timeline table: timestamp (dateTimeShort), actor
  (or "system"), action (a labeled StatusBadge-style chip - map the action codes
  to human labels: Enqueued / Approved / Rejected / Sent back / Edited), entity
  (type + id). A row whose entity is a CommissionRecord DEEP-LINKS to where it
  lives (Master Payout / Approvals) where one exists; other entity types render
  as plain text (never a dead link).
- BeforeAfter (expandable) - a row with before/after expands to a compact
  key: before -> after diff (only the changed keys), reusing the EDIT snapshot
  rendering shape the Approvals decision-history already shows. A row with no
  before/after shows the action alone. Render values generically (never assume a
  fixed schema); money-shaped strings render as-is (do NOT reformat - it is a
  recorded value, not a live figure).
- READ-ONLY, always: nothing on this screen edits, deletes, or "corrects" a
  row - it is a ledger. No bulk actions, no row menu with mutations.
- Wiring: nav audit built:true; /audit route (already a placeholder -> swap to
  the real screen); the Master Payout / Approvals drawer's audit timeline MAY
  deep-link to the Audit Log filtered to that record (assess; optional). Consume
  the API via api/client.ts (add getAuditLog(filters, page)) + api/types.ts
  shapes (AuditEntry / AuditPage). If a view role gate is chosen, hide the nav
  item + guard the route for denied roles (server re-enforces).
- Reuse inventory: the dense-table CSS pattern, StatusBadge (action chips),
  format.ts (dateTimeShort), glyphs, the Approvals before/after rendering, the
  state (loading/error/empty) blocks.

## 5. Non-goals / deferred (surface honestly, do not half-build)

- BROADENING audit WRITE coverage (recon release / ingestion / grid + config
  edits -> AuditLog) -> a separate follow-up; this sprint READS what exists.
  Do NOT retrofit AuditLog.objects.create calls across modules here.
- Exporting the audit log (CSV/PDF) -> a later slice (an internal download).
- Real-time / streaming updates -> later; a manual refresh is fine.
- A cross-entity "what changed" reconstruction that MERGES AuditLog with the
  recon/calc timeline (payouts.audit_timeline) -> later; keep the two distinct
  (this screen is the AuditLog table, the drawer is the per-record reconstruction).

## 6. seed_dev_data (synthetic, seam (c))

seed_dev_data ALREADY writes real AuditLog rows: its approval advances call
approvals.enqueue + approvals.decide(APPROVE), which append approval_enqueue /
approval_approve rows on the scenario's CommissionRecords. Reuse them. Tune ONLY
if the screen needs a wider spread to demo the filters + the before/after diff
(e.g. a seeded approval_edit with a real before/after money snapshot, or a
reject / send_back) - keep it create-once + idempotent, synthetic, and remember
the scenario is guarded by its batch marker (a re-run must not duplicate or
re-append to the append-only log).

## 7. Gates (same bar as session 17; DO NOT ship without)

- Full `python scripts/preship.py` -> 5 checks, 0 failed, AFTER the last edit.
- engine.py md5 UNCHANGED (paste before + after: 772a22713bee94ddba8a30ccad90b305)
  - trivially, since nothing imports it; paste it anyway.
- `makemigrations --check --dry-run` clean (NO model change expected).
- New backend tests green (the list endpoint + filters + role gate); full django
  suite green.
- Frontend: tsc, eslint 0, vitest (add a unit test for any pure helper - e.g. an
  action-label map or the before/after diff builder), vite build - all green.
- Browser-verify in dark + light: the timeline lists the seed's approval events
  newest-first; a filter (by action / entity / actor / date) scopes the list; an
  EDIT row expands to its before/after diff; a denied role (if gated) cannot
  reach the screen; pagination loads more. No console errors. (Playwright/system
  Chrome; remove playwright-core after.)
- ASCII-only authored source; ONE sprint; no seam touched; nothing sent.

## 8. Risks / watch-items

- CONTENT HONESTY (the headline risk): the log is approval-centric TODAY. The
  screen (and its empty/looks-thin states) must read truthfully - "approval
  decisions" - and never imply recon/ingestion/config events it does not hold. A
  reviewer expecting a full cross-system trail will find only approvals until
  write-coverage broadens (the documented follow-up). Say so on-screen if it
  helps (a small honest note), never dress it up.
- PAGINATION discipline: the append-only log is unbounded - never fetch-all,
  never hold the whole table in memory/context. Page or lazy-load; the endpoint
  enforces a page size.
- before/after schema: values are arbitrary recorded JSON (money as strings,
  field snapshots). Render generically (key: before -> after); NEVER reformat a
  recorded money string as a live figure, and never assume a fixed key set.
- APPEND-ONLY mirroring: the model forbids mutation; the UI must expose NO edit/
  delete/correct affordance. An audit log you can edit is not an audit log.
- Role gate on VIEW: confirm who may see the full log (recommend Admin+Finance);
  the server is the enforcement point, the UI gate mirrors it.
- Deep-links: only entity types with a real screen (CommissionRecord) link out;
  everything else is plain text - never a dead link.
