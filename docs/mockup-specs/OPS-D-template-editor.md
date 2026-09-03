# OPS-D - Upload layouts: change what a column MEANS, as a reviewed act (propose -> diff -> apply)

> SPEC status: SIGNED OFF 2026-09-03 (Tanish dropped the Claude Design
> export `Upload Layouts (standalone).html`) and BUILT the same day (s107
> follow-on 25) - the received mockup is `OPS-D-template-editor.mockup.html`
> beside this file; the section is `frontend/src/screens/closure/
> UploadLayouts.tsx` (+ LayoutForm / ProposalReview / layoutsLogic); the
> divergences are conformance-tracked in `frontend/README.md`. Sprint:
> OPERABILITY-1 slice D (backend s107 follow-on 24, screen follow-on 25).
> The BACKEND IS BUILT: `GET/POST /api/ingestion/templates/proposals/`,
> `GET /api/ingestion/templates/proposals/<id>/`, `POST .../apply/`,
> `POST .../discard/` exist, tested (51 tests), role-gated. Nothing on
> screen is built before the mockup is signed off.

You are a design tool rendering a mockup. You cannot see the codebase;
everything you need is in this spec. Invent no domain data, controls or
behavior beyond what is described.

## 1. Context / Goal

Concord reads the client's monthly closure export - an Excel file - through
an UPLOAD LAYOUT: a stored map from each canonical policy field to the exact
column header that holds it. The client's file is not a stable format: the
same field has already moved column three times across four months, and one
of those moves is a wrong-payout fork (a 'Partner Name' column that holds
the raw spelling instead of the cleaned one resolves in-house business onto
a payable partner).

Today only a developer can change a layout, from a shell. The goal is a
screen where an operator changes it as a REVIEWED act: propose the new map,
see a DIFF of exactly what moves and WHAT THE FILE ACTUALLY HOLDS in each
column, then a second person applies it. Nothing is ever edited in place.

Vocabulary: a LAYOUT is the stored map (name, source, sheet, header row,
and canonical field -> header label). A PROPOSAL is a staged change to one
layout - or a brand-new layout - walking PROPOSED -> APPLIED (terminal) or
DISCARDED (terminal). A canonical FIELD is one of the platform's own field
names; a LABEL is the header string in the file. Matching is BYTE-EXACT: a
"tidied" label matches nothing and that field reads empty on every row.

## 2. Users + roles

- Operations, Finance, Admin: propose a change, discard a proposal.
- Finance, Admin only: APPLY (the act that changes what future uploads
  mean). Operations sees the Apply control ABSENT, with a note.
- Viewer: everything read-only; no controls; a role note.
The server sends `can_propose`, `can_apply` and per-proposal
`actions.apply / actions.discard`; the screen mirrors them, never a
client-side role list.

## 3. Placement

A section on the **Business Closure** screen (route `/closure`), directly
under the existing "Upload closure data" panel, titled **Upload layouts**.
It is used at the moment of upload, by the person uploading - the same
reason the master-onboarding modals sit beside the unresolved-names rollup.
It is NOT a new rail item. The existing template picker in the upload panel
gains a quiet link: "Layouts and their columns".

## 4. Layout regions & hierarchy

1. Section header: "Upload layouts", subtitle "What each column of the
   file means. A change is proposed, reviewed against a real file, then
   applied."
2. Layouts list (left, ~40%): one row per stored layout - name, source
   chip, sheet + header row in mono, the count of mapped fields, how many
   uploads used it (and how many were consolidated), a "tracked" marker
   when a layout of that name also exists in the platform's reviewed code.
   A row is selectable; the selected one drives the right pane.
3. Layout detail (right, ~60%), two tabs:
   - **Columns**: the map as a table - canonical field, the header label
     it reads, and a REQUIRED marker on the five fields a row cannot
     become a policy without (policy_no, product, insurer, partner,
     net_premium). Fields with no mapping are listed after, muted, under
     "not mapped".
   - **Proposals**: every proposal for this layout, newest first, with its
     status chip and change counts.
4. The propose form (opens over the detail, or as its own panel): described
   in section 5.
