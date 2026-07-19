# Mockup request: MIS Mapping Editor (Concord / DR-1b)

> STATUS: BUILT session 36 (2026-07-19) - the screen is live at /mis-mappings,
> wired to the real endpoints (+ the new GET /api/insurers/ from Build note 1).
> This spec + the received mockup (.mockup.html) are now records; divergence
> notes live in frontend/README.md (conformance tracker) + WORKLOG s36.

> Paste everything from the horizontal rule below into Claude Design. The part
> ABOVE the rule (this note + the Build notes at the very end) is for the
> Concord builder, not the design tool.
>
> Authored per `docs/MOCKUP_SPEC_PROTOCOL.md`. Grounded in the verified DR-1a
> backend contract (MisColumnMapping + recon.save_mapping + the mapping
> endpoints + MAPPING_EDIT_ROLES). Every field/endpoint/role below exists
> today; anything that would need new backend is called out under
> "Build notes" and kept out of the mockup as a working feature.

---

## Mockup request: MIS Mapping Editor (Concord)

You are Claude Design. Produce a single self-contained static HTML mockup for a
new screen in Concord, an internal commission-automation platform for a
finance/operations team. You cannot see the codebase, so everything you need is
below. Apply Concord's locked design system (the "Meadow" skin: solid flat
surfaces, editorial serif headings + clean UI sans + monospace numerics, one
inverting accent, status-only color, one inline stroked-SVG icon set, WCAG AA,
light and dark, reduced-motion respected). Render EVERY state named in this spec
as stacked, clearly labeled sections. Use only the synthetic data given. ASCII
only.

### 1. Context / Goal

Insurer MIS files (the commission statements insurers send each cycle) do NOT
share a column layout: one insurer calls the policy-number column "Policy No",
another "POLICY_NUMBER", another "Cert No". So the platform stores, per insurer,
a small reusable rule that says which incoming header feeds each of our four
canonical columns. This screen lets an operator create, edit, archive, and
un-archive those mapping rules. It is CONFIGURATION (how to READ a file format) -
it moves no money, sends nothing, and uses only synthetic data. The goal: a
calm, trustworthy editor where an operator defines a mapping once and reuses it
every cycle, and where an unmapped REQUIRED column is LOUD, never silently
benign.

### 2. Users + roles

- **Editors** - roles Operations, Finance, Admin - can create, edit, archive,
  and un-archive mappings.
- **Viewers** (any other role) - can see the list and open a mapping read-only,
  but every write control is absent or disabled with a short "Read-only - your
  role cannot edit mappings" note. Render this role-locked state explicitly.

The UI mirrors the server gate; the server is the real enforcement point.

### 3. Placement

A screen in the "Configure" area of the left nav rail, rail label "MIS
Mappings", route `/mis-mappings`. A standalone destination (a sibling of the
other config screens), not a modal buried inside another screen.

### 4. Layout regions & hierarchy

Top to bottom:

1. **Header** - screen title "MIS Mappings" + a one-line editorial subtitle
   ("Per-insurer rules for reading incoming MIS statements"). A primary "New
   mapping" button sits at the right of the header (editors only).
2. **Filter bar** - a segmented filter (like the app's animated segmented
   control) with three segments **All / Active / Archived**, each showing a
   count. A success/failure flash slot (inline, persistent, `role="status"`)
   sits beside/below it, appearing after a save or archive.
