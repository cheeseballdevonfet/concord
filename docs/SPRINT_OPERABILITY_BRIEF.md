# OPERABILITY-1 sprint brief - measured 2026-09-02 (s107 follow-on 18)

> STATUS: the authority for the OPERABILITY-1 sprint (next build chat).
> Every claim below was mapped by a five-agent read-only sweep on
> 2026-09-02 and the load-bearing citations re-verified first-hand the
> same session (RateGrids.tsx:122-127 disabled buttons; urls.py absence
> of dimensional/document-config/recon-config routes;
> recon_config.append_config zero non-test callers). Line numbers date
> from that day - re-verify before editing near them. The go: Tanish,
> 2026-09-02, "u have all signoffs and greenflags" (recorded in the
> ledger, s107 follow-on 18).

## 1. The gap, in one sentence

Finance/ops cannot run a month without a developer: the grid pipeline
the ENGINE actually prices from is CLI-plus-code-edit only, the closure
upload template cannot be changed from any surface, and two config
stores have an audited service with no API above it.

## 2. What is ALREADY self-serve (do not rebuild)

- Insurer statement mappings: full CRUD on /mis-mappings
  (Operations/Finance/Admin), picked by name at /reconcile import.
  End-to-end operator-serviceable today.
- Calc percentages (GST/TDS/tier/renewal-hold): append-only editor on
  /calc-config (Finance/Admin).
- Ingestion itself: upload, consolidate, revalidate, resolve
  insurers/partners/aliases - all UI.

## 3. What is NOT, measured

1. THE DIMENSIONAL GRID (the engine's own model) has NO API surface:
   zero routes, zero serializers for RateGridVersion / RateGridCell /
   BandScheme / MembershipTable / MotorBasisRule; /admin registers them
   read-only. The /rate-grids screen renders the LEGACY flat RateGrid
   (which the engine does not price from) and both its write buttons
   are disabled stubs. Loading a month is: CODE EDIT grid_parse_specs
   (book spec + md5 pin) -> grid_dryrun_lint -> grid_load_books ->
   grid_activate -> CODE EDIT grid_name_maps (new spellings) ->
   map_grid_names --apply (per month, aliases do not auto-carry) ->
   check_alias_declarations. Six steps, two of them code edits.
2. SOURCE TEMPLATES (closure upload layouts): declared in
   source_templates.py (code), applied by ensure_source_template
   (dry-run default, --update-map for changed keys). The API is a
   read-only list; no write route, no editor screen.
3. DocumentConfig (entity name etc.): audited service exists
   (document_config.append_config), writer is a management command
   only - no route, no view, no UI.
4. ReconConfig (premium tolerance RECON-TOL, hold SLA): audited
   service exists and NOTHING in production calls it - no view, no
   route, no command. The tolerance finance may want to set (the Re 1
   question from RECON-1) currently cannot be set at all.

## 4. The sprint, sliced (order matters)

Slice A - THE CONFIG WRITE SURFACES (small, pattern is proven twice):
copy the CalcConfig/MisColumnMapping stack (single-source role tuple +
can_edit_* helper -> LOUD 403 -> loud service validation -> 400 ->
append-only service + AuditLog in one transaction -> refreshed payload)
for DocumentConfig and ReconConfig. Backend-only first; the screens
join the Config area via the mockup protocol.

Slice B - GRID VISIBILITY (read-only API + screen truth): serializers
+ list/detail routes for the dimensional models; repoint /rate-grids
at the engine's real grid (versions, cells with provenance, band
schemes, membership tables, the motor matrix). Read-only kills the
screen's biggest lie (it shows a model the engine ignores) without
touching any write seam. New screen regions = mockup protocol.

Slice C - THE MONTH RUNBOOK AS A SURFACE (the real prize, and the
careful one): an operator-triggered, staged, audited "load month"
flow wrapping the existing loader steps (dry-run lint report ->
reviewed -> load DRAFT -> reviewed -> activate, each step its own
explicit confirm, RBAC per PROPOSAL: Operations uploads, Finance
approves). The spec edits (parse specs, name maps) STAY code by
design - they are declared, provenance-pinned data; the sprint's goal
is that a month whose book matches the declared shape needs NO
developer. A book that does not match refuses loudly, exactly as
today. Seam (a) discipline throughout: the loader itself is not
changed, only surfaced.

Slice D - TEMPLATE EDITOR (smallest money risk, needs its own think):
a write surface for source templates equals repointing what a column
MEANS, which mis-prices whole books. The existing --update-map
refusal shape must survive any UI: propose-then-confirm with a diff,
never inline edit. Mockup protocol; possibly phase 2 of the sprint.

## 5. Rules the sweep pinned for the build

- The server is the enforcement point; the UI mirrors server-sent
  capability flags, never a client-side role list.
- PROPOSAL RBAC: Admin configuration, Operations upload/grids/runs,
  Finance approve/release, Viewer read-only.
- Every figure with provenance; HOLD/mismatch loud, icon+word+shape;
  presentation reclassifies nothing; money never recomputed
  client-side; INR en-IN.
- New screens/regions: MOCKUP_SPEC_PROTOCOL end to end (spec ->
  Claude Design -> Tanish sign-off -> LEGO rebuild -> conformance
  tracking -> browser-verify both themes).
- One icon family, tokens from tokens.css only (the E5 --warn
  precedent: no invented tokens).
- ASCII in authored source; mockup HTML is the exempt artifact.

## 6. Deliberately out of scope

- Editing the motor basis matrix (config_service.motor_matrix is
  READ-ONLY by design; finance 1.3 is spec-pinned).
- Changing loader semantics, refusal behavior, or the frozen engine.
- U-06 (membership refinements vs a new month's table) - its shape is
  a recorded decision still to pick; do not fold it in silently.
- Auto-carry of name-map aliases across months (deliberate per-month
  re-run; check_alias_declarations is the gate).
