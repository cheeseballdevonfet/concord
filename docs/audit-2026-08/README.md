# System-wide audit, August 2026 - findings log

The executor brief is `docs/SPRINT_SYSTEM_AUDIT_PLAN.md`. Read it before
touching anything here.

## What this is

An evidence-backed record of what is actually true about this platform,
built because the reported state stopped being trustworthy. It fixes
nothing. Every record carries the command that produced it and the output
that command printed.

## Files

| File | What |
|------|------|
| `FINDINGS.jsonl` | The log. One JSON object per line. **APPEND-ONLY.** |
| `README.md` | This file - how to read the log + the phase status table |
| `probes/` | Reusable probe scripts, so a finding can be re-run by anyone |
| `OPEN_QUESTIONS.md` | Phase G (G3): every question ever put to the client, with state + verbatim answers |
| `OUTBOUND_RECORD.md` | Phase G (G4): the true send-state of every outbound file |

## Reading it

```
python scripts/audit_log.py --report            # human summary by severity
python scripts/audit_log.py --report --phase B  # one phase
python scripts/audit_log.py --validate          # exits non-zero on a bad record
```

Never re-type a count from memory. Run `--report`.

## The rule that matters

A record with `confidence: OBSERVED` means someone RAN it and pasted the
output. `DERIVED` means it was reasoned from code and must say why it
cannot be observed. `REPORTED` is not allowed in the log at all - a doc,
a ledger entry, a code comment or an agent's summary is a lead, not a
finding.

Records are never edited or deleted. A changed verdict is a NEW record
with `supersedes` pointing at the old id, so what was believed and when
stays visible.

The validator enforces more than the schema minimum (id shape
`AUD-<AREA>-NNN` with the area token belonging to the record's phase,
pure-ASCII values, no duplicate JSON keys, linear supersede chains, no
placeholder evidence/repro, DERIVED only with its because-reason). The
full rule list lives in the `scripts/audit_log.py` docstring; every rule
is exercised RED by `probes/phase0_bad_records.jsonl` and GREEN by
`probes/phase0_good_records.jsonl`.

## Phase status

WHAT EACH PHASE WAS, and when it ran. The COUNTS are deliberately not here:

    python scripts/audit_log.py --report

prints the live record count per phase, plus how many are current and how
many superseded, straight from `FINDINGS.jsonl`. It is also the ONLY
authority on what is still open (CLAUDE.md says so, and
`docs/FAILURE_MODES.md` records why).

CORRECTED 2026-09-07 (s107 follow-on 56, AUD-2ND-009 / AUD-2ND-017). This
table used to carry per-phase record counts and the sentence "It is the only
place the overall state is written down". Both were false. Measured at the
time of correction: the G row claimed 15 records / 1 superseded against 21 /
9 in the register; B claimed 14 / 1 against 18 / 9; and phase E2E - sixteen
records - had no row at all. A table somebody must remember to update after
every phase went stale within a fortnight, and would go stale again every
time a record is appended, which by then was happening most sessions long
after the phases had closed. Counts are DATA; they are read, not retyped.
(Same move, and the same reason, as the doc estate: status lives in
`DOC_REGISTRY.jsonl` and `DOC_MAP.md` is generated.)

| Phase | Scope | Ran |
|---|---|---|
| 0 | Log harness (`scripts/audit_log.py` + preship wiring) | 2026-08-10 |
| A | Harness integrity - do the gates catch anything | 2026-08-10 |
| G | The claims record - the ledger's own numbers | 2026-08-10 (+1 in the s75 follow-on) |
| B | The money path (seam (a)) | 2026-08-10 |
| C | Real data integrity | 2026-08-10 |
| E | Controls, guards, audit trail | 2026-08-11 |
| F | Environment + the local/hosted split | 2026-08-10 |
| D | Outputs and client-facing artifacts | 2026-08-11 |
| H | Readiness, stated honestly | 2026-08-11 |
| 2nd | Adversarial pass over the log itself | 2026-08-11 |
| P | The PAYOUT HALF - approvals -> generate -> documents -> reconcile -> stage -> ledger, the six steps AUD-H3-001 recorded as never run on anything real | session 96, 2026-08-12 |
| E2E | The end-to-end pass on the hosted instance | session 98, 2026-08-15 |