5. The review surface for one proposal: the head (which layout, who, when,
   the sample file + its md5), three finding tiles BLOCKING / WARN / INFO,
   the DIFF (four groups: repointed, added, unmapped, settings), the
   findings list, and the action bar.
6. Footer note: "A layout is matched byte-exactly against the file's own
   header. A label the file does not carry reads nothing on every row."

## 5. Element-by-element inventory

- [layout-row-{id}] selectable; keyboard focusable; selected state.
- [propose-btn] "Propose a change" (absent for Viewer).
- [new-layout-btn] "New layout" (absent for Viewer).
- The propose form:
  - [sample-dropzone] the app's dropzone, one .xlsx, optional but strongly
    encouraged; once a file is chosen the form shows the sheets it found
    and the header row it read.
  - [sheet-select] the sheet, chosen from the FILE's own sheet names when a
    sample is attached (free text otherwise); helper "pinned by name, never
    by order".
  - [header-row-input] the 1-based row holding the headers.
  - [source-select] Portal / Lead sheet / Bulk upload.
  - [name-input] only for a NEW layout (a proposal cannot rename an
    existing one - the helper says so).
  - [field-rows] one row per canonical field: the field name, a REQUIRED
    marker, and its label control. **The label control is a picker over the
    file's own header strings when a sample is attached** (that is the
    point: the operator chooses a real column, never types one), with a
    "clear" affordance to unmap. Without a sample it is a text input with
    the warning that nothing can be checked.
  - Each mapped row shows, when a sample is attached, up to three distinct
    values found in that column - this is how "Partner Name" vs "Partner
    Name raw" becomes visible.
  - [note-input] optional, max 500 ("why this change / sign-off ref").
  - [propose-submit] "Propose this change" -> POST; disabled until at least
    one change exists, and the disabled state says what is missing.
- The review surface:
  - [apply-btn] "Apply to the layout" (Finance/Admin, absent otherwise,
    and absent when the proposal has any BLOCKING finding).
  - [discard-btn] "Discard" -> dialog with a required reason.
  - Each opens a confirm dialog (section 8).

## 6. Every screen state

1. LOADING - list + detail skeletons.
2. EMPTY - no layout stored at all: "No upload layout is stored yet. A
   layout says which column of the file holds each field."
3. POPULATED - the three synthetic layouts below; the first selected,
   Columns tab.
4. PROPOSE FORM, NO SAMPLE YET - the dropzone empty, field rows as text
   inputs, the amber note "Attach the file and every column is checked
   against its own header row."
5. PROPOSE FORM, SAMPLE READ - the file's sheets listed, the header row
   shown as chips, each field row a picker over those headers, sample
   values under the two changed rows.
6. PROPOSE REFUSED BY THE SERVER (400) - e.g. an unknown field or a
   control character: the message verbatim under the form, inputs intact.
7. PROPOSAL - CLEAN - a proposal whose only change is one repointed field,
   0 BLOCKING; the diff showing before -> after and the sample values;
   actions Apply, Discard.
8. PROPOSAL - BLOCKING - the label is not in the file: the BLOCKING tile in
   the hold treatment, the finding "the sample's header row has no column
   'Insurer Name' - matching is byte-exact, so this field would read
   NOTHING on every row", the Apply control ABSENT with the reason.
9. PROPOSAL - UNMAPPING A REQUIRED FIELD - BLOCKING; the diff's "unmapped"
   group in the hold treatment.
10. CONFIRM APPLY - the dialog: what changes (the four diff groups as a
    list), the warning "From now on every upload of this layout reads
    these columns. Policies already loaded keep the values they were
    loaded with.", Cancel / Apply.
