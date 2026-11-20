# Concord - User Guide

For the people who use Concord every month: Operations (Pooja, Rashi),
Finance (Deepak and the finance login) and Admin. No technical knowledge
needed. It says what to do with the data you have, what to press, what
happens when you press it, and what to do when something is missing or
does not match.

How to read it:

- **Part 1** - before you start: your role, the month picker, the words.
- **Part 2** - the month, step by step, and who does each step.
- **Part 3** - something is wrong: the problem, and what to press.
- **Part 4** - every screen and every button, in plain words.
- **Part 5** - the short videos, one per task.

Written 2026-10-26 against Concord as it runs on that date. When a
screen changes, this guide changes with it.

---

## Part 1. Before you start

### 1.1 Your role

Every login has one role. Concord shows you only the buttons your role
may press, and checks again when you press them.

| Role | Who | What you do in Concord |
|---|---|---|
| Operations | Pooja, Rashi | Load the month's policy file and the insurer statements, fix unknown names, send records for approval, give the first two sign-offs, raise adjustments, record cancellations |
| Finance | Deepak, the finance login | Run the calculation, clear holds, release mismatches, give the last two sign-offs, make the payout documents, record payments, change rates and settings |
| Admin | Tanish | Everything above, plus users and roles |
| Viewer | anyone who only needs to look | Reads the screens; changes nothing |
| Partner | a partner's own login | Sees only the partner portal: its own payouts, and requests to you |

Two rules apply to everyone:

- **Two different people.** The same person cannot sign two approval
  steps in a row. Admin too.
- **Concord never sends anything and never moves money.** It makes the
  files. You download them, send them, and pay from the bank. Then you
  record the payment in Concord.

### 1.2 Check the month first

The month picker is in the top bar, on every screen. Business Closure,
Master Payout, Reconciliation, Reports, Invoices and the Ledger all show
the month picked there.

**Before you upload or read anything, pick the month.** Concord opens
on July 2026 every time you log in or reload the page. A September file
loaded under August goes into August's figures. (Concord holds rows dated
after the chosen month and says so, but check anyway.)

### 1.3 The words Concord uses

| Word | Means |
|---|---|
| Policy file | The month's closure Excel: one row per policy, with partner, insurer and premium |
| Statement | An insurer's commission statement for the month (what the insurer paid us) |
| Layout | How Concord reads one kind of file: which sheet, which row has the headings, which column is what |
| Batch / upload | One policy file as loaded; its rows wait on Business Closure until consolidated |
| Valid / Error / Held / Duplicate | What happened to each row of a policy file (2.1) |
| Re-check batch | Read the waiting rows again after you fixed a name - no new upload |
| Consolidate | Turn the Valid rows into policies of the month. Before this, nothing can be calculated |
| Calculation | Concord works out each policy's payout from the rate grid, or holds it with a reason |
| On Hold | A record Concord will not price or pay yet. The reason is always on the record |
| Mismatch | The insurer's statement does not agree with our record |
| Sign-off | One of the four approval steps |
| Payout advice | The document the partner receives for the month (not a tax invoice) |
| Partner MIS | The list of the partner's policies behind the payout |
| Adjustment | Money for a partner with no policy behind it: a reward, a correction |
| Recovery | Money paid on a policy later cancelled, taken back from the next payout |
| In-house | BeyondSure's own business (Tirupati and its spellings). Never paid |

---

## Part 2. The month, step by step

Do the steps in this order. Each step says who does it, where, what to
press, and how you know it is done.

### Step 1. Upload the policy file - Operations

**Where:** Business Closure.

1. Pick the month in the top bar.
2. In the upload panel, choose the layout that matches the file (for the
   monthly closure export, the client closure export layout) and choose
   the file. Upload it as it arrived - do not retype it.
3. Concord reads every row and gives it one of four results:

| Result | Means | What you do |
|---|---|---|
| Valid | Ready | Nothing |
| Duplicate | Already in Concord, same values | Nothing - it is skipped |
| Held | Waiting on something (usually a name Concord does not know) | Step 2 |
| Error | A value is missing or unreadable | Step 3 |
| In-house | Tirupati or another in-house spelling | Nothing - never paid |

**Done when:** the batch shows its counts, and every Held or Error row
has its reason on the screen.

### Step 2. Fix the names Concord does not know - Operations

**Where:** Business Closure, the box "rows are waiting on names the
masters do not recognise".

For each name in the box:

- **A partner Concord already has, spelled differently** - press
  **Map to existing** and pick the partner. Concord remembers the
  spelling from then on.
- **A partner that is truly new** - press **Create partner**. Fill its
  type, GST and TDS (nothing is filled in for you). A spelling like
  "Hoog Software Private Limited (HOOG)" is split for you: the name, and
  the code HOOG. If the name looks like a partner already in Concord,
  Concord says so - then use Map to existing instead.
- **An insurer** - the same: Map to existing, or Add as new insurer.
- **Tirupati and the other in-house names** - nothing. They show as
  In-house and are never paid. Concord refuses to map them.

Then press **Re-check batch**. Rows whose names are now known turn Valid.
This works even after the batch was consolidated.

**Done when:** the names box is gone, or only names you have decided to
leave remain.

### Step 3. Fix the Error rows - Operations

