# Sprint HOSTED-REAL - real July data on the hosted instance (executor brief)

> STATUS: BUILD SLICES DONE session 67 (2026-08-05) - S-0..S-4 landed
> (WORKLOG s67; runbook = docs/HOSTED_REAL_RUNBOOK.md). The s67
> adversarial review added fixes beyond this brief's list: the Login-page
> demo-credential display (critical), the retire command's real-MIS-run /
> real-demo-template-upload refusal belts, seed RateDimension retirement,
> and NUM_PROXIES=1 for the login throttle. EVERY section-4 act remains
> GATED and UNTAKEN (the git push itself is act 1). Section-1 pinned
> facts were re-verified s67; line numbers there have drifted.
>
> ORIGINALLY: authored session 64 follow-on (2026-08-04), off Tanish's
> WHERE decision ("hosting... so that they can actually test it on their
> end") and Deepak's "the 15th = first payout".

## 0. Seam posture

- BUILDING (slices S-1..S-4) is no-seam: commands + settings + tests on
  synthetic fixtures; nothing deployed, nothing sent, no real row moves.
- EVERY hosted operation in section 4 is a seam-(c) act (real commission
  data on the shared host) needing Tanish's explicit go, in order, with
  pasted evidence each. Deploying the new code to Render is itself act 0
  (it changes what the live instance does on boot).
- Seam (b) never opens: the platform still dispatches nothing; approvers
  LOGGING IN and signing is not a send.

## 1. Pinned facts (verified 2026-08-04 - re-verify, do not trust prose)

- STARTING STATE - the hosted DB is NOT synthetic-only anymore: the REAL
  72-partner master is ALREADY there (s63 top-up 2, loaded via the
  hosted API under the standing seam-(c) yes; 78 partners = 6 synthetic
  + 72 real; slabs assigned; WORKLOG.md:435-458). Real GRIDS/RATES and
  real payout figures are NOT - hosted July grid versions are SYNTHETIC
  (the BLESS key-collision guard stands: no real calc there until they
  are superseded). Pooja's real closure file sits staged as batch #6.
- THE SEED RUNS ON EVERY BOOT: render.yaml:17 startCommand = migrate +
  seed_dev_data + gunicorn, unconditional - including every
  wake-from-idle on the free plan. seed_dev_data.py:295-305 get_or_create
  by username then UNCONDITIONALLY resets role + names + PASSWORD for
  the six demo users (finance/ops/admin/viewer/rashi/deepak) - any real
  password or U-7 role change on those usernames silently reverts on the
  next wake. It also prints a working login to the deploy log
  (seed_dev_data.py:337-338: "Log in as finance / Finance123!").
- SEED IS OTHERWISE MOSTLY ADDITIVE (verified per model): CalcConfig /
  legacy RateGrid / insurers / synthetic partners are get_or_create; the
  D2 seed SKIPS keys with an ACTIVE version (seed_dev_data.py:355-359);
  the demo scenario is create-once behind its batch marker; the ledger
  seed is disabled by any existing entry. The DANGEROUS pieces are the
  user reset (above) and the HOME_STATE_CODE dev fixture ('27', written
  only when no row exists - seed_dev_data.py:174-180, :462-466) which,
  if unaddressed, drives place-of-supply on REAL payout advices.
- THE GRID DEADLOCK: grid_load_books SKIPS any (product, slab, month)
  key holding a non-ARCHIVED version (grid_load_books.py:65-73), and
  activate_version archives a superseded ACTIVE only when activating a
  DRAFT (grid_loader.py). The hosted synthetic July versions therefore
  BLOCK the real load, and NO archive command/route exists (commands
  dir listed: grid_activate exists, no grid_archive). An explicit
  audited archive act must be built.
- SYNTHETIC JULY MONEY WOULD MIX WITH REAL: the demo scenario's
  policies/records/batches live on the SAME July 2026 cycle key
  (seed_dev_data JUL = 2026-07) that the real closure book will use, and
  payouts/dashboard/reports scope by cycle_month only - real and
  synthetic rows would sum TOGETHER on every July surface. Cleanup is
  MANDATORY before real July figures exist there, not cosmetic.
  (Partner has NO is_active field - synthetic partners cannot be hidden,
  only removed.)
- EXECUTION VECTOR: the free plan has no shell. Precedent (s63 top-up 2)
  ran acts through the hosted HTTP API as the seeded finance login. For
  the grid acts that is not enough (they read client_data/ books that
  live only locally) - but Render free Postgres exposes an EXTERNAL
  connection string, so local manage.py with DATABASE_URL pointed at the
  hosted DB runs any command from Tanish's machine against the hosted
  data. That is the vector for every DB act in section 4 (each one a
  gated seam-(c) act; the URL carries credentials - scratchpad/env only,
  NEVER a tracked file).
- USERS: no route, screen, or command creates a user or sets a password
  outside seed_dev_data (grep verified; U-7 is list/activate/role only;
  no seeded user is staff so /admin/ is unreachable hosted). The
  approval chain + DR-5 same-actor guard need Pooja, Rashi, Deepak, and
  a Finance executor as DISTINCT live logins.
- DURABILITY: free Postgres self-expires (~30 days; render.yaml:1-7).
  The recorded recovery is reseed-not-restore - built for synthetic
  data. NO backup mechanism exists (0 pg_dump hits repo-wide). Real
  payout records on an expiring DB is not defensible: the paid DB (or a
  written accepted-risk + tested manual backup) must precede real
  figures. COST decision is Tanish's/client's - flagged 2026-08-04.
- HARDENING GAPS (settings.py verified): no SESSION_COOKIE_AGE (Django
  default 2 weeks), no SECURE_SSL_REDIRECT/HSTS, no login throttle
  (AuthLoginView is AllowAny, unthrottled). Cookies are already
  Secure-when-not-DEBUG; DRF is deny-by-default; SECRET_KEY is
  render-generated (recreating the service rotates it and drops every
  session - pin it in the dashboard as an op note).

## 2. The design (decided by this brief)

- THE SEED RETIRES FROM BOOT: startCommand becomes migrate + gunicorn
  only. seed_dev_data additionally gains an IN-COMMAND refusal (defense
  in depth) when the DB shows real-data markers (any Partner with a
  15-char GSTIN, or any non-synthetic marker the slice pins) unless
  --force-synthetic is passed; the credential log line dies. Recreating
  a throwaway synthetic demo stays possible (run the seed manually on an
  empty DB); the durable real instance never reseeds itself.
- USER BOOTSTRAP, env-driven: a new audited management command
  (bootstrap_users) reads CONCORD_BOOTSTRAP_USERS from the environment
  (JSON: username/password/role/name per entry), creates-or-updates
  EXACTLY those users, audits (user_bootstrapped - joins the FULL audit
  chain: audit.py SCOPE + types.ts AuditAction + auditActionMeta +
  BROADENED test), and is a NO-OP when the var is absent. It joins the
  start command AFTER migrate; the operating procedure is: set the var
  in the Render dashboard -> boot applies it -> REMOVE the var (both
  steps in the runbook). Tanish hands passwords to the three approvers
  out-of-band; the demo users (except a kept admin for Tanish) are
  deactivated via the existing audited U-7 path.
- SYNTHETIC CLEANUP, purpose-built: a new command (retire_dev_fixtures)
  with DRY-RUN default that (a) DELETES the demo scenario in FK-safe
  order (ledger entries -> invoices/batches -> recon runs/items ->
  notifications -> approvals -> commission records -> policies ->
  ingestion rows/batches by the scenario marker -> the six synthetic
  partners + their aliases/assignments), (b) ARCHIVES (never deletes)
  the synthetic D2 July versions + legacy demo RateGrid rows + demo
  membership tables, audited per row-set with counts, and (c) prints a
  which-version-is-ACTIVE-per-key table as the KEY-COLLISION evidence
  the BLESS plan demands. AuditLog rows are append-only and stay -
  fixtures are synthetic seam-free data; the log of their life remains.
- THE ARCHIVE ACT lives inside retire_dev_fixtures (b) - no separate
  grid_archive command; the loader's skip-if-present behavior is
  UNCHANGED (it is the guard that makes the archive explicit).
- HARDENING SLICE (small, code): SESSION_COOKIE_AGE (10 hours),
  SECURE_SSL_REDIRECT when RENDER_EXTERNAL_HOSTNAME is set, a DRF
  throttle on the login view (e.g. 10/min/IP). No HSTS this sprint
  (irreversible-ish header; defer). No other settings churn.
- WHAT NEVER CHANGES: no dispatch path appears; document storage stays
  DB-backed (settings default - blobs survive redeploys); the real July
  grid LOAD itself re-uses the tested local commands via the external
  DATABASE_URL (no new load code).

## 3. Slices (each: RED/pin -> GREEN -> full preship -> commit)

- S-0 PINS: seed-on-boot behavior pinned (user reset proven by test),
  the mixed-July-cycle hazard pinned (synthetic + real rows on one
  cycle_month sum together in payouts scope), grid_load_books skip
  pinned. Honest GREEN-at-birth where today's behavior is the pin.
- S-1 SEED RETIREMENT + BOOTSTRAP: render.yaml startCommand edit; the
  seed's real-data refusal + log-line removal RED->GREEN;
  bootstrap_users (no-op absent var / idempotent / audited / bad JSON =
  LOUD CommandError, nothing applied) + tests; full audit chain for
  user_bootstrapped.
- S-2 RETIRE_DEV_FIXTURES: the cleanup command, dry-run default, tested
  against a freshly-seeded scratch DB (counts exact, FK order proven,
  real-marker rows untouched by construction, ACTIVE-per-key table
  rendered); audited.
- S-3 HARDENING: cookie age + SSL redirect + login throttle, each
  pinned by a test (throttle: N+1th attempt 429).
- S-4 WRAP + RUNBOOK: docs/HOSTED_REAL_RUNBOOK.md - the ordered gated
  acts below with exact commands, evidence-to-paste list, and the
  rollback note per act; WORKLOG + roadmap + CLAUDE.md rows; this brief
  stamped.

## 4. The gated acts (EXECUTED ONLY ON SIGN-OFF, IN ORDER, evidence each)

0. DB DURABILITY FIRST: the paid-Postgres decision (or the written
   accepted-risk + a TESTED pg_dump/restore from the external URL).
   Real figures do not land on an expiring DB.
1. DEPLOY the S-1..S-3 code (seed off boot, bootstrap in, hardening
   on). Verify: a wake no longer resets passwords; log carries no
   credentials.
2. BOOTSTRAP the real accounts (Pooja/Rashi/Deepak/finance-executor +
   Tanish admin) via the env var; remove the var; deactivate demo users
   through U-7; passwords handed out-of-band. Verify via /api/users/.
3. RETIRE the synthetic fixtures (dry-run pasted -> apply): scenario
   deleted, synthetic July grid versions ARCHIVED, ACTIVE-per-key table
   pasted = the key-collision evidence.
4. LOAD the real July grids from the local machine over the external
   DATABASE_URL (grid_dryrun_lint -> grid_load_books -> grid_activate;
   then map_grid_names --list/dry-run/--apply; then the July re-load
   carries the E7/SME dim state of the local DB - mirror whatever
   gated-act-1 of RUN-SITE has done locally by then). Spot-proof cells
   against the local blessed DB (paise-exact sample).
5. SET the real HOME_STATE_CODE via set_document_config (finance's
   confirmed registration state - a section-5 ask; the '27' fixture is
   never trusted).
6. INGEST the real July closure book (whether re-uploaded or batch #6
   resolved per the Closure screen path), calculate (the RUN-SITE gated
   act, on hosted), approvers sign in the chain, generate. Each step its
   own evidence; NOTHING is sent (seam (b) closed as ever).

## 5. Asks (Tanish / finance - chat-sized)

1. Tanish: the DB cost call (paid Postgres ~ $7/mo vs written
   accepted-risk + manual backups). Blocks act 0.
2. Tanish: confirm the four account holders + who receives which
   password, out-of-band.
3. Finance (ride the next mail): BeyondSure's GST registration state
   for place-of-supply on the payout advice - we print what you
   confirm, we do not assume Maharashtra.

## 6. Scoped OUT (deliberate)

- Any dispatch/send capability (seam (b)) - "launch Phase 1" is
  approvers USING the platform; payment execution stays with finance.
- HSTS + password-complexity policy beyond Django defaults + 2FA - a
  hardening round 2 with the client's IT, post-15th.
- S3/object-storage move (DB blobs are the durable default), custom
  domain, uptime monitoring - post-15th ops.
- Automated backups - act 0 decides paid-DB vs manual; automation is a
  later sprint.
- The E7 hold mechanics (its own brief), the mapping-answer data acts
  (RUN-SITE section 4), motor (Phase 2 per Deepak 2026-08-04).

## 7. Evidence protocol

Per slice: pinned RED (or honest GREEN-at-birth, said so) -> GREEN
pasted; full `python scripts/preship.py` exit 0 before each commit; NO
migrations expected (models untouched; a migration appearing is a stop
signal); frontend untouched this sprint (no types.ts move expected -
user_bootstrapped joins types.ts, so the audit-chain slice DOES run the
frontend gates); freeze_region GREEN every commit; each section-4 act
only after Tanish's explicit go IN THAT SESSION, with the exact command
+ output pasted and the external DATABASE_URL never written to a
tracked file; no real partner name, GSTIN, rate, or password in any
tracked file, test, or log line.
