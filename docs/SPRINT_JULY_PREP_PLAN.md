# SPRINT: JULY PREP - the six acts that are OURS ALONE (executor brief)

> **Authored session 89 (2026-08-12)** at Tanish's instruction, immediately
> after the analysis session that mapped Pooja's 2026-08-11 answer mail and
> the three files she attached. Start a FRESH CHAT and say
> **"run the july prep sprint"**.
>
> WHY THIS BRIEF EXISTS: the analysis session established, by measurement,
> exactly which July blockers need a client answer and which do not. This
> brief enumerates ONLY the ones that need nobody outside this room. Anything
> not listed here: STOP and ask.
>
> READ FIRST, in this order: `docs/WORKLOG.md` newest entries (session 89 is
> the analysis record), then
> `correspondence/2026-08-11-consolidated-open-asks-ANSWER-LOG.md`
> (the per-item answer state + every finding with evidence), then this file.

---

## 0. Session discipline

- **Seams.** Acts 1 and 5 are CODE ONLY and cross no seam. Acts 2, 3, 4 and 6
  DO cross a seam and need Tanish's explicit go IN the session, per act,
  before the write. Nothing here dispatches anything (seam (b) stays shut).
- **Evidence protocol** per `DEFINITION_OF_DONE.md`: every claim backed by
  pasted output produced AFTER the last edit. Full preship before commit.
- **NO SILENT WRONG PAYOUT.** Every act below either widens what the system
  can price or narrows what it will accept. None of them may turn a HOLD
  into a guess. If an alias is ambiguous, it REFUSES - do not force it.
- **Verbatim spellings matter** (matching is byte-exact after normalisation).
  Copy names from the file or the master; never retype from memory.
- `client_data/` is protected and read-only.

## 1. THE TARGET, measured - so the sprint can prove it landed

