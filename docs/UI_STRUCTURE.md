# Concord UI structure (information architecture + per-screen spec)

> The STRUCTURE of the app - screens, what each displays, states - decoupled
> from visual identity. Visual design (palette/type/motion) is owned
> elsewhere (external design pass, 2026-07-05, from this brief); this doc is
> the durable structural source S5/S6 build against. Functional UX rules that
> constrain any design live in docs/UX_PRINCIPLES.md. ASCII-only (preship);
> money shown as "INR" here renders as the rupee glyph in the real UI.

## Product in one paragraph

Concord automates BeyondSure's monthly commission cycle: ingest policy data,
apply versioned referral-rate grids, compute commission (referral rate ->
partner tier -> GST -> TDS; motor OD/TP later), reconcile against insurer MIS,
route records through a multi-step approval chain, and generate partner payout
MIS + insurer invoices + reports. Users are finance/operations staff.
Promise: every rupee is calculated, reconciled, explainable and auditable -
anything uncertain is HELD and surfaced, never guessed.

## Functional guardrails (any design must hold these)

- Data-dense but scannable: mostly large tables; fast review of many rows
  (sticky headers, frozen key columns, sort/filter, density toggle).
- Status UNMISSABLE: each record is Reconciled / On Hold / Mismatch (and
  Not-found in reconciliation). Hold/mismatch stand out instantly, via
  redundant cues (icon + label + shape/position), never colour alone.
- Explainability: any commission figure opens to its full derivation
  (net premium -> rate -> tier -> gross -> +GST -> -TDS -> net) plus which
  rate-grid version and config produced it.
- Never show a fabricated number: a held record shows money as blank/dash
  with a reason, never a zero or guess.
- Irreversible/external actions (send MIS/invoice, release payout) are STAGED
  behind explicit confirmation + approval; never one-click from a bulk select.
- Accessible (WCAG AA, keyboard tables, visible focus, reduced-motion), light
  and dark themes, responsive to laptop (desktop-primary).
- INR with lakh/crore grouping (INR 12,34,567.89 in tables/detail; abbreviate
  L/Cr only in summary tiles and chart axes); right-aligned tabular figures.
- Role-gated UI: Admin, Operations, Finance, Viewer.

## Global shell

- Collapsible left sidebar, grouped:
  - Workspace: Dashboard - Business Closure (Ingestion) - Master Payout -
    Reconciliation - Approvals
  - Outputs: Reports & MIS - Invoices - Payment Ledger - Partner Adjustments - Notifications
  - Configure: Rate Grids - Grid Loads (OPS-C, s107 follow-on 23) - MIS
    Mappings - Partners - Calculation Config -
    Users & Roles - Audit Log
- Top bar: wordmark; active payout-cycle selector (e.g. "July 2026");
  global search (policy no/partner/insurer); notifications; theme toggle;
  user menu (name + role).
- Content: breadcrumb + title + description + primary actions.

## Screens (PURPOSE / LAYOUT / COMPONENTS / DATA / INTERACTIONS / STATES)

### 1. Login
Centered card; email/password (optional SSO). States: error (explains fix),
loading.

### 2. Dashboard
Current cycle at a glance. KPI tiles (Net payable, Gross referral, GST, TDS,
On-hold count & amount, Partners paid vs total, each with trend vs prior
cycle). Charts: payout by partner, commission by insurer, hold/pending aging
(0-30/31-60/61-90/90+), recovery tracking. "Needs attention" list of held/
mismatched records + pending approvals. States: empty (cycle not run),
loading.

### 3. Business Closure / Ingestion (M1)
Bring in the month's data -> consolidated validated dataset. Upload zone
(offline Excel) + connected sources (portal feed, lead sheet) with last-sync;
validation panel (valid/duplicate/error counts); consolidated table (policy
no, partner normalized, product, insurer, segment, net premium, sum insured,
dates, source). Interactions: upload, resolve validation errors, consolidate,
proceed to calc. States: uploading (determinate), validation errors (grouped,
each explains fix), empty, success.

### 4. Rate Grids (M2, versioned config)
List of grid versions by effective month + detail/editor table (product,
segment, insurer, partner type, sum-insured band, rate %, effective month,
active/archived). Interactions: upload new monthly grid; version history;
archive-and-supersede (never hard-edit an active row - corrections make a new
version, old kept for audit); compare versions. States: empty, archived
(read-only), diff.

### 5. Master Payout Sheet (M3 output) - the primary workspace
Calculated commission per policy; the review surface. Toolbar/filters + large
dense table + row detail drawer.
- Columns: checkbox, policy no, partner, product, insurer, net premium, rate,
  gross referral, GST, TDS, net payable, status, workflow step. Sticky
  header, frozen policy+status, sortable, filter by status/product/partner/
  insurer.
- Exception rows (Hold/Mismatch): visually loud, redundant cue; computed
  money cells show a dash, not a number.
- Row detail (drawer) = explainability centerpiece: full derivation chain;
  for HOLD a prominent reason and no fabricated figures; reconciliation
  summary (insurer MIS value, variance, result); record facts + rate-grid
  version link; audit timeline (who/what/when).
- Bulk actions on selection: Approve / Send back / Put on hold / Assign;
  external sends staged only.
- Run calculation (s64 RUN-SITE, the calc-run trigger): a toolbar action +
  confirm modal, shown ONLY when the server sends can_run_calc
  (Finance/Admin - the run endpoint stays the enforcement point). The
  confirm states the protection promise verbatim: approved, in-chain,
  batched and verified-reconciled records are never touched. The outcome is
  a flash sentence built from the server's summary (never re-derived):
  computed / on-hold / moved / left-untouched-by-reason, amber whenever
  anything needs a human, plus a re-run-reconciliation prompt when a
  recompute superseded unmatched MIS rows. The same action is offered from
  the empty state (whose copy already reads "then calculate").
