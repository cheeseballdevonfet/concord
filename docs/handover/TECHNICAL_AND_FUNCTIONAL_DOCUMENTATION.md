# Concord - Technical and Functional Documentation

For the IT team that hosts and maintains Concord, and the Finance and Operations teams that use
it. The companion file `TECH_STACK.md` lists the technologies and versions, and
`DEVELOPER_REFERENCE.md` is the map of the code: where each feature lives, the money pipeline
as a code walk, a module index, "where do I change..." recipes and a debugging guide.

Chapters: 1 What Concord does and who uses it - 2 Architecture - 3 Monthly workflow - 4 Feature
reference - 5 Finance rules - 6 Data flow - 7 Database structure - 8 API reference -
9 Integrations - 10 Configuration - 11 Deployment and operations - 12 Troubleshooting and
maintenance - 13 Glossary.

---

## 1. What Concord does and who uses it

Concord is a commission automation web application for an insurance broker. Each month it:

1. loads the month's policy file;
2. finds the referral rate for each policy in the rate grid active for that month and partner;
3. computes the partner's referral fee: gross, GST, TDS and net payable;
4. holds any policy it cannot price safely, with a written reason;
5. routes each computed record through a four-step approval;
6. checks the figures against the insurers' commission statements;
7. produces, per partner, a payout advice and a partner MIS;
8. keeps a ledger of what was actually paid, and reports.

Two rules explain most of its behaviour:

- No figure is typed by a person. Every amount comes from the rate grid and the formula, and
  every screen can show where it came from.
- An unclear case is HELD and shown. It is never guessed. A hold is cleared by fixing the data,
  or by a named person deciding, with a reason on record.

Concord sends nothing outside itself: no email, no bank transfer, no tax filing. Sending a
document to a partner and paying a partner are done by a person; Concord records that they
were done.

### Roles

Every user has one role. The server checks the role on every request; the screens only mirror
it.

| Role | Purpose |
|---|---|
| Viewer | reads the internal screens; changes nothing |
| Operations | loads data, statements and master records; signs the first two approval steps |
| Finance | runs the calculation, releases holds, signs the last two approval steps, generates payouts, records money, changes rates and settings |
| Admin | everything Operations and Finance can do, plus user administration |
| Partner | a partner's own login; reaches only the partner portal, and only its own data |

What each staff role may do (Y = allowed). Every staff role, Viewer included, may read the
internal screens, except the Audit Log (Finance, Admin) and Users & Roles (Admin).

| Action | Operations | Finance | Admin |
|---|---|---|---|
| Upload, re-check, consolidate a policy file; propose an upload layout change | Y | Y | Y |
| Withdraw an upload; confirm a re-listed policy is a different policy; apply a layout change | | Y | Y |
| Run the calculation; confirm a nil or an OD base on a held policy | | Y | Y |
| Send records for approval; sign at Operations check and Review | Y | | Y |
| Sign at Approve and Finance release | | Y | Y |
| Import an insurer statement; record "no statement"; edit statement layouts | Y | Y | Y |
| Release a payout hold | | Y | Y |
| Record a policy cancellation | Y | Y | Y |
| Settle or write off a recovery | | Y | Y |
| Generate, stage, withdraw a partner payout | | Y | Y |
| Upload a partner's signed invoice | Y | Y | Y |
| Record a payment, a TDS deposit, a GST deposit | | Y | Y |
| Raise a partner adjustment; answer a partner request | Y | Y | Y |
| Archive an adjustment | | | Y |
| Change GST %, TDS %, renewal hold %, reconciliation thresholds, document settings | | Y | Y |
| Upload, draft-load or abandon a rate book | Y | Y | Y |
| Activate a loaded rate book; assign a partner's slab | | Y | Y |
| Create a partner; correct its commercial fields; edit partner and insurer aliases; add an insurer | Y | Y | Y |
| Import a partner list for review | Y | Y | Y |
| Commit a reviewed partner list | | Y | Y |
| View and export the audit log | | Y | Y |
| Administer users and roles | | | Y |

Admin may act at any approval step, but the rule that two steps in a row need two different
people applies to Admin as well.

---

## 2. Architecture

```
  Browser
    |  HTTPS (session cookie + CSRF token)
    v
  +----------------------------------------------------------------+
  |  One web service (gunicorn running Django)                     |
  |    WhiteNoise             ->  the built React app  (/, /assets) |
  |    Django REST Framework  ->  the API              (/api/...)   |
  |    Django admin           ->  inspection only      (/admin/)    |
  |                                                                |
  |    views.py   checks the role, reads input, returns JSON       |
  |       |                                                        |
  |    service modules   ingestion, calc_runs + engine, recon,     |
  |       |              approvals, invoices, ledger, ...          |
  |    Django ORM                                                  |
  +-------|--------------------------------------------------------+
          v
  +----------------------------------------------------------------+
  |  Database (SQLite locally, PostgreSQL when hosted)             |
  |    business tables - audit log - document store (file bytes)   |
  +----------------------------------------------------------------+

  Outside the web service, run by a person from a command line:
    scripts/partner_api_pull.py  ->  reads the partner list API
    scripts/partner_api_sync.py  ->  applies it to the partner master
```

How the front end is served

- The React app is built into `frontend/dist`. WhiteNoise serves it at the site root. Any other
  path that is not `/api/`, `/admin/` or `/static/` returns `index.html`, so a link such as
  `/payout` opens the app.
- The app and the API share one address, so the login is a plain session cookie and there is no
  cross-origin (CORS) setup.
- In local development the Vite dev server (port 5173) serves the app and forwards `/api` to
  Django on `127.0.0.1:8000`.

The path of a request

1. The browser calls `/api/...` with the session cookie. For a write it also sends the CSRF
   token in the `X-CSRFToken` header.
2. The API's default rule requires a signed-in internal user. A view that changes data then
   checks the role and answers 403, before reading or writing anything, if it is not allowed.
3. The view calls a service module. The service works inside a database transaction and writes
   an audit row.
4. The view returns JSON. A refusal comes back as 400 or 403 with a sentence in `detail`, which
   the screen shows as it is.

Where files are kept

| File | What is kept |
|---|---|
| Monthly policy file | the file is not kept; each row is stored as a staged row with its raw cells |
| Insurer statement | the file is not kept; each row is stored as a statement row with its raw cells |
| Rate book | the bytes are kept on the load record while it is open or activated; dropped if it is refused or abandoned |
| Payout advice, partner MIS | rendered once when a payout is generated, then stored in the document store |
| Signed invoice (PDF) | stored in the document store against the payout it signs |

The document store keeps bytes in the database by default; one setting moves it to the file
system (chapter 11.3). A stored document cannot be edited; generating a payout again replaces
it. Documents are downloaded through API routes that check the login, never from a public URL.

The audit log: every write adds a row to `AuditLog` with the user, the action, the record, and
the values before and after. The application blocks updates and deletes on that table.

---

## 3. The monthly workflow, end to end

First pick the month in the cycle picker in the top bar. Most screens show the month picked
there. The screens open on July 2026 by default, so set it before you upload or read anything.

### Step 1. Load the month's policies - Business Closure (`/closure`)

Who: Operations, Finance or Admin.

1. Check the month on the upload panel, choose the layout that matches the file, and upload the
   file as it arrived.
2. The back end creates an upload batch, reads the sheet named by the layout, and stores one
   staged row per file row. Each row gets a status and a reason:

   | Status | Meaning |
   |---|---|
   | Valid | ready to load |
   | Duplicate | the same policy with the same values is already in Concord or earlier in this file |
   | Held | cannot be loaded yet (see 4 below) |
   | Error | a required value is missing or unreadable |

3. Required values: policy number, product, insurer, partner, net premium. A policy number that
   Excel stored as a number longer than 15 digits is an Error, because its last digits are lost.
4. A row is Held when: the partner or insurer name is not in the master and has no alias; the
   same policy already exists with different values; the policy was issued after the chosen
   month ended; or the policy number is already in Concord on an earlier month's sheet.
5. To clear a name hold, map the name to an existing record or create the record (on the same
   screen), then press Re-check. Rows are checked again without a new upload. Concord never
   creates a partner or insurer by itself.
6. For a row held as "listed again": if it is the same policy, do nothing; the earlier sheet
   pays it. If it really is a second policy, Finance or Admin presses "Two different policies"
   and gives a reason.
7. The whole file is refused if the sheet is missing, the header row is past the end of the
   sheet, or two columns with the same mapped heading both carry values.

### Step 2. Consolidate - Business Closure

Press Consolidate. Every Valid row becomes a policy for the month. Other rows stay as they are.
Consolidate is refused when the batch has no Valid row. A wrong file can be taken back: Finance
or Admin presses "Withdraw this upload" with a reason. That works only while nothing has been
calculated, approved or matched on its policies.

### Step 3. Run the calculation - Master Payout (`/payout`)

Who: Finance or Admin.

1. Press Run calculation. For every policy of the month the engine finds the rate and computes
   the figures, or holds the policy with a reason.
2. The run never changes a record that is approved, rejected, in the approval chain, in a
   payout, or confirmed by reconciliation. It never computes for a partner marked non-payable.
   The result counts each of these.
3. After the engine, safety checks hold records that look finished but are not safe to pay
   (chapter 5.9).
4. One audit row is written for the run. It can be run again as often as needed.

### Step 4. Clear the holds - Master Payout

Open a held record. The drawer shows the reason and its category.

