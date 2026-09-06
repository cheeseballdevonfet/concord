# REC-1 - Recoveries: record a cancellation, see what comes back

> **STATUS: SIGNED OFF AND BUILT (s107 follow-on 40, 2026-09-07).** Tanish
> ran this spec through Claude Design (export: `frontend/design-reference/
> prototypes/Recoveries (standalone).html`, untracked - it predates the R2
> addendum) and signed it off in chat ("sign off.. build it"); the screens
> are rebuilt from production LEGO with the addendum's four states added
> from this text. Conformance row: `frontend/README.md`.
>
> **ORIGINAL STATUS: SPEC FOR THE CLAUDE DESIGN ROUND (GAP-S5a R1, s107
> follow-on 35, 2026-09-06).** Backend, API, report and dashboard rollup are BUILT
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
> **R2 IS BUILT (2026-09-07, s107 follow-on 36) - see the addendum at the
> end.** An OPEN recovery now nets into the partner's next generated
> payout (oldest first, whole only if it fits); one carried two cycles is
> DUE FOR DIRECT RECOVERY (D-35). The wording below that says "netting is
> not live yet" is superseded by the addendum; everything else stands.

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

## R2 addendum (2026-09-07) - what changed on the screens once netting landed

The backend is built and gated (D-61 amended, `docs/FIX_DOSSIER.md`
2026-09-07). Payload keys are all ADDITIVE. Same LEGO, same non-goals.

**Consequence line B (record-cancellation dialog) now reads:** `This record
was paid (batch 2026-07 run 1). Recording opens a recovery of Rs 1,160.00.
It nets against the partner's next generated payout from August 2026 -
whole, only if it fits - and is flagged for direct recovery after two
cycles.`

**Report (generic table):** a new `Carried (cycles)` column (number,
right-aligned) after `Recovery`. The `Recovery` cell text comes from the
server: an APPLIED row says `Applied in the Aug 2026 payout`; an OPEN row
carried 2+ cycles says `DUE FOR DIRECT RECOVERY - carried 2 cycles (D-35)`
and its chip is RED (the one loud state on this table). Actions stay
OPEN-only; a due-direct row is exactly where `Settle directly` is expected
to be used. Payload: `recoveries[].cycles_carried`, `.direct_due`,
`.applied_batch_id`, `.applied_batch_month`; `direct_recovery_after_cycles`
on the index.

**Dashboard tile `Recovery tracking`:** add one sub-figure, `Due for direct
recovery Rs X (n)` from `kpis.recovery.direct_due_net / direct_due_count`,
in the tile's warning colour when n > 0; and `Applied Rs Y (n)` from
`applied_net / applied_count` folds into the existing `Recovered` figure's
tooltip (recovered = applied + recovered directly).

**Invoices drawer (existing screen, additive):** under the net card, when
`detail.net.recovered` is non-zero: a two-line block `Less: recoveries (n)
Rs 1,160.00` / `Amount payable Rs 16,240.00` (the second in the card's
strong style), and a collapsed list of the recoveries from
`detail.recoveries.rows` (policy no, cancelled on, net paid). The index row
gets no new column; the drawer carries it. `drift_reason` already names an
open recovery that would net and is not in the batch - render as today.

**Ledger (existing screen) - ALREADY WIRED in this slice because it is a
correctness coupling:** the record-payment dialog prefills and validates
against `amount_payable` (the server refuses a PAID at the members' net once
a recovery netted), its subtitle prints `Amount payable X (net Y less
recoveries Z)`, and the drawer shows `LESS RECOVERIES` / `AMOUNT PAYABLE`
figures only when a recovery was netted. Browser-checked 2026-09-07 on a
batch with a recovery netted; the conformance row in frontend/README.md
carries it.

**Documents (frozen artifacts, already rendered by the server):** the MIS
totals row stays the members' net; under it `Less: recoveries - cancelled
policies (n)` and `Amount payable (after recoveries)`, plus a per-policy
block; the advice prints `Net payable` / `Less: recoveries` / `Amount
payable`. The in-app DocumentModal mirrors the same three lines when
`recoveries` is present.

**Still not done, on purpose:** no partial netting control, no manual
"apply / un-apply" button (generate does it), no automatic settlement of
a due-direct recovery.
