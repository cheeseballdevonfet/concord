# Mockup request: Payment Ledger (Concord / E5)

> STATUS: HISTORICAL - DONE (screen BUILT session 52, 2026-07-24). A record,
> not an instruction; do not orient on it.
>
> The E5 backend landed session 50 (models.PaymentLedgerEntry + the three
> status choice sets + the two CheckConstraints; core/ledger.py; the four
> `/api/ledger/*` endpoints; LEDGER_EDIT_ROLES; migration 0022; tests_ledger).
> The mockup was received + signed off and is saved beside this spec as
> `E5-payment-ledger.mockup.html` (ASCII-exempt, all 20 states). The SCREEN was
> then rebuilt from production components (the LEGO rule) at `/ledger` in
> session 52 - see WORKLOG s52 and the E5 entry in the
> `frontend/README.md` conformance tracker for the deliberate
> mockup-vs-build divergences (chiefly: the mockup's invented amber `--warn`
> token family does not exist in the locked design system, so Partial /
> Awaiting ride `--hold` exactly as Build note 3 below prescribed).
>
> One build note below was superseded: note 6 planned to bind the drawer's
> compliance history to `/api/audit/` client-side. That endpoint is
> Admin/Finance view-gated while the ledger is open to EVERY role, so the
> history is instead built SERVER-side by `ledger.compliance_history` and
> embedded on each row (the `payouts.audit_timeline` precedent).
>
> The part ABOVE the rule (this note + the Build notes at the very end) is for
> the Concord builder, not the design tool.
>
> Authored per `docs/MOCKUP_SPEC_PROTOCOL.md`. Grounded in the verified E5
> backend contract (PaymentLedgerEntry over PayoutBatch; ledger.index /
> record_payment / record_tds_deposit / record_gst_deposit; the four
> `/api/ledger/` endpoints; the Finance/Admin LEDGER_EDIT_ROLES gate). Every
> field / endpoint / role below exists today; anything that would need new
> backend sits under "Build notes" and is kept out of the mockup as a working
> feature.

---

## Mockup request: Payment Ledger (Concord)

You are Claude Design. Produce a single self-contained static HTML mockup for
a new screen in Concord, an internal commission-automation platform for a
finance/operations team. You cannot see the codebase, so everything you need
is below. Apply Concord's locked design system (the "Meadow" skin: solid flat
surfaces, editorial serif headings + clean UI sans + monospace numerics, one
inverting accent, status-only color, one inline stroked-SVG icon set, WCAG
AA, light and dark, reduced-motion respected). Render EVERY state named in
this spec as stacked, clearly labeled sections. Use only the synthetic data
given. ASCII only.

### 1. Context / Goal

When a partner's commission for a cycle has been calculated, reconciled, and
approved, the platform generates a payout batch - one batch is what settles as
one payment. But approving a figure is not the end of the story. Finance still
has to close the loop OUTSIDE the platform: actually pay the partner, deposit
the TDS it deducted to the government, and (for a GST-registered partner)
confirm the partner deposited their GST. Today that lives in spreadsheets and
inboxes, so "did we actually pay Patel, and did we deposit their TDS?" has no
single defensible answer.

This screen is that answer. It is a per-payout COMPLIANCE LEDGER: one row per
payout batch settling in the cycle, showing three independent tracks -
**Payment**, **TDS deposit**, and **GST deposit** - each either recorded with
its evidence or clearly outstanding. A Finance/Admin user RECORDS each fact as
it happens, with the reference the bank or the challan gives them.

The one thing to hold onto: this screen RECORDS facts, it EXECUTES nothing. A
recorded payment is a manual "mark paid" with the UTR / NEFT reference finance
TYPES IN - the platform makes no NEFT, sends nothing, and never generates a
reference (direct payout is a future, separately-gated capability). It moves
no money; it writes an auditable record of money that already moved. The goal:
a calm, trustworthy settlement log where every partner's payment / TDS / GST
state is unmistakable at a glance, every recorded figure carries the reference
that proves it, and anything not-yet-done is LOUD and outstanding - never a
fabricated zero, never silently assumed complete.

