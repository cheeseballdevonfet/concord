# SPRINT: SYSTEM-WIDE AUDIT (executor brief)

> **Authored 2026-08-10 (session 72) at Tanish's instruction.** He does not
> trust the reported state of this project, and he is right not to: on
> 2026-08-10 alone, four separate reports about money-relevant facts were
> made and later found wrong or backwards - twice by an adversarial agent
> pass, once by running the code instead of reading it, once by a direct
> count. Every one had already been called "verified".
>
> **THIS SPRINT FIXES NOTHING. It only establishes what is true.** Its
> single deliverable is an evidence-backed findings log. No decision about
> the July run, the client, or any build work is taken until that log
> exists and Tanish has read it.
>
> **HOW TO USE THIS:** one PHASE per chat. Start a fresh chat, say which
> phase, and work only that phase. Append to the same log. Do not skip
> ahead; do not fix anything you find.

---

## 0. Session discipline (restated - a fresh chat has no memory of any of this)

### 0.1 The three sign-off seams - NEVER touch without Tanish's explicit
approval recorded in that session

- **(a) BLESSED CALCULATION LOGIC** - the commission engine formulas,
  referral rates, GST/TDS percentages, partner-tier percentages, the motor
  OD/TP basis matrix. `backend/core/engine.py` has an md5-FROZEN compute
  region (`scripts/freeze_region.py`). Any edit inside trips preship.
- **(b) EXTERNAL SENDS** - any email, partner or insurer MIS, invoice, or
  payout file leaving the platform. Irreversible and client-visible.
- **(c) REAL COMMISSION DATA** - any operation on actual production payout
  figures or the live database, as opposed to sample/test fixtures.

**THIS ENTIRE SPRINT IS READ-ONLY.** It touches none of the three. If a
phase seems to require a write to establish a fact, STOP and ask - do not
improvise a write "just to check".

### 0.2 Read before starting any phase

1. `docs/WORKLOG.md` - the live ledger. Newest entries first. **Read only
   the newest 3-4 session entries**; it is ~4700 lines.
2. `docs/FAILURE_MODES.md` - the failure-mode catalog.
3. `DEFINITION_OF_DONE.md` - the 5-step evidence protocol.
4. This file.

### 0.3 Protected trees - never modify, move or delete

`PROPOSAL.md`, `BRD_Automation_of_Commission_Model.docx`, the proposal PDF,
`Online data Workings/`, `client_data/`.

### 0.4 Environment

- Python 3.12 in the project venv: invoke `.venv\Scripts\python`.
  Django entry point is `backend/manage.py`.
- Local dev DB `backend/db.sqlite3` **contains real client data**.
- Windows 11, PowerShell primary, git-bash also available.
- Console is often cp1252 - keep any authored file ASCII.
- Multi-line python through the Django shell: write to a temp file OUTSIDE
  the repo and `exec(open(...).read())`. Piping a heredoc into
  `manage.py shell` MANGLES indented blocks and will silently run only part
  of your script. This has bitten before.
- Never read large generated artifacts or 24MB+ client workbooks fully into
  context. Use `openpyxl` with `read_only=True` and iterate only what you
  need.

### 0.5 Field-name traps (verified - do not guess)

| You will assume | It is actually |
|---|---|
| `Policy.product_line` | `Policy.product` |
| `Insurer.name` | `Insurer.canonical_name` |
| `IngestionRow.partner_name` | `IngestionRow.partner_raw` / `insurer_raw` |
| `PartnerSlabAssignment.effective_from` | `.effective_month` |
| `RateGridVersion.label` | check the model |

Read `backend/core/models.py` for the real names before every query.

---

## 1. THE RULES OF EVIDENCE

These exist because the failures this sprint responds to were all the same
two habits: **reporting a simulation as an observation**, and **sourcing a
claim from a docstring or a prior report instead of from code or data.**

### 1.1 The confidence ladder - every finding carries exactly one

