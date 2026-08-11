# SPRINT: THE JULY CYCLE - runbook act 6 on the hosted instance

> SEQUENCING SUPERSEDED 2026-08-08 by `docs/SPRINT_QUEUE_2026-08-08.md`.
> This file stays authoritative for the PROCEDURE of the run; the queue
> decides what runs when, and splits this brief's steps across S5 (intake),
> S7 (calculate) and S8 (approve/generate/back up). Read the queue FIRST -
> it carries four corrections that change the plan below, most importantly:
> **2026-08-15 is a Saturday and Independence Day, so the package is owed
> by Thursday 2026-08-13**, and the pre-1-July date wall is a ~6-7% tail
> rather than a broad failure.

> STATUS: AUTHORED session 68 (2026-08-06), the named NEXT SPRINT. Start a
> fresh chat and say "run the July cycle". This brief is the session's
> instruction set; docs/HOSTED_REAL_RUNBOOK.md act 6 is the underlying
> procedure and stays authoritative where they overlap. Acts 1-5 are DONE
> (runbook EXECUTION STATUS block); this sprint is the LAST act: the first
> real ingest -> calculate -> approve -> generate on hosted.

## 0. Session discipline (restate before any act)

- EVERY act below is seam (c) (real commission data on the live DB) and
  runs only on Tanish's explicit go IN the session, in order, with the
  command/output pasted as evidence.
- Seam (b) stays CLOSED: NOTHING is dispatched. Documents freeze to the
  platform store; finance executes the bank payment OUTSIDE the platform
  and records it on the Ledger screen afterwards.
- NO SILENT WRONG PAYOUT: every hold this run surfaces is a FEATURE.
  Never work around a refusal, never silence a hold, never guess a
  mapping without finance's written answer.
- Vector: DB acts = per-act PowerShell blocks TANISH pastes (external
  DATABASE_URL set + removed inside the block, one act per shell). HTTP
  reads/config acts may run agent-side as tanish.ahire (password read
  from the local handout successor or supplied at run time - never
  printed to chat).
- APPROVALS ARE HUMAN-ONLY: Pooja/Rashi/Deepak/finance sign in as
  THEMSELVES and click their own decisions. The agent NEVER logs in as
  another person to approve - the DR-5 same-actor guard's substance is
  that distinct humans signed, not that distinct sessions did.

## 1. HARD GATE - DB durability (before any real figure lands)

**SATISFIED 2026-08-11 (s88).** The Render Postgres is on the paid
**Basic-256mb** plan (256 MB RAM / 0.1 CPU / 1 GB storage, read off the
dashboard). Branch (a) below is met: the instance no longer self-expires, so
the 2026-08-19 deadline is gone and real July figures may land. This gate no
longer blocks the sprint, and the plan id is recorded in `render.yaml`.

BOTH earlier checks are now ANSWERED off the dashboard (2026-08-11): it is the
same blueprint-managed `concord-db` instance, and Basic includes point-in-time
recovery over the **past 3 days** plus on-demand logical **exports retained at
least 7 days**.

THE OPERATING RULE THAT FALLS OUT OF THAT, and it belongs in this sprint's
steps: **three days is the window to notice a mistake.** A bad load or a wrong
correction spotted on day four cannot be rolled back. So the moment the first
real payout run lands, take a dashboard **Export** (one click, outlives the
3-day edge) and a `scripts/db_backup.py` copy (lives outside Render and proves
it restores). Add both to the run-day steps, not to a to-do list.

Watch the 1 GB storage too: documents default to DB storage, so every generated
advice and partner MIS lives as bytes inside this database.

The gate as originally written, for the record:

> The free Postgres EXPIRES 2026-08-19. Real July figures must not have
> their ONLY copy on an expiring DB. Before step 3 (calculate), ONE of:
>
>   (a) the client's paid-DB upgrade is live (check the dashboard), OR
>   (b) the pg_dump path is TESTED (runbook act 0 commands: pg_dump
>       --format=custom + pg_restore --list proves readable) AND a fresh
>       dump is taken immediately AFTER generate (and again before the
>       19th regardless).
>
> If neither holds when the closure book arrives: STOP after ingest
> (staged rows are re-creatable from the file; computed figures are not
> acceptable to lose).

Still open regardless of the plan: confirm the CONCORD_SECRET_KEY dashboard
pin (act-0 op note, unconfirmed since s68).

## 2. Entry inputs (what unblocks the session)

- THE JULY CLOSURE BOOK from Pooja (promised "this week" of 2026-08-03).
  Alternative already staged: hosted batch 6 ('concord testing data.xlsx',
  344 HELD rows, kept at act 3 for exactly this) - use it ONLY if Pooja
  confirms in writing it IS the July closure data; else fresh upload.