### 2. Users + roles

- **All signed-in roles** (Admin, Operations, Finance, Viewer) can VIEW the
  ledger - every row, every recorded fact, every reference. Reading closes no
  loop and moves nothing, so it is open.
- **Recorders** - roles **Finance** and **Admin** only - see and may use the
  three record actions (Record payment / Record TDS deposit / Record GST
  deposit).
- Everyone else sees the record actions ABSENT, replaced by a short note:
  "View only - recording payment, TDS and GST facts is Finance / Admin."
  Render this role-locked state explicitly.

The UI mirrors the server gate; the server is the real enforcement point.

### 3. Placement

A standalone screen in the "Out" nav area of the left rail (the outbound /
settlement group, alongside Reports and Invoices), rail label "Ledger", route
`/ledger`. It reads the top-bar cycle selector (e.g. "July 2026"): the ledger
always shows the batches settling in the selected cycle, and re-loads when the
cycle changes. It is the downstream companion to the Invoices screen - Invoices
generates a partner's payout batch; the Ledger records what happened to it
after it was paid.

### 4. Layout regions & hierarchy

Reference these in-app components BY ROLE so you render equivalents: a
segmented filter like the app's animated segmented control; a right-side
detail drawer like the app's record drawer (scrim + panel, Escape-to-close,
REFUSES to close mid-save); role-gated action modals like the app's confirm
dialogs (title, a LOUD reassurance block, a typed input or two, an inline
error slot, Cancel + a primary confirm that shows a busy state); the app's
status-chip vocabulary (word + glyph + tone, never color alone); the app's
inline flash banner; the app's KPI tile row; the app's standard
field/select/button styles. Numeric cells are right-aligned monospace tabular
numerics.

Top to bottom:

1. **Header** - title "Payment Ledger" + a one-line editorial subtitle
   ("What happened to each payout after approval - payment, TDS, and GST,
   recorded against its evidence"). Directly under it, a calm (NOT loud) info
   strip, one line: "The platform records these facts - it makes no payment
   and sends nothing." (This is reassurance, not an alert; keep it quiet and
   neutral-toned, distinct from a HOLD/error banner.)
2. **KPI tile row** - five tiles summarising the cycle (see section 7 for the
   exact figures + their backend keys): Net payable / Paid / Awaiting payment /
   TDS to deposit / GST awaiting. Money tiles are monospace; count tiles are a
   large figure + a short sub-label. A tile with a zero reads calmly (never a
   loud red 0).
3. **Toolbar** - a **segmented filter** (like the app's animated segmented
   control): All / Paid / Pending / Partial, with a count on each segment. The
   filter is on the PAYMENT status (the primary settlement question); it is
   client-side and does not change the KPI totals.
