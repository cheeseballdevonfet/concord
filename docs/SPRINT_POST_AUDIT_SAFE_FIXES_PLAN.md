# SPRINT: POST-AUDIT SAFE FIXES (Track 2 executor brief)

> **DONE 2026-08-11 (session 87).** All seven slices landed RED->GREEN and
> committed individually (d88ddea / c4095b9 / 8e1dc83 / 62d5bb7 / ec8fa82 /
> 8980496 + the docs commit); full suite 1393 OK, engine byte-identical,
> no seam touched. The three surfaced decisions were ANSWERED the same day
> (WORKLOG s87 follow-on) and all three confirmed what shipped, so no code
> changed: the EDIT bound stands (Rs 1 crore magnitude, sign unbounded for
> clawbacks), the User admin stays writable as the emergency route, and the
> shared notification feed stays platform-wide by design.
> Track 2b (audit-gate checks / _split_gst docstring / hosted row locks)
> remains a follow-on chat. Details: WORKLOG s87. HISTORICAL now.

> **Authored 2026-08-11 (session 85) at Tanish's instruction.** The system
> audit is complete (`docs/audit-2026-08/`, second pass done, nothing
> overturned). The post-audit plan is `docs/POST_AUDIT_ACTION_PLAN.md`;
> this brief is its **Track 2** - the fixes that need NO client answer and
> NO sign-off because none of them touches the money engine, moves a rupee,
> or writes real data. Tanish approved this order and asked for this sprint
> to run in a fresh chat.
>
> **This brief enumerates the ONLY changes permitted.** Anything not listed
> here - especially anything in Track 3 (money-logic, June-dated grids, the
> zero-rate rule, motor) - STOP and say so. Those are gated and are NOT this
> sprint.

---

## 0. Read first (a fresh chat has no memory of any of this)

Read in this order before touching anything:
1. `docs/WORKLOG.md` - newest 3-4 session entries only (it is long).
2. `CLAUDE.md` - seams, rules, environment, the full-chain-propagation list.
3. `DEFINITION_OF_DONE.md` - the 5-step evidence protocol.
4. `docs/POST_AUDIT_ACTION_PLAN.md` - where this sprint sits.
5. This file.

For each finding cited below, the full evidence is one command away:
`python scripts/audit_log.py --report` (or grep the id in
`docs/audit-2026-08/FINDINGS.jsonl`). The plain-English version of every
finding is the local page at `C:/Users/tanix/concord-audit-report/`.

---

## 1. Session discipline (non-negotiable)

- **Seams - do NOT touch without a fresh recorded sign-off:**
  (a) **blessed calc logic** - `backend/core/engine.py`'s frozen compute
  region. NONE of these slices edits it. If a fix seems to need an engine
  change, it is Track 3, not this sprint - STOP.
  (b) **external sends** - nothing is dispatched here.
  (c) **real commission data** - every test is on SYNTHETIC fixtures; no
  real-DB write, no `--apply`, no data load.
- **Evidence over memory:** every "done/fixed/passes" claim needs pasted
  command output produced AFTER the last edit. A claim without evidence is a
  rule violation.
- **RED -> GREEN for every behaviour change:** write the failing test FIRST
  (show it red), make the fix, show it green. A fix with no test that fails
  without it did not happen.
- **ASCII only** in authored files (preship enforces a shrink-only baseline).
- **Large-file edit rule (IN FORCE):** any authored file over 1000 lines is
  edited by SCRIPT, never the interactive Edit tool; after each such edit
  verify brace/paren balance + 0 NUL bytes + md5, and syntax-check edits near
  EOF. The files this sprint touches and their sizes (re-count, do not trust
  these):
  - `backend/core/models.py` ~3015 lines -> SCRIPT edit (Slice 1)
  - `backend/core/views.py` ~2051 lines -> SCRIPT edit (Slice 5)
  - `backend/core/invoices.py` ~1166 lines -> SCRIPT edit if touched (Slice 6)
  - `admin.py` ~384, `approvals.py` ~541, `reports.py` ~680,
    `ingestion.py` ~935 -> interactive Edit is fine.
- **Gates:** `python scripts/preship.py` (full) after every edit batch;
  `.venv\Scripts\python backend\manage.py test core -v 2` (or the behavior
  gate) is the suite. Commit through the pre-commit hook, never `--no-verify`.