3. **Mappings table** - the primary region: a dense, scannable table with a
   sticky header. Columns:
   - **Name** (the mapping's unique name)
   - **Insurer** (the pinned insurer, or "Generic (shared)" when none is
     pinned)
   - **Sheet** (the worksheet name, or "First sheet" when blank)
   - **Header row** (1-based, for display)
   - **Mapped columns** (four tiny status chips, one per canonical target - see
     the chip rule in section 6.7)
   - **Status** (an Active or Archived chip, in the app's status-chip
     vocabulary)
   - **Updated** (a "Last updated <date>" cell)
   Each row opens the editor drawer (see accessibility for the row-open
   pattern).
4. **Editor drawer** - a right-side sliding detail pane (like the app's record
   drawer: scrim + panel, closes on Escape when there is nothing to lose, but
   REFUSES to close mid-save). It hosts both the Create form and the Edit form
   (the same form, pre-filled when editing).

Reference these in-app components BY ROLE so you render equivalents: a segmented
filter like the app's segmented control; a right-side detail drawer like the
app's record drawer; a confirm modal like the app's role-gated action modal
(with a from -> to change summary and an inline error slot); the app's
status-chip vocabulary; the app's inline flash banner; the app's standard
field/select/button styles.

### 5. Element-by-element inventory

**Header**
- `MIS-NEW` "New mapping" button - primary; editors only; opens the drawer in
  Create mode with an empty form. Absent for viewers.

**Filter bar**
- `MIS-FILTER` segmented control All / Active / Archived (with counts);
  single-select; filters the table; arrow-key navigable (ARIA radiogroup, see
  section 10).

**Table row** (`MIS-ROW-*`)
- Opens the drawer in Edit mode for that mapping (see section 10 for the
  accessible open control). Focus-visible ring.
- The "Mapped columns" cell shows four tiny chips (policy / insurer / premium /
  commission); each chip's variant follows the rule in section 6.7.

**Editor drawer** (Create or Edit) - bind each input to the named canonical key
so the saved `column_map` uses EXACTLY these keys:
- `MIS-NAME` **Name** - text input; REQUIRED; must be unique. On a duplicate the
  save fails and this field shows the conflict error inline. Hint: "A short,
  unique label, e.g. 'HDFC Health MIS'."
- `MIS-INSURER` **Insurer** - select; OPTIONAL. Options: "Generic (no insurer /
  shared layout)" as the default, plus one option per insurer in the insurer
  master. Hint: "Pin the insurer whose layout this maps. If the file has no
  insurer column, this pinned insurer is used as the row default. Leave as
  Generic for a shared layout." When the insurer master is empty, the select
  shows only "Generic" plus a note (see 6.14).
- `MIS-SHEET` **Sheet name** - text input; optional; blank = the first sheet.
  Hint: "Worksheet to read; leave blank for the first sheet."
- `MIS-HEADERROW` **Header row** - number input; 1-based in the UI (stored
  0-based); default 1; must be >= 1. Hint: "The row number that holds the column
  headers."
- **Canonical column mapping** - the core of the form: exactly FOUR fixed rows,
  one per canonical target. Each row is a "target -> source header" pair: a
  fixed left target label, an arrow, and a right text input where the operator
  types the exact source header label as it appears in the insurer's file. Each
  row shows a per-row status chip (section 6.7). The rows, in order:
  - `MIS-MAP-POLICY` **Policy number** (key `policy_no`) - REQUIRED. Hint: "The
    header that holds the policy number."
  - `MIS-MAP-INSURER` **Insurer** (key `insurer`) - CONDITIONAL. Hint: "The
    header that holds the insurer name. Not needed IF you pinned an insurer
    above - then that pinned insurer is used for every row."
  - `MIS-MAP-PREMIUM` **Premium** (key `premium`) - OPTIONAL. Hint: "The header
    that holds the premium amount. If unmapped, there is no premium value to
    match at reconcile."
  - `MIS-MAP-COMMISSION` **Incoming commission** (key `incoming_commission`) -
    OPTIONAL. Hint: "The header that holds the commission the insurer paid us.
    If unmapped, there is no commission value to match at reconcile."
  A blank right input means that canonical column is unmapped.
- `MIS-META` **Last updated** - a static meta line at the drawer foot in Edit
  mode: "Last updated <date>." (Actor + full change history are audit-fed - see
  Build notes; show only the date here.) Absent in Create mode.
- `MIS-SAVE` **Save** - primary button; runs client validation, then commits the
  create/update. Disabled while a required field is invalid; enters a busy state
  while saving (section 6.12).
- `MIS-CANCEL` **Cancel / Close** - secondary; closes the drawer; disabled
  mid-save; on a DIRTY form it asks to discard (section 6.15).
- `MIS-ARCHIVE` / `MIS-UNARCHIVE` - in Edit mode only, a secondary action in the
  drawer footer (and as a row quick-action) that archives an Active mapping or
  restores an Archived one. It is the ONLY control for the active/archived flag
  (there is no separate "Active" toggle in the form). It opens the confirm
  modal and performs a standalone active-flag write. It is disabled while the
  form has other unsaved edits (Save those first).

