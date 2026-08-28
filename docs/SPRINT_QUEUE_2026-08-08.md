# THE SPRINT QUEUE - planned 2026-08-08, for the July run

> HISTORICAL - a RECORD, not instructions. Do not orient on it.
> Filed 2026-08-29. The 2026-08-13 deadline this sequenced has
> passed and the cycle ran; S1 was superseded the same evening by
> `docs/SPRINT_LAUNCH_BLOCKERS_PLAN.md`. Section 3's deferred
> pile was swept before filing - every item is built, moot, or in
> the WORKLOG backlog, EXCEPT the Life PPT 1-4 widen, which was
> lifted out first and is now backlog item LIFE-PPT-1.
> This file used to open "STATUS: LIVE" while its own section 1
> said it was superseded. That contradiction, inside one file, is
> what `docs/DOC_REGISTRY.jsonl` exists to stop.
>
> (superseded header) This is the sequencing document for the next nine sprints.
> Each numbered sprint is ONE CHAT. `docs/SPRINT_JULY_CYCLE_PLAN.md` remains
> the authoritative procedure for the run itself (S5/S7/S8 execute it); this
> file decides WHAT RUNS WHEN and WHAT WE DELIBERATELY DO NOT DO.
>
> Planned by a design workflow (3 independent plans, adversarially judged,
> synthesized). One proposer (the risk lens) died mid-stream on an API
> error - the risk angle is therefore carried by the judges rather than by
> its own plan. Every load-bearing claim below was RE-VERIFIED first-hand
> after the workflow returned; the four corrections that verification forced
> are recorded in section 0 rather than quietly folded in.

## 0. Four corrections to what we believed on 2026-08-07

These were stated wrongly earlier in s69 and are corrected here so no
sprint is planned on them.

1. **THE 15TH IS A SATURDAY - AND INDEPENDENCE DAY.** `2026-08-15` is a
   Saturday and a national holiday; banks are shut. The payout package must
   be with finance by **Thursday 2026-08-13**, not Friday the 14th. The
   whole queue is pulled forward two days by this one fact. CONFIRM the
   reading with the client - do not assume it.
2. **THE GRID ARCHIVE SERVICE EXISTS.** `grid_loader.activate_version`
   (line ~916) already archives the superseded ACTIVE version inside the
   same transaction. The earlier "no archive service exists" was WRONG. The
   thing genuinely missing is a **BandScheme supersede** path
   (`persist_draft` LOUD-refuses a differing scheme on the same
   product/dimension/month key; `BandScheme.is_archived` has no writer).
   Consequence: the Life PPT fix is NOT a grid re-load - `_derive_band`
   selects the scheme independently of the grid version, so the change is
   one number (PPT_5 lower bound 5 -> 1) and the rate cells come back
   byte-identical.
3. **THE DATE WALL IS A TAIL, NOT A WALL.** Measured on the real June batch
   (383 rows): 344 in the cycle month, 25 earlier, 6 later, 8 blank. So
   roughly 6-7% of a closure book sits before its cycle month. Earlier
   wording implied July would broadly fail to price; it will not. June
   failed because it is June data against a July-effective grid - a
   different thing entirely.
4. **LIFE EXPOSURE IS 2 ROWS**, and **SME PAIRS BUY NOTHING**.
   Product split of the real batch: MOTOR 151, HEALTH 145, SME 54,
   TRAVEL 30, **LIFE 2**. And `sme_insurer_category` is ALREADY fully
   loaded (16 entries) - the SME blocker is the sub-line map, which needs
   finance. Only `travel_insurer_allowlist` (8 tokens) is ours to close.

## 1. The sequence