4. **Ledger table** (primary region) - dense, sticky header, one row per payout
   batch. Columns:
   - **Partner** (name; a small "Run 2" tag only when the batch is a
     supplementary run, i.e. run_no > 1 - omit it for the normal run-1 case).
   - **Net payable** (the batch's net, monospace, right-aligned).
   - **Payment** (a status chip - Paid / Partially paid / Pending - plus, on a
     second line, the amount paid, or a dash when nothing is paid yet).
   - **TDS** (the TDS amount, plus a status chip - Deposited / Pending / Not
     applicable).
   - **GST** (a status chip - Deposited by partner / Awaiting partner deposit /
     Not applicable (non-GST partner)).
   Each row is openable (Enter / click) into the detail drawer. A row whose
   payment is still Pending or Partial gets the app's status-tinted row
   treatment (a subtle tinted background + a 3px left mark in the status tone)
   so outstanding settlements are scannable, never buried.
5. **Row detail drawer** - a right-side detail drawer (like the app's record
   drawer): the settlement record for one batch. Sections top to bottom:
   - **Batch header** - partner name + a composite one-line status ("Fully
     settled" / "Payment partial - TDS + GST outstanding" / "Awaiting
     payment", derived from the three tracks), the cycle + run, and the two
     figures the row carries: Net payable and TDS.
   - **Payment track** - the status chip; when recorded: amount paid, paid-on
     date, and the payment reference (the UTR / NEFT). A Finance/Admin
     **Record payment** action is shown while the payment is Pending or
     Partial (it opens `modal-payment`); once Paid the section is the recorded
     evidence, read-only.
   - **TDS track** - the status chip + the TDS amount; when recorded: the
     deposited-on date and the challan reference. A **Record TDS deposit**
     action (opens `modal-tds`) is shown while TDS is Pending; DISABLED with a
     reason when the batch carries no TDS ("Not applicable"); read-only once
     Deposited.
   - **GST track** - the status chip; when recorded: the GST return period. A
     **Record GST deposit** action (opens `modal-gst`) is shown while GST is
     Awaiting; DISABLED with a reason when the partner is non-GST ("Not
     applicable - non-GST partner"); read-only once Deposited.
   - **Compliance history** - a compact vertical timeline (like the app's
     audit timeline) of the recorded events for this batch, newest last, each
     with actor + date ("Payment recorded - finance - 31 Jul 2026").
   - **Provenance link** (secondary) - a quiet "View payout derivation" link
     back to this batch's record on the Master Payout screen (where the full
     calc chain lives); this drawer does not re-derive the money.
   For a non-recording role the three record actions are absent and the
   "View only ..." note (section 2) appears once, under the batch header.

### 5. Element-by-element inventory

Every interactive element gets a stable code the mockup should render.

- `lg-seg` (segmented filter): segments All / Paid / Pending / Partial, each
  with a count; active segment animated per the app's control; radiogroup with
  arrow-key nav. Client-side filter on payment status. Binding: the `counts`
  object from GET `/api/ledger/`.
- `lg-table` (table): rows from GET `/api/ledger/`. Row click / Enter opens
  `lg-drawer`. Status chips per column (word + glyph + tone):
  - Payment: Paid (success/green), Partially paid (hold/amber - "settled in
    part, more to come"), Pending (neutral).
  - TDS: Deposited (success), Pending (neutral), Not applicable (muted).
  - GST: Deposited by partner (success), Awaiting partner deposit (hold/amber),
    Not applicable (non-GST partner) (muted).
- `lg-row` (a table row): keyboard-focusable, one accessible open control;
  status-tinted when payment is Pending/Partial.
- `lg-drawer` (detail drawer): sections per section 4.5; Escape closes (unless
  a record is mid-flight); focus returns to the row (annotate, do not script).
- `lg-record-payment` (button, Finance/Admin, visible while payment
  Pending/Partial): opens `modal-payment`.
- `lg-record-tds` (button, Finance/Admin, visible while TDS Pending; disabled
  when Not applicable): opens `modal-tds`.
- `lg-record-gst` (button, Finance/Admin, visible while GST Awaiting; disabled
  when Not applicable): opens `modal-gst`.
- `modal-payment` (record modal, like the app's role-gated action modal):
  title "Record payment - <Partner>". Fields: a **PAID / PARTIAL** segmented
  toggle (default PAID); an **Amount paid** money input (prefilled to the net
  payable when PAID is selected; editable and required when PARTIAL); a
  **Payment reference (UTR / NEFT)** text input (REQUIRED); a **Paid on** date
  input (optional); a **Notes** text input (optional). A LOUD reassurance
  block: "This records a payment that was made outside the platform. The
  platform makes no payment - it stores the reference you enter. Recorded in
  the audit log." An inline error slot. Buttons: Cancel + "Record payment"
  (primary). Binding: POST `/api/ledger/batch/<batch_id>/payment/` with
  `{status, amount_paid, payment_reference, paid_on, notes}`.
- `modal-tds` (record modal): title "Record TDS deposit - <Partner>". Shows the
  TDS amount (read-only, for context). Fields: a **TDS challan reference** text
  input (REQUIRED); a **Deposited on** date input (optional). Reassurance:
  "Records that the TDS deducted on this batch was deposited to the government.
  Recorded with its challan, never a bare flag." Buttons: Cancel + "Record
  deposit". Binding: POST `/api/ledger/batch/<batch_id>/tds/` with
  `{challan_ref, deposited_on}`.
- `modal-gst` (record modal): title "Record GST deposit - <Partner>". Fields: a
  **GST return period** text input (REQUIRED, format hint "e.g. 2026-07").
  Reassurance: "Records that this GST-registered partner deposited their GST
  for the period." Buttons: Cancel + "Record deposit". Binding: POST
  `/api/ledger/batch/<batch_id>/gst/` with `{gst_period}`.
- `lg-flash` (inline, persistent, `role="status"`): success / failure messages
  after any record action.
- `lg-rolenote` (Finance/Admin gate mirror): the "View only ..." note shown in
  place of the record actions for non-recording roles. Binding: the `can_edit`
  boolean on GET `/api/ledger/`.

Each record modal's confirm button, in flight, disables both buttons and flips
its label to "Recording..."; on success the modal closes, the drawer + table
re-render from the returned row, and `lg-flash` announces the result.

### 6. Every screen state

Render each as its own labeled section:

1. **Loading** - skeleton header, ghost KPI tiles, ghost table rows.
2. **Empty (no batches this cycle)** - a quiet empty panel: "No payout batches
   settle in July 2026 yet." + one explanatory line: "Batches appear here once
   a partner's payout is generated on the Invoices screen." No fabricated
   rows.
3. **Populated** - the default: the five synthetic rows of section 7, mixed
   statuses, Finance view (record actions available in the drawer).
4. **Filtered** - `lg-seg` on "Pending" showing only the two unpaid rows.
5. **Filtered-empty** - `lg-seg` on "Partial" in a hypothetical cycle with no
   partial payments: "No partially-paid batches in this cycle." (KPI totals
   unchanged - the filter is a row view, not a recount.)
6. **Row drawer - fully settled (Anand Insure)** - all three tracks recorded
   (Paid / Deposited / Deposited by partner), each showing its evidence
   (amount + reference / challan / period); the compliance history shows three
   events; no record buttons (nothing outstanding).
7. **Row drawer - mid-flight (Patel and Co)** - Payment "Partially paid" with
   the partial amount + reference; TDS "Pending"; GST "Awaiting partner
   deposit". All three record actions available (payment still open because it
   is only partial).
8. **Row drawer - non-GST partner (Sundar Associates)** - Payment Paid, TDS
   Deposited, and the GST track showing "Not applicable - non-GST partner" with
   the Record GST action DISABLED and its reason inline.
9. **Row drawer - nothing recorded yet (Nirmala Brokers)** - a generated batch
   with no recorded facts: Payment "Pending" (amount a dash), TDS "Pending",
   GST "Awaiting"; all three record actions available; the compliance history
   empty ("No facts recorded yet.").
10. **Record payment modal (`modal-payment`)** - open on Patel, PARTIAL
    selected, the amount + reference filled, reassurance block visible.
11. **Record payment - validation errors** - the same modal showing field-level
    errors: an empty reference ("A payment reference (the UTR / NEFT number) is
    required."), and (separately) an amount that exceeds the net ("The amount
    paid (Rs 60,000.00) exceeds the net payable (Rs 44,070.00).") and a PAID
    amount that is not the full net ("A PAID payment must settle the full net
    payable (Rs 44,070.00); record a part payment as Partial.").
12. **Record TDS modal (`modal-tds`)** - open on Patel, the challan reference
    field + the read-only TDS amount.
13. **Record GST modal (`modal-gst`)** - open on Patel, the GST period field.
14. **Recording (busy)** - a record modal in-flight: both buttons disabled, the
    confirm label "Recording...", a subtle progress cue (annotate the
    reduced-motion behavior).
15. **Record success** - `modal-payment` closed; `lg-flash` (success tone):
    "Payment recorded - Rs 44,070.00 against Patel and Co (UTR-PT-20260731-
    3098)." The drawer + row re-render: the payment chip now Paid, the row's
    tint cleared.
16. **Record failure** - the modal closed (or the error surfaced inline); a
    LOUD `lg-flash` (bad tone) with the server reason ("A PAID payment must
    settle the full net payable (Rs 44,070.00)."); nothing changed.
17. **TDS not applicable** - a drawer (a hypothetical zero-TDS batch) where the
    Record TDS action is disabled with "This batch carries no TDS to deposit."
18. **GST not applicable** - the Sundar drawer's GST track: Record GST disabled
    with "Sundar Associates is not GST-registered - there is no GST deposit to
    record."
19. **Role-locked (Viewer / Operations)** - the full table + a drawer, but the
    three record actions absent, replaced once by the `lg-rolenote`: "View only
    - recording payment, TDS and GST facts is Finance / Admin."
20. **Error (load)** - a LOUD load-failure panel: "Could not load the ledger."
    + a Retry affordance; no half-rendered rows.

### 7. Data shapes + synthetic sample content

GET `/api/ledger/?cycle=2026-07` returns a plain object (no wrapper):

    {
      "cycle": "2026-07",
      "cycle_label": "July 2026",
      "kpis": {
        "batches_total": 5,
        "paid_count": 2,
        "partial_count": 1,
        "pending_count": 2,
        "tds_pending_count": 2,
        "gst_awaiting_count": 3,
        "net_total": "129339.00",
        "paid_total": "47241.00",
        "tds_due_total": "1044.00"
      },
      "counts": {"all": 5, "paid": 2, "pending": 2, "partial": 1},
      "rows": [ ... see below ... ],
      "can_edit": true
    }

Map the five KPI tiles to these keys:

- **Net payable** = `net_total` (Rs 1,29,339.00); sub "5 batches"
  (`batches_total`).
- **Paid** = `paid_total` (Rs 47,241.00); sub "2 paid, 1 partial"
  (`paid_count`, `partial_count`).
- **Awaiting payment** = `pending_count` (2); sub "fully unpaid".
- **TDS to deposit** = `tds_due_total` (Rs 1,044.00); sub "2 batches pending"
  (`tds_pending_count`).
- **GST awaiting** = `gst_awaiting_count` (3); sub "partner deposits".

Each row in `rows` (one per payout batch):

    #1 partner "Anand Insure", run_no 1, net_payable "13920.00", tds "240.00",
       payment_status PAID, amount_paid "13920.00", paid_on "2026-07-31",
       payment_reference "UTR-AX-20260731-7714",
       tds_status DEPOSITED, tds_deposited_on "2026-07-31",
       tds_challan_ref "CIN-TDS-2026Q1-0007714",
       gst_registered true, gst_status DEPOSITED, gst_period "2026-07",
       has_entry true          -> fully settled (closed loop)

    #2 partner "Sundar Associates", run_no 1, net_payable "11286.00",
       tds "114.00",
       payment_status PAID, amount_paid "11286.00", paid_on "2026-07-31",
       payment_reference "UTR-SD-20260731-5120",
       tds_status DEPOSITED, tds_challan_ref "CIN-TDS-2026Q1-0005120",
       gst_registered false, gst_status NA, gst_period "",
       has_entry true          -> paid + TDS done; GST not applicable (non-GST)

    #3 partner "Patel and Co", run_no 1, net_payable "44070.00", tds "900.00",
       payment_status PARTIAL, amount_paid "22035.00", paid_on "2026-07-28",
       payment_reference "UTR-PT-20260731-3098",
       tds_status PENDING, tds_challan_ref "",
       gst_registered true, gst_status AWAITING, gst_period "",
       has_entry true          -> mid-flight: part-paid, TDS + GST outstanding

    #4 partner "GreenLeaf Advisors", run_no 1, net_payable "51663.00",
       tds "1056.00",
       payment_status PENDING, amount_paid null, paid_on null,
       payment_reference "",
       tds_status DEPOSITED, tds_deposited_on "2026-07-31",
       tds_challan_ref "CIN-TDS-2026Q1-0003114",
       gst_registered true, gst_status AWAITING, gst_period "",
       has_entry true          -> TDS deposited ahead of payment; unpaid

    #5 partner "Nirmala Brokers", run_no 1, net_payable "8400.00",
       tds "144.00",
       payment_status PENDING, amount_paid null, paid_on null,
       payment_reference "",
       tds_status PENDING, tds_challan_ref "",
       gst_registered true, gst_status AWAITING, gst_period "",
       has_entry false         -> generated batch, nothing recorded yet

Rendering rules:

- Money renders as Rs with Indian digit grouping, full 2 decimals (e.g. Rs
  44,070.00), monospace, right-aligned. A null money value (an unpaid
  `amount_paid`) renders as a **dash** (the app's em-dash) - NEVER a fabricated
  Rs 0.00.
- Status chips render the human label, not the code: payment_status ->
  "Paid" / "Partially paid" / "Pending"; tds_status -> "Deposited" /
  "Pending" / "Not applicable"; gst_status -> "Deposited by partner" /
  "Awaiting partner deposit" / "Not applicable (non-GST partner)". (The API
  already returns these labels alongside each code.)
- The reference / challan / period strings are recorded values a human typed;
  render them verbatim in monospace. An unset reference (empty string) shows
  as a dash in the drawer, not blank.
- A row's payment being Pending/Partial (rows #3, #4, #5) is the outstanding
  signal - give those rows the status-tinted treatment.

### 8. Interactions / behavior

- Change the top-bar cycle -> the whole screen re-loads for that cycle (KPIs,
  rows, filter counts).
- `lg-seg` -> client-side filter of the visible rows by payment status; the KPI
  tiles and the segment counts stay whole-cycle.
- Row click / Enter -> `lg-drawer`. Escape / close returns focus to the row
  (unless a record is mid-flight, in which case the drawer refuses to close).
- Record payment: `lg-record-payment` -> `modal-payment` -> fill (PAID prefills
  the amount to the net; PARTIAL requires an amount below the net) -> "Record
  payment" -> POST -> success flash + drawer/row re-render. Never one-click; the
  modal with the typed reference IS the deliberate action.
- Record TDS / GST: same shape via `modal-tds` / `modal-gst`.
- Every record is APPEND-and-update on the batch's single ledger entry and is
  audited server-side; correcting a recorded fact is out of scope for v1 (see
  non-goals). Nothing here dispatches or pays.

### 9. Validation & error rules

Client-side for instant feedback; the server re-enforces every rule (a
recorder cannot bypass them, and a non-recorder gets a 403).

- **Payment reference REQUIRED**: an empty reference blocks the record, error at
  the field: "A payment reference (the UTR / NEFT number) is required - the
  platform records it, it never generates one."
- **Amount rules** (at the amount field): must be positive; must not exceed the
  net payable ("The amount paid (Rs X) exceeds the net payable (Rs Y)."); a
  **PAID** record must equal the full net ("A PAID payment must settle the full
  net payable (Rs Y); record a part payment as Partial."); a **PARTIAL** record
  must be strictly less than the net ("A PARTIAL payment must be less than the
  net payable (Rs Y); a full settlement is Paid."); at most two decimal places
  ("An amount may have at most two decimal places (paise).").
- **TDS challan REQUIRED**: empty challan blocks ("A TDS challan reference is
  required - the deposit is recorded with its evidence, never a bare flag.").
  Recording TDS on a zero-TDS batch is refused ("This batch carries no TDS to
  deposit.") - the action is disabled in that case, not just error-on-submit.
- **GST period REQUIRED**: empty period blocks ("The GST return period is
  required (e.g. 2026-07)."). Recording GST for a non-GST partner is refused
  ("<Partner> is not GST-registered - there is no GST deposit to record.") -
  the action is disabled in that case.
- **Role**: the record actions are visible only to Finance/Admin (the server
  re-enforces with a 403); a non-recorder sees `lg-rolenote`.
- A server-side failure returns a plain `{detail: "<message>"}`; surface it
  verbatim in the modal's inline error slot (a domain error) or in `lg-flash`
  (a post-close failure) - never a generic "something went wrong".

### 10. Accessibility notes

- WCAG AA contrast in light and dark; no faint tokens for small captions (use
  the app's `--sub`, which passes AA).
- Every status is icon + word + shape/position, never color alone; each status
  chip carries visually-hidden text naming the track + its state so a screen
  reader hears the same meaning the glyph shows (e.g. "GST: awaiting partner
  deposit").
- Each table row has one explicit accessible name and a real focusable open
  control (do NOT make a bare `<tr>` a button); Enter/Space opens the drawer;
  visible focus ring; valid table semantics preserved.
- `lg-seg` is a radiogroup with roving tabindex + aria-checked (arrow keys move
  selection).
- The drawer and the three record modals trap focus, close on Escape (when
  safe - a mid-record modal does not close on Escape), and restore focus to
  their trigger; the busy state sets `aria-busy` + announces via a polite live
  region; on success focus moves to the `role="status"` flash.
- Number / amount fields are right-aligned tabular monospace numerics.
- All motion is gated behind `prefers-reduced-motion` (the segmented-control
  slide, the drawer slide, and any modal transition become instant).
- Both themes rendered as two stacked galleries.

### 11. Explicit non-goals / do-NOTs

- NOT a payment executor: there is NO "Pay now", NO NEFT, NO bank integration,
  NO dispatch anywhere. Every reference is TYPED IN by a human; the platform
  records, it never pays or sends. Do not invent a send/pay button.
- NOT a calc surface: this screen recomputes NO money. Net payable and TDS are
  READ from the already-computed batch; the derivation lives on Master Payout
  (the drawer only deep-links to it). Do not add a "recalculate" affordance and
  do not show a calc chain here.
- NOT a batch generator: batches are created on the Invoices screen. This
  screen never creates a batch, and a partner with no payable policy this cycle
  simply does not appear (never a fabricated Rs 0 row).
- NO editing of the partner master, the GST-registration flag, or any figure
  here - the GST-applicability of a batch is fixed at record time and is not a
  toggle on this screen.
- NO correction / delete of a recorded fact in v1 (the history is append-only).
  **OPTIONAL / FUTURE (render only as a clearly secondary, greyed "coming
  later" affordance with a "future" tag, NOT as if it works today):** a
  "Correct this record" path and a multi-tranche part-payment schedule. v1
  records a single payment status per batch; a top-up is re-recording the
  payment as Paid.
- Do not fabricate the money figures beyond section 7's synthetic values, and
  do not show a computed 0 for anything not-yet-recorded - a not-yet-paid
  amount is a dash, an outstanding track is its Pending/Awaiting chip.

### Output format (restated)

A SINGLE self-contained static HTML artifact: inline CSS only (minimal
presentational inline JS only if a state truly needs it); no external
dependencies, CDN, remote fonts/scripts/images, real logic, or network calls.
The locked Concord design system applied - one icon set, one token scheme,
status-only color. ALL states of section 6 rendered as stacked, clearly
labeled sections; BOTH themes as two stacked galleries (light then dark), not
a JS toggle. Interactive behaviors (Escape-to-close, focus-trap, the busy /
recording state) are annotated notes + the relevant focus/selected/busy
snapshots, not working interactions. Realistic synthetic data from section 7
only. Responsive.

---

## Build notes (for the Concord builder - the design tool ignores these)

1. All four endpoints exist (E5, s50): GET `/api/ledger/` (index; reads the
   `cycle` query param `YYYY-MM`, default = current month; all authenticated
   roles), POST `/api/ledger/batch/<pk>/payment/`, `/tds/`, `/gst/`
   (Finance/Admin via `ledger.LEDGER_EDIT_ROLES`; deny-before-write 403;
   KeyError -> 404, ValueError -> 400). There is NO DRF serializer - the
   responses are the plain dicts from `ledger.index()` / `ledger._batch_row()`;
   treat `ledger.py:_batch_row` as the authoritative row schema.
2. `can_edit` comes back on the GET payload (role-aware) for the UI mirror; the
   record modals + `lg-rolenote` gate on it. The record POSTs return the
   refreshed row dict (same key set as the GET rows) - re-render from THAT.
3. NEW frontend surfaces to author (none exist yet - the ledger screen is
   greenfield): (a) the TS unions in `types.ts` for `LedgerPaymentStatus`
   (`PENDING|PAID|PARTIAL`), `TdsDepositStatus` (`PENDING|DEPOSITED|NA`),
   `GstDepositStatus` (`NA|AWAITING|DEPOSITED`) + the ledger index/row response
   interfaces (money as `string | null`, the `*_label` strings, `can_edit`);
   (b) a `ledgerStatusMeta` map authored like `invoiceStatusMeta.ts` /
   `vendorLogic.ts` - a switch per track returning `{label, fg, bg, glyph}`
   from the shared Meadow tokens (Paid/Deposited -> `--ok`; Partial/Awaiting ->
   `--hold`; Pending -> neutral `--chip`/`--sub`; NA -> muted); (c) api-client
   methods `getLedger` / `recordPayment` / `recordTds` / `recordGst`. NOTE the
   three `ledger_*` AUDIT-action metas already exist in `auditActionMeta.ts`
   (payment -> ok/rupee, TDS -> ink/arrow, GST -> ink/check, all calm - "the
   ledger records facts and executes nothing") - reuse that tone choice for the
   row/track chips so the two surfaces agree.
4. Reuse (the LEGO rule): `SegmentedFilter`, the shared `DetailDrawer`,
   `StatusBadge`, and `AuditTimeline` (from `components/ChainView.tsx`) for the
   compliance-history section; copy the KPI-row pattern from Invoices
   (`iv-kpi` inline cards - there is no shared KPI primitive) and the confirm
   recipe from Users `ConfirmDialog` / VendorSync `CommitConfirm` (focus-trap
   in capture phase, Escape unless busy, both buttons disabled in flight, a
   LOUD reassurance block) - extended here with the typed inputs each record
   modal needs. No new primitives expected; the record modals are the confirm
   recipe + fields, not a new component family.
5. Naming to reconcile at wire time (not a design concern): in the row schema
   the TDS/GST status keys are `tds_status` / `gst_status` (each with a
   `*_status_label`), while the audit `_snapshot` uses `tds_deposit_status` /
   `gst_deposit_status`; payment is `payment_status` (+ `payment_status_label`)
   in the row. Bind the chips to the ROW keys.
6. The drawer's Batch header shows only the two money figures the row carries
   (net_payable, tds). The full batch derivation (gross referral, GST) and the
   per-entry compliance history are NOT on the ledger row today: the history
   binds to the existing audit log filtered by `entity_type=PaymentLedgerEntry`
   + `entity_id`; showing gross/GST inline would need the row extended or a
   small detail endpoint. Keep both as the secondary "View payout derivation"
   deep-link (to the Master Payout record) in v1; treat an inline full
   derivation as FUTURE, not a mockup feature.
7. The screen is cycle-scoped (reads `useOutletContext<ShellContext>().cycle`,
   like Invoices) and registers a `/ledger` route + an "Out"-group nav item
   (rail label "Ledger", visible to all roles - the write gate is per-action,
   not per-screen). Mirror the server `can_edit` for the record actions; the
   server stays the enforcement point.