11. APPLY REFUSED (400) - the layout moved since the review: the message
    verbatim inside the dialog ("this template changed since the proposal
    was reviewed. Propose it again against the row as it stands now.").
12. APPLIED - terminal; status chip, the timeline complete, no actions, the
    layout's Columns tab now showing the new map.
13. DISCARD - dialog with the required reason; then the DISCARDED proposal
    showing the reason.
14. NEW LAYOUT - the same form with a name field and no diff (everything is
    "added"); the confirm says "creates a new layout - nothing reads it
    until someone picks it at upload".
15. ROLE-LOCKED - Operations on a proposal (Apply absent + note); Viewer
    (no propose, no actions, one note).
16. PROPOSAL - STALE - `stale: true`: the layout moved after this
    proposal was reviewed (another proposal applied, or a developer ran the
    command), so its diff no longer describes reality. The Apply control is
    ABSENT and one line says "the layout changed after this was reviewed -
    propose it again against the layout as it stands now"; Discard stays.
17. LOAD ERROR - the app's error state with Retry.

## 7. Data shapes + realistic synthetic sample content

Canonical fields - THIRTY-ONE of them, the platform's own vocabulary,
server-sent as `canonical_fields`. Use these exact names, and render enough
rows that the design survives all 31 (a real layout maps 29 of them):

  policy_no, product, segment, plan_type, insurer, partner, net_premium,
  sum_insured, issue_date, vehicle_type, ppt, od_amount, tp_amount,
  gst_amount, customer_name, login_date, ncb, pt, lead_status, remark,
  fuel_type, gvw, plan_name, plan_sub_type, total_passengers,
  type_of_policy, vehicle_age, vehicle_cc, vehicle_make_model, vehicle_no,
  vehicle_zone

The last eleven are the motor / plan ATTRIBUTE fields (captured when the
sheet carries them, never priced on), and they are ordinary rows exactly
like the rest - the design must not assume a short list. REQUIRED (a row
cannot become a policy without them): policy_no, product, insurer, partner,
net_premium.

Layouts:
| name | source | sheet | header row | fields | uploads | tracked |
|---|---|---|---|---|---|---|
| Client closure export (hybrid headers) | Bulk upload | Sheet | 1 | 29 | 2 (2 consolidated) | yes |
| Client closure export (July book) | Bulk upload | Master Final Sheet | 1 | 29 | 1 (1 consolidated) | yes |
| Client closure export (25-Aug 2026 July book) | Bulk upload | Sheet1 | 1 | 29 | 0 | yes |

A layout's columns (show ~10 rows, the rest scrolls - and include at least
one attribute field so its row shape is designed): policy_no ->
'policy_no'; product -> 'Product'; insurer -> 'Company Names'; partner ->
'Partner Name'; net_premium -> 'net_premium'; sum_insured -> 'Sum Assured';
issue_date -> 'Issue Date'; plan_type -> 'Plan Type'; vehicle_make_model ->
'Vehicle Make/Model'; gvw -> 'GVW'. Not mapped: customer_name, ncb, pt.

Proposals:
| id | layout | change | status | by |
|---|---|---|---|---|
| 31 | July book | partner repointed | PROPOSED, 0 BLOCKING / 2 WARN | Arjun Mehta (Ops), 03 Sep 14:20 |
| 30 | July book | insurer repointed | PROPOSED, 1 BLOCKING | Arjun Mehta, 03 Sep 12:05 |
| 29 | hybrid headers | 1 added | APPLIED by Priya Nair (Finance), 28 Aug 10:12 | staged Arjun 28 Aug 09:50 |
| 28 | July book | 3 changes | DISCARDED "wrong file - hers was v2" | Arjun, 27 Aug 16:40 |

Proposal 31 in full: sample 'Master payout July.xlsx', md5 912e...acfd,
57,344 bytes. Diff - repointed: partner 'Partner Name' -> 'Partner Name
Cleaned'. Findings: WARN `field_repointed` "reads 'Partner Name Cleaned'
instead of 'Partner Name' from now on - every FUTURE upload of this layout
takes this field from a different column. The sample's 'Partner Name
Cleaned' column holds: 'Tirupati', 'XLNC', 'LKP Securities'."; WARN
`repoints_a_loaded_template` "1 already-CONSOLIDATED batch was parsed with
this row. Their policies keep the values they were loaded with - this
changes what the NEXT upload means, not the past."; INFO
`unmapped_headers` "23 column(s) of the file no canonical field reads:
'Partner Type', 'GST Non GST Status', 'TDS %.' ...".