Error rows are fixed in Excel, not in Concord. The reason says which cell
(for example "no policy number", "31-09-2026 is not a date", "policy
number stored as a long number"). Correct those rows, save them as a new
file, and upload that file under the same month. Rows already in Concord
come back as Duplicate and are skipped.

### Step 4. Consolidate - Operations

Press **Consolidate N valid rows**. The Valid rows become the month's
policies. Held rows stay behind and can be consolidated later (Re-check,
then Consolidate again).

**Done when:** the batch says Consolidated. **Nothing can be calculated
before this.**

Loaded the wrong file? Press **Withdraw this upload** with the reason. The
person who uploaded it, or Finance, can do this - only while nothing has
been calculated on it.

### Step 5. Run the calculation - Finance

**Where:** Master Payout.

Press **Run calculation**. Every policy of the month is priced from the
rate grid, or put **On Hold** with its reason. You can run it as often as
you like; it never changes a record that is already approved, in the
approval chain, in a payout, or matched to a statement.

### Step 6. Clear the holds - Finance

On Master Payout, open each record **On Hold**. The reason is at the top
of the drawer. Part 3 lists every reason and what to press. Fix the cause,
then **Run calculation** again - that is what prices the record.

### Step 7. Upload the insurer statements - Operations

**Where:** Reconciliation.

1. The **Statements by insurer** table shows, for each insurer and month,
   **Uploaded** or **Pending** (the insurer has policies that month and
   no statement yet).
2. Upload **one insurer at a time**, with that insurer's layout. If the
   insurer sent several files for the month, choose all of them in the
   same upload.
3. Concord checks each of that insurer's records against the statement:
   - **Matched** - the statement agrees. Nothing to do.
   - **Mismatch** - the premium differs by more than Rs 1, or the insurer
     pays us less than we pay the partner. Step 8.
   - **Not found / Pending** - no statement row for the policy. Step 8.
4. An insurer sent nothing this month? Press **Record no statement** and
   say why. Its records go on hold until Finance decides.

Uploaded the wrong file? Open it under **Statement uploads** and press
**Withdraw this upload**.

### Step 8. Mismatches and missing statements - Finance

**Where:** Reconciliation, **Pending payout holds**.

For each record, one of three:

- Our premium is wrong - **Correct premium** on the record (Master
  Payout), then Run calculation.
- The statement is wrong - get a corrected statement and upload it.
- Pay anyway - **Release**, with a note. Only Finance can. You can filter
  by partner, select all and release together.

Or leave it held until the statement comes. It stays held month to month.

### Step 9. Approvals - Operations, then Finance

1. **Operations**, on Master Payout: select the priced records (search a
   partner, Select all) and press **Send for approval**. Held records
   cannot be sent.
2. **Four sign-offs**, on Approvals, each by a different person:

| Step | Who |
|---|---|
| 1. Operations check | Operations (for example Pooja) |
| 2. Review | Operations (the other person, for example Rashi) |
| 3. Approve | Finance (for example Deepak) |
| 4. Finance release | Finance (the finance login) |

At each step: **Approve**, **Send back** (to the step before; at the
first step it goes back to the calculation), **Reject**, or **Edit
figures** (for example a different rate for one policy) with a reason.
Whoever edited a figure cannot give the final sign-off on it.

### Step 10. Payout documents - Finance

**Where:** Invoices.

1. Open the partner, press **Generate documents**. Concord builds the
   payout advice and the partner MIS from the approved records. It takes
   off open recoveries, adds released adjustments, and holds half of a
   renewal-only month (the renewal rule, 4.8a).
2. **Preview** them. Check.
3. Press **Stage for send** - it marks them ready. It is refused until
   every record has all four sign-offs.
4. **Download** and send them yourself. Concord sends nothing.

Wrong? **Withdraw from send** takes it back (until a payment is
recorded); fix, then Generate again.

### Step 11. Record the payment - Finance

**Where:** Ledger. After the bank transfer: open the partner, **Record
payment** with the amount, the bank reference and the date. A part
payment is recorded as Partial; the next transfer adds to it. Record the
TDS challan and, for GST-registered partners, the GST deposit with
**Record deposit**.

### Any time in the month

- **A policy is cancelled** - Master Payout, open it, **Record
  cancellation** with the date, where it came from and a reference. Not
  yet paid: it is held. Already paid: a recovery is opened and taken
  from the partner's next payout.
- **Money with no policy behind it** (a reward, a correction) -
  Adjustments, **New adjustment**, **Save draft**, **Submit to chain**.
  Same four sign-offs; it is paid with the next payout as its own line.
- **Renewal hold released** - Renewal holds. When a partner's fresh
  business reaches 30% (over the quarter or the year so far),
  **Release** appears for Finance.
- **A partner's details changed** - Partners: Edit payout details (type,
  GST, TDS), Edit document details (PAN, address), Edit name and code.
- **A partner created twice** - Partners, **Merge into another partner**.

### Month-end check - Finance

| Screen | Should show |
|---|---|
| Business Closure | The month's file Consolidated; only In-house and decided rows left |
| Master Payout | Nothing left Calculated that should be in approval |
| Reconciliation | No insurer Pending without a reason |
| Approvals | Nothing waiting at a step |
| Invoices | Every payable partner Staged |
| Ledger | Every staged payout Paid |

---

## Part 3. Something is wrong: what to do

### 3.1 Loading the policy file

