# HOSTED-REAL runbook - real July data on the hosted instance

> STATUS: AUTHORED session 67 (2026-08-05) as SPRINT_HOSTED_REAL_PLAN.md
> S-4. The BUILD slices (S-0..S-3) are DONE and committed; EVERY act below
> is a GATED act - executed only on Tanish's explicit go IN THE SESSION
> that runs it, IN ORDER, with the exact command + output pasted as
> evidence. Deploying the new code is itself act 1 (it changes what the
> live instance does on boot). Nothing here dispatches anything (seam (b)
> stays closed - approvers logging in and signing is not a send).
>
> EXECUTION STATUS (session 68, 2026-08-05/06): ACTS 1-5 TAKEN and
> evidence-verified - see the WORKLOG s68 entries for the full record.
> Act 3 required an explicit pre-resolution (Pooja's seven failed
> 2026-07-30 test batches deleted on Tanish's go; batch 6 KEPT). One
> recorded act-4 deviation: the hosted SME sub_line dimension carries the
> s64 MEMBERSHIP/sme_sub_line_map declaration (spec-current) while the
> local blessed DB still holds EXACT/sme_sub_line pending the held
> re-load act - zero money impact, both sides HOLD all SME. Act 5:
> HOME_STATE_CODE='19' (West Bengal) set on Pooja's answer + the GST
> certificate (correspondence/2026-08-06-gst-state-answer-RECEIVED.md);
> the advice-preview evidence lands with act 6's first generate (no
> payout batch exists to preview post-retire). ONLY ACT 6 REMAINS.
>
> UPDATE 2026-08-11 (session 88): THE DB UPGRADE CAME THROUGH - the Render
> Postgres is on the paid **Basic-256mb** plan (256 MB RAM / 0.1 CPU / 1 GB
> storage, read off the dashboard the same day). The 2026-08-19 free-tier
> expiry is GONE and the ACT-0 DB-DURABILITY GATE IS CLEARED; act 6 is now
> gated on the real July closure book ALONE. The plan id is recorded in
> render.yaml. BOTH act-0 checks are now answered from the dashboard: the
> instance is the SAME blueprint-managed `concord-db`, and Basic includes
> point-in-time recovery over a 3-DAY window plus on-demand exports retained
> 7 days. The 3-day window is the operating constraint - take an Export
> right after the first real run.
>
> UPDATE 2026-08-12 (session 93): **CODE PARITY RESTORED.** Hosted had
> drifted 37 commits behind (build `153ca1c`, s81) and was missing the s87
> security fixes, all five s88 payout-lifecycle guards, the s91 payability
> switch and the s92 zero flag. Pushed `153ca1c..4032ac4`; the deploy is
> LIVE and verified (health reports build 4032ac4; SPA 200; /api/payouts/,
> /api/audit/ and /api/insurers/ all 403 unauthenticated). Because the start
> command runs `migrate --noinput` BEFORE gunicorn, a healthy app is the
> proof the two new migrations applied to the real Postgres.
> **Act 6 is still gated - now on the FOUR measured data gaps in "Act 6
> PRE-REQUISITES" below, one of which (the missing July source template)
> means hosted cannot read the client's July file at all.**

## The vector (how a local command reaches the hosted DB)

The free plan has no shell. Two vectors, per act:
- HTTP acts (login-driven): the hosted UI/API as a real login.
- DB acts (commands that read local files, e.g. the grid load): local
  `manage.py` with `DATABASE_URL` pointed at the hosted Postgres EXTERNAL
  connection string. The URL carries credentials - set it in the shell
  environment for the one command, NEVER in a tracked file, and unset it
  immediately after. Every DB act names this explicitly.

```
# PowerShell, per act - NEVER persisted:
$env:DATABASE_URL = '<external connection string from the Render dashboard>'
$env:CONCORD_SECRET_KEY = 'local-act-throwaway'
.venv\Scripts\python backend\manage.py <command>
Remove-Item Env:DATABASE_URL
Remove-Item Env:CONCORD_SECRET_KEY
```

