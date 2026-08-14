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
| **G-5** | Local carries a superseded dev-fixture `HOME_STATE_CODE=27` row that is still `is_archived=False` | **FIXED ON LOCAL 2026-08-14** (`scripts/fix_stale_document_config.py`; HOSTED still owed). Was worse than written: BOTH rows were unarchived on the SAME effective month, so the correct `19` won purely on the `-id` tiebreak. Resolved value identical before and after - the script refuses to run if archiving would move any answer. Does NOT decide C-01. Original verdict: **REAL, fragile.** Both instances resolve `19` today - but only because `_resolve` breaks the same-effective-month tie on `-id`, and the correcting row happens to have the higher id. A restore that re-sequenced ids could silently flip the GST home state. The dev-fixture row should be ARCHIVED, not merely out-ranked. |
| **G-6** | `BeyondSure Private Limited` carries different `non_payable_reason` prose on each instance | **REAL, cosmetic.** Both say in-house/no payout; the wording differs. |
| **G-7** | Local has 7 policy numbers that collide after normalisation | **CLOSED 2026-08-14 - CANNOT AFFECT THE JULY PAYOUT.** Measured on both: hosted has 142 policies, all in the July scope, **0** colliding numbers. Local's 7 collisions all sit in the JUNE ingestion batches (ids 6 and 7, `cycle_month=2026-06-01`), **0** in the July scope, **0** carrying a `CommissionRecord`. `payouts.scope_for_cycle` filters on `policy__ingestion_batch__cycle_month`, so they are not on the sheet. See **F-1** below for the one thing this did surface. |
| **G-8** | `InsurerAlias` 32 local vs 36 hosted; `Insurer` 26 vs 25 | **CLOSED 2026-08-14 - REAL ASYMMETRY, NO DEFECT, NO MONEY.** 24 insurers are shared. The count difference is exactly two things: local carries the `Acme Gen` dev fixture (absent from prod, which is correct), and Royal Sundaram is canonicalised long on local / short on hosted (that IS G-3, not a second gap). Aliases: every `normalized_key` is unique on both sides (32/32 and 36/36 distinct). Hosted knows **4** short spellings local does not - `care health`, `go digit`, `hdfc ergo health`, `icici`. Consequence to carry: hosted resolves inbound spellings that local would HOLD, so **a local pass does not prove hosted behaviour and vice versa**. |

**G-3 re-measured 2026-08-14 - it costs nothing.** The worry was that the
engine joins rate grids on the `Policy.insurer` STRING, so a differing
canonical name is a rate-resolution risk. Measured directly: both instances
carry the SAME four Royal Sundaram policies (`VPC1945426000101`,
`VPC2053484000100`, `VPC2053604000100`, `VPS0254415000100`), both HOLD all
four, and both give the identical reason - *"Motor is platform-held until
finance settles the motor book (D-2; OD/TP basis matrix OQ-8)"*. The motor
gate (D-03) fires BEFORE insurer resolution, so the spelling never reaches the
grid join. Every per-insurer net figure is identical across the two instances.
G-3 stays open as a **reconciliation** risk - matching a real insurer file
joins on insurer as well as policy number - but it is not a calculation risk.

### F-1 - the dedup identity does not catch a re-ingestion whose issue date drifted

Surfaced while closing G-7; **no money impact today**, logged so it is not
re-discovered. All 7 June collisions have the same shape: same policy number,
same insurer, near-identical premium (`12760.00`/`12446.44`,
`9074.00`/`9074.16`, `20531.32`/`20531.00`, `1251.00`/`1250.81`), issue dates
1-4 days apart, and **one side of every pair is `BeyondSure Private Limited`**
- the in-house Tirupati entity that D-04 flags non-payable. `dedup_key` is
insurer + policy_no + issue_date + customer_name (DR-4); `customer_name` is
blank on all 14 rows, so the ONLY thing making them distinct identities is the
issue-date drift. Today this is harmless - the rows are in a June batch, none
carries a `CommissionRecord`, and the in-house side would not pay anyway. It
is recorded as a latent double-attribution risk for a future cycle, not a
blocker. A human should confirm whether these are genuinely one policy each.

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

## THE SILENT-ZERO CENSUS (measured 2026-08-14, both instances)

This is the alignment number that matters most, because a silent zero - a
record that is `CALCULATED`, carries no money, and gives no reason - is the
exact failure `NO SILENT WRONG PAYOUT` exists to prevent. It would leave a
partner unpaid on a real premium with nothing on the advice to explain it.

| | July-scope records | CALCULATED | HOLD | **silent zeros** | loud zero-holds |
|---|---|---|---|---|---|
| **LOCAL** | 143 | 35 | 108 | **3** | 0 |
| **HOSTED** | 142 | 33 | 109 | **1** | 2 |

The three policies are the same three on both instances:

| Policy | Partner | Premium | LOCAL | HOSTED |
|--------|---------|---------|-------|--------|
| `100077229600` | Abchlor Technology Solutions LLP | 34,489.00 | silent `CALCULATED` 0.00 | **loud HOLD** |
| `37617957202600` | XLNC E-COMMERCE PRIVATE LIMITED | 31,962.00 | silent `CALCULATED` 0.00 | **loud HOLD** |
| `B9410060` | XLNC E-COMMERCE PRIVATE LIMITED | 27,958.00 | silent `CALCULATED` 0.00 | silent `CALCULATED` 0.00 |

**HOSTED IS AHEAD OF LOCAL, and it is ahead because it is correct.** The
partial Phase-3 calc run that ran out of session time last night got two of
the three before it stopped, and converted them exactly as designed - hosted's
hold reason reads *"ZERO PAYOUT HELD FOR REVIEW (finance, 2026-08-12). Rate is
zero and this policy pays nothing on a premium of 34489.00. NO rule explains
it - Grid cell #496 ..."*. `zero_sweep` has fired **0** times on local: the
local July book has never had the sweep applied to it.

Two consequences, both worth acting on:

1. Finishing the hosted Phase-3 run takes hosted's silent zeros to **0**. That
   is the third of the three things standing between us and a flawless
   advisory file.
2. **Local is the weaker instance here**, which inverts the usual assumption.
   Any conclusion drawn from a local run about zero handling is optimistic by
   two records. Local needs its own `calc` re-run before it is used to judge
   hosted again.

## What Phase 1 leaves for Phase 2+

- ~~Verdicts on G-7 and G-8~~ - **both CLOSED 2026-08-14**, above.
- Archive the G-5 dev-fixture row.
- Decide whether G-1/G-2 get backfilled to hosted or recorded as
  build-box-only.
- G-3 is **not** a calculation risk (re-measured above) but IS the one to fix
  before any real reconciliation: the same insurer must not be able to arrive
  under two names.
- Re-run `calc` on local so its 3 silent zeros are swept; today only hosted
  has had the sweep applied.
- F-1: have a human confirm whether the 7 June collision pairs are one policy
  each; if so, the DR-4 dedup identity needs a tolerance on issue date.
