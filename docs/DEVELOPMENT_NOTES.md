# Development notes - tooling quirks + domain insights

Append-only store of things an agent actually hit and would have saved
time knowing upfront. Distinct from LESSONS_FROM_SHIPS.md (shipping
discipline): this is environment facts, tool corruption modes, domain
rules that look like bugs, and corrections to earlier wrong docs. Newer
sections supersede older ones; never rewrite history - add a dated
correction.

Categories to accumulate (with the source project's exemplars as prompts):

## 1. Environment capability facts
What runs HERE vs what doesn't; exact setup lines (PATH, env vars);
pre-written responses for recurring "can you do X in this environment"
questions so the answer is pasted, not re-derived.

## 2. Tool corruption modes + detection/mitigation recipes
E.g. (inherited, all real): interactive-edit truncation near EOF (capture
line count + last function before large edits; syntax-check immediately
after any edit near EOF); NUL-byte padding making grep report "binary file
matches" (detect: count 0x00 bytes; strip); heredocs collapsing backslash
escapes into non-ASCII bytes (re-check non-ASCII count after every
scripted edit); files >~1000 lines edited via script
`.replace(old, new, 1)` with `assert count(old) == 1`, then verify NULs=0,
braces balanced, frozen-region md5 intact.

## 3. Dual-implementation invariants
Any logic implemented twice (e.g. server + client) - record the shared
key/sort/separator contracts that must not diverge, especially invisible
ones (control-char separators that editors display-strip).

## 4. Domain rules that LOOK like bugs (do-not-fix notes)
Deliberately strict formulas, intentional non-results. Write the
"do not fix" note before an agent helpfully breaks it.

## 5. External-party patterns
Numbered-point tracking, escalation counts, communication style rules,
quotes that created standing constraints.

## 6. Canonical baselines for regression
Authoritative metric tables with provenance (which machine, which run),
plus STOP rules ("if X < Y, it's a regression - halt").

## 7. Concept-drift corrections
Findings that CONTRADICT earlier docs, written so a future agent doesn't
chase a stale hypothesis. Mark AUTHORITATIVE, name the cause. "Trust the
code, not the docs" when counting anything.

## 8. Hardcoded-value distrust
Every hardcoded absolute path is a candidate bug (resolve dynamically:
try cwd, then walk-ups, accept the first candidate containing the expected
subdirs). When docs claim N files, count the actual array. Output paths
matter as much as input paths. READ THE PATHS in pasted console output -
that's primary evidence.
