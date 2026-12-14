# Concord - Claude Code Context

> UNDER 200 LINES, machine-enforced by preship's `docs` gate (every line here
> taxes every turn; @-imports do NOT save context). ADD A RULE, NEVER A STORY -
> incidents go to `docs/FAILURE_MODES.md` section 4. Never assert volatile
> state (send-state, live counts, "current" anything) - that lives in the
> ledger. Only: seams, read order, rules, environment, commands.

Concord is BeyondSure's Commission Automation Platform: one audited web app
that ingests policy data, applies versioned referral grids, computes commission
(GST / TDS / partner-tier / motor OD-TP), reconciles insurer MIS, routes
records through approvals, and generates partner MIS + invoices. WHAT to build
= `PROPOSAL.md`; HOW we work = here + the ledger.

## Sign-off seams - explicit user approval EVERY session before touching

- (a) BLESSED CALCULATION LOGIC - engine formulas, referral rates, GST/TDS %,
      partner-tier %, and the motor OD/TP basis matrix once finance signs them
      off. A blessed number moves real money: a change needs sign-off AND
      red-green proof against the source sheets. `scripts/freeze_region.py`
      locks the engine compute region; any edit inside trips preship.
- (b) EXTERNAL SENDS - any email, partner/insurer MIS, invoice or payout file
      leaving the platform for a partner, insurer or BeyondSure staff.
      Irreversible and client-visible the moment it is sent. (Phase-2 direct
      payout / NEFT folds in here.)
- (c) REAL COMMISSION DATA - any operation on actual/production partner payout
      figures or the live database, vs sample/test fixtures. READS included.

## Read in this order

1. `docs/DECISIONS.md` - THE settled-answer register: what is decided, what
   is CONTESTED, and the source for each. In the context pack every session.
   **Check it before asking the user anything.**
2. `docs/WORKLOG.md` - THE live ledger: working model, seams, backlog,
   append-only session log. Supersedes every other doc.
3. `docs/FAILURE_MODES.md` - the failure-mode catalog, what is
   machine-enforced vs convention, and the incident behind each rule below.
4. `DEFINITION_OF_DONE.md` - the 5-step evidence protocol. A
   "done/fixed/verified" claim without pasted evidence is a rule violation.

Consulted when relevant, NOT every session: **`docs/DOC_MAP.md`** - every doc
by what it is FOR. Status is DATA, generated from `docs/DOC_REGISTRY.jsonl`
and gated every preship run: GOVERNS (obey now) / REFERENCE (consult when
relevant) / HISTORICAL (a record - NEVER orient on it; it says what closed
it) / UNCLASSIFIED (undecided; may only shrink). **Most docs are HISTORICAL -
never read one because its name sounds current.** To add or reclassify: edit
the REGISTRY, re-run `doc_consistency.py --write-map`, never hand-edit the
map. `docs/DOC_INDEX.md` is the human narrative.

User-facing surface: read `docs/UX_PRINCIPLES.md` + `frontend/README.md`; a NEW screen also `docs/MOCKUP_SPEC_PROTOCOL.md`.

**THE 2026-08 AUDIT IS CLOSED (s72-s85) - do not re-run it.** What remains is
the POST-AUDIT ACTION QUEUE; `python scripts/audit_log.py --report` is the
ONLY authority on which findings are still open - never memory, never this
file. History: FAILURE_MODES WR-6. Client sends, the July-run `--apply` and
any payout generate on real data each still need a fresh per-act sign-off.

## Non-negotiable working rules

- **A FIX IS NOT A FIX UNTIL THE MACHINE CAN DISPROVE IT.** A COMMAND, not
  a habit: `python scripts/fix_proof.py`, which preship runs EVERY turn. It
  reverts each behaviourally changed source file ON ITS OWN and requires my
  new tests to go RED - a test that also passes without the fix is a funnel
  and the gate names it. It also refuses a test that quietly loses
  assertions or vanishes, and refuses a money-path change carrying no
  `docs/FIX_DOSSIER.md` entry. NEVER weaken a test, narrow its inputs, or
  exempt a file to get past it: that IS the thing being checked. BEFORE
  writing the fix, answer the five questions - `python scripts/fix_proof.py
  --explain` prints them and the incident each came from. The last one
  decides shippability: if being wrong PAYS rather than HOLDS, go back.
  Scars: FAILURE_MODES WR-1.
