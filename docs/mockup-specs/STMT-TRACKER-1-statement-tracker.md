# STMT-TRACKER-1 - Statements by insurer: which statements are in, month by month

> **STATUS: SIGNED OFF AND BUILT (s114 follow-on 3, 2026-10-26).** Tanish
> signed off the Claude Design export (`frontend/design-reference/prototypes/`,
> untracked) and the build followed; see the WORKLOG entry of that label.
> The text below is the spec as signed off.
>
> **Source:** Pooja, mail 2026-10-21 ("a month-wise status tracker for all
> pending insurer statements ... update the status once they are
> received") and mail 2026-10-24 item 4 ("insurer-wise status buttons ...
> Statements Uploaded / Statements Pending ... tracked month-wise for each
> insurer"). `correspondence/2026-10-21-pooja-mail-september-statement-errors-RAW.md`,
> `correspondence/2026-10-24-pooja-mail-features-post-testing-RAW.md`.
>
> **Reading taken (no client question):** "Uploaded" is set by the upload
> itself, not by a button. Her "update the status once they are received"
> is met by uploading the statement. A manual "received, not yet uploaded"
> mark would need new data and is left out (section 11).
>
> **What Concord can work out today vs what needs new data:** the build
> notes at the foot. In short - Uploaded, Pending and "no statement
> recorded" are all derivable from data that exists; the cell cannot name
> the layout an upload used, or an upload that read nothing, without one
> new field on the upload.

## 1. Context / Goal

This is a mockup request. You cannot see the codebase; everything you need
is in this document.

Concord pays insurance partners a referral fee each month, and checks each
payout against the commission statement the insurer sends for that month.
About a dozen insurers send a statement each month, some as one file, some
as two or three. Today nobody can see in one place which insurers'
statements for a month are in and which are still awaited.

This region shows it: one row per insurer, one column per month, each cell
**Uploaded** or **Pending**.

Goal: at the start of a month an Operations user opens Reconciliation, sees
in one look which of last month's statements are still pending, and from a
pending cell goes straight to uploading it.

## 2. Users + roles

- **Operations, Finance, Admin** - see the tracker; a Pending cell of the
  month chosen in the top bar offers "Upload statement", which opens the
  existing import panel on the same screen with that insurer's layout
  already picked. The upload itself is the existing import; nothing new is
  written by the tracker.
- **Viewer** - sees the tracker; no "Upload statement" link (the import
  panel is view only for them).
- Partners never see this screen.

## 3. Placement

The existing **Reconciliation** screen (left rail "Reconcile", route
`/reconcile`). A new region **"Statements by insurer"** directly under the
page header, above the existing "Import insurer MIS" panel.

The rest of the screen, for context (render it collapsed or as grey
placeholders below the tracker, not in detail): the import panel; a panel
"Not checked against a statement" (insurers whose records have no statement
behind them, with a "Record no statement" act); a list of the month's
statement uploads (a separate spec, STMT-ROWS-VIEW-1); the reconciliation
table; the payout holds queue.

The screen follows the month chosen in the top bar ("October 2026"). The
tracker shows that month as its last column and highlights it.

## 4. Layout regions & hierarchy

Top to bottom inside the region:

1. **Region header** - title "Statements by insurer"; one line under it:
   "Uploaded means at least one statement for the month was read. Pending
   means the insurer has policies that month and no statement is in yet."
2. **Summary line for the chosen month** - e.g. "September 2026: 8
   uploaded, 3 pending, 1 of them recorded as no statement."
3. **The grid** (primary) - rows are insurers, columns are months. The
   insurer column is frozen on the left; the chosen month is the last
   column and carries a subtle highlight band. At most six month columns
   show at once, ending at the chosen month; older months scroll in from
   the left.
4. **Legend** - one line: each chip with its word, icon and shape.
5. **Cell detail popover** (like the app's other small popovers) - opens
   when a cell is clicked or focused + Enter: the facts behind the cell and
   its links.

On a phone width the grid becomes a list for the chosen month only: one row
per insurer with its chip, and a "Earlier months" control to step back.

## 5. Element-by-element inventory

**Grid rows (`trk-row-<insurer id>`)** - every insurer with a policy, a
statement or an active layout in any month shown, sorted by name. An
insurer with none of these is left out, and one line under the grid says
how many ("13 other insurers in the master had no policy and no statement
in these months").
- Insurer - the master's name (up to about 40 characters, e.g. "Universal
  Sompo General Insurance"); wraps to two lines, never truncates silently.
- One cell per month.

**Cell (`trk-cell-<insurer id>-<YYYY-MM>`)** - exactly one of:
- **Uploaded** - chip: check icon + "Uploaded" + rounded shape. Under it,
  small: "2 files - 21 Oct" (file count and the date of the latest
  upload).
- **Pending** - chip: clock icon + "Pending" + square shape, the loud
  status colour. Under it, small: "14 policies" (the insurer's policies in
  that month).
- **Pending - no statement recorded** - the same Pending chip, and under it
  "No statement recorded - 24 Oct". It is still Pending: the statement has
  not come; someone recorded that it is not expected for now.
- **No business** - a dash and "no policy" in muted text. No chip. The
  insurer had no policy that month and sent nothing, so nothing is
  awaited.
- **Not known yet** - a dash and "policy file not consolidated" in muted
  text, for an insurer with no statement in a month whose policy file has
  not been consolidated. (Concord knows which insurers to expect only from
  consolidated policies.)

**Column header (`trk-month-<YYYY-MM>`)** - "Sep 2026"; under it, small,
the month's count "8 of 11 in". When the month's policy file is not
consolidated, the header carries a warning glyph + "Policy file not
consolidated" and the count reads "pending not known".

**Cell detail popover (`trk-pop`)**
- Uploaded: "Bajaj Allianz - September 2026. 2 statement files read, last
  on 21 Oct 2026 by Asha Kulkarni. 312 rows read, 18 matched a record."
  Link "Open the upload" (opens that upload's rows - the
  STMT-ROWS-VIEW-1 drawer; render it as a link only).
- Pending: "Go Digit General Insurance - September 2026. 9 policies, no
  statement uploaded yet." Button "Upload statement" (`trk-upload`) - only
  for the chosen month and only for Operations / Finance / Admin; it
  scrolls to the import panel with the Go Digit layout picked. When the
  insurer has no layout: no button; the line "No statement layout for this
  insurer yet - set one up under MIS Mappings before uploading."
- Pending - no statement recorded: "Universal Sompo General Insurance -
  September 2026. No statement recorded on 24 Oct 2026 by Asha Kulkarni:
  'chased the insurer on 20 Oct, no reply'. 7 records on hold until it
  comes or Finance releases them." Plus "Upload statement"
  as above - uploading the statement later replaces the no-statement
  result.
- No business / Not known yet: the sentence of the cell, no action.

## 6. Every screen state

Render each as its own labelled section, in light and in dark:

1. **Loading** - skeleton header line, summary line and eight grid rows.
2. **Populated** - the grid of section 7, September 2026 chosen.
3. **Chosen month just opened** - October 2026 chosen: the last column is
   mostly Pending (statements usually come in the following month); the
   summary reads "October 2026: 0 uploaded, 11 pending."
4. **Policy file not consolidated** - September chosen on an instance
   where September's policy file is uploaded but not consolidated: the
   column header warns, insurers with an upload show Uploaded, the rest
   show "Not known yet". The summary reads "September 2026: 4 uploaded;
   pending not known - the September policy file is not consolidated yet."
5. **Nothing yet** - no policy file and no statement for any month shown:
   "No policies or statements yet. The tracker fills in once a month's
   policy file is consolidated or a statement is uploaded."
6. **Cell popover: Uploaded.**
7. **Cell popover: Pending, with "Upload statement".**
8. **Cell popover: Pending, insurer has no layout** - no button, the
   layout line.
9. **Cell popover: Pending - no statement recorded.**
10. **Role-locked (Viewer)** - the Pending popover without the button.
11. **Error** - "Could not load the statement tracker", with the reason;
    the rest of the screen still works.
12. **Phone width** - the single-month list.

## 7. Data shapes + realistic synthetic sample content

Real cardinalities (from the ledger, not invented): about 25 insurers in the
master; in July 11 insurers sent statements and 4 were recorded as no
statement; three insurers send more than one file a month (two, two and
three weekly); in September 14 files of 12 insurers came in, and 5 insurers
had no layout. Concord's data starts in July 2026, so with September
chosen the grid has 3 month columns; it grows by one column a month, and at
most six show at once. Insurer names below are
real public company names; every count, date and person is synthetic.

Per cell the server sends: insurer id and name; month; state (UPLOADED /
PENDING / NONE / UNKNOWN); policies in the month (a number, or null when
the policy file is not consolidated); statement files read; rows read;
rows matched; latest upload date and who; whether a no-statement record
exists (date, who, note, records held); whether the insurer has an active
layout.

| Insurer | Jul 2026 | Aug 2026 | Sep 2026 (chosen) |
|---------|----------|----------|-------------------|
| Bajaj Allianz General Insurance | Pending - no statement recorded (12 Aug) | Uploaded - 1 file, 18 Sep | Uploaded - 2 files, 21 Oct |
| Care Health Insurance | Uploaded - 1 file, 9 Aug | Uploaded - 1 file, 11 Sep | Uploaded - 1 file, 20 Oct |
| Go Digit General Insurance | Uploaded - 1 file, 9 Aug | Uploaded - 1 file, 12 Sep | Pending - 9 policies |
| HDFC ERGO General Insurance | Uploaded - 2 files, 10 Aug | Uploaded - 2 files, 12 Sep | Uploaded - 2 files, 21 Oct |
| ICICI Lombard General Insurance | Uploaded - 2 files, 8 Aug | Uploaded - 2 files, 12 Sep | Uploaded - 2 files, 22 Oct |
| IFFCO Tokio General Insurance | - no policy | Pending - 2 policies | - no policy |
| Magma General Insurance | Uploaded - 1 file, 9 Aug | - no policy | Uploaded - 1 file, 21 Oct |
| Niva Bupa Health Insurance | Uploaded - 1 file, 8 Aug | Uploaded - 1 file, 11 Sep | Uploaded - 1 file, 20 Oct |
| Royal Sundaram General Insurance | Uploaded - 3 files, 10 Aug | Uploaded - 3 files, 13 Sep | Pending - 21 policies |
| Tata AIG General Insurance | Uploaded - 1 file, 9 Aug | Uploaded - 1 file, 12 Sep | Uploaded - 1 file, 21 Oct |
| Universal Sompo General Insurance | Pending - no statement recorded (12 Aug) | Pending - 1 policy | Pending - no statement recorded (24 Oct) |
| Zuno General Insurance | Pending - no statement recorded (12 Aug) | Uploaded - 1 file, 15 Sep | Uploaded - 1 file, 21 Oct |

Summary for September in this sample: "September 2026: 8 uploaded, 3
pending, 1 of them recorded as no statement." Column counts: Jul "8 of 11
in", Aug "9 of 11 in", Sep "8 of 11 in". Line under the grid: "13 other
insurers in the master had no policy and no statement in these months."

A value that is absent is a dash with its reason, never a 0.

## 8. Interactions / behavior

- Changing the month in the top bar moves the last column to that month.
- A cell opens its popover on click, or on focus + Enter; Escape closes it.
- "Upload statement" scrolls to the import panel, picks the insurer's
  layout and focuses the file picker. It uploads nothing by itself.
- "Open the upload" opens the statement-upload drawer of the latest upload
  that read rows for that insurer and month.
- After an upload, a no-statement record or a withdrawal elsewhere on the
  screen, the tracker reloads.
- The tracker never changes a status by itself and has no status button.
  A cell turns Uploaded only when a statement for that insurer and month
  has been read.

## 9. Validation & error rules

The tracker writes nothing, so there is nothing to validate. Its errors:
- The tracker fails to load: the region shows the error state with the
  server's reason; the rest of Reconciliation still loads.
- "Upload statement" for an insurer whose layout was archived since the
  page loaded: the import panel says "That layout is no longer active -
  pick another." (the existing import refusal).

## 10. Accessibility notes

WCAG AA contrast in both themes. Every status is word + icon + shape, never
colour alone ("Uploaded" rounded with a check; "Pending" square with a
clock). The grid is a table with row and column headers; arrow keys move
between cells, Enter opens the popover, Escape closes it and returns focus
to the cell. The highlight band on the chosen month is also stated in the
column header text ("chosen month"). No motion is needed to read a state;
respect reduced motion.

## 11. Explicit non-goals / do-NOTs

- No manual status button. Pooja's "update the status once they are
  received" is met by the upload. A "received, not yet uploaded" mark is
  OPTIONAL/FUTURE (it needs a new stored status per insurer and month,
  with who and when) - do not draw it.
- Do not show a status for an insurer that is not in the insurer master
  (Concord cannot read its statement until it is added). OPTIONAL/FUTURE.
- Do not count how many files an insurer "should" send: Concord does not
  know. Uploaded means at least one statement was read.
- No figures of money in the tracker. Rows read and rows matched are the
  only counts.
- Do not invent a third status beyond Uploaded and Pending; "no statement
  recorded" is a line under Pending, not a status of its own.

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

DERIVABLE TODAY (read-only, no new data):
- **Uploaded** = `recon.statement_run_for(month, insurer)` is not None: a
  RECONCILED `ReconciliationRun` of the month with at least one
  `InsurerMisRow` whose `resolved_insurer` is the insurer. Files = the
  run's `original_filename` split on "; " (the multi-file upload joins
  them so), summed over the month's such runs; rows read / matched =
  `mis_counts` of those runs, filtered to the insurer.
- **Pending** = the insurer has consolidated policies for the month
  (`Policy.ingestion_batch.cycle_month` = month, `insurer_ref` = insurer)
  and is not Uploaded.
- **No statement recorded** = a RECONCILED run of the month with no MIS
  rows whose `original_filename` is `recon.NO_STATEMENT_FILENAME %
  insurer.canonical_name`, its `uploaded_by`, `created_at`, `notes`, and
  its items (records held / released). This is the same act the existing
  "Not checked against a statement" panel records
  (`recon.record_no_statement`, D-74). The filename match breaks if the
  insurer is renamed after recording - the run's items (each record's
  `policy.insurer_ref`) are the rename-proof fallback.
- **Not known yet** = the month has an `IngestionBatch` that is not
  CONSOLIDATED and no consolidated policy.
- **Has a layout** = an active `MisColumnMapping` pinning the insurer
  (the "Upload statement" pre-pick).
- `recon.uncovered_by_insurer(month)` is per-record coverage, not per
  insurer-month status; it stays the "Not checked against a statement"
  panel's source and is not this grid's.

NEEDS NEW DATA (not in this mockup's states, or approximated):
- **The layout an upload used.** `ReconciliationRun` stores no mapping and
  no insurer. An upload that read nothing (hosted run 203: 679 rows, every
  one "no policy number", under ICICI Lombard's layout) therefore belongs
  to no insurer and shows nowhere in the grid. A `mapping` FK + name
  snapshot on the run would let the cell say "1 upload, nothing read".
- **Who uploaded** is on the run (`uploaded_by`) but not in any serializer.
- **A manual "received" mark** - new model, out of scope (section 11).

TO BUILD: `GET /api/recon/statement-tracker/?month=YYYY-MM&months=6` ->
`{months: [...], insurers: [{id, name, has_layout, cells: [...]}],
can_upload}`, computed in one service in `recon.py` (read-only, no seam).
The month's `can_upload` is `recon.can_upload_mis`, never a client role
list. The cell states are a new choice set: add them to
`docs/PROPAGATION_MAP.md` when built.
