# Mockup request: Vendor Sync Review (Concord / DR-3b)

> STATUS: SPEC HANDOFF (authored session 39, 2026-07-20). The DR-3a backend is
> BUILT + tested (vendor_sync.py, /api/vendors/sync/*, WORKLOG s39); the
> screen is NOT built. Next: Tanish pastes the part below the rule into Claude
> Design, reviews the returned mockup, signs off; a build chat then rebuilds
> it from production components (the LEGO rule) and wires these real
> endpoints. Save the received artifact beside this spec as
> `DR-3b-vendor-sync-review.mockup.html` (ASCII-exempt).
>
> Authored per `docs/MOCKUP_SPEC_PROTOCOL.md`. Grounded in the verified DR-3a
> backend contract (VendorSyncBatch / VendorRow, vendor_sync.stage_payload /
> commit_batch / VENDOR_COMMIT_ROLES, the four /api/vendors/sync/ endpoints).
> Every field / endpoint / role below exists today; anything needing new
> backend sits under "Build notes" and is kept out of the mockup as a working
> feature.

---

## Mockup request: Vendor Sync Review (Concord)

You are Claude Design. Produce a single self-contained static HTML mockup for
a new screen in Concord, an internal commission-automation platform for a
finance/operations team. You cannot see the codebase, so everything you need
is below. Apply Concord's locked design system (the "Meadow" skin: solid flat
surfaces, editorial serif headings + clean UI sans + monospace numerics, one
inverting accent, status-only color, one inline stroked-SVG icon set, WCAG
AA, light and dark, reduced-motion respected). Render EVERY state named in
this spec as stacked, clearly labeled sections. Use only the synthetic data
given. ASCII only.

### 1. Context / Goal

BeyondSure's partner master (the canonical list of referral partners - each
partner's name, business code, type, GST registration, TDS basis) will soon
be fed from the client's vendor system via an exported payload. Importing it
blindly would be dangerous: partner identity steers real commission money, so
a vendor row that DISAGREES with the master (a different code, a flipped GST
flag, a changed type) must be surfaced to a human, never silently applied.

This screen is that safety valve. An operator imports a vendor payload file;
the platform STAGES it and classifies every row against the partner master:

- **New** - no matching partner; committing CREATES it.
- **Matched** - an existing partner, nothing material differs; committing may
  apply only two strictly ADDITIVE proposals: fill a partner's EMPTY code, or
  record the vendor's spelling as an alias.
- **Conflict** - the row disagrees with the master on a material field. A
  commit NEVER applies it; the row stays surfaced until a human resolves it
  at the source (or on the Partners screen).
- **Error** - the row is unusable (missing name, unrecognised type token,
  duplicate within the payload). Stated reason, never guessed.

A reviewer reads the classification, then a Finance/Admin user COMMITS the
batch: new partners are created, additive proposals applied, everything else
skipped LOUDLY with its reason. The goal: a calm review surface where "what
will change" is unmistakable BEFORE it happens, and where a conflict is loud,
never a footnote.

### 2. Users + roles

- **All signed-in roles** (Admin, Operations, Finance, Viewer) can import a
  payload, browse batches, and read every row + reason. Staging touches
  nothing canonical, so it is open.
- **Committers** - roles **Finance** and **Admin** only - see and may use the
  "Commit batch" action.
- Everyone else sees the commit action ABSENT, replaced by a short note:
  "Review only - committing to the partner master is Finance / Admin."
  Render this role-locked state explicitly.

The UI mirrors the server gate; the server is the real enforcement point.

### 3. Placement

A standalone screen in the same nav area as the Partners directory, rail
label "Vendor Sync", route `/vendor-sync`. It is the staging companion to
the Partners screen (which stays the canonical directory).

### 4. Layout regions & hierarchy

Top to bottom:

1. **Header** - title "Vendor Sync" + one-line editorial subtitle ("Stage a
   vendor payload, review it against the partner master, commit only what
   agrees"). At the right: an **Import payload** button (all roles) that
   opens a compact import panel (file picker, JSON only) - like the app's
   existing file-import panel on the Reconciliation screen.
2. **Batch strip** - a horizontal list of staged batches, newest first (like
   the app's batch list on the Business Closure screen): each card shows the
   source label, staged date, uploader, a status chip (Staged / Committed /
   Failed) and a tiny count summary. Selecting a card loads it below. The
   newest batch is selected by default.
3. **Review panel** (primary region, the selected batch):
   - a **count row** of five stat chips - New / Matched / Conflict / Error /
     Committed - each a number + word + glyph (status is never color-only);
   - a **segmented filter** (like the app's animated segmented control):
     All / New / Matched / Conflict / Error / Committed, counts on each;
   - the **rows table** (dense, sticky header) - columns: # (payload row),
     Vendor name, Code, Type, GST, TDS, Match (how it matched: code / name /
     alias, or a dash), Matched partner (or a dash), Status chip, Reason
     (truncated, full text in the drawer). Clicking a row opens the detail
     drawer.
4. **Commit bar** - a right-aligned bar under the table, Finance/Admin only:
   a summary sentence ("Committing will create 1 partner, fill 1 code, add 1
   alias; 2 rows will be skipped") + the primary **Commit batch** button.
   Committed / Failed batches show a past-tense summary instead of the
   button.
5. **Row detail drawer** - a right-side detail drawer (like the app's record
   drawer): the parsed vendor fields side-by-side with the matched partner's
   current values; for a CONFLICT a per-field "current vs vendor" diff table
   with the differing rows highlighted; for a MATCHED row its additive
   proposals ("Will fill empty code: VD-1003", "Will add alias: ..."); the
   full reason text; and a collapsed "Raw payload item" JSON block
   (provenance - the exact object the vendor sent).

### 5. Element-by-element inventory

- `btn-import` (header, button, all roles): opens the import panel.
  States: default / hover / focus / disabled-while-uploading.
- `panel-import` (dismissible panel): file input (accept .json), helper line
  "A vendor payload export (JSON). Nothing touches the partner master until
  a Finance/Admin commit.", primary "Stage payload" + secondary "Cancel".
  Binding: POST `/api/vendors/sync/import/` (multipart field `file`).
  On success: the new batch appears selected with a success flash ("Staged
  3 rows - 1 new, 1 matched, 1 conflict"). On failure: a LOUD inline error
  in the panel with the server reason (see states 9-10).
- `strip-batches` (cards, all roles): one card per batch; keyboard
  focusable, selected card visibly distinct beyond color. Binding: GET
  `/api/vendors/sync/`.
- `chips-counts` (5 stat chips): derived from the selected batch's counts.
- `seg-status` (segmented filter): client-side row filter; each segment
  label + count; the active segment is animated per the app's control.
- `tbl-rows` (table): rows from GET `/api/vendors/sync/<id>/`. Row click /
  Enter opens `drawer-row`. Status chip vocabulary (word + glyph + tone):
  New (neutral-positive), Matched (calm), Conflict (alert/red-tone),
  Error (alert), Committed (success).
- `drawer-row` (detail drawer): sections per section 4.5; Escape closes;
  focus returns to the row (annotate, do not script).
- `bar-commit` (Finance/Admin only): summary sentence + `btn-commit`.
  Binding: POST `/api/vendors/sync/<id>/commit/`. Opens `modal-commit`
  first - never one-click.
- `modal-commit` (confirm modal, like the app's confirm dialogs): title
  "Commit to the partner master?", an explicit apply-list ("Create: Sample
  Vendor Gamma", "Fill code VD-1003 on Plain Partner", "Add alias ..."),
  an explicit skip-list with reasons ("Row 2 - conflict: gst_registered
  differs", "Row 4 - error: duplicate vendor code"), a warning line
  "Conflicts are never applied. This writes the canonical partner master
  and is audited.", buttons "Commit batch" (primary) / "Cancel". Confirm
  disables both buttons and shows a working state while in flight.
- `flash-status` (inline, persistent, `role="status"`): success / failure
  messages after import or commit.

### 6. Every screen state

Render each as its own labeled section:

1. **Loading** - skeleton header, ghost batch cards, ghost table rows.
2. **Empty (no batches)** - a quiet empty panel: "No vendor payloads staged
   yet." + the Import payload button; one explanatory sentence about the
   stage-review-commit flow.
3. **Populated / staged review** - the default: the 5-row synthetic batch
   of section 7, mixed statuses, commit bar visible (Finance view).
4. **Filtered** - segmented filter on "Conflict" showing only conflict rows.
5. **Filtered-empty** - filter on "Committed" with zero rows: "No committed
   rows in this batch."
6. **Row drawer - conflict** - open on the GST-conflict row: the
   current-vs-vendor diff table with the differing field highlighted.
7. **Row drawer - matched with proposals** - open on the code-fill row.
8. **Commit confirm** - `modal-commit` open with the apply/skip lists.
9. **Committing** - the modal's in-flight state (buttons disabled, subtle
   progress cue; annotate reduced-motion behavior).
10. **Commit success** - flash "Committed: 1 partner created, 1 code
    filled, 1 alias added; 2 skipped." + the table re-rendered: committed
    rows now Committed, the conflict row STILL Conflict (loud), the batch
    card chip now Committed, the commit bar replaced by the past-tense
    summary "Committed 20 Jul 2026 by finance".
11. **Commit failure** - the modal closed, a LOUD failure flash with the
    server reason ("This batch was already committed."); nothing changed.
12. **Import failure** - the import panel with an inline error: "Could not
    read the payload: Payload dict must carry exactly one vendor list under
    one of vendors, data, items, results (found: none)."
13. **Failed batch selected** - a Failed batch card selected: no table, a
    LOUD explanation panel with the stored reason, guidance to re-export.
14. **Role-locked (Viewer)** - the same review, import still available, no
    commit bar; the "Review only - committing to the partner master is
    Finance / Admin." note in its place.
15. **Stale-staging conflict** - one row whose reason reads "partner master
    changed since staging (now matches 'Sample Vendor Gamma') - re-stage
    the payload" (this happens when the master moved between staging and
    commit; the commit refused it).

### 7. Data shapes + synthetic sample content

Batch (GET `/api/vendors/sync/` -> `{batches: [...], can_commit: bool}`):

    {"id": 7, "source_label": "upload:vendors_jul.json",
     "original_filename": "vendors_jul.json", "status": "STAGED",
     "status_label": "Staged / classified", "notes": "",
     "uploaded_by": "operations", "committed_by": null,
     "committed_at": null,
     "counts": {"NEW": 1, "MATCHED": 2, "CONFLICT": 1, "ERROR": 1,
                "COMMITTED": 0, "total": 5},
     "created_at": "2026-07-20T10:12:00Z"}

Also render: batch 6 = COMMITTED ("file:vendor_payload_sample.json",
committed_by "finance"), batch 5 = FAILED (notes: "Payload dict must carry
exactly one vendor list under one of vendors, data, items, results (found:
none)").

Rows of batch 7 (GET `/api/vendors/sync/7/` -> adds `rows`):

    #0 name "Sample Vendor Gamma", code "VD-1003", type "TYPE_1",
       gst false, tds "INDIVIDUAL", status NEW, match -, partner -,
       reason ""
    #1 name "Plain Partner", code "VD-1003"... use "VD-1010", type
       "TYPE_2", gst false, tds "INDIVIDUAL", status MATCHED, match
       "name", partner "Plain Partner",
       diff {"proposals": {"code_fill": "VD-1010"}}
    #2 name "Coded Partner", code "VC-100", type "TYPE_1", gst TRUE,
       tds "ORGANISATION", status CONFLICT, match "code", partner
       "Coded Partner",
       diff {"gst_registered": {"current": false, "vendor": true}},
       reason "differs from the partner master: gst_registered - never
       auto-applied; resolve via the Partners screen"
    #3 name "Coded Partner Pvt Ltd", code "VC-100", status MATCHED,
       match "code", partner "Coded Partner",
       diff {"proposals": {"alias_add": "Coded Partner Pvt Ltd"}}
    #4 name "Sample Vendor Gamma", code "VD-9999", status ERROR,
       reason "duplicate vendor name in this payload (also row 0)"

GST renders as "Yes"/"No"/dash (absent). Absent values are a dash, never a
fabricated blank-as-zero. Reasons render verbatim - they are authored
sentences, not codes.

### 8. Interactions / behavior

- Import: pick file -> "Stage payload" -> POST import -> select the new
  batch + flash. No partner data changes.
- Select batch card -> load its rows (GET detail).
- Segmented filter -> client-side filter; counts stay whole-batch.
- Row click -> drawer. Escape / close returns focus to the row.
- Commit: button -> confirm modal (apply-list + skip-list) -> POST commit ->
  success flash + re-render. Irreversible; always behind the confirm.
- A Committed batch is read-only history; a re-commit attempt is refused by
  the server (400) and surfaces as state 11.

### 9. Validation & error rules

- Import panel: a non-JSON file or an unreadable payload is a LOUD inline
  error at the panel with the server's reason; nothing is staged silently.
- Commit: only visible to Finance/Admin (server re-enforces with 403); a
  non-staged batch returns 400 with "Batch N is COMMITTED - only a STAGED
  batch can be committed."; the modal always shows the skip-list BEFORE
  confirm - a commit with zero applicable rows still lists why everything
  is skipped and may proceed (it marks the batch reviewed).
- No client-side mutation of row values anywhere - this screen fixes
  nothing in place (see non-goals).

### 10. Accessibility notes

WCAG AA contrast in both themes. Every status carries word + glyph + tone
(never color-only). Table rows keyboard-focusable and Enter-openable; the
drawer and the modal are labeled dialogs with focus trap + Escape (annotate
in the static mockup). Visible focus rings throughout. `role="status"` on
the flash. Reduced motion: the segmented-control slide and drawer slide
become instant. Both themes rendered as two stacked galleries.

### 11. Explicit non-goals / do-NOTs

- NOT a partner editor: no editing of vendor values, no inline conflict
  resolution, no partner type/slab changes here. Conflicts are resolved at
  the source or on the Partners screen; this screen only classifies and
  commits the safe subset.
- NO live vendor API call and no polling - payloads arrive as files (the
  approved live pull is a future decision, A-1). Do not invent a "Sync now"
  button.
- NO deletion of batches or rows; history is append-only.
- NO dispatch / notification send anywhere.
- Do not invent extra vendor fields beyond section 7 - the payload schema
  is provisional until the client's real sample arrives; the raw JSON block
  is the honest home for anything unexpected.

### Output format (restated)

A SINGLE self-contained static HTML artifact: inline CSS only (minimal
presentational inline JS only if a state truly needs it); no external
dependencies, CDN, remote fonts/scripts/images, real logic, or network
calls. The locked Concord design system applied - one icon set, one token
scheme, status-only color. ALL states of section 6 rendered as stacked,
clearly labeled sections; BOTH themes as two stacked galleries (light then
dark), not a JS toggle. Interactive behaviors are annotated notes + focus/
selected snapshots, not working interactions. Realistic synthetic data from
section 7 only. Responsive.

---

## Build notes (for the Concord builder - the design tool ignores these)

1. All four endpoints exist (DR-3a, s39): GET `/api/vendors/sync/`,
   POST `/api/vendors/sync/import/` (multipart `file` or a raw JSON body),
   GET `/api/vendors/sync/<pk>/`, POST `/api/vendors/sync/<pk>/commit/`
   (Finance/Admin via vendor_sync.VENDOR_COMMIT_ROLES; `can_commit` comes
   back on the list endpoint for the UI mirror).
2. The commit-modal apply/skip lists are DERIVED client-side from the rows
   already loaded (status + commit_blocked_reason + diff.proposals) - no new
   endpoint needed. The POST returns the authoritative `summary`
   (created / code_filled / aliases_added / accepted / skipped[]) - render
   the flash from THAT, not the prediction.
3. Status vocabulary imports from types.ts once added there (VendorRowStatus
   / VendorSyncBatchStatus unions + a vendorStatusMeta map, mirroring
   payoutStatusMeta) - single source, never a redeclared copy.
4. Reuse: SegmentedFilter, DetailDrawer, the ur-style confirm modal
   (Users & Roles / Invoices), the Reconciliation import panel pattern, the
   Business Closure batch-list pattern. No new primitives expected.
5. The row drawer's "current vs vendor" table renders `diff` verbatim;
   booleans as Yes/No. The raw JSON block renders `raw` pretty-printed.
