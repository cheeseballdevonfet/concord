# OPS-A - Calculation Config: two new sections (reconciliation thresholds, document details)

> SPEC status: SIGNED OFF 2026-09-03 (Tanish: "designs are in.. do your
> thing") and BUILT the same day (s107 follow-on 21) - the received mockup is
> `OPS-A-config-thresholds-and-documents.mockup.html` beside this file; the
> screen is `frontend/src/screens/calc-config/ConfigSections.tsx`; the
> divergences from the mockup are conformance-tracked in
> `frontend/README.md`. Sprint: OPERABILITY-1 slice A. Backend:
> `GET/POST /api/recon/config/[append/]` and
> `GET/POST /api/documents/config/[append/]` (s107 follow-on 20).

You are a design tool rendering a mockup. You cannot see the codebase;
everything you need is in this spec. Invent no domain data, controls or
behavior beyond what is described.

## 1. Context / Goal

Concord is an insurance-commission platform. Its "Calculation Config"
screen already lets Finance append versioned percentages (GST, TDS) the
engine reads. Two more config stores exist in the system but have NO
screen, so today a developer sets them from a terminal:

- Reconciliation thresholds: the premium-match tolerance (rupees) and
  the hold-aging SLA (days). Until set, code defaults apply (0 rupees =
  exact match; 7 days).
- Document details: what outbound partner documents PRINT - the legal
  entity raising the payout, its GST state, the SAC code, the payment
  terms. Until set, the documents print a loud "NOT ON RECORD" marker.

Goal: two new sections on the existing Calculation Config screen, using
the SAME append-only version-editor pattern the screen already has, so
Finance sets these without a developer. This is a mockup request for a
material change to an existing screen.

## 2. Users + roles

- Finance and Admin: can append a new version in both sections.
- Operations and Viewer: see everything read-only; the "Add version"
  controls are absent (not disabled) and a role note explains why.
The server enforces the gate; the screen mirrors a `can_edit` flag it
receives, never a client-side role list.

## 3. Placement

Existing route `/calc-config`, rail label "Config" (title "Calculation
Config") under the CONFIG group. The two new sections sit BELOW the existing "Money rules -
versioned" section and ABOVE "Retained - not editable this sprint".
Order: (1) What the engine resolves this cycle [existing], (2) Money
rules - versioned [existing], (3) NEW Reconciliation thresholds, (4) NEW
Document details, (5) Retained [existing].

## 4. Layout regions & hierarchy

Each new section mirrors the existing section anatomy: a section head
(title + one-line note on the right), then a row of cards, one card per
key. A card shows: the key label, the value IN FORCE for the selected
cycle with a small provenance line under it, and the version timeline
(newest first). Finance/Admin cards carry a "+ Add a new version" affordance (the
same wording as the existing money-rule cards) that opens an inline
append form (fields: value, effective month, note; Save / Cancel).
DELIBERATE DIFFERENCE from the money-rule cards: NO confirm dialog -
these values do not move money, so the two-step "Review change ->
Apply to the engine" flow is not used here; say so in the form footer.

### Section 3 - Reconciliation thresholds (2 cards)
- "Premium-match tolerance" - value in rupees, e.g. "Rs 0" with the
  provenance line "Default - not configured" OR "Rs 1 - configured
  from Jul 2026". Unit hint on the card: "rupees, absolute difference".
- "Hold-aging SLA" - value in days, e.g. "7 days" with "Default - not
  configured". Unit hint: "days before a payout hold is escalated".
Section note (right of title): "Reconciliation applies these. A default
is shown as a default, never as a configured value."

### Section 4 - Document details (4 cards)
- "Raising entity" - the legal name printed on every document; when
  unset the card shows the exact marker "ENTITY NAME NOT ON RECORD" in
  the app's hold treatment (never blank).
- "Home GST state" - a state name + code (e.g. "Maharashtra (27)"); the
  append form's value control is a SELECT of statutory states, not free
  text.
- "SAC code" - e.g. "9983".
- "Payment terms" - free text, e.g. "Payable within 30 days".
Each unset card shows "Not on record" as its in-force value in the hold
treatment. Section note: "What partner documents print. An unset value
prints as not on record - it is never guessed."

## 5. Element-by-element inventory

Per card (both sections), stable IDs in brackets:
- [card-{key}] the card; header = key label; sub = unit hint.
- [current-{key}] the in-force value; below it [prov-{key}] the
  provenance line: "Default - not configured" | "Not on record" |
  "Configured from {Mon YYYY}{, note}".
- [timeline-{key}] version rows, newest first: effective month, value,
  note, a "current" chip on the one in force; archived rows muted.
  Empty timeline text: "No versions yet."
- [add-{key}] "+ Add a new version" button (Finance/Admin only). Opens
  [form-{key}] inline: [value-{key}] (number input for thresholds; text
  for entity/SAC/terms; a state select for home state), [month-{key}]
  (month picker, first-of-month), [note-{key}] (text), [save-{key}],
  [cancel-{key}]. Binding: POST /api/recon/config/append/ or
  /api/documents/config/append/ with {key, value, effective_month,
  note}; on success the whole section re-renders from the response.
- Role-locked users: no [add-*] buttons; a single muted line under each
  section head: "Only Finance and Admin can add a version."

## 6. Every screen state

Render the two new sections in these states (the existing sections may
be shown collapsed/abbreviated for context):
1. LOADING - skeleton cards (existing skeleton style).
2. DEFAULTS / NOTHING ON RECORD (a legitimate state, not necessarily
   the live one - the thresholds are at default today; the document
   details are largely on record):
   thresholds show defaults with "Default - not configured"; document
   cards show "Not on record" in hold treatment; entity card shows the
   literal marker.
3. POPULATED - each card has a configured value and a 2-3 row timeline
   (one current, one older, one archived).
4. ADD FORM OPEN - one card's inline form open, valid input, Save
   enabled.
5. VALIDATION ERROR - the form with a field-level error message under
   the offending field (see section 9); nothing saved.
6. SAVING - Save disabled with a busy indicator; form fields locked.
7. WRITE FAILURE - the server refused (e.g. 403 or 400): an inline
   error line under the form with the server's message; the form stays
   open with the user's input intact.
8. ROLE-LOCKED (Operations/Viewer) - no add buttons, the role note.
9. CYCLE SWITCHED - the header's cycle picker changed to a month where
   a different version is current: the current chip moves.
10. LOAD ERROR - one section's read failed while the rest of the screen
   loaded: that section shows the app's error state with a retry; the
   other sections stay usable (the screen issues three independent
   reads).

## 7. Data shapes + realistic synthetic sample content

Thresholds (synthetic):
| key | unit | in force (Jul 2026) | provenance | versions |
|---|---|---|---|---|
| Premium-match tolerance | rupees | Rs 1 | Configured from Jul 2026, "RECON-1 measure" | Jul 2026 = 1 (current); Sep 2026 = 2 (scheduled) |
| Hold-aging SLA | days | 7 days | Default - not configured | none |

Document details (synthetic):
| key | in force | provenance |
|---|---|---|
| Raising entity | Meadowline Insurance Brokers Limited | Configured from Jul 2026 |
| Home GST state | Maharashtra (27) | Configured from Jul 2026 |
| SAC code | Not on record | - |
| Payment terms | Payable within 30 days | Configured from Aug 2026 |

State 2 uses: tolerance Rs 0 / SLA 7 days (both default), all four
document cards unset, entity card showing "ENTITY NAME NOT ON RECORD".

## 8. Interactions / behavior

- Add a new version -> inline form -> Save posts; success re-renders
  the section with the new version current (if its month is on-or-before
  the selected cycle) or scheduled (if later), and a short inline
  success line "Version added" on the card (the app has no toast
  primitive - do not invent one).
- Cancel discards input. Escape closes the form. No deletes, no edits
  in place - the model is append-only by design; say so in the form
  footer: "Versions are never edited or deleted; a new version
  supersedes from its month."
- Nothing here sends anything externally.

## 9. Validation & error rules

Client-side (instant), server re-enforces:
- Value required. Thresholds: a number >= 0 (message: "Enter a number
  of 0 or more."). Entity / SAC / terms: non-blank text ("Enter a
  value - leave unset to print 'not on record'."). Home state: a
  selection from the list ("Choose a state.").
- Effective month required, first of a month ("Pick the month it takes
  effect from.").
- Note optional.
- Server messages (400/403) render verbatim under the form.

## 10. Accessibility notes

WCAG AA in both themes; forms fully keyboard operable with visible
focus; the "current" chip and the hold treatment carry TEXT, never
color alone; error messages are associated with their fields; the
success toast is a polite live region; reduced motion respected. Render
both themes as two stacked galleries (light, then dark).

## 11. Explicit non-goals / do-NOTs

- Do NOT design a delete/edit-in-place control.
- Do NOT add these keys to the "Money rules" section - they are not
  engine inputs and must read as a separate class.
- Do NOT invent extra keys or a rate-related field.
- Do NOT show a real company name; use the synthetic one above.
- The motor basis matrix (already on this screen, read-only) is
  unchanged.

## Build notes (not part of the mockup)

- Reads: GET /api/recon/config/?cycle= -> {cycle, resolved:{
  premium_tolerance:{value,is_default}, hold_sla_days:{value,
  is_default}}, can_edit, groups:[{key,key_label,unit,default,
  in_force:'default'|'configured', versions:[{id,value,
  effective_month,is_archived,is_current,note,created_at}]}]}.
  GET /api/documents/config/?cycle= -> {cycle, resolved:{entity_name:
  {value,on_record}, home_state_code:{...}, hsn_sac_code:{...},
  payment_terms:{...}, state_codes:[{value,label}]}, can_edit,
  groups:[{key,key_label,on_record,versions:[...]}]}.
- Writes: POST .../append/?cycle=<selected cycle> {key, value,
  effective_month, note} -> 201 + the refreshed payload SCOPED TO THAT
  CYCLE (omit ?cycle= and the view scopes to the appended month, which
  would make a scheduled version look current); 403 role; 400
  validation with `detail`. Values: numbers or numeric strings for the
  thresholds (bounds: tolerance <= 4 dp and < 10^10; SLA a whole number
  of days <= 3650); text for document details (<= 200 chars, no control
  characters, never starting with = + - @).
- Roles: recon_config.RECON_CONFIG_EDIT_ROLES /
  document_config.DOCUMENT_CONFIG_EDIT_ROLES (Finance, Admin); the
  permission matrix already lists both rows.

## Output format requested

A SINGLE self-contained static HTML artifact; inline CSS only, no
external dependencies, no network calls, no real logic. The locked
Concord ("Meadow") design system applied - one icon set, one token
scheme, status-only color. ALL states from section 6 rendered as
stacked, clearly labeled sections; BOTH themes as two stacked galleries
(light, then dark). Synthetic data from section 7 only. Responsive. A
visual + structural reference for sign-off, not shippable code.