| You see | Why | What to do |
|---|---|---|
| "Could not parse the workbook" | The file does not match the layout: wrong sheet name, heading row elsewhere, or two columns with the same heading | Pick the right layout. If the file's shape changed, propose a layout change on Business Closure, or send the file to Tanish |
| Row Error: missing policy number, product, insurer, partner or premium | The cell is blank or unreadable | Fill it in Excel, upload those rows as a new file |
| Row Error: policy number stored in Excel as a number | Policy numbers longer than 15 digits are fine as text, but stored as a number Excel keeps only 15 digits and turns the rest into zeros | Set the column to Text in Excel, put in the real number, upload that row again |
| Row Error: unreadable date (for example 31-09-2026) | Not a real date | Correct the date, upload again |
| Row Held: unresolved partner or insurer | The name is not in Concord yet | Map to existing or Create partner / insurer, then Re-check batch |
| Row shows In-house | Tirupati or an in-house spelling | Nothing. Never paid |
| Row Held: issued after the month | The policy belongs to a later month | Check the month at the top. Load those rows in their own month |
| Row Held: already in Concord on an earlier sheet | The same policy listed again | Same policy: nothing (the earlier sheet pays it). Two different policies: Finance presses **Two different policies** with a reason |
| Row Held: same policy, different values | The policy was loaded before with other figures | Check which is right; Finance corrects the premium on the record |
| Consolidate is greyed out | No Valid row | Clear names first (Step 2) |
| Re-check is not shown | No row is waiting, or the batch failed to read | Nothing to re-check |
| Wrong file loaded | | **Withdraw this upload** (uploader or Finance), before anything is calculated |

### 3.2 Partners

| You see | Why | What to do |
|---|---|---|
| Create partner warns "looks like ... already in Concord" | The firm is already there, spelled differently (Pvt Ltd / Private Limited, or with its code) | Close it and use **Map to existing** |
| "partner_code has brackets or spaces" | The code was typed as (HOOG) | Type the code alone: HOOG |
| The same firm is in Concord twice | Created twice | Partners, open the extra one, **Merge into another partner**. Refused once anything was calculated on it - then ask Tanish |
| A partner's type, GST or TDS is wrong | Entered wrongly, or changed on the portal | Partners, **Edit payout details**. Records already calculated keep the old figures until the calculation is run again; Concord says which months |
| Payout advice prints "not on record" for PAN or address | Not filled | Partners, **Edit document details** |
| A partner must not be paid for now | Business decision | Finance: **Stop payouts**, with the reason. **Restart payouts** undoes it |
| A new partner from the portal is not in Concord | Its TDS % is 0 on the portal, so it cannot be created automatically | Set TDS on the portal and tell Tanish, or **Create partner** on Business Closure |

### 3.3 Holds on Master Payout

Open the record; the reason is at the top. Then:

| Reason says | What to do |
|---|---|
| No rate grid for the month | Finance loads and activates the month's rate book (Grid loads) |
| Partner has no slab | Finance assigns the slab on Partners |
| A name does not map to a grid row | Tell Tanish - the grid needs the spelling |
| Missing date, premium or plan type | Correct the file and upload again |
| Zero net premium | Nothing due by rule: **Confirm nil**. Otherwise correct the file |
| Motor OD more than the net premium | Finance pays on it: **Pay on this OD**. Otherwise correct the file |
| Multi-year policy | Always held until Finance chooses: **Pay on premium / term** or **Pay on the full premium** |
| Same policy number under two partners | **Pay this copy** on the copy that is paid; the other stays held |
| Premium loaded wrongly | **Correct premium** with the reason, then Run calculation |
| A confirmation was wrong | **Withdraw** it on the record; it goes back on hold |
| Wrong record already in a generated payout | **Take out of payout**, correct, then Generate again |
| Cancelled policy | Expected - see "A policy is cancelled" |
| Partner marked not paid | Expected; Finance restarts payouts if it should be paid |

After any of these: **Run calculation** again.

### 3.4 Statements

| You see | Why | What to do |
|---|---|---|
| "do not fit layout ... upload one insurer at a time" | Several insurers' files in one upload, or the wrong layout | One insurer per upload, with its own layout |
| Upload refused: old Excel file "could not be read" | Old Excel files (.xls, .xlsb) upload as they are; this one is damaged or password-protected | Open it in Excel, save as .xlsx, upload again |
| Every row "Missing policy_no" | The layout does not fit this file | Wrong layout picked; or send a sample to Tanish for a new layout |
| No layout for an insurer | Not set up yet | Send one sample statement to Tanish |
| Insurer shows Pending | No statement for the month yet | Upload it when it comes, or **Record no statement** with the reason |
| Mismatch | Premium differs by more than Rs 1, or the insurer pays less than the partner's net | Correct our premium, get a corrected statement, or Finance **Release** with a note |
| One file's results replaced another's | The insurer's files were uploaded one at a time | Upload all of that insurer's files for the month together |
| Wrong statement uploaded | | Statement uploads, open it, **Withdraw this upload** (uploader or Finance); refused once anyone acted on it |

### 3.5 Approvals and payouts

| You see | Why | What to do |
|---|---|---|
| Send for approval refused | The record is held, already in the chain, or your role cannot send | Clear the hold; Operations sends |
| "role may not act at this step" | The step belongs to the other team | The right role signs |
| "segregation of duties" | You signed the step before | Someone else signs |
| "needs a second pair of eyes" | You edited the figure and are giving the final sign-off | Someone else signs |
| Approve refused on a zero payout | Nil needs to be confirmed on purpose | Check it; type ZERO-CONFIRMED in the comment only if nil is right |
| Generate refused: reconcile first | A record was never checked against a statement | Upload the statement, or Record no statement and release |
| Generate refused: no payable policy | Every policy of the partner is held | Clear the holds |
| Generate refused: renewal hold % not set | The renewal rule applies and the % is not set for the month | Finance sets it in Calculation settings |
| Stage refused | Some records are not fully signed, or figures moved since Generate | Finish the sign-offs; Generate again, then Stage |
| Payment refused | Reference or date missing, or already paid in full | Fill both; a wrong payment record is reset by Tanish |

