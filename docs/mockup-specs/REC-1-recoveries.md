# REC-1 - Recoveries: record a cancellation, see what comes back

> **STATUS: SPEC FOR THE CLAUDE DESIGN ROUND (GAP-S5a R1, s107 follow-on 35,
> 2026-09-06).** Backend, API, report and dashboard rollup are BUILT
> (`core/recoveries.py`, `core/cancellation_guard.py`, D-61). This spec is
> the SCREEN half, to be run through Claude Design by Tanish, signed off,
> then rebuilt in-app from production components (the OPS-C / OPS-D route -
> never a port of the mockup's own code).
>
> **The rule this screen serves (all client-settled, DECISIONS):** a
> cancellation is recovered the month after (D-46); a partner with no
> business for two months is recovered from directly (D-35); the amount is
> what the platform PAID, copied, never re-priced; what STARTS a recovery was
> never answered and no file carries a cancellation signal, so the trigger
> is a human recording the fact WITH ITS SOURCE.
>
> **What R1 does NOT do (R2, gated):** net an open recovery against the
> partner's next payout batch. The screen must say so wherever an OPEN
> recovery is shown - it is a claim on record, not a deduction made.

## 1. Context / Goal

Two of the proposal's promises had no data home: the **Recovery Amount
Report** ("amounts recovered by insurers for cancelled policies") and the
**Recovery tracking** dashboard tile. Both now read `core.recoveries`. This
screen adds the ONE human act the data needs - recording that a policy was
cancelled - and the two Finance acts that close a recovery outside a payout.
Everything else is read.

Goal: an operator holding an insurer statement or a corrected closure sheet
can record a cancellation in under a minute, see immediately what it did
(held an unpaid record / opened a recovery of Rs X for next month), and
Finance can later settle or write off an open one with a reference.

## 2. Users + roles

- **Operations / Finance / Admin** (`RECOVERY_RECORD_ROLES` =
  `ingestion.CLOSURE_ROLES`): record a cancellation.
- **Finance / Admin** (`RECOVERY_SETTLE_ROLES` = `ledger.LEDGER_EDIT_ROLES`):
  settle directly (D-35) or write off.
- **Viewer**: sees everything, no controls. Role-locked controls are
  ABSENT, never disabled; the server sends `can_record` / `can_settle`.

## 3. Placement

Three touch points, all inside existing screens - no new top-level route:

1. **Master Payout, record drawer** - a `Record cancellation` action beside
   the existing record actions, opening the dialog in section 5. Once a
   cancellation exists the action is replaced by a read-only
   `Cancelled <date> - <source>` chip linking to the Recoveries tab.
2. **Reports screen** - the existing `Recovery` report renders through the
   generic `ReportTable` (already designed) now that `blocked` is null. It
   gains an ACTIONS column for Finance (`Settle directly` / `Write off`) on
   OPEN rows only.
3. **Dashboard** - one new KPI tile `Recovery tracking` in the existing
   tile row.

## 4. Layout regions & hierarchy

Dialog (record cancellation): title, the policy it is about (policy no,
partner, insurer, product, current record state - read-only), the form
(cancelled on, source, reference, note, insurer took back), the CONSEQUENCE
preview line, primary + cancel.

Report row actions: two quiet buttons at the row end; each opens a small
confirm dialog (settle: date + reference + note; write off: note).

Dashboard tile: label, headline count, three sub-figures.

## 5. Element-by-element inventory

**Record-cancellation dialog**
- Policy summary block (read-only): `Policy no.`, `Partner`, `Insurer`,
  `Product`, `Record: CALCULATED Rs 1,160.00 net` / `HOLD` / `APPROVED, in
  payout batch 2026-07 run 1` / `no record yet`.
- `Cancelled on` - date input, required, no future dates.
- `Source` - select from the server's `sources` list (Insurer statement /
  Closure sheet / Partner / customer / Other), required.
- `Reference` - text, 200 max, e.g. `CANC/778`, `Endorsement E-1129`.
- `Note` - text, 500 max. **Reference OR note required** - the dialog says
  why: "Where did the cancellation come from? One of these is the trace."
- `Insurer took back (Rs)` - optional money input, 2 dp, never negative.
  Help: "From the statement, if it shows. Leave blank if not stated - it
  is never derived."
- **Consequence line** (computed client-side from the record state shown,
  restated by the server response): either
  - `This record has not been paid. Recording will HOLD it out of every
    payout. Nothing is recovered.` or
  - `This record was paid (batch 2026-07 run 1). Recording opens a recovery
    of Rs 1,160.00 to net against the partner's next payout - August 2026.
    Netting is not live yet; it will show as OPEN.`
- Primary `Record cancellation`; secondary `Cancel`.

**Report (generic table) - columns**, in this order: Policy, Partner,
Insurer, Product, Cancelled on, Source, Recovery (status chip), Net paid
(to recover), Insurer took back, Reference, Actions.

