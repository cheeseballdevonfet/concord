# Mockup request: Partner Adjustments (Concord / ADJ-1)

> STATUS: HISTORICAL - DONE. Spec authored 2026-09-14 (s109 follow-on 3);
> backend built the same day (follow-on 4); the mockup RECEIVED the same
> day (Tanish ran the spec through Claude Design and dropped the export -
> `ADJ-1-partner-adjustments.mockup.html` beside this file, 23 states, both
> themes) and the SCREEN BUILT from production components the same day
> (follow-on 6, `frontend/src/screens/adjustments/`, route `/adjustments`).
> The conformance row in `frontend/README.md` (ADJ-1) records the seven
> deliberate mockup-vs-build divergences. Build note 4 (the advice line +
> the batch foot + the release gate flip) BUILT 2026-09-15 (s109 follow-on
> 7) - ADJ-1 is complete on our side. A record, not an instruction; the
> original text follows. Next step by the protocol (`docs/MOCKUP_SPEC_PROTOCOL.md`): Tanish
> runs this spec through Claude Design, signs the mockup off, saves it beside
> this file as `ADJ-1-partner-adjustments.mockup.html`; then the screen is
> rebuilt in-app from production components. Nothing below is shippable.
>
> WHY THIS EXISTS. Pooja, 2026-08-26, item 4, verbatim: "There are additional
> adjustment amounts for the previous policy, Reward. make provision for such
> cases to add the amount later. more we can discuss this." (DECISIONS D-39;
> backlog ADJ-1, P1). Her July sheet carries THREE such rows at its foot,
> segment "Adjustment", tagged "Added in the July file as pending/
> adjustments": one names a partner, a rate and a full fee breakdown but NO
> policy number; one names a partner and ONLY a net payable; one names a
> partner and nothing else. Today those rows stay ERROR at staging (no policy
> number), which is loud and correct - the platform has no place to put an
> amount that belongs to no policy row.
>
> GROUNDED IN THE REAL BACKEND, with the gaps labelled. Real today:
> `Partner` (name, GST status, TDS basis, is_payable), `CommissionRecord`
> (the priced policy rows), the approval chain `APPROVAL_CHAIN` (Operations
> check -> Review -> Approve -> Finance release, one distinct person per
> consecutive step, D-10), `PayoutBatch` + `PaymentLedgerEntry` (E5), the
> payout advice (`invoices.py`, D-07), `AuditLog`, roles ADMIN / OPERATIONS /
> FINANCE / VIEWER. NOT real today (Build notes at the end): an
> `AdjustmentEntry` model, its service, its four endpoints, its line on the
> payout advice, and its foot in the batch total. The mockup must not pretend
> those exist - every write control below is labelled with the endpoint it
> WILL bind to.
>
> The part ABOVE the rule is for the Concord builder. Everything below the
> rule is addressed to the design tool.

---

## Mockup request: Partner Adjustments (Concord)

You are Claude Design. Produce a single self-contained static HTML mockup for
a new screen in Concord, an internal commission-automation platform for an
insurance broker. You cannot see the codebase; this document is complete.
Apply the locked Concord ("Meadow") design system you hold. Invent no data,
no behaviour and no control beyond what is written here.

### 1. Context / goal

Concord computes referral commission per insurance policy from rate grids,
routes each figure through an approval chain, and prints a monthly PAYOUT
ADVICE per partner. Finance sometimes owes a partner an amount that belongs
to NO policy row in the month: a reward on an earlier policy, a top-up agreed
after the fact, a correction. Today such amounts have no home - they arrive
as loose rows at the foot of a spreadsheet and the platform refuses them.

This screen gives them a home: one **adjustment entry** per amount, with who
raised it, when, why, for which partner, optionally against which earlier
policy, approved through the same chain as every commission figure, and
printed as its own line on the partner's payout advice. The single job: **no
rupee reaches a partner without a row that says why.**

### 2. Users + roles

- **Operations** - raises an adjustment (draft), edits its own drafts, submits
  it into the chain. Cannot approve.
- **Finance** - raises too (and submits its OWN drafts); is the LAST step of
  the chain (release); can reject at any step; sees every entry. Whoever
  raised an entry signs nothing on it after submission.
- **Admin** - everything Finance can, plus archive.
- **Viewer** - read-only: the list, the drawer, the history. Every write
  control is hidden, not disabled, and a role-locked banner says so.

The chain is the app's existing approval chain: Operations check -> Review ->
Approve -> Finance release, and the same person may not sign two consecutive
steps.

### 3. Placement

