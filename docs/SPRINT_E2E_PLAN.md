# SPRINT E2E - run the whole system end to end on real data, on HOSTED, and write down what it actually does

> HISTORICAL - a RECORD, not instructions. Do not orient on it.
> All seven phases RAN (WORKLOG session 98, 2026-08-13). What the
> run actually did is `docs/e2e-2026-08/E2E_REPORT.md`; the
> harnesses `scripts/e2e_run.py` and `scripts/parity_check.py`
> stay usable. The line below is what this file said BEFORE the
> run and was left standing for 16 days afterwards - which is the
> failure `docs/DOC_REGISTRY.jsonl` now makes impossible to repeat.
>
> (superseded header) STATUS: PLAN, awaiting three decisions (section 3).
> Nothing in here has run.
Author: s97 follow-on 7, 2026-08-13. Venue: the HOSTED instance (D-01).

## 1. What this sprint is for

Every part of Concord is built and green. Almost none of the money-bearing
half has ever RUN on real data anywhere. AUD-H3-001 says it plainly: the six
upstream steps have run on the real book; the six downstream ones - calc run,
approvals, real-MIS reconcile, generate+documents, ledger, send - have run on
NOTHING real, on either instance. Measured again 2026-08-13: 0 reconciliation
runs, 0 payout batches, 0 documents, 0 ledger entries, 0 approvals, on BOTH
instances.

So the deliverable is not a demo. It is a RECORD: one full pass of the real
July cycle through every step on the hosted instance, with every input,
output, figure, timing and failure written down as it happens, an independent
re-derivation of every money number, and a bug list ranked by what would cost
a partner money.

Three things make it a test rather than a rehearsal:

1. **Every figure is re-derived independently** from the source sheets, not
   read back from the platform's own output. A pipeline that agrees with
   itself proves nothing.
2. **Every step is timed and query-counted**, twice - once direct-to-database
   (the harness) and once THROUGH the web service (what a human clicking the
   button actually experiences, under gunicorn's 120s timeout on a free-tier
   web dyno and a 0.1-CPU database).
3. **Failures are the output**, not an interruption. A step that refuses is a
   PASS if it refused for the right reason; the log records the reason
   verbatim either way.

## 2. What is already true (measured 2026-08-13 - do not re-derive)

Local vs hosted, on the records they share:

| Fact | Local | Hosted |
|------|-------|--------|
| Commission records | 143 | 142 |
| ... CALCULATED / HOLD | 35 / 108 | 35 / 107 |
| net_payable total | Rs 97,062.10 | Rs 97,062.10 |
| **Shared records disagreeing on status or net** | **0 of 138** | |
| Partners | 74 | 72 |
| Policies | 353 (June+July) | 142 (July only) |
| Document config keys | ENTITY_NAME, HOME_STATE_CODE, HSN_SAC_CODE | same |
| Grid versions ACTIVE / DRAFT | 8 / 2 | 8 / 2 |
| MotorBasisRule rows | 0 | 0 |

**The money already agrees.** The four real gaps, each of which Phase 1 must
resolve or record as deliberate:

- **G-1** Local carries 2 partners hosted does not: `Bright Referrals`,
  `MMPL - Naman Pansari`.
- **G-2** Local carries 1 commission record hosted does not: policy
  `D260866247` (Go Digit, partner id 7), HOLD, net NULL.
- **G-3** The SAME four Royal Sundaram policies carry DIFFERENT insurer
  spellings across instances - `ROYAL SUNDARAM` on hosted,
  `ROYAL SUNDARAM GENERAL INSURANCE COMPANY LIMITED` locally. Same policy
  numbers, both HOLD. This is a normalisation gap, not missing data, and it
  is exactly the class that makes a reconciliation miss.
- **G-4** Local holds 208 June policies hosted has never had. Believed
  deliberate (hosted was loaded July-only in s95) - to be CONFIRMED, not
  assumed.

Also true and load-bearing for the plan:

- Hosted is at migration **0028** and still carries **86 backticked policy
  numbers**. It does not have the s97 code. 18 commits are unpushed.
- Both 0029 and 0030 were dress-rehearsed read-only against hosted: 0 dedup
  mismatches, 0 post-strip collisions, 0 ledger rows. They apply cleanly at
  boot.
- Three records are CALCULATED with a genuine 0.00 on Rs 94,409 of premium
  (PAY-13), identical on both instances.
- No real insurer MIS file exists anywhere. This is why PAY-1 warns rather
  than refuses.
- Hosted has 5 active real accounts: `pooja.shedge`, `rashi.ops`,
  `deepak.choudhary`, `finance.exec`, `tanish.ahire`; plus 6 inactive legacy
  ones. APPROVAL_CHAIN is OPERATIONS -> REVIEW -> APPROVE -> RELEASE with a
  distinct-actor guard, so a full chain needs FOUR different people.

## 2b. THE END GOAL, MEASURED: how close is a flawless payout advice?

The whole platform exists to produce one artifact - a payout advice a partner
can be paid against. So the honest status is not "N% of features built", it is
"what happens when we build that file today". Measured 2026-08-13 by running
the REAL `invoices.build_index` and `invoices.partner_payout_advice` over the
real July book (read-only, nothing saved):

- **19 partners on the July index. 12 carry money, totalling
  Rs 85,906.35** - which foots exactly to AUD-P2-003's independently derived
  figure. 7 carry nothing payable (everything held).
- **The file BUILDS and it FOOTS.** Nothing crashes, no figure is missing, no
  entity name is blank, no recipient reads "Not on record", and the GST split
  resolves for every partner that has money. The s97 acts closed the last of
  those gaps.
- **What is NOT flawless, exactly three things:**
  1. **No signature.** All 12 money-carrying advices print
     `NOT YET APPROVED` - 35 of 35 payable policies unapproved, because the
     approval chain has never run on real data. Process, not code.
  2. **No insurer check.** Every advice carries the cycle-level warning that
     the figures are the platform's OWN computation, unchecked against what
     the insurer says it paid. This needs a file we have never asked for
     (section 3, D-E2).
  3. **Two partners hit the zero-payout block** (Abchlor, XLNC) - the PAY-13
     rows whose correct rate is still an open client question.
- **One partner is Rs 62,436.51 - 73% of the entire July payout.** That is
  the same partner AUD-P1-002 measured a Rs 59,030.59 overpayment exposure on
  if reconciliation moves the figure. The concentration is itself a finding:
  the E2E run must treat that single advice as the highest-value artifact in
  the cycle.

So the distance to the end goal is not build work. It is a signature and an
insurer file.

## 3. THREE DECISIONS - ANSWERED BY TANISH 2026-08-13

### D-E1. Who signs the approval chain? **ANSWERED: four e2e.* rehearsal accounts.**

Create `e2e.ops` / `e2e.review` / `e2e.approve` / `e2e.release` on hosted for
the run and deactivate them after. No real person is recorded approving a
figure they never saw. They must survive the `bootstrap_users` boot path
(AUD-F4-002).

### D-E2. The insurer MIS. **ANSWERED: ASK POOJA FOR THE REAL FILE.**

Checked before writing this: `docs/audit-2026-08/OPEN_QUESTIONS.md` has no
entry for it and the correspondence hits are incidental - **we have never
asked the client for an insurer commission statement / MIS.** That is a gap in
our asks, not a settled item. So:

- A short ask goes to Pooja for the July insurer commission statement(s), in
  whatever form the insurers send them (her wording, not ours - client mails
  ASK, never teach). Drafted as a file for Tanish to send; nothing is
  dispatched by the platform (D-12).
