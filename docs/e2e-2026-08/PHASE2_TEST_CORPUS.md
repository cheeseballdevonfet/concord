# E2E Phase 2 - the whole test corpus, run and logged

Run 2026-08-13 (s98). Machine log: `RUN_LOG.jsonl` (phase `2` records).

## The corpus is being run against the code that is actually deployed

This is the part that is usually assumed. It was checked:

```
GET /api/health/  ->  {"status":"ok","app":"concord",
                       "build":"0e9c79265740671d772d95c690abbc16f215cc5e"}

local HEAD                                b9d4cd2f3fdf9b8e...
git diff --stat 0e9c792 HEAD -- backend frontend
   (empty)
```

The two commits differ only in `scripts/parity_check.py` and documents. **No
backend or frontend source changed**, so the suite below exercises byte-for-
byte the code answering on hosted. Had that diff been non-empty, every result
in this file would describe a build nobody is running.

## Results

| Gate | Command | Result | Time |
|------|---------|--------|------|
| Backend suite | `manage.py test core -v 2` | **1600 passed**, 0 failed, 0 errors, **0 skipped**, 0 expected-failures | 36.0 s |
| Frontend suite | `npm test -- --run` | **206 passed** across 16 files | 1.7 s |
| Type check | `npx tsc --noEmit` | **exit 0** | 10 s |
| Lint | `npx eslint .` | **exit 0** | 26 s |
| Engine freeze | `scripts/freeze_region.py` | **md5 HELD** (lines 75-364, 290 lines) | - |
| Findings log | `scripts/audit_log.py --validate` | **128 records, 0 violations** | - |
| Bug-class audit | `scripts/audit.py` | **10 checks, 0 failed, 0 warnings** | - |
| Full preship | `scripts/preship.py` | **6 checks, 0 failed** | 48 s |

**0 skipped and 0 expected-failures matters.** A suite can report a healthy
total while quietly not running the awkward cases; this one has no such
hiding place - all 1600 executed and asserted.

## What those 1600 tests actually cover

A total is a number; the distribution is the information. 54 test modules,
heaviest first:

| Module | Tests | What it holds |
|--------|-------|---------------|
| `tests_invoices` | 112 | the payout index, drawer, documents, generate/stage, drift |
| `tests_rate_resolver` | 85 | the dimensional resolver - every hold category |
| `tests_vendor_sync` | 82 | partner-master import and commit gating |
| `tests_master_onboarding` | 71 | partner creation, aliases, in-house refusal |
| `tests_ingestion` | 64 | the front door: staging, validation, consolidation |
| `tests_hosted_real` | 56 | boot safety, settings guards, DATABASE_URL refusals |
| `tests_source_templates` | 54 | column maps for each client file shape |
| `tests_approvals` | 52 | the four-step chain, same-actor guard, edits |
| `tests_ledger` | 50 | payment / TDS / GST deposit state |
| `tests_grid_loader` | 45 | reading the blessed grid workbooks |
| `tests_payout_holds` | 41 | renewal hold, 50/50 |
| `tests_grid_membership` | 40 | name -> token maps (the SME aliases live here) |
| `tests_recon` | 39 | matching, mismatch, not-found, hold opening |
| `tests_engine` | 34 | the frozen compute region |
| `tests_zero_sweep` | 31 | the unexplained-zero predicate |
| `tests_partner_payability` | 31 | PAY-7 |
| `tests_calc_runs` | 27 | the only production run site, incl. PAY-3 routing |
| ... 37 more modules | | |

## The bug-class audit, in detail

`scripts/audit.py` is not a test runner - it is a scan for the classes of
defect this project has actually shipped before. All 10 passed:

- money-shape field set matches the GAP-S1c constraint (7 fields)
- rounding scan read **106 of 106** core modules
- **no new bare `.quantize()`** anywhere in the money layer
- row locks present on all four mutation paths: `approvals._lock_and_refresh`,
  `approvals.decide`, `approvals.enqueue`, `calc_runs._run_one`
- stylesheet scan read **111 of 111** frontend sources; all 24 stylesheets
  imported
- correspondence filename/header agree on send-state across 70 files

## Verdict

**Phase 2 is green with nothing hidden.** No failure, no skip, no warning, no
lint suppression, and the frozen engine region is byte-identical to its
blessed md5.

What this does NOT tell us, and Phase 3 exists to answer: every one of those
1600 tests runs against fixtures in a throwaway database. Not one of them has
ever driven the real July book through calc -> approve -> reconcile ->
generate -> stage -> ledger on the hosted instance. A green suite is a
necessary condition, not evidence that the pipeline works on real data.