- States: loading (skeleton), empty (filter -> offer clear; + the run action
  when permitted), all-clear, run-in-flight (button + modal both locked),
  run-outcome flash (calm / amber).

### 6. Reconciliation (M4)
Match insurer MIS vs Master Payout; hold queue; carry-forward. Import MIS
(per-insurer column mapping) + reconciliation table + hold queue. Checks:
policy-no match, premium match, incoming commission > outgoing payout ->
Matched / Mismatch / Not-found. Data: policy, Master-Payout value, insurer-MIS
value, variance, result, hold reason. Interactions: import; review; hold/
release; carry unpaid to next cycle; notify Financial Operations. States:
pre-import, mismatches queue, all reconciled.

### 7. Approvals (M5)
Chain stepper (Operations -> Review -> Approve -> Finance Release) + queue at
the current user's step + record detail with edit. Detail: read-only
breakdown + edit mode capturing BEFORE->AFTER; actions Approve / Edit /
Reject / Send back (any step can send back up the chain); every action records
who/when/decision/comment/before-after. DR-5 segregation (D-3): consecutive
stages need a DIFFERENT person - the prior-stage signer sees an amber
"segregation of duties" note, a disabled Approve (Send back / Reject / Edit
stay live) and a queue-row marker, all driven by the SERVER-sent
same_actor_blocked verdict; Admin is not exempt. GAP-DR5a (s44): the
queue-header + stepper counts are identity-aware - the overview's per-step
blocked_for_me is worded as "M need(s) a different approver", turning
HOLD-toned "all need a different approver - you signed <prior stage>" when
every record at an actionable step is blocked (a stepper count-chip dot
echoes it). States: empty queue, awaiting-others, sent-back (with reason),
segregation-blocked (you signed the previous stage), all-blocked-for-you
header.

### 8. Partner MIS & Invoices (M6)
Generate per-partner payout MIS (paid-out policies only) + insurer commission
invoices; preview before send. List of generated docs + preview. Interactions:
generate MIS/invoice; preview (Excel-like/PDF); stage for send (email) gated
behind confirmation + approval. States: none generated, draft, sent (with
timestamp + recipient log).

### 9. Reports & MIS (M7)
The six BRD reports, each with filters + export: Partner Payout MIS; Insurance
Company Commission; Recovery Amount; Pending Payout; Error Report
(mismatches/duplicates/out>in); GST & TDS. Report picker + filter bar (cycle,
partner, insurer, product) + result table + export. States: empty, loading,
exporting.

### 10. Partners (master)
Searchable list + detail: name (canonical), type (Type 1/2), GST-registered,
TDS basis (org 2% / individual 1%), relationship manager, notification emails,
renewal-hold flag. States: empty, detail/edit.

### 11. Notifications (M8)
In-app feed + email/templates + send log. Content: partner MIS emails, upload
success/failure alerts, reconciliation-mismatch alerts. States: empty, unread,
send log.

### 12. Users & Roles (M9, Admin)
Users (role Admin/Operations/Finance/Viewer, status) + permissions matrix per
role. States: empty, edit.

### 13. Audit Log (M10)
Append-only compliance trail: filterable timeline (actor, action, entity,
timestamp, before/after). Filter by entity/user/date; view before/after.
Read-only (nothing editable/deletable).

### 14. Calculation Config (Admin/Finance)
The versioned, auditable rules that move money - edited as data, never code:
GST %, TDS % (org/individual), partner-tier % (Type 1/2), renewal-hold rule
(release 50% / hold 50%), and the motor OD/TP basis matrix (vehicle category x
policy structure -> which amount). Each change versioned with effective date +
history. States: current, history/diff, edit (with confirmation - moves real
money).

### 15. MIS Mappings (recon config; DR-1b)
Per-insurer rules for READING incoming insurer MIS statements (insurers name
columns differently) - pure configuration: moves no money, runs no
reconciliation. Spec: docs/mockup-specs/DR-1b-mis-mapping-editor.md (the first
Mockup-Spec-Protocol screen). Segmented All/Active/Archived list; per-row
chips for the four canonical targets (policy_no / insurer / premium /
incoming_commission) - mapped calm, pinned-insurer calm, optional-unmapped
AMBER (never reads benign), required-unmapped RED (blocks Save); DetailDrawer
editor (create = edit form, pre-filled); archive/restore ONLY via a confirmed
standalone flag write (no hard delete, no Active toggle). Writes
Operations/Finance/Admin (recon.MAPPING_EDIT_ROLES mirror; server enforces);
other roles get the read-only drawer. States: loading, load-error+retry,
empty, filtered-empty, create, edit, per-field validation, unique-name
conflict at the Name field, archive/unarchive confirms, saving-busy
(close-locked), write-failure (drawer + modal, input kept), read-only,
save-success flash (focus moves to it), empty insurer master.

## Cross-cutting components

Dense data table (sort/filter/sticky/frozen/select/density/virtualized);
status chip; provenance/derivation panel; KPI tile + charts (bar-first);
upload/import with validation; forms + versioned-config editors with
history/diff; empty/loading(skeleton)/error states everywhere (errors explain
what+how-to-fix); toasts (routine auto-dismiss; hold/mismatch/send-failure
persist); confirmation dialogs for irreversible/external actions.

## Domain rules that shape the UI

- HOLD-not-guess; staged sends; config-not-code (versioned/audited/editable);
  full audit (who/what/when + before/after). See docs/UX_PRINCIPLES.md.