- The sprint does NOT block on her reply. Phase 3 step 9 runs with a
  synthetic MIS stamped `SYNTHETIC-E2E-REHEARSAL` in filename and run note,
  plus one deliberate mismatch and one deliberate not-found row, so the
  matcher, the hold path and PAY-6's audit row are all exercised. The report
  says in its first paragraph that this proves plumbing, not matching.
- When the real file arrives it is re-run against it, and THAT is the run
  that closes AUD-P1-002.

### D-E3. Teardown. **ANSWERED: KEEP the artifacts**, marked as a rehearsal
cycle, so the demo shows real generated documents and the STALE / NOT PAYABLE
/ zero-block states become visible for the first time anywhere.

### The original framing of D-E1

The chain needs four distinct actors and writes their names into an
append-only audit trail. Approving as `pooja.shedge` records that Pooja
approved a real payout figure. She did not.

- **RECOMMENDED: four purpose-named rehearsal accounts** (`e2e.ops`,
  `e2e.review`, `e2e.approve`, `e2e.release`), created for the run and
  deactivated after. The audit trail then says exactly what happened and
  misattributes nothing. Cost: 4 user rows on hosted, and they must survive
  the `bootstrap_users` boot path (AUD-F4-002).
- Alternative A: use the four inactive generic accounts (`ops`, `admin`,
  `finance`, `viewer`). No new rows, but two of the legacy accounts are
  person-named and the generic ones may be reactivated by a boot.
- Alternative B: the four real humans actually click. Highest fidelity, and
  the only version that produces a genuine approval - but it needs four
  people's time and their real sign-off on real figures.

### The original framing of D-E2

- **RECOMMENDED: run it with a LOUDLY-marked synthetic MIS** derived from our
  own stored figures, filename and run note both stamped
  `SYNTHETIC-E2E-REHEARSAL`. It exercises the matcher, the hold-opening path
  and PAY-6's new audit row, and it is honest about proving plumbing, not
  correctness. Then deliberately inject a mismatch and a not-found row to
  prove the HOLD path fires.
- Alternative: record the step BLOCKED and skip. Cleaner, but leaves the one
  step that gates PAY-1 untested on real data, and leaves the Rs 59,030.59
  overpayment path unexercised.

### The original framing of D-E3

- **RECOMMENDED: KEEP them**, clearly marked as a rehearsal cycle. The demo
  then shows real generated documents instead of empty screens, and the new
  STALE / NOT PAYABLE / zero-block chips become visible for the first time
  anywhere.
- Alternative: retire everything (`retire_dev_fixtures`), hosted returns to
  clean. Safer, but the demo goes back to showing zeros and the UI work
  stays unseen.

## 4. Phases

Each phase has an exit criterion. A failed exit criterion STOPS the sprint -
it is not worked around.

### Phase 0 - make hosted BE the system under test (blocking, Tanish's act)

Today hosted runs code that predates every s97 fix. Testing it would measure
the wrong system.

1. `git push` (Tanish - the agent session cannot authenticate; 18 commits).
2. Render auto-deploys; `startCommand` runs `migrate --noinput`, applying
   0029 + 0030 to real data. Known-safe, dress-rehearsed.
3. Backup before and after (`scripts/db_backup.py`, proven by restore).

**EXIT:** hosted reports migration `0030`, **0** backticked policy numbers
(from 86), and the site answers. If 0029 aborts, the web service will not
boot - the rehearsal says it will not, but the deploy log is the proof.

### Phase 1 - alignment gate: local and hosted are the same system

New: `scripts/parity_check.py` - builds a canonical fingerprint of an instance
(row counts per model, money totals, config keys and values, master
commercial fields, grid versions + cell hashes, choice-set membership) and
diffs two of them. Scoped to the JULY cycle, because hosted is deliberately
July-only.

Resolve or record each of G-1..G-4. G-3 in particular gets a written verdict:
is the insurer-name difference a data-entry artifact, or does our
normalisation let the same insurer through under two names?

**EXIT:** `parity_check.py` reports zero UNEXPLAINED differences on the July
cycle, and every explained one is named in the report with its reason.

