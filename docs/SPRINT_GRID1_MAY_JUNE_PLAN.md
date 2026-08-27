# SPRINT BRIEF - GRID-1: load the May-June grids (seam (a))

Written 2026-08-27 (session 103). Everything below was MEASURED, not
assumed - by ten agents and then re-checked by hand at the cited lines. Where
the first measurement was wrong the correction is written in, not the
original claim.

> **BUILT AND APPLIED 2026-08-27 (session 104).** This brief is now a
> RECORD, not instructions. What was actually built, and the five places
> this plan was wrong, are in **section 13 at the foot of this file** -
> read that before trusting anything above it. The outcome and evidence
> live in `docs/WORKLOG.md` (s104).

**Nothing in this sprint has been built. No grid version, slab row,
membership entry or rate rule for May or June exists anywhere.**
(True when written; superseded - see section 13.)

---

## 1. What the job is

Pooja: *"we will apply the grids as per the month policy"* (2026-08-26,
D-43 / D-48). A policy dated May or June must price on the May or June
grid, not July's.

Today every one of those policies holds. This sprint makes them price.

## 2. The source files

Both already on disk, both unloaded:

| Book | Slab | md5 |
|---|---|---|
| `client_data/85%  Referral Grids May June for Health, Motor, Life, SME , Travel 2026_07 (1).xlsx` | TYPE_2 | `57bfc2a5a16dbe67e1e86b194e65b24f` |
| `client_data/Referral Grids May June for Health, Motor, Life, SME , Travel 2026_07 _ 70% (1).xlsx` | TYPE_1 | `1a5c103d780e13991268a657c8659f9b` |

Both have the same six sheets as the July books.

## 3. The books match July - measured, twice

Two independent cell-by-cell diffs of the used range of all six sheets,
type-sensitive (a numeric `0.05` and the string `'5%'` count as different):

- **70% May-June vs 70% July: 0 differing cells** out of 8,587 compared.
- **85% May-June vs 85% July: 12 differing cells** out of 9,682 compared:
  - `Health_Regular!BM2` - a label, `'=>'` vs `'5lakh'`
  - `Health_Regular!AT5, AT7, AT8, AT9, AT10, AT22` - six hand-written
    margin notes ("Combine all these together", "Mani", "iffco", "tata",
    "raheja", "Niva bupa  here ") present in May-June, empty in July
  - `Motor_ Grids!D18, D23, D24, D25, D26` - see section 4

**None of the 12 is a cell the platform parses for HEALTH, TRAVEL, LIFE or
SME.** The seven Health cells sit in gutter columns of blocks that are
declared `parse:False`. So for every product that will actually price a May
or June policy, the May-June books carry exactly the rates already blessed
for July. There is no number format difference on any value-bearing cell,
so the stored displayed rate cannot shift either.

Lint, run first-hand against the tracked July specs: **0 BLOCKING findings,
0 persist-time refusals** on both books. The 85% May-June book fires 4 more
WARNs than the July one (151 vs 147; 82 on the 70% book either way).

## 4. DO NOT LOAD MOTOR FROM THESE BOOKS

The five motor differences are not deletions - they are live spreadsheet
formulas in the 85% May-June book that July removed. Verified by hand on
2026-08-27:

| Cell | Formula | What it points at | What would be stored |
|---|---|---|---|
| `D18` | `=V18*(85/70)` | `V18` is **BLANK** | **explicit 0%** |
| `D23` | `=V23*(85/70)` | `V23` = 0.18 | 22% |
| `D24` | `=V24*(85/70)` | `V24` = 0.25 | 30% |
| `D25` | `=V25*(85/70)` | `V25` = 0.22 | 27% |
| `D26` | `=V26*(85/70)` | `V26` = 0.21 | 25% |

