# Failure modes + context plan

Every failure mode here must cite a REAL incident (fill the slots as they
happen to YOU - the inherited descriptions come from a prior project's
scars), its countermeasure, and whether that countermeasure is
MACHINE-ENFORCED or CONVENTION. The gap between rule and enforcement must
stay visible: section 2 inventories machine enforcement separately.

## 1. The failure-mode catalog

### FM-1: Context exhaustion / compaction loss (universal)
Late-chat quality drops as earlier constraints lose salience. After
compaction only the system prompt, the ROOT CLAUDE.md, and auto-memory are
re-injected; everything else (nested CLAUDE.md files, mid-chat instructions)
silently evaporates.
- Countermeasure (MACHINE): SessionStart hook with matcher
  `startup|resume|compact` re-injects a deterministic generated context pack
  (scripts/context_pack.py, capped under the ~10k-char hook limit).
- Countermeasure (CONVENTION): one sprint per chat; CLAUDE.md under 200
  lines; "if rules are slipping, stop and say so".
- Incident here: <fill in>

### FM-2: Rule slippage under load (universal)
Low-salience rules drop first when the model is deep in a task. The rule
holds where attention is, not where it isn't.
- Countermeasure (MACHINE): "machine memory instead of model memory" -
  preship gates run at turn end (Stop hook) and commit time (pre-commit).
  Encode a rule in a gate the same sprint it is learned.
- Design lesson: never let a heuristic AUTO-APPLY its guesses;
  suggest-only until reviewed (auto-apply burned the source project twice).
- Incident here: <fill in>

### FM-3: "Done" without proof / verification theater (universal)
Docs claim completion that disk state contradicts; subagents return
confident false claims.
- Countermeasure (CONVENTION + MACHINE backstop): DEFINITION_OF_DONE.md
  5-step protocol; claims without pasted evidence are violations; verify
  AFTER the last edit (verifying mid-batch then editing again is the trap).
- Countermeasure (MACHINE, 2026-08-20): `scripts/fix_proof.py` - a green
  suite is not proof, so the gate removes the fix and requires the tests to
  notice.
- Incident here: 2026-08-19/20. A membership change shipped with 9 new
  tests, all green, preship green, and was wrong in two places. Both were
  found only because Tanish asked "are you sure?" - twice.

### FM-4: Doc drift / duplicated state (universal)
State duplicated across docs diverges (three different "current" baselines
circulating at once; stale line numbers cited in prose).
- Countermeasure (CONVENTION): ONE live ledger (docs/WORKLOG.md); every
  other doc points at it or is stamped HISTORICAL; volatile state (e.g.
  send-state) lives in exactly ONE home; update docs ONLY if content
  actually changed (blind "update everything" causes drift too); never cite
  regenerable numbers (line counts, hashes) in prose - regenerate them.
- Incident here: <fill in>

### FM-5: Gates that protect the bug (universal design principle)
A regression gate hard-codes a baseline that CONTAINS a bug, so the correct
fix fails the gate as "REGRESSED" - the bug survives every green audit
BECAUSE the gates encode it.
- Countermeasure (DESIGN RULE): when adding any gate ask "would this gate
  block the CORRECT future fix?" If yes: make the baseline adjustable under
  sign-off with documented intent (TRIPWIRE gate), or make it non-blocking
  but loud (VISIBILITY gate that prints the decomposition every run).
  Before fixing a gate-enshrined bug, plan the baseline/sentinel
  recalibration into the same commit (the GATE-TRAP note in the backlog).
- Countermeasure (MACHINE, 2026-08-20): `fix_proof.py` refuses a test that
  loses assertions, or disappears, without RECALIBRAT* in the new text -
  the discipline is no longer only convention.
- Incident here: s99. Two resolver tests encoded the pre-fix behaviour and
  a third asserted the OPPOSITE of what the corrected rule requires. All
  three were tightened in the same commit as the fix, never relaxed.