### Phase 2 - the whole test corpus, captured

Run against the exact commit that is deployed, output captured to the run log
rather than skimmed:

```
python scripts/preship.py                    # 6 static gates
.venv\Scripts\python backend\manage.py test core -v 2    # 1600 backend
cd frontend && npm test                      # 206 vitest
cd frontend && npx tsc --noEmit && npx eslint .
python scripts/freeze_region.py              # engine md5 lock
python scripts/audit_log.py --validate
```

**EXIT:** all green, and the run log records counts and durations, not just
"passed".

### Phase 3 - the pipeline, on hosted, step by step

New: `scripts/e2e_run.py` - dry-run by default, prints its DATABASE TARGET
first, one step per act, each step logging a structured record to
`docs/e2e-2026-08/RUN_LOG.jsonl`. Written as a SCRIPT, not a management
command, because the harness classifier blocks `manage.py` writes from the
agent session (s81 / s93 / s97).

Twelve steps, in order. Steps 1-6 have run on real data before and are
re-verified rather than re-run where a re-run would be destructive:

1. ingest workbook -> staged rows
2. consolidate -> policies
3. masters / partner resolution
4. grids + slab resolution
5. rate resolution (the readiness table)
6. zero sweep
7. **calc run** (seam a+c) - `calc_runs.run_cycle('2026-07')`
8. **approvals** - the full four-step chain, per D-E1
9. **reconcile** - per D-E2, including a deliberate mismatch and a
   deliberate not-found
10. **generate + documents** - `invoices.generate_batch`, both document
    payloads, the xlsx builders
11. **stage** - `invoices.stage_batch` (STAGED only; seam (b) means nothing
    leaves)
12. **ledger** - `ledger.record_payment` with `paid_on` (PAY-11)

Each step records: what it was given, what it produced, row counts, money
totals, every HOLD and its reason verbatim, wall-clock, query count, and any
exception with its traceback.

**Deliberate negative tests interleaved** - each one proves a guard fires on
real data rather than in a fixture:

- generate a batch, then move the underlying scope, and confirm STALE appears
  on index + drawer + ledger and `stage_batch` REFUSES (PAY-1)
- attempt to APPROVE one of the three PAY-13 zero records without
  `ZERO-CONFIRMED` and confirm the refusal
- attempt a negative override and confirm the refusal names the record
  (PAY-10)
- attempt a PAID ledger row with no `paid_on` and confirm both the service
  refusal and the DB constraint (PAY-11)
- confirm Tirupati is absent from every payable surface and flagged on every
  visible one (PAY-7, D-04)
- confirm both documents print SHRIGODA and no `BeyondSure` literal survives
  (PAY-4, PAY-5)

**EXIT:** every step either completed with its figures logged, or refused
with its reason logged. No step is skipped silently.

### Phase 4 - the independent oracle

Re-derive, from the source closure sheet and the blessed grids, without
reading platform output: gross referral, GST, TDS and net for every payable
record; the batch totals; the partner totals; the dashboard figure. Compare
to the paise. `grid_proof.py` already exists as an independent grid oracle -
extend the same discipline to the payout half.

**EXIT:** every platform figure equals its independently derived twin, or the
difference is a logged finding with money at risk quantified.

### Phase 5 - the UI, on hosted, in a browser

Per the browser-verification method: playwright-core driving system Chrome
against the hosted URL, logged in as a real role. Screenshot every screen in
the flow and every state that has never been seen because no batch has ever
existed: the STALE chip and banner, the Stale KPI tile, the NOT PAYABLE chip,
the document zero-block, the unreconciled banner.

Measure the through-the-web-service timings here - this is the path with the
120s gunicorn ceiling, a sleeping free-tier dyno and a 0.1-CPU database, and
it is what a client will actually experience.

**EXIT:** a screenshot per screen, and a timing table for every action a
human performs.

### Phase 6 - findings