- DON'T ASK WHAT IS ALREADY ANSWERED. Before putting ANY question to the
  user, check `docs/DECISIONS.md` and the newest answer log in
  `correspondence/`. If the answer is in the SETTLED table, asking is a rule
  violation. If it is CONTESTED, say which two answers conflict and ask for
  the one confirming line - never pick a side silently. **Before ANY
  question goes to the CLIENT this is a COMMAND, not a habit: `python
  scripts/ask_check.py <draft>` must run and its result be stamped into the
  draft** - it scores every ask against `docs/CLIENT_ANSWER_INDEX.jsonl`
  (their words, verbatim, with file:line) and exits non-zero on anything
  that looks answered. Scars: FAILURE_MODES WR-2.
- VERIFY BEFORE YOU STATE, not after. A finding does not enter a user-facing
  message until it has been checked first-hand. Announcing a half-checked
  defect and correcting it two messages later discredits every other number
  in the same message - it is worse than saying nothing. Investigate
  silently, then report once.
  **A FILENAME IS NOT CONTENTS, AND A TRACKER ROW IS NOT EVIDENCE.** Before
  saying any artifact is missing / stale / new / wrong: OPEN IT - md5 it,
  list its sheets, headers and HIDDEN rows / columns, diff it against what
  is on disk and against what is loaded. Scars: FAILURE_MODES WR-3, WR-4.
- Evidence over memory: verify against real files/outputs AFTER the last
  edit and paste the output. Subagent output is a CLAIM until re-verified;
  every delegation prompt restates the seams (subagents do not see this
  file) - use `docs/DELEGATION_PREAMBLE.txt`. A subagent claim NEVER reaches
  the user unverified, however confident it sounds.
- NO SILENT WRONG PAYOUT: an explicit failure or HOLD always beats a
  plausible guess. A reconciliation mismatch, a missing/ambiguous rate, or
  an unresolved motor OD/TP basis routes to HOLD and is surfaced - never
  auto-coerced to a number, never silently defaulted. Suggest a correction;
  a human applies it. (This IS the proposal's core risk mitigation: every
  figure must be explainable and defensible.)
- CONFIG, NOT CODE: rates, GST %, TDS %, tier % and the motor basis matrix
  are versioned + audit-logged DATA, never hardcoded constants - so
  finance/ops adjust them without a release and every change is auditable.
- ASCII only in authored files (preship ascii_scan enforces a shrink-only
  baseline; `PROPOSAL.md` is the sole grandfathered non-ASCII file).
- Large-file edit rule: any authored source file over 1000 lines is edited
  via script, never the interactive Edit tool; after each such edit verify
  brace/paren balance + 0 NUL bytes + md5, and syntax-check any edit near
  EOF. Which files are over the line: recount, never trust prose (WR-5).
- FULL-CHAIN PROPAGATION: the choice sets in `backend/core/models.py`
  (TextChoices + APPROVAL_CHAIN) are SINGLE SOURCES - every downstream layer
  (serializers, RBAC, UI, reports, exports) IMPORTS them, never redeclares.
  **`docs/PROPAGATION_MAP.md` lists every set and every surface that derives
  from it - READ IT before adding a member to any of them.** Pre-ship question:
  "will the freshly built output label, count, and style the new thing across
  ALL of the surfaces that map lists?" As you discover a new parallel list,
  add it there, not here.
- UI/UX IS A FIRST-CLASS DELIVERABLE (user directive): every end-user-facing
  surface must be high-fidelity and aesthetic - purposeful motion, ONE icon
  set, ONE design-token system, every state designed. A mockup is SIGNED OFF
  before screens get built, by the fixed route in
  `docs/MOCKUP_SPEC_PROTOCOL.md`: I author the SPEC into `docs/mockup-specs/`
  -> I BUILD the mockup here from the LOCKED look (D-95: no outside design
  tool) -> the user signs it off -> I REBUILD in-app from production
  components, never porting the mockup's raw code. Polish: render every figure
  with its provenance and make HOLD/mismatch LOUD; presentation reclassifies
  nothing. Full charter: `docs/UX_PRINCIPLES.md`.