### FM-6: Full-chain propagation misses (universal class)
A value/list defined in one layer has a PARALLEL hardcoded twin in another
layer that silently falls out of sync (file lists, enum values without
style/label/counter support downstream).
- Countermeasure (CONVENTION -> MACHINE): enumerate every parallel-list /
  derived-surface pair in CLAUDE.md; pre-ship question: "will the freshly
  built output label, count, and style the new thing?"; each once-shipped
  miss becomes a permanent audit check.
- Pairs in THIS project (single sources in backend/core/models.py; import,
  never redeclare): ProductLine, Role, ApprovalStep + APPROVAL_CHAIN,
  PartnerType, and the money/status choice sets. Downstream consumers
  (serializers, RBAC, UI gates, the 6 reports, dashboards, notifications)
  land per sprint S1-S6 - each must import these, not fork a parallel list.
  Full derived-surface map: CLAUDE.md FULL-CHAIN PROPAGATION.

### FM-7: Tool-level hazards (environment-specific instances, universal meta-rule)
Editor/tool corruption modes: edits near EOF truncating file tails, NUL
padding, console encoding errors, VCS line-ending rewrites breaking hash
freezes, heredocs eating escapes.
- Meta-rule: every tool bite becomes a written standing rule THE SAME DAY,
  plus where possible a gate accommodation or a config fix applied before
  it can strike (e.g. autocrlf=false BEFORE the first commit).
- Hazards found on THIS box: <fill in>

### FM-8: Heavy AND stale data near context (artifact-heavy projects)
(a) SIZE: multi-hundred-MB generated artifacts are fatal to read into
context. (b) FRESHNESS: a stale on-disk artifact makes even careful greps
return wrong numbers.
- Countermeasure (MACHINE): questions go through deterministic probes only;
  build a query index (sqlite) with per-source md5 freshness stamps where
  `--check` exits 1 on stale and `--query` REFUSES a stale index -
  freshness becomes an impossibility-of-error, not a discipline problem.
- Index build contracts (each earned in the source project):
  - freshness = per-source CONTENT md5, never mtime;
  - a SCHEMA_VERSION row in the meta table: an index built under an older
    schema is refused too, or old indexes silently answer new-column
    queries with NULLs;
  - build atomically (write `.tmp`, then rename over the real db);
  - fail fast if any canonical input is missing (a hardcoded allowlist of
    expected sources, not a glob-whatever-exists);
  - duplicate the canonical-source list rather than importing a top-level
    gate script (importing one EXECUTES it); keep the two lists in sync by
    a comment pointing each at the other;
  - the index is derived and gitignored; the raw artifact stays truth;
    rebuild is a fixed step of the build chain;
  - query output prints in a plain pasteable form (it IS the evidence).
- Heavy artifacts in THIS project: <fill in + ban-list them in CLAUDE.md>

### FM-9: Subagent fidelity (universal)
Subagents run in separate contexts and SKIP CLAUDE.md and git state
entirely; they know no project constraint unless the delegation prompt
restates it, and they return false claims at a measurable rate.
- Countermeasures (CONVENTION, all three):
  1. VET PROTOCOL: before any delegated claim becomes a finding, re-open
     every cited file:line YOURSELF; hunt three failure classes:
     by-design-as-bug, mis-attributed evidence, cross-agent duplicates.
  2. FINDING FORMAT: evidence (file:line) / impact / effort (S-M-L) / risk /
     confidence; LOW confidence yields an INVESTIGATE task, never a fix
     task; rejected findings get a one-line reason in a
     considered-and-rejected register so later passes don't re-litigate.
  3. PLAN DRIFT-STAMP: any plan authored ahead of execution records the
     HEAD SHA it was written at; the executor's first step is
     `git diff --stat <SHA>..HEAD -- <scope>`; ANY mismatch is a STOP.
  4. A DEDUPE LISTS ITS DROPS (s107 follow-on 21): a review workflow that
     merges findings before verifying them must PRINT what it merged away
     and the caller must eye that list. Incident: a file+line/8 bucket
     folded a HIGH finding (the Rate Grids cells table rounding every rate
     to one decimal) into an unrelated LOW finding two lines away; the
     refuters never saw it and the run reported it as covered. It was
     caught only by listing the dropped items afterwards. A mechanical
     merge is a silent cap (see FM-3) unless its casualties are shown.
  5. A PHASE THAT REPORTED AGENT FAILURES HAS NO OUTPUT (s107 follow-on
     23): the OPS-C review round's five finders returned 40 findings, then
     all 30 SKEPTICS died on a model limit and the run returned
     `survivors: []`, `refuted: []`. Read as a result that says "nothing
     survived review"; it meant "nothing was reviewed". Two of the
     unverified claims were real HIGH defects - every act time rendered
     five and a half hours early, and a BLOCKING finding rendered nowhere
     on the screen. RULE: when a phase reports failures, its output is
     VOID for that phase; re-run it or verify every claim by hand, and SAY
     which was done. Never quote a survivor count from a round whose
     verifiers did not run.