**Status chips** (`RecoveryStatus`, labels from the server):
NOTHING_PAID (neutral - "held, nothing to recover"), OPEN (amber - the
claim), APPLIED (green, R2), RECOVERED_DIRECT (green), WRITTEN_OFF (grey).

**Dashboard tile `Recovery tracking`** (cycle = the cycle shown):
headline `N cancellations`; sub-figures `Open Rs X (n)`, `Recovered Rs Y
(n)`, `Caught before payment (n)`. A dash where the server sends null.

## 6. Every screen state

- No cancellations in the cycle: report renders an EMPTY TABLE with the
  report's own note (not the old BLOCKED panel); tile shows `0` and dashes.
- Loading / error: the screen's existing patterns.
- Dialog, unpaid record: consequence line A; after success a toast
  `Cancellation recorded - record held` and the drawer's action becomes the
  chip.
- Dialog, paid record: consequence line B; after success `Recovery opened -
  Rs 1,160.00 nets in August 2026 (not netted yet)`.
- Dialog, policy already cancelled: the action is absent; the chip shows
  `Cancelled 20 Jul - Insurer statement (CANC/778)`.
- Dialog refusals (server 400 rendered verbatim where the act was taken):
  future date; unknown source; neither reference nor note; negative /
  sub-paise / non-numeric amount; a second cancellation.
- Report actions: only on OPEN rows, only for `can_settle`. Settle dialog
  refuses a missing reference or a future date; write-off refuses an empty
  note. A NOTHING_PAID / APPLIED / settled row has no actions.
- Both themes; 1265px and 760px; focus returns to the opener on close;
  Escape closes; the trap holds when every control is disabled (the
  `useModal` behaviour already shared).

## 7. Data shapes + realistic synthetic sample content

`GET /api/recoveries/?cycle=2026-08` ->
```
{ cycle: "2026-08", can_record, can_settle,
  recoveries: [ { id, policy_no: "REC-0007", partner: "Bright Referrals",
    insurer: "Acme Health Insurance Company Ltd", product: "HEALTH",
    cancelled_on: "2026-07-20", source: "INSURER_STATEMENT",
    source_label: "Insurer statement", reference: "CANC/778", note: "",
    recorded_by: "Priya N", record_status_at_recording: "CALCULATED",
    paid_at_recording: false, insurer_recovered_amount: null,
    recovery_cycle: "2026-08-01", status: "NOTHING_PAID",
    status_label: "Nothing paid - record held",
    gross_referral: null, gst_amount: null, tds_amount: null,
    net_payable: null, cycles_carried: 0, applied_batch_id: null,
    settled_on: null, settled_reference: "", settled_by: null,
    settled_note: "" }, ... ],
  totals: { count, nothing_paid_count, open_count, open_net, recovered_count,
            recovered_net, written_off_count, insurer_recovered,
            insurer_stated_count },
  statuses: [{value,label}...], sources: [{value,label}...] }
```
`POST /api/recoveries/cancellations/` `{policy_id, cancelled_on, source,
reference?, note?, insurer_recovered_amount?}` -> 201 row | 400 detail |
403 | 404.
`POST /api/recoveries/<id>/settle-direct/` `{settled_on, reference, note?}`;
`POST /api/recoveries/<id>/write-off/` `{note}` -> 200 row | 400 | 403 | 404.
Dashboard: `kpis.recovery` = the `totals` object for the cycle.

Sample rows for the mockup (synthetic): three policies - one NOTHING_PAID
(held), one OPEN Rs 1,160.00 with insurer took back Rs 850.00, one
RECOVERED_DIRECT Rs 500.00 ref `NEFT/2026/0912`.

## 8. Interactions / behavior

Record -> server -> re-read the index and the record drawer (the drawer's
record now reads HOLD with the cancellation as its reason). Settle / write
off -> re-read the report. Every money value is the server's exact-decimal
string; the UI formats, never computes.

## 9. Validation & error rules

Client-side mirrors for instant feedback only - the server is the
enforcement point and its 400 renders verbatim: required date not in the
future; source from the list; reference or note; amount `^\d+(\.\d{1,2})?$`.

## 10. Accessibility notes

Dialogs: `role="dialog"`, labelled by the title, focus on the first field,
return-to-opener. Status chips carry text, never colour alone. The
consequence line is `aria-live="polite"` so a screen reader hears what the
act will do before it is taken.

## 11. Explicit non-goals / do-NOTs

- NO netting UI, no "deduct from next payout" control (R2).
- NO editing or deleting a cancellation (correct via Finance on the
  recovery; a second cancellation is refused by the server).
- NO automatic detection from any column - the source is stated by a human.
- NO negative figures anywhere in the record editor (approvals keeps that
  arm closed; a reversal is a Recovery row).
- Do NOT restyle the ReportTable or the dashboard tiles - the new tile and
  the new column use the existing components as they are.

## Build notes (not part of the mockup)

Rebuild from `ReportTable`, the dashboard `parts.tsx` tile, the record
drawer's action bar and `useModal` - the same LEGO the OPS screens used.
The conformance row goes in `frontend/README.md` after the browser pass in
both themes.
