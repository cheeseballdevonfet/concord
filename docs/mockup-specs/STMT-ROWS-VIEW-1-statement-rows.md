# STMT-ROWS-VIEW-1 - Statement uploads: what each upload read, row by row

> **STATUS: SIGNED OFF AND BUILT (s114 follow-on 3, 2026-10-26).** Tanish
> signed off the Claude Design export (`frontend/design-reference/prototypes/`,
> untracked) and the build followed; see the WORKLOG entry of that label.
> The text below is the spec as signed off.
>
> **Why:** on hosted, 14 statement files of 12 insurers went up as one
> upload (run 203); all 679 rows failed with "no policy number" and the
> screen showed a green "679 MIS rows staged". STMT-COLS-1 (commit
> 885d0ca) now refuses such a file and counts every row outcome on the
> import line - but the rows themselves are still shown nowhere. The run
> detail route (`GET /api/recon/runs/<id>/`) already returns them with
> their reasons; no screen calls it (`api.getReconRun`).

## 1. Context / Goal

This is a mockup request. You cannot see the codebase; everything you need
is in this document.

Each month Concord's users upload the commission statements insurers send.
Each upload reads the file row by row and tries to pair every row with a
priced policy record of that month. Rows that pair are used to check the
payout; rows that do not are kept, each with its reason. Today a user sees
only one line of counts after an upload, then nothing: no list of the
month's uploads, and no way to see which rows failed or why.

This region adds both: a list of the month's statement uploads, and, for
one upload, its rows with their results and reasons.

Goal: after an upload, the user can see in under a minute which rows were
not used and why - a total line, a value that could not be read, two rows
that conflict, a repeated row, a policy Concord does not hold - and fix the
file or the layout.

## 2. Users + roles

- **Operations, Finance, Admin, Viewer** - all see the list and the rows.
  This is a read; nothing here writes.
- The one act on the drawer ("Withdraw this upload") is a separate spec
  (STMT-WITHDRAW-1); show its button as a placeholder in the drawer footer,
  labelled "see STMT-WITHDRAW-1".
- Partners never see this screen.

## 3. Placement

The existing **Reconciliation** screen (left rail "Reconcile", route
`/reconcile`), which follows the month chosen in the top bar.