WHY THE SECOND VAR (s71): settings now REFUSES to run with DATABASE_URL set
and no CONCORD_SECRET_KEY, so that a HOST can never serve real approver
sessions signed with the local-dev key published in this repo. A local
command against the remote database signs nothing, so any throwaway value is
correct there - and the refusal message says exactly this if you forget.

CAUTION: with DATABASE_URL set, EVERY local manage.py command targets the
hosted DB. One command per shell, unset immediately, never run the test
suite or a seed in that shell.

## Act 0 - DB DURABILITY (blocks everything below) - CLEARED 2026-08-11

**RESOLVED 2026-08-11 (session 88).** Tanish, in chat: *"the db upgrade came
through.. we got the basic plan.. just to keep the db alive"*. The hosted
Postgres is off the free tier and on Render's BASIC plan. The instance no
longer self-expires, so the 2026-08-19 deadline that gated act 6 is gone and
**this act is cleared**. Act 6 (real July figures) now waits on the real July
closure book only.

THE PLAN, read off the Render dashboard 2026-08-11 (screenshot, same session):

    Basic-256mb    256 MB RAM    0.1 CPU    1 GB storage

That value is now recorded in `render.yaml`, so a blueprint sync can no longer
aim a downgrade at this database. The dashboard showed it as the **Instance
Type of the existing Postgres instance** with an Update control - i.e. an
in-place type change, which is Render's data-and-connection-string-preserving
path. That is good evidence for confirmation (1) below without being proof, so
the one-line check stays.

**THE INSTANCE (dashboard, 2026-08-11):** `concord-db`, service id
`dpg-d9f3eh5aeets73cbo90g-a`, **Blueprint managed**. The NAME is the one this
repo's `render.yaml` declares and the type change was applied to that existing
instance, so confirmation (1) below is effectively answered - the remaining
one-line check is only that the external URL in hand is the current one.

**"Blueprint managed" is why the `plan:` line in `render.yaml` mattered.** This
database is driven BY that file. While it said `plan: free`, a blueprint sync
was a live downgrade instruction aimed at the paid database holding the real
grids - not a theoretical tidy-up. It now says `basic-256mb`, matching the live
state, so a sync is a no-op. Keep it that way: change the plan in the dashboard
AND in that file, together.

**BACKUP AND RECOVERY - ANSWERED (dashboard Recovery panel, 2026-08-11):**

- **Point-in-Time Recovery: any timestamp in the past 3 DAYS.** Included on
  Basic. (A Pro workspace would extend it to 7; not taken.)
- **Export: an on-demand complete logical backup, retained at least 7 DAYS.**

So the LOSS risk is now largely covered - with one hard edge that IS the
operating rule: **THREE DAYS IS THE WINDOW TO NOTICE A MISTAKE.** A bad load or
a wrong correction spotted on day four cannot be rolled back by PITR. Hence:

  * Take a dashboard **Export immediately after the first real payout run**
    (and after any grid load or bulk correction). It is one click, it is
    retained past the 3-day PITR edge, and it is the copy that survives a
    late discovery.
  * `scripts/db_backup.py` stays worth running because it produces a copy that
    lives OUTSIDE Render entirely and PROVES it restores. Render's own export
    lives in Render.
  * The PITR panel says "Recreate your database from a backup" - read that as a
    RESTORE-TO-A-NEW-INSTANCE, which would mean repointing `DATABASE_URL` and
    re-checking the blueprint. Confirm the exact mechanics at the moment of
    use; do not assume an in-place rollback under pressure.

WATCH THE 1 GB STORAGE, for a reason specific to this build: documents default
to `CONCORD_DOCUMENT_STORAGE=DB`, so every generated payout advice and partner
MIS is stored as BYTES INSIDE THIS DATABASE, not on a disk. At today's scale
that is negligible (~72 partners x 2 small xlsx per cycle) but it grows every
month, and storage is the ceiling that fills before RAM or CPU matter for this
workload. If it ever tightens the fix is config-not-code (switch that setting),
never deleting frozen documents.

The paid plan keeps the database ALIVE. It is not, on its own, a backup.

HISTORY (why this act existed):