- THE JUNE TEST PASS IS DONE (2026-08-07, session 69, LOCAL only -
  docs/JUNE_TEST_PASS_2026-08-07.md). It was a dress rehearsal for this
  sprint and it changes three things here:
  (i) THE PRE-1-JULY DATE WALL. Every real thing loaded - grid versions
  AND partner slab assignments - is effective 2026-07-01, so a policy
  issued before 1 July resolves NOTHING and holds (June's run was 96/96
  HOLD). The July closure book WILL contain such rows. Decide with
  finance what governs pre-July issue dates BEFORE step 3, or accept
  those rows holding.
  (ii) THE NAME PRE-ACT IS THE BIGGEST LEVER. Name gaps were the ONLY
  hold class at validation (368 of 383). Ten exact aliases flipped 90
  rows; the remainder needs Pooja's decisions on 24 partner spellings +
  14 insurer spellings. Doing this BEFORE the book lands converts most of
  July's name holds into priced rows. The list is in the untracked
  client_data/june-test-pass-2026-08-07-names.txt.
  (iii) THE HYBRID TEMPLATE EXISTS. The client's export is NOT the seeded
  Master Payout shape (lowercase headers, an NBSP, and column B is
  Customer Name while column AA is the insurer). SourceTemplate 'Client
  closure export (hybrid headers)' was authored against it LOCALLY - if
  the July book has the same shape, that template must be created on
  hosted too (its column_map is in the report).
  Engine confidence gained: on the rows that priced, the engine
  reproduced the client's own June rate/gross/GST to the PAISE. The
  open money questions are F-2 (their flat 2% TDS vs our per-partner
  basis), F-4 (a portability cell paying zero where June paid 10%) and
  F-5 (a 21.5% vs 26% ICICI rate) - all three are finance's to answer.
- POOJA'S NUMBERED ANSWERS ARRIVED 2026-08-07 (the written basis:
  correspondence/2026-08-07-grid-numbered-answers-RECEIVED.md, verified
  item by item against the code). Applying each is its own gated act
  BEFORE the calc run, with real file values in hand first:
  (a) Top-up -> FRESH / Super Top-up -> RENEWAL _TRANSACTION_MAP entries
  (seam (a): the frozen engine's GAP-S1h gate consumes the map; check
  first whether Super Top-up rows' plan_type literally reads "Renewal" -
  then no entry is needed; state the E7 defeater/candidate flags in the
  sign-off); (b) the Life PPT_5 band widen to [1,5] (spec edit + archive
  + re-load, seam (a)+(c), fresh oracle proof owed); (c) Fire routing
  once the encoding choice (table source_field vs attr) is made;
  (d) the Jewellers recognition entry (the row still cannot PAY - EXACT
  insurer dim, a separate act); (e) Life plan aliases off the real
  spellings. Mechanism: grid_membership.create_mapping_table + add_alias
  / map_grid_names pairs, dry-run then apply, mirroring s64/s68. STILL
  UNANSWERED (those rows HOLD, correctly): HDFC preferred/deductible
  axes, CAR/EAR + CPM size splits (no consuming mechanism), the GMC
  triple, the remaining SME segments, travel-list spellings (authored
  from --list, not from finance).

## 3. The ordered steps (each with its evidence)

1. INGEST - as a real Operations login (Pooja herself, or Tanish
   walking her): upload the closure book on the Closure screen against
   the Master Payout Sheet template (or re-validate batch 6). EXPECT an
   unresolved-names rollup; resolve via the s60 map-to-existing /
   create-master modals + Re-check; consolidate when clean enough.
   Remaining HELD rows are RECORDED, not forced. Evidence: batch summary
   counts + the rollup before/after.
2. GATE CHECK - section 1 above must hold before proceeding.
3. CALCULATE - run_calc_cycle DRY-RUN first (classification pasted),
   then --apply (or the Master Payout "Run calculation" button as
   finance.exec/tanish.ahire). EXPECTED HOLD FAMILIES (all correct):
   every SME row (no sme_sub_line_map yet), HDFC-health + PA rows,
   unmapped life plan spellings, travel-allowlist spellings, all MOTOR,
   unrecognised transaction types (incl. Top-up spellings until the
   section-2(a) act lands), and Life PPT 1-4 UNLESS the section-2(b)
   band act landed pre-run (the 2026-08-07 answers make both of those
   families releasable by their gated pre-acts). Evidence: run summary +
   the calc_run_executed audit row + the holds breakdown.
4. APPROVE - the chain signs IN ORDER as themselves (Pooja -> Rashi ->
   Deepak -> finance.exec). The same-actor guard will bite if one person
   tries to sign twice consecutively - that is by design. Evidence:
   the approvals overview after each step.
5. GENERATE - per-partner payout batches (Finance/Admin). E7 50/50
   holds derive for renewal-only health partners (pct=50 is live); an
   on-hold partner REFUSES loudly - record, do not force. THIS is where
   act 5's deferred evidence lands: paste a payout-advice preview
   showing place-of-supply RESOLVING (WB partner CGST+SGST, other-state
   IGST) instead of "Not on record". Documents freeze to the store.
6. BACKUP - if on path 1(b): take the fresh pg_dump NOW, verify with
   pg_restore --list, store it OFF the expiring host.
7. LEDGER - after finance executes the bank payment outside the
   platform (their act, their timing): record payment/TDS/GST on the
   Ledger screen. May land in a later session.

## 4. Out of scope for this sprint (do not build or improvise)

- E7 RELEASE of held amounts (unparameterized - Rashi's Q2 answers).
- Motor activation (D-2, finance holds it for Phase 2).
- Any dispatch/send path (seam (b) - does not exist on purpose).
- SME/HDFC/life/travel mappings WITHOUT written finance answers.
- Any engine edit (frozen region; a trip = STOP, full stop).

## 5. Wrap requirements

WORKLOG session entry (the run's numbers: rows ingested/valid/held,
records calculated/held by family, chain decisions, batches generated,
holds derived, backup taken) + runbook act-6 stamp + roadmap update +
preship green + commit through the hook. The first real cycle's numbers
become the baseline the client reads - write them plainly.
