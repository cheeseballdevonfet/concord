# Monthly runbook - closing one payout cycle

Who does what, in order, on https://concord-81gy.onrender.com. Every step
is a screen; nothing here needs a developer. Roles: Operations loads data
and statements, Finance releases holds and signs off money, Admin covers
both. The platform NEVER emails anyone - every send is a person's own act
from their own mail (seam (b)).

Rule of the month: **nothing is paid on a figure nobody checked.** Every
step below either produces a figure with its provenance, or a HOLD with a
reason. A hold is normal; clearing it is the work.

---

## 1. Load the month's business (Operations)

**Business Closure -> upload the closure file.**

- Pick the cycle month in the top bar FIRST; the upload belongs to it.
  The screen opens on July 2026 - change it. The upload panel shows the
  month in bold: check it before you press Upload.
- Upload the file exactly as it arrives. Do not clean it up by hand.
  Layout: "Client closure export (August 2026 file)" for a file whose
  sheet is `For use`; the 25-Aug layout for the July book (`Sheet1`).
- Read the staged result: loaded / duplicate / held / error, each with its
  own reason.
  - *Unresolved partner or insurer*: add the name (or an alias for a
    spelling the master already knows) under Partners / MIS Maps, then
    press Re-validate. Never create a partner just to make a row load.
  - *Unreadable date*: the source cell is wrong. Ask for a corrected file.
  - *Ambiguous date* (05-08-2026 reads two ways): the layout does not say
    which way round this file writes dates. Layouts and their columns ->
    Propose a change -> "Dates in this file" -> Day first or Month first;
    Finance applies it; upload again.
  - *Duplicate*: the policy is already in Concord, from this month or an
    earlier one. Expected on a re-upload, and for a pending policy the
    file lists again; check it is not two genuinely different policies.
  - *Issued after the month ended* (wrong month): the row's date is later
    than the month you chose. If most of the file says this, the file is
    in the wrong month - the top of the screen says which month it looks
    like; choose that month and upload there. A few stray rows: load them
    with the next month's file, or correct the date.
  - *Already in Concord on an earlier sheet* (listed again): the same
    number is already loaded, under the same partner or another one.
    Nothing to do if it is the same policy - it is paid from the earlier
    sheet. If it really is a second policy (an endorsement, a monthly
    instalment, a policy that moved partner), Finance or Admin presses
    "Two different policies" on that row, reads the two listings, gives
    the reason and confirms; the row then loads. Both become payable, so
    confirm only when they really are two.
- When the counts look right, press Consolidate. That turns staged rows
  into policies.
- **Loaded the wrong file?** Finance or Admin can press Withdraw this
  upload on the batch, with a reason. It removes the upload and its
  policies - but only while nothing has been calculated, approved or
  matched on them. After that it is a developer act.

## 2. Price it (Finance)

**Master Payout -> Run calculation.** Finance or Admin only.

- Everything priceable prices; everything else HOLDS with a reason and a
  category (rate missing, grid version missing, slab missing, data
  missing, platform).
- Open a held record's drawer and read the reason. Most holds are one of:
  - a grid month not loaded -> load it (step 6);
  - a partner with no slab from that month -> set it on Partners;
  - a policy the grid cannot narrow to one row -> a client question, not
    a platform fix. Log it and move on; it stays held.
- Re-run the calculation as often as you like. It never touches a record
  that is approved, batched or reconciled.

## 3. Reconcile the insurer statements (Operations, then Finance)

**Reconciliation.**

- Upload each insurer's statement as it arrived (.xlsx, .xls, .csv or
  .zip), choosing that insurer's layout in the picker. Several files
  from one insurer (ICICI, HDFC, Royal Sundaram weekly): select ALL of
  them together in one upload. One at a time, each file replaces the
  last one's results and holds policies that are in the other files.
- The table then shows every record's latest result for the month:
  matched, mismatch, or pending.
- A record goes on hold when the payout is as much as, or more than, the
  insurer paid. "What the insurer paid" is read per insurer as finance
  decided (2026-10-06): Go Digit - the IRDA amount only; Aditya Birla
  Health - the base only; the others - the total. A hold here is for
  Finance to look at and release, not an error.