> SUPERSEDED IN PART, same evening: a deep launch-readiness audit (session
> 70, 16 agents over 8 dimensions, adversarially verified then re-verified
> first-hand) found FOUR run-stopping items this queue did not know about -
> the missing submit-for-approval surface, generate-without-approval, no
> error logging anywhere, and an ungated insurer-MIS upload; plus gunicorn
> running on its 30-second default timeout. **S1 below is SUPERSEDED by
> `docs/SPRINT_LAUNCH_BLOCKERS_PLAN.md`**, which absorbs S1's template and
> build-marker work and adds those five. S2..S9 are unchanged and still
> govern.

| # | Sprint | Trigger | Side of the 13th |
|---|--------|---------|------------------|
| S1 | SUPERSEDED -> `SPRINT_LAUNCH_BLOCKERS_PLAN.md` (absorbs S1 + 5 more) | now / Sun 09 | BEFORE |
| S2 | DURABILITY, PROVEN NOT ASSUMED | Sun 09, after S1 | BEFORE |
| S3 | THE FOUR SIGNERS + three cheap asks | Sun 09, parallel | BEFORE |
| S4 | TRAVEL ALLOWLIST PAIRS | Sun/Mon, any gap | BEFORE |
| S5 | JULY INTAKE | the hour the file lands | BEFORE |
| S6 | MISSING PARTNERS + the TDS answer | on her sheet / Q1 | BEFORE |
| S7 | CALCULATE, SWEEP, TRIAGE | Tue 11 / Wed 12 | BEFORE |
| S8 | APPROVE, GENERATE, PACKAGE, BACK UP | Wed 12 / Thu 13 | BEFORE |
| S9 | THE DEFERRED PILE | from Mon 17 | AFTER |

## 2. The sprints

### S1 - HOSTED INTAKE PARITY + A VERIFIABLE BUILD
> SUPERSEDED by `docs/SPRINT_LAUNCH_BLOCKERS_PLAN.md`, which absorbed this
> sprint and added four run-stoppers this queue did not know about. EXECUTED
> session 71 (2026-08-09): the CODE half is DONE and committed -
> `ensure_source_template` exists (dry-run default, additive merge, a changed
> key refuses without `--update-map`), the column map is TRACKED DATA in
> `backend/core/source_templates.py` with its provenance re-verified
> first-hand against the real June workbook, and `/api/health/` reports a
> build marker.
>
> **S1 IS NOW CLOSED (2026-08-09, s71 top-up 3).** The hosted half was
> executed against the real Render Postgres once Tanish supplied the external
> connection string: the template applied and audited (23 columns), the
> hosted-vs-local map diff proven IDENTICAL by fingerprint - and both sides
> matching the tracked literal - and the ten June aliases applied in one
> transaction through the audited services. Verified by pushing all 27
> spellings in the June file through the REAL ingestion resolver: 22 resolve,
> 0 wrong, 5 correctly held. Two findings the sprint did not expect: the June
> alias file is labelled "ten" but lists 27 pairs (12 already seeded, 5
> pointing at `seed_dev_data` DEMO partners the retire act had deleted - a
> naive re-apply would have recreated fixture data on the real instance), and
> hosted already carries a 384-row July TEST batch whose hold reasons are the
> best available preview of Monday (see the WORKLOG entry: ~25 insurer and
> ~17 partner spellings still unmapped, so the June sheet is NOT sufficient).
> S3..S9 are unchanged.

**Goal:** hosted can parse the client's real export shape, knows the ten
June names, and reports which build is serving.

- Author `ensure_source_template` (a management command, DRY-RUN default,
  create-by-name, additive key merge; a CHANGED existing key requires an
  explicit flag and prints before->after - never a silent repoint). The
  column_map is recorded in `docs/JUNE_TEST_PASS_2026-08-07.md` and lives
  as row 6 of the local sqlite. Carry the comment that **column B's header
  says `insurer` but holds CUSTOMER names; column AA is the insurer**, and
  that `customer_name` is unmapped on purpose (PII, OQ-9).
- Rider: stamp `/api/health` with a build marker. Every hosted act this
  week depends on knowing which build is live; today a 200 proves nothing.