**Confirm modal** (`MIS-CONFIRM`) - like the app's role-gated action modal:
title, a short from -> to summary ("Active -> Archived"), a warning line that
reads louder for archiving ("Archived mappings are hidden from the import picker
and cannot be selected for a new reconciliation until restored."), a Cancel
(secondary) and a Confirm (primary) button, and an inline error slot (section
6.13b). It traps focus and restores focus to the trigger on close.

### 6. Every screen state (render each as a labeled section)

1. **Empty list (global)** - no mappings at all: the app's neutral empty-state
   block - a short title ("No MIS mappings yet"), one line of guidance, and the
   "New mapping" button (editors).
2. **Loading** - the table area as skeleton rows (pulse), the filter bar
   present.
3. **Error (load)** - a `role="alert"` block in place of the table ("Could not
   load mappings" + a plain "what to do" line + a Retry affordance).
4. **Populated list** - the table with the synthetic rows from section 7, under
   All, including at least one Archived row visibly muted with an "Archived"
   chip, and the "Mapped columns" chips rendered per 6.7.
5. **Filtered-empty** - a segment with zero rows (e.g. Archived when nothing is
   archived): a distinct block "No archived mappings" + a one-line hint + a link
   back to All. Do NOT show the "New mapping" CTA here (creating won't populate
   Archived).
6. **Create form** - the drawer in Create mode: empty Name, Insurer = "Generic",
   blank Sheet, Header row = 1, all four mapping inputs blank, no Archive action
   (new mappings are Active on save), Save disabled (Name + policy mapping still
   required), no "Last updated" line.
7. **Edit form (pre-filled) + the per-row chip rule** - the drawer on an existing
   mapping (e.g. Care Health), every field populated from section 7, the "Last
   updated" line shown, the Archive action present. Render the per-row mapping
   chips in ALL variants, and use the SAME rule at row level in the table:
   - **Mapped** (calm/positive, carries the mapped header text) - a target with a
     source header, e.g. policy -> "Policy No".
   - **Optional, pinned** (calm) - the INSURER target, unmapped, WHEN an insurer
     is pinned: "Not needed - pinned insurer used for every row."
   - **Optional, no value** (amber) - an unmapped PREMIUM or COMMISSION: "Unmapped
     - no value to match at reconcile." (Loud enough to never read benign; it
     does NOT block saving and does NOT promise a specific reconcile verdict.)
   - **Blocking** (red) - an unmapped POLICY NUMBER, OR an unmapped INSURER when
     NO insurer is pinned. Wording: policy -> "Required - map this or nothing
     stages at import."; insurer-no-pin -> "Required - map the insurer column OR
     pin an insurer above, or every row errors at import." Both block Save.
8. **Per-field validation** - Name empty -> inline "Name is required."; Header
   row < 1 -> inline "Header row must be 1 or greater."; the two blocking
   mapping chips (6.7) with their field-level reasons; Save disabled while any
   blocking condition holds.
9. **Unique-name conflict** - Save attempted with an existing name: the Name
   field shows an inline `role="alert"` "A mapping with that name already
   exists." The drawer stays open, input intact, Save re-enabled.
10. **Archive confirm** - the confirm modal for archiving an Active mapping
    (louder warning variant).
11. **Unarchive confirm** - the confirm modal for restoring an Archived mapping
    (calmer variant: "This mapping becomes selectable in the import picker
    again.").
12. **Saving (busy)** - a save or archive in flight: Save (or the modal's
    Confirm) in a busy/spinner variant with an accessible busy announcement
    (`aria-busy` + a polite live region); Cancel and Close disabled; the scrim
    non-dismissable; the confirm modal not dismissable mid-write. Spinner is
    reduced-motion-safe.
13. **Write failure (server)** - a non-conflict failure (a 403 from a
    lost/expired editor session, a 500, or a dropped connection):
    - (a) in the DRAWER: an inline `role="alert"` near Save - "Could not save
      this mapping. <plain next step>. Your changes are kept - try again." The
      form stays open, input intact, Save re-enabled.
    - (b) in the CONFIRM MODAL: its inline error slot filled - "Could not archive
      this mapping. Try again." The modal stays open, Confirm re-enabled.
14. **Role-locked read-only** - the whole screen as a Viewer sees it: "New
    mapping" absent, rows open a read-only drawer (fields as static values, no
    Save/Archive), a small line "Read-only - your role cannot edit mappings."
15. **Loading (drawer)** - the drawer open with its body as skeleton while a
    single mapping loads.
16. **Save-success** - after a successful create/edit/archive: the drawer
    closed, and the inline flash banner (`role="status"`, check glyph, focus
    moved to it so it is announced) reading e.g. "Mapping 'HDFC Health MIS'
    saved." Persistent inline, not a transient toast.
17. **Empty insurer master (edge)** - the Insurer select shows only "Generic (no
    insurer / shared layout)" plus a muted note: "No insurers configured yet -
    this mapping will be a generic/shared layout." The form stays fully usable.

### 7. Data shapes + realistic synthetic sample content