| Level | Means | Allowed as final? |
|---|---|---|
| `OBSERVED` | You RAN it and pasted the real output | Yes |
| `DERIVED` | You read the code and reasoned | Only with an explicit "cannot be observed because X" |
| `REPORTED` | A doc, ledger entry, comment or agent said so | **NEVER** - must be escalated or dropped |

A `REPORTED` finding is not a finding. It is a lead.

### 1.2 Simulation is not observation

If you changed a date, forced an `as_of`, monkeypatched, used a fixture, or
ran anything other than the exact path production uses - **say so in the
finding, in those words**, and state what the production path does
instead. The 2026-08-10 "9 of 19 policies price" report was a forced-date
simulation quoted as production behaviour; the production number was 0.

### 1.3 Two independent derivations for anything about money

Any finding that touches a rupee figure, a rate, a count of policies, or a
payout must be derived **twice, by different routes** - e.g. once through
the Django ORM and once through raw SQL against
`file:backend/db.sqlite3?mode=ro`; or once from the DB and once from the
source workbook. If the two disagree, THAT is the finding.

### 1.4 Never check a source against itself

The 2026-08-10 portability error: the May-June grid book was cited as
independent corroboration of the July grid book. They are the same file
(0 cell differences). Before citing corroboration, prove the two sources
are actually distinct - diff them, or state their provenance.

### 1.5 No claim survives without a repro line

Every finding carries a single copy-pasteable command that reproduces it.
If you cannot write that line, you do not have a finding.

---

## 2. THE FINDINGS LOG

### 2.1 Where it lives

```
docs/audit-2026-08/FINDINGS.jsonl     <- the log; one JSON object per line, append-only
docs/audit-2026-08/README.md          <- how to read it, and the phase status table
docs/audit-2026-08/probes/            <- reusable probe scripts (see 2.4)
```

`FINDINGS.jsonl` is **append-only**. Never edit or delete a line. To change
a finding's verdict, append a new record with `supersedes` set to the old
`id`. The history of what was believed and when is part of the audit.

### 2.2 The record schema - every field required

```json
{
  "id": "AUD-B3-004",
  "phase": "B",
  "area": "B3 rounding and quantisation",
  "title": "one line, no hedging",
  "severity": "BLOCKER|MONEY|CORRECTNESS|CONTROL|HYGIENE|INFO",
  "verdict": "CONFIRMED|REFUTED|UNVERIFIABLE|OPEN",
  "confidence": "OBSERVED|DERIVED",
  "claim_under_test": "verbatim prior claim + source file:line, or null",
  "method": "exactly what you did, in order",
  "evidence": "VERBATIM output. Mark any trim as [...trimmed N lines...]",
  "second_derivation": "the different route you used, and its result",
  "finding": "what is actually true, in plain words",
  "impact": "who or what is affected, and how big",
  "money_at_risk": "rupee figure or 'none'",
  "production_path": "does this describe what production does? if not, what does?",
  "repro": "one copy-pasteable command",
  "owner": "us|client|undecided",
  "fix_sketch": "one line - NOT to be implemented this sprint",
  "supersedes": "AUD-... or null",
  "session": "audit phase X, YYYY-MM-DD"
}
```

### 2.3 Severity definitions - be strict, do not inflate

| Severity | Means |
|---|---|
| `BLOCKER` | The July run cannot correctly proceed until this is resolved |
| `MONEY` | Could produce a wrong rupee figure, or hide one |
| `CORRECTNESS` | Wrong behaviour with no direct money consequence |
| `CONTROL` | A guard/gate/audit trail is missing or bypassable |
| `HYGIENE` | Quality, clarity, maintainability |
| `INFO` | Established fact worth recording; no defect |

A `REFUTED` record is as valuable as a `CONFIRMED` one - it stops the same
false lead being chased again. **Log every refutation.**

### 2.4 Phase 0 builds the log harness FIRST

Before any auditing, build `scripts/audit_log.py` with two commands:

- `--validate` - reads `FINDINGS.jsonl` and **exits non-zero** if any record
  is missing a required field, has `confidence: REPORTED`, has an empty
  `evidence` or `repro`, or has a `severity`/`verdict` outside the
  vocabulary. This is the forcing function: a finding that does not carry
  its evidence cannot enter the log.
- `--report` - renders the log to a human summary grouped by severity, with
  counts, so the state of the audit is one command away and is never
  re-typed from memory.

Wire `--validate` into `scripts/preship.py` as a new check so the log
cannot rot. **This is the only code this sprint is permitted to write.**

---

## 3. THE AUDIT AREAS

Each area below states: what is being audited, **why it is suspect**, the
specific probes, and what a finding would look like. Work them in order
within a phase. Log a record for each probe - including the clean ones, as
`verdict: REFUTED, severity: INFO`, so coverage is provable.

---

### PHASE A - Does the harness actually catch anything?

Everything else in this audit trusts the gates. Audit them first.

**A1. Prove each gate fails when it should.**
For each of: `ascii`, `syntax`, `freeze`, `behavior`, `audit` -
deliberately introduce a violation in a scratch copy, prove the gate turns
red, restore, prove it turns green again. Paste both states.
*Suspect because:* a gate that cannot fail is decoration. The project's own
session-4 record notes a preship crash once presented as a pass.

**A2. Test-suite honesty.**
Count tests. Find every `skip`, `expectedFailure`, `pass`-only body, test
with no assertion, and test that asserts something trivially true. Report
the ratio of tests that would fail if the code under them were deleted.
*Suspect because:* 1360 green tests is the headline number this project's
confidence rests on, and nobody has audited what they actually assert.

**A3. What the freeze region actually covers.**
Read `scripts/freeze_region.py` REGIONS. Establish the exact line range
frozen in `engine.py`, and enumerate what money-affecting code sits
OUTSIDE it (`rate_resolver.py` is known to be outside). State plainly
whether the freeze protects the money path or a subset of it.

**A4. Migration/schema drift.**
`makemigrations --check --dry-run`. Confirm the tracked migrations fully
describe the models, and that the local DB schema matches them.

---

### PHASE B - The money path (seam (a)) - READ ONLY, NEVER EDIT

**B1. `engine.py` against the blessed record.**
Read the compute region line by line. Reconcile every operation against
the finance sign-off record (`correspondence/BLESS-signoff-ANSWER-LOG.md`,
`BLESS-finance-signoff-package-FILLED.md`,
`2026-08-04-engine-lock-signoffs-RECEIVED.md`). Produce a table: formula
step -> the written decision authorising it -> file:line of each. **Flag
every step with no written authority.**

**B2. `rate_resolver.py` step by step.**
STEPS 0-6 plus the basis gate. For each: what it does, what it holds on,
what happens on a tie, and what happens when an input is absent vs empty vs
unrecognised. Build the full matrix of `ResolveHoldCategory` outcomes and
prove each is reachable (or that it is dead code).

**B3. Rounding and quantisation.**
The rule of record is round-at-END, ROUND_HALF_UP to paise, each stored
figure quantised INDEPENDENTLY. Prove it: take real inputs, compute by hand
to full precision, compare to what the engine stores, field by field.
Include a case with an odd paisa and a case where independent quantisation
of gross/GST/TDS/net makes them NOT sum exactly - and state what the
platform does about it.

**B4. ZERO vs ABSENT - the highest-value item in this phase.**
`models.RateGridCell` documents that an explicit 0 is a real 0.00 payout
while an absent source is "NO CELL AT ALL". Audit that distinction end to
end: the loader (`grid_loader.py`), the stored cells, the resolver, the
engine. Establish:
- What the source books actually contain per cell: a number, a literal 0,
  a dash, a blank, or a letter such as `n`.
- Whether every one of those is mapped to the right internal state.
- **What a resolved rate of 0 does at calculation time.** It is believed to
  produce `status=CALCULATED`, `net_payable=0.00`, empty hold reason - a
  record that looks finished. Confirm or refute by RUNNING it.
