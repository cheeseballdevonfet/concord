# Sprint plan - Master-data onboarding (the resolve-and-recheck loop)

STATUS: DONE - executed 2026-08-02 (session 59). All four tasks landed
RED->GREEN incl. 1b (the create-insurer route, per this brief's
recommendation; the DR-1b "no write route" pin in tests_u4_slices was
updated in the same change to assert the sharpened invariant - VIEWER 403,
nothing written). 967 django tests green, full preship 5/5, engine.py
zero-line diff, no migration. A 38-agent adversarial review confirmed 6
low-severity findings, all fixed in-session (the substantive one:
_sig_money paise-normalised content sigs - a sub-paise parse artifact no
longer stages a phantom conflict, and revalidate idempotency holds; real
one-paise differences still HELD). See the WORKLOG s59 entry - the live
truth. The SCREEN remains deliberately unbuilt (Tanish's A-vs-B call
below); loading the real 49 partners / ~30 insurers remains a separate
seam-(c) step.

PLANNING doc (executor brief). Written 2026-08-02 (session 58) off the s57
hosted-demo diagnosis (`docs/UPLOAD_DIAGNOSIS_2026-07-30.md` section 5 item 4:
"Every prescribed fix has no route"). One sprint per chat; this WAS the
brief for that chat.

## 0. Drift stamp + first step (a plan is a CLAIM until re-verified)

Every file:line below was read first-hand on 2026-08-02 at HEAD `9498a3a`.
Code moves. FIRST executor step, before anything else:

```
git log --oneline -3
python scripts/preship.py --fast
```

Then re-open each cited symbol and confirm it still says what section 3 claims.
If any anchor has moved, fix this brief before building against it.

## The one-line goal

When an upload holds rows because the masters do not recognise a name, give
Operations a way to RESOLVE that name and RE-CHECK the batch in place - without
re-uploading, without a developer, and without ever inventing a value that
picks a rate.

## Why this sprint, and why now

s57 proved the hosted demo refuses every row of the client's real book, and
that the refusal is CORRECT (NO SILENT WRONG PAYOUT working as designed). With
the file's own names simulated into the masters, **343 of 384 rows (89%) go
VALID with zero layout change** - so the masters are the whole story.

The gap this sprint closes: the held-row reason literally instructs the user to
"add it to the insurer master or an alias, then re-ingest", and **none of those
three things has a route**. The prescribed fix is unreachable from the product.

Timing argument: the upload-result mail (SCHEDULED Monday 2026-08-03) asks for
the three partner money fields. If those answers arrive before this sprint
lands, they cannot be acted on - there is no partner-create route. Build this
first and the reply converts to onboarded partners the same day.

## The seam boundary (READ FIRST - this is what keeps the sprint no-seam)

- **(a) BLESSED CALC LOGIC - not touched.** Nothing here computes money.
  `engine.py` must be byte-identical and must NOT be imported by any file this
  sprint adds. Assert it with a no-engine-import test, the pattern already used
  by `tests_ledger` / `tests_reports` / `tests_vendor_sync`.
  The one live danger: `Partner.partner_type` SELECTS THE RATE GRID. Creating a
  partner without it, or defaulting it, is a wrong rate. See task 2.
- **(b) EXTERNAL SENDS - not touched.** No dispatch, no notification to any
  partner. An `ingestion.notifications.emit` STAGED row is fine (existing
  behaviour); nothing leaves the platform.
- **(c) REAL COMMISSION DATA - not touched.** Build and test against synthetic
  fixtures only. Do NOT load the client workbooks, and do NOT seed real partner
  or insurer names. Loading the real 49 is a SEPARATE seam-(c) step, after this.

## Ground truth (read before building - all verified 2026-08-02)

| Fact | Where |
|---|---|
| `InsurerAlias` model exists (insurer FK, raw_name, normalized_key) | `models.py:1321` |
| `PartnerAlias` model exists | `models.py:1341` |
| `IngestionRow` retains `raw` (JSON, all source cells), `insurer_raw`, `partner_raw` + every parsed field | `models.py:1439`, `:1450`, `:1457`, `:1458` |
| `IngestionRowStatus` choice set | `models.py:106` |
| `resolve_insurer(raw)` - canonical key, then aliases, NEVER auto-creates | `ingestion.py:90` |
| `resolve_partner_detail(raw)` - the SINGLE SOURCE of name-resolution semantics (vendor_sync imports it) | `ingestion.py:117` |
| `unresolved_masters(batch)` - the server-side rollup, partitions HELD rows exactly (s57) | `ingestion.py:577` |
| `consolidate_batch(batch, actor)` | `ingestion.py:626` |
| `CLOSURE_ROLES` (Operations/Finance/Admin) gates upload AND consolidate (s57) | `ingestion.py` |
| `PARTNER_EDIT_ROLES` (Operations/Finance/Admin) + `can_edit_partners` | `partners.py:23`, `:28` |
| `REQUIRED_FOR_CREATE = ('partner_type', 'gst_registered', 'tds_basis')` | `vendor_sync.py:105` |
| `PartnerAliasView` - the POST-alias precedent to mirror (audited, GAP-S2f collision = LOUD 400) | `views.py:1277` |
| `InsurerListView` - read-only, "No write route exists ON PURPOSE" | `views.py:455` |
| `PartnerListView` / `PartnerDetailView` - GET only | `views.py:1221`, `:1241` |
| `IngestionBatchDetailView` - where `unresolved` is already surfaced | `views.py:124` |

**Two design precedents this sprint must honour, not re-litigate:**

