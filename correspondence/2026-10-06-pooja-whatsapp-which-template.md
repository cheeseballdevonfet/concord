# RECEIVED 2026-10-06 - Pooja, WhatsApp: "which template ?" (Upload closure data)

Shared in chat by Tanish on 2026-10-06 as a screenshot of the hosted
Closure screen plus her question.

**The screenshot (transcribed).** Panel "Upload closure data" - "Bring July
2026's business into staging. Every row is validated, resolved against
the ... duplicated - anything broken or ambiguous is surfaced with a fix,
never guessed." Field "Source template", showing "Client closure export
(25-Aug 2026 July ..." selected. Help text: "The template maps the file's
column headers to policy fields - mappings are versioned data, not code.
Layouts and their columns".

**Her question, verbatim:** "which template ?"

**Tanish's reply, his own send (as told in chat):** "whichever is latest
provided by you".

Asks nothing of us that a client answer settles, answers nothing - no
`CLIENT_ANSWER_INDEX` row.

## The exact answer (read 2026-10-06 off hosted's proven backup of 2026-10-05 22:12)

Hosted has five templates. Two are for her closure file:

| Template | Sheet it reads | Partner column | Used so far |
|---|---|---|---|
| `Client closure export (25-Aug 2026 July book)` | `Sheet1` | `Partner Name Cleaned` | every real July load (batches 13, 18, 20) |
| `Client closure export (July 2026 headers)` | `Master Final Sheet` | `Partner Name` | one test file (batch 11) |

Both map the same 29 columns otherwise, including the five motor columns
that start with the September data (Vehicle Age, GVW, Vehicle Zone, Total
Passengers, Vehicle CC - D-58).

So: **`Client closure export (25-Aug 2026 July book)`**, the one already
selected, for a file laid out like the one she sent on 25-Aug. The older
template only if her file has the sheet `Master Final Sheet` and a plain
`Partner Name` column.

Two things she should know:
- The month shown at the top of the screen is the month the file loads
  into (`cycle_month` on the upload). The screenshot shows July 2026;
  July is already loaded.
- An upload only stages. A file that does not fit the template is refused
  with the reason and nothing is loaded.

## Suggested line back to her (NOT SENT - Tanish's to send)

Use "Client closure export (25-Aug 2026 July book)" - it is already
selected. It fits a file laid out like the one you sent on 25-Aug (sheet
named Sheet1, with the "Partner Name Cleaned" column). Before uploading,
set the month at the top of the screen to the month of the file. If the
file does not fit, Concord says why and loads nothing.