| Hold | What to do |
|---|---|
| No grid for that month | load and activate the rate book (Grid Loads) |
| Partner has no slab for that month | assign it on Partners |
| A name does not map to a grid row | a developer adds the mapping (chapter 12.2) |
| Missing date, premium or plan type | correct the source file and upload again |
| Zero net premium | Finance or Admin presses "Confirm nil" if nothing is due by rule; otherwise correct the file |
| Motor OD is more than the net premium | Finance or Admin presses "Pay on this OD" if finance pays on that figure; otherwise correct the file |
| Multi-year policy (plan type "MultiYear" or "Fresh Multi-Year", or a multi-year plan sub type) | always held. Finance or Admin presses "Pay on premium / term" (enters the term in years; the file's PT fills it in and must match) or "Pay on the full premium" |
| One policy number under two payable partners in the month | both copies held. Finance or Admin presses "Pay this copy" on the copy that is paid; the other stays held |
| A confirmation was made in error | Finance or Admin presses "Withdraw ..." on the record with a reason (while it is not approved, in approvals or in a payout); it goes back on hold at once |
| A net premium or OD amount was loaded wrongly | Finance or Admin presses "Correct premium" on the record with the reason (while it is not approved, in approvals or in a payout); it goes on hold and the next run prices it |
| A wrong record is already in a generated payout | Finance or Admin presses "Take out of payout" on the record with the reason (not for an approved record; a staged payout is withdrawn to Generated first), corrects it, then generates the payout again |

Then run the calculation again. That is what prices the record.

### Step 5. Reconcile against insurer statements - Reconciliation (`/reconcile`)

Who: Operations, Finance or Admin to import; Finance or Admin to release.

1. Choose the insurer's layout and upload its statement. If an insurer sent several files for
   the month, select all of them in one upload; they are reconciled as one run.
2. For each record of that insurer the back end makes three checks (chapter 5.10) and stores
   Matched, Mismatch or Not found.
3. Anything other than Matched puts a payout hold on the record. The hold carries into later
   months until someone releases it.
4. "Not checked against a statement" lists insurers that sent nothing. If no statement is
   coming, press Record no statement and say why. Those records go on hold; nothing is paid by
   recording it.
5. "Pending payout holds" is Finance's queue: release with a note, or leave held.

### Step 6. Approve - Master Payout, then Approvals (`/approvals`)

1. On Master Payout, Operations or Admin selects calculated records and presses Send for
   approval. Held records cannot be sent.
2. Each record passes four steps: Operations check, Review, Approve, Finance release.
3. At each step the signer may approve, reject, send back, or edit a figure with a written
   reason.
   To pay one policy at a rate other than the grid's, the signer presses Edit figures and
   changes only the rate: Concord works out the gross, GST, TDS and net from it by the same
   formula as every other record. The grid is not changed. If any other figure is typed too,
   every figure is taken exactly as typed and must agree with the rate before it can be
   approved.
4. The same person cannot sign two steps in a row. The person who edited a figure cannot give
   the final sign-off on it.
5. Send back at the first step takes the record out of the chain; the next calculation run
   computes it again.

Reconciliation and approval must both be complete before a payout can be staged.

### Step 7. Generate and stage the payout - Invoices (`/invoices`)

Who: Finance or Admin.

1. Generate builds the partner's payout for the month. It is refused when: the partner has no
   payable policy; a payable record was never checked by a reconciliation run; the partner is
   marked non-payable; or the payout was already staged or has a payment recorded.
2. Generate stores the totals, links the member records, applies the renewal 50% hold where it
   applies, nets open recoveries, adds released adjustments, and freezes two Excel files: the
   payout advice and the partner MIS.
3. Records not yet fully approved are marked on the generated payout. Generating is still
   allowed, so that the gap is seen.
4. Stage marks the payout ready to send. It is refused while any member has not completed
   approval, or when the figures have moved since Generate.
5. Concord sends nothing. A person downloads the files and sends them.
6. Withdraw takes a staged payout back to generated, unless a payment or deposit is recorded.
7. When the partner returns the signed advice, upload the PDF in the payout drawer.

### Step 7a. Release a renewal hold - Renewal holds (`/renewal-holds`)

Who: everyone reads; Finance or Admin releases.

1. The screen lists, as of the month in the top bar, every partner with held money this
   financial year or any Health business in it, with the 30% test for the quarter and for the
   year so far (5.11).
2. Open a partner to see the two tests, the held records, and what a release would pay.
3. For a partner that meets the test and has money held, press Release, write a note and
   confirm. The payout that withheld the money must already be staged; if it is not, the screen
   says which month's payout to stage first. The server tests the 30% again before it writes; if anything moved it refuses and
   releases nothing.
4. The released amount becomes one line on the partner's next payout ("Adjustment - Renewal
   hold release"). Generate that payout on Invoices as in step 7.

### Step 8. Record the payment - Payment Ledger (`/ledger`)

Who: Finance or Admin. Record each bank transfer with its reference and date; a part payment
adds to what is recorded and nothing is overwritten. Record the TDS challan when the TDS is
deposited, and the GST period when a GST-registered partner has deposited GST.

### Step 9. Recoveries and adjustments

- A cancelled policy: open the record on Master Payout and record the cancellation. If it was
  not yet paid, the record is held. If it was paid, a recovery is opened and comes off that
  partner's next payout.
- An amount with no policy behind it (a reward, a correction): raise it on Partner Adjustments
  (`/adjustments`). It passes the same four steps and then prints as its own line on the next
  payout advice.

### Step 10. Reports and month-end checks - Reports & MIS (`/reports`)

1. Master Payout: no record is left calculated that should be approved.
2. Reconciliation: "Not checked against a statement" is empty.
3. Pending payout holds: each remaining hold is one someone chose to keep.
4. Invoices: every payable partner has a staged payout.
5. Ledger: every staged payout has its payment recorded.
6. Audit Log: export the month's timeline if compliance asks for it.

---

## 4. Feature reference, screen by screen

Routes are browser paths. API paths are under `/api/`. "Staff" means Viewer, Operations,
Finance and Admin. Ops = Operations, Fin = Finance.

### 4.1 Login (`/login`)
- Sign in with user name (or email) and password. Staff land on the Dashboard; a Partner login
  lands on the portal.
- API: `auth/me/`, `auth/login/`, `auth/logout/`.

### 4.2 Dashboard (`/dashboard`)
- The month at a glance; read-only; all Staff. Shows key totals, payout by partner, commission
  by insurer, hold ageing (0-30, 31-60, 61-90, over 90 days), a net payable trend, a "needs
  attention" list, and the renewal hold and recovery roll-ups.
- A held record is never added into a payable total; it is counted as on hold.
- API: `dashboard/`, `config/`. Module: `dashboard.py`.

### 4.3 Business Closure (`/closure`)
- Loads the month's policy file. Shows the upload panel, the month's batches, staged rows with
  status and reason, the names the masters do not know, and the upload layouts.
- Actions: Upload, Re-check, Consolidate, map a name or create a partner or insurer, propose a
  layout change (Ops, Fin, Admin); Withdraw this upload, Two different policies, apply a layout
  change (Fin, Admin).
- API: `ingestion/upload/`, `ingestion/batches/...`, `ingestion/rows/<id>/confirm-distinct/`,
  `ingestion/templates/...`, `partners/`, `insurers/`.
- Modules: `ingestion.py`, `batch_retire.py`, `template_edits.py`, `source_templates.py`.

### 4.4 Master Payout (`/payout`)
- Every commission record of the month, and the calculation run. Row status is reconciled,
  pending, hold, mismatch or calculated. The drawer shows the full derivation: premium, rate,
  the grid cell used, GST, TDS, net, the reconciliation result and the record's history.
- Actions: Run calculation (Fin, Admin); Send for approval (Ops, Admin); approve or send back
  several selected records (the role that owns each record's step); Confirm nil and Pay on this
  OD (Fin, Admin); Record cancellation (Ops, Fin, Admin).
- API: `payouts/`, `payouts/run/`, `payouts/<id>/`, `payouts/<id>/confirm-hold/`,
  `approvals/records/<id>/submit/` and `decide/`, `recoveries/cancellations/`.
- Modules: `payouts.py`, `calc_runs.py`, `engine.py`, `hold_confirm.py`.

### 4.5 Reconciliation (`/reconcile`)
- Checks our figures against insurer statements. Shows the import panel, the latest result for
  every record of the month, the insurers not yet checked, and the pending payout holds.
- Actions: import a statement, record "no statement" (Ops, Fin, Admin); release a hold (Fin,
  Admin).
- API: `recon/upload/`, `recon/runs/`, `recon/standing/`, `recon/no-statement/`, `recon/holds/`,
  `recon/items/<id>/release/`. Modules: `recon.py`, `misfile.py`, `recon_config.py`.

### 4.6 Approvals (`/approvals`)
- The four-step sign-off, as a work queue across months. Shows the steps with counts, the queue
  for a step, and a review pane with the same derivation as the Master Payout drawer.
- Actions: approve, reject, send back, edit a figure - each only for the role that owns the
  step. An edit that changes only the rate has its other figures worked out by the formula.
- API: `approvals/overview/`, `approvals/queue/`, `approvals/records/<id>/decide/` and
  `history/`. Module: `approvals.py`.

### 4.7 Reports & MIS (`/reports`)
- Reports with partner, insurer and product filters and an Excel export each; all Staff read.
  Reports: Partner Payout MIS; Insurance Company Commission; Pending Payout; Error Report; GST &
  TDS; Zero-Payout Sweep; Recovery Amount. Also a Master Payout export of 36 columns.
- The Insurance Company Commission report is the gap analysis: referral paid out against
  commission received, with the margin, per insurer. Its Excel export has a second sheet,
  "Policies", with the same comparison one line per policy (statement result, payout hold and
  reason included). An empty cell there means the figure is not there yet, never zero.
- Actions on the Recovery report: Settle directly, Write off (Fin, Admin).
- API: `reports/`, `reports/<key>/`, `reports/<key>/export/`, `reports/master-payout/export/`,
  `recoveries/<id>/settle-direct/`, `recoveries/<id>/write-off/`.
- Modules: `reports.py`, `reports_export.py`, `zero_sweep.py`, `recoveries.py`.

### 4.8 Invoices (`/invoices`)
- One payout per partner per month. Shows each partner as generated, staged, not generated or
  on hold, the reason when Generate is not offered, the totals, both documents, and a log of
  staged payouts.
- Actions: Generate, Stage, Withdraw (Fin, Admin); upload the signed invoice (Ops, Fin, Admin);
  download documents (all Staff).
- API: `invoices/`, `invoices/send-log/`, `invoices/partner/<id>/` with `generate/`, `stage/`,
  `withdraw/`, `signed/`, `<mis|invoice>/` and `<mis|invoice>/export/`.
- Modules: `invoices.py`, `invoices_export.py`, `payout_holds.py`, `payout_carry.py`,
  `documents.py`, `document_config.py`.

### 4.9 Payment Ledger (`/ledger`)
- What happened to each payout after it was generated. One row per payout with three tracks -
  payment, TDS deposit, GST deposit - the balance payable and the entry's history.
- Actions: record a payment, a TDS deposit, a GST deposit; reset a payment recorded wrongly
  back to pending, with the reason (Fin, Admin).
- API: `ledger/`, `ledger/batch/<id>/payment/`, `payment/reset/`, `tds/`, `gst/`. Module:
  `ledger.py`.

### 4.10 Partner Adjustments (`/adjustments`)
- An amount owed to a partner that belongs to no policy. Shows the month's adjustments (draft,
  in chain, released, rejected, archived), each with its figures and history, and at the foot
  the requests partners raised on the portal.
- The user enters the gross amount before GST. The server computes GST, TDS and net with the
  same rule as a policy.
- Actions: raise or edit a draft (Ops, Fin, Admin); submit (only the person who raised it);
  approve or reject at each step (the step's role, never the person who raised it); archive
  (Admin); answer a partner request (Ops, Fin, Admin).
- API: `adjustments/`, `adjustments/<id>/` with `submit/`, `decide/`, `archive/`;
  `adjustments/tickets/`. Modules: `adjustments.py`, `adjustment_lines.py`, `portal.py`.

### 4.11 Notifications (`/notifications`)
- An in-app feed: reconciliation mismatches, released and aged holds, uploads consolidated or
  failed, approval decisions. Every row is "staged"; nothing is sent by email or any channel.
- Actions: mark read, mark all read (all Staff). API: `notifications/...`.
  Module: `notifications.py`.

### 4.12 Rate Grids (`/rate-grids`)
- Read-only view of the grid the engine prices from: every version with its status, the one
  that applies per product and slab for the month, its cells and rates, the banding rules, the
  name mappings and the motor basis matrix.
- API: `grids/catalog/`, `grids/catalog/versions/<id>/`. Module: `grid_catalog.py`.

### 4.13 Grid Loads (`/grid-loads`)
- Loads a new month's rate book: upload against a declared book shape (the file is checked,
  nothing is written), review, load as draft, review, activate. A load can be abandoned with a
  reason.
- Who: upload, draft, abandon - Ops, Fin, Admin. Activate - Fin, Admin. Motor needs a second
  explicit confirmation at activation.
- API: `grids/loads/`, `grids/loads/<id>/` with `draft/`, `activate/`, `abandon/`.
  Modules: `grid_month_load.py`, `grid_loader.py`, `grid_parse_specs.py`.

### 4.14 MIS Mappings (`/mis-mappings`)
- How to read each insurer's statement: sheet, header row, the columns for policy number,
  premium and commission, the insurer the file belongs to, and any rule for how that insurer
  writes policy numbers.
- Actions: create, edit, archive, restore (Ops, Fin, Admin). There is no hard delete.
- API: `recon/mappings/`, `recon/mappings/<id>/`, `insurers/`. Module: `recon.py`.

### 4.15 Vendor Sync (`/vendor-sync`)
- Review of a partner list before it touches the partner master. Every row is classified as
  New, Matched, Conflict or Error.
- Actions: import a JSON list (Ops, Fin, Admin); commit (Fin, Admin). Commit only adds: it
  creates new partners and fills values the master lacks. A conflict is never applied.
- API: `vendors/sync/`, `vendors/sync/import/`, `vendors/sync/<id>/` and `commit/`.
  Module: `vendor_sync.py`.

### 4.16 Partners (`/partners`)
- The partner master: name, code, partner type, GST registration, TDS basis, GST state,
  GSTIN, PAN, registered address, aliases, slab history, and whether the partner is payable.
- Actions on this screen: add or remove an alias (Ops, Fin, Admin); assign a slab from a month
  (Fin, Admin); and, under "On the documents", Edit document details - the GSTIN, PAN and
  registered address the payout advice prints for the partner (Ops, Fin, Admin). A PAN must be
  ten characters in the PAN shape; anything left blank prints "Not on record".
- A new partner is created from Business Closure, on the held name, or by the partner list sync
  (chapter 9.1).
- Edit payout details (Ops, Fin, Admin) corrects partner type, GST registration and TDS basis
  on an existing partner, through the same audited route (`PATCH partners/<id>/`). It does not
  re-price records already computed; the drawer shows the server's warning naming the months to
  run again. The GST state has no form in this build (the same route takes it).
- Payout shows Paid or NON-PAYABLE with the reason. Stop payouts / Restart payouts (Fin,
  Admin; `POST partners/<id>/payable/`, `partners.set_payable`) switches it, audited both ways;
  stopping needs the reason and the reply names records that already exist.
- API: `partners/`, `partners/<id>/`, `partners/<id>/aliases/`, `partners/<id>/slab/`,
  `partners/slabs/`. Modules: `partners.py`, `partner_slabs.py`.

### 4.17 Calculation Config (`/calc-config`)
- The dated settings: GST %, TDS % per basis and renewal hold %, each with its history; the
  motor basis matrix (read-only); and, in separate sections, the reconciliation thresholds and
  the document settings.
- Action: add a new dated value (Fin, Admin). A value is never edited in place; the old value
  stays as history.
- API: `config/`, `config/history/`, `config/append/`, `recon/config/...`,
  `documents/config/...`. Modules: `config_service.py`, `recon_config.py`, `document_config.py`.

### 4.18 Users & Roles (`/users`)
- Admin only. The user list and a permission table built from the live rules.
- Actions: activate or deactivate a user, change a role, link a Partner login to its partner.
  You cannot deactivate yourself or change your own role; the last active Admin cannot be
  removed. The screen does not create users or set passwords (chapter 11.5).
- API: `users/`, `users/<id>/active/`, `role/`, `partner/`. Module: `users.py`.

### 4.19 Audit Log (`/audit`)
- Admin and Finance only. Every act, newest first, with filters for action, record type, user
  and date, and the before and after values. Export as CSV; an export that is too large is
  refused until the filter is narrowed.
- API: `audit/`, `audit/export/`. Module: `audit.py`.

### 4.20 Partner portal (`/portal`, `/portal/adjustments`)
- A partner's own view; a Partner login sees nothing else. Shows the partner's own policies,
  the payouts prepared for it with the frozen documents, its released adjustments and its own
  requests.
- Action: raise a request in words. A request never changes money; staff answer it on Partner
  Adjustments.
- API: `portal/summary/`, `portal/document/`, `portal/adjustments/`, `portal/tickets/`.
  Module: `portal.py`.

### 4.21 Search (top bar)
- Finds policies by number, and partners and insurers by name or alias. API: `search/`.
  Module: `search.py`.

### 4.22 Renewal holds (`/renewal-holds`)
- Purpose: show who has earned the withheld half of the renewal 50% hold back, and release it.
- Who: all Staff read. Finance and Admin release; for other roles the Release button is absent.
- Shows: four summary figures (partners with held money, held in all, how many meet the 30%
  now, what could be released); a filter (All, Meets 30%, Does not meet, Released, Cannot be
  tested); one row per partner with the share of fresh business for the quarter and the year
  so far, the result, the amount held and what a release would pay.
- The drawer shows both tests line by line (total Health premium, fresh premium counted, of
  which portability and Top Up, fresh left out under the 5 lakh sum insured, the share against
  the 30% needed), the held records grouped by quarter, and the gross, GST, TDS and net of a
  release.
- Action: Release, with a required note (up to 500 characters). One partner at a time. There is
  no bulk release and no reversal on the screen.
- API: `payouts/renewal-holds/`, `payouts/renewal-holds/<partner id>/`,
  `payouts/renewal-holds/release/`.
- Modules: `hold_release.py` (the screen's data and the release), `partner_period.py` (the
  measurement), `adjustments.py` (the line that pays it).

---

## 5. Finance rules

### 5.1 The formula

The calculation lives in `backend/core/engine.py`. That part of the file is frozen: a check
fails if it is edited. The steps, as the file states them:

```
gross_referral = net_premium x referral_rate% / (1 + gst%)
gst_amount     = gross_referral x gst%     (only if the partner is GST-registered)
final_referral = gross_referral + gst_amount
tds_amount     = gross_referral x tds%
net_payable    = final_referral - tds_amount
```

- The rate in the grid includes GST. So the fee before GST is the premium times the rate,
  divided by (1 + GST %). This division applies to every partner.
- TDS is taken on the gross referral before GST, not on the amount including GST.
- For motor rows priced on OD, the OD premium is used in place of the net premium (5.7).

### 5.2 GST

- A GST-registered partner gets GST added on the gross referral.
- A partner that is not GST-registered gets the gross referral with no GST added. Its GST
  amount is stored as 0.00.
- The GST % is needed for every partner, because of the division above. If no GST % is set for
  the date, the policy is held.
- On the payout advice the GST is shown as CGST and SGST when the partner's state equals the
  broker's own state, and as IGST when it differs. If either state is not on record the split
  is left off and the document says so. The GST amount and the net are the same in all cases.

### 5.3 TDS

- The TDS % depends only on the partner's TDS basis, Organisation or Individual. Each has its
  own dated value in Calculation Config. GST registration does not decide the TDS basis.
- If no TDS % is set for the partner's basis and date, the policy is held. A negative GST % or
  TDS % also holds it. Zero is allowed.

### 5.4 Partner type and slab

- A partner reads the grid of its slab. There are two slabs today: Type 1 (Regular, the 70%
  slab) and Type 2 (SAAS, the 85% slab).
- The slab's share is already inside each grid rate. The engine does not multiply by 70% or 85%
  again.
- A slab is assigned to a partner from a month. The assignment in force on the policy date is
  used. A partner with dated assignments but none on or before the policy date is held; Concord
  never borrows another slab.

### 5.5 Finding the rate

Done by `rate_resolver.py`. It selects a rate; it computes no money.

1. Date: the policy issue date, or the start date if there is none. With no date the policy is
   held.
2. Slab: the partner's slab on that date.
3. Grid version: the latest active version for that product and slab that took effect on or
   before the date. A draft or archived version is never used.
4. Cell: each product has its own dimensions (for example business type, insurer row,
   sum-insured band, premium paying term). The policy's values are turned into grid tokens and
   matched to one cell.
5. Rules above the grid can force a hold, force nil, force a flat rate, or add or subtract
   percentage points.

Two inputs are derived by declared rules rather than read from one column:

- Health, the row shared by SBI, New India, United and National: it is priced by the
  customer's age and the sum assured together. Below 10 lakh one heading applies whatever the
  age. At 10 lakh and above the AGE column of the policy file decides: under 45, 45 to 59, or
  above 60. Age 60 exactly falls in no heading and is held. A blank or unreadable age at 10
  lakh and above is held (`health_age_band.py`).
- Motor, passenger vehicles (vehicle type `CV - PCV` or `PCV`): the row is picked by the
  Total Passengers figure: 4 or 5 take the "4 to 6" row, 7 or more the "6 and above" row,
  exactly 6 is paid only if both rows carry the same rate, and a missing or smaller figure is
  held (`motor_vehicle_rows.py`).

The result is exactly one rate, or a hold with one category and a reason. There is no best
guess. A blank or dash in the rate book means "no cell": a policy that needs it is held, not
paid at zero. A rate of 0 written in the book is a real zero. Names are matched exactly; a
policy value the grid does not know is held until a mapping is added.

### 5.6 Transaction type

| Read as | Source spellings | Effect |
|---|---|---|
| Fresh | Fresh; Fresh Multi-Year; MultiYear; Top Up | priced at the Fresh rate |
| Portability | Portability; Port | priced at the Portability rate |
| Renewal | Renewal | priced at the Renewal rate |
| Code change | Code change | pays nil, as an explicit zero with the reason recorded |

Any other plan type, or a blank, holds the policy.

### 5.7 Motor: OD, TP and net premium

Which premium the motor rate multiplies is set by a dated matrix:

| Vehicle type | Bundle | OD | Package / Comprehensive | TP |
|---|---|---|---|---|
| Private car | OD | OD | OD | Net |
| Two wheeler | Net | Net | Net | Net |
| Commercial vehicle | Net | Net | Net | Net |
| MISD / PCV | Net | Net | Net | Net |

A motor policy is held when: its vehicle type or policy type cannot be read; the matrix has no
entry for it on that date; the grid cell and the matrix disagree about the basis; the basis is
OD and the OD amount is missing or zero; or the OD amount is more than the net premium, unless
Finance has recorded that it pays on that OD.

### 5.8 Rounding

All steps are carried at full precision. Each stored figure is rounded to paise, half up, from
its own full-precision value. GST and TDS are taken on the unrounded gross. Because each figure
is rounded on its own, the stored gross plus the stored GST may differ from the stored final by
up to one paise. Where a document's columns must add up exactly, it shows a separate rounding
adjustment line; the net is never adjusted.

### 5.9 Holds

A held record has no money figures. It has status HOLD, a reason and, when the hold came from
the rate lookup, a category:

| Category | Meaning |
|---|---|
| VERSION | no grid version for the date |
| SLAB | the partner has no slab for the date |
| DIMENSION | a required policy value is missing |
| MEMBERSHIP | a name has no mapping to a grid row, or more than one |
| BAND | a number falls in no band, or in more than one |
| MATCH | no single cell or rule could be selected |
| OVERRIDE_INPUT | a rule could apply but the value that decides it is missing |
| RULE_GATE | a rule that forces a hold has fired |
| MODIFIER | an adjustment to the rate could not be worked out, or took it below zero |
| BASIS | OD basis without a usable OD amount |
| CONFIG | GST or TDS setting missing |
| GUARD | a negative or corrupt value |
| BASE | net premium missing or negative |

A hold raised by the engine before the rate lookup (unknown plan type, no date, missing
premium) may carry a reason with no category.

After the engine, the calculation run applies safety checks and turns a finding into a hold:

| Check | Holds a record when |
|---|---|
| Zero payout | the premium is positive but the payout is zero, and no rule explains it |
| Zero premium | the net premium is exactly zero and no rule or confirmation explains it |
| Twin premium | the same policy number sits under another partner in the month with a different premium |
| Fire remark | a Fire policy priced on the preferred row carries a remark nobody has read |
| Multi-year base | a multi-year policy was priced on a base not confirmed for that policy |
| Cancellation | the policy has been recorded as cancelled and is not yet paid |
| Personal accident | personal accident business under Health was not priced from the personal accident row |

These checks are applied again when a record is approved. Other kinds of hold: a staged row can
be Held (chapter 3, step 1); a reconciliation result other than Matched puts a payout hold on
the record (5.10); the renewal 50% hold withholds part of a payout (5.11); and a partner marked
non-payable is never computed and never paid, though its policies still load and report.

### 5.10 Reconciliation

For each record in the run, three checks:

1. Is there a statement row for this policy?
2. Does the insurer's premium equal ours? A tolerance in rupees can be set; the default is 0,
   an exact match.
3. Is the commission received from the insurer more than the net payable to the partner?

| Result | When | Effect |
|---|---|---|
| Matched | checks 2 and 3 both pass | no hold; the insurer's commission is stored on the record |
| Mismatch | a statement row exists but check 2 or 3 fails, or the rows are ambiguous | payout hold |
| Not found | no statement row for the policy | payout hold |

- A value that cannot be confirmed (a missing premium, a missing commission) is left empty and
  the record is held. It is never treated as a pass.
- If two records share one policy number and insurer in the month, both are held, because one
  statement row cannot be split between them.
- Rows that the layout marks as separate postings of one policy are added together.
- The file is read only through the chosen layout. Which statement column counts as "commission
  received" is part of each insurer's layout.
- A payout hold stays open and carries month to month. Finance or Admin releases it with a
  note. A new reconciliation replaces the earlier open result for that record.
- The calculation run does not touch a record that is Matched or whose hold was released.
- Insurers with no statement: recording "no statement" writes a Not found result for each of
  that insurer's waiting records and holds them. Finance then releases or keeps each one.

### 5.11 The renewal 50% hold

There are two separate mechanisms.

a) In the engine. If a partner has the "renewal hold" flag set on its master record, a Renewal
   policy of that partner is held in full by the calculation.

