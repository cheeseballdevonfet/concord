# STMT-WITHDRAW-1 - Withdraw your own upload: statement uploads and policy files

> **STATUS: SIGNED OFF AND BUILT (s114 follow-on 3, 2026-10-26).** Tanish
> signed off the Claude Design export (`frontend/design-reference/prototypes/`,
> untracked) and the build followed; see the WORKLOG entry of that label.
> The text below is the spec as signed off.
>
> **Source:** Pooja, mail 2026-10-24 item 3: "The user uploading data to
> the portal should also have the right to remove or flush the uploaded
> data, wherever required."
> (`correspondence/2026-10-24-pooja-mail-features-post-testing-RAW.md`).
>
> **Today:** a statement upload cannot be withdrawn at all. A policy file
> can be withdrawn on Business Closure, but only by Finance or Admin
> (`backend/core/batch_retire.py`, built 2026-10-06), and Pooja and Rashi
> are Operations.
>
> **One rule this changes, for sign-off:** on 2026-10-06 we limited
> withdrawing a policy file to Finance and Admin ("a second pair of eyes
> when Operations uploaded the file"). That was our choice, not the
> client's. Her ask is that the uploader also may. This spec follows her
> ask: the person who uploaded a file may withdraw it, Finance and Admin may
> withdraw anyone's, and the refusals stay exactly as they are - so only an
> upload nothing has been done on can go, and the audit record says who
> withdrew it and that they uploaded it.

## 1. Context / Goal

This is a mockup request. You cannot see the codebase; everything you need
is in this document.

Concord's users upload two kinds of file each month: the **policy file**
(the month's business, on the Business Closure screen) and the insurers'
**commission statements** (on the Reconciliation screen). A person who
uploads the wrong file - the wrong month, the wrong insurer's statement,
the wrong layout - must be able to take it back the same day, on the
screen, without a developer.

This spec adds **"Withdraw this upload"** for a statement upload (new), and
lets the uploader use the existing "Withdraw this upload" for a policy file
(today Finance / Admin only).

Goal: the uploader sees at once whether their upload can still be
withdrawn, exactly what withdrawing it takes away and puts back, and - when
it cannot - why, and what to do instead. Nothing is withdrawn without a
confirm and a reason.

## 2. Users + roles

- **The person who uploaded it** (Operations, Finance or Admin) - may
  withdraw their own upload.
- **Finance, Admin** - may withdraw anyone's upload.
- **Operations who did not upload it** - no button; one line: "The person
  who uploaded this, or Finance, can withdraw it."
- **Viewer** - no button, the same line.
- An upload with no recorded uploader (made by a script) - Finance / Admin
  only.
- Partners never see these screens.

The same rule applies to a "no statement received" record: the person who
recorded it, or Finance / Admin, may withdraw it.

## 3. Placement

Two places, no new destination:

1. **Reconciliation** (route `/reconcile`) - in the footer of the
   "Statement upload" drawer, the right-side drawer that opens from the
   month's list of statement uploads (spec STMT-ROWS-VIEW-1). Draw that
   drawer's header and footer only; the rows table may be a grey
   placeholder.
2. **Business Closure** (route `/closure`) - the existing "Withdraw this
   upload" button on the selected upload's panel, and its existing dialog.
   Only who sees the button changes, plus one line in the dialog.

## 4. Layout regions & hierarchy

Reconciliation, drawer footer:
1. Left: a one-line state - "You uploaded this on 21 Oct 2026." or
   "Uploaded by Asha Kulkarni on 21 Oct 2026."
2. Right: secondary button "Withdraw this upload" (`stw-open`) - or the
   role line of section 2 in its place.

Withdraw dialog (like the app's other confirm dialogs, e.g. the existing
policy-file withdraw):
1. Title + sub-line (file name(s), insurer, month).
2. "What happens" - two or three plain sentences (section 5).
3. Either the reason field (it can be withdrawn) or the list of reasons it
   cannot (blocked).
4. Buttons.

## 5. Element-by-element inventory

**Statement upload - dialog (`stw-confirm`)**
- Title: "Withdraw this statement upload".
- Sub-line: "BAGIC_Sep_wk1.xlsx, BAGIC_Sep_wk2.xlsx - Bajaj Allianz -
  September 2026".
- "What happens" (exact shape; the server sends the numbers):
  - "312 statement rows from 2 files will be removed."
  - "Of the 21 records it checked: 15 go back to 'not checked against a
    statement', 5 get back the hold they had before (carried from
    August), and 1 keeps the result of a later upload this month."
  - "The insurer commission it recorded on 17 records is put back as it
    was. No payout figure changes."
  - "This cannot be undone on the screen - the audit record keeps every
    count, every record it touched and your reason."
- Field "Why is it withdrawn? *" (text, required, max 500), hint: "For
  example: the wrong insurer's file, or uploaded under the wrong month."
- Buttons: "Cancel"; primary "Withdraw upload" (`stw-submit`). While
  saving, the dialog shows "Withdrawing the upload..." and both buttons
  are disabled.

**Statement upload - blocked dialog** - the same title and sub-line; no
field; a loud block "It cannot be withdrawn - work has already been done on
its results:" followed by every reason that applies (all of them, never
just the first). The four reasons, exact wording:
- "Finance released the hold on 3 of its records (OG-27-1901-8411-00000150,
  ...) - a payout was cleared on this upload's result."