- **One sprint per chat, with STOP POINTS.** These slices are independent.
  Do them in order, commit after each (or a small group). **If the chat gets
  long, STOP after Slice 5** - Slices 6-7 and the optional items become a
  clean follow-on. Never rush a batch to "finish the list".

---

## 2. What this sprint must NOT do

- No engine edit, no rate change, no motor activation, no June-dated grid/
  slab load - all Track 3.
- No `--apply`, no real-DB write, no hosted connection, no send.
- No change to the notification feed's SHARED read-model (see Slice 5 - it is
  documented design, not a bug).
- No "while I'm here" money-logic tweak. If it moves a rupee or changes what
  prices, it is out of scope.

---

## 3. The slices (in order)

Each slice: the finding, where it lives, what is wrong, the fix, the gotchas,
and the proof. Commit each slice (or Slices 2+3 together) once green.

### SLICE 1 - Close the audit-trail tamper hole  (AUD-2ND-007)

- **Where:** `backend/core/models.py`, `class AuditLog` (~line 1382) and its
  `class Meta` (~1403). SCRIPT edit (file > 1000 lines).
- **What is wrong:** the append-only guard lives on the public manager
  (`objects = AuditLogQuerySet.as_manager()`), whose queryset raises on
  `update`/`delete`/`bulk_update`. But `AuditLog._base_manager` is a plain
  vanilla `Manager` with NO overrides, so
  `AuditLog._base_manager.filter(pk=...).update(...)` and `.delete()` edit
  and delete append-only rows - pure Python ORM, no raw SQL, one line, any
  developer. (Observed in the audit on a byte-copy: count 1924 -> 1923.)
- **The fix:** add `base_manager_name = 'objects'` to `AuditLog.Meta`. That
  makes Django resolve `_base_manager` to the guarded manager, so its
  queryset's `update`/`delete`/`bulk_update` overrides fire on that path too.
- **Gotchas:**
  - A `pre_save`/`pre_delete` SIGNAL alone does NOT fix this: `QuerySet.update()`
    bypasses signals entirely. `base_manager_name` is the correct fix.
  - `_base_manager` is used internally by Django for related-object fetches
    and some cascades. AuditLog's `actor` FK is `on_delete=PROTECT` and the
    table is append-only, so nothing should cascade-delete these rows - but
    you MUST run the FULL suite (all ~1360 tests) to confirm nothing internal
    relied on `_base_manager` mutating. Django's own guidance is that a base
    manager should not FILTER rows; the guarded manager does not filter (it
    only overrides writes), so this is compatible.
- **Proof (RED -> GREEN):** add a test in `tests_api_audit.py` (or a new
  `tests_audit_append_only.py`) that asserts
  `AuditLog._base_manager.filter(pk=x).update(action='X')` raises `TypeError`
  and `._base_manager.filter(pk=x).delete()` raises, and that the row/count
  is unchanged. It must FAIL before the Meta change and PASS after. Then run
  the full suite.

### SLICE 2 - Sanity-guard manual payout edits  (AUD-E4-002)

- **Where:** `backend/core/approvals.py` - `_validate_money_shape` (~160),
  `_coerce_edit` (~175), the EDIT branch of `decide` (~232+). Interactive
  edit OK.
- **What is wrong:** an approval EDIT (the audited maker-checker money
  override) only re-runs the PRESENCE invariant (fields non-null). It does
  NO value sanity, so a negative `net_payable` (-99999) and an absurd gross
  (99999999.99) both persist and flow straight into the batch and documents.
- **The fix:** add a value-sanity check on the money fields in the EDIT path.
  At minimum: reject non-finite values (NaN/Inf) and enforce a sane MAGNITUDE
  ceiling; keep percentage fields (`tds_pct`) within 0..100.
- **Gotcha / decide first:** do NOT blanket-reject negative `net_payable` -
  a recovery/clawback can legitimately be negative (the Recovery report
  exists). So bound MAGNITUDE and finiteness, not sign, unless you first
  confirm with Tanish that negatives are never valid. State the bound you
  choose in the test and the commit message.
- **Proof (RED -> GREEN):** a `tests_approvals.py` case that an EDIT with a
  non-finite / absurd-magnitude value is REFUSED (400 / raises), nothing
  persists, and a normal EDIT still succeeds. Red before, green after.

### SLICE 3 - Gitignore the DB connection-string file  (AUD-F3-002)