b) At payout. When a payout is generated, Concord looks at the partner's Health business for
   that month:
   - Candidates are payable Health Renewal records with a positive gross.
   - If the partner has at least one Fresh Health policy in the month, there is no hold. A
     Portability, a Code change, a Top Up or an unreadable plan type does not count as Fresh
     for this test.
   - Otherwise the renewal hold % from Calculation Config is withheld from the gross of each
     candidate. GST and TDS are then computed on the part actually paid.
   - If the rule applies and no renewal hold % is set for the month, Generate is refused. The
     payout is never paid in full by accident. A value of 0 means nothing is held.
   - The stored record keeps its full figures. The withheld amount is stored separately and
     both documents print it.

Releasing the withheld part. The test: Fresh Health business is at least 30% of the partner's
total Health business by net premium, over the financial quarter or over the financial year so
far, whichever is met first (quarters start in April). A Fresh policy counts only when its sum
insured is 5,00,000 or more. A Portability and a Top Up count as Fresh for this measure.

- Met by the quarter: that quarter's withheld amounts are released.
- Met by the year so far: the whole year's withheld amounts are released, earlier quarters
  included.
- A period in which a net premium is negative cannot be tested; nothing is released on it.

The release is an act of Finance or Admin on the Renewal holds screen, one partner at a time,
with a note. At that moment the server measures again and re-reads the withheld rows; if the
partner no longer meets the test, or nothing is withheld, or the figures moved since the screen
was loaded, it refuses and writes nothing.