---

## Part 4. Every screen, every button

Each screen: what it is for, who uses it, then every button. "Ops" is
Operations, "Fin" is Finance. A button your role may not press is either
not shown, or shown with the reason. Every change is recorded in the
Audit log with who, when and why.

### 4.1 Business Closure - load the month's policy file

For: bringing the month's policy file in, fixing what stops rows, and
turning the good rows into the month's policies.

**Upload panel**

| Button | What it does | Who |
|---|---|---|
| Source template | Picks the layout: which column of the file is which field | Ops, Fin, Admin |
| Drop the file / browse | Picks the .xlsx file. Any other file type is refused | Ops, Fin, Admin |
| Upload & validate | Reads every row under the month at the top and sorts it: Valid, Duplicate, Error, Held or In-house. No policies are created yet | Ops, Fin, Admin |
| Layouts and their columns | Jumps to the layouts section | Everyone |

**The batch (one per uploaded file)**

| Button | What it does | Who |
|---|---|---|
| Batch tab | Shows that file's rows. The newest is selected | Everyone |
| Map to existing... then Map spelling | Teaches Concord the file's spelling of a known partner or insurer. The rows change only after Re-check | Ops, Fin, Admin |
| Add as new insurer... then Create insurer | Creates the insurer. It has no rates yet, so its policies hold at pricing until Finance loads its grid | Ops, Fin, Admin |
| Create partner... then Create partner | Creates the partner. Type, GST and TDS are required, nothing is guessed. "Name (CODE)" is split into name and code. Warns if the name looks like a partner already in Concord. The rows still hold until Finance assigns the partner's slab (Partners) | Ops, Fin, Admin |
| Re-check batch | Reads the waiting rows again against the partner and insurer lists. Error rows are not re-read (fix them in the file). Works on a consolidated batch too | Ops, Fin, Admin |
| Two different policies... | For a row held as "listed again": records that it is really a second policy, with your reason, then re-checks. Both will be paid | Fin, Admin |
| Filter (All, Valid, Consolidated, Duplicates, Errors, Held, In-house) | Shows only those rows | Everyone |
| Consolidate N valid rows | Turns the Valid rows into the month's policies. Each row is checked once more first. Can be pressed again later for rows freed by a Re-check | Ops, Fin, Admin |
| Withdraw this upload | Removes the file, its rows and the policies it made, with your reason. Refused once anything was calculated, approved or matched on its policies | The uploader, or Fin / Admin |