- **Where:** `.gitignore` (repo root). Trivial edit.
- **What is wrong:** the connection-string file class (`concord_db_url.txt`)
  has no gitignore belt, though the s71 in-tree-credential lesson was applied
  to other sensitive files. The imminent hosted work re-needs that exact file.
- **The fix:** add `concord_db_url.txt` (and any obvious sibling, e.g.
  `*db_url*.txt`, a `concord-backups/` guard if not already covered) to
  `.gitignore`.
- **Proof:** `git check-ignore concord_db_url.txt` prints the path (exit 0);
  `git status` shows the file would be ignored. Confirm no such file is
  currently tracked (`git ls-files | grep -i db_url` is empty).

### SLICE 4 - Lock the admin back-door for money/state models  (AUD-E2-001, AUD-B7-001)

- **Where:** `backend/core/admin.py` (~384 lines, interactive OK).
- **What is wrong:** the built-in Django admin can add/change/delete the
  CommissionRecord money row, PayoutBatch/Invoice totals, Partner `tds_basis`,
  Policy, RateGrid, and ReconciliationItem `hold_state` (a hold RELEASE
  bypassing the release gate) with NO audit row and NO app-role check. Today
  there are 0 staff accounts, so it is a latent surface - but the whole money
  snapshot is hand-editable if a staff account is ever created.
- **The fix:** make the money/state models VIEW-ONLY in admin, reusing the
  idiom ALREADY IN THIS FILE (`ReadOnlyGridAdmin` and the
  `has_add_permission`/`has_change_permission`/`has_delete_permission` ->
  `False` pattern; `AuditLog`, `SourceTemplate`, `IngestionBatch`, `Approval`
  are already locked this way). Apply it to at least: `CommissionRecord`,
  `PayoutBatch`, `Invoice`, `Partner`, `Policy`, `RateGrid`, and confirm
  `ReconciliationItem` change is blocked. Keep `CalcConfig` as-is (it is
  audited). The intended write paths are the gated app services
  (`insurers`/`partners`/`config`/`grids`/`approvals`), not admin.
- **Decide first:** the `User` admin (role/password) is flagged too, but
  `UserAdmin` is also how an emergency admin would be bootstrapped and
  `bootstrap_users` handles real accounts. Note this to Tanish and either
  leave User as-is or restrict role/password editing - his call, not a
  silent change.
- **Proof (RED -> GREEN):** a test that a superuser request to change a
  `CommissionRecord` (and one PayoutBatch/Invoice) via the ModelAdmin is
  denied (`has_change_permission`/`has_delete_permission` False). Red before,
  green after. Watch for existing admin tests that may assume writability.

### SLICE 5 - Gate the vendor-import endpoint (and CONFIRM, do not change, the shared feed)  (AUD-E3-002)

- **Two parts - one is a fix, one is a design confirmation:**
- **(a) FIX - vendor import gate.** `backend/core/views.py`,
  `VendorSyncImportView` (~1873). SCRIPT edit (file > 1000 lines). Today any
  authenticated role can stage unbounded vendor batches (staging only, the
  Partner master is untouched, so low-risk - but ungated). Add a role gate
  consistent with the other write endpoints (e.g. Operations/Finance/Admin,
  or the vendor-commit role set). Mirror the gate the way the other views do
  (server-enforced; the commit endpoint is already gated). Proof: a VIEWER/
  anon import returns 403 and stages nothing; an allowed role still stages.
  RED -> GREEN in `tests_vendor_sync.py`.