What a release writes: each withheld row is marked released, with the fresh policy that
justified it, the time and the note; one adjustment line of kind "Renewal hold release" is
created for the partner, already released, whose gross is the total being released and whose
GST and TDS are worked out on that amount by the same formula as any adjustment (5.12); and one
audit entry. The line is paid on the partner's next payout as its own line. There is no
separate payout for it, and no reversal on the screen. `scripts/release_report.py` prints the
same measurement for every partner without releasing anything.

### 5.12 Payout, recoveries and adjustments

- A payout's totals are the sum of its members' figures, added up in the application.
- A record belongs to one payout only. A record released after its month's payout was closed
  is paid with the partner's next payout.
- A recovery is the amount that was paid on a cancelled policy. It is due from the month after
  the cancellation. At Generate, open recoveries are taken oldest first; each is taken whole if
  it fits in the payout's net, and never split. What does not fit waits. After two months
  without being taken it is flagged for direct recovery; Finance settles it by hand or writes
  it off.
- Amount payable = net payable minus recoveries applied.
- A released adjustment is extra referral fee. Its gross, GST, TDS and net are added into the
  payout's totals and it prints as its own line.

### 5.13 The ledger

- One ledger entry per payout.
- A payment needs a reference and a date, cannot be dated in the future, and cannot exceed the
  amount payable. "Paid" must settle it exactly; less is "Partial". Further transfers add up. A
  payout recorded as paid in full takes no more.
- A wrong payment record is not edited. It is reset by a command, with a reason (chapter 12.2).
- A TDS deposit needs the challan reference. A GST deposit needs the period and can be recorded
  only for a GST-registered partner.

---

## 6. Data flow

```
 Excel policy file
      |  upload (Business Closure)
      v
 IngestionBatch  --has many-->  IngestionRow      raw cells, status, reason
      |  consolidate (Valid rows only)
      v
 Policy               one per insurer + policy number + issue date + customer name
      |  calculation run (engine + rate resolver)
      v
 CommissionRecord     one per policy: rate, gross, GST, final, TDS, net; status
      |               CALCULATED or HOLD; reason; the grid cell used
      +--> Approval            one row per decision; the record ends APPROVED or REJECTED
      +--> ReconciliationItem  one per record per run, from ReconciliationRun + InsurerMisRow
      |                        (the insurer statement uploaded on Reconciliation)
      v
 PayoutBatch          one per partner per month: the four totals and a status
      |   + Invoice            the payout's invoice record
      |   + Document           frozen payout advice, partner MIS, signed invoice
      |   + CommissionHold     renewal 50% withheld amounts
      |   + Recovery, AdjustmentEntry   linked when applied to the payout
      v
 PaymentLedgerEntry   payment, TDS deposit, GST deposit - recorded facts

 Every step writes AuditLog rows; some write Notification rows.
```

Reference data read along the way: names (`Partner`, `PartnerAlias`, `Insurer`,
`InsurerAlias`); file layouts (`SourceTemplate`, `MisColumnMapping`); rates (`PartnerSlab`,
`PartnerSlabAssignment`, `RateGridVersion`, `RateGridCell`, `RateDimension`, `BandScheme`,
`MembershipTable`, `RateRule`, `MotorBasisRule`); settings (`CalcConfig`, `ReconConfig`,
`DocumentConfig`).

---

## 7. Database structure

All tables belong to one Django app, `core`. A table's name is `core_` plus the model name in
lower case. The schema is defined by the migration files in `backend/core/migrations/`; never
change the schema by hand. Common patterns: dated settings and grids are never edited in place
(a new row is added and the old one archived); a money column that is not yet known is empty,
never 0; most links block deletion of a row that is in use.

| Area | Model | Purpose | Key links |
|---|---|---|---|
| Users | User | a login with its role | optional Partner (for a portal login) |
| Masters | Partner | referral partner: name, code, type, GST registration, TDS basis, state, GSTIN, PAN, registered address, payable flag | optional PartnerSlab |
| Masters | PartnerAlias | another spelling of a partner's name | Partner |
| Masters | Insurer | insurer master | - |
| Masters | InsurerAlias | another spelling of an insurer's name | Insurer |
| Masters | PartnerSlab | a slab (Type 1, Type 2) | - |
| Masters | PartnerSlabAssignment | which slab a partner reads from a month | Partner, PartnerSlab |
| Grids | RateGridVersion | one whole grid: a product, a slab, a month; draft, active or archived | PartnerSlab |
| Grids | RateGridCell | one rate, keyed by the dimensions it applies to | RateGridVersion |
| Grids | RateDimension | the dimensions a product's grid uses | - |
| Grids | BandScheme | turns a number into a band label | - |
| Grids | BandInterval | one range of a band scheme | BandScheme |
| Grids | MembershipTable | maps a name to a grid group, per product and month | - |
| Grids | MembershipEntry | one mapping in a membership table | MembershipTable |
| Grids | RateRule | a rule above the grid: force hold, nil, flat rate, or a delta | - |
| Grids | MotorBasisRule | one cell of the motor OD / net matrix | - |
| Grids | GridLoadBatch | one "load a month's rate book" act, with the file and its check report | PartnerSlab, User |
| Grids | RateGrid | the older flat rate table; kept, not used for pricing | - |
| Settings | CalcConfig | dated GST %, TDS % per basis, renewal hold % | - |
| Settings | ReconConfig | dated premium tolerance and hold ageing days | - |
| Settings | DocumentConfig | dated text printed on documents: entity name, its registered address, GSTIN and PAN, home state code, HSN/SAC code, payment terms | - |
| Ingestion | SourceTemplate | a named column layout for a policy file | - |
| Ingestion | TemplateProposal | a proposed layout change awaiting review | SourceTemplate, User |
| Ingestion | IngestionBatch | one upload for a month | SourceTemplate, User |
| Ingestion | IngestionRow | one staged file row: raw cells, parsed values, status, reason | IngestionBatch, Policy |
| Ingestion | Policy | one policy | Partner, Insurer, IngestionBatch |
| Calculation | CommissionRecord | the computed result for one policy | Policy (one to one), RateGridCell, PayoutBatch |
| Approvals | Approval | one approval decision, with before and after values for an edit | Policy, User |
| Reconciliation | MisColumnMapping | how to read one insurer's statement | Insurer |
| Reconciliation | ReconciliationRun | one statement import for a month | User |
| Reconciliation | InsurerMisRow | one staged statement row | ReconciliationRun |
| Reconciliation | ReconciliationItem | the result for one record in one run; the payout hold and its release | CommissionRecord, InsurerMisRow |
| Payouts | PayoutBatch | one partner's payout for a month | Partner |
| Payouts | Invoice | the payout's invoice record | PayoutBatch |
| Payouts | CommissionHold | an amount withheld from a record at payout; when released, the adjustment line that pays it, the fresh policy that justified it and the time | CommissionRecord, PayoutBatch, optional AdjustmentEntry, Policy |
| Payouts | Document | a stored file: payout advice, partner MIS, signed invoice | PayoutBatch, Partner |
| Payouts | PaymentLedgerEntry | payment, TDS deposit and GST deposit facts | PayoutBatch (one to one) |
| Payouts | PolicyCancellation | the fact that a policy was cancelled | Policy (one to one), CommissionRecord |
| Payouts | Recovery | the money to come back after a cancellation | PolicyCancellation, Partner, PayoutBatch |
| Payouts | AdjustmentEntry | an amount owed to a partner with no policy behind it: a reward, a correction, or a released renewal hold | Partner, PayoutBatch, optional Policy, User |
| Payouts | AdjustmentDecision | one approval decision on an adjustment | AdjustmentEntry, User |
| Payouts | AdjustmentTicket | a partner's request raised on the portal | Partner, User |
| Partner list | VendorSyncBatch | one imported partner list | User |
| Partner list | VendorRow | one row of it, classified against the master | VendorSyncBatch, Partner |
| Audit | AuditLog | append-only record of every act: user, action, record, before, after | User |
| Audit | Notification | an in-app event; status is always "staged" | optional CommissionRecord, User |

