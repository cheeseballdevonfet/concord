# Concord - Claude Code Context

> Keep this file DELIBERATELY THIN (target: well under 200 lines - longer
> files consume context and reduce adherence; @-imports do NOT save context).
> This file never asserts volatile state (send-state, live counts, "current"
> anything) - live state lives in the ledger. It holds only: the seams, the
> read order, the non-negotiable rules, environment facts, and commands.

Concord is BeyondSure's Commission Automation Platform: one audited web
platform that ingests policy data, applies versioned referral grids, computes
commission (GST / TDS / partner-tier / motor OD-TP), reconciles insurer MIS,
routes records through approvals, and generates partner MIS + invoices. WHAT
to build lives in `PROPOSAL.md`; HOW we work lives here + in the ledger.

## Sign-off seams - explicit user approval EVERY session before touching

- (a) BLESSED CALCULATION LOGIC - the commission engine formulas, referral
      rates, GST/TDS %, partner-tier %, and the motor OD/TP basis matrix once
      finance has signed them off. A blessed number moves real money; a change
      needs sign-off and lands with red-green proof against the source sheets.
      (PINNED since s62: scripts/freeze_region.py REGIONS locks the engine
      compute region; any edit inside trips preship.)
- (b) EXTERNAL SENDS - any email, partner/insurer MIS, invoice, or payout
      file leaving the platform for a partner, insurer, or BeyondSure staff.
      Irreversible and client-visible the moment it is sent. (Phase-2 direct
      payout / NEFT folds in here.)
- (c) REAL COMMISSION DATA - any operation on actual/production partner
      payout figures or the live database, vs sample/test fixtures.

## Read in this order

1. `docs/DECISIONS.md` - THE settled-answer register. What is already
   decided, what is CONTESTED, and the source for each. Injected into every
   session by the context pack. **Check it before asking the user anything.**
2. `docs/WORKLOG.md` - THE live ledger: working model, seams, backlog,
   append-only session log. Supersedes every other doc.
3. `docs/FAILURE_MODES.md` - the failure-mode catalog + what is
   machine-enforced vs convention.
4. `DEFINITION_OF_DONE.md` - the 5-step evidence protocol. A
   "done/fixed/verified" claim without pasted evidence is a rule violation.

Reference, consulted when relevant - NOT read every session:
**`docs/DOC_MAP.md`** - every doc by what it is FOR, GENERATED from
`docs/DOC_REGISTRY.jsonl` and verified on every preship run. Status is DATA,
not prose: GOVERNS (obey it now) / REFERENCE (consult when relevant) /
HISTORICAL (a record - NEVER orient on it, and it says what closed it) /
UNCLASSIFIED (undecided; that count may only shrink, and is now 0). Of
72 declared docs, 41 are HISTORICAL - do not read one because its name
sounds current.
`docs/DOC_INDEX.md` remains the human narrative for the docs it covers.
To add or reclassify a doc, edit the REGISTRY and re-run
`python scripts/doc_consistency.py --write-map`; never hand-edit the map.

Before touching a user-facing surface, read `docs/UX_PRINCIPLES.md` and
`frontend/README.md`. Before any new screen, read `docs/MOCKUP_SPEC_PROTOCOL.md`.
HISTORICAL docs are stamped HISTORICAL at the top - records, not
instructions; never orient on them.

**AUDIT COMPLETE (s72-s85, closed 2026-08-11).** `docs/SPRINT_SYSTEM_AUDIT_PLAN.md`
is HISTORICAL: every lettered phase DONE (H closed s84) AND the mandatory
second pass DONE (s85 - 0 findings overturned across all 96 records, 7
superseded for a wrong internal claim). Corrected s91e: this block used to
say "ONLY the mandatory second pass remains", which had been untrue since
s85 and would have sent a session off to re-run a finished pass. What
remains is not audit work but the POST-AUDIT ACTION QUEUE - open findings
are the queue, and `python scripts/audit_log.py --report` is the only
authority on which are still open (1 OPEN verdict: AUD-C4-002, awaiting
Pooja). Its log is `docs/audit-2026-08/FINDINGS.jsonl`
(append-only; read it with `python scripts/audit_log.py --report`, never from
memory). A SECOND, narrow round ran s96 (2026-08-12) over the payout half -
approvals -> generate -> documents -> reconcile -> stage -> ledger, the six
steps AUD-H3-001 recorded as never run on anything real: 18 records under
phase `P`, narrative in `docs/audit-2026-08/PAYOUT_HALF_REPORT.md`, work
queue PAY-1..PAY-12 in the WORKLOG backlog. The s72 read-gate was MET s77 (2026-08-10): Tanish read the findings
digest and gave a recorded go (WORKLOG s77, verbatim) - build/load work resumed
for the acts ENUMERATED in `docs/SPRINT_DEMO_READY_PLAN.md` ONLY, in his chosen
order (apply mappings -> test -> the audit verifies the applied state). Client
sends, the July-run `--apply` and any payout generate on real data still each
need their own fresh per-act sign-off.