- Whether `zero_sweep.py` is a gate or merely a report nobody must open.
*Suspect because:* this is where a silent underpayment lives. 98 of 686
ACTIVE cells are zero; 58 are portability; 40 are not.

**B5. The grid data vs the client's own books.**
Cell-by-cell, for every ACTIVE version, against the md5-pinned source
workbook named in its `source_ref`. Any mismatch is a `MONEY` finding.
Also: confirm the md5s on disk still match what the versions record.

**B6. The SECOND rate chart.**
`client_data/June Master Payout _V2_after red delete.xlsx` contains sheets
`Rate Chart Health` and `Rate Chart SME_LIFE_Travel` - a lookup table the
client's own June payout ran off, which is NOT the Referral Grids book we
loaded. Extract both charts in full. Compare every key against our loaded
grid. **Quantify every disagreement and the rupees behind it.** This is the
artifact that overturned the portability conclusion; assume there is more
in it.

**B7. GST / TDS / config resolution.**
`config_service.py` + `engine.resolve_config`. Effective dating, what
happens when a key is unset, and whether any config read can silently
default rather than refuse. Check the TDS basis snapshot on Partner: is
there any edit route, and can a stale snapshot produce a wrong TDS?

**B8. The 50/50 health renewal hold (`payout_holds.py`).**
Composition rules, the split arithmetic, the consistency belt, and the
LOUD refusals. Establish what happens on a partner with a health renewal
and no health fresh. Note: RELEASE is not built - confirm and record the
consequence.

**B9. Motor basis matrix.**
Deferred by the client, but audit it anyway so the day it lifts is not a
surprise. 77 of 96 real consolidated policies are motor.

---

### PHASE C - Real data integrity

