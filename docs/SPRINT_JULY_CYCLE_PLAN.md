# SPRINT: THE JULY CYCLE - runbook act 6 on the hosted instance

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

The free Postgres EXPIRES 2026-08-19. Real July figures must not have
their ONLY copy on an expiring DB. Before step 3 (calculate), ONE of:

  (a) the client's paid-DB upgrade is live (check the dashboard), OR
  (b) the pg_dump path is TESTED (runbook act 0 commands: pg_dump
      --format=custom + pg_restore --list proves readable) AND a fresh
      dump is taken immediately AFTER generate (and again before the
      19th regardless).

If neither holds when the closure book arrives: STOP after ingest
(staged rows are re-creatable from the file; computed figures are not
acceptable to lose). Also confirm the CONCORD_SECRET_KEY dashboard pin
(act-0 op note, still unconfirmed s68).

## 2. Entry inputs (what unblocks the session)

- THE JULY CLOSURE BOOK from Pooja (promised "this week" of 2026-08-03).
  Alternative already staged: hosted batch 6 ('concord testing data.xlsx',
  344 HELD rows, kept at act 3 for exactly this) - use it ONLY if Pooja
  confirms in writing it IS the July closure data; else fresh upload.
- OPTIONAL pre-pass: the offered JUNE file for a test cycle - its own
  gated decision on arrival (real June data on hosted; same discipline,
  June cycle_month keeps it out of July's surfaces).
- IF Pooja's mapping answers have arrived (SME segment table / HDFC
  discriminators / life spellings / travel list): applying each is its
  own gated act BEFORE the calc run (grid_membership.create_mapping_table
  + add_alias / map_grid_names pairs, dry-run then apply, mirroring the
  s64/s68 pattern). No answer = those rows HOLD, which is correct.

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
   Life PPT 1-4, unrecognised transaction types. Evidence: run summary +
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