Measured this session by running the production `rate_resolver` over the real
July sheet (read-only, nothing saved). Scope = the 60 PAYABLE, NON-MOTOR rows
(252 total, less 85 in-house Tirupati/Biki rows per items 14/15, less 107
Motor rows held by Deepak's own deferral).

| After all six acts | rows | net premium |
|---|---|---|
| **PRICES** | **33** | Rs 6,31,773 |
| blocked: partner must be CREATED (client owes type/GST/TDS) | 11 | Rs 2,80,171 |
| blocked: SME sub-line dimension is dead (see section 4) | 9 | Rs 7,06,401 |
| blocked: HDFC ERGO, needs mail item 20 | 3 | Rs 1,50,274 |
| blocked: blank Sum Assured in her file | 2 | Rs 85,477 |
| blocked: malformed date `15-072026` (hard ingestion ERROR) | 1 | Rs 60,618 |

**33 of 60 is the number to reproduce.** If the sprint lands and the figure is
not 33, something is wrong - investigate, do not adjust the target.

**Re-run it yourself** - the measurement is a tracked read-only probe:

```
.venv\Scripts\python scripts\july_readiness.py
```

**TODAY'S BASELINE, pasted from that probe (2026-08-12, before any act):**

```
scope: payable-partner, NON-MOTOR rows = 60
   PAYS                                                            17 rows   Rs   406,627.00
   HOLD  partner must be CREATED (client owes commercials)         11 rows   Rs   280,171.00
   HOLD  HEALTH no grid mapping for ManipalCigna ...                8 rows   Rs   132,477.00
   HOLD  SME    no grid mapping for Tata AIG ...                    5 rows   Rs   669,507.63
   HOLD  HEALTH no grid mapping for Raheja QBE ...                  4 rows   Rs    13,973.02
   HOLD  HEALTH no grid mapping for HDFC ERGO ...                   3 rows   Rs   150,274.00
   HOLD  HEALTH BAND                                                2 rows   Rs    85,477.00
   HOLD  HEALTH no grid mapping for Aditya Birla ...                2 rows   Rs    55,779.00
   HOLD  SME    no grid mapping for ICICI Lombard ...               2 rows   Rs    33,000.00
   HOLD  SME    no grid mapping for IndusInd ...                    2 rows   Rs     3,059.32
   HOLD  HEALTH no grid mapping for Zurich Kotak                    1 rows   Rs     9,254.00
   HOLD  SME    no grid mapping for Care Health Insurance Ltd       1 rows   Rs       834.00
   HOLD  TRAVEL no grid mapping for Care Health Insurance Ltd       1 rows   Rs    13,663.00
   HOLD  unreadable issue date (hard ingestion ERROR)               1 rows   Rs    60,618.00
```

**THE ARITHMETIC FROM 17 TO 33, so the target is checkable and not a vibe:**
acts 2+3+4 close exactly five of those buckets - ManipalCigna 8, Raheja QBE 4,
Aditya Birla 2, Zurich Kotak 1, Care-on-Travel 1 = **+16**, giving 33.

The other "no grid mapping" buckets deliberately do NOT convert: the four SME
ones (Tata AIG 5, ICICI 2, IndusInd 2, Care 1) would merely move to a
`SME DIMENSION` hold because the sub-line dimension is dead (section 4), and
HDFC's 3 stay blocked on mail item 20. If any of those DOES start paying, a
mapping was forced that should not have been - stop and investigate.

CAVEAT, load-bearing: every figure here is off the LOCAL `backend/db.sqlite3`.
**Confirm the hosted instance matches before any hosted act** - the s71/s78
applies went to both, but that is a claim to re-verify, not to assume.

## 2. THE SIX ACTS

### ACT 1 - the July source template (CODE, no seam)

The July book's header row is NOT June's. Four of the 23 mapped fields break:

| field | June (tracked) | July |
|---|---|---|
| `policy_no` | `policy_no` | `Policy No.` |
| `insurer` | `Company Names` | `Company Name` |
| `partner` | `partner` | `Partner Name` |
| `net_premium` | `net_premium` | `Net Premium Paid` |

**Add a SECOND entry to `source_templates.TRACKED`. Do NOT `--update-map` the
hybrid one.** Reasons, all verified: the two maps genuinely conflict (neither
file contains the other's spellings, and matching is byte-exact with no alias
fallback); the hybrid row is the `source_template` FK of two CONSOLIDATED June
batches under `on_delete=PROTECT`; and editing `HYBRID_HEADERS` trips tests
that pin its 23 pairs.

Spec: `sheet_name='Master Final Sheet'` **pinned explicitly** (do not rely on
sheet order - the file also holds `final Sheet` and two hidden sheets),
`header_row_index=0`, `source='UPLOAD'`.

**THE ONE DECISION THAT CAN GO QUIETLY WRONG:** map `partner` to
**`Partner Name`** (column B), NOT `Partner Name raw` (column C). Column B is
the client's CLEANED name and already folds `BeyondSure Private Limited (SIBL)`
into `Tirupati`; column C is raw and differs on 91 of 252 rows, so it would
resolve those 8 SIBL rows to the payable master partner id=9. `Partner Name
Cleaned` (col AC) is byte-identical to col B on all 252 rows.

Leave `customer_name` UNMAPPED (OQ-9 PII, unchanged from June) - note it is
also part of the de-dup identity, so mapping it later changes what counts as a
duplicate.

Write the provenance comment in the module the way the hybrid one is written,
and add a test beside the existing ones.

### ACT 2 - insurer aliases (SEAM (c))

Six July spellings resolve to nothing. Each is a spelling variant of a company
the master or the grid already knows - so each is an `insurers.add_alias`, an
audited human act. **Not a create**: a create mints no rate, but it also does
not fix a spelling.

| July spelling | rows |
|---|---|
| `ManipalCigna Health Insurance Company Limited` (no space) | 9 |
| `Aditya Birla Health Insurance Company Limited` | 4 |
| `Raheja QBE General Insurance Company Limited` | 4 |
| `Magma HDI General Insurance Company Limited` | 2 |
| `The New India Assurance Company Limited` | 2 |
| `Kotak Mahindra General Insurance Company` (no "Limited") | 1 |

Check each against the existing canonical row BEFORE writing; the collision
guards will refuse a spelling that already maps elsewhere, and that refusal is
information, not an obstacle to route around.

### ACT 3 - grid-row membership aliases (SEAM (a) - money-steering)

The D2 resolver matches a policy's canonical insurer name BYTE-EXACT against
`MembershipEntry.source_key`, and the s62 load stored the RATE BOOKS' short
spellings. So real policies carrying the master's long name match nothing and
hold. `grid_membership.add_alias` is the sanctioned bridge (versioned, audited,
`MEMBERSHIP_ALIAS_ADDED` so book-loaded and human-mapped stay tellable apart).

Author pairs ONLY where both sides come from a tracked source, per
`grid_name_maps.py`'s own bar. Use `manage.py map_grid_names` (DRY-RUN default;
`--apply` aborts the whole run if ANY pair refuses).