A new region **"Statement uploads - September 2026"**, placed after the
existing "Not checked against a statement" panel and before the
reconciliation table. A row opens a **right-side detail drawer** (like the
app's record drawer): **"Statement upload"**.

For context only (render as grey placeholders): above, the page header, a
"Statements by insurer" grid (spec STMT-TRACKER-1), the import panel and
the "Not checked against a statement" panel; below, the reconciliation
table and the payout holds queue.

## 4. Layout regions & hierarchy

The list region:
1. **Region header** - title "Statement uploads - September 2026"; meta
   line "11 uploads - 2,547 statement rows read".
2. **The list** (primary) - one row per upload of the month, newest first.

The drawer, top to bottom:
1. **Header** - the file name (or "3 files"), the insurer, the month, the
   status chip, "Uploaded 21 Oct 2026, 16:42 by Asha Kulkarni".
2. **What it read** - one plain sentence and a row of counts (section 5).
3. **Loud notice** (only when it applies) - see states 7 and 8.
4. **Row filter** - a segmented control, each segment with its count,
   plus a search box ("Search policy number").
5. **The rows table** (primary within the drawer).
6. **Footer** - "Withdraw this upload" placeholder (STMT-WITHDRAW-1).

## 5. Element-by-element inventory

**List columns (`stu-row-<run id>`)**
- Upload - file name; for several files "3 files" with the names on a
  second line, comma-separated, truncated with a full-text tooltip. A
  no-statement record reads "No statement received - Universal Sompo
  General Insurance".
- Insurer - the insurer(s) its rows were read for; a dash + "none read"
  when no row named an insurer.
- Uploaded - date and time, and who.
- Result - one chip, word + icon + shape: "Reconciled", "Nothing read"
  (loud), "Some rows not read" (loud), "Failed" (loud), "No statement"
  (for a no-statement record).
- Rows - "312 read"; under it the non-zero problem counts, e.g. "4 not
  read - 2 conflicting".
- Records - "16 matched - 3 mismatch - 2 pending - 5 on hold" (the
  records this upload checked).
- Chevron - opens the drawer.

**Drawer "What it read" (`stu-summary`)** - sentence, e.g. "312 statement
rows read from 2 files. 18 matched a record. 284 matched no record. 4 could
not be read. 3 are total or note lines. 2 conflict. 1 repeats another
row." Then the record line: "Records checked: 16 matched, 3 mismatch, 2
pending, 5 on hold."

**Row filter (`stu-filter`)** - segments, in this order, each with its
count; a segment with 0 is shown greyed and still selectable:
- "Could not be read" - a value in the row could not be read, or its
  insurer is not in the master.
- "Conflicting" - rows that cannot be paired to one record.
- "Repeated" - an exact repeat of another row of this upload.
- "No record matched" - read fine, but no priced record of the month has
  this policy.
- "Total or note line" - no policy number.
- "Matched" - paired with a record.
- "All".
The drawer opens on "Could not be read" when it has rows; else
"Conflicting"; else "Repeated"; else "No record matched"; else "All".

**Rows table (`stu-rows`)** - columns:
- Row - the row number in the file.
- File - shown only for a several-file upload: which file the row came
  from.
- Policy number - as read; a dash + "blank" when empty.
- Insurer - the master name it resolved to; or the name as written + "not
  in the master" (loud) when it did not resolve.
- Premium - as read, full rupees with 2 decimals; a dash + "not in file"
  when blank.
- Commission - as read, same rule.
- Result - chip, word + icon + shape, one per filter segment.
- Reason - the plain sentence for the row (exact wording below).
- For a Matched row only: a link "Open record" (`stu-open-record`) that
  opens the existing record drawer for that policy.

**Reason wording (exact; `<...>` is filled from the row):**
- Could not be read, a value: "The premium in this row ('N/A') could not
  be read as an amount." / "The commission in this row ('12,4O0') could
  not be read as an amount." / "The premium (12,34,56,78,90,123.00) is
  larger than any real policy - check the column."
- Could not be read, insurer: "The insurer 'Chola MS' is not in the
  insurer master. Add it, or map this spelling to an insurer, then upload
  again."
- Conflicting, several rows: "Rows 12 and 47 both name policy <no> with
  different amounts, so neither can be used. The record is held until the
  statement is corrected." In a several-file upload each row number
  carries its file: "Row 12 of BAGIC_Sep_wk1.xlsx and row 47 of
  BAGIC_Sep_wk2.xlsx ..." (the same for "Repeated").
- Conflicting, several records: "More than one Concord record this month
  has policy number <no> (a renewal reusing the number, for example), so
  this row cannot be paired. Those records are held until it is
  resolved."
- Repeated: "The same as row <n> of this upload - counted once."
- No record matched: "No priced record for September 2026 has policy
  <no> with <insurer>. Either the policy is not in Concord for this
  month, or its commission is held before reconciliation."
- Total or note line: "No policy number - read as a total or note line.
  Not used."
- Matched: "Paired with policy <no>." When the record's check failed,
  add: "The record's check found a difference - see the record."

**No-statement record drawer** - instead of the rows: "No statement was
received from Universal Sompo General Insurance for September 2026.
Recorded by Asha Kulkarni on 24 Oct 2026: 'chased the insurer on 20 Oct,
no reply'. 7 records were put on hold; 2 have since been released by
Finance."

## 6. Every screen state

Render each as its own labelled section, in light and in dark:

1. **List loading** - skeleton header and four rows.
2. **List empty** - "No statement uploaded for September 2026 yet. Upload
   an insurer's statement above; each upload is listed here with what it
   read."
3. **List populated** - the rows of section 7.
4. **List error** - "Could not load the month's statement uploads", with
   the reason.
5. **Drawer loading** - header from the list row, skeleton for the rest.
6. **Drawer: reconciled, some rows need a look** - the Bajaj Allianz
   sample, opened on "Could not be read".
7. **Drawer: nothing read** (loud notice) - the 679-row sample: "No row of
   this upload could be read: every row has no policy number. Check that
   these are the right insurer's files and the right layout. Records were
   still checked, so 14 holds were carried again." Filter on "Total or note
   line".
8. **Drawer: failed** (loud notice) - the server's sentence verbatim, e.g.
   "Failed: 2 of 2 file(s) do not fit layout 'ICICI Lombard statement' -
   upload one insurer at a time, under that insurer's layout. ..." and
   "Nothing was reconciled by this upload."
9. **Drawer: every row used** - "All 31 rows were used: 28 matched a
   record, 3 are total lines." Filter on "All".
10. **Drawer: filtered-empty** - "No conflicting rows in this upload."
11. **Drawer: search-empty** - "No row has a policy number containing
    '5190'." with a "Clear search" button.
12. **Drawer: no-statement record** - the sentence of section 5, no
    table.
13. **Drawer error** - "Could not load this upload", with the reason and
    "Try again".
14. **Large upload** - 679 rows: the table shows the first 100 with "Show
    100 more (579 left)"; the counts stay whole.

## 7. Data shapes + realistic synthetic sample content

Real cardinalities (from the ledger, not invented): in July, 11 uploads read
2,547 statement rows and checked 45 records, so most rows of a real
statement match no record; ten July files held 31 total or note lines
between them; in September one wrong upload ran to 679 rows; three
insurers send two or three files a month. Insurer names are real public
company names; every row, number, date and person below is synthetic.

List (September 2026, newest first):

| Upload | Insurer | Uploaded | Result | Rows | Records |
|--------|---------|----------|--------|------|---------|
| No statement received - Universal Sompo General Insurance | Universal Sompo | 24 Oct 11:05, Asha Kulkarni | No statement | - none | 7 pending - 7 on hold |
| BAGIC_Sep_wk1.xlsx, BAGIC_Sep_wk2.xlsx | Bajaj Allianz | 21 Oct 16:42, Asha Kulkarni | Some rows not read | 312 read - 4 not read - 2 conflicting - 1 repeated | 16 matched - 3 mismatch - 2 pending - 5 on hold |
| 14 files (ICICI_Sep.csv, HDFC_Sep.xls, ...) | - none read | 21 Oct 15:10, Asha Kulkarni | Nothing read | 679 read - 679 no policy number | 14 on hold (carried) |
| Care_Sep_2026.xlsx | Care Health | 20 Oct 12:30, Ravi Iyer | Reconciled | 31 read - 3 total lines | 28 matched |
| HDFC_Sep_A.xls, HDFC_Sep_B.xls | - none read | 20 Oct 12:02, Ravi Iyer | Failed | - none | - none |

Drawer sample rows (Bajaj Allianz):

| Row | File | Policy number | Insurer | Premium | Commission | Result | Reason |
|-----|------|---------------|---------|---------|------------|--------|--------|
| 8 | BAGIC_Sep_wk1.xlsx | OG-27-1901-8411-00000123 | Bajaj Allianz | N/A | 1,240.00 | Could not be read | The premium in this row ('N/A') could not be read as an amount. |
| 15 | BAGIC_Sep_wk1.xlsx | OG-27-1901-8411-00000207 | Chola MS (not in the master) | 18,450.00 | 2,214.00 | Could not be read | The insurer 'Chola MS' is not in the insurer master. ... |
| 12 | BAGIC_Sep_wk1.xlsx | OG-27-1901-8411-00000311 | Bajaj Allianz | 24,800.00 | 2,976.00 | Conflicting | Rows 12 and 47 both name policy OG-27-1901-8411-00000311 with different amounts ... |
| 47 | BAGIC_Sep_wk2.xlsx | OG-27-1901-8411-00000311 | Bajaj Allianz | 24,800.00 | 3,120.00 | Conflicting | (same) |
| 61 | BAGIC_Sep_wk2.xlsx | OG-27-1901-8411-00000402 | Bajaj Allianz | 9,210.00 | 1,105.20 | Repeated | The same as row 33 of this upload - counted once. |
| 90 | BAGIC_Sep_wk2.xlsx | OG-27-1901-8411-00000555 | Bajaj Allianz | 15,600.00 | 1,872.00 | No record matched | No priced record for September 2026 has policy ... |
| 130 | BAGIC_Sep_wk2.xlsx | - blank | - | 4,12,330.00 | 49,479.60 | Total or note line | No policy number - read as a total or note line. Not used. |
| 21 | BAGIC_Sep_wk1.xlsx | OG-27-1901-8411-00000150 | Bajaj Allianz | 31,250.00 | 3,750.00 | Matched | Paired with policy OG-27-1901-8411-00000150. |

Policy numbers run to about 30 characters; file names to about 60. Show
amounts in en-IN grouping with 2 decimals. A value that is absent is a dash
with its reason, never 0.00.

## 8. Interactions / behavior

- Changing the month in the top bar reloads the list for that month and
  closes the drawer.
- A list row opens the drawer (click, or Enter on a focused row); Escape
  or the close control closes it and returns focus to the row.
- The filter and the search narrow the table only; the counts stay whole.
- "Open record" opens the existing record drawer over this one; closing it
  returns to the upload drawer.
- After a new upload, a no-statement record or a withdrawal, the list
  reloads and the new upload is first.
- Nothing in this region writes.

## 9. Validation & error rules

This region writes nothing. Its errors are load errors (list, drawer), each
shown in its region with the server's reason; the rest of the screen keeps
working. The reasons in the table are the server's own verdicts; the
screen never decides a row's result.

## 10. Accessibility notes

WCAG AA contrast in both themes. Every result chip is word + icon + shape,
never colour alone; the loud states ("Nothing read", "Some rows not read",
"Failed", "Could not be read", "Conflicting") use the hold/mismatch cue and
the redundant icon. The list and the rows table are keyboard-navigable
tables with headers; the drawer traps focus and returns it on close; the
segmented filter is a radio group; the "Show 100 more" control announces the
new row count. No motion is needed to read a state; respect reduced motion.

## 11. Explicit non-goals / do-NOTs

- No editing of a row, and no re-reading a single row: a wrong statement is
  fixed by uploading the right file again for the same month.
- No download of the rows. OPTIONAL/FUTURE ("Download these rows as
  Excel") - draw nothing for it.
- Do not show money totals of a statement; the rows show what the file
  says, row by row.
- Do not invent a result beyond the six named.
- Do not merge this list with the reconciliation table: the table is
  records (our side), this is statement rows (the insurer's side).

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

EXISTS:
- List: `GET /api/recon/runs/?cycle=YYYY-MM` - `ReconciliationRunSerializer`
  (`id, cycle_month, status, original_filename, notes, mis_counts,
  item_counts, created_at`).
- Rows: `GET /api/recon/runs/<id>/` - `ReconciliationRunDetailSerializer`
  adds `mis_rows` (`InsurerMisRowSerializer`: `source_row_number, status,
  reason, policy_no, insurer_raw, resolved_insurer, insurer_premium,
  incoming_commission, match_key, matched_policy_no`) and `items` (each
  with `policy_no` and `commission_record`: "Open record" finds the record
  by the row's `matched_policy_no` - not by `insurer_mis_row`, which names
  only the first of several summed postings). `api.getReconRun` in
  `frontend/src/api/client.ts` already calls it.
- Statuses: `InsurerMisRowStatus` (MATCHED / UNMATCHED / AMBIGUOUS / ERROR
  / DUPLICATE). The filter splits ERROR in two by `reason ==
  recon.NO_POLICY_REASON` - the split `recon.mis_error_split` already
  makes for the import line.

TO ADD (small, read-only; no seam):
1. On the run serializer: `uploaded_by` (username), `insurers` (distinct
   `resolved_insurer` names of its rows), `kind` (statement /
   no-statement - today a no-statement record is known only by its
   filename, `recon.NO_STATEMENT_FILENAME`, and by having no rows).
2. On the row serializer: `source_file` from `raw['_source_file']` (the
   multi-file upload stamps it; the field is not serialized today).
3. Reasons written at the source, in plain words, in `recon.py`: UNMATCHED
   and AMBIGUOUS rows are stored with an EMPTY reason today, and the
   AMBIGUOUS branch (several rows vs several records) is known only to the
   server; ERROR and DUPLICATE reasons say "MIS row", "policy_no" and
   "Unparseable". Rewording them changes stored text only - no figure, no
   match - but tests assert some of the strings, so it is its own small
   change with its tests.
4. Result chip on the list is derived from the counts the run already
   carries: Failed = status FAILED; Nothing read = every row ERROR; Some
   rows not read = any ERROR other than no-policy-number, or any AMBIGUOUS.
5. The detail returns every row at once (679 rows is about 200 KB); the
   table pages them on the client. Paginate the route only if a statement
   passes about 5,000 rows.
