# Probe scripts

Reusable, read-only probes referenced by a finding record repro line.
One file per probe. Each must be runnable standalone and must write
nothing (inside the repo - phase A's drill probes build a SCRATCH git
worktree under %TEMP%, mutate only that copy, and remove it).

Sanctioned exception: `phase0_make_bad_records.py` regenerates
`phase0_bad_records.jsonl` beside itself (and touches nothing else) -
several of its violation classes need byte-exact content no editor
round-trips reliably (a JSON U+200B zero-width space, a raw UTF-8
e-acute byte, a form feed inside one line, a duplicate JSON key).

## Phase 0 fixtures (the log-harness proof)

| File | What |
|------|------|
| `phase0_make_bad_records.py` | Generator for the RED fixture - one line per violation class `scripts/audit_log.py --validate` must reject |
| `phase0_bad_records.jsonl` | The RED fixture (generated). Expected: exit 1, every class named |
| `phase0_good_records.jsonl` | The GREEN fixture (hand-written). Expected: exit 0; `--report` shows a supersede trail |

## Phase A probes (harness integrity)

| File | What |
|------|------|
| `phaseA_gate_drills.sh` | A1: proves every preship gate turns RED on a deliberate violation and GREEN after restore, in a self-built scratch worktree (incl. the `--hook` exit-2 contract and the gate-crash-is-a-FAIL path). ~10 min |
| `phaseA_test_census.py` | A2 static: counts test files/classes/methods, skip machinery, no-assert tests, trivially-true assertions, loop-only/conditional-only assertion sites. Writes nothing, always exit 0 |
| `phaseA_mutation_drills.py` | A2 dynamic: 8 targeted money-path mutations outside the frozen region, full suite per mutation in a self-built scratch worktree; names the killing tests; exit 1 if any mutant survives. ~12 min |
| `phaseA_schema_diff.py` | A4 second route: builds a FRESH sqlite from the tracked migrations (in %TEMP%) and diffs every table's columns/indexes/FKs (+ CREATE TABLE text as WARN) against the live db opened mode=ro. Exit 1 on drift |

## Phase E probes (controls, guards, audit trail)

Each runs on a byte-COPY of `backend/db.sqlite3` (or copies `backend/` to a
throwaway dir) and prints the real db md5 before/after to prove it is
untouched. Writes to the copy only.

| File | What |
|------|------|
| `phaseE_e1_silent.py` | E1: RUNS the load-bearing silent-failure candidates - parse coercions (`1,50`->150, `NaN`->quiet NaN, day-first dates), the net=0 all-zero back-half + the engine net-gate boolean, and the two REFUTATIONS (an unrecognised renewal spelling HOLDs at the engine gate; the config-tie is barred by a partial-unique constraint) |
| `phaseE_e3e4_endpoints.py` | E3+E4: exercises the real view classes via APIRequestFactory - role-gated writes return 403 to VIEWER/anon (nothing written), the three un-gated writes DO write, a zero-signature batch generates, an EDIT to a negative/absurd figure persists, and the same-actor guard refuses a 2nd APPROVE |
| `phaseE_e5_guards.py` | E5: copies `backend/`, neuters each of the 5 `classify` clobber-guard branches in turn and runs `core.tests_calc_runs` from the copy (each turns RED with the named failing test); prints `has_select_for_update` on the local sqlite backend (False -> the row lock is a local no-op) |
| `phaseE_e2_audit.py` | E2: TRIES to update/delete/save-as-update an `AuditLog` row (all raise, count unchanged); enumerates via the real ModelAdmin which money/state models a superuser may add/change/delete with no audit (14) vs which are locked |
| `phaseE_append_findings.py` | Append-only writer for the phase-E records (idempotent; `--dry-run PATH` to preview). `scripts/audit_log.py --validate` is the gate |

## Phase B probes (the money path, seam (a))

Read-only. DB access is `mode=ro` URI or a byte-copy; the source rate books
are md5-pinned. Nothing is written to the real DB.