**HDFC ERGO IS EXCLUDED AND MUST STAY EXCLUDED.** The book splits ONE insurer
across five rows on three axes and only one axis is answered; a name-only pair
would pin every HDFC health policy to one arbitrary row's rate. That is mail
item 20, open. Do not "temporarily" map it.

**IndusInd/Shriram on SME: her answer is "Cat A", but do not act on it yet** -
see section 4, the SME leg cannot price at all, so the pair buys nothing and
would be authoring a rate off a sentence in a mail rather than a book row.

### ACT 4 - partner aliases (SEAM (c))

Five July spellings whose entity IS already in the master:

| July spelling | master canonical | rows |
|---|---|---|
| `Param Investopedia (PIPL)` | `Param Investopedia Private Limited` | 6 |
| `Plantrich Consultancy` | `Plantrich Consultancy Limited Liability Partnership` | 1 |
| `Kalparuksha (GM Finance)` | `Kalpavruksh Financial Services` | 1 |
| `GNC ONLINE` | `GNC Online Services Private Limited` | 1 |
| `Bima First (BIMAFIRS)` | `Hansol Fintech Private Limited` | 1 |

`Kalparuksha` vs `Kalpavruksh` is a SPELLING DIFFERENCE, not a variant -
confirm with Pooja before writing that one, or leave it held. The others are
unambiguous. `Bima First` is backed by mail item 11 in writing.

The July file's own hidden `Sheet1` carries her raw->clean map (44 partner
pairs, 48 insurer pairs) - use it as corroboration, and note it independently
confirms `BeyondSure Private Limited (SIBL)`, `RAGHAV SIBL`,
`RAGHAV SIBL(TIRUPATI)`, `POSP SURESH KR PODDAR` and `AMAN` all map to
`Tirupati`.

**NEVER create `Tirupati` or `BIKI BANERJEE`** - in-house per items 14/15.
The ten genuinely new partners stay uncreated: `partners.create_partner`
requires type/GST/TDS with no default, and those values exist nowhere. Their
rows HOLD, which is correct.

### ACT 5 - the in-house list (CODE, no seam)

`inhouse_entities.IN_HOUSE_ENTITIES` currently holds only `'Tirupati'`.
Verified this session: `is_in_house('BeyondSure Private Limited')` returns
**False**, and `is_in_house('BIKI BANERJEE')` returns **False**. Items 14 and
15 now give both in writing.

Add `'BeyondSure Private Limited'`, `'SIBL'` and `'Biki Banerjee'`, with the
mail citation in the module's provenance block. This only NARROWS what can be
created, so it crosses no seam.

**IT DOES NOT FIX THE LIVE HAZARD, AND THE SPRINT MUST SAY SO.** Partner id=9
`BeyondSure Private Limited` (code SIBL, TYPE_1, GST-registered) already exists
in the master with **18 consolidated June policies and 0 commission records**.
A June calc run today would compute referral commission on BeyondSure's own
book. The list stops a FUTURE create; it does not retire an existing row.

Retiring it is a SEPARATE seam-(c) decision for Tanish, and the honest options
are: (a) leave it and never run June until decided; (b) a non-payable marker on
Partner checked at ingestion - the end state the module's own docstring names,
needing a migration; (c) delete the row and its policies - destructive, and the
policies are real source data. **Do not pick one unprompted.**

### ACT 6 - RENEWAL_HOLD_PCT = 50 (SEAM (a) - blessed calc config)

Mail item 26: the 50% health-renewal withhold is CONFIRMED ("correct").
The local DB has **zero** `RENEWAL_HOLD_PCT` rows, so today any payout generate
for a renewal-only-health partner REFUSES loudly rather than paying full - the
designed behaviour, but it blocks the July generate for those partners.