- Delegation preamble: DELEGATION_PREAMBLE.txt (restate in EVERY prompt).

### FM-10: One word, two states - "hosted" (this project, universal class)
A claim can be scrupulously measured and still be FALSE because the noun in
it names two different things. Here the word is **hosted**:
  * the hosted DATABASE - the Render Postgres, which a LOCAL script writes to
    directly the moment `DATABASE_URL` is set. Changes land instantly.
  * the hosted DEPLOYMENT - the Render web service, which only changes when
    `origin/main` moves. A commit that is not PUSHED is not live, however
    green its gates were.
Both are "hosted". Neither implies the other. Written 2026-08-15, after
Tanish read "checked on hosted, all 18 partners still resolve 18.00" and
asked how that was possible with no push - it wasn't: the run was local CODE
against hosted DATA, with origin/main five commits behind. The measurement
was real and the sentence was wrong, which is the worst combination, because
pasted evidence made it look verified.

The general shape, worth watching for beyond this word: any claim whose
subject is a PLACE ("live", "prod", "on the server", "in the app") rather
than a measured object. State the code path AND the data source separately -
"local code against the hosted database" - never one place-word for both.
- Countermeasure (MACHINE, `state_line.py`): every prompt now carries
  `deploy: pushed | UNPUSHED(n)` - the count of local commits not on
  origin/main. Reads the local ref only (no network, the hook must never
  delay a turn), so it is exact for commits made on this machine and can lag
  a push made elsewhere.
- Countermeasure (CONVENTION): a claim about the deployed app is only
  verified by exercising the DEPLOYED URL. Running local code against the
  hosted database verifies the fix against real DATA - say exactly that.

### FM-11: The fix that fits the TEST instead of the SYSTEM (this project)
The dangerous fix is not the one that fails. It is the one that passes:
narrow enough to satisfy the case in front of me, written as "make this
input work" rather than as a rule, with tests authored by the same pass
that authored the bug - so the tests agree with it. The suite goes green,
the gates go green, and the defect is a plausible number nobody looks at.
- Countermeasure (MACHINE): `scripts/fix_proof.py` in preship, every turn.
  Per-file RED proof by reverting; no quiet test weakening; a money-path
  change needs a `docs/FIX_DOSSIER.md` entry.
- Countermeasure (DESIGN RULE): the five dossier questions, answered BEFORE
  the fix - the rule without the bug; the ADJACENT inputs, measured; every
  other layer that reads the same value; what a re-load or a new month does
  to it; and whether being wrong HOLDS or PAYS.
- Incident here: s99, 2026-08-19/20. (a) Membership specificity ranked by
  `len(match_attrs)`, which silently let an unrelated 2-attribute entry
  outrank a conflicting 1-attribute one. (b) `match_attrs` compared strings
  verbatim while the front door normalised them, so the same token in
  different casing priced at 10.0000 where 15.0000 was owed - no hold, no
  marker. Nine tests, all green, both defects present.

