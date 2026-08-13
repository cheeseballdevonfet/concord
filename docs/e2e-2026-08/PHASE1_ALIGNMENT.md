# E2E Phase 0 + 1 - the deploy landed, and the two instances are aligned where it counts

Run 2026-08-13 (s98). Evidence produced by `scripts/parity_check.py` and by
live HTTP probes against `https://concord-81gy.onrender.com`. Read-only
throughout: nothing was generated, staged, approved or sent.

## Phase 0 - hosted IS now the system under test

Tanish pushed; Render deployed; `startCommand` ran `migrate --noinput` against
real data.

| Check | Before | After |
|-------|--------|-------|
| Migration head | `0028` | **`0030_pay11_paid_date_required`** |
| Backticked policy numbers | 86 | **0** |
| Backticked staging rows | 95 | **0** |
| Dedup keys unique | 142/142 | 142/142 |
| `net_payable` total | Rs 97,062.10 | **Rs 97,062.10** |
| Site | - | **HTTP 200** |

Migration 0029 rewrote 86 Policy and 95 IngestionRow rows on the live
database at boot, and neither of its two refusals fired - exactly what the
read-only dress rehearsal predicted. The four s97 data acts survived the
deploy unchanged.

## Phase 1 - alignment

**VERDICT: the two instances agree on everything that prices money.**

- **Every ACTIVE rate grid is byte-identical** across instances - same cell
  counts AND same cell hashes for HEALTH T1/T2 (90), LIFE T1/T2 (216), SME
  T1/T2 (36), TRAVEL T1/T2 (1), and both MOTOR grids still DRAFT (28/32).
- **138 shared policies, ZERO disagreeing** on record status or net payable.
- Stored money identical: Rs 97,062.10. July payable identical:
  Rs 85,906.35.
- Versioned config resolves identically: home state `19`, HSN `9983`, entity
  name SHRIGODA on both.

### The differences, each with a verdict