**C1. File -> staged row fidelity.**
Take `client_data/concord testing data june.xlsx` and re-parse it
independently of `ingestion.py`. Compare every field of every row against
what is staged in batch 6. Any divergence is a finding. Confirm the row
count arithmetic (382 data rows + the file's own repeated header block).

**C2. Staged -> Policy consolidation.**
Which rows became policies, which did not, and whether every exclusion is
explained by a rule you can name.

**C3. De-duplication.**
How `dedup_key` is built, what it includes, and construct the cases that
would slip past it (same policy re-issued, sub-paise premium differences,
a repeated data block under a second header). Prove each either caught or
missed. *Suspect because:* a missed duplicate is a double payment.

**C4. Name resolution - both error directions.**
`resolve_partner` / `resolve_insurer` plus alias tables. Audit for FALSE
POSITIVES (a name matched to the WRONG partner - the expensive direction)
as hard as for false negatives. Include the normalisation rules and the
head-token logic in `inhouse_entities.py`.

**C5. Master data vs the client's own sources.**
Partner master (80 rows: 72 real loaded 2026-08-03, 8 synthetic) and
insurer master (10 rows, one synthetic 'Acme Gen') against the client's
Sub-Broker list, the `Partner Data` sheet, and the live partner API notes
in `client_data/`. Establish coverage and every disagreement per field -
especially `partner_type`, `gst_registered`, `tds_basis`, `state_code`.

**C6. Effective dating across the three dated things.**
Grid versions, slab assignments, config rows. Build one timeline. Establish
what is resolvable at each of: a June-dated policy, a July-dated policy,
and a policy dated 2025-11. *Known lead:* 75 of 76 slab assignments are
effective 2026-07-01 and no grid version of any status is effective before
2026-07-01 - so both are barriers for pre-July policies. Verify
independently and quantify.

**C7. Storage precision.**
`IngestionRow.net_premium` is declared 2dp but the DB is believed to hold
sub-paise values on some rows. Confirm, count them, and establish whether
any downstream sum is affected.

---

### PHASE D - Outputs and client-facing artifacts

**D1. Everything that leaves the building, cross-footed.**
For each of: the unresolved-name workbook, the six BRD reports, the Master
Payout export, the Partner MIS, the payout advice, the zero-payout sweep -
generate it and check that **every total ties**, that no internal token
appears, and that every figure can be traced to a source row.
*Suspect because:* the unresolved-name workbook shipped a 312-vs-277
cross-foot break that nobody caught until an adversarial pass.

**D2. The two outbound documents on REAL data.**
Neither the payout advice nor the partner MIS has ever been produced from
real figures (`Document.objects.count()` is believed to be 0). Establish
what they would contain today - especially the place-of-supply block for
the six real partners with no GSTIN and no state code, and the GST split.
Do this WITHOUT generating anything that could be sent.

**D3. Document config.**
`HOME_STATE_CODE`, `HSN_SAC_CODE`, `PAYMENT_TERMS` - what is set locally,
what is set hosted, and what each document prints when unset.

---

### PHASE E - Controls, guards, audit trail

**E1. The silent-failure sweep.** *(highest value in this phase)*
Enumerate EVERY point where a missing, ambiguous or unrecognised input
could produce a NUMBER instead of a HOLD. Walk `engine.py`,
`rate_resolver.py`, `payout_holds.py`, `invoices.py`, `recon.py`,
`ingestion.py`. For each, state what it does and prove it by running it.
The project's core rule is NO SILENT WRONG PAYOUT; this establishes whether
that rule is enforced or merely stated.

**E2. Audit-log coverage.**
Every money-affecting or state-changing action: is it logged, with
before/after, actor, and reason where required? Find actions that are not.
Confirm append-only enforcement actually holds (try to update a row).

**E3. RBAC and the permissions matrix.**
Every `*_ROLES` gate. Confirm the derived matrix in `users.py` calls the
real gates rather than redeclaring them, and that server-side enforcement
exists for every UI affordance. Try each write endpoint unauthenticated and
as a VIEWER; confirm nothing is written.

**E4. The approvals chain.**
State machine, the same-actor guard, send-back, and the money-override EDIT
path (reason mandatory). Establish whether documents can be generated with
zero recorded signatures, and whether that is intended.

**E5. Calc-run clobber guards.**
`calc_runs.py` claims 8 guards protecting approved/rejected/batched/
reconciled records, re-checked under a row lock. Prove each is load-bearing
by neutering it in a scratch copy and showing a test fails.

---

### PHASE F - Environment, deployment, and the local/hosted split

**F1. Local vs hosted divergence.** *(this phase's reason to exist)*
The July run is planned on hosted Postgres; every number in this project's
ledger was derived from local SQLite. Establish, field by field, what
differs: partners, insurers, grid versions, slab assignments, config rows,
ingestion batches, users. **Batch 6 is believed to be a DIFFERENT file on
hosted than locally** - confirm. Until this is done, no readiness number
means anything.
*Method note:* read-only queries over `DATABASE_URL` per the runbook; unset
it immediately after. Ask Tanish before connecting.

**F2. Hosted DB durability.**
Free Postgres expiry date, whether the paid upgrade was applied, whether a
restorable backup exists. `scripts/db_backup.py` claims to prove a dump
restores - run it and confirm the claim.

**F3. Secrets and credential hygiene.**
Scan the repo and its history for credentials. The ledger records a
credential file once found inside the working tree and dashboard
credentials sent by screenshot. Confirm the current state; confirm
`.gitignore` covers every real-data path; confirm no real partner data is
tracked.

**F4. The boot path.**
Confirm the hosted start command cannot seed or reset real accounts, and
that `seed_dev_data` refuses a DB carrying real-data markers.

---

### PHASE G - The claims record *(the trust-rebuilding phase)*

**G1. Audit the ledger's own numbers.**
Take the last 10 `docs/WORKLOG.md` session entries. Extract EVERY
load-bearing numeric or factual claim into the log as
`claim_under_test`, then verify or refute each first-hand. Expect a
meaningful refutation rate; that is the point.

**G2. Audit the correspondence record.**
For every claim of the form "the client said X": open the source file,
quote it verbatim with a line number, and confirm the interpretation
recorded matches the words. Flag every place an interpretation was recorded
as if it were the client's own statement.

**G3. The open-questions register.**
Build one table of every question ever put to the client: date asked,
where, answered or not, verbatim answer, and what it unblocks. This does
not exist today and its absence is why questions get re-asked and settled
answers get re-litigated.

**G4. What has actually been sent.**
Every `-SENT` file, every `-RECEIVED` file, and what is only a DRAFT.
Establish the true state of the outbound record.

---

### PHASE H - Readiness, stated honestly

**H1. The production-path dry run.**
Run the real book end to end as production would - `run_calc_cycle`
DRY-RUN, no `as_of` forcing, no fixtures. Report exactly how many policies
price, how many hold, and the reason distribution. **Whatever the number
is, that is the number.** If it is 0, log 0.

**H2. The honest coverage table.**
By product line: rows in the book, rows consolidated, rows that price, and
rupees. Plus what each remaining blocker would unlock if resolved.

**H3. The critical path to a payout file.**
Every step from file arrival to a signed payout advice, with owner, and -
for each - whether it has EVER been executed on real data. Cite the audit
evidence for each "never".

---

## 4. THE SECOND PASS (mandatory before the log is final)

When all phases are logged, run one adversarial pass whose only job is to
**refute the findings log itself**. For every `CONFIRMED` finding, an
independent check tries to knock it down; for every `REFUTED` one, an
independent check tries to resurrect it. Append the verdicts as superseding
records.

A finding that has not survived this pass is not final.

---

## 5. WHAT THIS SPRINT MUST NOT DO

- **No fixes.** Not even one-line obvious ones. Fixing while auditing
  destroys the baseline and hides how bad things were.
- **No database writes.** No migrations, no data loads, no alias additions,
  no slab backdating.
- **No sends.** Nothing to the client, in any channel.
- **No engine edits.** The frozen region stays frozen.
- **No scope creep into the July run.** If a phase surfaces something
  urgent, log it as `BLOCKER` and tell Tanish - do not act on it.
- **No new numbers in chat that are not in the log.** If it is worth saying,
  it is worth logging with its evidence.

The only permitted code is `scripts/audit_log.py` (phase 0) and its preship
wiring.

---

## 6. PER-PHASE WRAP (every session, no exceptions)

```
[ ] Every probe logged - including the clean ones
[ ] scripts/audit_log.py --validate exits 0
[ ] scripts/audit_log.py --report pasted into the session summary
[ ] No confidence:REPORTED records remain
[ ] Every money finding has a second_derivation by a different route
[ ] Every finding has a working repro line - spot-check three by running them
[ ] python scripts/preship.py (full) exit 0 - paste the summary
[ ] WORKLOG session entry appended, naming the phase and the counts
[ ] No seam touched; nothing written; nothing sent
[ ] Commit through the pre-commit hook (never --no-verify)
```

---

## 7. SUGGESTED ORDER AND SIZE

| Phase | Why here | Rough size |
|---|---|---|
| 0 | Nothing can be trusted until the log can reject a bad finding | short |
| A | Everything downstream trusts the gates | 1 session |
| G | Cheapest, and it calibrates how much of the record is wrong | 1-2 sessions |
| B | The money. The largest and most important phase | 2-3 sessions |
| C | Real data, feeds B's conclusions | 1-2 sessions |
| E | Controls - what stops a wrong number escaping | 1-2 sessions |
| F | Without it, no local number describes the real run | 1 session |
| D | Outputs - partly depends on B/C | 1 session |
| H | Only meaningful once A-F are known | 1 session |
| Second pass | Mandatory | 1 session |

Running G early is deliberate: it is the cheapest way to find out how much
of what has been reported is actually true, and it will sharpen every
phase after it.

---

## 8. THE ONE-LINE STANDARD

> **If you cannot paste the command and its output, you do not know it.**

Everything in this sprint reduces to that.