- "4 of its records are on a payout advice (Northwind Advisory Services
  LLP, generated 28 Oct) - money has been prepared on this upload's
  result."
- "October's reconciliation has already checked 6 of its records again -
  the result was carried into a later month."
- "An approval decision was recorded on 2 of its records after this upload
  (OG-27-1901-8411-00000207, ...) - someone may have signed with this
  result in front of them."
Each names up to five policy numbers, then "and 12 more". Under the list:
"To correct a wrong statement, upload the right file for the same month -
its results replace these." Buttons: "Close" only.

**"No statement received" record - dialog** - title "Withdraw this
no-statement record"; sub-line "Universal Sompo General Insurance -
September 2026"; "What happens": "The 7 records it put on hold go back to
'not checked against a statement'. Their partners cannot be paid until a
statement is uploaded or no statement is recorded again." Same reason
field and buttons ("Withdraw record"). Blocked by the same reasons (most
often: "Finance released the hold on 2 of its records ...").

**Policy file - Business Closure (existing dialog, two changes)**
- The button "Withdraw this upload" now also shows for the person who
  uploaded the file.
- One line added at the top of the dialog: "You uploaded this file." or
  "Uploaded by Asha Kulkarni."
- Everything else is as built today: "150 policies and 350 staged rows
  will be removed. This cannot be undone on the screen - the audit record
  keeps every policy number and your reason."; field "Why is it
  withdrawn? *"; the blocked list "It cannot be withdrawn - work has
  already been done on its policies:" with its four reasons (commission
  records exist; approval decisions recorded; a payout hold was released
  on the evidence of its policies; statement rows are matched to its
  policies).

