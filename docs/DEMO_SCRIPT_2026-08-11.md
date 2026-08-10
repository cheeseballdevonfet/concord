# DEMO SCRIPT - management walkthrough, 2026-08-11 (slice 4)

> Authored session 81 (2026-08-10/11) per docs/SPRINT_DEMO_READY_PLAN.md
> section 4. Venue: the HOSTED instance https://concord-81gy.onrender.com
> on the freshly deployed build (7ff19cf, verified live s81). Every screen
> was browser-verified on that build: 16/16 routes render, zero console
> errors, zero page errors (WORKLOG s81 evidence).
>
> STATE ASSUMED BY THIS SCRIPT: the slice-4 hosted acts have landed under
> their recorded goes (masters applied, grid pairs applied). Test batch 6
> is KEPT on Tanish's s81 word ("i think we save it") - its 5 motor test
> policies sit consolidated in the July cycle and price nothing (motor is
> platform-held); if a July-cycle count looks odd on screen, that is why.
> Sections marked [DECISION] need Tanish's word before the demo.

## 0. Before anyone joins (Tanish, ~15 min ahead)

- WAKE THE SERVICE: open the URL, wait out the free-tier cold start
  (~1 min). Nothing else warms it.
- LOGINS: use the real accounts (pooja.shedge / OPERATIONS for the upload
  beats, tanish.ahire / ADMIN for config-side beats). Type passwords from
  the private handout, never share the screen while doing so. NOTE the
  login rate limit: 10/min per IP - a shared office IP that fumbles
  logins repeatedly waits a minute, that is the hardening working, not a
  bug.
- Have the June closure file ready to upload
  (client_data/'concord testing data june.xlsx' - the file the client
  themselves produced).
- Sessions last 10 hours; a tab left open longer shows inline errors
  until refreshed. Refresh returns to login, nothing is lost.

## 1. Dashboard - the honest zero (2 min)

Open /dashboard on July 2026. It says "This cycle has not been run yet" -
SAY THE LINE: "the platform never decorates: no data means it says no
data. Every figure you will see today is traceable to a source row, a
versioned rate, and an audit trail."

Switch the cycle picker to June 2026 after the upload beat to show the
populated view.

## 2. Business Closure - the front door (8 min)

Driver: pooja.shedge (OPERATIONS - the real chain role).

1. Upload the June closure workbook. The batch stages: every row lands
   VALID / HELD / ERROR with a named reason - nothing is silently
   dropped, nothing is guessed.
2. Open the unresolved-names rollup: the masters already know every
   company name Pooja filled on the mapping sheet (that sheet IS why
   these resolve). What stays held, stays held for a NAMED reason:
   - 'Tirupati' rows: in-house business, held by the guardrail until the
     client confirms treatment in writing (their own instruction).
   - The new people/firms (LKP, Leaz9, ...): no commercial terms on
     record - the platform refuses to invent a partner. (Their fields
     are already asked for in the open mail.)
   - SAY THE LINE: "a held row is the system refusing to guess with
     your money."
3. LIVE MAPPING BEAT [DECISION D1]: one partner alias is deliberately
   held back from the pre-applied set (default: 'Purple Finch Private
   Limited' -> Purple Finch). In the rollup, use Map-to-existing on that
   spelling, then hit Re-check: the held rows flip VALID on screen.
   That is the whole resolve loop, live, audited.
4. Consolidate the batch. Show the batch summary line.

## 3. The classification - what would compute (5 min)

[DECISION D2 - pick one before the demo]

- (a) DRY-RUN ONLY (no gated act needed): show the run_calc_cycle
  DRY-RUN classification for June (terminal or a pre-pasted slide): the
  scope count and the honest statement that June rows HOLD on grid/slab
  dating - the July rate books are blessed effective 2026-07-01 and the
  platform refuses to price June business on them. SAY THE LINE: "it
  will not apply a July rate to a June policy; when the July closure
  book arrives, these same rows price to the paise."
- (b) THE JUNE RUN, FOR REAL (needs its own recorded go, NOT yet given):
  Master Payout -> Run calculation as Finance/Admin. Every June record
  lands as a CATEGORIZED HOLD (version dating) - the Master Payout sheet
  then shows the full provenance drawer per row: which gate held it and
  why. Approvals/reports stay thin (holds do not enter the sign-off
  chain), but the hold taxonomy is demonstrated on real data.
- (c) IF THE REAL JULY BOOK HAS ARRIVED: the full money path (ingest ->
  run -> approve -> generate) becomes demoable - but EVERY step is its
  own gated act (ingest go, --apply go, generate go) and needs the paid
  DB in place first. Do not improvise this on the free DB.

## 4. Master Payout + provenance (5 min)

With whatever state D2 produced: open /payout, open one row's drawer.
Walk the derivation: source row -> rate resolution (grid version, cell,
basis) -> GST/TDS -> the audit timeline. SAY THE LINE: "every rupee is
explainable: this is the anti-Excel - the number cannot exist without
its why."
If D2=(a), show this beat on the LOCAL instance's synthetic fixtures and
SAY SO OUT LOUD ("sample data, the hosted screens go live with the July
cycle") - never present synthetic figures as client figures.

## 5. Approvals + segregation (4 min)

/approvals: the Pooja -> Rashi -> Deepak -> Finance chain, per-step
queues, and the same-actor guard (the person who approved a step cannot
approve the next). If D2 did not produce approvable records, show the
screen + the permissions matrix on /users (derived from the live server
gates, not a wall chart).

## 6. Reports, Invoices, Ledger (5 min)

- /reports: the six BRD reports + Excel exports. Recovery renders
  BLOCKED with its stated reason - scope honesty on screen.
- /invoices: the partner payout-advice preview (the branded outbound
  document). SAY THE SEAM LINE, verbatim intent: "nothing is dispatched
  from this platform today - documents stage for send, a human sends.
  When we switch sending on, it is one reviewed step, not a rewrite."
- /ledger: where payment/TDS/GST deposit facts get recorded after
  finance pays outside the platform - compliance history per payout.

## 7. Config, audit, close (4 min)

- /calc-config: GST/TDS/hold percentages as versioned, audited DATA
  (RENEWAL_HOLD_PCT=50 is already live with its provenance note).
- /audit: filter to today - every act of this very demo is already in
  the append-only trail. SAY THE LINE: "the demo you just watched wrote
  its own audit evidence."
- Close on the plan: July book -> first real cycle end-to-end, then
  launch. Questions land in the open mail thread (one thread, numbered
  items).

## Cautions (do not skip)

- NEVER run seed/test commands against the hosted instance during prep.
- Do not show the handout file or any password on screen.
- If anything refuses or holds during the demo: read the reason OUT
  LOUD and move on - the refusals are the product working (NO SILENT
  WRONG PAYOUT is the pitch, not an embarrassment).
- Free-DB expiry is 2026-08-19: the paid-DB dashboard act must land
  before real July figures are computed (separately tracked).