UPDATE 2026-08-06 (s68 fourth follow-on): the CLIENT SAID YES - Deepak
on WhatsApp 12:08 pm, "Please proceed / Take me on any desk I will pay"
(correspondence/2026-08-06-paid-db-goahead-RECEIVED.md). The paid
upgrade is approved and funded; the remaining step is the DASHBOARD ACT
(upgrade the Postgres instance type in place - Render upgrades without
data loss, connection strings unchanged) + verify the expiry banner is
GONE + pin CONCORD_SECRET_KEY in the same visit. Once applied, the
July-cycle brief's section-1 hard gate is satisfied.

DECIDED 2026-08-05 (Tanish, chat - recorded WORKLOG s67 follow-on): STAY
ON THE FREE TIER for the demo/team-test phase - the instance is private,
the hosting cost question goes to the client, and their answer decides
the paid upgrade. CONSEQUENCE OF THE DECISION: acts 1-4 may run on the
free DB (accounts, retire and grid loads are all scripted and
re-runnable if the DB expires), but REAL JULY FIGURES (act 6) still do
not land until EITHER the paid DB exists OR the manual pg_dump path
below is TESTED and a fresh dump is taken - an expiring DB holding the
only copy of real payout records stays indefensible, and the free DB
self-expires ~30 days from creation, so watch the Render dashboard date.

The free Postgres self-expires (~30 days) and NO backup mechanism exists.

CORRECTION 2026-08-09 (s71 slice F): THE pg_dump PATH BELOW CANNOT BE RUN
ON THIS MACHINE. `pg_dump` is not installed and not on PATH (verified:
`pg_dump: command not found`). It was written down as "the tested-backup
path" and had never been run. Keep the recipe for a machine that has the
client tooling, but it is NOT the path here:

```
# NOT AVAILABLE HERE - pg_dump is not installed on the dev box.
pg_dump "<external connection string>" --format=custom --file=concord_backup.dump
pg_restore --list concord_backup.dump   # proves the dump is readable
```

THE PATH THAT WORKS - `scripts/db_backup.py`. It needs nothing but Django,
which is already a prerequisite for every other act, and it does not just
dump: it RESTORES the dump into a throwaway database and compares per-model
row counts, failing loudly on any difference. A dump nobody has restored is
not a backup.

```
# PowerShell, one act per shell - the URL carries credentials.
$env:DATABASE_URL = '<external connection string from the Render dashboard>'
.venv\Scripts\python scripts\db_backup.py --out C:\<somewhere-off-the-host>\concord-hosted-YYYY-MM-DD.json
Remove-Item Env:DATABASE_URL
```

WHAT THE FIRST REAL RUN FOUND, and why the restore step is not ceremony:
the obvious recipe (`manage.py dumpdata --output file.json`) writes the file
in the WINDOWS CONSOLE ENCODING (cp1252). The client's closure export
carries a header with a non-breaking space (U+00A0), which lands in the file
as the single byte 0xA0 - not valid UTF-8 - and `loaddata` died with
`'utf-8' codec can't decode byte 0xa0`. The dump looked perfect, weighed 3 MB
and could not be restored. `db_backup.py` captures the dump as bytes under
PYTHONIOENCODING=utf-8, then re-reads the file to prove it decodes before it
will call it a dump at all.

NOTE: `settings.CONCORD_DOCUMENT_STORAGE` defaults to 'DB', so the frozen
payout advices and partner MIS files are BLOBS INSIDE THE DATABASE. The dump
captures them - and losing the database loses them too.

PROVEN LOCALLY 2026-08-09 against the local database (which carries the real
partner master + the blessed July grids): 41 models, 4452 rows, restore
verified, zero mismatches. The HOSTED dump is still an untaken act - it
needs the external connection string.

Re-run it after EACH figure-producing step during the run week (queue S2).
The script REFUSES to write inside the repository: a dump of a real database
carries real partner identities and figures.

Evidence: the decision in writing (mail/chat), plus the db_backup.py output
showing "Restore verified" and "Backup is PROVEN". Also pin
CONCORD_SECRET_KEY in the Render dashboard as an op note (recreating the
service would rotate it and drop every session) - and note that since s71 a
hosted boot with DATABASE_URL set and no CONCORD_SECRET_KEY REFUSES to start
rather than falling back to the published dev key.