Proposal 30: BLOCKING `label_not_in_sample` on insurer, message as in
state 8.

## 8. Interactions / behavior

- Propose: pick the layout -> Propose a change -> (optionally) attach the
  file -> adjust the field rows -> Propose. The proposal appears in the
  Proposals tab and opens for review. NOTHING is written to the layout.
- Apply: Finance/Admin, confirm dialog, POST -> APPLIED; the Columns tab
  re-renders. A 400 stays in the dialog, verbatim.
- Discard: reason required; POST -> DISCARDED.
- Escape closes any dialog; focus returns to the button that opened it.
- Nothing here sends anything externally, recomputes a payout, or touches
  a policy already loaded.

## 9. Validation & error rules

Client-side (instant), server re-enforces:
- A label may not be empty for a mapped field ("Pick the column this field
  reads."); at most 200 characters; no tab/newline.
- A new layout needs a name ("Name this layout."); max 200.
- Header row is a whole number 0-1000 ("Which row holds the headers?").
- Discard reason required ("Say why - it is recorded.").
- Server 400/403 render VERBATIM where the act was taken; a 403 also
  removes the control (the role changed under the session).

## 10. Accessibility notes

WCAG AA both themes; dialogs are real modals (focus trap, Escape, focus
return); severity carried as text + shape, never colour alone; BLOCKING
uses the hold treatment (icon + word); the diff's before -> after is
readable without colour (the words "was" / "becomes"); every field row's
label control has an accessible name naming its field; reduced motion
respected. Both themes as two stacked galleries (light, then dark).

## 11. Explicit non-goals / do-NOTs

- Do NOT design an inline edit of a live layout. Propose -> review -> apply
  is the feature; an edit that takes effect as you type is the bug.
- Do NOT design a way to rename an existing layout, or to delete one.
- Do NOT show policy rows from the sample: only its header strings and up
  to three values of the columns being changed.
- Do NOT invent canonical fields, and do NOT design for a short list: the
  31 names in section 7 are the whole vocabulary, they are server-sent, and
  the list grows when the platform gains a field.
- Do NOT design an "apply anyway" for a BLOCKING proposal.
- Do NOT show a rate, a payout figure or anything from the money path.

## Build notes (not part of the mockup)

- Reads: GET /api/ingestion/templates/proposals/ -> {canonical_fields[],
  required_fields[], sources[{code,label}], tracked_names[],
  max_sample_bytes, can_propose, can_apply, templates[{id,name,source,
  source_label,sheet_name,header_row_index,column_map,is_active,batches,
  consolidated_batches,tracked}], proposals[row]}; row = {id, template_id,
  name, source, sheet_name, header_row_index, creates_template, status,
  status_label, counts{BLOCKING,WARN,INFO}, blocking, stale,
  change_counts{added,repointed,unmapped,settings}, sample_filename,
  sample_md5, sample_size,
  note, created_by/at, closed_by/at, close_reason, actions{apply,discard}}.
  GET .../<id>/ -> row + column_map + report{diff{added,repointed,unmapped,
  settings_changed}, findings[{severity,code,where,message}], counts,
  blocking, live{...}, sample{sheets[],header[],header_found},
  consolidated_batches}.
- Writes: POST .../proposals/ (multipart or JSON: template_id?, name,
  source, sheet_name, header_row_index, column_map JSON, note, file?) ->
  201 detail; POST .../<id>/apply/ -> 200 detail; POST .../<id>/discard/
  {reason} -> 200 detail. 403 role, 400 {detail} verbatim, 404 unknown id.
- Status vocabulary = models.TemplateProposalStatus (PROPOSED / APPLIED /
  DISCARDED); severities = BLOCKING / WARN / INFO. Both on PROPAGATION_MAP;
  the screen's chip maps must cover every member.
- The dropzone, the field recipe, the modal shell and the finding rows all
  exist already (Business Closure, Calculation Config, Grid Loads) - this
  screen is assembled from them, not designed from scratch.