Nav group **OUT** (Outputs), rail label **Adjust**, page title **Partner
Adjustments**, route `/adjustments`, placed directly after **Ledger**
(Payment Ledger) - it is the third companion to Invoices and Ledger: an
invoice is generated, settled in the ledger, and an adjustment is the one
kind of payable that is not born from a policy. Breadcrumb: Outputs /
Partner Adjustments.

### 4. Layout regions & hierarchy (top to bottom)

1. **Page header** - title, a one-line purpose caption, the cycle selector
   (a month picker like the app's cycle control, default = the current open
   cycle), and the primary action **New adjustment** (Operations / Finance /
   Admin only).
2. **Summary strip** - four figures for the selected cycle: Draft, In chain,
   Released, Rejected (count + total amount each). Figures are counts of
   entries and sums of their net payable; a strip cell with no entries reads
   "0" with a muted "none" caption, never a dash.
3. **Filter bar** - a segmented control (All / Draft / In chain / Released /
   Rejected), a partner select, a text search (partner, reason, policy
   number), a "Mine" toggle (entries I raised).
4. **Entries table** (primary region) - one row per adjustment entry.
   Columns: Partner, Reason (truncated, full in drawer), Linked policy (or an
   em-dash with the caption "no policy"), Gross, GST, TDS, Net payable,
   Status chip, Raised by / on, Next signer. Sorted newest first. Row click
   opens the drawer. Row height and density like the app's data tables.