Each mapping has: a unique `name`; an optional pinned insurer (name shown, or
"Generic (shared)"); a `column_map` of {canonical key -> source header label}
over the four keys `policy_no`, `insurer`, `premium`, `incoming_commission` (an
absent key = unmapped); a `sheet_name` (blank = first sheet); a 1-based header
row (stored 0-based, shown 1-based); an active/archived flag; and a last-updated
date.

Synthetic list to render (these mirror how four real insurers name columns
differently - exactly why per-insurer mapping exists):

| Name | Insurer | policy_no | insurer | premium | incoming_commission | Sheet | Header row | Status | Last updated |
|---|---|---|---|---|---|---|---|---|---|
| Care Health MIS | Care Health | Policy No | (unmapped) | Net Premium | Commission Amount | PolicyWise | 1 | Active | 2026-07-15 |
| HDFC Health MIS | HDFC Ergo | POLICY_NUMBER | (unmapped) | PREMIUM | COMM_PAYABLE | (first sheet) | 1 | Active | 2026-07-15 |
| ICICI Lombard Motor | ICICI Lombard | Policy Number | Insurer | Gross Premium | Brokerage | (first sheet) | 2 | Active | 2026-07-12 |
| Go Digit Combined | (Generic / shared) | Certificate No | Company | Premium | Payout | Statement | 1 | Active | 2026-07-10 |
| Old Care layout (v1) | Care Health | Policy | (unmapped) | Premium | Commission | PolicyWise | 1 | Archived | 2026-06-30 |

Row-level chip outcomes for the table (apply the 6.7 rule):
- Care Health + HDFC Health: policy/premium/commission chips = calm "mapped";
  insurer chip = calm "Optional, pinned" (an insurer is pinned, insurer column
  unmapped).
- ICICI Lombard Motor: all four chips = calm "mapped".
- Go Digit Combined: all four chips = calm "mapped" (it IS Generic but it maps
  an insurer column, so it is fine). Note in the drawer copy that if a Generic
  mapping LEFT the insurer column unmapped it would show the RED blocking chip.
- Old Care layout (v1): archived row, muted; chips as mapped where present.

For any held/absent value anywhere, render a dash + a short reason, never a zero
or a guess.

### 8. Interactions / behavior

- New mapping -> drawer opens in Create mode.
- Open a row -> drawer opens in Edit mode, pre-filled.
- Editing fields updates the FORM only; nothing persists until Save. There is no
  separate Active toggle - active/archived changes ONLY via the confirmed
  Archive/Unarchive action, which is a standalone flag write (disabled while the
  form has other unsaved edits).
- Save -> client validation; if it passes, the create/update commits, the drawer
  closes, the success flash appears (focus moved to it), the list refreshes.
- Archive / Unarchive -> the confirm modal; on Confirm the flag flips, the
  success flash appears. Not dismissable mid-write.
- The filter segments re-scope visible rows instantly.
- No irreversible or external action exists (config only) - but archive/unarchive
  still routes through an explicit confirm, never a silent one-click flip.

### 9. Validation & error rules

- **Name** - required on create; unique. Empty -> "Name is required." Duplicate
  (on save) -> "A mapping with that name already exists." (form stays open,
  input intact).
