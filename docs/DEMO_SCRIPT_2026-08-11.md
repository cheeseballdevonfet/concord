# DEMO SCRIPT - management walkthrough, 2026-08-11 (slice 4)

> HISTORICAL - a RECORD of the 11-Aug walkthrough, not instructions.
> SUPERSEDED 2026-09-16 by `docs/DEMO_SCRIPT_2026-09-16.md`: reconciliation,
> motor, adjustments, recoveries, the payout documents and the payment
> ledger all landed after this script was written, so its screen order and
> its figures describe a build that no longer exists. Use the new script.
>
> Authored session 81 (2026-08-10/11) per docs/SPRINT_DEMO_READY_PLAN.md
> section 4. Venue: the HOSTED instance https://concord-81gy.onrender.com
> on the freshly deployed build (7ff19cf, verified live s81). Every screen
> was browser-verified on that build: 16/16 routes render, zero console
> errors, zero page errors (WORKLOG s81 evidence).
>
> **REVISED s95 (2026-08-12) - THE JULY CYCLE IS NOW LIVE ON HOSTED, and that
> changes this script materially. Read this block before the old text below.**
>
> WHAT CHANGED, all verified the same day (WORKLOG s95):
> - **July 2026 is POPULATED with REAL client figures**: 142 policies, 35
>   priced, **Rs 97,062.10** across 12 partners, matching the local blessed DB
>   to the paise. The old "open July, it says not run yet" beat is DEAD - see
>   the revised section 1.
> - **Test batch 6 is RETIRED** (Tanish's s95 go). The only batch on hosted is
>   id=11, the real July book. The old note about 5 stray motor test policies
>   no longer applies.
> - **[DECISION D2] IS ANSWERED: option (c).** The real July book HAS arrived,
>   the paid DB IS in place. Sections 3-5 run on real money, not fixtures.
> - **HSN/SAC is set to 9983** on both instances (D-13), so the payout advice
>   no longer shows a blank code.
> - The closing caution about the 2026-08-19 free-DB expiry is **STALE** -
>   the DB has been on the paid Basic plan since 2026-08-11 (D-09).
> - Purple Finch (id=20, `PFINCH`) is **still unaliased on hosted** - the live
>   mapping beat in section 2 works exactly as written. VERIFIED s95.
> - June 2026 and August 2026 are both EMPTY cycles - either can carry the
>   honest-zero beat.
> - Hosted build is `37ac949`. Every commit since is documentation only, so
>   **no deploy is needed before the demo.**
>
> **DO NOT pre-run the approvals.** An APPROVED record is skipped by
> `calc_runs` on recompute, so approving the July records now would freeze them
> before Pooja's SME and HDFC ERGO answers land. The chain is demoed LIVE - see
> the revised section 5.
>
> STATE ASSUMED BY THIS SCRIPT: the slice-4 hosted acts have landed under
> their recorded goes (masters applied, grid pairs applied).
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

## 1. Dashboard - the honest zero, THEN the real money (3 min) [REVISED s95]

Open /dashboard on **August 2026** (empty - verified s95). It says this
cycle has not been run yet. SAY THE LINE: "the platform never decorates:
no data means it says no data. Every figure you will see today is
traceable to a source row, a versioned rate, and an audit trail."

Now switch the picker to **July 2026** - their own book, live:

- **Net payable Rs 85,906.35** across **35 priced records**.
- 107 records ON HOLD, each with a named reason.

**SAY THE TWO-NUMBER LINE, and say it deliberately** - it is the single
best trust beat in the demo: "the records total Rs 97,062.10. The
dashboard says Rs 85,906.35. The difference is the 50% renewal hold this
platform applies automatically - it will not show you money as payable
that policy rules say you hold back. The two numbers are both right, and
the platform will tell you which is which every time."

If asked why 107 hold: 95 are motor, held by Deepak's own decision
pending the OD/TP basis; the rest are the SME and HDFC ERGO questions
still open in the mail thread. **That is the pitch, not an apology.**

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

## 3. The July run - REAL money, already computed (5 min) [REVISED s95]

**[DECISION D2 IS ANSWERED: option (c).]** The July book is ingested and
run on hosted. Do NOT re-run it live - it is already done, and the point
is the result plus its provenance.

1. Open /payout on July 2026: 142 rows, 35 priced, 107 held, every hold
   carrying its own reason string.
2. SAY THE LINE: "this ran on the eleventh. 142 policies from your own
   closure file. Nothing here was typed by a human."
3. Show the hold taxonomy - the four families, in their own words:
   motor (platform-held by finance's decision), SME sub-line, HDFC ERGO
   row, and unresolved partner names. **"Every one of those is a
   question we have asked you in writing. None of them is a guess."**
4. If they ask "how do we know it is right": say that the same book was
   run on a separate instance and every figure matched to the paise -
   the rate resolution was compared policy by policy BEFORE any money
   was computed, and zero rates differed.

If pressed to demonstrate a live run, use the June batch staged in
section 2 as a DRY-RUN only (`run_calc_cycle --cycle 2026-06-01`, no
`--apply`): it prints the classification and calls the engine zero
times. **Do not `--apply` June in the room** - June business on July
rate books is exactly the dating refusal, and an unplanned real run is
not a demo beat.

### The original D2 options, kept for the record

[DECISION D2 - superseded by (c) above; retained so the reasoning is not lost]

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

## 4. Master Payout + provenance (5 min) [REVISED s95]

Open /payout on July 2026 and open one PRICED row's drawer - **use a
real one, XLNC has 22 priced records and is the strongest example.**
Walk the derivation: source row -> rate resolution (grid version, cell,
basis) -> GST/TDS -> the audit timeline. SAY THE LINE: "every rupee is
explainable: this is the anti-Excel - the number cannot exist without
its why."

Then open a HELD row and walk the same drawer: it ends in a named
refusal instead of a number. **"Same machinery, same audit trail. The
platform is as explicit about what it will not pay as about what it
will."**

The old fallback ("show synthetic fixtures on local and say so out
loud") is NO LONGER NEEDED - these are the client's own figures. Do not
show synthetic data at all.

## 5. Approvals + segregation - LIVE, on real records (5 min) [REVISED s95]

**35 real July records are CALCULATED and eligible; 0 are approved and
there are 0 Approval rows. Verified s95.** The chain is walked live.

Chain: OPERATIONS -> REVIEW -> APPROVE -> RELEASE, i.e. Pooja -> Rashi ->
Deepak -> Finance.

1. As **pooja.shedge**, submit a record (or a small selection) into the
   chain from /approvals or the Master Payout row action.
2. **THE MONEY BEAT: try to approve your own submission as Pooja.** The
   same-actor guard refuses it out loud. SAY THE LINE: "the person who
   prepared it cannot be the person who signs it. That is enforced by
   the server, not by a policy document nobody reads."
3. Log in as **rashi.ops**, approve step 2. Then **deepak.choudhary**,
   step 3. Stop there unless Deepak wants to see RELEASE.
4. Show /users: the permissions matrix is derived from the live server
   gates, not a wall chart.

**CAUTIONS, both real:**
- Login is rate-limited 10/min per IP. Four logins in quick succession
  from one office IP is fine; fumbled passwords are not. Have the
  handout open privately.
- **Approve only a SMALL selection, not all 35.** An APPROVED record is
  skipped by `calc_runs` on recompute, and these records still need to
  recompute when the SME / HDFC ERGO answers arrive. Approving a handful
  is a demo; approving the book is a decision nobody has taken.

## 6. Reports, Invoices, Ledger (5 min)

- /reports: the six BRD reports + Excel exports. Recovery renders
  BLOCKED with its stated reason - scope honesty on screen.
- /invoices: the partner payout-advice preview (the branded outbound
  document). SAY THE SEAM LINE, verbatim intent: "nothing is dispatched
  from this platform today - documents stage for send, a human sends.
  When we switch sending on, it is one reviewed step, not a rewrite."
  **s95: HSN/SAC now prints 9983** (Pooja's own answer, D-13) and the
  GST state resolves, so the advice no longer shows blank fields.
  **Payment terms are still unset** - they render a LOUD "not on record"
  rather than an invented line, and that is the honest answer if asked:
  it is an open item in the mail thread. **GENERATING a payout batch is
  still a gated act (act 6 step 4) - preview only, do not generate.**
- /ledger: where payment/TDS/GST deposit facts get recorded after
  finance pays outside the platform - compliance history per payout.

## 7. Config, audit, close (4 min)

- /calc-config: GST/TDS/hold percentages as versioned, audited DATA
  (RENEWAL_HOLD_PCT=50 is already live with its provenance note).
- /audit: filter to today - every act of this very demo is already in
  the append-only trail. SAY THE LINE: "the demo you just watched wrote
  its own audit evidence."
- Close on the plan **[REVISED s95 - the plan has moved on]**: the July
  book is IN and computed; what stands between today and a first real
  payout is a short, named list - the SME sub-line, the HDFC ERGO row,
  the motor basis (Deepak's own), and payment terms. SAY THE LINE:
  "we are not waiting on the software. We are waiting on four answers,
  and every one of them is already numbered in the mail thread."

## Cautions (do not skip)

- NEVER run seed/test commands against the hosted instance during prep.
- Do not show the handout file or any password on screen.
- If anything refuses or holds during the demo: read the reason OUT
  LOUD and move on - the refusals are the product working (NO SILENT
  WRONG PAYOUT is the pitch, not an embarrassment).
- ~~Free-DB expiry is 2026-08-19~~ **STALE, removed s95.** The database
  has been on the paid Basic plan since 2026-08-11 (D-09) and the real
  July figures are already computed. Recovery window is 3 days.
- **s95 additions:**
  - Do NOT re-run the July calculation in the room. It is done, it
    matches local to the paise, and a live re-run risks a visible
    connection error for zero gain.
  - Do NOT generate a payout batch (act 6 step 4, still gated).
  - Approve only a small selection in section 5, never the whole book.
  - No deploy is needed - hosted build `37ac949` carries every code
    change; everything since is documentation.
