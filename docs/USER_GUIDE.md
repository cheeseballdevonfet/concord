# Concord - user guide

What each screen is for, in plain words. The monthly order of work is
`docs/RUNBOOK_MONTHLY.md`; this is the reference for "what is this screen
and what can I do here".

Two things are true everywhere and explain most of the behaviour:

1. **No figure is typed by a person.** Every rupee comes from the grid
   book and the blessed formula, and every screen can show where it came
   from.
2. **If something cannot be explained, it HOLDS.** A hold is the product
   working. It is cleared by fixing the data or by a named person
   deciding, with a reason on record.

**Roles.** Viewer reads. Operations loads data, statements and masters.
Finance releases holds, signs off the last approval steps and records
money. Admin can do both. Every screen mirrors the server's rule; the
server is what actually enforces it.

**The cycle picker** in the top bar scopes almost every screen. Set it
before you upload or read anything.

---

## Dashboard
The month at a glance: what was ingested, what priced, what is held, what
is payable, and what is waiting on reconciliation. Every tile links to
the screen behind it.

## Business Closure
The front door for the month's policy data.
- Upload the closure file as it arrived. Check the month shown in bold
  on the upload panel first: a file loaded under an earlier month is held
  whole, and the top of the screen says which month it looks like.
- Two different policies (Finance, Admin): on a row held because its
  number is already in Concord, confirms it is a second policy so it loads.
- Withdraw this upload (Finance, Admin, or whoever uploaded it): takes
  back an upload, its policies and their calculated payouts, while no one
  has sent them for approval or put them on a payout advice. If a
  statement was already uploaded for the month, withdraw that statement
  first (Reconcile > Statement uploads); the dialog names it. Then upload
  the new file, Run calculation, and upload the statements again.
- Each row lands as loaded, duplicate, held or error - with its reason.
- Fix a master (partner/insurer name) and press Re-validate to re-run the
  rows without re-uploading.
- Consolidate turns staged rows into policies for the cycle.
- The column layout and date format of a source file are declared here,
  so a new file shape does not need a release.
- From the August 2026 file: choose the layout "Client closure export
  (August 2026 file)" (sheet `For use`). It reads the AGE column (the
  customer's age, or `<= 45`, for SBI / New India / United / National
  health - at 10 lakh and above that row is priced by age) and a Remark
  whose Discription says `Passengers` (a passenger vehicle's row is picked
  by that count until the Total Passengers column arrives).

## Master Payout
Every commission record for the cycle.
- Run calculation prices everything priceable and holds the rest.
- Open any row: the drawer shows the rate, the exact grid cell it came
  from, the GST division, the TDS and the net - the answer to "how did
  you get this number".
- Held rows carry a category and a sentence saying what is missing.
- Confirm nil (Finance, Admin): on a policy held for a zero premium,
  records that nothing is due on it, with the reason. Only for a nil by
  rule; a premium missing from the file is corrected in the file.
- Pay on this OD (Finance, Admin): on a motor policy held because its OD
  is more than its net premium, records that finance pays on that OD.
