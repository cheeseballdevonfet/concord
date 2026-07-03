# <PROJECT> - Claude Code Context

> Keep this file DELIBERATELY THIN (target: well under 200 lines - longer
> files consume context and reduce adherence; @-imports do NOT save context).
> This file never asserts volatile state (send-state, live counts, "current"
> anything) - live state lives in the ledger. It holds only: the seams, the
> read order, the non-negotiable rules, environment facts, and commands.

## Sign-off seams - explicit user approval EVERY session before touching

- (a) <frozen region / protected subsystem - pinned by md5+anchor in
      scripts/freeze_region.py; never touch without sign-off>
- (b) <any client/external-facing send or publish>
- (c) <any change that moves the headline metric / other high-blast-radius
      action class>

## Read in this order

1. `docs/WORKLOG.md` - THE live ledger: working model, seams, backlog,
   append-only session log. Supersedes every other doc.
2. `docs/FAILURE_MODES.md` - the failure-mode catalog + what is
   machine-enforced vs convention.
3. `DEFINITION_OF_DONE.md` - the 5-step evidence protocol. A
   "done/fixed/verified" claim without pasted evidence is a rule violation.

Reference (consult when relevant): `docs/RULES.md` (incident-derived rules),
`docs/DEVELOPMENT_NOTES.md` (tooling quirks), `docs/LESSONS_FROM_SHIPS.md`
(ship lessons + pre-ship checklist).

HISTORICAL docs are stamped HISTORICAL at the top - records, not
instructions; never orient on them.

## Non-negotiable working rules

- Evidence over memory: verify against real files/outputs AFTER the last
  edit and paste the output. Subagent output is a CLAIM until re-verified;
  every delegation prompt restates the seams (subagents do not see this
  file) - use DELEGATION_PREAMBLE.txt.
- <Domain quality rule - e.g. "no silent wrong output: an explicit failure
  beats a plausible guess; suggest, don't auto-apply". Auto-applied
  heuristics burned the source project twice before this rule stuck.>
- ASCII only in authored files (preship ascii_scan enforces a shrink-only
  baseline).
- <Large-file edit rule if applicable: files >1000 lines edited via
  script, never the interactive Edit tool; verify brace balance + 0 NULs +
  md5 after every edit; any edit near EOF gets an immediate syntax check.>
- FULL-CHAIN PROPAGATION: list every parallel hardcoded list / derived
  surface pair here as you discover them: <e.g. engine file list <->
  bundler file list; new enum value -> CSS class + counter + label>.
  Pre-ship question: "will the freshly built output label, count, and
  style the new thing?"
- One sprint per chat. If a gate fails or anything is unclear: STOP and
  say so; never work around a failing check.

## Environment (verified <date> - re-verify, don't trust prose)

- <python/node/compiler versions; what runs HERE vs elsewhere; required
  PATH/env setup lines; console encoding quirks>
- git: core.autocrlf=false + `.gitattributes` `* -text` (protects hash
  freezes) - never re-enable line-ending conversion. Hooks:
  core.hooksPath=scripts/git-hooks (pre-commit runs FULL preship).
  Never use --no-verify.

## Gates + commands

```
python scripts/preship.py            # full static gates - after every edit batch
python scripts/preship.py --fast     # skips audit subprocess (turn-end speed)
python scripts/audit.py              # bug-class checks + baselines directly
python scripts/freeze_region.py      # frozen-region status
python scripts/context_pack.py       # session-start pack (also manual)
```

<Full rebuild/verify chain for this project, with expected durations and
any per-run safety rules (e.g. heavy steps need explicit user OK).>

<For metric/per-item questions on large generated outputs: build a query
index (sqlite) with per-source md5 freshness stamps; --query must REFUSE a
stale index. NEVER read the large artifacts into context.>

## Codebase map (line counts deliberately omitted - regenerate, never trust prose)

| File | Purpose |
|------|---------|
| <path> | <one-line purpose> |

## End-of-session checklist

```
[ ] Temp files deleted (no temp_*, *.bak, debug_*)
[ ] WORKLOG.md updated: session entry appended, statuses updated in place
[ ] Other docs updated ONLY if their content actually changed
[ ] DEFINITION_OF_DONE.md 5-step protocol executed per completed task
[ ] python scripts/preship.py (full) exit 0 - paste the summary
[ ] No seam touched without sign-off; nothing sent externally
[ ] Commit through the pre-commit hook (never --no-verify)
```