- **Insurers that sent nothing** appear in "Not checked against a
  statement". If a statement is not coming, press Record no statement and
  say what was done to get it. Those records go on hold - they are NOT
  written off, and nothing is paid by recording it.
- **Pending payout holds** (below the table) is Finance's queue. Each row
  says why it is held. Finance releases with a note, or leaves it held.
  A held record is never paid and carries into the next month. One
  released after its partner's payout has closed is paid with that
  partner's NEXT payout, once.

## 4. Approve (Pooja -> Rashi -> Deepak -> Finance)

**Approvals.**

- Four steps, four DIFFERENT people. The same person cannot sign two
  consecutive steps, and whoever last edited a figure cannot sign it off.
- Send back at the first step returns the record to the calculation run -
  the next run recomputes it.

## 5. Pay (Finance)

**Invoices -> Generate, then Ledger.**

- Generate is refused while any record in the partner's payout was never
  reconciled - that refusal is printed on the row and in the drawer.
- Generate produces the partner MIS and the payout advice, frozen as they
  were at that moment, and downloadable.
- If figures move after generating, the screen says the batch has drifted
  and refuses to stage it. Re-generate deliberately.
- Stage marks the batch as ready to send. **Sending is a person's own
  act from their own mail.**
- Record each transfer in Ledger with its UTR/reference and date. A part
  payment adds to what is recorded; it never replaces it. Record the TDS
  challan and GST period against the same payout.
- **Renewal holds, at the end of a quarter (Finance).** Open Renewal holds,
  filter on "Meets 30%", open each partner, read the test and the amount,
  Release with a note. Each release becomes a line on that partner's next
  payout - generate it on Invoices.

## 6. Grids and config, when a new month's rates arrive (Operations)

- **Grid Loads**: pick the book, review every cell it will write, then
  activate. A cell the book leaves blank stays absent, and a policy that
  needs it HOLDS - blank is never a zero rate.
- **Config**: GST %, TDS %, tier % and thresholds are dated rows. Add the
  new one effective from the month it applies; the old one stays as
  history.
- **Partners**: partner type (slab), GST status, TDS basis, payability.
  A correction here does not re-price anything already computed - the
  screen says which cycles carry figures from the old value; re-run the
  calculation for those.

## 7. Month-end checks before you call it closed

1. Master Payout: no record left CALCULATED that should have been
   approved.
2. Reconciliation: "Not checked against a statement" is empty (either a
   statement came, or a no-statement record was made).
3. Pending payout holds: every remaining hold is one someone decided to
   keep.
4. Invoices: every payable partner has a batch, staged.
5. Ledger: every staged batch has its payment recorded, and the balance
   is zero where it is paid in full.
6. Audit: export the month's timeline if compliance asks for it.

---

## When something is wrong

- **A figure looks wrong**: open the record drawer. It shows the rate, the
  grid cell it came from, the GST division and the TDS. If the inputs are
  wrong, fix the source data and re-run. Never type a figure in.
- **A payout must not go out**: mark the partner non-payable (Partners),
  or leave the reconciliation hold open. Both refuse the payout loudly.
- **A payment was recorded wrongly**: it cannot be overwritten. Finance
  presses Reset payment record on the Ledger drawer, with the reason; it
  goes back to pending and each transfer is recorded again.
- **A cancelled policy was already paid**: record the cancellation; the
  recovery comes off the next payout automatically.
- **A motor policy is held because its OD is more than its net premium**:
  the OD in the file looks GST-inclusive. If finance pays on that OD,
  Finance or Admin opens the record on Master Payout, presses "Pay on this
  OD" and gives the reason; then run the calculation again. If the OD is
  wrong, correct the file instead.
- **A policy is held because its net premium is zero**: if nothing is due
  by rule (a multi-year renewal already paid), Finance or Admin opens the
  record, presses "Confirm nil" and gives the reason; then run the
  calculation again. If the premium is missing from the file, correct the
  file and upload it again.
- **August, or any month, will not generate a payout**: no insurer
  statement has been reconciled for it yet. Load the statements first
  (step 3).
