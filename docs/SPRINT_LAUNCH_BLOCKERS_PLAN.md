# SPRINT: THE LAUNCH BLOCKERS - the six things that break the July run

> EXECUTED session 71 (2026-08-09). Slices A-F are DONE and committed; slice
> G's deploy + the hosted acts follow in the same session. Every slice landed
> RED -> GREEN with the S-0 pin named here (20 backend failures + the vitest
> suite captured RED at HEAD b90a5ac first). engine.py: zero-line diff, freeze
> intact. Nothing dispatched. The local real database was not written to - the
> browser pass ran against a throwaway sqlite and the real DB was re-counted
> afterwards, unchanged. Backend suite 1260 OK (1210 before); frontend
> typecheck/lint clean, vitest 206. Full record: WORKLOG session 71.
>
> THREE THINGS THIS SPRINT FOUND THAT THIS BRIEF DID NOT KNOW:
>   * the bulk OUTCOME line on the Master Payout sheet was wiped by the reload
>     its own action triggered - so "N approved, M refused because..." was
>     never actually readable. Pre-existing; found in the browser pass; fixed.
>   * `dumpdata --output` on Windows writes the console encoding, so the very
>     first real backup was a 3 MB file that loaddata could not decode (the
>     client's U+00A0 header, as the byte 0xA0). The restore step caught it on
>     its first run - which is exactly why the brief demanded one.
>   * the U+00A0 provenance note in slice D was right about the FILE and wrong
>     about the stored map: the character is in the workbook and is stripped
>     before matching, so the tracked literal is plain. Both facts recorded in
>     the module.
>
> STILL OPEN after this sprint (needs the external connection string, a
> Tanish-pasted DB act by the runbook's own rule): the HOSTED dumpdata backup,
> and the hosted `ensure_source_template` apply.

> STATUS: AUTHORED session 70 (2026-08-08, evening), off the deep launch
> readiness audit run the same session (16 agents, 8 dimensions, every
> finding adversarially verified, then re-verified first-hand by the
> caller). Tanish's instruction: "plan sprint for these.. if it needs ANY
> SIGNOFF OR ANYTHING u have it from me already" - the seam sign-off for
> this sprint is GIVEN IN ADVANCE and recorded here; the per-act
> operational gates (who pastes which hosted command, when we deploy)
> still stand, because they are logistics, not permission.
>
> THIS SPRINT SUPERSEDES `docs/SPRINT_QUEUE_2026-08-08.md` S1. It absorbs
> S1's two deliverables (the hosted source template, the build marker on
> /api/health) and adds FOUR items that queue did not know about. Run this
> instead of S1; the rest of that queue (S2..S9) is unchanged and still
> governs. `docs/SPRINT_JULY_CYCLE_PLAN.md` remains the procedure for the
> run itself.

## 0. Why this sprint exists

The audit found six things that either stop the July run dead or leave it
undefendable. Four of them were not in any plan:

  1. NOTHING CAN BE SENT FOR APPROVAL. The server route exists
     (`urls.py:77` -> `views.ApprovalSubmitView`, `approvals.enqueue`) and
     NO screen calls it: `frontend/src/api/client.ts` has `decideApproval`
     and `editApproval` and no submit; the only non-test caller of
     `enqueue` is `seed_dev_data.py:656`. After the July calculation every
     approver's queue is EMPTY. This is the single most likely thing to
     end the launch.
  2. HOSTED CANNOT READ THE CLIENT'S FILE SHAPE. The layout that parses
     Pooja's export is row 6 of the LOCAL sqlite and nothing else. The API
     is read-only (`views.SourceTemplateListView`, a ListAPIView), there is
     no management command, and /admin/ is unreachable on hosted because
     `bootstrap_users` never sets `is_staff` (its own docstring says so).
  3. DOCUMENTS GENERATE WITHOUT ANY APPROVAL. `invoices._split` calls
     `dashboard.PAYABLE_STATUSES = (RECONCILED, CALCULATED)` - it never
     asks whether a human signed. With item 1, the DEFAULT outcome is a
     real payout package carrying zero recorded signatures.
  4. NO PROVEN BACKUP. `pg_dump` is not on this machine (verified: not on
     PATH). The runbook's recipe cannot be run. The free DB self-deletes
     2026-08-19 and the frozen documents live INSIDE it as blobs
     (`settings.CONCORD_DOCUMENT_STORAGE` default 'DB').
  5. NO ERROR IS VISIBLE. `settings.py` declares no LOGGING and no ADMINS;
     an unhandled 500 during the run prints nowhere. Deliberate refusals
     are loud; surprise bugs are silent. The free plan has no shell.
  6. ONE UNGATED WRITE SURFACE. `views.ReconciliationUploadView.post`
     (views.py:303) has no role check - any authenticated user, including
     a VIEWER, can stage an insurer MIS and put records on HOLD. It cannot
     mint money, but the ledger's "last ungated write surface closed at
     s57" claim is wrong.

Plus one thing found while verifying, folded in because it is the same
file and a run-day risk: gunicorn runs with NO `--timeout` in
`render.yaml`, so the 30-second default applies to the closure upload, the
consolidate and the whole calc run.

## 1. Session discipline

- SEAMS: sign-off is PRE-GIVEN by Tanish this session and applies to
  (a) money-behaviour-adjacent code, (c) real data / the live DB. Seam (b)
  STAYS CLOSED - nothing in this sprint sends anything, and no send path is
  built.
- The engine's frozen region is NOT touched. Nothing in this sprint edits
  `engine.py`. A freeze trip means STOP.
- Every slice lands RED -> GREEN with the test named here, and
  `python scripts/preship.py` (FULL, not --fast) must be green before the
  commit. Never `--no-verify`.
- HOSTED acts are DB acts: Tanish pastes the PowerShell block with the
  external `DATABASE_URL` set and removed inside the same block, one act
  per shell. Agent-side HTTP acts run as a real login.
- DO NOT PUSH until slice G. A push auto-deploys and restarts the live
  site; Pooja may be testing on it. One deploy, announced.

## 2. The slices, in the order they must run

### S-0 - PIN TODAY'S TRUTH (write these FIRST, they must go RED)

The sprint's proof is that each of these fails on HEAD and passes after.

- `tests_api_payouts`: the `/api/payouts/` payload carries `can_submit`.
  RED today (key absent).
- `tests_api_s3` (or a new `tests_recon_gate`): an authenticated VIEWER
  POSTing `/api/recon/upload/` gets 403 and NOTHING is staged. RED today
  (it succeeds).
- `tests_hosted_real`: `settings.LOGGING` configures a stderr handler for
  `django.request`. RED today (LOGGING absent).
- new `tests_source_templates`: `source_templates.HYBRID_HEADERS` exists
  and `ensure_source_template --dry-run` reports "no change" against a DB
  already holding that exact map. RED today (module absent).
- `tests_invoices`: a generated batch reports its unapproved member count.
  RED today (not computed).
- frontend vitest `submitLogic.test.ts`: `isSubmittable` is true only for
  a CALCULATED row with no `current_step`. RED today (module absent).

### SLICE A - MAKE FAILURE VISIBLE (do this first; it protects every slice after)

Smallest slice, biggest safety return. About 30 minutes.

1. `backend/concord/settings.py`: add a minimal `LOGGING` dict - a console
   handler on stderr (Render captures stderr), level INFO, wired to
   `django.request` and `core`. No file handlers, no third-party service.
2. BOOT SAFETY, precise and NOT blunt: do NOT flip the local `DEBUG`
   default (local dev depends on it and breaking it mid-week is worse than
   the risk). Instead:
   - if `RENDER_EXTERNAL_HOSTNAME` is set, force `DEBUG = False`
     regardless of the env var, and
   - if `DATABASE_URL` is set and `CONCORD_SECRET_KEY` is absent, raise
     `ImproperlyConfigured` at import - a hosted boot with no key must
     refuse, not silently fall back to the published dev key.
3. `render.yaml` startCommand: add `--timeout 120 --access-logfile -` to
   gunicorn. 120s covers the measured worst case (a ~400 row upload,
   consolidate, or calc run) with headroom; the access log makes "did the
   request even arrive" answerable.
4. RIDER (queue S1's deliverable, absorbed): `/api/health/` returns a build
   marker. Render injects a git-commit env var - VERIFY THE EXACT NAME IN
   THE DASHBOARD before relying on it, and fall back to a value written at
   build time by `scripts/render_build.sh` if it is absent. Every hosted
   act this week ends "which build is live?" and today a 200 proves
   nothing.

EVIDENCE: a deliberate exception raised locally under production-shaped
settings, with the traceback pasted from stderr; the health payload
showing a commit; `render.yaml` diff.

### SLICE B - CLOSE THE UNGATED UPLOAD (item 6)

1. `backend/core/recon.py`: `MIS_UPLOAD_ROLES = (Role.OPERATIONS,
   Role.FINANCE, Role.ADMIN)` + `can_upload_mis(user)` - the SINGLE source,
   peer to `RELEASE_ROLES` / `MAPPING_EDIT_ROLES` already there.
2. `views.ReconciliationUploadView.post`: deny BEFORE any write, 403 with a
   plain reason (mirror `IngestionUploadView`'s wording).
3. `users.permission_matrix`: a `mis_upload` row that CALLS the imported
   gate. Never a redeclared role list.
4. The recon run-list payload gains `can_upload`; the Reconciliation
   screen's import panel mirrors it (hide/disable + the "View only" note),
   exactly the `ledger` `can_edit` pattern. Server stays the enforcement.
5. `CLAUDE.md` role-gate list: add `recon.MIS_UPLOAD_ROLES`.

EVIDENCE: anon 401 / VIEWER 403 with nothing staged / OPERATIONS 201; the
matrix row; preship green.

### SLICE C - SEND FOR APPROVAL (item 1) - THE CRITICAL ONE

The server side is already correct and needs no change: `enqueue` refuses
a HOLD, a terminal record and a double-enqueue, and gates the actor on
`can_act(role, APPROVAL_CHAIN[0])` (so Operations and Admin may submit).
The gap is entirely the surface.

1. SERVER, one addition: the `/api/payouts/` payload carries `can_submit`,
   DERIVED per request by calling `approvals.can_act(user.role,
   APPROVAL_CHAIN[0])`. Never a redeclared role list - this is the same
   pattern as the existing `can_run_calc`.
2. `frontend/src/api/client.ts`: `submitApproval(id)` -> POST
   `/approvals/records/<id>/submit/`.
3. NEW pure module `frontend/src/screens/master-payout/submitLogic.ts`
   (+ `submitLogic.test.ts`), following the house `runLogic.ts` /
   `statusMeta.ts` convention:
   - `isSubmittable(row)`: `status === 'CALCULATED' && !current_step`.
     The payload already carries both fields (`types.ts` PayoutRow:66,69) -
     nothing new is needed from the server.
   - `submitPlan(rows, selectedIds)` -> `{eligible, skipped[]}` with an
     authored reason per skip (held / already in the chain / terminal), so
     the confirm modal states exactly what will and will not happen.
4. `MasterPayout.tsx` - it already has row selection, a bulk bar and a
   bulk-action loop, so this is an addition, not a rebuild:
   - a "Send for approval" bulk action, shown only when `can_submit`;
     other roles get the existing "View only" style note,
   - the confirm modal recipe already used by Run-calculation, listing the
     eligible count AND the skip list (always shown, never hidden),
   - a header SELECT-ALL checkbox. It must select the VISIBLE (filtered)
     rows only, and the label must say so - a select-all that silently
     includes filtered-out rows is a wrong-payout shape.
   - an "n of N" progress counter on the sequential loop. Four approvers
     each waiting at a frozen button for a minute is how a half-approved
     cycle happens.
5. Retrofit the SAME select-all + progress counter into the existing bulk
   bars on `MasterPayout.tsx` and `screens/approvals/Approvals.tsx`. They
   have the identical defect and the four signers hit it on the 12th-13th.
6. Failures stay per-record and reported verbatim; never swallowed. Fix
   the existing "one unreadable paragraph" failure rendering while there.

EVIDENCE: vitest green; a backend test that a FINANCE-only role sees
`can_submit: false` and that a VIEWER POST is 403 with nothing enqueued;
and a browser pass (Django + Vite, headless Chrome, per the recorded
method) showing: select-all, the confirm modal with a skip list, the
progress counter, and the records appearing in Pooja's queue afterwards.
Screenshots pasted.

### SLICE D - THE CLIENT'S LAYOUT BECOMES TRACKED DATA (item 2)

The root cause is not "hosted lacks a row", it is that the map was never
written down. Fix the cause.

1. NEW `backend/core/source_templates.py`: `HYBRID_HEADERS` as tracked
   data - the 23 pairs recovered read-only from local sqlite row 6
   ('Client closure export (hybrid headers)'), verbatim. Carry the
   provenance IN the module: derived during the June test pass from
   `concord testing data june.xlsx` (md5 455ba104337bd797d5261c0db39617b6,
   byte-identical to the file Pooja uploads); the second header block at
   sheet row 311 PROVES column B holds CUSTOMER names while column AA is
   the insurer; `customer_name` is deliberately UNMAPPED (PII, OQ-9); the
   `net_premium` header carries a leading non-breaking space that the
   parser's own `.strip()` normalises away.
2. NEW command `ensure_source_template`: DRY-RUN DEFAULT. Create-by-name;
   additive key merge; a CHANGED existing key REFUSES unless `--update-map`
   is passed and prints before -> after per key. Audited. Never a silent
   repoint - a template quietly pointing at the wrong column mis-prices a
   whole book.
3. LOCAL PROOF FIRST: run it against local sqlite and show "no change,
   identical to the existing row". That no-op IS the proof the tracked copy
   is faithful to the one that actually worked.
4. HOSTED act (after slice G's deploy): dry-run, then `--apply`, then diff
   the hosted map against local key by key and paste it.

RISK NAMED: if July's book has a different shape from June's, this map is
wrong. Sniff the real headers the hour the file lands (queue S5 already
says this) and use `--update-map` re-derived from the real file. Do not
assume June's shape survives.

### SLICE E - UNAPPROVED MONEY BECOMES VISIBLE (item 3)

DECIDED 2026-08-08 (Tanish, same session, verbatim "For item one, yes, we
flag it"): build the WARN + RECORD shape below. Do NOT refuse this cycle.

THE SHAPE (warn + record, do NOT refuse this cycle):
1. `invoices.py`: compute `unapproved_members` for a batch - payable
   members whose `status != APPROVED` - in the same Python pass that foots
   the totals.
2. Surface it LOUDLY: an amber marker on the Invoices screen row and
   drawer, a printed line in BOTH documents, and the count recorded on the
   `invoice_generated` audit row. The figure itself does not change.
3. One module constant `REQUIRE_APPROVAL_TO_GENERATE = False`. Flipping it
   to True turns the marker into a LOUD 400 naming the blocking records -
   a one-line change once the chain is proven, planned for after the 15th.

WHY NOT A HARD REFUSAL NOW: if the chain stalls at 95% on Thursday the
13th, a hard gate blocks the entire payout package and there is no way
around it in the window. A loud, audited marker keeps the package
producible AND makes the gap undeniable. Nothing is dispatched either way
(seam (b)), so the exposure of the softer choice is a governance gap on an
internal artifact, not a wrong payment.

### SLICE F - A BACKUP THAT HAS ACTUALLY BEEN RESTORED (item 4)

No new application code. A procedure, executed once, proven.

1. `manage.py dumpdata` over the external `DATABASE_URL`, excluding
   `contenttypes`, `auth.permission` and `sessions` (a fresh DB recreates
   the first two; including them makes the file fail to load back).
2. RESTORE IT ONCE into a scratch local database and compare per-model row
   counts against the source. A dump nobody has restored is not a backup.
3. Store the file OFF the Render host.
4. Record in `HOSTED_REAL_RUNBOOK.md` act 0 that `pg_dump` is NOT the path
   on this machine, and that this is. Re-run the dump after EACH
   figure-producing step (queue S2 already says this).

NOTE WORTH STATING: `CONCORD_DOCUMENT_STORAGE` defaults to 'DB', so the
frozen payout advices and partner MIS files are blobs inside the database.
The dump therefore captures them - and losing the DB loses them too.

### SLICE G - PRESHIP, COMMIT, ONE DEPLOY, THEN THE HOSTED ACTS

1. FULL `python scripts/preship.py` green, summary pasted.
2. Commit through the hook.
3. Announce, then push once. Verify from the dashboard build log AND from
   the new health build marker that the new build is serving.
4. Hosted acts in order, each with output pasted: `ensure_source_template`
   dry-run -> apply -> hosted/local map diff; the ten June aliases re-applied
   over HTTP with each target RE-DERIVED ON HOSTED and the pair table shown
   for Tanish's go (skip any name with zero or more than one candidate);
   the dumpdata backup + its restore proof.

The June aliases live in `client_data/june-aliases-applied-2026-08-07.txt`
(untracked - it carries partner identities). This is queue S1's third
bullet and stays exactly as that doc specifies.

## 3. The two decisions - BOTH ANSWERED 2026-08-08, same session

1. SLICE E SHAPE - ANSWERED: **flag it**. Tanish, verbatim: "For item one,
   yes, we flag it." So slice E builds the warn + record shape:
   `REQUIRE_APPROVAL_TO_GENERATE = False`, a loud amber marker on the
   Invoices screen and in BOTH documents, and the unapproved count recorded
   on the audit row. The hard refusal is a one-line flip queued for after
   the 15th - do NOT build it now.
2. THE DEPLOY WINDOW - ANSWERED: **deploy as soon as the code slices are
   done**. Tanish, verbatim: "we can do it as soon as we are done with the
   code fixes because she won't be testing it right now." So slice G runs
   immediately after slice E in the same session; no waiting for a window,
   no separate announcement needed. STILL REQUIRED, and not waived by this:
   the full preship green, the commit through the hook, and the post-deploy
   verification that the NEW build is serving (dashboard build log AND the
   slice-A health build marker - a 200 alone proves nothing).

Everything else in this sprint is covered by the blanket sign-off recorded
at the top. NOTHING IS LEFT WAITING ON TANISH - the executor chat can run
A through G end to end.

## 4. Explicitly OUT of scope

- Any engine edit. The frozen region is untouched, full stop.
- Any send/dispatch path (seam (b) does not exist on purpose).
- A background job runner for the calc run. The `--timeout 120` in slice A
  is the deadline-appropriate fix; a job queue is new infrastructure on the
  critical path four days out. Queue it for after the 15th.
- Bulk generate for payout documents (roughly 40 partners, three clicks
  each). Annoying, not blocking. After the 15th.
- A password-reset screen, E7 release, PDF export, the wrong-month API
  default, and everything already listed in
  `docs/SPRINT_QUEUE_2026-08-08.md` section 3.

## 5. Order, and where to stop if time runs out

    A (30 min) -> C (the critical one) -> D -> F -> B -> E -> G

If the session runs out of room: **A and C decide whether the 13th
happens.** D cannot slip past the hour the July file lands. B, E and F can
each slip a day - but F must land before any real figure is calculated
(queue S7, Tue/Wed), and that is a hard rule already written down.

## 6. Wrap requirements

WORKLOG session entry naming what landed and what did not; this brief
stamped with its execution status; `docs/SPRINT_QUEUE_2026-08-08.md` S1
marked SUPERSEDED by this sprint; `CLAUDE.md` updated for the new role
gate, the new module and the new command; full preship green; commit
through the hook. The hosted acts get their own evidence block - a hosted
act with no pasted output did not happen.