Column D is **Cat B**. Columns U/V are the "70 % grid" comparison strip.
On rows 23-26 the strip's numeric value sits in `V` while the matching
label sits in `U` (`U23` = "Tata, Reliance - 18%"), and the 70% book's own
row carries that rate in its **Cat A** column - so these formulas gross up
a Cat A rate and write it into the Cat B column. The results equal the 85%
book's own Cat A figures exactly (row 23 Cat A reads "Tata, Reliance -
22%").

`D18` is worse: the formula multiplies a blank, giving 0, and
`grid_loader` documents that *"a dash/blank cell is an ABSENT cell (HOLD),
NEVER a 0-cell; an explicit 0 is a real 0.00 payout"*. Loading it creates a
pay-nothing motor rate for PCV - 3 Wheeler - Royal Sundaram.

July deleted all five, which is why July safely HOLDs on those rows.

**Decision taken: the May-June spec entries omit the motor block.** Motor
is platform-held anyway (D-03) and its versions are never activated, so
loading a DRAFT full of formula-derived Cat B cells buys nothing and leaves
a landmine for whoever releases motor. Record it as a backlog item: when
motor is released, May-June motor needs its own reading of these five
cells with the client.

## 5. ONE version set at 2026-05-01 covers May AND June

`rate_resolver.py:910-914` picks the latest ACTIVE version with
`effective_month__lte=as_of`, ordered `-effective_month`. A June policy
therefore resolves against a 2026-05-01 version when no June one exists.

So this sprint creates **two** version sets (85% and 70%) at **2026-05-01**,
not four. A 2026-06-01 set is optional provenance only, and creating it
manufactures a second month's worth of membership-table and alias work for
no behavioural gain. Do not create it without a reason.

## 6. What the loader does for you, and what it does not

**Automatic**, at whatever month you load (verified at the lines):
- `MembershipTable` + its book-derived entries - `grid_loader.py:759`
- `BandScheme` + its intervals - `grid_loader.py:802`
- `RateGridVersion` + all its cells, as DRAFT

**Needs its own act:**
- **`sme_sub_line_map`** - all 7 entries are platform-authored
  (`MEMBERSHIP_ALIAS_ADDED`, 0 from any book), including the D-37 Tata AIG
  Group Personal Accident entry. No book load creates it. Without it every
  SME policy in the month holds.