| File | What |
|------|------|
| `phaseB_shapes.py` | B0: read-only shapes inventory for the money-path audit |
| `phaseB_money_sql.py` | B route 1: raw-SQL derivations for the money-path audit |
| `phaseB_money_orm.py` | B route 2: ORM + behavioural derivations (the resolver/engine holds observed) |
| `phaseB_books.py` | B3: the stored grid cells vs the md5-pinned source books |
| `phaseB_second_chart.py` | B6: the SECOND rate chart extracted in full; `--compare` runs the client-June-vs-grid comparison |
| `phaseB_append_findings.py` | Append-only writer for the phase-B records |

## Phase C probes (real-data integrity)

Read-only. `mode=ro` SQL or byte-copies; the client workbooks via openpyxl.

| File | What |
|------|------|
| `phaseC_c1_fidelity.py` | C1: file -> staged-row fidelity, re-parsed independently |
| `phaseC_c2_consolidation.py` | C2: staged -> Policy consolidation accounting |
| `phaseC_c3_dedup.py` | C3: de-duplication - how the key is built, what slips it |
| `phaseC_c4_names.py` | C4: name resolution, both error directions |
| `phaseC_c5_masters.py` | C5: master data vs the client's own sources |
| `phaseC_c5b_partnerdata.py` | C5b: the client's 'Partner Data' sheet vs the master |
| `phaseC_c5c_insurers.py` | C5c: the insurer master vs client sources |
| `phaseC_c6_dating.py` | C6: effective dating across the three dated things |
| `phaseC_c7_precision.py` | C7: storage precision - sub-paise values in 2dp columns |
| `phaseC_append_findings.py` | Append-only writer for the phase-C records |

## Phase D probes (outputs and client-facing artifacts)

Read-only. `mode=ro` SQL / byte-copies; renders reports and the two outbound
documents and reads the produced workbooks back.

| File | What |
|------|------|
| `phaseD_d1_reports.py` | D1 (1/3): the six BRD reports + zero sweep + the Master Payout workbook |
| `phaseD_d1b_documents.py` | D1 (2/3): the two outbound documents (Partner Payout MIS + payout advice) |
| `phaseD_d1c_unresolved.py` | D1 (3/3): the unresolved-name workbook on the real June book |
| `phaseD_d2d3_real_and_config.py` | D2 + D3: the outbound documents on real data, and the document config |
| `phaseD_append_findings.py` | Append-only writer for the phase-D records |

## Phase F probes (environment + the local/hosted split)

Read-only. The hosted side is read from the LOCAL dump files under
`concord-backups/` - never a live connection.

| File | What |
|------|------|
| `phaseF_f1_local_vs_hosted.py` | F1: LOCAL sqlite vs the HOSTED dumpdata snapshot, field by field (`--local <byte-copy> --dump <dump.json>`) |
| `phaseF_append_findings.py` | Append-only writer for the phase-F records |

## Phase G probes (the claims record)

Read-only. `mode=ro` SQL / ORM / the client workbooks read first-hand.

| File | What |
|------|------|
| `phaseG_db_claims_sql.py` | G route 1: raw-SQL derivation of the ledger's DB-backed claims |
| `phaseG_db_claims_orm.py` | G route 2: Django-ORM derivation of the same claims |
| `phaseG_workbook_claims.py` | G: the client-workbook claims read first-hand from the files |

## Phase H probes (readiness)

`h1`/`h2` run the production calc command on a byte-COPY of the DB under
`%TEMP%` (delete the copies after); `h3` is pure `mode=ro`.

| File | What |
|------|------|
| `phaseH_h1_run.py` | H1: the production-path run, RUN (not simulated), on a byte-copy |
| `phaseH_h2_coverage.py` | H2: the honest coverage table, per product line |
| `phaseH_h3_evidence.py` | H3: the critical path - what has EVER run on real data |
| `phaseH_append_findings.py` | Append-only writer for the phase-H records |

## Second pass

The adversarial pass over the log itself has no probe of its own: it re-runs
the phase probes above by independent routes. Its append writer is
`phase2nd_append_findings.py` (idempotent; `scripts/audit_log.py --validate`
is the gate).
