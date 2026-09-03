# OPS-C - Grid Loads: load a month's rate books without a developer (lint -> review -> DRAFT -> review -> activate)

> SPEC status: SIGNED OFF 2026-09-03 (Tanish dropped the Claude Design export
> `Grid Loads (standalone).html`) and BUILT the same day (s107 follow-on 23) -
> the received mockup is `OPS-C-grid-loads.mockup.html` beside this file; the
> screen is `frontend/src/screens/grid-loads/`; the divergences from the
> mockup are conformance-tracked in `frontend/README.md`. Sprint:
> OPERABILITY-1 slice C. Backend (s107 follow-on 22): `GET/POST
> /api/grids/loads/`, `GET /api/grids/loads/<id>/`, `POST .../draft/`, `POST
> .../activate/`, `POST .../abandon/`, tested (34 tests), role-gated.

You are a design tool rendering a mockup. You cannot see the codebase;
everything you need is in this spec. Invent no domain data, controls or
behavior beyond what is described.

## 1. Context / Goal

Concord prices commission from versioned referral-rate grids. Each month
finance sends two Excel "books" (a 70% book and an 85% book, one per
partner slab). Today a developer loads them from a shell in three acts:
a dry-run lint, a DRAFT load, an activation. Goal: a screen where an
operator does the same three acts, each as its own explicit, audited
step, with the lint report in front of the reviewer before every yes.
A book that does not fit the declared layout is REFUSED loudly - it is
never guessed at. Nothing prices until activation.

Vocabulary: a SHAPE is a declared book layout (which sheets, which
blocks are parsed). A BATCH is one uploaded book walking the steps:
LINTED (reviewable) or REFUSED (a blocking finding; terminal) ->
DRAFTED (DRAFT versions exist; nothing prices) -> ACTIVATED (the engine
now prices from it; terminal). ABANDONED closes a LINTED or DRAFTED
batch (its own drafts are archived; terminal).

## 2. Users + roles

- Operations, Finance, Admin: stage a book, load it as DRAFT, abandon.
- Finance, Admin: ACTIVATE (the act that changes what the engine prices
  from). Operations sees the Activate control ABSENT, with a note.
- Viewer: everything read-only; no controls; a role note.
The server sends per-batch action flags (`actions.draft / activate /
abandon`) and screen flags (`can_stage`, `can_activate`); the screen
mirrors them, never a client-side role list.

## 3. Placement

New route `/grid-loads`, rail label "Loads" (title "Grid Loads") under
the CONFIG group, directly after "Grids" (the read-only catalog). The
catalog's footer line "Loading and activating a month are audited acts
run outside this screen" becomes a link here.

## 4. Layout regions & hierarchy

1. Header: title "Grid Loads", subtitle "Lint, review, load as draft,
   activate - each step its own act, nothing prices until activation."
2. "Stage a book" panel (top; absent for Viewer): shape select (each
   option shows its label, slab and which blocks it parses vs merely
   lists), month picker (first-of-month), the app's file dropzone
   (.xlsx only), an optional note ("Why this load / sign-off ref"), a
   primary "Lint this book" button. Staging writes nothing to the grids
   - the panel says so.
3. Batches list (left, ~40%): one row per batch, newest first: filename,
   shape label, effective month, status chip, counts of BLOCKING / WARN
   findings, who and when.
4. Batch detail (right, ~60%): the review surface -
   - head: filename, md5 (mono, truncated with full value on title),
     size, shape, slab, month, note, status chip, the timeline of acts
     (staged by / drafted by / activated by / closed by, with times).
   - findings summary: three tiles BLOCKING / WARN / INFO counts (the
     hold treatment on BLOCKING when > 0).
   - book findings list (severity chip + code + where + message).
   - per-block cards: block id, sheet, product, PARSED or ENUMERATED (with
     the reason), stats (cells, absent, unparseable, text-rate, membership
     entries, rate span), an "already loaded" line when the key holds a
     version (id + status), the CARRY CHECK (prior table month, N of M
     entries not carried, up to 8 samples as chips with their attrs),
     the MONTH TABLES line (membership tables / band schemes this block
     creates or joins, each marked "new" or "exists"), and the block's
     findings grouped by severity.
   - versions (after DRAFT): id, product, slab, status chip, cell count;
     the version counts (draft / active / archived) next to the actions.
   - action bar (bottom, sticky): "Load as DRAFT" (LINTED only), "Activate"
     (DRAFTED, Finance/Admin), "Abandon" (LINTED or DRAFTED). Each opens a
     confirm dialog (section 8).