- **(b) NOT a bug - the shared notification feed.** The audit noted that
  "mark all read" clears everyone's unread count. But the Notification model
  DOCUMENTS this on purpose (`models.py` ~2571: `read_at` is "a platform-
  level acknowledgement (not per-user - the ops team shares one feed)").
  Making it per-user would be a NEW FEATURE (per-user read tracking), not a
  safe fix. **Do NOT silently change it.** Note it to Tanish as a design
  decision to confirm; if he wants per-user feeds, that is its own scoped
  piece, not this sprint.

### SLICE 6 - Plain-language the held-row labels on client-facing surfaces  (AUD-D1-004)

- **Where:** `backend/core/reports.py` (~680, interactive OK) and
  `backend/core/invoices.py` (~1166, SCRIPT edit) - wherever a stored
  `hold_reason` is rendered into the Pending Payout report cell and the
  Partner-MIS held-row payload.
- **What is wrong:** stored hold reasons print internal enum tokens verbatim
  onto report/document surfaces (e.g. `partner_type=TYPE_1`, `product=HEALTH`,
  and a bracketed `[VERSION]`/`[DIMENSION]` category prefix). The exported
  xlsx artifacts are clean today, but the on-screen/report surfaces are not.
- **The fix:** map the tokens to plain words at the PRESENTATION layer only
  (e.g. `TYPE_1` -> "Regular", `HEALTH` -> "Health", strip or humanise the
  bracketed category prefix). Do NOT change what is STORED (the stored reason
  is the source of truth) and do NOT touch the engine - this is display only.
- **Gotcha:** keep it a pure presentation map; the audit confirmed NOTHING
  parses the bracket prefix downstream (AUD-2ND-004), so humanising it is safe.
- **Proof (RED -> GREEN):** a `tests_reports.py` / `tests_invoices.py` case
  that a held row's rendered reason contains the plain words and no raw
  `TYPE_1`/`[VERSION]` token. Red before, green after.

### SLICE 7 - Harden the file reader against ambiguous numbers/dates  (AUD-E1-003)

- **Where:** `backend/core/ingestion.py` (~935, interactive OK) -
  `parse_decimal` and `parse_date` (~85-86, ~160-204).
- **What is wrong:** these coerce ambiguous source text into a wrong-magnitude
  or wrong-date VALID row with no ERROR: `'NaN'` passes the required-field
  check as a quiet NaN; a European decimal comma (`'1,50'`) reads 100x; dates
  are day-first only (a US-format date is silently misread). No such input
  exists in the real files today (they are day-first Indian-format), so this
  is robustness, not a live bug - but close it.
- **The fix:** `parse_decimal` should reject non-finite (NaN/Inf) and refuse
  (route to ERROR/HOLD) genuinely ambiguous separators rather than guessing;
  `parse_date` should reject/flag a value that is not the expected day-first
  format rather than silently coercing. Fail LOUD -> ERROR row, never a
  guessed number (this is the "no silent wrong number" rule at the front door).
- **Proof (RED -> GREEN):** `tests_ingestion.py` cases that `'NaN'`, a
  European-comma value, and an out-of-format date each produce an ERROR row
  (not a VALID coerced one), while normal Indian-format values still parse.
  Red before, green after.

---

## 4. Optional follow-on (Track 2b) - ALL THREE DONE s93 (2026-08-12)

All three landed in their own session, RED->GREEN, engine byte-identical.
See `docs/POST_AUDIT_ACTION_PLAN.md` Track 2 "nice to have" for what each
turned out to be - two of the three were bigger than this list implies:
AUD-D1-005 was a wrong ROUNDING MODE, not a wrong docstring, and AUD-E5-003
was a stale-read that reproduced with no concurrency at all.

Lower priority; do NOT let these bloat this sprint:
- **AUD-A1-002** - the "audit gate" (`scripts/audit.py`) holds zero checks,
  so it can never go red. Wire real bug-class checks into it.
- **AUD-D1-005** - `_split_gst` rounds half-even against a half-up docstring
  (the sum is already exact; attribution only). Align the code/docstring.
- **AUD-E5-003** - the clobber-guard row lock is a no-op on local SQLite and
  `approvals.decide` has no row lock; only matters under concurrent HOSTED
  (Postgres) multi-user. Add a lock for that future.

---

## 5. End-of-sprint checklist

```
[ ] Each slice: RED -> GREEN test shown, committed after green
[ ] python scripts/preship.py (full) exit 0 - summary pasted
[ ] Full suite green (~1360 tests) - especially after Slice 1 (models.py)
[ ] No seam touched: engine byte-identical (freeze PASS), nothing sent,
    no real-DB write, no --apply
[ ] Large-file edits (models.py / views.py / invoices.py) done by SCRIPT,
    brace/NUL/md5 verified
[ ] Decisions surfaced to Tanish, not silently made: EDIT negative-vs-
    magnitude bound (Slice 2), User admin lockdown (Slice 4), the shared
    notification feed (Slice 5b)
[ ] WORKLOG.md session entry appended (slices done, tests added, seams
    untouched)
[ ] docs/POST_AUDIT_ACTION_PLAN.md Track 2 boxes ticked for what landed
[ ] Commit through the pre-commit hook (never --no-verify)
```

---

## 6. The one-line standard

> Every slice changes behaviour, so every slice ships with a test that fails
> without it. No test, no fix.