Fixed lists of values, defined once in `backend/core/models.py`:

| List | Values |
|---|---|
| Product | HEALTH, MOTOR, LIFE, SME, TRAVEL |
| Role | ADMIN, OPERATIONS, FINANCE, VIEWER, PARTNER |
| Approval step | OPERATIONS, REVIEW, APPROVE, RELEASE |
| Approval decision | APPROVE, REJECT, SEND_BACK, EDIT |
| Commission status | CALCULATED, HOLD, APPROVED, REJECTED |
| Staged row status | VALID, CONSOLIDATED, ERROR, DUPLICATE, HELD |
| Upload batch status | UPLOADED, VALIDATED, CONSOLIDATED, FAILED |
| Reconciliation result | MATCHED, MISMATCH, NOT_FOUND |
| Payout hold state | OPEN, RELEASED, SUPERSEDED |
| Payout status | DRAFT, GENERATED, STAGED, SENT, PAID (SENT and PAID are declared but never set by the current code) |
| Ledger payment status | PENDING, PAID, PARTIAL |
| Grid version status | DRAFT, ACTIVE, ARCHIVED |
| Recovery status | NOTHING_PAID, OPEN, APPLIED, RECOVERED_DIRECT, WRITTEN_OFF |
| Adjustment status | DRAFT, IN_CHAIN, RELEASED, REJECTED, ARCHIVED |
| Partner type; TDS basis | TYPE_1, TYPE_2; ORGANISATION, INDIVIDUAL |

---

## 8. API reference

All paths are under `/api/`. Requests and responses are JSON, except file uploads (multipart
form) and file downloads. "Staff" = any signed-in Viewer, Operations, Finance or Admin user.

| Area | Method | Path | Purpose | Who |
|---|---|---|---|---|
| Session | GET | `health/` | is the service up; which build is running | anyone |
| Session | GET | `auth/me/` | the current user, or "not signed in" | anyone |
| Session | POST | `auth/login/` | sign in | anyone (10 per minute) |
| Session | POST | `auth/logout/` | sign out | signed-in user |
| Session | GET | `search/` | find policies, partners, insurers | Staff |
| Settings | GET | `config/` | GST and TDS values in force for a month | Staff |
| Settings | GET | `config/history/` | every version of the calculation settings; the motor matrix | Staff |
| Settings | POST | `config/append/` | add a dated calculation setting | Fin, Admin |
| Settings | GET | `recon/config/` | reconciliation thresholds | Staff |
| Settings | POST | `recon/config/append/` | add a dated threshold | Fin, Admin |
| Settings | GET | `documents/config/` | document settings | Staff |
| Settings | POST | `documents/config/append/` | add a dated document setting | Fin, Admin |
| Grids | GET | `grids/catalog/` | grid versions, bands, mappings, motor matrix | Staff |
| Grids | GET | `grids/catalog/versions/<id>/` | one version with its cells | Staff |
| Grids | GET, POST | `grids/loads/` | list rate book loads; POST uploads and checks a rate book | GET Staff; POST Ops, Fin, Admin |
| Grids | GET | `grids/loads/<id>/` | one load with its check report | Staff |
| Grids | POST | `grids/loads/<id>/draft/` | load it as draft | Ops, Fin, Admin |
| Grids | POST | `grids/loads/<id>/activate/` | make it active | Fin, Admin |
| Grids | POST | `grids/loads/<id>/abandon/` | close it unused | Ops, Fin, Admin |
| Grids | GET | `grids/` | the older flat rate table (not used by the screens) | Staff |
| Grids | POST | `grids/upload/` | add rows to the older flat rate table (not used by the screens) | Fin, Admin |
| Grids | GET | `grids/resolve/` | the rate that would apply to one policy, or its hold (not used by the screens) | Staff |
| Policies | POST | `ingestion/upload/` | upload a policy file | Ops, Fin, Admin |
| Policies | GET | `ingestion/batches/` | uploads for a month | Staff |
| Policies | GET | `ingestion/batches/<id>/` | one upload with its rows | Staff |
| Policies | POST | `ingestion/batches/<id>/revalidate/` | check the staged rows again | Ops, Fin, Admin |
| Policies | POST | `ingestion/batches/<id>/consolidate/` | turn valid rows into policies | Ops, Fin, Admin |
| Policies | POST | `ingestion/batches/<id>/retire/` | withdraw the upload | Fin, Admin |
| Policies | POST | `ingestion/rows/<id>/confirm-distinct/` | confirm a re-listed row is a different policy | Fin, Admin |
| Policies | GET | `ingestion/templates/` | active upload layouts | Staff |
| Policies | POST | `ingestion/templates/sample/` | read a sample file's headings | Ops, Fin, Admin |
| Policies | GET, POST | `ingestion/templates/proposals/` | layouts and proposals; POST proposes a layout change | GET Staff; POST Ops, Fin, Admin |
| Policies | GET | `ingestion/templates/proposals/<id>/` | one proposal | Staff |
| Policies | POST | `ingestion/templates/proposals/<id>/apply/` | apply it | Fin, Admin |
| Policies | POST | `ingestion/templates/proposals/<id>/discard/` | discard it | Ops, Fin, Admin |
| Calculation | GET | `dashboard/` | the month's summary | Staff |
| Calculation | GET | `payouts/` | the month's commission records | Staff |
| Calculation | POST | `payouts/run/` | run the calculation for a month | Fin, Admin |
| Calculation | GET | `payouts/<id>/` | one record with its full derivation | Staff |
| Calculation | POST | `payouts/<id>/confirm-hold/` | confirm a nil or an OD base | Fin, Admin |
| Renewal holds | GET | `payouts/renewal-holds/` | who meets the 30% test as of a month; what is held | Staff |
| Renewal holds | GET | `payouts/renewal-holds/<partner id>/` | one partner: both tests, the held records, what a release pays | Staff |
| Renewal holds | POST | `payouts/renewal-holds/release/` | release one partner's held amounts, with a note | Fin, Admin |
| Approvals | GET | `approvals/overview/` | the steps, counts, and what this user may sign | Staff |
| Approvals | GET | `approvals/queue/` | records waiting at one step | Staff |
| Approvals | POST | `approvals/records/<id>/submit/` | send a record for approval | Ops, Admin |
| Approvals | POST | `approvals/records/<id>/decide/` | approve, reject, send back or edit | the role that owns the record's step |
| Approvals | GET | `approvals/records/<id>/history/` | the record's decisions | Staff |
| Reconciliation | POST | `recon/upload/` | import one or more statement files and reconcile | Ops, Fin, Admin |
| Reconciliation | GET | `recon/runs/` | runs for a month | Staff |
| Reconciliation | GET | `recon/runs/<id>/` | one run | Staff |
| Reconciliation | GET | `recon/standing/` | the latest result for every record of a month | Staff |
| Reconciliation | GET, POST | `recon/no-statement/` | records no run has checked, by insurer; POST records that an insurer sent no statement | GET Staff; POST Ops, Fin, Admin |
| Reconciliation | GET | `recon/holds/` | open payout holds | Staff |
| Reconciliation | POST | `recon/items/<id>/release/` | release a hold | Fin, Admin |
| Reconciliation | GET, POST | `recon/mappings/` | statement layouts; POST creates one | GET Staff; POST Ops, Fin, Admin |
| Reconciliation | PATCH | `recon/mappings/<id>/` | edit, archive or restore a layout | Ops, Fin, Admin |
| Reconciliation | GET, POST | `insurers/` | active insurers; POST creates one | GET Staff; POST Ops, Fin, Admin |
| Reconciliation | POST | `insurers/<id>/aliases/` | add an insurer alias | Ops, Fin, Admin |
| Reconciliation | DELETE | `insurers/<id>/aliases/<alias_id>/` | remove an insurer alias | Ops, Fin, Admin |
| Payouts | GET | `invoices/` | one row per partner for the month | Staff |
| Payouts | GET | `invoices/send-log/` | staged payouts | Staff |
| Payouts | GET | `invoices/partner/<id>/` | one partner's payout detail | Staff |
| Payouts | POST | `invoices/partner/<id>/generate/` | generate the payout | Fin, Admin |
| Payouts | POST | `invoices/partner/<id>/stage/` | mark it ready to send | Fin, Admin |
| Payouts | POST | `invoices/partner/<id>/withdraw/` | take a staged payout back | Fin, Admin |
| Payouts | GET, POST | `invoices/partner/<id>/signed/` | download the signed invoice; POST uploads it (PDF) | GET Staff; POST Ops, Fin, Admin |
| Payouts | GET | `invoices/partner/<id>/<mis or invoice>/` | preview a document | Staff |
| Payouts | GET | `invoices/partner/<id>/<mis or invoice>/export/` | download it as Excel | Staff |
| Ledger | GET | `ledger/` | ledger rows for the month | Staff |
| Ledger | POST | `ledger/batch/<id>/payment/` | record a payment | Fin, Admin |
| Master Payout | POST | `payouts/<id>/correct-premium/` | correct the policy's net premium or OD amount behind a record, with the reason | Fin, Admin |
| Master Payout | POST | `payouts/<id>/unlink/` | take a record out of the generated payout it is in, with the reason | Fin, Admin |
| Ledger | POST | `ledger/batch/<id>/payment/reset/` | reset a wrong payment record to pending, with the reason | Fin, Admin |
| Ledger | POST | `ledger/batch/<id>/tds/` | record a TDS deposit | Fin, Admin |
| Ledger | POST | `ledger/batch/<id>/gst/` | record a GST deposit | Fin, Admin |
| Recoveries | GET | `recoveries/` | recoveries for the month | Staff |
| Recoveries | POST | `recoveries/cancellations/` | record a cancellation | Ops, Fin, Admin |
| Recoveries | POST | `recoveries/<id>/settle-direct/` | record a direct recovery | Fin, Admin |
| Recoveries | POST | `recoveries/<id>/write-off/` | write a recovery off | Fin, Admin |
| Adjustments | GET, POST | `adjustments/` | adjustments for the month; POST raises a draft | GET Staff; POST Ops, Fin, Admin |
| Adjustments | GET, PATCH | `adjustments/<id>/` | one adjustment; PATCH edits a draft | GET Staff; PATCH Ops, Fin, Admin |
| Adjustments | POST | `adjustments/<id>/submit/` | submit it | the person who raised it |
| Adjustments | POST | `adjustments/<id>/decide/` | approve or reject at a step | the step's role, not the raiser |
| Adjustments | POST | `adjustments/<id>/archive/` | archive it | Admin |
| Adjustments | GET | `adjustments/tickets/` | partner requests | Staff |
| Adjustments | POST | `adjustments/tickets/<id>/resolve/` | answer or decline a request | Ops, Fin, Admin |
| Reports | GET | `reports/` | the list of reports and the filter values | Staff |
| Reports | GET | `reports/<key>/` | one report | Staff |
| Reports | GET | `reports/<key>/export/` | one report as Excel | Staff |
| Reports | GET | `reports/master-payout/export/` | the Master Payout sheet as Excel | Staff |
| Audit | GET | `audit/` | the audit log, paged | Fin, Admin |
| Audit | GET | `audit/export/` | the filtered audit log as CSV | Fin, Admin |
| Notifications | GET | `notifications/` | the notification feed, paged | Staff |
| Notifications | POST | `notifications/<id>/read/` | mark one read or unread | Staff |
| Notifications | POST | `notifications/read-all/` | mark all read | Staff |
| Partners | GET, POST | `partners/` | partner list with search; POST creates a partner | GET Staff; POST Ops, Fin, Admin |
| Partners | GET, PATCH | `partners/<id>/` | one partner; PATCH corrects commercial fields | GET Staff; PATCH Ops, Fin, Admin |
| Partners | POST | `partners/<id>/aliases/` | add a partner alias | Ops, Fin, Admin |
| Partners | DELETE | `partners/<id>/aliases/<alias_id>/` | remove a partner alias | Ops, Fin, Admin |
| Partners | GET | `partners/slabs/` | slabs that can be assigned | Staff |
| Partners | POST | `partners/<id>/payable/` | stop or restart the partner's payout (`is_payable` true/false; a reason to stop) | Fin, Admin |
| Partners | POST | `partners/<id>/slab/` | assign a slab from a month | Fin, Admin |
| Partner list | GET | `vendors/sync/` | imported partner lists | Staff |
| Partner list | POST | `vendors/sync/import/` | import a partner list for review | Ops, Fin, Admin |
| Partner list | GET | `vendors/sync/<id>/` | one list with its rows | Staff |
| Partner list | POST | `vendors/sync/<id>/commit/` | apply the safe rows to the master | Fin, Admin |
| Users | GET | `users/` | users and the permission table | Admin |
| Users | POST | `users/<id>/active/` | activate or deactivate | Admin |
| Users | POST | `users/<id>/role/` | change role | Admin |
| Users | POST | `users/<id>/partner/` | link or unlink a Partner login | Admin |
| Portal | GET | `portal/summary/` | the partner's own overview | linked Partner login |
| Portal | GET | `portal/document/` | a frozen document prepared for the partner | linked Partner login |
| Portal | GET | `portal/adjustments/` | released adjustments and own requests | linked Partner login |
| Portal | POST | `portal/tickets/` | raise a request | linked Partner login |