- Pay on premium / term (Finance, Admin): on a multi-year policy, which
  is always held. Enter the policy term in years (filled in from the
  file's PT column when it has one); Concord pays on the premium divided
  by it, rounded to the paisa. This is finance's rule for multi-year
  policies.
- Pay on the full premium (Finance, Admin): the same policy paid on its
  full net premium instead.
- Pay this copy (Finance, Admin): when one policy number is under two
  payable partners in the same month, both are held; confirm the copy
  that is paid. The other stays held.
- Withdraw (Finance, Admin): a confirmation made in error is withdrawn on
  the same record, with a reason, while the record is not yet approved,
  in approvals or in a payout. The record goes back on hold at once.
- Correct premium (Finance, Admin): a net premium or OD amount loaded
  wrongly is corrected on the record, with the reason, while the record is
  not approved, in approvals or in a payout. The record goes on hold; the
  next calculation run prices it on the corrected figure.
- Take out of payout (Finance, Admin): a record whose figure is wrong and
  is already in a generated payout is taken out of it, with the reason, so
  it can be corrected. Not for an approved record (approvals are final), and
  a staged payout is withdrawn to Generated first. Correct the record, then
  generate the payout again - it cannot be staged until it is.
- After any of them, run the calculation again - that is what prices it.

## Approvals
The four-step sign-off: Pooja -> Rashi -> Deepak -> Finance.
- Four different people; the same person cannot sign two steps in a row,
  and whoever edited a figure cannot sign it off.
- Send back at the first step returns the record to the calculation run.
- To pay one policy at a different rate: open it, press Edit figures,
  change only the rate and write why. Concord works out the gross, GST,
  TDS and net from that rate. The grid is not changed; the record is
  marked Edited, with the old and new figures and your name.

## Reconciliation
Checking our figures against what the insurer says it paid.
- Import an insurer's statement in whatever format they send, using that
  insurer's layout. Several files from one insurer go up together as one
  run.
- Three checks per policy: the policy is in the statement, the premium
  matches, and the insurer paid us more than we pay the partner.
- The table shows every record's latest result for the month.
- "Not checked against a statement" lists insurers that sent nothing;
  Record no statement puts those records on hold with the reason, so the
  month can close without paying on unchecked figures.
- Pending payout holds is the queue Finance works: release with a note,
  or leave held. Holds carry forward month to month.

To release one partner's held payouts together: on Reconciliation, under Pending payout holds, pick the partner in the filter, press Select all shown, add a note and Release. The rest stay held.

## Invoices (payouts)
Turning approved records into a partner payout.
- Generate is refused while any record was never reconciled, or the
  partner is marked non-payable - with the reason shown before you press.
- Generate produces the partner MIS and the payout advice, frozen at that
  moment; both are downloadable and always agree with each other.
- If the underlying figures move, the batch is flagged as drifted and
  cannot be staged until it is re-generated.
- Stage marks it ready to send. The platform sends nothing itself.
- When the partner returns the SIGNED invoice, upload the PDF in the
  batch drawer (Signed invoice section). It is kept against that batch;
  a re-upload replaces it and everything is audited.

## Renewal holds
Who has earned the held half of a renewal-only month back.
- One row per partner as of the month in the top bar: fresh business as a
  share of health premium for the quarter and for the year so far, the
  result, what is held and what a release would pay.
- The rule: 30% fresh over the quarter, or over the year so far, whichever
  is met first. A fresh policy counts at a sum insured of 5 lakh or more;
  portability and Top Up count as fresh.
- Release (Finance, Admin): open the partner, press Release, write why,
  confirm. Met by the quarter, that quarter's held money goes; met by the
  year, the whole year's. The server tests it again first.
- The released amount is a line on the partner's next payout ("Adjustment -
  Renewal hold release"). Generate that payout on Invoices as usual.
- A hold can be released once the payout that withheld it has been staged;
  until then the row says "stage its payout first".
- One partner at a time. It cannot be undone on the screen.

## Ledger
What was actually paid.
- Record each bank transfer with its reference (UTR) and date. Part
  payments add up to the amount payable; nothing is overwritten.
- Record the TDS challan and the GST period against the payout.
- A payment recorded wrongly (a typo, a transfer out of order, a bounced
  transfer): Reset payment record (Finance, Admin), with the reason. It
  goes back to pending; then record each transfer again. The TDS and GST
  records stay as they are.
- The drawer shows the full history of the entry.

## Adjustments
An extra amount for a partner that has no policy behind it (a reward, a
correction). Same four-step approval; once released it prints as its own
line on the payout advice and foots into the same totals.
- Partner requests raised on the portal appear at the foot of this
  screen. Answer in words (the partner reads it verbatim); if money is
  owed, raise it as an adjustment above.

## Partner portal
A partner's own login at the same address. They see only their own
policies, their prepared statements (the frozen files), their released
adjustments - and can raise a request in words. Create one with
`scripts/create_partner_login.py` (it links the partner and prints the
credentials once - hand them over yourself); Users & Roles manages the
link and the role from then on. A partner login can never open any
internal screen.

## Recoveries
A cancelled policy that was already paid. Recording the cancellation
creates a recovery, and it comes off that partner's next payout
automatically, oldest first.

## Grids
The rate books, by month and partner slab.
- Grid Loads: load a month's book from the file, review every cell it
  will write, then activate it.
- It is three steps: Lint this book, Load as DRAFT, Activate. A book is
  not in use until it is activated; the screen's "next step" line says
  which step is left. Wrong book: press Abandon.
- Only the layouts in the Shape list can be loaded. A book with a new
  layout is added to Concord first.
- Volume partner grids are three layouts: Volume health, Volume motor,
  Volume life. Volume health takes two files together: the health slab
  grid and the volume health grid. The screen shows one box per file.
- After Load as DRAFT the load shows a NAMES line: how many insurer
  names were added. If it says none was added, do not activate; send
  it to the Concord team.
- To put a partner on the volume grids: open the partner, change the
  grid type to "Volume partners (85%)". Then set the slab amounts on
  Volume Slabs.
- A cell the book leaves blank stays absent: a policy that needs it holds
  rather than paying a made-up zero.
- Rate Grids shows what is active for a month, cell by cell.

## Grid API
Grid API, in the left rail under CONFIG. A live commission estimate for the Beyond platform:
the same grid and rules as the monthly run, on a quote instead of a
policy. An estimate saves nothing.
- Try a quote: pick a sample or fill the quote. The answer shows the rate,
  the commission, each step of the sum and the grid cell it came from.
  "Not available" always names the reason; no rate is ever guessed.
- Beyond leads: reads live leads from the Beyond platform for a date range
  and shows the estimate for each. Read-only; no customer detail is shown
  or stored. It needs the Beyond API token on the server
  (`BEYOND_API_TOKEN`); without it only this tab is off.
- API keys (Admin only): make a key for the system that will call the API.
  The key is shown once, so copy it then. Revoke stops a key at once.
- How to call it: the fields, the three answers and the reason codes, for
  the calling system's developer.

## Team Split
Team Split, in the left rail under CONFIG. For a partner that shares its
commission with its own people. BeyondSure still pays the partner in
full; this is the working for what the partner pays its team.
- Switch on for a partner (Admin): pick the partner and the model. One
  rule for the partner, or a rule per insurer and product.
- Team: add people one by one, or Upload team list (Excel: Code, Name,
  Parent Code). Check the file first; nothing saves unless every row is
  clean. A move or a switch-off takes a date and changes nothing before it.
- Rules: each level's share of the partner's commission, before GST and
  TDS. The shares must total exactly 100. Every rule says who gets the
  share of an empty level. Send for approval; a different Admin approves.
- Split: pick the month, press Work out the split. Each policy is split
  down its seller's chain. A policy with no seller code, an unknown or
  inactive seller, or no approved rule is HELD with the reason; the
  partner's payout is not held by this. A split is Estimated until the
  month's payout is made, then Final. A policy cancelled after that is
  taken back in the month of the recovery.
- Logins (Admin): Make logins gives each member a username and a
  password. The password shows once: copy it and hand it over. New
  password replaces a lost one. A member cannot change it themselves.
- Changes: who changed what, and when.
- The seller code comes from the policy file. Map its column to the
  `seller_code` field once, in the upload layout on Business Closure. A
  file whose column is not mapped holds every split with "No seller code
  on the policy"; map it, upload the file again, run the split again.
- A partner sees its own team under "My team" in the portal. A member
  signs in on the same page and sees only their own lines and the lines
  of the people under them.

## Volume Slabs
Volume Slabs, in the left rail under CONFIG. For partners on a volume
grid: the more fresh business with an insurer in the month, the higher
the rate that insurer's fresh policies get.
- Pick the month. The slab comes from that month's uploaded policies, so
  it moves when a file is added or withdrawn.
- Settings (Finance and Admin): the three slab floors and the conditions
  (health share, motor share, Pocket share, health fresh mix). Set a
  value with the month it starts from; earlier months keep theirs. Until
  all seven are set, no slab is worked out and the fresh health and motor
  policies of volume partners are held. Pocket share 0 leaves Pocket out.
- Each partner shows its conditions, then one line per insurer: fresh
  premium, other premium, the slab earned and the slab the grid is read
  at. Only fresh premium counts, and each insurer is counted alone.
- Held always says why: a setting not set, a share not met, the fresh mix
  reading two ways, or a policy whose plan type is not settled as fresh.
  The calculation holds the same policies for the same reason.
- Fresh mix not met: health is read at No commitment, as the grid says.
- Renewal and portability do not move with the slab.
- Show every partner lists the others too, for reference only.

## Partners
The partner master: type (which slab, 70% or 85%), GST status, TDS basis,
aliases and the payability switch. Corrections are audited; figures
already computed under an old value are NOT silently re-derived - the
screen tells you which cycles to re-run.
- On the documents: the GST state, GSTIN, PAN and registered address the
  payout advice prints for the partner. Edit document details (Operations,
  Finance, Admin) corrects the GST state (its two-digit code, which decides
  IGST or CGST + SGST on the advice), GSTIN, PAN and address; anything left
  blank prints "Not on record".
- Edit payout details (Operations, Finance, Admin): corrects the partner
  type, GST registration and TDS basis. These change what the partner is
  paid; records already computed keep their figures, and the drawer says
  which months to run the calculation again for. Use it when the partner
  list sync reports a partner that differs from the master.
- Payout: Paid, or NON-PAYABLE with the reason. Stop payouts (Finance,
  Admin) needs the reason; the calculation run and payout generation then
  skip the partner. Records already computed or in a payout are not taken
  back - the drawer says how many. Restart payouts reverses it. Both are
  audited.

## MIS Maps
Each insurer's statement layout: which column is the policy number, the
premium and the commission, plus any rule for how that insurer writes
policy numbers.

## Config
GST %, TDS %, partner tier % and thresholds - dated rows with history,
editable without a release. Document details hold what every payout advice
prints for us: the entity name, our registered address, our GSTIN and PAN,
the home GST state, the SAC code and the payment terms.

## Reports
Seven reports plus exports, all reading the same figures as the screens.
Insurer is the gap analysis - what we pay partners against what the insurer
paid us, with the margin; its Excel download has a second sheet with one
line per policy.

## Audit
One timeline of every act by every person, searchable and exportable -
the compliance record.

## Notifications
Holds, mismatches, runs and failures as an in-app feed. Staged only:
nothing is dispatched by the platform.