**Success line** (the screen's flash, at the top)
- Statement: "Withdrew BAGIC_Sep_wk1.xlsx, BAGIC_Sep_wk2.xlsx: 312
  statement rows removed; 15 records are not checked against a statement
  again, 5 are back on their earlier hold. The audit record keeps the
  counts and your reason."
- No-statement record: "Withdrew the no-statement record for Universal
  Sompo General Insurance: 7 records are not checked against a statement
  again."
- Policy file: as built - "Withdrew September_business.xlsx: 150
  policies and 350 staged rows removed. The audit record keeps every
  policy number and the reason."

## 6. Every screen state

Render each as its own labelled section, in light and in dark:

1. **Drawer footer - you uploaded it** - "You uploaded this on 21 Oct
   2026." + the button.
2. **Drawer footer - Finance, someone else's upload** - "Uploaded by Asha
   Kulkarni on 21 Oct 2026." + the button.
3. **Drawer footer - role-locked** (Operations, not the uploader; or
   Viewer) - the line, no button.
4. **Dialog loading** - the title and sub-line, a skeleton where "What
   happens" goes (the server's counts are being fetched).
5. **Dialog ready** - the Bajaj Allianz sample, field empty.
6. **Dialog - empty reason attempted** - the field error "Say why this
   upload is withdrawn."
7. **Dialog - saving.**
8. **Dialog - blocked** - all four reasons listed, no field, "Close".
9. **Dialog - refused at the moment of withdrawing** - the server's
   sentence verbatim inside the dialog, e.g. "Something changed since this
   was loaded: Finance released a hold on one of its records. Nothing was
   withdrawn - close and look again."
10. **Success** - the flash at the top of Reconciliation; the upload is
    gone from the list; the "Statements by insurer" cell for Bajaj Allianz,
    September is back to Pending.
11. **No-statement record - dialog ready.**
12. **Upload that read nothing** (the 679-row sample) - dialog ready:
    "679 statement rows from 14 files will be removed. The 14 records it
    checked get back the hold they had before (carried from August). No
    payout figure changes."
13. **Failed upload** - dialog ready: "This upload failed and checked no
    record. Its 0 statement rows will be removed."
14. **Business Closure - Operations, own upload** - the button present; the
    dialog with "You uploaded this file."
15. **Business Closure - Operations, someone else's upload** - no button;
    the role line.
16. **Load error** - "Could not check whether this upload can be
    withdrawn", with the reason; the button stays off.

## 7. Data shapes + realistic synthetic sample content

Real cardinalities (from the ledger, not invented): a month has about 11
statement uploads and 2,500 statement rows; one upload checks from 0 to a
few dozen records; July's uploads put 37 records on hold; one real wrong
upload had 679 rows from 14 files and re-held 14 records carried from the
month before; a policy file holds about 150 to 290 policies and 350 staged
rows. Every name, number, date and person below is synthetic (insurer
names are real public company names).

What the server sends for a statement upload's withdraw check:
`can` (may this user withdraw it), `uploaded_by`, `by_you`, `kind`
(statement / no statement), `rows`, `files`, `records` (checked), and the
split of those records - `back_to_unchecked`, `back_to_earlier_hold`,
`back_to_earlier_match`, `later_upload_stands` - plus `commission_restored`
and `blockers` (a list of sentences; empty when it can go).

Sample, ready (Bajaj Allianz): rows 312, files 2, records 21 - unchecked
15, earlier hold 5 (from August), later upload stands 1; commission
restored 17; blockers none.

Sample, blocked (Care Health, August 2026, uploaded 11 Sep): the four
reasons of section 5.

## 8. Interactions / behavior

- "Withdraw this upload" opens the dialog; the dialog asks the server what
  withdrawing would do, and shows it. One click never withdraws.
- "Withdraw upload" sends the reason. The server checks every refusal
  again at that moment; if anything moved, it withdraws nothing and says
  so (state 9).
- On success the dialog and the drawer close, the flash shows, and the
  whole Reconciliation screen reloads: the uploads list, the tracker, the
  "Not checked against a statement" panel, the reconciliation table and
  the holds queue.
- Withdrawing an upload never touches another upload and never pays
  anything. A record that goes back to "not checked" cannot be paid until
  it is checked again.
- There is no bulk withdraw and no "flush the month" button: one upload at
  a time.
- Escape or "Cancel" closes the dialog without doing anything, except
  while saving.

## 9. Validation & error rules

- Reason: required, up to 500 characters; the error shows at the field on
  a submit attempt, never on blur: "Say why this upload is withdrawn." (for
  a no-statement record: "Say why this record is withdrawn.").
- The server refuses a withdraw by someone who is neither the uploader nor
  Finance / Admin, whatever the screen shows.
- The server refuses while any blocker applies, and lists them all.

## 10. Accessibility notes

WCAG AA contrast in both themes. The blocked list uses the loud
hold/mismatch cue - icon + word + shape, never colour alone - and is
announced when the dialog opens. The dialog traps focus, starts on the
reason field (ready) or on "Close" (blocked), and returns focus to the
button on close. The saving state is announced. No motion is needed to
read a state; respect reduced motion.

## 11. Explicit non-goals / do-NOTs

- No undo of a withdrawal on the screen; the audit record keeps what was
  removed.
- No "flush" of a whole month or of every upload at once.
- No withdraw of a rate-grid load (it has its own Abandon step), a partner
  data pull, or an upload layout - not in this spec.
- Do not let the screen decide who may withdraw or what blocks it: show
  what the server says.
- Do not soften the blocked state: it is loud and it says what to do
  instead.

## Output format

A SINGLE self-contained static HTML artifact, inline CSS only, no external
dependencies or network calls; the locked Concord ("Meadow") design system
applied - one icon set, one token scheme, status-only colour; ALL states of
section 6 rendered as stacked, clearly labelled sections; both themes as two
stacked galleries (light, then dark); the synthetic data of section 7, never
real data; responsive. Keyboard behaviours are shown as annotated notes and
focus snapshots, not working interactions.

**ASCII.** This spec is ASCII-only (a repo rule). Your mockup may use real
typography - the rupee sign, a true dash, arrows; it is kept beside this
spec as a received design file. The built screen's source stays ASCII: the
rupee sign comes from number formatting and every icon is inline SVG, so
draw icons as SVG, never as font glyphs or emoji. Every label and message
in this spec is plain ASCII text and is shown as written.

## Build notes (not part of the mockup)

WHAT A STATEMENT UPLOAD CHANGED (so what withdrawing must undo) -
`recon.reconcile_run`:
- created its `InsurerMisRow`s (CASCADE with the run) and one
  `ReconciliationItem` per record in scope (`ReconciliationItem.run` is
  PROTECT, so the items are deleted explicitly first);
- marked each record's previous OPEN hold SUPERSEDED;
- wrote the insurer's figure onto `CommissionRecord.incoming_commission`
  for every record a row paired with (recon.py:772 is the only writer; the
  field is recon-owned and "never a blessed money field" - no payout
  figure moves, engine region untouched, seam (a) not crossed);
- wrote one `recon_run_reconciled` audit row and staged notifications
  (both stay - append-only).

UNDO, per record the upload checked:
- its item is the record's latest for the month -> delete it, and reopen
  the item it superseded (back to OPEN), or, when there was none, leave
  the record unchecked;
- a later upload of the SAME month checked it again -> delete only this
  upload's item; the later one stands;
- `incoming_commission` -> the value of the item that now stands, or
  blank when the record is unchecked; before and after go on the audit
  row (the run never recorded the before-value).

NEW DATA, recommended: `ReconciliationItem.superseded_by` (the run or item
that superseded it). Today the item a run superseded is inferred as the
record's item immediately before it - true while only the latest item is
ever superseded, but not stated anywhere. The field makes the reopen
exact.

REFUSALS (collected in full, like `batch_retire.blockers`; checked again
inside the transaction, rows locked):
1. any of its items RELEASED (`recon.release_hold`, audited
   `recon_hold_released`) - for a no-statement record this is D-74's
   per-partner release;
2. any record it checked has `payout_batch` set (generated, staged or
   paid);
3. any record it checked has an item of a LATER month - a carried hold
   restated from it (CARRY-VERDICT-1 copies `insurer_mis_row`, so
   deleting its rows would SET_NULL a standing verdict's source - the
   silent-orphan case `batch_retire` already refuses for policies);
4. any `Approval` on its records' policies with a `timestamp` after the
   run's `created_at`.

WHO: `can_withdraw(user, run)` = Finance / Admin, or `run.uploaded_by ==
user` with the user in `recon.MIS_UPLOAD_ROLES`. Policy files:
`batch_retire.can_retire(user, batch)` gains the same uploader clause with
`ingestion.CLOSURE_ROLES`. The screens read a server-sent `can`, never a
role list; neither serializer sends `uploaded_by` today. A new role set,
if one is added, goes on `docs/PROPAGATION_MAP.md`.

ROUTES: `POST /api/recon/runs/<id>/withdraw/` {reason} -> 200 snapshot /
400 no reason / 403 / 409 {detail, blockers}; the run detail gains
`withdraw` (the outlook), as the batch detail carries `retire`.

AUDIT: one `recon_run_withdrawn` row on `ReconciliationRun <id>`, actor =
who withdrew, `before_values` = run id, month, file name(s), kind,
uploaded_by and created_at, status, notes, row counts by result, record
counts by result, every record touched (policy number, result removed,
what it went back to, incoming commission before / after), `by_uploader`,
reason; `after_values` null. The policy-file row
(`ingestion_batch_retired`) gains `uploaded_by` and `by_uploader`.

GATES: a behaviour change on the hold path - `fix_proof` red tests for each
refusal and each undo branch; FIX_DOSSIER entry if the build session finds
it on the money path. The undo only reopens a hold or brings back the
result that stood before the upload; it never makes a payable result of
its own. A record left unchecked cannot be paid
(`invoices.REQUIRE_RECONCILED_TO_GENERATE` is True), so a wrong undo
HOLDS.