- Then the hosted acts: run the command over the external DATABASE_URL
  (Tanish-pasted block), verify by diffing hosted vs local column_map, and
  re-apply the ten aliases from
  `client_data/june-aliases-applied-2026-08-07.txt` over the existing HTTP
  routes - re-deriving each target ON HOSTED, printing the pair table for
  Tanish's go, and SKIPPING any name with zero or >1 candidates.
- **Out of scope:** uploading any workbook to hosted; creating partners.
- **Seams:** (c) - live master writes. **Risk:** a template whose map is
  subtly wrong parses Monday's file into wrong columns; the hosted-vs-local
  diff is the belt against it.

### S2 - DURABILITY, PROVEN NOT ASSUMED
**Goal:** a restorable copy of the hosted DB exists BEFORE any real figure
is written.

> GOAL MET FOR THE FIRST TIME 2026-08-09 (s71 top-up 3): two proven hosted
> backups exist in `C:\Users\tanix\concord-backups\` - one taken BEFORE the
> S1 hosted writes (44 models, 2925 rows) and one after (2947 rows), each
> dumped, RESTORED into a throwaway sqlite and compared model-by-model
> ("Backup is PROVEN"). The +22 delta reconciles exactly to 1 template + 10
> aliases + 11 audit rows. What REMAINS in this sprint: the paid-DB upgrade
> (the free instance still self-deletes ~19 Aug and holds the only copy of
> the document blobs), moving a copy off this laptop, and re-running the
> script as a step inside S5, S7 and S8 rather than once.

- `pg_dump` is NOT installed on this machine (verified). `psycopg[binary]`
  and `dj-database-url` ARE pinned, so `manage.py dumpdata` over the
  external DATABASE_URL is the path that actually works today - and it must
  be **restored once into a scratch local DB** to count as proven. A dump
  nobody has restored is not a backup.
- Re-run as a step inside S5, S7 and S8, not just once.
- **Seams:** (c) read-only. **Risk:** treating an untested dump as safety.

### S3 - THE FOUR SIGNERS + THREE CHEAP ASKS
**Goal:** the chain can actually sign on the 12th-13th; the highest-value
questions are in flight early.

- UPDATE 2026-08-08 (s70): Tanish has TESTED all four credentials against
  the live instance and they authenticate. That closes the stale-password
  risk, NOT this item: what remains is each named human getting in from
  their OWN device, and the fourth (finance executor) account still has no
  named human against it.
- AND A CONSEQUENCE NOW WRITTEN DOWN: hosted holds NO commission records
  (act 3 retired the demo scenario; no real book is ingested yet), so
  there is nothing to practise an approval on. The FIRST Approve any of
  the four ever clicks will be on real July money, and the DR-5 same-actor
  guard will refuse a second consecutive signature from the same person -
  in front of them, for the first time. So the rehearsal moves INSIDE the
  run: after S7's calculation, walk all four through the chain on ONE OR
  TWO records together, watch the guard behave, THEN bulk-approve the
  rest. Budget 15 minutes for it; it is not optional.
- THE FOURTH SIGNER - CLOSED 2026-08-08 (Tanish: "ignore that.. not that
  imp.. respective person can login accordingly"), with the mechanical
  consequence recorded so it is not discovered at 6pm on the 13th. Verified
  first-hand: `APPROVAL_CHAIN` is OPERATIONS, REVIEW, APPROVE, RELEASE and
  `STEP_ROLE_POLICY` maps them to OPERATIONS, OPERATIONS, FINANCE, FINANCE
  (approvals.py:67-72), while `can_act` makes ADMIN universal
  (approvals.py:116-121) and the same-actor guard blocks the SAME PERSON on
  two consecutive steps. So: steps 1-2 need two distinct Operations humans
  (Pooja + Rashi - fine), and steps 3-4 need two distinct people with
  Finance-or-Admin rights. If the finance-executor account is not a
  separate human, DEEPAK SIGNS STEP 3 AND TANISH (Admin) SIGNS STEP 4 -
  that passes the guard because they are different people. It works on the
  13th because Tanish is there; it would NOT work on the 15th, when he is
  not. No action needed, just the plan.
- Rashi, Deepak and finance.exec have never logged in themselves. Get each
  to log in ONCE. Then delete `correspondence/HOSTED-ACCOUNTS-HANDOUT.md` (still on
  disk, past its runbook delete step) and rotate the Render dashboard
  credential after Pooja's upgrade + enable 2FA.
- Confirm the 15th-is-a-Saturday reading and agree the Thursday-13 handover.
- Note for the chain: `STEP_ROLE_POLICY` is OPERATIONS, OPERATIONS,
  FINANCE, FINANCE and ADMIN is universal - a different Admin may cover any
  step, but never the same person twice consecutively. Agree that with the
  client rather than discovering it at 6pm.
- **Seams:** none (accounts + correspondence). **Risk:** it is all lead time
  on other humans; started late it cannot be recovered.

### S4 - TRAVEL ALLOWLIST PAIRS
**Goal:** close the one hold class that is ours to close unaided.

- `travel_insurer_allowlist` holds 8 short tokens (Care, HDFC, National,
  New India, Reliance, Royal Sundaram, Tata AIG, United India). The June
  hold was literally `no membership entry for Care He...` - one alias per
  token flips those rows. Author from `map_grid_names --list`, dry-run,
  apply LOCAL then HOSTED (aliases are month-scoped - re-run per month).
- **Out of scope:** SME (already loaded; the blocker is finance's sub-line
  map), HDFC axes, life plan aliases.
- **Seams:** (a)-adjacent config data + (c). **Risk:** an alias pointing at
  the wrong grid token silently reprices; the dry-run table is reviewed
  pair-by-pair before apply.

### S5 - JULY INTAKE
**Goal:** the real book staged and consolidated on hosted; every unresolved
name recorded.

- Sniff the real headers FIRST and compare against the S1 template - if the
  shape moved, `--update-map` before uploading.
- Upload as a real Operations login, work the unresolved-names rollup,
  re-check, consolidate. ERROR rows go back to Pooja THE SAME DAY - budget
  for exactly ONE round trip; a second does not fit the window.
- **Seams:** (c). **Risk:** a changed file shape discovered late.

### S6 - MISSING PARTNERS + THE TDS ANSWER
**Goal:** payable partners exist; the TDS question is applied through the
one legitimate route or not at all.

- **NEVER create the in-house entity ("Tirupati", 123 of 383 June rows).**
  Their own payout sheet has ZERO rows under it - creating it would attach
  a slab and MINT payouts on the client's own direct business.
- There is **no route to change an existing `Partner.tds_basis`** (verified:
  `partners.py` exposes create/alias/slab only; vendor_sync classifies a
  changed basis as CONFLICT-never-applied). If finance answers "flat 2%",
  that is a `TDS_PCT` config append - which CLAUDE.md places inside **seam
  (a)**, so it needs sign-off, not a routine edit.
- Partners with no evidenced TDS basis are NOT created; their rows hold.
- **Seams:** (a) if the config append happens, (c) throughout.

### S7 - CALCULATE, SWEEP, TRIAGE
**Goal:** real figures, every hold explained, no silent zero survives.

- `POST /api/payouts/run/` exists, so the run can be triggered over HTTP -
  the CLI classifier refusal is not a schedule risk.
- **The zero-rate sweep is mandatory.** The June pass found a Care
  portability cell resolving to an explicit 0.0000 -> CALCULATED with a
  ZERO payout where the client paid 10%. A zero rate is the one shape that
  pays nothing WITHOUT surfacing a hold. Every zero-rate row is listed and
  shown to finance before approval.
- Expected hold families, all correct: motor (~39%, D-2), SME (~14%),
  in-house rows, unmapped spellings, pre-cycle issue dates (~6-7%).
- **Seams:** (a) reads the frozen engine, (c). **Risk:** a silent zero.

### S8 - APPROVE, GENERATE, PACKAGE, BACK UP
**Hard stop: Thursday 2026-08-13 EOD.**

- Four humans sign in order AS THEMSELVES - the agent never signs for
  anyone. Generate per-partner batches, freeze documents, paste the
  place-of-supply evidence act 5 deferred, take the dump, hand over.
- **Seams:** (b) stays CLOSED - nothing is dispatched; finance pays outside
  the platform and records it on the Ledger afterwards.

### S9 - THE DEFERRED PILE (from Mon 17)
One item per chat: the BandScheme supersede + Life PPT widen; the
recognised-but-not-payable mechanism for in-house business; the bulk
name-alias loader; the DB migration before the **19 Aug** deletion; E7
release when Rashi answers; insurer-MIS reconciliation; PDF export.

## 3. What we deliberately DO NOT do before the deadline

- **Life PPT 1-4 widen** - 2 rows, needs a new supersede service on the
  money-data path plus fresh seam-(a) sign-off, days before an immovable
  date. Those rows hold, which is safe and honest.
- **SME pairs** - already loaded; flips zero rows without finance's map.
- **A recognised-but-not-payable mechanism** - the safe behaviour already
  exists (don't create the entity, rows hold). Building a new payability
  path under deadline pressure would put an overpayment route into
  production to fix a cosmetic gap.
- **Editing existing partners' tds_basis** - no route; inventing a money
  write surface in a hurry is worse than reporting the delta.
- **E7 release** - unbuildable until Rashi answers; a RELEASED hold already
  refuses re-generation, so waiting risks nothing.
- **A bulk alias loader** - new tooling on the critical path is a bigger
  risk than the repetition it saves.
- **The literal `Top Up` map entry** - a seam-(a) act for 2 rows when s69
  proved every other top-up shape already normalises. Holding 2 is right.
- **Motor** - ~39% of rows hold by finance's own standing D-2 decision.
- **A hosted dress rehearsal with the June file** - it would push 383 rows
  of real customer PII into the instance about to run the real cycle, for
  evidence a hosted-vs-local diff gives us more cleanly.
- **Installing PostgreSQL for pg_dump** - unnecessary; dumpdata is testable
  today.

## 4. The critical path

Hosted template (S1) -> a RESTORED dump (S2) -> file lands, ingest +
consolidate (S5) -> names resolve (S1/S4/S6) -> calc + zero-rate sweep (S7)
-> four signatures (S8) -> generate, freeze, dump, hand over by Thu 13.

Names were the ONLY hold class at validation in June (368 of 383), so step
4 is where the rupees are.

### Fallbacks if the client's answers do not arrive

- **No filled name sheet** - apply only the mechanically-certain aliases;
  the rest hold. Tell Pooja the row count AND THE RUPEE VALUE her sheet is
  blocking; that number is the lever.
- **No TDS answer** - run on the per-partner basis already in the master
  (her own API's evidenced value, not a guess). Do NOT append config on a
  maybe. Report the affected partners and the rupee delta as a known open
  item, adjustable next cycle.
- **No pre-July-dates answer** - those rows hold; measured tail was 25 of
  383. Report the exact count.
- **No paid DB by Tuesday** - do not stop; dump after every figure-producing
  step and store off-host. Migration happens in S9 before the 19th.
- **A signer unavailable** - a different Admin may cover a step; agree it
  with the client, escalate within the hour.
- **The file shape changed** - `--update-map`, re-derive from the real file.
  Budget ONE ERROR round trip; if a second is needed, the honest move is to
  tell the client the date slips, not to force a partial file through.