- **The 34 human name aliases** - `health_rate_row` 22, `sme_sub_line_map`
  7, `sme_insurer_category` 4, `travel_insurer_allowlist` 1. By design these
  do not carry into a new month (`grid_membership.py:31-35`: *"re-run the
  mapping command per month ... deliberately not a silent auto-carry"*).
  `map_grid_names` takes a required `--month`.
- **Partner slab assignments** - see section 7.
- **`RateRule PORTABILITY_SAAS_5`** - the loader never creates rules. Only
  needed if the client says the 5% applied in May/June; see section 9.

## 7. Partner slab assignments - the real blocker

All **82** `PartnerSlabAssignment` rows are effective `2026-07-01`, and
`partner_slabs.slab_for` deliberately refuses to fall back to the legacy FK
or an earlier month. So **today every May/June policy holds at step 0,
before the grid is even consulted** - which is why not one of the current
hold reasons mentions a missing grid.

Six new rows effective **2026-05-01** are needed, for the partners that
actually have May/June policies:

| Partner | Slab |
|---|---|
| Purple Finch | TYPE_1 |
| Bluegrid Financial Services LLP | TYPE_1 |
| Sandeep Indrakant Gandhi Huf | TYPE_1 |
| Panam Capital Market LLP | TYPE_1 |
| Money2me Finance Private Limited | TYPE_2 |
| XLNC E-COMMERCE PRIVATE LIMITED | TYPE_2 |

Evidence for each slab: the client's own workbooks carry Partner Type per
policy row - the `May Master 2026` sheet, and the June sheet's carried-
forward May and April rows, which label XLNC as SAAS and Panam as Regular
on the exact issue dates of the held policies. **Re-read that first-hand
before writing any of the six** - it is the whole justification, and
`assign_partner_slabs` refuses to backdate, so this is a written act.

## 8. What actually unblocks - be honest about the payoff

19 policies carry a pre-July date. After this sprint:

- **4 policies price, worth Rs 5,332.31 net payable.**
- 9 are MOTOR and stay held (D-03).
- 2 April TRAVEL policies stay held - no April grid exists (asked
  2026-08-27, ask 1).
- 4 stay held for reasons no grid load fixes:
  - Purple Finch's HDFC policy `2866 2074 3757 0801 000` - AMBIGUOUS
    membership on the HDFC candidate set. Confirmed to be pre-existing, not
    a month artefact: the identical hold appears at a July date.
  - two SME policies (`5190094589`, `4016/x/100076671600`, the second on
    Rs 2,83,064.41 of premium) - underivable IFFCO_TOKIO / JEWELLERS_BLOCK
    cell. Two dimensions are underivable on the big one, not one.

Do not sell this sprint on the Rs 2.83 lakh. It does not move.

## 9. Two client answers this sprint does NOT have

Both are in `correspondence/2026-08-27-followup-asks-DRAFT.md`:

1. **Did the 50/50 renewal hold apply before July?** `RENEWAL_HOLD_PCT` is
   50 effective 2026-07-01 with nothing before it. `payout_holds` reads it
   at the CYCLE month and refuses loudly rather than paying full, so a
   May/June payout run blocks. Not a wrong-payout risk; a stop.
2. **Did the SAAS 5% portability rule apply before July?** The single
   `RateRule` is effective 2026-07-01. Its own reason quotes Pooja
   2026-08-25 - *"we have been giving 5% to the SAAS partners for
   portcases"* - which reads as existing practice but names no start month.
   **Forward-looking only:** there are zero May or June health portability
   policies loaded, and if one arrives without a May-dated rule it is HELD
   by the unexplained-zero gate, not paid wrong.

Neither blocks the load. Both must be settled before a May/June payout run.

## 10. The one build-time risk to check before writing anything

`RateDimension` has **no** `effective_month` column - the same 13 active
rows govern May, June and July. `grid_loader.py:703-757` re-syncs
`token_vocabulary`, `match_kind` and `source_ref` on an existing row IN
PLACE (audited), and silently ignores a changed `specificity_weight`,
`group_specificity_weight` or `is_required` (those are `defaults` on create
only).

So **loading the May books can retroactively change how JULY resolves.**
Because the non-motor cells are identical to July's and motor is being
skipped, the expectation is that nothing changes - but that is an
expectation, not a measurement. **Diff the dimension declarations against
the 13 live rows and prove no write occurs, before the load.**

## 11. The plan

1. Re-verify section 10 - dimension declarations vs the 13 live rows.
2. Add two `REAL_BOOKS` entries to `grid_parse_specs.py` for the May-June
   books at `2026-05-01`, md5-pinned, **without the motor block**. The md5
   pin is a BLOCKING lint (`grid_loader.py:383-391`), which is what makes
   this safe.
3. `grid_load_books` - loads DRAFT. `grid_activate --month 2026-05-01` -
   activates, motor refused by default.
4. Six `PartnerSlabAssignment` rows at 2026-05-01, from the client's own
   Partner Type columns, re-read first-hand.
5. `map_grid_names --month 2026-05-01` for the 34 aliases;
   recreate `sme_sub_line_map` at 2026-05-01 including the D-37 entry.
6. `run_calc_cycle --cycle 2026-07-01` - **the July cycle, not a May one.**
   All 17 May/June policies sit in ingestion batch 9 at cycle_month
   2026-07-01. This recomputes all 189 records.
7. Prove it: `grid_proof.py` (the independent oracle) over the new versions,
   and the 4 unblocked policies checked to the paise against the client's
   own sheet where she has priced them.

## 12. Gates

Seam (a): this loads rates. It needs a fresh sign-off from Tanish in the
session that does it, red-green proof against the source books, and
`scripts/preship.py` green. Nothing goes to hosted until local is proven and
he says so. Never roll the hosted service back past `08a1c43` (R-9).

Rehearse every write on a throwaway copy of `backend/db.sqlite3` first.
`grid_load_books` skips a `(product, slab, month)` key that already holds a
non-ARCHIVED version, so a re-run is safe and never makes a duplicate draft.

---

## 13. WHAT WAS ACTUALLY BUILT, AND WHERE THIS PLAN WAS WRONG (s104)

The plan held up: the shape, the decision to skip motor, the one-version-set
reading, and the six slab rows were all right, and the Rs 5,332.31 was right
to the paise. Five things in it were wrong or incomplete. They are recorded
here because a future session will read this file.

**1. `assign_partner_slabs` does NOT "refuse to backdate" (section 7).** It
has no backdate check at all, and neither does `partner_slabs.assign_slab`.
What it does is SKIP any partner that already has active assignment rows
(`assign_partner_slabs.py`, "already has active assignment rows - left
untouched"), and all six partners already had a 2026-07-01 row. The
CONCLUSION - that the six rows are a written act - is right; the reason
given for it was not. The act calls `partner_slabs.assign_slab` directly.

**2. Twenty policies carry a pre-July date, not nineteen (section 8).** The
twentieth is `7700057776` (Prithvi Money, SME), dated **2025**-07-03, which
holds on `No TDS % configured for tds_basis=ORGANISATION on-or-before
2025-07-03` - the config table starts 2026-01-01. Nineteen carry a *2026*
pre-July date, which is what the arithmetic in section 8 was counting.

**3. Section 8 says "4 stay held for reasons no grid load fixes" and names
three.** The fourth is `26-26-0002561-00` (Panam, 'Top Up'), which holds at
the engine's transaction-type gate - gate 2, *before* the slab gate - so it
was never a slab hold at all.

**4. The two SME holds are a MISSING MAPPING, not an undecidable jewellers
cell.** The hold MESSAGE names `insurer=IFFCO_TOKIO|sub_line=JEWELLERS_BLOCK`
because that is the highest-specificity candidate the resolver got furthest
on. The CAUSE, read off the table: neither policy's `(insurer,
type_of_policy)` pair has an `sme_sub_line_map` entry. Tata AIG carries
Group Mediclaim / Fire / Group PA but not **'Workman Insurance'**; ICICI
Lombard carries Professional Indemnity / Fire but not **'Group Mediclaim'**.
That is a client answer, not a grid load - **SME-SUBLINE-1** in the backlog.
It is also the honest answer to "what would move the Rs 2,83,064.41".

**5. A SIXTH formula cell exists, and it is in the JULY book too.**
`Motor_ Grids!D11` is `=V11*(85/70)` over a blank `V11` in **both** 85%
books, cached 0. So the July motor load already stored one explicit 0.00
payout rate: MOTOR/TYPE_2 version 14 (DRAFT) carries
`category=CAT_B|vehicle_row=PVT2W_TP_MOTORBIKE_GODIGIT` at rate 0, `from
Motor_ Grids!D11`. Nothing is payable on it (motor has never been
activated), but the landmine this sprint refused to lay in May-June is
already lying in the July draft - **MOTOR-ZERO-1**.

**One thing the plan did not consider, and it strengthens the decision.**
`rate_resolver` picks the latest ACTIVE version with `effective_month <=
as_of`, and BOTH July motor versions are DRAFT - there is no ACTIVE motor
version at any month. A 2026-05-01 motor version that was ever activated
would therefore have become the only ACTIVE motor grid and would have served
**July** motor policies too. Because no May-June motor draft is created at
all, `grid_activate --month 2026-05-01` has nothing motor to activate even
with `--include-motor`. The omission closes a structural hole, not just five
cells.