5. Footer note: "A book is loaded against a declared shape. A book that
   does not fit is refused, never guessed. Motor activation is a second
   key."

## 5. Element-by-element inventory

- [shape-select] select of shapes from the server (`shapes[]`): option
  text "{label} - slab {slab_code}"; helper line under it lists parsed
  vs enumerated block ids.
- [month-input] month picker; required; first of month by construction.
- [book-dropzone] the app's dropzone; accepts one .xlsx; shows name +
  size once chosen; a "Replace" affordance.
- [note-input] text, optional, max 500.
- [stage-btn] primary "Lint this book"; disabled until shape, month and
  file are present; busy state "Linting..." with the panel locked.
  Binding: POST multipart /api/grids/loads/ {file, shape,
  effective_month YYYY-MM, note} -> 201 batch (LINTED or REFUSED) or a
  400 {detail} rendered under the panel.
- [batch-row-{id}] selectable row; keyboard focusable; selected state.
- [detail-{id}] the review surface (section 4.4).
- [draft-btn] "Load as DRAFT" -> confirm dialog -> POST .../draft/.
- [activate-btn] "Activate" -> confirm dialog with [include-motor]
  checkbox (present only when the batch's versions include MOTOR) ->
  POST .../activate/ {include_motor}.
- [abandon-btn] "Abandon" -> dialog with [abandon-reason] (required) ->
  POST .../abandon/ {reason}.
- Role-locked: controls ABSENT (never disabled); one muted line:
  Viewer "Read-only for your role."; Operations under the action bar
  "Only Finance and Admin can activate."

## 6. Every screen state

1. LOADING - list + detail skeletons; the stage panel's fields present
   but shapes still loading.
2. EMPTY - no batch yet: "No month has been loaded from here yet. Stage
   a book to begin." (stage panel active).
3. POPULATED - the synthetic batches below; the LINTED one selected.
4. STAGING - upload in flight: panel locked, button busy.
5. STAGE REFUSED BY THE SERVER (400) - e.g. unknown shape or a 9 MB
   file: the message under the panel, inputs intact.
6. BATCH REFUSED (lint) - status REFUSED, BLOCKING tile in hold treatment,
   the book finding `sheet_inventory_changed` shown; no actions.
7. BATCH LINTED WITH WARNINGS - `key_already_loaded` on one block and
   `membership_not_carried` (carry check with samples) on another;
   actions: Load as DRAFT, Abandon.
8. CONFIRM DRAFT - dialog: "Load {file} as DRAFT versions for {month}?
   This writes DRAFT versions for {n} block(s); no rate prices until
   activation. It also creates this month's membership tables and band
   schemes ({names}), which policies dated in {month} read from now on.
   {skipped} block(s) already hold a version and will be skipped."
   Buttons Cancel / Load as DRAFT.
9. DRAFTED - versions listed with DRAFT chips; actions Activate (Finance)
   + Abandon; for Operations the Activate control is absent with the
   note.
10. CONFIRM ACTIVATE - the two-step money-adjacent dialog: what activates
    (product x slab list), the warning "From {month} the engine prices
    these products on this book", the MOTOR checkbox when motor is in
    the batch ("Include MOTOR - a second explicit key; nothing in this
    batch activates until it is ticked"), Cancel / Activate.
11. ACTIVATE REFUSED - 400 verbatim under the dialog, e.g. "this load
    includes MOTOR version(s) [41] - activating motor is a second
    explicit key; confirm include_motor to proceed".
12. ACTIVATED - terminal; status chip; versions ACTIVE; no actions; the
    timeline complete.
13. ABANDON - dialog with the required reason; ABANDONED batch shows the
    reason and the archived version ids.
14. ROLE-LOCKED VIEWER - no panel, no actions, the note.
15. LOAD ERROR - the list read failed: the app's error state with Retry.

## 7. Data shapes + realistic synthetic sample content

Shapes (from the server):
| code | label | slab | parses | enumerates |
|---|---|---|---|---|
| JULY_85 | 85% book, July 2026 layout (motor parsed) | TYPE_2 | health_main, travel_main, life_main, motor_main, sme_main | 11 secondary blocks |
| JULY_70 | 70% book, July 2026 layout (motor parsed) | TYPE_1 | same five | 8 |
| MAYJUN_85 | 85% book, May-June 2026 layout (motor enumerated) | TYPE_2 | health, travel, life, sme | 12 |

Batches (synthetic):
| id | file | shape | month | status | BLOCKING/WARN | by |
|---|---|---|---|---|---|---|
| 14 | Referral Grids Sep 2026 70%.xlsx | JULY_70 | Sep 2026 | LINTED | 0 / 2 | Arjun Mehta (Ops), 03 Sep 09:12 |
| 13 | Referral Grids Sep 2026 85%.xlsx | JULY_85 | Sep 2026 | DRAFTED | 0 / 1 | staged Arjun 03 Sep 09:05, drafted Arjun 09:20 |
| 12 | Referral Grids Aug 2026 85%.xlsx | JULY_85 | Aug 2026 | ACTIVATED | 0 / 0 | activated Priya Nair (Finance) 02 Aug 11:40 |
| 11 | payout sheet by mistake.xlsx | JULY_70 | Aug 2026 | REFUSED | 1 / 0 | Arjun, 01 Aug 16:02 |
| 10 | Referral Grids Aug 2026 70% v1.xlsx | JULY_70 | Aug 2026 | ABANDONED | 0 / 1 | closed Arjun 01 Aug: "wrong month picked" |

Batch 14 detail: md5 4c1f...e2a9, 55,812 bytes, note "September books
from Pooja, mail 2026-09-01". Blocks: health_main PARSED (90 cells, 0
absent, 0 unparseable, 2 text-rate, 39 membership entries, rate span
0.75% .. 27%), carry check: prior table Aug 2026, 41 entries, 7 not
carried, samples "Care Health Insurance Ltd -> ROW_CARE" (alias),
"HDFC ERGO -> ROW_HDFC_OPTIMA_SECURE {plan_family: OPTIMA}" (a
refinement) ...; travel_main PARSED (1 cell); life_main PARSED (216
cells); motor_main PARSED (28 cells) with WARN `key_already_loaded`
"version 88 is DRAFT for this product, slab and month - the DRAFT step
will SKIP this block"; sme_main PARSED (36 cells); 8 ENUMERATED blocks
each with its reason ("Large Partner block #1; in-force choice is
OQ-15 - never guessed here").

Batch 11: book finding BLOCKING `sheet_inventory_changed` "expected
sheets [...], found ['Master Final Sheet'] - re-verify every spec
anchor".

## 8. Interactions / behavior

- Stage: choose shape + month + file (+ note) -> Lint -> the new batch
  appears at the top and is selected; nothing is written to the grids.
- Load as DRAFT: confirm dialog -> POST -> detail re-renders DRAFTED
  with the versions; a 400 stays in the dialog, verbatim.
- Activate: Finance/Admin only; the dialog lists what activates; motor
  requires the checkbox; POST -> ACTIVATED; a 400 verbatim.
- Abandon: reason required; POST -> ABANDONED; archived versions listed.
- Selecting a row loads its detail (GET .../<id>/); the URL may carry
  the id.
- Escape closes any dialog; focus returns to the button that opened it.
- Nothing here sends anything externally; nothing recomputes a payout.

## 9. Validation & error rules

Client-side (instant), server re-enforces:
- Shape required ("Choose the book's shape."); month required ("Pick
  the month these rates take effect."); file required, .xlsx, under 8 MB
  ("Choose the .xlsx book (under 8 MB)."); note <= 500.
- Abandon reason required ("Say why - it is recorded.").
- Server 400/403 messages render verbatim where the action was taken
  (under the panel or inside the open dialog); a 403 also removes the
  control (the role changed under the session).

## 10. Accessibility notes

WCAG AA both themes; dialogs are real modals (focus trap, Escape, focus
return); status carried as text + chip shape, never colour alone; the
BLOCKING count uses the hold treatment (icon + word); findings lists
are keyboard navigable; the dropzone is operable by keyboard (a button
opens the file picker); reduced motion respected. Both themes as two
stacked galleries (light, then dark).

## 11. Explicit non-goals / do-NOTs

- Do NOT design a shape editor, a spec/anchor editor, or a way to load
  a book that does not fit a shape - refusal is the feature.
- Do NOT design a "re-upload to fix": a rejected batch is closed; a new
  file is a new batch.
- Do NOT show membership entries beyond the carry-check samples.
- Do NOT add name-map (alias) editing here; the carry check only names
  what the next act must redo.
- Do NOT invent extra statuses, roles or products.

## Build notes (not part of the mockup)

- Reads: GET /api/grids/loads/ -> {shapes:[{code,label,slab_code,
  expect_sheets,parsed_blocks,enumerated_blocks}], can_stage,
  can_activate, max_book_bytes, batches:[row]}; row = {id, shape_code,
  shape_label, slab_code, slab_label, effective_month, original_filename,
  book_md5, book_size, note, status, status_label, counts{BLOCKING,WARN,
  INFO}, blocking, parsed_blocks, loadable_blocks, version_ids,
  created_by/at, drafted_by/at, activated_by/at, closed_by/at,
  close_reason, actions{draft,activate,abandon}}. GET .../<id>/ -> row +
  lint_report{label, sheets, hidden_sheets, book_findings[], blocks[{
  block_id, sheet, product, product_label, parsed, skip_reason,
  title_found, stats, existing_version|null, carry_check[{table,
  prior_table_id, prior_month, prior_entries, new_entries, not_carried,
  samples[{source_key, member_value, alternatives, match_attrs}]}],
  findings[{severity,code,where,message}]}], counts, blocking,
  parsed_blocks, loadable_blocks, draft?{version_ids, skipped, at}} +
  versions[{id, product, product_label, slab_code, status, status_label,
  cell_count, source_ref}].
- Row also carries `shape_fingerprint` and `version_counts{draft,active,
  archived}`; `actions.activate` is true only while a DRAFT is left (or
  every version went ACTIVE outside the batch - the reconcile case). A
  REFUSED or ABANDONED batch keeps `book_md5` but not its bytes.
- Writes: POST multipart /api/grids/loads/ (file, shape, effective_month
  YYYY-MM, note) -> 201 detail; POST .../draft/ -> 200 detail; POST
  .../activate/ {include_motor: true|false} -> 200 detail; POST
  .../abandon/ {reason} -> 200 detail. 403 role (grid_month_load.
  GRID_LOAD_STAGE_ROLES / GRID_LOAD_ACTIVATE_ROLES), 400 {detail}
  verbatim, 404 unknown id.
- Status vocabulary = models.GridLoadStatus (LINTED / REFUSED / DRAFTED
  / ACTIVATED / ABANDONED) - registered on PROPAGATION_MAP; the screen's
  chip map must cover every member.
- The dropzone recipe exists (Business Closure / Reconcile); the confirm
  dialog recipe is the Calc Config money-rule dialog; the drawer is the
  app's DetailDrawer if the right column is built as a drawer instead.

## Output format requested

A SINGLE self-contained static HTML artifact; inline CSS only, no
external dependencies, no network calls, no real logic. The locked
Concord ("Meadow") design system applied - one icon set, one token
scheme, status-only color. ALL states from section 6 rendered as
stacked, clearly labeled sections; BOTH themes as two stacked galleries
(light, then dark). Synthetic data from section 7 only. Responsive. A
visual + structural reference for sign-off, not shippable code.