### FM-12 - A run-site guard is a property of the run, not of the record

- A run-site hold guard (zero sweep, zero premium, twin premium, Fire
  remark, multi-year base, cancellation, PA row)
  fires only when a calc run touches the record. A record CALCULATED before
  the guard existed, or never recomputed since, carries a figure the guard
  would refuse and nothing else in the chain looks at it. Found by the s102
  completeness critic (2026-08-26): the zero sweep had an approval-time belt
  since s97; the three later guards had none. Now `approvals.RUN_SITE_GUARDS`
  re-runs each predicate at APPROVE (`RunSiteGuardBeltTests`).
- Rule: a guard's verdict is checked at EVERY gate money passes - the run
  site AND the approval - and its predicate module is the single source for
  both; a guard is not "built" until it is in `calc_runs._run_one`,
  `approvals.RUN_SITE_GUARDS`, `RunSummary` + `as_dict`, the frontend
  `CalcRunSummary` type, and this map (a standing act script loops over
  as_dict; the older one-off acts hardcode their lists and are history).
  And it needs a WAY OUT that exists from the held state (FM-13): a rule
  to record, or a fact finance confirms on the policy (core/policy_facts,
  scripts/confirm_policy_fact.py) - the s107 follow-on 45 refuters found
  two guards without one.
- The class this does NOT close: a guard that cannot SEE the input. The PA
  guard keys on 'accident' / whole-word PA; a personal-accident policy filed
  under its marketing plan name ('Personal Protect') is invisible to it and
  prices on the insurer's ordinary health row (D-37 "ON REVIEW", C-06) -
  closable only by the client's labelling or a positive plan-name
  vocabulary. Stated, not fixed.

### FM-13 - A refusal with no way out, and an override only its author saw

- Two shapes from the s102 follow-on 3 lifecycle lens (2026-08-26), both
  in the approval chain. (1) The belts of FM-12 could refuse an in-chain
  record - and nothing could then move it: `run_cycle` skips in-chain
  records, SEND_BACK was refused at the first step, REJECT is terminal and
  nothing un-rejects. The refusal text promised "recompute the cycle",
  a path that did not exist. Now a first-step SEND_BACK WITHDRAWS the
  record to the calculation run. (2) A maker-checker EDIT at the LAST
  step, then APPROVE by the same account, paid a figure nobody else saw;
  and an EDIT could change the rate alone, leaving a money set that foots
  and reads as computed while no formula produced it. Now the final
  APPROVE refuses the author of the latest money EDIT, and an EDITED
  record's figures are re-derived with the frozen formula at APPROVE.
- Rule: every refusal a gate can issue must name a path that EXISTS from
  the state the record is in (test it from that state, not from a fresh
  one); and every human override must be seen by a second person BEFORE it
  becomes final - the chain's later signers are that person at every step
  but the last, so the last step needs its own rule.
- Machine-enforced: `FinalStepSelfOverrideTests`, `FigureShapeBeltTests`,
  `test_send_back_at_first_step_withdraws_to_calculation` (RED on revert).

## 2. Machine-enforcement inventory (what does NOT depend on discipline)