- PLAIN AND SHORT, EVERYWHERE (user directives 2026-08-27 + 2026-09-02,
  standing): "just say what it is"; "if its short then its sweet". Lead
  with the answer, short sentences, ordinary words, ONE recommendation. No
  dramatic framing, no narrating my own process, no history unless asked.
  Chat replies: Issue / What we do / What we ask / What you do, each a
  line or two. A mail body fits one screen. Same bar for repo prose.
- One sprint per chat. If a gate fails or anything is unclear: STOP and
  say so; never work around a failing check.

## Environment (verified 2026-07-03 - re-verify, don't trust prose)

- Python 3.12.1 (invoke `python`), Node v22.13.1, Windows 11, PowerShell
  primary (git-bash available). Console often cp1252 - keep files ASCII.
- STACK (locked s3): Django + DRF, React + TS, SQLite local / PostgreSQL
  staging+prod, in-process jobs (Windows-native: NO Docker/WSL/Redis/Celery),
  object storage for documents. Keep SQL Postgres-compatible.
- Backend deps are in the project venv, NOT system python: invoke
  `.venv\Scripts\python`. Pins: `backend/requirements-dev.txt`. Local DB
  `backend/db.sqlite3` (gitignored; schema truth = tracked migrations).
- git: core.autocrlf=false + `.gitattributes` `* -text` protect the hash
  freezes - never re-enable line-ending conversion. core.hooksPath=
  scripts/git-hooks (pre-commit runs FULL preship). NEVER use --no-verify.

## Gates + commands

```
python scripts/preship.py          # ALL gates - after every edit batch
python scripts/preship.py --fast   # skips audit subprocess (turn-end speed)
python scripts/audit.py            # bug-class checks + baselines directly
python scripts/freeze_region.py    # frozen-region status
python scripts/doc_consistency.py  # doc estate; --write-map regenerates
python scripts/fix_proof.py        # red-proof; --explain prints the 5 questions
python scripts/ask_check.py <draft>  # MANDATORY before any client question
python scripts/behavior_gate.py    # django suite (also runs inside preship)
python scripts/context_pack.py     # session pack
python scripts/db_backup.py --out <path outside the repo>   # MANDATORY first
.venv\Scripts\python backend\manage.py [test core -v 2|makemigrations|migrate|runserver]
```

CAUTION: bare `manage.py test` discovers from the CWD - run it from
`backend/` or pass `core`; the behavior gate does this right.
For metric/per-item questions on large generated MIS/exports: build a sqlite
query index with per-source md5 freshness stamps and REFUSE a stale one.
NEVER read the large artifacts into context.

## Codebase map

Per-module detail + seam annotations (what each module must NEVER do):
**`docs/CODEBASE_MAP.md`**. Orientation only:

| Area | Where |
|------|-------|
| Spec + ledger | `PROPOSAL.md` (the WHAT), `docs/WORKLOG.md` (ledger), `docs/DECISIONS.md` |
| Domain truth | `models.py` - entities + the single-source choice sets |
| Money path (seam a) | `engine.py` (FROZEN region) -> `rate_resolver.py` -> `payout_holds.py`; `calc_runs.py` is the ONLY production run site |
| Config, not code | `config_service.py` (engine), `recon_config.py`, `document_config.py` |
| Front door | `ingestion.py`, `misfile.py`, `source_templates.py`; masters `partners.py` / `insurers.py` / `partner_slabs.py` / `vendor_sync.py`. Grids: `grid_loader.py`, `grid_parse_specs.py`, `grid_proof.py` (oracle), `grid_membership.py` + `grid_name_maps.py` (name -> token) |
| Downstream | `approvals.py`, `recon.py`, `invoices.py`, `documents.py`, `ledger.py`, `payouts.py`, `dashboard.py`, `reports.py`, `zero_sweep.py` (+ `_export`) |
| Surfaces | `serializers/views/urls/admin.py`; UI `frontend/src/screens/`, look frozen from `frontend/design-reference/` |
| Gates + tests | `scripts/preship.py` runs all; `backend/core/tests*.py` IS the behavior gate |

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