1. `InsurerListView` says a write route is deliberately absent because "an
   UNKNOWN insurer is HELD (surfaced), never auto-created from a picker". This
   sprint does NOT overturn that. Auto-creation from a picker stays banned. What
   is added is a HUMAN, AUDITED decision: map spelling X to *this existing*
   insurer. Creating a brand-new insurer is task 1b and is separately gated.
2. `resolve_partner_detail` is the single source of name-resolution semantics.
   Re-validation MUST call it, never re-implement matching.

## Backend tasks (buildable NOW - no mockup needed for the data layer)

Do them in order. Each is RED->GREEN.

### 1. Insurer alias write route

`POST /api/insurers/<pk>/alias/` `{raw_name}` -> create an `InsurerAlias`.
Mirror `PartnerAliasView` exactly: role-gated, audited, and a collision (the
spelling already resolves to a canonical insurer or an existing alias) is a
LOUD 400, never a silent no-op.

Gate: add `INSURER_EDIT_ROLES` as a single source next to the insurer service
(Operations/Finance/Admin, matching `PARTNER_EDIT_ROLES` - alias mapping is the
same class of act). Add the derived row to `users.permission_matrix`, importing
the gate, never redeclaring it.

**1b (decide before building):** a create-new-insurer route. Lower risk than a
partner (a new insurer with no grid rows fails safe to a rate HOLD), but it
overturns a documented "on purpose" absence. RECOMMENDATION: include it, gated
the same way and audited, because the client's book carried ~30 spellings and
some are genuinely new insurers, not aliases. If the executor disagrees after
reading `views.py:455`, ship task 1 alone and log 1b - do not silently skip it.

### 2. Partner create route

`POST /api/partners/` -> create a `Partner`.

**The whole point of this task is the refusal.** `partner_type`,
`gst_registered` and `tds_basis` are MANDATORY inputs; a request missing any of
them is a LOUD 400 naming the missing field(s). Import
`vendor_sync.REQUIRED_FOR_CREATE` as the single source - do not redeclare the
tuple. No defaults. No inference from the name. `partner_type` picks the rate
grid, so a guess here is a wrong payout for every policy that partner ever
writes.

Gate: `partners.PARTNER_EDIT_ROLES` (already exists). Audited. Reuse
`normalize.normalize_name` for `normalized_key` and reject a collision with an
existing canonical name or alias LOUDLY.

### 3. Staged-batch re-validate

`POST /api/ingestion/batches/<pk>/revalidate/` -> re-run resolution over the
batch's existing rows and return the refreshed counts + `unresolved`.

Feasible with no re-upload because `IngestionRow` keeps `raw`, `insurer_raw`,
`partner_raw` and every parsed field. Re-run ONLY the resolution/classification
step (`resolve_insurer` / `resolve_partner_detail` and whatever `_classify_row`
sets) - do NOT re-parse the workbook and do NOT re-derive parsed values.

Constraints:
- Gate on `CLOSURE_ROLES` (same as upload/consolidate - it changes what is
  about to become Policy rows).
- Refuse a CONSOLIDATED batch LOUDLY (400). Re-validating after promotion would
  desynchronise rows from the Policies they became.
- Idempotent: running it twice with no master change is a no-op.
- Audited: one row recording batch, actor, and the before->after status counts.
- ERROR rows (bad product, blank policy_no) must NOT silently become VALID -
  re-validation resolves NAMES; it does not repair broken source data.

### 4. Full-chain propagation (CLAUDE.md rule - do not skip)

- `users.permission_matrix`: derived rows for the new gates, importing them.
- New audit actions -> `audit.py` SCOPE docstring + `types.ts AuditAction` +
  `auditActionMeta` + its coverage test (typecheck proves the Record is total).
- If `IngestionBatchDetailView`'s payload shape changes, update `types.ts`.

## The screen (NOT this sprint)

Backend-only by design - it keeps the sprint unblocked while the UI route is
still undecided. Two options, Tanish's call, deliberately deferred:

- **(A) Extend Business Closure.** The `unresolved` rollup already renders
  there (s57), so the resolve action sits next to the problem. Assembled from
  existing production components = the LEGO rule, no mockup round.
- **(B) A dedicated onboarding screen** under the Mockup-Spec-Protocol
  (`docs/MOCKUP_SPEC_PROTOCOL.md`) - richer, but adds a spec + design + sign-off
  round trip.

Recommendation: (A) first. It is the smallest thing that makes the loop usable.

## Out of scope (later / seam-gated)

- Loading the real 49 partners / ~30 insurers - **seam (c)**, a separate step
  needing Tanish's sign-off and the mail's answers.
- Bulk import of a partner list (one-at-a-time first; bulk once the shape of
  the real data is known).
- The `Health-Travel` / `Health-PA` segment question - a RATE decision, asked in
  the Monday mail, not a mapping fix.
- E8 upload format contract - parked by Tanish (WORKLOG section 5).
- Any grid work. The bless is a separate, finance-gated sprint.

## DoD

```
[ ] tests RED before GREEN for each of tasks 1-3 (paste the RED)
[ ] a no-engine-import test on every new/changed module
[ ] role-gate tests: anon + VIEWER refused with nothing written; the
    permitted roles succeed (the s57 lesson - the old fixture staged as
    VIEWER and PASSED, which WAS the hole)
[ ] the create-refusal test: each of the three required fields missing,
    individually, is a LOUD 400 naming it - and NO Partner row is written
[ ] re-validate: idempotent; refuses a CONSOLIDATED batch; ERROR rows stay
    ERROR; an end-to-end test that adds an alias then re-validates and
    watches HELD rows become VALID
[ ] makemigrations --check clean
[ ] full python scripts/preship.py exit 0 - paste the summary
[ ] git diff contains NO engine.py change
[ ] WORKLOG session entry + this doc stamped with the outcome
```