**Upload layouts (when the client's file changes shape)**

| Button | What it does | Who |
|---|---|---|
| New layout | Starts a layout for a new kind of file | Ops, Fin, Admin |
| Propose a change | Starts a change to the selected layout | Ops, Fin, Admin |
| Sample file | Reads the client's real file so each field is picked from its real columns. Saves nothing | Ops, Fin, Admin |
| Dates in this file | Day first or month first - set it when the file's dates could be read both ways | Ops, Fin, Admin |
| Propose this layout / Propose this change | Saves a proposal with what would change. The layout is not changed yet | Ops, Fin, Admin |
| Apply to the layout | Puts the proposal into use for every future upload. Refused while the proposal has a blocking finding | Fin, Admin |
| Discard | Closes a proposal unapplied, with the reason | Ops, Fin, Admin |

Good to know: Re-check is offered only in the "names" box and right
after a Map or Create. A batch held only for other reasons (wrong month,
listed again) shows no Re-check.

### 4.2 Master Payout - the month's figures

For: running the calculation, reading each policy's figures or hold
reason, and sending records for approval.

**The sheet**

| Button | What it does | Who |
|---|---|---|
| All / Reconciled / On Hold / Mismatch / Pending | Shows only those records. The counts always cover the whole month | Everyone |
| Search, Product, Partner, Insurer | Narrow the sheet | Everyone |
| Run calculation | Prices every policy of the month, or holds it with its reason. Never touches a record that is approved, rejected, in approval, in a payout, or matched to a statement. Run it again after fixing anything | Fin, Admin |
| Export | Not used here (greyed). The sheet downloads from Reports, Master Payout (A1b) | - |
| A row | Opens the record: how its figure was worked out, its statement result, its history | Everyone |
| Tick boxes / Select all N visible | Selects records (only the ones you can see) | Everyone |
| Send N for approval | Sends the selected priced records to the first sign-off. Lists any it will not send and why (held, already in approval, approved, rejected) | Ops, Admin |
| Approve / Send back (with a note) | Signs or returns the selected records at whatever step each is at - the same as on Approvals | The role of that step |

**The record drawer** - only the buttons that fit the record are shown.

| Button | When it shows | What it does | Who |
|---|---|---|---|
| Review in Approvals | Record is in approval | Opens Approvals | Everyone |
| Record cancellation | Any record not already cancelled | The date, the source (insurer statement, closure sheet, partner/customer, other), a reference or note. Not yet paid: the record is held out of every payout. Already paid: a recovery is opened and taken from the partner's payout from the next month | Ops, Fin, Admin |
| Confirm nil | Held for a zero net premium | Records that nothing is due, with the reason; the next run prices it at nil. If the premium is just missing, correct the file instead | Fin, Admin |
| Pay on this OD | Motor OD above the net premium | Records that Finance pays on that OD; the next run prices it | Fin, Admin |
| Pay on premium / term | Multi-year policy | The next run pays on the premium divided by the term (filled from the file's PT; must agree) | Fin, Admin |
| Pay on the full premium | Multi-year policy | The next run pays on the full premium | Fin, Admin |
| Pay this copy | Same policy number under two partners | This copy is paid on its own premium; the other stays held | Fin, Admin |
| Withdraw (nil / OD base / multi-year base / paid copy) | A confirmation was made in error | Clears it, with the reason; the record goes back on hold | Fin, Admin |
| Correct premium | Any record the next run would recompute | Changes the net premium or OD, with the reason; the record holds until the next run | Fin, Admin |
| Take out of payout | Record is in a generated payout, not approved | Removes it from that payout, with the reason; correct it, then generate the payout again | Fin, Admin |

After any of these, **Run calculation** again - that is what prices the
record.

Good to know:
- When Correct premium or Take out of payout is not allowed (for example
  the record is approved), the drawer says why, in a note above the
  history.
- Some hold texts still mention a developer command. The buttons above do
  the same thing on screen.
- Holds with no button here (zero payout, Fire remark, personal accident
  row, missing grid or slab, unreadable plan type): fix the source - the
  grid, the partner, the settings or the file - and run again. Part 3.3
  lists them.

### 4.3 Reconciliation - insurer statements

For: checking our records against each insurer's statement. A record
that does not match, or is missing from the statement, is held until
Finance decides.

**Statements by insurer**

| Button | What it does | Who |
|---|---|---|
| A cell | Shows what came in for that insurer and month | Everyone |
| Open the upload | Opens that statement's rows (below) | Everyone |
| Upload statement (on a Pending cell) | Takes you to the import panel with the insurer's layout already chosen | Ops, Fin, Admin |

**Import insurer MIS**

| Button | What it does | Who |
|---|---|---|
| Drop / browse | Picks the statement file(s): .xlsx, .xls, .csv, .zip | Ops, Fin, Admin |
| Insurer layout | Which insurer and which columns. Pick the insurer's own layout. "Generic" reads the insurer from each row and checks only the insurers the file names | Ops, Fin, Admin |
| Sheet / header options | Override the sheet or heading row for one file | Ops, Fin, Admin |
| Reconcile | Reads the statement and checks each of that insurer's records: Matched, Mismatch or Pending. Mismatch and Pending go on hold. Writes the insurer's commission on the record; no payout figure changes | Ops, Fin, Admin |

**Not checked against a statement** (appears only when some insurer has
records and no statement)

| Button | What it does | Who |
|---|---|---|
| Record no statement, then Record and hold | Records that the insurer sent nothing, with what was done to get it. Its records go on hold; Finance releases them to pay without the statement | Ops, Fin, Admin |

**Statement uploads**

| Button | What it does | Who |
|---|---|---|
| An upload | Opens it: every statement row and what happened to it, in plain words | Everyone |
| Row filters, search | Show only some rows | Everyone |
| Open record | Opens the matched record | Everyone |
| Withdraw this upload / Withdraw record | Takes the statement (or a no-statement record) back: its rows are removed and every record it checked goes back to how it was. Refused once a hold from it was released, a record is on a payout advice, a later month checked it, or an approval followed | The uploader, or Fin / Admin |

**Reconciliation table and Pending payout holds**

| Button | What it does | Who |
|---|---|---|
| All / Matched / Mismatch / Pending, search, insurer | Show only some records | Everyone |
| A row | Opens the record (figures, statement result, history) | Everyone |
| Release -> note -> Confirm release | Clears one held record for payout despite the flag. Who, when and the note are kept | Fin, Admin |
| Tick boxes, Select all N shown, Release N | Releases several at once, one by one; any that cannot be released are named | Fin, Admin |

Good to know: after you act on a record from this screen, reload the page
to see the lists updated.

### 4.4 MIS Maps - statement layouts

For: setting up once how Concord reads each insurer's statement.

| Button | What it does | Who |
|---|---|---|
| + New mapping | Starts a layout for an insurer's statement | Ops, Fin, Admin |
| A row | Opens it to edit (or to view, for Viewer) | Everyone |
| Name, Insurer, Sheet, Header row, the four columns | Policy number is required. Pin the insurer, or map an insurer column. Premium and commission are what the statement is checked on | Ops, Fin, Admin |
| Save | Saves the layout. Past imports are not re-run | Ops, Fin, Admin |
| Archive / Restore | Turns a layout off or on. An archived layout cannot be picked at import | Ops, Fin, Admin |

### 4.5 Approvals - the four sign-offs

For: signing records off. Every record passes four steps, in order:
Operations check (Ops), Review (Ops), Approve (Fin), Finance release
(Fin). Admin may sign any step. The queue covers every month.

| Button | What it does | Who |
|---|---|---|
| A step tab | Shows that step's queue, with how many are yours | Everyone |
| Review | Opens the record: full calculation, history | Everyone |
| Tick boxes, Approve N, Send back N | Signs or returns several at once (a note is needed to send back) | That step's role |
| Approve | Moves the record to the next step. At Finance release it is approved and ready to pay; later runs never change it | That step's role, not the person who signed the step before |
| Send back | Returns it one step, with a reason. At the first step it is "Send back to calculation": it leaves approval and the next run computes it again | That step's role |
| Reject | Stops the record for good, with a reason. It is never paid | That step's role |
| Edit figures | Changes the figures for this one record, with the reason. To pay a different rate, change only the rate - Concord works out the rest. The record shows EDITED | That step's role |

Concord stops:
- the same person signing two steps in a row - "Segregation of
  duties": someone else signs; you can still send back, reject or edit;
- the person who edited a figure giving the final sign-off;
- approving a zero payout without typing ZERO-CONFIRMED in the note;
- editing or rejecting a record whose payout has been sent or paid.

If you cannot act on a step you see "Read-only - this step is awaiting
(team)".

### 4.6 Invoices - payout documents

For: making each partner's payout advice and partner MIS for the month,
checking them, and marking them ready to send. Concord sends nothing.

| Button | What it does | Who |
|---|---|---|
| Batches / Send log | All partners, or only those staged for send | Everyone |
| Search, All / Ready / On hold | Show only some partners | Everyone |
| A partner | Opens the partner's payout | Everyone |
| Generate documents / Regenerate | Totals the partner's payable policies, takes off open recoveries, adds released adjustments, applies the renewal hold, and saves the two documents. Held policies are left out and listed. If it is refused, the reason is at the top of the drawer | Fin, Admin |
| Preview (Partner Payout MIS, Partner Payout Advice) | Shows the document as the partner will see it | Everyone |
| Download .xlsx | Downloads the copy saved at Generate | Everyone |
| Stage for send | Marks it ready to send. Refused until every policy has all four sign-offs, or if the figures moved since Generate (then Regenerate first) | Fin, Admin |
| Withdraw from send | Takes a staged payout back so it can be corrected. Refused once a payment or deposit is recorded | Fin, Admin |
| Upload signed PDF / Replace signed PDF | Attaches the copy the partner signed and returned (PDF, up to 10 MB) | Ops, Fin, Admin |
| Download (signed copy) | Downloads it | Everyone |

Good to know:
- Generate does not wait for approvals; Stage does. A "N unapproved"
  tag shows what is missing.
- A partner logged in to the portal can see and download the documents
  as soon as they are generated, before Stage. Generate only when the
  figures are ready to be seen.
- A tag "STALE - re-generate" means the figures changed after Generate.

### 4.7 Ledger - payments and deposits

For: recording what happened after the payout: the bank transfer, the TDS
deposit and the partner's GST deposit. It records facts; it pays nothing.

| Button | What it does | Who |
|---|---|---|
| All / Paid / Pending / Partial, search | Show only some payouts | Everyone |
| A partner | Opens its payout: amounts, payment, TDS, GST and their history | Everyone |
| Record payment | Paid in full or part payment, with the amount, the bank reference (UTR / NEFT) and the date. A later transfer adds to the earlier one | Fin, Admin |
| Reset payment record | A payment recorded wrongly goes back to pending, with your reason. TDS and GST records stay. Nothing happens at the bank | Fin, Admin |
| Record TDS deposit | Marks the TDS on this payout as deposited, with the challan reference | Fin, Admin |
| Record GST deposit | Marks that a GST-registered partner deposited its GST, with the return period | Fin, Admin |
| View payout derivation | Opens Master Payout for the month | Everyone |
| Go to Invoices | Opens Invoices (when no payout exists yet for the month) | Everyone |

Concord refuses: a payment with no reference or date, a future date, more
than the amount payable, "Paid" for less than the full amount, the same
bank reference twice, and transfers recorded out of date order.

### 4.8 Reports

For: the month's reports, filtered by partner, insurer and product, each
downloadable to Excel. Held or not-yet-received money is shown as a dash,
never as a number.

| Report | Shows |
|---|---|
| Partner | Per partner: policies, gross, GST, TDS, net, withheld by the renewal rule |
| Insurer | Per insurer: what we pay out, what the insurer pays us, the margin; the Excel has one line per policy |
| Pending | Held, mismatch and pending policies, by age (0-30, 31-60, 61-90, 90+ days) |
| Errors | Mismatches, losses (insurer pays less than we pay out) and duplicates, with the reason |
| GST/TDS | Per partner: taxable base, GST, TDS - for filing |
| Zero pay | Policies with a premium that came to a zero payout - check each before approval |
| Recovery | Cancelled policies whose referral is coming back; red when overdue (carried two months) |
| Unmatched | Every insurer statement row of the month that matched no Concord record, with the insurer's figures, the reason, and where that policy number is in Concord (another month, or a policy file not loaded yet). Some insurers' statements list business that is not partner business - use the insurer filter |

| Button | What it does | Who |
|---|---|---|
| Partner / Insurer / Product, Clear filters | Narrow the report | Everyone |
| Export Excel | Downloads the report as it is shown | Everyone |
| Master Payout (A1b) | Downloads the whole month's payout sheet; held figures say HOLD | Everyone |
| A row | Opens the record | Everyone |
| Settle directly (Recovery) | The partner paid a recovery back by transfer: date and reference | Fin, Admin |
| Write off (Recovery) | Finance decides not to recover it: the reason is required | Fin, Admin |

### 4.8a Renewal holds

For: the renewal rule. When a partner's health business in a month is
only renewals, half its gross referral is held when that month's payout
is generated. It is released when fresh health premium reaches 30% of the
partner's total health premium - over the quarter first, then the year so
far. A fresh policy counts only at a sum insured of 5 lakh or more;
portability and top up count as fresh.

| Button | What it does | Who |
|---|---|---|
| All / Meets 30% / Does not meet / Released / Cannot be tested | Shows only those partners | Everyone |
| A partner | Shows both tests, the held records, and what a release would pay after GST and TDS | Everyone |
| Release (amount), note, confirm | Releases that partner's held half. Concord tests the 30% again first. It becomes one line on the partner's next payout - then Generate it on Invoices. Cannot be undone on screen | Fin, Admin |
| Open Invoices | Goes to Invoices after a release | Everyone |

Release is refused when the partner does not meet 30%, nothing is held,
it was already released, the figures moved (reload), or the payout that
held the money is not yet staged (stage it first).

### 4.8b Adjustments

For: money owed to a partner with no policy behind it - a reward, a
correction, other. You type the gross; Concord works out GST, TDS and
net. Same four sign-offs; then it prints as its own line on the next
payout. Also holds the partners' requests from the portal.

| Button | What it does | Who |
|---|---|---|
| + New adjustment, then Save draft | Partner, kind, gross amount, linked policy (optional), reason (10+ characters), evidence. Saved as a draft | Ops, Fin, Admin |
| Filters: status, partner, search, Mine | Show only some | Everyone |
| A row | Opens it: figures, reason, the sign-off timeline | Everyone |
| Edit | Changes a draft; figures are worked out again | The person who raised it, Fin, Admin |
| Submit to chain | Sends it for sign-off. Counts as the raiser's Operations check | Only the person who raised it |
| Approve / Release | Signs the next step; at the last step it is released and paid with the next payout | That step's role - not the raiser, not the previous signer |
| Reject | Stops it, with a reason the raiser reads | That step's role |
| Raise again | Copies a rejected entry into a new one | Ops, Fin, Admin |
| Archive | Hides a draft or rejected entry (kept under All) | Admin |
| Partner requests: Resolve / Decline | Answers a partner's portal request; the partner reads your answer word for word. It moves no money - raise an adjustment for an amount owed | Ops, Fin, Admin |

Limits: one entry at most Rs 10,00,000; not for a partner whose payouts
are stopped. Because the raiser signs nothing after submitting, an entry
raised by Finance needs two other Finance or Admin people for the last
two steps.

### 4.9 Dashboard

For: the month at a glance - net payable and how it is made up, holds,
partners cleared, statements reconciled, recoveries, and what needs
attention. Nothing to press except the links: "View all" (Master Payout)
and "Review" (Approvals). The hold-age chart covers all months; the tiles
cover the month at the top.

### 4.10 Alerts

For: one list of what happened - mismatches, holds released or aged,
files consolidated or failed, approvals moved. Nothing is emailed.

| Button | What it does | Who |
|---|---|---|
| Feed / Send log | The events, or who each would reach | Everyone |
| Read, severity, event filters; Clear | Show only some | Everyone |
| Mark read / Mark unread | Marks one. Shared by the whole team, not per person | Everyone |
| Mark all read | Marks all, for everyone | Everyone |
| Open | Opens the record | Everyone |
| Load more | Older events | Everyone |

A partner's request from the portal does not appear here - see
Adjustments, Partner requests.

### 4.11 Partners

For: the partner list - name and code, other spellings, payout settings,
document details, and which rate slab each partner is paid from. (New
partners are created on Business Closure.)

| Button | What it does | Who |
|---|---|---|
| Search name, code or alias | Finds a partner | Everyone |
| A row | Opens the partner | Everyone |
| Edit name and code | Corrects the name and / or code. The old name stays as a spelling. The code is the portal's code alone - HOOG, not (HOOG) | Ops, Fin, Admin |
| Edit payout details | Type (Type 1 / Type 2 SaaS), GST registration, TDS basis. These change what the partner is paid; figures already calculated keep the old values until the calculation is run again, and Concord names those months | Ops, Fin, Admin |
| Edit document details | GST state, GSTIN, PAN, registered address - what the payout advice prints. Blank prints "not on record" | Ops, Fin, Admin |
| Stop payouts | With the reason: the calculation and the payout skip this partner from now on. Money already calculated is not taken back - Concord says how much exists | Fin, Admin |
| Restart payouts | Pays the partner again (one click, no confirm) | Fin, Admin |
| Assign a slab (slab, month, note) | From the 1st of that month the partner is paid from that slab's grid. A new partner holds until it has one | Fin, Admin |
| Add alias | Teaches Concord another spelling of this partner | Ops, Fin, Admin |
| Remove (on a spelling) | Forgets that spelling (one click, no confirm) - rows spelled that way will hold again | Ops, Fin, Admin |
| Merge into another partner | Moves everything of this duplicate to the partner kept, shows what moves and any difference in type, GST or TDS first, then deletes the duplicate. Refused once anything was calculated, approved or paid on it, if either partner's payouts are stopped, or if it has a live slab assignment (ask Tanish to clear it). No undo on screen | Ops, Fin, Admin |

### 4.12 Vendor Sync - the partner list from the portal

For: loading new partners and codes from the partner portal's list,
without retyping. Tanish pulls the file; this screen reviews and applies
it.

| Button | What it does | Who |
|---|---|---|
| Import payload, then Stage payload | Reads the .json list and labels each row New, Matched, Conflict or Error. Nothing changes yet | Ops, Fin, Admin |
| A batch, filters, a row | Show what each row would do and why | Everyone |
| Commit batch | Applies only the safe parts: creates New partners and fills empty codes, GSTINs, PANs, addresses, states and spellings. Never overwrites a type, GST, TDS or code - those show as Conflict, to fix on Partners | Fin, Admin |

A New partner whose TDS % is 0 on the portal cannot be created (Concord
never guesses the TDS). Set it on the portal, or create the partner on
Business Closure. Partners created here have no slab yet.

### 4.13 Rate grids

For: looking at the rates in force. Nothing can be changed here. The
version marked "Resolving for (month)" is the one used for the month at
the top. A product with no version for the month shows that its policies
hold.

### 4.14 Grid loads - loading a month's rate book

For: loading the month's rate book (.xlsx) in steps.

| Button | What it does | Who |
|---|---|---|
| Stage a book: shape, effective month, note, file | Choose what the book is and the month its rates start (no default - pick it) | Ops, Fin, Admin |
| Lint this book | Checks the book against its shape. Writes nothing. A book that does not fit is refused | Ops, Fin, Admin |
| Load as DRAFT | Loads the rates as a draft. Nothing is priced from them yet | Ops, Fin, Admin |
| Activate (tick "Include MOTOR" if shown) | The rates come into use for that month; the previous version is archived. Final | Fin, Admin |
| Abandon (with the reason) | Closes the load for good and archives its drafts | Ops, Fin, Admin |

### 4.15 Calculation settings (Config)

For: the dated settings the calculation uses - GST %, TDS % (organisation,
individual), renewal hold %, the reconciliation tolerances, and what the
documents print (entity, address, GSTIN, PAN, state, SAC, terms).

| Button | What it does | Who |
|---|---|---|
| + Add a new version, then Review change, then Apply to the engine | Adds a new value from the 1st of the chosen month; history is kept. **The month is pre-filled from the top bar - check it** | Fin, Admin |
| + Add a new version, then Save version (tolerances, document details) | Saves straight away; these do not move money | Fin, Admin |

A missing setting shows "Not set" and the policies it affects hold.
Changing a setting does not recalculate records already calculated - run
the calculation again for those months.

### 4.16 Users & roles (Admin only)

| Button | What it does |
|---|---|
| Role | Changes a login's role (asks first; warns when giving Finance or Admin) |
| Deactivate / Activate | Signs a login out and stops it, or lets it back in |
| Link a partner / Unlink | For a Partner login: which partner's portal it sees |

Concord stops you changing your own account and removing the last admin.
New logins and password resets are done by Tanish.

### 4.17 Audit log (Finance and Admin)

Every change, with who, when and what it was before and after. Filter by
action, record type, person, record number and dates; **Export CSV**
downloads what is shown (up to 50,000 rows). Nothing here can be edited.

### 4.18 The top bar and the left menu

| Control | What it does |
|---|---|
| Month (Payout cycle) | The month the screens show. **It starts on July 2026 every time you open or reload Concord - change it first** |
| Search policy no. / partner / insurer | A policy opens its record on Master Payout. A partner opens the partner list (search it there). An insurer opens Rate grids |
| Light / dark | Switches the colours (remembered on this computer) |
| Your name, then Sign out | Signs you out |
| Concord logo | Opens Rate grids |
| Left menu | Each screen. Users is Admin only; Audit is Finance and Admin |

### 4.19 Partner portal (what a partner sees)

A partner's own login sees only its own data, month by month: its
policies, the net payable and payment status once a payout is generated,
its documents to download (statement, payout advice, signed copy), its
released adjustments, and a form to **Send request** (a subject and a
description; no amounts). You answer requests on Adjustments, Partner
requests; the partner reads your answer there.

---

## Part 5. The short videos

One short video per task, 20 seconds to about 1.5 minutes each - 24 in all. Watch the one
for the step you are on.

| # | Video | Who | Guide |
|---|---|---|---|
| 1 | Load the month's policy file | Operations | Steps 1-4, 4.1 |
| 2 | Run the calculation and clear a held record | Finance | Steps 5-6, 4.2 |
| 3 | Upload the insurer statements | Operations | Step 7, 4.3 |
| 4 | A mismatch: correct, re-upload or release | Finance | Step 8, 4.3 |
| 5 | Send records for approval | Operations | Step 9, 4.2 |
| 6 | The four sign-offs | Operations, then Finance | Step 9, 4.5 |
| 7 | Make the payout documents | Finance | Step 10, 4.6 |
| 8 | Record the payment | Finance | Step 11, 4.7 |
| 9 | A cancelled policy | Operations or Finance | 4.2 |
| 10 | Adjustments: a reward or a correction | Operations, then sign-offs | 4.8b |
| 11 | Renewal holds | Finance | 4.8a |
| 12 | Fix a partner, merge a duplicate | Operations or Finance | 4.11 |
| 13 | Tirupati and other in-house rows | Everyone | 4.1 |
| 14 | Reports | Everyone | 4.8 |
| 15 | Which statements are in, and taking one back | Operations or Finance | 4.3 |
| 16 | Clear a hold: the buttons on a record | Finance | 3.3, 4.2 |
| 17 | Send back, reject, edit figures | The signer at that step | 4.5 |
| 18 | Recoveries: settle or write off | Finance | 4.8 |
| 19 | Fix a payout after it was sent or paid | Finance | 4.6, 4.7 |
| 20 | Rates and settings | Finance | 4.13-4.15 |
| 21 | The partner list from the portal; statement layouts | Finance, Operations | 4.4, 4.12 |
| 22 | Business Closure: layouts and withdrawing a file | Operations, Finance | 4.1 |
| 23 | Dashboard, search, alerts, audit log, users | Everyone; Admin for users | 4.9, 4.10, 4.16-4.18 |
| 24 | The partner portal and partner requests | Partners; Operations answers | 4.8b, 4.19 |

Shown on a private copy of July's data; nothing in them changed the live
Concord.