## Act 1 - DEPLOY the s67 code (seed off boot, bootstrap in, hardening on)

`git push` to the GitHub remote (origin/main) - Render auto-deploys.
The hosted instance last deployed at s63 top-up 2 (daf0878, 2026-08-03);
the push carries EVERY commit since - s64 RUN-SITE, s65 ADVICE FOOT, s66
E7, s67 (27 commits at authoring time) - so the deploy also brings the
run site, the advice foot and the E7 hold side to the hosted app. Review
`git log origin/main..` first. Verify after the deploy settles:

1. Render deploy log: NO `Log in as` line, NO seed summary (the boot no
   longer seeds), migrate + `bootstrap_users: ... no-op` + gunicorn only.
2. A wake no longer resets passwords: log into the hosted instance as a
   demo user, change nothing; confirm via Render's manual "Restart
   service" that the demo passwords still work but NO reseed line appears
   in the new boot log. (Full proof arrives at act 2 when real passwords
   survive a wake.)
3. `https://<host>/api/health/` returns ok over HTTPS; `http://` redirects.

Rollback: revert the render.yaml commit and push (the seed returns to the
boot path - acceptable ONLY while the DB is still synthetic).

## Act 2 - BOOTSTRAP the real accounts

DECIDED 2026-08-05 (Tanish, chat): bare-minimum setup, configured on our
side - no formal account-holder list needed. At execution we author the
payload ourselves: the four chain accounts (Pooja / Rashi / Deepak /
finance executor) + a Tanish admin, generated strong passwords, written
to an UNTRACKED local handout file for Tanish to distribute privately
and then delete. The client's IT hardens later if they choose; roles per
STEP_ROLE_POLICY stay the enforcement.

1. In the Render dashboard, set `CONCORD_BOOTSTRAP_USERS` to a JSON list:
   `[{"username": "...", "password": "...", "role": "OPERATIONS|FINANCE|ADMIN|VIEWER", "first_name": "...", "last_name": "..."}, ...]`
   (roles per the chain: Pooja OPERATIONS, Rashi OPERATIONS, Deepak
   FINANCE, the executor FINANCE, Tanish ADMIN).
2. "Save, rebuild and deploy" (or manual restart) - the boot applies it.
   The whole payload validates before ANY write; a typo is a LOUD boot
   failure with nothing applied.
3. REMOVE the env var (it holds credentials) - both steps are the
   procedure, never leave it set. VERIFY the row is actually GONE from
   the Environment tab after saving (s68 incident: a delete that did
   not save left the var live, and every free-tier WAKE re-ran the boot
   bootstrap and silently reset all five passwords to the payload's
   originals - caught only because the post-rotation login CHECK
   failed; the fix was the real delete + re-apply + login re-check).
4. Deactivate the demo users through the U-7 Users & Roles screen as the
   new Tanish admin (finance/ops/admin/viewer/rashi/deepak - every one;
   they cannot come back without a manual seed, which now refuses on a
   real DB anyway).
5. Hand passwords out-of-band. Advise first-login rotation is NOT built -
   passwords are what the operator set.

Verify + evidence: `/api/users/` (as admin) shows the real accounts active
with the right roles + the demo users inactive; the audit log shows one
`user_bootstrapped` row per account (actor: system); paste both.

## Act 3 - RETIRE the synthetic fixtures

DB act (external DATABASE_URL). Dry-run FIRST, paste, then apply:

```
.venv\Scripts\python backend\manage.py retire_dev_fixtures          # DRY-RUN - paste the plan
.venv\Scripts\python backend\manage.py retire_dev_fixtures --apply  # after the dry-run reads sane
```

The command deletes the demo Master Payout scenario (FK-safe, counts
printed), ARCHIVES (never deletes) the synthetic D2 July grid versions +
the legacy demo grid rows, and prints the non-ARCHIVED version-per-key
table - THE KEY-COLLISION EVIDENCE (BLESS plan): after apply, no synthetic
version may hold a July key. Any safety-belt hit aborts the WHOLE act with
nothing written - if that happens, STOP and diagnose; never work around.