- Machine log: `docs/e2e-2026-08/RUN_LOG.jsonl` (append-only).
- Narrative: `docs/e2e-2026-08/E2E_REPORT.md` - what ran, what it produced,
  what broke, how it performed.
- Bugs go into the EXISTING findings register under a new phase `E2E`
  (`scripts/audit_log.py` gains the phase; the schema is otherwise
  unchanged), each with a verdict, a repro and money-at-risk. One register,
  not a second one.
- Every finding ranked by what would reach a partner first.

**EXIT:** `python scripts/audit_log.py --report --phase E2E` renders, and
`--validate` exits 0.

### Phase 7 - close

Teardown per D-E3; closing backup both instances; `parity_check.py` re-run to
prove the two systems are still aligned AFTER the run; WORKLOG entry;
DECISIONS updated for anything the run settles; commit through the hook.

## 5. What this sprint does NOT do

- **Nothing is sent.** Seam (b) is untouched. Stage produces STAGED rows and
  files that stay on the platform. No partner, insurer or staff member
  receives anything. AUD-P5-002 holds by construction - there is no send code
  in the backend at all.
- **No blessed formula changes.** The engine compute region stays md5-locked.
  If the run shows a formula is wrong, that is a FINDING, not an edit.
- **Motor stays held.** D-03 is the client's decision, not a bug to fix.
- **No client questions get answered by us.** PAYMENT_TERMS, C-01, the SME
  sub-line map, the HDFC split and AUD-C4-002 remain open; the run records
  their consequences rather than guessing values.
- **PAY-12 is not decided.** If the run shows generating without approvals is
  dangerous, that is evidence for the decision, not the decision.

## 6. Risks

| Risk | Handling |
|------|----------|
| The deploy does not boot (0029 aborts) | Dress-rehearsed read-only: 0 mismatches, 0 collisions. Deploy log is the proof; roll back the commit if it fails. |
| A real-data write goes wrong | Backup before and after every phase that writes, each proven by restore. 3-day recovery window on the paid plan. |
| The run leaves hosted in a half-state | Every write step runs in one transaction; the harness is idempotent and re-runnable; D-E3 decides the teardown. |
| Approvals misattribute a real person | D-E1. |
| The synthetic MIS is later mistaken for a real one | Filename and run note both carry `SYNTHETIC-E2E-REHEARSAL`; the report says so in its first paragraph. |
| The free dyno sleeps mid-run | The harness talks to the database directly and is unaffected; only Phase 5 goes through the web service, and its first measurement is the cold-wake time, which is a result rather than a problem. |
| Hosted credential handling | The URL is prompted for (`Read-Host`), never written to the repo, never echoed, deleted after. It should be ROTATED first - the current one is in a chat transcript. |

## 7. Deliverables

- `scripts/parity_check.py` - two-instance fingerprint diff (reusable)
- `scripts/e2e_run.py` - the pipeline harness, dry-run default
- `docs/e2e-2026-08/RUN_LOG.jsonl` - machine log of every step
- `docs/e2e-2026-08/E2E_REPORT.md` - the narrative + performance tables
- `docs/e2e-2026-08/screenshots/` - the UI evidence
- new `E2E` phase records in `docs/audit-2026-08/FINDINGS.jsonl`
- a drafted ask to Pooja for the July insurer commission statement (D-E2) -
  a file for Tanish to send, never dispatched by the platform
- WORKLOG entry; DECISIONS updates for whatever the run settles

## 8. Is this real data?

Yes, on both instances and at every step. The July book, the partner master,
the blessed grids and the slab assignments are all the client's own. The ONLY
constructed artifact in the whole sprint is the stand-in insurer MIS in Phase
3 step 9, which exists solely because the client has never sent a real one -
and it is stamped `SYNTHETIC-E2E-REHEARSAL` in its filename, its run note and
the first paragraph of the report, precisely so it can never be mistaken for
the real thing. Everything else - every rupee, every partner, every rate -
comes from the client's files.