## Non-negotiable working rules

- **A FIX IS NOT A FIX UNTIL THE MACHINE CAN DISPROVE IT.** A COMMAND, not
  a habit: `python scripts/fix_proof.py`, which preship runs EVERY turn. It
  reverts each behaviourally changed source file ON ITS OWN and requires my
  new tests to go RED - a test that also passes without the fix is a funnel
  and the gate names it. It also refuses a test that quietly loses
  assertions or vanishes, and refuses a money-path change carrying no
  `docs/FIX_DOSSIER.md` entry. NEVER weaken a test, narrow its inputs, or
  exempt a file to get past it: that IS the thing being checked. BEFORE
  writing the fix, answer the five questions (`--explain` prints them and
  the incident each came from): state the RULE without naming the bug;
  MEASURE the adjacent inputs (other casing/spelling, a missing attribute,
  another insurer/month); show every OTHER layer reading that value reads
  it the SAME way; say what a re-load or a new month does to it; and answer
  whether being wrong HOLDS or PAYS - a fix whose failure mode is a
  plausible number is not shippable, go back. (Written s99 follow-on 7,
  2026-08-20, after two defects shipped FULLY GREEN in one change:
  specificity that counted attributes instead of comparing them, and a
  token read verbatim in one layer and normalised in another - Rs 30,508.47
  would have priced at 10% instead of 15% with nothing to look at. Both
  were found only because Tanish asked. He cannot be the gate. The 15%
  reading itself was superseded on 2026-08-26 - that policy is GROUP PA and
  earns 5% on the SME grid, D-37 - which is the same lesson from the other
  side: the test rig was right about the mechanism and wrong about the
  world.)
- DON'T ASK WHAT IS ALREADY ANSWERED. Before putting ANY question to the
  user, check `docs/DECISIONS.md` and the newest answer log in
  `correspondence/`. If the answer is in the SETTLED table, asking is a rule
  violation. **Before ANY question goes to the CLIENT, this is a COMMAND, not
  a habit: `python scripts/ask_check.py <draft>` must run and its result be
  stamped into the draft** - it scores every ask against the 375-row
  `docs/CLIENT_ANSWER_INDEX.jsonl` (their words, verbatim, with file:line) and
  exits non-zero on anything that looks answered. Written s99 after FOUR
  re-asks in one mail, each found only because Tanish asked "are you sure?". If it is CONTESTED, say which two answers conflict and ask for
  the one confirming line - never pick a side silently. (Written s94 after
  asking Tanish to choose local-vs-hosted for the demo, when
  `docs/DEMO_SCRIPT_2026-08-11.md` - already read that same session - names
  the HOSTED instance as the venue in its header. And after asking whether
  to commit, which the end-of-session checklist below mandates.)
- VERIFY BEFORE YOU STATE, not after. A finding does not enter a user-facing
  message until it has been checked first-hand. Announcing a half-checked
  defect and correcting it two messages later reads as flip-flopping and
  discredits every other number in the same message - it is worse than
  saying nothing. Investigate silently, then report once. (Written s94 after
  reporting "the silent zero has no marker anywhere" and then finding
  `backend/core/zero_sweep.py` twenty minutes later.)
  **A FILENAME IS NOT CONTENTS, AND A TRACKER ROW IS NOT EVIDENCE.** Before
  saying any artifact is missing / stale / new / wrong: OPEN IT - md5 it,
  list its sheets and headers, diff it against what is on disk and against
  what is loaded. (Written s96 after telling Tanish two client files were
  missing off the answer-log summary plus the filenames; opening them showed
  the grid was already in hand AND already blessed, and only one file was
  actually missing. It would have sent a wrong ask to the client.)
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
  EOF. (IN FORCE since s22: `backend/core/models.py` and
  `backend/core/tests_rate_resolver.py` are both over the line - recount,
  never trust prose.)
- FULL-CHAIN PROPAGATION: the choice sets in `backend/core/models.py`
  (TextChoices + APPROVAL_CHAIN) are SINGLE SOURCES - every downstream layer
  (serializers, RBAC, UI, reports, exports) IMPORTS them, never redeclares.
  **`docs/PROPAGATION_MAP.md` lists every set and every surface that derives
  from it - READ IT before adding a member to any of them.** Pre-ship question:
  "will the freshly built output label, count, and style the new thing across
  ALL of the surfaces that map lists?" As you discover a new parallel list,
  add it there, not here.