Evidence: both outputs pasted; the version-per-key table showing the July
keys free; the `dev_fixtures_retired` audit row visible on /audit.

## Act 4 - LOAD the real July grids

DB acts (external DATABASE_URL), reusing the TESTED local commands - no
new load code. Mirror whatever RUN-SITE gated act (i) has done LOCALLY by
then (the SME dimension flip / membership re-declaration state must match
the local blessed DB):

```
.venv\Scripts\python backend\manage.py grid_dryrun_lint     # read-only, paste
.venv\Scripts\python backend\manage.py grid_load_books      # DRAFT versions
.venv\Scripts\python backend\manage.py grid_activate        # the explicit act
.venv\Scripts\python backend\manage.py map_grid_names --list   # then dry-run, then --apply
```

Spot-proof: pick >= 3 cells per product family and compare rate + basis
against the LOCAL blessed DB to the paise; paste the comparison - AND
compare the RateDimension catalog (product/name/weight) hosted-vs-local:
act 3 deleted the seed's orphaned dims so the load recreates the spec
catalog, but any KEPT-dim warning from act 3 must be reconciled by hand
here. ALSO confirm E7 config: the hosted DB has NO `RENEWAL_HOLD_PCT` row
(the deployed seed predates s66 and after act 1 the seed never runs
again), so append the finance-blessed value via the Calc Config screen
with real provenance in the note (Pooja 2026-08-05: 50, from July) -
E7's own gated act. A renewal-only partner generate REFUSES LOUDLY while
the key is unset - that refusal is correct, never silence it.

## Act 5 - SET the real HOME_STATE_CODE

Blocked on ask 3 (finance's confirmed GST registration state - we print
what they confirm, never assume Maharashtra). The seed's '27' row is a DEV
FIXTURE and act 3's report calls it out. DB act:

```
.venv\Scripts\python backend\manage.py set_document_config --key HOME_STATE_CODE --value <code> --effective 2026-07-01 --note "Finance-confirmed <date/mail ref>"
```

Evidence: the command output + a payout-advice preview showing
place-of-supply RESOLVING (intra/inter split printed instead of the
"Not on record" withheld marker).

## Act 6 - THE REAL JULY CYCLE (ingest -> calculate -> approve -> generate)