---

## 9. Integrations

### 9.1 The partner list API

The partner master is kept in step with the client's own partner system through one read-only
API.

- Call: `GET /api/vendors/list?page=N` on the client's insurance portal. The full address is in
  `scripts/partner_api_pull.py`.
- Reply: `status`, `message`, a list under `response`, and `pagination` with `current_page`,
  `per_page`, `total`, `last_page`.
- At the time of writing the endpoint answers without any login. The client's IT team may want
  to put authentication back. If it starts asking for a login, the pull command stops and says
  so; it never takes a password or a cookie.

| API field | Used as |
|---|---|
| `short_code` | partner code |
| `organization_name` | partner name |
| `state` | GST state (by name, turned into the state code) |
| `sales_manager`, `email` | relationship manager, email |
| `partner_type` | Regular = Type 1, SAAS = Type 2 (any letter case) |
| `GST_registered` | "GST Registered" or "Non-GST" |
| `tds_percentage_rate` | 2 = Organisation, 1 = Individual, 0 = not filled |
| `created_at` | the month a new partner's slab starts |

Two commands, run by a person, in this order:

1. `python scripts\partner_api_pull.py` - reads every page, checks the count equals the total
   the API states, and writes the result to a dated folder under `client_data\`. It touches no
   database.
2. `.venv\Scripts\python scripts\partner_api_sync.py --file <all_pages.json> --actor <a Finance
   or Admin user>` - a dry run. Add `--apply` to write. For the hosted database, run it through
   `scripts\hosted_apply.ps1` (chapter 11.4).

Applied by the sync itself: a new partner is created, if the API gives its type, GST status and
a usable TDS rate; a partner already in the master only gains what it lacks (a code, an alias,
a state, a GSTIN); each partner it creates is given the slab of its type from the month it was
created.

Left for a person: a record that differs from the master (GST status, TDS, code) is a Conflict
and is never applied; a record with TDS rate 0 or an unknown partner type is not created; a new
partner whose creation date cannot be read gets no slab, so its policies hold until one is
assigned.

The same review can be done on the Vendor Sync screen by importing the JSON file. The sync
prices nothing and touches no policy.

### 9.2 Insurer statements

- File based. A person uploads each statement on the Reconciliation screen.
- Each insurer's layout is a `MisColumnMapping` row: sheet name, header row, the columns for
  policy number, premium and commission, the insurer the file belongs to, and optional patterns
  for policy numbers.
- The layouts measured against real statements are declared in
  `backend/core/recon_statement_maps.py`, one entry per insurer layout.
  `scripts/recon_apply_mappings.py` writes declared layouts to the database as mapping rows
  (one of them only when an explicit option is given).
- To add a layout for a new insurer or a changed format: create or edit it on the MIS Mappings
  screen. No release is needed. A developer can also declare it in the file above and apply it
  with the script.

### 9.3 What is not integrated

No email (no email back end is configured and no code sends mail). No bank or payment gateway
(a payment is recorded by typing its reference). No tax portal (TDS and GST deposits are
recorded by typing their details). No scheduler (nothing runs on a timer).

---

## 10. Configuration: what Finance and Admin can change, and what needs a developer

### 10.1 Changed on screen, no developer

| What | Where | Who | Notes |
|---|---|---|---|
| GST %; TDS % for Organisation and for Individual | Calculation Config | Fin, Admin | dated from the first of a month; at most 2 decimals |
| Renewal hold % | Calculation Config | Fin, Admin | at most 100; 0 means hold nothing |
| Premium match tolerance (rupees); hold ageing days | Calculation Config | Fin, Admin | defaults 0 (exact) and 7 |
| Entity name, registered address, GSTIN and PAN; home GST state code; HSN / SAC code; payment terms | Calculation Config | Fin, Admin | no default; the document prints "not on record" until set |
| A month's rate book | Grid Loads | Ops, Fin, Admin load; Fin, Admin activate | must fit a declared book shape |
| A partner's slab | Partners | Fin, Admin | dated from a month |
| Partner aliases | Partners, Business Closure | Ops, Fin, Admin | |
| Insurer aliases; a new partner; a new insurer | Business Closure, on a held name | Ops, Fin, Admin | a new partner needs its type, GST registration and TDS basis |
| Insurer statement layouts | MIS Mappings | Ops, Fin, Admin | |
| Policy file layouts and date order | Business Closure | Ops, Fin, Admin propose; Fin, Admin apply | |
| User active flag, role, partner link | Users & Roles | Admin | |

All of these are dated or audited. A new value never changes a record that is already
computed; run the calculation again for the months it affects.

### 10.2 Needs a developer or the IT team

| What | Where it lives |
|---|---|
| The formula and the rounding rule | `engine.py` (frozen) |
| The list of plan types and their spellings | `normalize.py` |
| Which segment or policy type belongs to which product | `ingestion.py` |
| The broker's own entity names that must never be paid as partners | `inhouse_entities.py` |
| A new rate book shape (new sheets or a new table layout) | `grid_parse_specs.py` |
| How vehicle types and motor policy types are spelled | `motor_vehicle_rows.py` |
| The declared pairs that map master names to grid rows | `grid_name_maps.py`, applied with the `map_grid_names` command |
| The motor OD / net matrix | loaded with the `seed_motor_basis` command |
| The approval steps and which role owns each | `models.py`, `approvals.py` |
| Every hold and refusal | code, by design; a refusal is never a setting |
| Correcting an existing partner's GST state | the API route `PATCH partners/<id>/` (no screen form; type, GST registration, TDS basis, GSTIN, PAN and address are on the Partners screen), or the partner list sync for values the master lacks |
| Creating a user; setting or resetting a password | `bootstrap_users` command, or Django admin |
| Creating a partner portal login | `scripts/create_partner_login.py` |
| Resetting a wrongly recorded payment (also on the Ledger screen: Reset payment record) | `scripts/reset_ledger_payment.py` |
| Correcting the premium of a loaded policy (also on the record: Correct premium) | `scripts/correct_policy_premium.py` |
| Recording other confirmed facts on a policy (the four on the hold screen - nil, OD base, multi-year base, paid copy - and their withdrawal are on screen) | `scripts/confirm_policy_fact.py` |
| The month the screens open on | `frontend/src/lib/cycles.ts` |

---

## 11. Deployment and operations

### 11.1 Local setup

On Windows, from the repository root. Python 3.12 and Node 22 are needed.

```
python -m venv .venv
.venv\Scripts\python -m pip install -r backend\requirements-dev.txt
.venv\Scripts\python backend\manage.py migrate
.venv\Scripts\python backend\manage.py seed_dev_data      (optional: made-up demo data and logins)
.venv\Scripts\python backend\manage.py runserver          (back end, port 8000)

cd frontend                                               (in a second window)
npm install
npm run dev                                               (front end, port 5173)
```

- `migrate` creates the local SQLite database, `backend\db.sqlite3`.
- `seed_dev_data` refuses to run on a database that holds real data.
- Open `http://localhost:5173`. The dev server forwards `/api` to port 8000.
- To check a production build locally, run `npm run build` in `frontend`. Django then serves
  `frontend\dist` at its own address.