| Layer | Mechanism | Command |
|-------|-----------|---------|
| Edit-time | manual gate run after every edit batch | `python scripts/preship.py` |
| Turn end | Claude Stop hook, fast gates, exit 2 + stderr feedback | `preship.py --fast --hook` |
| Session start / resume / compaction | context pack injection | `context_pack.py` |
| Every prompt | one-line state drift guard, incl. unpushed-commit count (FM-10) | `state_line.py` |
| Commit | tracked pre-commit hook, FULL gates; refuses a commit while a tracked file has unstaged changes, so the tree it checks is the tree it commits (FM-18) | `scripts/git-hooks/pre-commit` |
| Every fix | per-file RED proof by reverting + no test weakening + dossier | `python scripts/fix_proof.py` (s101: runs with the pre-commit hook's `GIT_*` variables stripped - until 2026-08-25 the worktree step had never executed inside the hook, because every commit since its birth was doc-only; found by the first source commit, not by a test). s107 follow-on 38: the NAMED harness scripts are watched too, proven by `backend/core/tests_harness.py` |
| Before a migration / real-data write | db_backup asks the source for unapplied migrations first: raw-copies a lagging sqlite database, refuses a lagging Postgres one (FM-15) | `python scripts/db_backup.py --out <outside the repo>` |
| Human | sign-off seams (see CLAUDE.md) | - |

Everything else is convention - keep this table honest.

## 3. The ratchet (how the system grows)

The static gates are regression tripwires: every check encodes an
already-found bug, so NEW bug shapes are invisible to them. Two feeds:
1. Every shipped bug: its class is added to scripts/audit.py BEFORE the bug
   is declared closed. Coverage only grows.
2. Periodic READ-ONLY discovery sweeps (multi-agent, under the FM-9 vet
   protocol, only on explicit user go): every verified finding is filed in
   the backlog AND encoded as a permanent deterministic probe in the same
   closeout - discovery finds it once, the harness guards it forever.

Re-run discipline (second and later sweeps): CARRY IN the previous
findings register and re-verify statuses instead of rediscovering; audit
only the DELTA since the last sweep plus explicitly never-audited areas;
PRE-DECLARE known staleness in the sweep prompt (shifted line numbers,
moved baselines) so the auditor does not "correct" the wrong direction -
regenerate the count, never cite prose; relax approvals only for READ-ONLY
commands (DO-NOT-EDIT absolute in audit mode); date-stamp each report.

### FM-14 - A field no layout maps is a field that does not exist (this project, universal class)

**Shape.** A guard, a rule or a resolver condition reads a stored field
(`Policy.remark`, `Policy.segment`). The field is populated by ingestion
ONLY from `column_map[<field>]`. No tracked layout maps that key. So the
field is `''` BY CONSTRUCTION on every row ever loaded, and everything
downstream that reads it is inert - silently, forever, while its docstring
says it "fails loudly on the first real value".

**Incidents.** F-8 (s98, AUD-E2E-011): `remark_guard` could never fire; a
`Fire (Decline)` row would have priced ~3x over. PA-1 (s107 follow-on 33):
`pa_guard` read `policy.segment` among its naming fields and the whole PA-1
design keyed on the segment - and every tracked layout reads the Segment
cell under `product`, maps no `segment` key, so the field was blank on all
189 policies. Found only because the premise check queried the live column
before designing against it. The backlog row, D-47 and the guard's own
docstring all described the override as the missing half; none of them
knew the field was empty.

**Rule.** Before designing ANYTHING keyed on a stored field: `SELECT
DISTINCT <field>` on the live table, and `grep` the tracked layouts for the
key. A field with one distinct value is a field with no data. If the field
can be DERIVED from a cell that IS mapped, derive it (segment <- the
product cell); if it cannot, the layout change is the first act, not the
last.

**Machine-enforced?** Partly. `template_edits` warns on unmapped OPTIONAL
fields at propose time (s107 follow-on 25), but a code path that READS a
field carries no check that any layout WRITES it. Candidate gate: a
preship lint that, for every `column_map` key read by `_get` in
`_classify_row`, asserts at least one tracked layout maps it OR a
derivation exists - not built.

### FM-15 - A backup taken with tomorrow's code (this project, universal class)

**Shape.** The backup tool serialises through the application's CURRENT
models (`dumpdata`). The operator pulls a commit that carries a migration,
runs the backup FIRST (as the rule says), then migrates. The backup fails
on the column the database does not have yet - and the one act the backup
was meant to protect is the act that broke it. The natural next move is to
migrate anyway, unbacked.

**Incident.** 2026-09-07, migration 0036 (`PayoutBatch.total_recovered`):
`db_backup.py` died with `no such column: core_payoutbatch.total_recovered`
and `migrate core` was run without a backup. The instruction that put the
backup before the migration was mine, and it was right in intent and
wrong in mechanism. Nothing was at risk that night - the migration added a
defaulted column and two checks - but the order "pull, back up, migrate"
is the ordinary one, and it was broken for every migration, not this one.

**Rule.** A backup tool must not depend on the schema it is backing up. It
asks the source for its unapplied migrations FIRST: none, dump as before;
some and sqlite, a RAW FILE COPY through the online-backup API,
integrity-checked and row-counted; some and Postgres, REFUSE and say so
(back up before deploying, or pg_dump on the host). Hosted is safe by
construction - its deploy migrates before any operator can run a backup on
it - so the case is local, and it recurs on every migration.

**Machine-enforced?** Yes, in the tool (`scripts/db_backup.py`,
`schema_lag_plan` + `raw_copy`, s107 follow-on 38), red-proven by
`backend/core/tests_harness.py` now that fix_proof watches the named
harness scripts (FEGATE-1's last part, same commit).

### FM-16 - Counting by the first-reported reason when you mean by the column (this project, universal class)

**Shape.** A hold reason is a TEXT field naming the FIRST gate a row hit.
A count of "rows blocked on X" taken by grepping that text for X is a
count of rows whose first gate was X - every row blocked earlier on
something else and ALSO belonging to X is missed. The number looks
measured, reconciles with nothing, and the natural story is that two
files got mixed.

**Incident.** 2026-08-10 (s72), the Tirupati count: 123 rows / Rs
32,54,885.05 by reason string against 140 rows / Rs 44,83,827.75 by the
partner column, on ONE batch. The s72 correction blamed "a s69 figure
from a DIFFERENT file"; phase G (AUD-G1-004) showed the 123 reproduces
exactly on this batch's own reason strings - 17 rows were blocked on the
insurer first and never mention their partner. The wrong lesson ("do not
mix files") stood until s107 follow-on 43.

**Rule.** Count membership by the column that carries it (`partner_raw`,
the FK, the category), never by what a reason string mentions. A reason
string answers "why did this row stop FIRST", nothing else. When two
counts of the same thing disagree, name the mechanism before blaming the
inputs.

**Machine-enforced?** No - a method rule for probes and ledger prose.
Phase C4 counted by `partner_raw`; the register (AUD-G1-013) points here.

### FM-17 - Reaching for git to get a clean tree, with a session's work in it (this project, universal class)

**Shape.** Proving a gate goes RED means running it against a file WITHOUT
the fix. The obvious move is to ask git for the old file - `git stash`,
`git checkout --`, `git worktree` - and every one of those operates on the
WORKING TREE, not on the one file you meant. When the tree holds hours of
uncommitted work across dozens of files, a command whose blast radius you
did not think about is one keystroke from taking all of it.

**Incident.** 2026-09-07 (s107 follow-on 48), red-proofing the new
titled-fixed-width gate. `git stash push --keep-index` with nothing staged
stashed the ENTIRE session: twenty-six modified files, including eleven
finished code items. The symptom was the audit run reporting 10 checks
instead of 12 - the new check had vanished with everything else, and the
"red proof" that followed proved nothing, because the gate under test was
also gone. `git stash pop` returned all of it and nothing was lost; the
cost was the minutes and the fact that it could as easily have gone the
other way.

**Rule.** To prove a gate against a modified file, edit THAT ONE FILE and
put it back: read it into memory, write the broken version, run the gate,
restore the original in a `finally`, and assert the md5 matches what you
read. Never use a git command that touches the tree to construct a test
state. The red proof for that gate now does exactly this and prints
`file restored byte-exact: True` with the hash.

**Machine-enforced?** No - a method rule. `scripts/fix_proof.py` does the
same thing correctly and safely (it copies the tree to a temp directory and
reverts files THERE), which is the pattern to copy when a one-file
in-memory swap is not enough.

### FM-18 - The gate checked the working tree, the commit carried the index (this project, universal class)

**Shape.** preship reads files from disk. A commit carries what is
STAGED. When a tracked file is edited but not staged, the hook checks the
edited text and the commit leaves it out: green locally, and the first
machine with a clean checkout disagrees.

**Incident.** 2026-10-05 (s112 follow-on 2), marking the reply to Pooja
SENT. `git mv` staged the rename; a script then edited the mail, the
ledger and the register; my `git add` also named the OLD path, failed on
it and staged nothing - and I had sent its stderr to /dev/null. Commit
a0e67fc carried the bare rename, so `docs/DECISIONS.md` at that commit
still named the DRAFT file. The hook passed (the disk had the fix); CI
run #116 failed the docs `paths` check two minutes later, and Tanish saw
the red X before I did. a6b2c5b carried the text four minutes after.
Docs only - nothing on hosted changed. Reproduced first-hand on a clean
checkout of a0e67fc (`doc_consistency`: 1 failed, the dead pointer) and
of a6b2c5b (0 failed).

**Rule.** What the gate checks must be what the commit carries. Never
hide `git add`'s stderr, and read `git status --short` before a commit.

**Machine-enforced?** Yes - `scripts/git-hooks/pre-commit` refuses a
commit while any tracked file has unstaged changes and names them.
Proven on the commit that added it: blocked with one file left unstaged,
passed once it was staged.

### FM-19 - The gate judged a checkout it is not (this project, universal class)

**Shape.** A gate that walks its own directory tree also walks any
checkout nested inside it. Claude Code puts a session's git worktree at
`.claude/worktrees/<name>/`, INSIDE the main checkout - so the main
checkout's gates judged the worktree's files as their own, and the
worktree's gates looked for a venv that a gitignored folder never has.

**Incident.** 2026-10-26 (s114 side session). From the main checkout,
every turn-end hook failed: `[ascii]` on the worktree's untouched copy of
PROPOSAL.md (the one grandfathered file, under a path the baseline does
not know) and `[docs]` on the worktree's ledger history paths - 704 of the
1,407 files the ASCII walk read were the worktree's. From the worktree,
the behaviour gate and fix_proof reported HARNESS SICK (no `.venv`). The
session stopped and escalated rather than work round the gate.

**Rule.** A walk stops at a directory that carries its own `.git`. A
linked worktree uses the main checkout's venv - the interpreter and the
packages; the code under test stays its own.

**Machine-enforced?** Yes - `scripts/checkout_paths.py`, used by
preship's walks, the docs gate's walks, behavior_gate and fix_proof;
red-proven by `WorktreeGatesTests` in `backend/core/tests_harness.py`.

## 4. Why each working rule exists - the incident behind it

Moved here from `CLAUDE.md` on 2026-08-29, verbatim. The RULES stay in
`CLAUDE.md` where every session reads them; the incidents live here
because they are EVIDENCE, not instructions, and 60-odd lines of
narrative in a file injected into every session buys nothing at the
moment of temptation. FM-1's own countermeasure is "CLAUDE.md under 200
lines" - that file was 263 and breaking its own rule.

Read this when a rule looks like overkill and you are about to reason
your way around it. Every one of these was written the day after
something shipped green and wrong.

### WR-1: "A fix is not a fix until the machine can disprove it"
Written s99 follow-on 7, 2026-08-20, after two defects shipped FULLY
GREEN in one change: specificity that counted attributes instead of
comparing them, and a token read verbatim in one layer and normalised in
another - Rs 30,508.47 would have priced at 10% instead of 15% with
nothing to look at. Both were found only because Tanish asked. He cannot
be the gate. The 15% reading itself was superseded on 2026-08-26 - that
policy is GROUP PA and earns 5% on the SME grid, D-37 - which is the same
lesson from the other side: the test rig was right about the mechanism
and wrong about the world.

### WR-2: "Don't ask what is already answered"
The `ask_check.py` half was written s99 after FOUR re-asks in one mail,
each found only because Tanish asked "are you sure?".
The check-DECISIONS-first half was written s94 after asking Tanish to
choose local-vs-hosted for the demo, when `docs/DEMO_SCRIPT_2026-08-11.md`
- already read that same session - names the HOSTED instance as the venue
in its header. And after asking whether to commit, which the end-of-session
checklist mandates.

### WR-3: "Verify before you state, not after"
Written s94 after reporting "the silent zero has no marker anywhere" and
then finding `backend/core/zero_sweep.py` twenty minutes later.
AGAIN 2026-10-07 (found 2026-10-08): the client was told a statement file
"has no column headings over its policy rows" and asked to re-send it. The
headings were on its fourth row, under a two-row summary. The claim came
from reading the top rows, not every row; it cost the client a wasted
request to her own colleague. Before saying a sheet lacks a heading row,
print EVERY row of it.
MACHINE-ENFORCED the day it was sent (2026-10-08): `ask_check.py` refuses a
message line that calls a client file wrong (no headings, blank, cannot be
read, wrong sheet, a missing column) unless the draft carries a
`FILE-CHECK: <path> md5=<md5>` stamp; it then opens that file itself,
prints the shape of its top rows (counts, never a cell) and refuses "no
headings" while a row reads as headings. Replayed on the real file with
the sent wording: refused, rows 1 and 4 named. Tests:
`backend/core/tests_ask_check.py`. STILL CONVENTION: a claim about a
file's CELLS ("net premium is 0") - read the cell before saying it.

### WR-4: "A filename is not contents, and a tracker row is not evidence"
Written s96 after telling Tanish two client files were missing off the
answer-log summary plus the filenames; opening them showed the grid was
already in hand AND already blessed, and only one file was actually
missing. It would have sent a wrong ask to the client.
AGAIN s116 (2026-12-14): a review of the volume grid books read cells
on HIDDEN rows and columns as live, and two asks went to the client on
them (an insurer "in two rows"; a fresh rate in a column the sheet
does not show). Drawing the sheet as Excel shows it found neither.
Before saying what a client sheet says: list its hidden rows, hidden
columns and zero-width columns, and read it without them. CONVENTION
for a review; ENFORCED for a load since the same day: the grid loader
refuses a rate or an insurer list on a cell the sheet does not show
(`cell_not_shown`, `backend/core/tests_grid_hidden_cells.py`).

### WR-5: The large-file edit rule
IN FORCE since s22. `backend/core/models.py` and
`backend/core/tests_rate_resolver.py` are both over the 1000-line limit -
recount, never trust prose.

### WR-6: The 2026-08 system audit, and why it is NOT still running
Closed 2026-08-11. `docs/SPRINT_SYSTEM_AUDIT_PLAN.md` is HISTORICAL:
every lettered phase DONE (H closed s84) AND the mandatory second pass
DONE (s85 - 0 findings overturned across all 96 records, 7 superseded for
a wrong internal claim). Corrected s91e: the CLAUDE.md block used to say
"ONLY the mandatory second pass remains", which had been untrue since s85
and would have sent a session off to re-run a finished pass. A SECOND,
narrow round ran s96 (2026-08-12) over the payout half - approvals ->
generate -> documents -> reconcile -> stage -> ledger, the six steps
AUD-H3-001 recorded as never run on anything real: 18 records under phase
`P`, narrative in `docs/audit-2026-08/PAYOUT_HALF_REPORT.md`, work queue
PAY-1..PAY-12 in the WORKLOG backlog. The s72 read-gate was MET s77
(2026-08-10): Tanish read the findings digest and gave a recorded go
(WORKLOG s77, verbatim) - build/load work resumed for the acts ENUMERATED
in `docs/SPRINT_DEMO_READY_PLAN.md` ONLY, in his chosen order (apply
mappings -> test -> the audit verifies the applied state).

WHAT REMAINS is not audit work but the POST-AUDIT ACTION QUEUE, and
`python scripts/audit_log.py --report` is the ONLY authority on which
findings are still open - never memory, never this paragraph. The log is
`docs/audit-2026-08/FINDINGS.jsonl` (append-only).