- **Header row** - whole number >= 1; else "Header row must be 1 or greater."
- **policy_no mapping** - REQUIRED (UI-enforced save guard). Blank -> red
  blocking chip + block Save ("Map the policy number column before saving -
  without it nothing stages at import.").
- **insurer mapping** - CONDITIONAL: if an insurer is pinned, an unmapped
  insurer column is fine (calm chip). If NO insurer is pinned AND the insurer
  column is unmapped -> RED blocking chip + block Save ("Map the insurer column
  OR pin an insurer - otherwise every row errors at import and nothing stages.").
- **premium / incoming_commission mappings** - optional for saving; if unmapped
  show the amber "no value to match at reconcile" chip so it never reads benign
  (it does not block Save and promises no specific reconcile verdict).
- Only the four canonical targets exist; no free-form "add another target".
- Every error surfaces AT its field or row, never as a lone generic banner.
  Client-side validation is for instant feedback; the server re-enforces (an
  editor role is required to write; other roles are refused; a duplicate name is
  rejected server-side too).

### 10. Accessibility notes

- WCAG AA contrast in light and dark; no faint tokens for small captions.
- Every status is icon + word + shape/position, never color alone. Each tiny
  "Mapped columns" chip carries visually-hidden text naming the target + its
  state + the header, e.g. "policy number: mapped to Policy No" / "insurer:
  required, not mapped and no insurer pinned" - so a screen reader hears the
  same three-variant meaning the glyph shows.
- Row open control: give each row ONE explicit accessible name and a real
  focusable open control (a button/link as the row's primary action), keeping
  valid table semantics - do not make a bare `<tr>` a button. Enter/Space opens
  the drawer; visible focus ring.
- The segmented filter is a `radiogroup` with roving tabindex + `aria-checked`
  (arrow keys move selection) - so "icon + word + shape, never color alone"
  holds for assistive tech.
- The drawer and confirm modal trap focus, close on Escape (when safe), and
  restore focus to their trigger; the busy state sets `aria-busy` and announces
  via a polite live region; on save-success focus moves to the `role="status"`
  flash.
- Number/amount fields are right-aligned tabular numerics. All motion is gated
  behind reduced-motion.

### 11. Explicit non-goals / do-NOTs

- Do NOT invent extra canonical targets - there are exactly four (`policy_no`,
  `insurer`, `premium`, `incoming_commission`).
- Do NOT invent editable fields beyond: name, insurer, the four-target column
  map, sheet name, header row, and the archived flag (via Archive/Unarchive).
- Do NOT add an "Active" toggle in the form - active/archived is managed only by
  the confirmed Archive/Unarchive action.
- Do NOT render a hard DELETE - removal is archive-only (soft, restorable).
- Do NOT fabricate money, counts, or a "reconcile result" - this screen
  configures how to READ a format; it runs no reconciliation. Distinguish
  staging-time problems (a missing/unresolved required column ERRORS at import)
  from downstream reconcile matching - do not label a config-time gap as a
  "HOLD".
- **OPTIONAL / FUTURE (render only as a clearly secondary, greyed "coming later"
  affordance with a "future" tag, NOT as if it works today):** a "Test against a
  sample file" action that would upload a synthetic file and preview detected
  headers + a "reads-as" table, turning the free-text mapping inputs into
  pick-from-list dropdowns with auto-suggested matches. The four mapping inputs
  must work as plain text inputs without it.

### Required OUTPUT FORMAT (restate)

Return a SINGLE self-contained static HTML file: inline CSS only, no external
dependencies (no CDN, remote fonts, scripts, or images), no real logic or
network calls. Apply Concord's locked design system. Render ALL states from
section 6 as stacked, clearly labeled sections (a states gallery), using the
synthetic data from section 7. Present BOTH themes as two stacked galleries (a
light section and a dark section) rather than a JS toggle. Interactive behaviors
(Escape-to-close, focus-trap, arrow-key segmented nav, the busy/spinner) are
requirements for the BUILT screen - depict them statically as annotated notes +
the relevant focus/selected/busy snapshots, not as working interactions. Make it
responsive. ASCII only.

---

## Build notes (for the Concord builder - NOT part of the mockup)

These are the only places the wired screen needs more than what exists today:

1. **Insurer list endpoint (prerequisite).** The `MIS-INSURER` select and the
   "empty insurer master" state need a read-only list of insurers. No
   `/api/insurers/` route exists yet (verified: no insurer route in
   `backend/core/urls.py`). Add a small read-only insurers endpoint before
   wiring the select; the mockup itself stays synthetic.
2. **Canonical keys are hardcoded.** `recon.MIS_COLUMNS`
   (`policy_no`/`insurer`/`premium`/`incoming_commission`) is not exposed by any
   endpoint, so the four target rows hardcode those exact keys; bind each input
   to its key so the saved `column_map` matches `recon.MIS_COLUMNS` exactly
   (guard against label/key drift).
3. **policy_no-required is a UI guard.** `recon.save_mapping` does NOT require
   `policy_no`; the "block Save without a policy mapping" rule is client-side
   only (a usable-mapping guard). The server enforces: unique name, canonical-key
   validation, and the editor role gate.
4. **Active flag write.** `is_active` is a plain field on `recon.save_mapping`
   (one write path); the Archive/Unarchive action is an `is_active`-only update
   via the existing mapping update endpoint - not a separate archive route.
5. **Last-updated / history.** The mapping serializer exposes `updated_at` (the
   "Last updated <date>" line). Actor + before/after change history come from
   the AuditLog (`mis_mapping_created` / `mis_mapping_changed`) via an audit
   read, not a new mapping endpoint - scope a "who/what changed" panel as a
   follow-up if wanted.
6. **Edit gate = MAPPING_EDIT_ROLES** (Operations / Finance / Admin); the list +
   read stay open to any authenticated role. Mirror in the nav/route guard;
   server is the enforcement point.