- Enable the commit check once per clone: `git config core.hooksPath scripts/git-hooks`.
- Make sure `DATABASE_URL` is not set in the shell. When it is set, every local command works
  on that remote database.
- Commands for reference data (run each with `--help` for its options): `seed_reference_data`
  (insurer master and a starter layout), `seed_partner_slabs`, `seed_motor_basis`,
  `seed_mis_mappings`, `ensure_source_template`.

### 11.2 Hosted deployment

`render.yaml` describes the hosted setup on Render: one web service and one PostgreSQL database.

1. A push to the main branch of the Git remote starts a deploy.
2. Build: install the Python packages; install and build the front end; write the commit id to
   `backend/build_stamp.txt`; collect static files.
3. Start: apply database migrations; run `bootstrap_users`; start gunicorn.

After a deploy, check `GET /api/health/`. It returns
`{"status": "ok", "app": "concord", "build": "<commit id>"}`. The build value must be the commit
you deployed. Because migrations run before the server starts, a healthy answer also means the
migrations applied.

- The web service is on the free plan. It sleeps when idle; the first request after that takes
  about a minute.
- The database is on a paid plan with 1 GB of storage. Generated documents are stored in the
  database, so watch that figure.
- Keep the database plan in `render.yaml` equal to the plan in the Render dashboard. The
  blueprint manages the database, so a mismatch is an instruction to change it.
- Logs go to the service log (standard output and error). There are no log files.

### 11.3 Environment variables

| Variable | Needed | Meaning |
|---|---|---|
| `DATABASE_URL` | hosted | the PostgreSQL address; Render sets it from the database |
| `CONCORD_SECRET_KEY` | hosted | Django secret key; Render generates it. The app refuses to start without it when `DATABASE_URL` is set |
| `CONCORD_DEBUG` | optional | `0` when hosted; debug is forced off on Render in any case |
| `CONCORD_ALLOWED_HOSTS` | if not on Render | comma-separated host names; on Render the service host is added by itself |
| `CONCORD_DOCUMENT_STORAGE` | optional | `DB` (default, bytes in the database) or `FILESYSTEM` (under `backend/media/`) |
| `CONCORD_BOOTSTRAP_USERS` | only while creating accounts | see 11.5 |
| `CONCORD_BOOTSTRAP_FORCE` | only to reset existing accounts | see 11.5 |
| `PYTHONUNBUFFERED` | hosted | `1`, so start-up output reaches the log |
| `PYTHON_VERSION`, `NODE_VERSION` | hosted | runtime versions for the build |

If Concord is moved off Render, review `backend/concord/settings.py`: the HTTPS redirect, the
proxy header, the trusted CSRF origin and the extra allowed host are all switched on by Render's
own host variable.

### 11.4 Backups, restore and changes to the hosted database

Three layers of backup:

1. Render point-in-time recovery, over the past 3 days.
2. Render export on demand, kept at least 7 days. Take one right after a payout run, a rate
   book load or any bulk correction. Three days is the window to notice a mistake.
3. `python scripts/db_backup.py --out <a path outside the repository>` - a copy kept outside
   Render. It dumps the database to a JSON file, loads that file into a throwaway SQLite
   database, and compares the row count of every table; any difference is a failure. It
   refuses to write inside the repository, because the dump holds real partner data. If the
   database has migrations not yet applied, it copies a SQLite file directly and refuses a
   PostgreSQL one - so back up before deploying new code.

Restore from the JSON dump: create an empty database, run `migrate`, then
`manage.py loaddata <file>`. This is the procedure the backup script proves each time it runs.
Restore from Render: use the Recovery panel in the dashboard; check there whether it restores in
place or to a new database before relying on it.

Running a command against the hosted database from an operator's machine:

- `scripts\hosted_apply.ps1 -Act <script> -ActArgs ...` does, in order: backup, dry run, a
  typed confirmation, apply, closing backup.
- `scripts\hosted_read.ps1` runs a read-only command.
- Both read the database address from a file in the operator's user profile folder, never print
  it, and clear it afterwards. Never put the address in a tracked file or on a command line.

### 11.5 Users

There is no "create user" screen and no "change password" screen.

Staff accounts on the hosted service:

1. Set `CONCORD_BOOTSTRAP_USERS` in the hosting dashboard to a JSON list. Each item has
   `username`, `password`, `role` (ADMIN, OPERATIONS, FINANCE or VIEWER) and optionally
   `first_name`, `last_name`, `email`.
2. Restart or redeploy. The start command applies the list. The whole list is checked before
   anything is written.
3. Remove the variable, and check that it is gone. If it stays, every restart applies it again.
4. Hand passwords over privately. Concord never logs a password.

The command creates accounts freely. It refuses to reset an account that already exists unless
`CONCORD_BOOTSTRAP_FORCE` is also set. Locally,
`.venv\Scripts\python backend\manage.py bootstrap_users` reads the same variable.

Partner portal logins: `scripts/create_partner_login.py` creates one login with the Partner
role, linked to its partner, and prints the password once.

After that, the Users & Roles screen activates and deactivates users, changes roles and links
partners. A deactivated user is signed out on the next request. Django admin at `/admin/` is an
inspection tool for staff-flagged users. Money and state tables are view-only there; user
accounts and the calculation settings are the two exceptions that can be edited in it.

### 11.6 Tests and checks

| Command | What it runs |
|---|---|
| `python scripts/preship.py` | every check (see `TECH_STACK.md`, section 10) |
| `python scripts/preship.py --fast` | the same, without the slow steps |
| `python scripts/behavior_gate.py` | the back end test suite |
| `npm run test`, `npm run typecheck`, `npm run lint` (in `frontend`) | front end unit tests, type check, lint |

The commit hook runs the full check before every commit. The same command runs on the Git host
for every push.

---

## 12. Troubleshooting and maintenance

### 12.1 Symptoms