5. **Detail drawer** (right side, like the app's record drawer) - the full
   entry, its figure breakdown with provenance, the chain timeline, and the
   actions the viewer's role and the entry's state allow.
6. **New / Edit adjustment dialog** - a modal form (like the app's record
   dialogs); Escape closes with a discard confirm if dirty.

### 5. Element-by-element inventory

Stable IDs in brackets; the endpoint each WILL bind to is in the Build notes.

Header
- [adj-cycle] Cycle picker (month). Changes the whole page. Default current.
- [adj-new] Button "New adjustment" (primary). Hidden for Viewer. Opens the
  dialog in create mode.

Filter bar
- [adj-status] Segmented control: All / Draft / In chain / Released /
  Rejected. Single select. Default All.
- [adj-partner] Partner select (searchable; lists the partner master).
- [adj-search] Text input, placeholder "Partner, reason or policy no."
- [adj-mine] Toggle "Mine".
- [adj-clear] Link "Clear filters" - appears only when a filter is set.

Table row
- [adj-row] Whole row is a button (opens the drawer). Focus ring on the row.
- Status chip: Draft (neutral) / In chain (accent, with the step name:
  "Awaiting Review") / Released (success) / Rejected (hold colour) /
  Archived (muted, shown only under "All").

Drawer
- Title: partner name; subtitle: entry id and cycle.
- [adj-amounts] Figure block: Gross amount, GST (rate and amount, or "not
  registered - no GST" when the partner is Non-GST), TDS (rate and amount),
  Net payable. Each figure carries a provenance caption ("GST 18% - partner
  GST-registered, master as of 2026-09-01"; "TDS 2% - organisation").
- [adj-reason] Reason (full text) and Kind: Reward / Correction / Other.
- [adj-policy] Linked policy: policy number, insurer, issue date, its own
  commission net if it exists in Concord; or "No policy - amount stands on
  its own" with a muted note.
- [adj-attach] Evidence reference: free text (a mail date, a sheet name) -
  read-only in the drawer, edited in the dialog.
- [adj-timeline] Chain timeline: Raised by X on date; each step with signer,
  date, decision, note; the next step with "Awaiting <role>".
- Actions (bottom of the drawer; only the ones the role + state allow):
  - [adj-edit] "Edit" - Draft only, the raiser or Finance/Admin.
  - [adj-submit] "Submit to chain" - Draft only, the RAISER only
    (submitting is their Operations-check signature; Finance / Admin may
    edit another's draft but not submit it). Confirm dialog.
  - [adj-approve] "Approve" - In chain, the current step's role, not the
    person who signed the previous step, never the raiser at the final step.
    Confirm dialog with an optional note.
  - [adj-reject] "Reject" - In chain, any signing role. Requires a note.
  - [adj-archive] "Archive" - Draft or Rejected, Admin only. Confirm.
  - [adj-print] "Show on advice" is NOT a button: a Released entry prints
    automatically; the drawer shows a read-only line "Prints on the <cycle>
    payout advice for <partner> as 'Adjustment - <kind>'".

Dialog (create / edit)
- [adj-f-partner] Partner (required; searchable select).
- [adj-f-kind] Kind (required; Reward / Correction / Other).
- [adj-f-gross] Gross amount (required; INR, two decimals, > 0). The GST and
  TDS figures are COMPUTED from the partner master and shown live beneath
  the field as read-only ("GST 18%: 1,800.00 - TDS 2%: 236.00 - Net payable
  11,564.00"); they are never typed.
- [adj-f-policy] Linked policy (optional; a policy-number lookup that shows
  the match's insurer and date, or "not found in Concord" - which does NOT
  block saving; the number is kept as typed).
- [adj-f-reason] Reason (required; 10-500 characters).
- [adj-f-evidence] Evidence reference (optional; 0-200 characters).
- [adj-f-cancel] "Cancel", [adj-f-save] "Save draft" (create/edit) - never
  "Save and submit"; submission is its own confirmed step.

### 6. Every screen state

Render each as a labelled section, both themes.

1. Loading - skeleton strip, skeleton table (8 rows), disabled header.
2. Empty (cycle has no entries) - the strip reads 0 / 0 / 0 / 0 with "none"
   captions; the table area shows "No adjustments in <cycle>" and, for a
   writing role, the "New adjustment" call to action; for Viewer, the text
   only.
3. Filtered-empty - "No entries match" with the active filters listed and
   the "Clear filters" link.
4. Error (list failed to load) - an inline error panel naming the failure
   ("Could not load adjustments - the server returned 502") with a Retry
   button; the header stays usable.
5. Populated - 9 entries (see section 7): 2 Draft, 3 In chain (one at each
   of Review / Approve / Release), 3 Released, 1 Rejected.
6. Drawer: Draft (raiser's view: Edit, Submit, and for Admin Archive).
7. Drawer: In chain, viewer IS the next signer (Approve / Reject shown).
8. Drawer: In chain, viewer is NOT the next signer (actions hidden, a muted
   line "Awaiting Review - Rashi M.").
9. Drawer: In chain, the same-person guard - the viewer signed the previous
   step; Approve is hidden and a note says "You signed the previous step; a
   different person must sign this one."
10. Drawer: Released - read-only, the "Prints on the ... advice" line, the
    full timeline.
11. Drawer: Rejected - the rejection note prominent, Archive for Admin.
12. Dialog: create, pristine.
13. Dialog: create, partner chosen, gross typed, computed GST/TDS/Net shown.
14. Dialog: Non-GST partner - the GST line reads "No GST - partner is not
    GST-registered" and Net = Gross - TDS.
15. Dialog: validation errors at the fields (gross 0, reason too short,
    partner missing) - messages under each field, save disabled.
16. Dialog: linked policy typed but not found - an inline "not found in
    Concord; kept as typed" note, save still enabled.
17. Dialog: saving (spinner on Save, fields locked).
18. Dialog: write failure - inline error at the top of the form naming the
    server's reason ("Partner is marked non-payable: In-house, no payout"),
    fields editable again.
19. Confirm: Submit to chain - names the amount, the partner, and the first
    signer role.
20. Confirm: Reject - note required; the button stays disabled until 10
    characters are typed.
21. Success toast after a chain action ("Approved - now awaiting Finance
    release").
22. Role-locked (Viewer) - the list and drawers render, no write control
    anywhere, a top banner "Read-only - your role can view adjustments but
    not raise or sign them".
23. Non-payable partner chosen in the dialog - the partner select shows the
    partner with a "NON-PAYABLE" chip and the save is blocked with the
    master's reason quoted under the field.

### 7. Data shapes + realistic synthetic sample content

Real cardinalities, measured: the client's July sheet carried **3**
adjustment rows against 189 policy rows; a month is expected to carry 0-10.
The mockup renders 9 so every state has a row. Partner names are synthetic;
the platform's real partner names are 8-45 characters long, so include one
long one.

Entry fields (exact): `id`, `cycle_month` (YYYY-MM-01), `partner`
{id, name, gst_registered, tds_basis: ORGANISATION|INDIVIDUAL, is_payable,
non_payable_reason}, `kind` (REWARD|CORRECTION|OTHER), `gross_amount`,
`gst_pct`, `gst_amount`, `tds_pct`, `tds_amount`, `net_payable`,
`linked_policy_no` (string, may be blank), `linked_policy` {insurer,
issue_date, commission_net} or null, `reason`, `evidence_ref`, `status`
(DRAFT|IN_CHAIN|RELEASED|REJECTED|ARCHIVED), `current_step`
(OPERATIONS|REVIEW|APPROVE|RELEASE|null), `raised_by`, `raised_at`,
`timeline` [{step, decided_by, decided_at, decision, note}].

Sample rows (INR; synthetic):

| Partner | Kind | Linked policy | Gross | GST | TDS | Net payable | Status | Raised by |
|---|---|---|---|---|---|---|---|---|
| Northwind Advisory LLP | Reward | (none) | 10,000.00 | 1,800.00 (18%) | 236.00 (2%) | 11,564.00 | Draft | Ops - Priya |
| Sunrise Wealth Partners Private Limited | Correction | HX20261234 | 2,350.50 | 423.09 | 55.47 | 2,718.12 | Draft | Finance - Arun |
| Kestrel Insurance Marketing | Reward | (none) | 5,000.00 | 900.00 | 118.00 | 5,782.00 | In chain - Awaiting Review | Ops - Priya |
| Meridian Finserv | Other | MT/2026/00918 | 1,200.00 | no GST | 12.00 (1%) | 1,188.00 | In chain - Awaiting Approve | Ops - Dev |
| Northwind Advisory LLP | Reward | (none) | 7,500.00 | 1,350.00 | 177.00 | 8,673.00 | In chain - Awaiting Finance release | Finance - Arun |
| Bluebell Capital | Reward | POL-77-2211 | 3,000.00 | 540.00 | 70.80 | 3,469.20 | Released | Ops - Priya |
| Sunrise Wealth Partners Private Limited | Correction | (none) | 950.00 | 171.00 | 22.42 | 1,098.58 | Released | Ops - Dev |
| Kestrel Insurance Marketing | Other | (none) | 400.00 | 72.00 | 9.44 | 462.56 | Released | Finance - Arun |
| Meridian Finserv | Reward | (none) | 15,000.00 | no GST | 150.00 (1%) | 14,850.00 | Rejected - "duplicate of the June reward" | Ops - Priya |

Summary strip for that set: Draft 2 / 14,282.12 - In chain 3 / 15,643.00 -
Released 3 / 5,030.34 - Rejected 1 / 14,850.00.

Held or absent values render as an em-dash with a reason, never a fabricated
zero.

### 8. Interactions / behaviour

- Cycle change reloads strip + table; filters persist.
- Row click opens the drawer; Escape or the close button closes it; focus
  returns to the row.
- New adjustment: opens the dialog; Save draft creates a DRAFT entry; the
  drawer opens on it.
- Submit to chain: confirm -> status In chain -> toast. Submitting IS the
  Operations-check signature by the raiser (the first step of the chain);
  the same-person guard applies from the second step onward, and the
  raiser may never sign the final (Finance release) step.
- Approve: confirm (optional note) -> next step, or Released at the last.
- Reject: confirm with a required note -> Rejected; a Rejected entry can be
  copied into a new Draft ("Raise again") but never re-submitted in place.
- Archive: confirm -> Archived; hidden unless "All" is selected.
- Every write is STAGED behind a confirm; nothing is one-click; nothing
  leaves the platform from this screen (the advice is printed elsewhere).

### 9. Validation & error rules

- Partner: required; must be payable (a non-payable partner blocks with the
  master's reason quoted at the field).
- Kind: required.
- Gross amount: required; > 0; two decimals; at most 10,00,000.00 (a larger
  amount is refused at the field with "Above the per-entry limit; split it
  or ask Finance").
- Reason: required; 10-500 characters; message "Say why in at least 10
  characters".
- Linked policy: optional; free text; lookup result is informational.
- Evidence reference: optional; up to 200 characters.
- Server re-enforces every rule and the role gates; a server refusal shows
  at the top of the form in the server's words.
- Chain actions: the same-person guard and the raiser-at-final-step guard
  are enforced server-side; the UI hides the control and explains why.

### 10. Accessibility notes

WCAG AA contrast in both themes; every status conveyed by icon + word +
shape, never colour alone; the table is a real table with row buttons
reachable by Tab, Enter/Space opens the drawer; the drawer is a dialog with
a focus trap, Escape closes, focus returns; the dialog form has labels bound
to inputs, errors announced via aria-describedby; visible focus everywhere;
reduced-motion variant for the drawer slide and toast; segmented control uses
the radio-group pattern; the toggle is a switch with an accessible name.

### 11. Explicit non-goals / do-NOTs

- Do NOT invent a bulk upload of adjustments, an import from the spreadsheet
  rows, or a "settle" action - settlement lives in the Payment Ledger.
- Do NOT show a rate or a grid: an adjustment is an AMOUNT, not a rate on a
  premium.
- Do NOT let the GST or TDS figures be typed; they are computed from the
  partner master and shown.
- Do NOT render an export, a send, or a print button; the advice prints from
  the Invoices screen.
- Do NOT add a partner-creation path; the partner must exist in the master.
- OPTIONAL / FUTURE, visually secondary if shown at all: a per-partner
  running total of adjustments across cycles.

### Output format (restated)

- A SINGLE self-contained static HTML artifact; inline CSS only; minimal
  presentational inline JS only if a state truly needs it; no external
  dependencies, CDN, remote fonts/scripts/images, real logic, or network
  calls.
- The locked Concord design system applied: one icon set, one token scheme,
  status-only colour.
- ALL states above rendered as stacked, clearly labelled sections (a states
  gallery), so the reviewer sees every state without interacting.
- Both themes as two stacked galleries (light, then dark), not a toggle.
  Interactive behaviours are annotated notes plus focus/selected snapshots.
- Realistic synthetic data from section 7 only. Responsive.

---

## Build notes (for the Concord builder; the design tool ignores this)

UPDATE (s109 follow-on 4, the same day): notes 1-3 are BUILT -
`models.AdjustmentEntry` / `AdjustmentDecision` (migration 0043),
`core/adjustments.py`, the five `/api/adjustments/` routes (list + create,
detail + edit, submit, decide, archive) - and note 4's GATE is in place
(`adjustments.ADVICE_PRINTS_ADJUSTMENTS = False` refuses the final step by
name). UPDATE (s109 follow-on 7, 2026-09-15): note 4 is BUILT - the line
on both documents (its own ROW on the MIS, its own line above the taxable
value on the advice; `invoices._adjustment_block`, labelled by
`adjustment_lines.advice_line_label`), the foot INTO the batch's four
totals (an adjustment is referral fee footed with the policy rows;
`PayoutBatch.total_adjustments` is the 'of which'; amount payable stays
net less recoveries), the link (`AdjustmentEntry.payout_batch`, migration
0045), the drift leg and the gate OPEN (`ADVICE_PRINTS_ADJUSTMENTS =
True`). Note 5 stays as written. The endpoint bindings for section 5: [adj-new] POST
/api/adjustments/; [adj-edit] PATCH /api/adjustments/<id>/; [adj-submit]
POST .../submit/; [adj-approve] / [adj-reject] POST .../decide/ with
{decision, note}; [adj-archive] POST .../archive/; the list GET
/api/adjustments/?cycle=YYYY-MM&status=&partner=&q=&mine=1 returns
summary + rows + can_raise / can_archive / release_open; the detail returns
the row + timeline + actions (edit / submit / approve / reject / archive /
blocked_reason) the UI mirrors.

Build it BEFORE the wire-back, in this order, each with tests and (where a
figure is stored) a dossier entry:

1. `models.AdjustmentEntry` - the fields in section 7; `status` and
   `current_step` as TextChoices added to the single-source choice sets
   (`docs/PROPAGATION_MAP.md` - list every surface); FK to Partner; nullable
   FK to Policy plus the typed `linked_policy_no`; money fields quantized
   like CommissionRecord (D-06); a CheckConstraint gross > 0; migration.
2. `core/adjustments.py` service - `create_draft`, `update_draft`, `submit`,
   `decide`, `archive`; GST/TDS computed by the SAME helpers the engine's
   persist mapping uses for a partner's GST status and TDS basis (config,
   not code - `config_service` GST_PCT / TDS_PCT as of the cycle); the
   chain reuses `approvals` step order and the same-actor guard (D-10);
   every write audited (`AuditLog`, new action names).
3. Endpoints under `/api/adjustments/` - list (cycle, filters), detail,
   create/update (draft), `submit`, `decide`, `archive`; role gates mirror
   the ledger's per-action pattern (open to every role to VIEW; write per
   role).
4. Payout advice: a Released entry prints as its own line "Adjustment -
   <kind>" under the partner's policy lines and foots into the batch total
   (`invoices.py`; the document footer is a blessed surface - the change is
   red-proved and dossiered). Until this lands, a Released entry is money
   the advice does not show - so RELEASE stays disabled server-side until
   step 4 ships (a fail-closed gate, the PAY-12 pattern).
5. Staging: the spreadsheet's `Adjustment` rows keep landing as ERROR
   (D-39 says so); this screen is where they are entered by hand, with the
   sheet named in `evidence_ref`.

UPDATE (s109 follow-on 6, refutation): Refuter corrections applied the same
day - percentages ride the wire exactly as stored and render as sent; the
role label, kind vocabulary, first step / after-submit step and raise_again
are server fields; the same-person guard withholds APPROVE only (REJECT
stays, section 5); filters persist across a cycle change (section 8); the
drawer traps Tab while topmost. Divergences 8-10 recorded in
frontend/README.md.
