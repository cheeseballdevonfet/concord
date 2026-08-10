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
