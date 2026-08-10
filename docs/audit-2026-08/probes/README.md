# Probe scripts

Reusable, read-only probes referenced by a finding record repro line.
One file per probe. Each must be runnable standalone and must write
nothing.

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