Every lettered phase is CLOSED (CLAUDE.md: "THE 2026-08 AUDIT IS CLOSED
(s72-s85) - do not re-run it"). What continues is the POST-AUDIT ACTION
QUEUE, and the register - not this file - is where its state lives.

Phase P is a SECOND ROUND, opened 2026-08-12 after the lettered phases
closed - its narrative lives in `PAYOUT_HALF_REPORT.md`. It ran every write
against a throwaway copy of the local DB outside the repo; nothing was
written to the real local or hosted database.

## The second pass (2026-08-11)

Ten independent adversarial refuters attacked all 96 current records by
routes the first pass did not use (raw SQL vs ORM vs workbook; own
comparators; the two READMEs and the git history checked for conformance),
plus two cross-log refuters. **No finding was OVERTURNED.** Every verdict
held; every headline money figure re-derived exactly. Seven first-pass
records carried a wrong *internal* claim while their verdict stood, and each
is now made final by a superseding `AUD-2ND-*` record (AUD-2ND-001..007).
One of those resurrected a live concern the log had marked settled: the
AuditLog append-only guard is bypassable by `_base_manager` (pure ORM, no
raw SQL) - AUD-E2-002 is superseded to CONTROL/CONFIRMED. The pass also
found and CLOSED a mechanical gap in the validator itself (a non-ASCII value
in an extra field validated clean) - fixed in `scripts/audit_log.py` with
two new RED fixture classes, per the phase-0 harness-hardening precedent.
Running its own repros caught one self-inconsistency (a loose row count in
AUD-2ND-006), corrected by AUD-2ND-010 - the pass holding itself to the same
bar. The real DB md5 (`1c0e8e2f0e1cb974ad19b030fed64735`) was identical
before and after every probe. Summary record: AUD-2ND-008; the two README
doc-conformance fixes: AUD-2ND-009.

## Standing leads (NOT findings - each must be verified or refuted)

These came out of session 72 and are recorded here so they are not lost.
None is evidence. Each becomes a record in the log, either way.
(Phase G touched three in passing: lead 3 observed exact (AUD-G1-001),
lead 4 observed exact - all four chain counts are zero (AUD-G1-001), and
lead 6 confirmed with the 3-paise sum divergence (AUD-G1-002). Phase C
delivered the full treatment of lead 3 (AUD-C6-001) and lead 6
(AUD-C7-001), pinned the local half of lead 5 (AUD-C1-002: one distinct
June file on local disk), and closed lead 8's applied portion
(AUD-C4-001: the applied aliases ride Pooja's own fills; the two
non-verbatim mappings are disclosed, Mega tracked OPEN as AUD-C4-002).
Phase F closed lead 5 (AUD-F1-001: the full field-by-field diff off the
proven 08-09 hosted dump - money state identical, batch 6 confirmed a
different file on a different cycle; the 08-09-to-now drift window is
slice 4's fresh pre-write dump). Phase H closed lead 4's run side
(AUD-H3-001: 0 commission records on real policies, 0 calc_run audit
rows, 0 documents, all approvals/batches/ledger rows synthetic) and
re-observed lead 3 at the production run itself (AUD-H1-002: the dating
gates hold all 210 June records; the only dating-gate survivors are the
two issue-dated-2026-07-01 rows); lead 1's silent-zero classes were
NOT exercised by the H1 run - no record reached a resolved rate cell
(scoped explicitly in AUD-H1-001).)

1. A resolved rate of 0 may produce `status=CALCULATED` with an empty hold
   reason - a payout of nil that looks finished. (Phase B4, E1)
2. The client's June payout workbook contains a second rate chart
   (`Rate Chart Health`) that disagrees with the loaded Referral Grids
   book on portability. (Phase B6)
3. No grid version of any status is effective before 2026-07-01, and 75 of
   76 slab assignments are effective 2026-07-01 - both barriers for any
   policy dated earlier. (Phase C6)
4. The calc run may never have executed on real data anywhere; documents,
   commission records on real policies, and payout holds may all be zero.
   (Phase H1)
5. Hosted and local may hold different data under the same batch id, and
   every number in the ledger came from local. (Phase F1)
6. `IngestionRow.net_premium` is declared 2dp but may hold sub-paise
   values. (Phase C7)
7. The hold category reads `VERSION` for both a slab miss and a genuine
   grid-version miss, so triage by category cannot separate them.
   (Phase B2)
8. Eight partner spellings appear to have an obvious master counterpart;
   auto-mapping them was deliberately NOT done because an earlier
   by-hand attempt proposed a wrong partner. (Phase C4)