- UI/UX IS A FIRST-CLASS DELIVERABLE (user directive): every end-user-facing
  surface (S5 outputs/dashboards, S6 React UI, partner-facing MIS/invoices)
  must be high-fidelity, visually rich, and aesthetic - smooth purposeful
  motion, ONE icon set, ONE design-token system, every state designed.
  Research best practice, then get a high-fidelity mockup SIGNED OFF before
  building screens. The mockup ROUTE is fixed (`docs/MOCKUP_SPEC_PROTOCOL.md`):
  I author the feature/structure/state/data/behavior SPEC (the WHAT, grounded in
  the real backend + existing components) into `docs/mockup-specs/`; the user
  pastes it into Claude Design, which applies the LOCKED look and returns a
  single self-contained static-HTML mockup showing every state; the user signs
  it off; I then REBUILD it in-app from production components (never porting the
  mockup's raw code). Polish serves clarity: the UI renders every figure + its
  provenance and makes HOLD/mismatch LOUD; presentation reclassifies nothing.
  Full charter: `docs/UX_PRINCIPLES.md`.
- PLAIN LANGUAGE, EVERYWHERE (user directive, 2026-08-27, standing):
  "no clanker language... keep it simple, understandable and actionable...
  just say what it is, no overcomplicated and complex terminologies... same
  goes with mails that we send." Short sentences, ordinary words, one
  recommendation not a menu. No dramatic framing, no invented capitalised
  terms for ordinary things, no narrating my own process. Chat replies use
  the four headings: Issue / What we do / What we ask / What you do. The
  same bar applies to client mails and to what gets written in this repo.
- One sprint per chat. If a gate fails or anything is unclear: STOP and
  say so; never work around a failing check.

## Environment (verified 2026-07-03 - re-verify, don't trust prose)

- Python 3.12.1 at `C:\Program Files\Python312\python.exe` (invoke `python`).
  Node v22.13.1. Platform: Windows 11, PowerShell primary (git-bash also
  available). Console often cp1252 - keep authored files ASCII.
- STACK (locked session 3, resolves open Q1): Django + DRF (backend),
  React + TS (front-end), SQLite locally / PostgreSQL in staging+prod,
  in-process/threaded jobs locally (Windows-native: NO Docker/WSL/Redis/
  Celery), object storage for documents. Keep SQL Postgres-compatible.
- Backend deps live in the project venv `.venv` (NOT the system python):
  invoke `.venv\Scripts\python`. Pin record: `backend/requirements.txt`
  (Django 5.2 LTS + DRF). Local dev DB: `backend/db.sqlite3` (gitignored;
  schema truth = tracked migrations).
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

App chain (all fast; no heavy-step user-OK rules needed yet):

```
python scripts/behavior_gate.py                        # django suite via the gate (also runs inside preship)
.venv\Scripts\python backend\manage.py test core -v 2  # suite directly (seconds)
.venv\Scripts\python backend\manage.py makemigrations  # after model edits
.venv\Scripts\python backend\manage.py migrate         # apply to local SQLite
.venv\Scripts\python backend\manage.py runserver       # dev server (http://127.0.0.1:8000)
```

CAUTION: bare `manage.py test` discovers from the CWD - run it from
`backend/` or pass the `core` app label; the behavior gate does this right.

For metric/per-item questions on large generated MIS/exports: build a query
index (sqlite) with per-source md5 freshness stamps; --query must REFUSE a
stale index. NEVER read the large artifacts into context.

## Codebase map

Full per-module detail, including the seam annotations that record what each
module must NEVER do: **`docs/CODEBASE_MAP.md`**. Orientation:

| Area | Where |
|------|-------|
| Spec + ledger | `PROPOSAL.md` (the WHAT), `docs/WORKLOG.md` (live ledger), `docs/DECISIONS.md` (settled answers) |
| Domain truth | `backend/core/models.py` - entities + the single-source choice sets |
| Money path (seam a) | `engine.py` (FROZEN compute region) -> `rate_resolver.py` -> `payout_holds.py`. `calc_runs.py` is the only production run site |
| Config, not code | `config_service.py` (engine), `recon_config.py` (matching), `document_config.py` (what documents print) |
| Front door | `ingestion.py` + `misfile.py` + `source_templates.py`; masters in `partners.py` / `insurers.py` / `partner_slabs.py` / `vendor_sync.py` |
| Grids | `grid_loader.py`, `grid_parse_specs.py`, `grid_proof.py` (independent oracle), `grid_membership.py` + `grid_name_maps.py` (name -> token) |
| Downstream | `approvals.py`, `recon.py`, `invoices.py` (+ `_export`), `documents.py`, `ledger.py`, `payouts.py`, `dashboard.py`, `reports.py` (+ `_export`), `zero_sweep.py` |
| Surfaces | `serializers/views/urls/admin.py`; UI in `frontend/src/screens/`, look frozen from `frontend/design-reference/` |
| Gates | `scripts/preship.py` (runs all), `behavior_gate.py`, `audit.py`, `freeze_region.py`, `context_pack.py`, `db_backup.py` |
| Tests | `backend/core/tests*.py` - IS the behavior gate |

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