`config_service.WRITABLE_KEYS` is DERIVED (`READ` + `READ_PAYOUT`), so
`RENEWAL_HOLD_PCT` IS appendable through the Calc Config screen today.
**Note: CLAUDE.md still says "WRITABLE_KEYS={GST,TDS} only" - that prose is
STALE and should be corrected in the same commit.**

Append effective 2026-07-01 (first-of-month enforced), audited. Needs Tanish's
explicit seam-(a) go, recorded verbatim.

The RELEASE side stays UNBUILT - item 27's answer ("70/30 rule for the
quarter") is not precise enough to build, and the `CommissionHold` RELEASED
constraint requires a single triggering Policy FK which a quarterly aggregate
test does not have. Four questions for Rashi are listed in the answer log.

## 3. ORDER, and how to prove it landed

Acts 1 and 5 first (code only, no seam, no waiting). Then 2 and 4 (master
spellings). Then 3 (grid mappings). Then 6 (config, its own sign-off).

After each act, re-run the measurement from section 1 and paste the table.
The number should climb monotonically to 33. It is a read-only probe over the
real sheet, so it can be run as often as you like.

## 4. WHAT THIS SPRINT DELIBERATELY DOES NOT DO

- **The SME sub-line fix.** Every SME cell keys on a `sub_line` token and the
  live dimension reads a policy attribute NOTHING writes - proven end-to-end:
  `sub_line (sme_sub_line) is blank/absent` on every real SME policy. It is 9
  rows but **Rs 7,06,401**, the biggest single line in the payable book. The
  fix needs a grid RE-LOAD plus the segment-to-sub-line mapping DATA finance
  still owes. Own sprint, gated on that data.
- **Anything to do with Motor.** 107 rows held by Deepak's decision. Motor is
  refused at `engine.py:242` and `rate_resolver.py:661`, BOTH before the
  ACTIVE-version filter - so flipping the DRAFT motor grid versions to ACTIVE
  changes NOTHING. Do not do it "while we are in there".
- **Re-pointing the 85% grid book.** `grid_parse_specs.py:647` md5-pins it to
  `f21131e5...`; the 2026-08-11 file is `d0fd2893...` and differs ONLY in the
  Motor sheet, which is DRAFT and reads nothing. Re-pointing is seam (a)+(c)
  and buys zero. The pin refusing the new file is the safety net WORKING.
- **The Fresh Multi-Year divide.** Half of it ("counts as Fresh") is one entry
  in `normalize._TRANSACTION_MAP` and needs no freeze change. The other half
  (divide by tenure) has no input - `PT` and `PPT` are empty on all 252 rows
  and there is no remark column. **Shipping half would OVERPAY** a multi-year
  premium at a one-year rate. Ship neither until the tenure arrives.
- **Clearing partner state codes.** Mail items 9/10 say states can be
  discarded. That is true for HER and false for OUR documents: a blank state
  makes place-of-supply UNKNOWN and the payout advice prints a WITHHELD GST
  split. The correction route ACCEPTS a blank, so this is mechanically easy to
  get wrong. Keep what we hold.
- **A partner rename route.** Items 11 and 16 both want display names we cannot
  set (`name`/`partner_code` are deliberately not correctable, and the admin
  denies change). Either build it as its own slice with the alias/de-dup
  consequences designed in, or tell Pooja the documents carry the master names.
  Tanish's call, not this sprint's.
- **Any hosted write, any client send, the July `--apply`.** Each needs its own
  fresh sign-off.

## 5. THE CLIENT ASKS THIS SPRINT DEPENDS ON NOTHING FOR

Listed so the sprint is not confused with them. Full list in the answer log.
Ranked by money: **Motor (Deepak, 107 rows / Rs 8.38L)**, **the SME sub-line
mapping (finance, Rs 7.06L)**, **the 7 partners' commercial details (Pooja,
Rs 2.80L)**, **HDFC item 20 (Pooja's offered call, Rs 1.50L now)**. Plus the
one-liners: item 18 re-ask (a zero cell - pay or hold?), the multi-year tenure,
customer AGE for the PSU health rows (structurally unpayable without it), item
24's second half, item 13, and items 28-31 deferred to "Sir".