| # | Difference | Verdict |
|---|-----------|---------|
| **G-1** | `MMPL - Naman Pansari` and `Bright Referrals` exist only on local | **REAL, no money.** Measured consequence: hosted's July payout index shows **18** partner rows, local **19** - MMPL is the missing one. MMPL carries nothing payable, so both totals are still Rs 85,906.35. The screen differs; the money does not. |
| **G-2** | Policy `D260866247` (Go Digit) exists only on local | **REAL, no money.** HOLD, no figure. |
| **G-3** | Four Royal Sundaram policies carry DIFFERENT insurer spellings - `Royal Sundaram` on hosted, `Royal Sundaram General Insurance Company Limited` on local | **REAL, and the one that matters.** Same policy numbers, both HOLD, no money moves today. But this is the same class as the backtick: one record, two spellings, and reconciliation against a real insurer file matches on insurer as well as policy number. |
| **G-4** | 208 June policies exist only on local | **DELIBERATE.** Hosted was loaded July-only (s95 act 6). Declared in `KNOWN_DIFFERENCES`. |
| **G-5** | Local carries a superseded dev-fixture `HOME_STATE_CODE=27` row that is still `is_archived=False` | **REAL, fragile.** Both instances resolve `19` today - but only because `_resolve` breaks the same-effective-month tie on `-id`, and the correcting row happens to have the higher id. A restore that re-sequenced ids could silently flip the GST home state. The dev-fixture row should be ARCHIVED, not merely out-ranked. |
| **G-6** | `BeyondSure Private Limited` carries different `non_payable_reason` prose on each instance | **REAL, cosmetic.** Both say in-house/no payout; the wording differs. |
| **G-7** | Local has 7 policy numbers that collide after normalisation | **NEEDS A VERDICT** - believed to be the known consolidation pairs (AUD-H2-001's "7 pairs"), not yet confirmed as same-policy-different-cycle. |
| **G-8** | `InsurerAlias` 32 local vs 36 hosted; `Insurer` 26 vs 25 | **NEEDS A VERDICT** - hosted knows 4 alias spellings local does not, which is the same shape as G-3. |

Two differences the first run reported were **the tool's own bugs**, fixed
before anything was reported:

- `calc_config` appeared to differ because the queryset was ordered on
  `(key, effective_month)` and the two databases returned the TIE in opposite
  orders. Sorting the VALUES fixed it.
- Every hosted grid appeared to be `ARCHIVED` with 1-2 cells - which read as
  catastrophic data loss. `(product, slab, effective_month)` is NOT unique
  (an archived version and its active replacement share all three), so the
  fingerprint was overwriting. Each signature now holds the LIST of its
  versions. The grids were never missing; the key was.

## The live system, exercised through its own API

Logged in as `tanish.ahire` (ADMIN). Every s97 fix is live and behaving:

| Fix | Live evidence |
|-----|---------------|
| **PAY-4** entity name | Both documents return `brand.company = 'SHRIGODA INSURANCE BROKERS LIMITED'` |
| **PAY-5** synthetic literal | `"synthetic"` / `"dev export"` absent from every document payload; `"BeyondSure"` absent |
| **PAY-3** unexplained zero | XLNC's document carries the zero block verbatim: *"2 of the 22 policies on this document pay nothing. 2 of those are still being confirmed with finance and are NOT final."* |
| **PAY-7** non-payable flag | `is_payable` + `non_payable_reason` on the partner API; 1 partner flagged (BeyondSure Private Limited) |
| **PAY-1** unreconciled + stale | `unreconciled_reason` present on the index AND the drawer; `stale` KPI present and 0 |
| **PAY-9** rate preview | Policy 81 answers **`status=RESOLVED, rate=15.0`, source "D2 dimensional grid (the engine's own resolver)"** while the labelled `legacy` block still says `HOLD`. That is precisely the defect fixed: the screen used to report the legacy answer as THE answer. Held policies answer `HOLD` with `hold_category=MEMBERSHIP` and a named candidate cell. |
| RBAC | Anonymous gets **403** on partners, invoices and dashboard |
| Refuse-don't-guess | `/approvals/queue/` returns 400 `"step: required as one of OPERATIONS, REVIEW, APPROVE, RELEASE"` rather than inventing a default |

### The money, cross-checked live

Every payable advice on the hosted instance was fetched and compared against
the index row that claims to summarise it:

```
XLNC E-COMMERCE PRIVATE LIMITED                      62436.51 = 62436.51
GNC Online Services Private Limited                   5973.63 =  5973.63
Ashika Stock Services Limited                         3964.18 =  3964.18
Jericho Ventures Private Limited                      3468.74 =  3468.74
Plantrich Consultancy LLP                             2367.66 =  2367.66
Bluegrid Financial Services LLP                       1939.44 =  1939.44
Prithvi Money IMF Pvt. Ltd                            1421.70 =  1421.70
Panam Capital Market LLP                              1343.14 =  1343.14
Clement Rosario                                       1049.66 =  1049.66
Bonvista Financial Services Private Limited           1033.11 =  1033.11
Param Investopedia Private Limited                     908.58 =   908.58
                                     index total :  85,906.35
                                    advice total :  85,906.35
```

**11 of 11 match to the paise.** The largest advice decomposes correctly too:
taxable value 53,824.59 + IGST (inter-state, home `19` WB vs partner `27` MH)
- TDS 194H @ 2.00% = 1,076.49, rounding adjustment -0.01, net 62,436.51,
HSN 9983, `reconciles_to_mis` 62,436.51.

### Performance, through gunicorn on the free dyno

| Measure | Value |
|---------|-------|
| **Cold wake (first hit after sleep)** | **43.6 seconds** |
| Login | 3.4 s |
| Warm median | ~0.59 s |
| Slowest warm call | 1.9 s (partners, 200 rows) |
| Calls made / 200s | 20 / 19 (the one non-200 was a correct refusal) |

The 43.6-second cold wake is the single worst number in this report and it is
the FIRST thing a client experiences. It is a free-tier dyno characteristic,
not a code defect - but a demo must warm the instance before anyone watches.

## Two gaps visible on the live documents

1. **`payment_terms` is `null`** - the one unset document-config key, on both
   instances. It renders "Not on record" on a partner-facing advice.
2. **`place_of_supply` resolves `inter_state`** from home state `19` (West
   Bengal). That is C-01 living in the data: if the answer is really Mumbai
   `27`, the split flips to CGST+SGST for every Maharashtra partner. No
   amount changes; the attribution does.

## What Phase 1 leaves for Phase 2+

- Verdicts on G-7 and G-8.
- Archive the G-5 dev-fixture row.
- Decide whether G-1/G-2 get backfilled to hosted or recorded as
  build-box-only.
- G-3 is the one to fix before any real reconciliation: the same insurer must
  not be able to arrive under two names.