> **STEPS 1-2 DONE s95 (2026-08-12) - WORKLOG s95 carries the full record.**
> Hosted now holds the real July cycle: **142 policies, 35 CALCULATED / 107
> HOLD, gross 83,674.22, final 98,735.57, net Rs 97,062.10, 12 partners** -
> identical to the local blessed DB per partner (local's extra policy is MMPL's
> Rs 0 motor hold, excluded per AUD-C5-002 on Tanish's call). Batch 6 was
> RETIRED first (the s81-deferred decision); 10 master-data mappings were
> applied on sign-off after measurement showed hosted would otherwise have
> reported Rs 38,782.62 - losing 60% of the money to silent holds. Audit chain
> ids 1341-1355. Three restore-proven backups off-host.
>
> **TWO RULES LEARNED HERE, both the hard way:**
> 1. **Run the calc IN the app** (`POST /api/payouts/run/`), never
>    `run_calc_cycle --apply` over the external URL. The latter died at
>    `OperationalError: server closed the connection unexpectedly` after 133 of
>    142 records, and **exited 0** - the failure was only in the output text.
>    Per-policy commits meant the partial state was consistent, and the in-app
>    re-run finished it (created 9, unchanged 133, skipped 0).
> 2. **An EMPTY `DATABASE_URL` silently targets LOCAL.** This file warns that a
>    SET url makes every command hit hosted; the inverse is just as dangerous.
>    A dry-run issued with an empty var described 96 REAL LOCAL June policies
>    while appearing to be a hosted act. ALWAYS print `ENGINE/NAME/HOST` and the
>    target row's identity before any `--apply`.
>
> **STEPS 3-5 REMAIN GATED** (approvals, generation, ledger) and each needs its
> own fresh sign-off. The Render dashboard Export for this state is still owed.

Each step its own evidence; NOTHING is sent (seam (b)):

1. INGEST: re-upload the July closure book (or resolve staged batch #6
   through the Closure screen's re-validate path) as a real Operations
   login; consolidate; paste the batch summary + any unresolved-name
   rollup handled via the resolve UI.
2. CALCULATE: the RUN-SITE act on hosted - Master Payout "Run
   calculation" (or `run_calc_cycle --apply` over the external URL).
   Dry-run first; paste the classification, then the run summary + the
   `calc_run_executed` audit row.
3. APPROVE: Pooja -> Rashi -> Deepak -> Finance sign in the chain as
   their real logins (the DR-5 same-actor guard now bites for real).
4. GENERATE: per-partner payout batches (Finance/Admin) - E7 holds derive
   here for renewal-only-health partners; an on-hold partner REFUSES
   loudly. Documents freeze to the DB store.
5. Finance executes the bank payment OUTSIDE the platform (as today) and
   records it on the Ledger screen.

## Act 6 PRE-REQUISITES - what hosted was missing, MEASURED s93 (2026-08-12)

> Do not start act 6 until these are closed. They were not guessed: the
> proven hosted dump `~/concord-backups/concord-hosted-2026-08-10-post-
> slice4-writes.json` was restored into a throwaway sqlite OUTSIDE the repo
> and read directly.

**(a) CODE PARITY - DONE s93.** Hosted was running build `153ca1c` (s81),
**37 commits behind**, which meant it was missing the s87 security fixes
(admin back-door lock, the AuditLog append-only tamper hole, the front-door
parser hardening), ALL FIVE s88 payout-lifecycle guards - including slice 1,
the one where a re-generate silently re-foots a staged/sent/PAID batch and
deletes the frozen bytes of the advice that was sent - the s91 payability
switch and the s92 zero-payout flag. Pushed `153ca1c..4032ac4`; Render
auto-deploys on push.

The migration delta was exactly TWO and both are additive:
`0027_alter_auditlog_options` (Django state-only, emits no SQL) and
`0028_partner_is_payable...` (two AddFields WITH defaults + one
CheckConstraint that every existing row satisfies unconditionally, since
they all default to `is_payable=True`). PROVEN, not assumed: all 2795 real
hosted objects restore clean under the post-migration schema, 72/72
partners land payable with blank reasons. (Caveat stated honestly: that
rehearsal ran on sqlite. The Postgres SQL could not be generated because
`sqlmigrate` needs a live connection, which needs the credential below.)

**(b) DATA PARITY - NOT DONE. Four gaps, each needing the hosted
`DATABASE_URL` from the Render dashboard (the vector at the top of this
file: set it for ONE command, never in a tracked file, unset immediately).**

1. **DONE s93 - fresh proven backup taken BEFORE any write.**
   `~/concord-backups/concord-hosted-2026-08-12-pre-s93-writes.json`
   (3040 source rows, dumped AND restore-proven). The post-write twin is
   `...-post-s93-writes.json` (3050 rows - the +10 accounts exactly: 1
   SourceTemplate + 4 MembershipEntry + 5 AuditLog).

2. **DONE s93 - the JULY source template is installed.** Hosted held only
   the June `Client closure export (hybrid headers)` layout, so it **could
   not parse the client's July file at all** - the identical failure s71
   fixed for June, when the June layout existed in one developer's local
   database and nowhere else. Applied and verified: 23 columns, sheet
   pinned to `Master Final Sheet`, and `partner` reads column B
   `Partner Name` - NOT `Partner Name raw`, the one-line wrong-payout fork
   that would resolve 8 SIBL rows to the payable master partner. Audited
   (`source_template_created`, AuditLog id=1327, actor tanish.ahire).
   Command: `manage.py ensure_source_template --template "Client closure
   export (July 2026 headers)" --apply --actor <user>` (note the flag is
   `--template`, not `--name`; dry-run is the default).

3. **DONE s93 - all FOUR s90 grid name pairs applied** (`Aditya Birla`,
   `Magma HDI`, `Zurich Kotak` -> their health rows; `Care Health
   Insurance Ltd` -> ALLOWED, the first TRAVEL pair). Dry-run reported
   "4 would be added, 14 already present, 0 refused", matching local
   exactly; re-verified after as 0 of 18 missing. Audited
   (`MEMBERSHIP_ALIAS_ADDED`, AuditLog ids 1336-1339).
   Command: `manage.py map_grid_names --month 2026-07-01 --apply --actor
   <user>` - `--month` is REQUIRED and must be the first of the month;
   every loaded table is effective 2026-07-01.

4. **DONE s93 - the in-house payability flip is applied.** Run by Tanish's
   own hand 2026-08-12 05:35 (the apply was blocked twice for this session
   by the permission classifier; he ran the prepared command himself rather
   than have it reshaped past a deny). The row is **`id=7 BeyondSure
   Private Limited`, partner code `SIBL`** - the local master numbers it
   id=9, so do NOT carry the local id across; `SIBL` is the reliable
   identifier and is one of `inhouse_entities.IN_HOUSE_ENTITIES`, which is
   what settled the identity rather than the name.
   Verified independently after the run: 71 payable / 1 non-payable, the
   reason stored, `partner_payable_changed` AuditLog id=1340 (actor
   tanish.ahire) carrying before -> after, and the live refusal sentence
   reads correctly through `partners.non_payable_note`. Closing proven
   backup: `concord-hosted-2026-08-12-post-payability.json` (3051 rows).
   **`id=58 "Beyondsure - An initiative by RI Zones 4, 5, 6 and 7"` was
   left untouched and re-verified still payable** - despite the name it is
   a different, genuinely payable entity, and it is exactly the false
   positive `IN_HOUSE_EXACT_SPELLINGS` exists to avoid.
   Command for reference: `manage.py set_partner_payable --partner-id 7
   --off --reason "..." --apply --actor <user>` (the flag is
   `--partner-id`, not `--id`).

**ALL FOUR PRE-REQUISITES ARE NOW CLOSED.** What remains for act 6 is (c)
below - the book itself - plus the client answers the July run is waiting
on (`correspondence/2026-08-12-consolidated-open-asks-2-ANSWER-LOG.md`).

**(c) THE BOOK ITSELF - CLOSED s95 (2026-08-12).** Was: hosted carried 5
policies and 1 ingestion batch against 143 real July policies locally, and 0
CommissionRecord anywhere. Now: the 5-policy test batch is RETIRED, batch 11
holds the real book (`Tanish_July_test Files.xlsx`, md5
`797364752b9b07768ad4d1b08ccab81a`), 142 policies consolidated and 142
CommissionRecords computed. PayoutBatch / Document remain 0 - generation is act
6 step 4 and is still gated.

**A FIFTH GAP, found only by staging the real book (s95).** The four items above
were not sufficient. Hosted's INSURER + PARTNER master trailed local's by 3
insurer rows, 3 insurer aliases and 4 partner aliases - invisible until the book
was staged, and worth **Rs 58,279.48 of the Rs 97,062.10** in silent holds. The
lesson generalises: master-data parity cannot be proven from counts alone; stage
the book and read the unresolved rollup, then diff it against local's.

## Standing cautions

- The seed now REFUSES on a DB with real markers - do not --force-synthetic
  on the hosted DB, ever.
- Free-tier wake still sleeps the service; first request after idle takes
  ~1 min. Sessions now last 10 hours; login is rate-limited 10/min/IP
  (a shared office IP hitting 429 means wait a minute, not a bug).
- A tab left open past the 10-hour session shows inline request errors
  until the page is refreshed (the SPA has no global session-expiry
  redirect yet - a recorded follow-up); refresh returns to the login
  screen, nothing is lost server-side.
- Upload the real insurer MIS only AFTER act 3: a real MIS reconciled
  against the demo cycle's records makes retire_dev_fixtures REFUSE
  (by design - resolve the real run explicitly, then retire).
- If the free DB nears its 30-day expiry BEFORE act 0 lands a paid DB:
  take a manual pg_dump (act 0's tested path) BEFORE expiry; the recorded
  reseed-recovery is for synthetic data only and CANNOT rebuild real rows.