| Symptom | Likely cause | What to do |
|---|---|---|
| Upload answers "Could not parse the workbook" | the sheet named by the layout is missing; the header row is past the end; two mapped columns with the same heading both carry values | fix the file, or fix the layout on Business Closure |
| Upload answers "Unknown template" | the chosen layout does not exist | pick a layout from the list |
| Rows are Error: "Missing/invalid required field(s)" | policy number, product, insurer, partner or net premium is blank or unreadable | correct the file and upload again |
| Rows are Error: policy number is a long Excel number | Excel stored a number of more than 15 digits and lost the end | export the column as text and upload again |
| Rows are Held: name not resolved | the partner or insurer spelling is not in the master | map it or create the record, then Re-check |
| Rows are Held: issued after the month ended | the file, or a few rows, are in the wrong month | choose the right month; or load those rows next month |
| Rows are Held: already in Concord on an earlier sheet | the file lists a pending policy again | nothing, if it is the same policy; else Finance confirms "Two different policies" |
| Rows are Held: identity conflict | same policy, different values | correct the source; a developer corrects a loaded premium |
| Rows are not loaded: a date reads two ways | the layout does not say day-first or month-first | propose a layout change, set the date order, apply, upload again |
| Consolidate is refused | no Valid row in the batch | clear the holds first |
| Withdraw upload is refused | a record, approval or match already exists on its policies | it is now a developer act |
| Policy on HOLD after a run | see the category and reason in the drawer (chapter 5.9) | fix the cause, run again |
| HOLD: OD is more than the net premium | the OD in the file looks GST-inclusive | "Pay on this OD", or correct the file; run again |
| HOLD: zero net premium | nil by rule, or a blank in the file | "Confirm nil", or correct the file; run again |
| HOLD: multi-year base unconfirmed | every multi-year policy is held until Finance confirms its base | "Pay on premium / term" (finance's rule) or "Pay on the full premium"; run again |
| HOLD: twin premium | the same policy number under another partner this month (a different premium, or both partners payable) | "Pay this copy" on the copy that is paid; run again |
| HOLD: confirmation withdrawn | a confirmation on the policy was withdrawn | run the calculation again; it is checked from the start |
| Upload row held: LISTED-TWICE | the same policy number twice in one file for one partner, with a different date or customer | same policy: nothing to do; two policies: after Consolidate, upload that row in a new file and press "Two different policies" |
| Calculation run answers 403 | the user is not Finance or Admin | use a Finance or Admin login |
| The run skipped records | they are approved, rejected, in the approval chain, in a payout, confirmed by reconciliation, or the partner is non-payable | expected; send back or withdraw first if a record must be recomputed |
| The run reports stale reconciliation | records with an open mismatch were recomputed | import the statements again |
| Statement refused: "legacy binary Excel file" | a true old-format `.xls` | save it as `.xlsx` or CSV and upload again |
| Statement refused: a sheet was requested but the file is text | the wrong insurer layout was picked | pick the right layout |
| Statement refused: several files need an insurer layout | several files were uploaded with no layout | pick the insurer's layout, or upload one file |
| Statement refused: unknown or inactive mapping | the layout was archived or renamed | restore it, or pick another, on MIS Mappings |
| Every row of a statement is an error "unresolved insurer" | the layout's insurer is not in the master | add the insurer, then import again |
| One file's results replaced another's | an insurer's files were uploaded one at a time | upload all of that insurer's files together |
| Approval answers 403: role may not act at this step | the step belongs to another role | the right role signs |
| Approval answers 403: segregation of duties | the same person signed the step before | a different person signs |
| Approval answers 403: needs a second pair of eyes | the person who edited the figure tries the final sign-off | a different person signs, or the edit is reversed |
| Edit or Reject refused on a record | its payout is staged or settled | withdraw the payout first |
| Approve refused on a zero payout | an unexplained zero needs the word ZERO-CONFIRMED in the comment | check the record; type it only if nil is right |
| Send for approval refused | the record is held or already in the chain, or the user is not Operations or Admin | clear the hold; use the right login |
| Generate refused: no payable policy | every policy of the partner is held | clear the holds |
| Generate refused: reconcile first | a payable record was never checked by a run | import the insurer's statement, or record "no statement" and release |
| Generate refused: non-payable partner | the partner is switched off | switch it on with the command, if it should be paid |
| Generate refused: renewal hold % not set | the 50% rule applies and no value is configured | set it in Calculation Config |
| Generate refused: already staged or paid | the payout has left | withdraw it, if nothing is recorded in the ledger |
| Stage refused: not ready to send | some members are not fully approved | finish the approvals |
| Stage refused: figures have moved | a record changed after Generate | generate again, then stage |
| A document prints "not on record" | entity name, state, SAC or terms not set; or the partner's state is missing | set the document settings in Calculation Config; fill the partner's state through the partner list sync or the partner correction route |
| Payment refused: reference or date required | a field is blank | type the bank reference and the date |
| Payment refused: already paid in full | the entry is complete | reset it with the command if it was wrong |
| GST deposit refused | the partner is not GST-registered | none is due |
| Login answers 429 | more than 10 attempts in a minute | wait a minute |
| A partner login cannot open a screen | Partner logins use the portal only; or the login is not linked | link it on Users & Roles |
| Cannot deactivate a user or change a role | it is your own account, or the last active Admin | another Admin does it; add an Admin first |
| Audit export refused | too many rows | narrow the filter |
| First request to the hosted site is slow | the free web service was asleep | wait about a minute |
| Deploy does not come up | the database cannot be reached (fails in about 10 seconds with a clear error); `DATABASE_URL` empty or a placeholder; `CONCORD_SECRET_KEY` missing; a failed migration | read the service log; fix the variable or the migration |
| Passwords change back after a restart | `CONCORD_BOOTSTRAP_USERS` was left set | remove it |
| Site is up but shows the old version | the deploy did not finish | check the build value in `/api/health/` |
| "Concord frontend is not built" | no `frontend/dist` | run `npm run build`, or use the dev server locally |
| Screen says "Cannot reach the server" | the back end is not running or not reachable | start it; check the proxy |
| Local: every write answers 403 after the dev proxy was changed | the proxy must pass the browser's own Host header (`changeOrigin: false`), or Django's CSRF origin check fails | restore the setting in `frontend/vite.config.ts` |
| A local command changed the hosted data | `DATABASE_URL` was set in that shell | unset it; use the wrapper scripts |
| Database storage is filling | documents are stored in the database | switch `CONCORD_DOCUMENT_STORAGE`; do not delete stored documents |

### 12.2 Routine maintenance

Every month

1. Run the partner list pull and sync when new partners are expected (chapter 9.1). A partner
   that is missing from the master holds its rows at upload.
2. Load the month's rate book if rates changed (below). Then follow chapter 3.
3. Take a database export after the payout run.
4. Run `manage.py escalate_aged_holds` if aged-hold notices are wanted. It raises one in-app
   notice per hold open longer than the configured number of days.

When a new rate book arrives

1. Grid Loads: choose the book shape, upload, read the check report.
2. Load as draft and review every cell it will write. Then activate (Finance or Admin).
3. If the book fits no declared shape, a developer adds the shape.
4. Name mappings added by hand do not carry into a new month's tables by themselves. A
   developer runs `manage.py map_grid_names` (dry run first) to apply the declared mappings.
5. Run the calculation again for that month.

When an insurer sends a new statement format

1. MIS Mappings: create or edit the layout. Set the sheet, the header row and the three columns.
2. Import the statement with that layout. If the file type is refused, ask for `.xlsx` or CSV.

When a new partner appears

1. Preferred: the partner list pull and sync creates it with its slab.
2. Otherwise create it on Business Closure, from the held name. Partner type, GST registration
   and TDS basis must be chosen; nothing is defaulted. Then assign its slab from the right
   month (Finance or Admin).
3. Press Re-check on the upload, then consolidate and run the calculation.

When a rate or tax percentage changes

1. Calculation Config: add the new value, effective from the first day of the month it applies.
   The old value stays as history.
2. Records already computed do not change. Run the calculation again for the months that
   should use the new value. Records that are approved, in a payout or reconciled are not
   recomputed.

Commands for rare corrections (each shows a dry run first and writes an audit row):

| Need | Command |
|---|---|
| Reset a wrong payment record (or Reset payment record on the Ledger screen) | `scripts/reset_ledger_payment.py` |
| Correct a loaded policy's premium or OD (or Correct premium on the record) | `scripts/correct_policy_premium.py` |
| Record a confirmed fact on a policy | `scripts/confirm_policy_fact.py` |
| Switch a partner payable or non-payable (or Stop / Restart payouts on the Partners screen) | `manage.py set_partner_payable` |
| Withdraw an upload from the command line | `manage.py retire_ingestion_batch` |
| Run the calculation from the command line | `manage.py run_calc_cycle` |
| List who meets the renewal release test, without releasing | `scripts/release_report.py` |

---

## 13. Glossary

| Term | Meaning |
|---|---|
| Referral fee | what the broker pays a partner for business the partner brought in |
| Referral rate | the percentage from the rate grid; it includes GST |
| Net premium | the policy premium before GST; the usual base for the rate |
| Gross (gross referral) | the fee before GST: base x rate / (1 + GST %) |
| Final referral | gross referral plus the GST amount |
| TDS | tax deducted at source, taken on the gross referral |
| Net payable | final referral minus TDS; what the partner is paid |
| Amount payable | net payable minus recoveries applied to that payout |
| OD / TP | the Own Damage and Third Party parts of a motor premium |
| Basis | which premium a motor rate multiplies: OD or net |
| PT | policy term in years; shown on outputs, not used for pricing |
| PPT | premium paying term in years; selects the Life grid band |
| Partner type | Type 1 (Regular) or Type 2 (SAAS) |
| Slab | the rate book a partner reads: the 70% slab or the 85% slab |
| TDS basis | Organisation or Individual; decides the TDS % |
| Rate grid | the table of referral rates for one product, one slab, one month |
| Grid version | one loaded rate grid; draft, active or archived |
| Cycle | one payout month |
| Layout (template) | the saved mapping from a file's column headings to Concord's fields |
| Alias | another spelling of a partner or insurer name, mapped to the master |
| Consolidate | turn valid staged rows into policies |
| Commission record | the computed result for one policy |
| Hold | a record or payout that is not paid until a stated cause is cleared |
| Hold category | the kind of cause, from the rate lookup |
| Payout hold | a hold from reconciliation; carries month to month until released |
| Renewal 50% hold | part of a renewal-only partner's Health fee, withheld at payout and released by Finance once the 30% fresh-business test is met |
| Statement / insurer MIS | the insurer's file listing the commission it paid the broker |
| Incoming / outgoing | what the insurer paid the broker on a policy / what the broker pays the partner on it |
| Approval chain | Operations check, Review, Approve, Finance release |
| Payout batch | one partner's payout for one month |
| Payout advice | the document that states the partner's fee, GST, TDS and net |
| Partner MIS | the policy-by-policy list behind the payout advice |
| Generate / Stage | build a payout and freeze its documents / mark it ready to send (Concord sends nothing) |
| Ledger | the record of payments and tax deposits against each payout |
| Recovery | money to come back from a partner after a paid policy is cancelled |
| Adjustment | an amount owed to a partner with no policy behind it |
| Non-payable partner | a partner whose policies load and report but are never paid |

---

## Sources (for the maintainer)

Paths are under the repository root; `core/` means `backend/core/`.

- Ch 1: `docs/USER_GUIDE.md`, `docs/RUNBOOK_MONTHLY.md`, `core/users.py`, `core/permissions.py`, `core/models.py`, `core/approvals.py`, and the role tuples in `core/` modules `ingestion`, `batch_retire`, `calc_runs`, `hold_confirm`, `recon`, `recoveries`, `invoices`, `ledger`, `adjustments`, `portal`, `config_service`, `recon_config`, `document_config`, `grid_month_load`, `template_edits`, `partners`, `insurers`, `vendor_sync`, `audit`.
- Ch 2: `backend/concord/settings.py`, `backend/concord/urls.py`, `frontend/vite.config.ts`, `frontend/src/api/client.ts`, `core/documents.py`, `core/models.py`, `core/ingestion.py`, `core/grid_month_load.py`.
- Ch 3: `docs/RUNBOOK_MONTHLY.md`, `docs/USER_GUIDE.md`, `frontend/src/App.tsx`, `frontend/src/shell/nav.ts`, `frontend/src/lib/cycles.ts`, `core/ingestion.py`, `core/batch_retire.py`, `core/calc_runs.py`, `core/hold_confirm.py`, `core/recon.py`, `core/approvals.py`, `core/invoices.py`, `core/ledger.py`, `core/recoveries.py`, `core/adjustments.py`, `core/views.py`.
- Ch 4: the header comment and the `api.*` calls of each screen under `frontend/src/screens/`, `frontend/src/App.tsx`, `frontend/src/shell/nav.ts`, `frontend/src/api/client.ts`, `core/urls.py`, `core/views.py`, `core/dashboard.py`, `core/reports.py`, `core/portal.py`, `core/search.py`, `docs/CODEBASE_MAP.md`.
- Ch 5: `core/engine.py`, `core/rate_resolver.py`, `core/normalize.py`, `core/partner_slabs.py`, `core/motor_basis.py`, `core/models.py`, the guard modules `core/zero_sweep.py`, `zero_premium_guard.py`, `twin_premium_guard.py`, `remark_guard.py`, `multi_year_guard.py`, `cancellation_guard.py`, `pa_guard.py`, `core/recon.py`, `core/recon_config.py`, `core/payout_holds.py`, `core/partner_period.py`, `scripts/release_report.py`, `core/payout_carry.py`, `core/recoveries.py`, `core/adjustments.py`, `core/invoices.py`, `core/ledger.py`, `core/management/commands/assign_partner_slabs.py`, `seed_partner_slabs.py`.
- Ch 6, 7: `core/models.py`, `core/migrations/`.
- Ch 8: `core/urls.py`, `core/views.py`, `core/permissions.py`, `core/adjustments.py`, `frontend/src/api/client.ts`.
- Ch 9: `scripts/partner_api_pull.py`, `scripts/partner_api_sync.py`, `docs/PARTNER_DETAILS_API.md`, `core/recon_statement_maps.py`, `scripts/recon_apply_mappings.py`, `core/misfile.py`, `backend/concord/settings.py`.
- Ch 10: `core/config_service.py`, `core/recon_config.py`, `core/models.py` (config keys), `docs/CONFIG_BOUNDARY.md`, `core/normalize.py`, `core/ingestion.py`, `core/inhouse_entities.py`, `core/grid_parse_specs.py`, `core/motor_vehicle_rows.py`, `frontend/src/lib/cycles.ts`, `frontend/src/screens/` (which actions exist on screen), and the docstrings of the scripts and commands named in the table.
- Ch 11: `render.yaml`, `scripts/render_build.sh`, `backend/concord/settings.py`, `frontend/vite.config.ts`, `frontend/package.json`, `backend/requirements-dev.txt`, `scripts/db_backup.py`, `scripts/hosted_apply.ps1`, `scripts/hosted_read.ps1`, `docs/HOSTED_REAL_RUNBOOK.md`, `core/management/commands/bootstrap_users.py`, `seed_dev_data.py`, `scripts/create_partner_login.py`, `core/admin.py`, `scripts/preship.py`, `scripts/git-hooks/pre-commit`, `.github/workflows/ci.yml`, `core/views.py` (HealthView).
- Ch 12: refusal messages in `core/ingestion.py`, `recon.py`, `misfile.py`, `approvals.py`, `invoices.py`, `ledger.py`, `users.py`, `permissions.py`, `views.py`; `backend/concord/settings.py`, `backend/concord/urls.py`, `frontend/src/api/client.ts`, `frontend/vite.config.ts`, `render.yaml`, `docs/RUNBOOK_MONTHLY.md`, `core/grid_month_load.py`, `docs/CODEBASE_MAP.md`, and the docstrings of the commands named in the tables.
- Ch 13: `core/engine.py`, `core/models.py`, `docs/USER_GUIDE.md`.
