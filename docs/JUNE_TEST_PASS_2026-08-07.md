# JUNE TEST PASS - report (2026-08-07)

**Seam statement:** run on the LOCAL dev DB only. The hosted instance was
NOT touched (Pooja was working on it live the same afternoon). Real client
June data = seam (c), run on Tanish's explicit "run the June test pass" go.
Master writes this session: TEN aliases, every one an exact re-derivation
(partner_code or name-stem), applied through the audited services. NO
insurer was created, NO grid loaded, NO engine byte changed, nothing sent.

Partner identities and policy numbers are deliberately NOT in this tracked
report (the s68 convention) - they live in the untracked
`client_data/june-test-pass-2026-08-07-names.md`.

## 0. What was run

Input: `client_data/concord testing data june.xlsx` (md5
`455ba104337bd797d5261c0db39617b6`). NOTE: `concord testing data7aug2026.xlsx`,
re-shared on WhatsApp at 17:04, is BYTE-IDENTICAL to it (same md5) - the
findings below apply to the file Pooja is uploading.

Oracle: `client_data/June Master Payout _V2_after red delete.xlsx`, sheet
`June Master Payout` - the client's OWN completed June working (242 rows,
202 with a full computed chain). This is what makes the pass a real
reconciliation; see finding F-1.

Chain: new SourceTemplate -> ingest -> validate -> alias -> re-check ->
consolidate -> calculate (read-only probe). Every step is the production
code path; nothing was reimplemented for the test.

## 1. Ingest + validate (the raw file, no cleanup)

    383 rows -> VALID 6 | ERROR 9 | HELD 368

The nine ERRORs are all genuine source defects, each named loudly:

| n | reason |
|---|--------|
| 7 | blank policy number |
| 1 | policy number arrived as an Excel number longer than 15 digits (`28000000410490998784`) - Excel had already corrupted it upstream (GAP-S2d) |
| 1 | a repeated header row sitting INSIDE the data at sheet row 311 (unrecognised product line `Segment`) |

The 368 HELD were **entirely** name gaps - no other hold class fired:
17 unknown insurer spellings (181 rows), 27 unknown partner spellings
(187 rows).

### The template question (settled by evidence, not guessed)

The file's row-1 headers are the lowercase hybrid shape, and the file
carries a SECOND header row at sheet row 311 in the canonical Master Payout
spellings. Both blocks share one column layout position-for-position, and
row 311 is what proves the mapping: **column B is `Customer Name`, NOT the
insurer** (338 distinct person/company names); column AA `Company Name` is
the insurer (27 distinct). Mapping column B to insurer would have held or
mispriced every row. `customer_name` is deliberately left UNMAPPED (PII,
OQ-9). The NBSP-prefixed `net_premium` header normalises away under the
parser's `.strip()`, so the template maps the stripped label.

## 2. Alias -> re-check -> consolidate

Ten mechanically-certain aliases applied (7 partner, 3 insurer). Partner
pairings were exact `partner_code` or exact name-stem after dropping a
trailing `(CODE)`; insurer pairings were spelling variants of a company
already in the master:

    Care Insurance Limited        -> Care Health Insurance Ltd
    HDFC ERGO Insurance Limited   -> HDFC ERGO General Insurance Company Limited
    Zuno General Insurance Limited-> Zuno General Insurance Ltd

> THE TEN APPLIED PAIRS ARE WRITTEN DOWN in
> `client_data/june-aliases-applied-2026-08-07.txt` (untracked - the
> partner side carries identities). Added 2026-08-08 after a sweep found
> only the three INSURER pairs were recorded anywhere: the seven PARTNER
> pairs existed solely as rows in the local sqlite, so a lost dev DB would
> have lost the work AND there was nothing to re-apply on hosted from.
> That file is the source for the hosted mirror act.

Re-check (the s59 `revalidate_batch` path, first run on real data):

    changed 196 | HELD->VALID 90 | HELD->DUPLICATE 1
    before VALID 6 / HELD 368  ->  after VALID 96 / HELD 277

The single `HELD->DUPLICATE` is a real duplicate the name hold had been
masking. Consolidate promoted **96 policies** (HEALTH 11, MOTOR 77,
TRAVEL 8).

## 3. Calculate

`run_calc_cycle --cycle 2026-06-01` dry-run: `96 policies in scope, 96
would be computed, 0 protected`. The `--apply` step was NOT taken (see
section 6).

**(a) The platform's answer today** - each policy at its natural as_of
(its issue date). All 96 HOLD:

| n | hold |
|---|------|
| 77 | motor is platform-held until finance settles the motor book (D-2) |
| 18 | `[VERSION] partner N has effective-dated slab assignments but NONE effective on-or-before 2026-06-xx` |
| 1 | unrecognised transaction/plan type `Fresh Multi Year` |

**F-3 (below) is the point:** June-dated policies cannot price, because
every real thing we loaded - grid versions AND partner slab assignments -
is effective 2026-07-01.

**(b) Probe at as_of 2026-07-01** - a LABELLED read-only probe, not a run,
nothing written. Legitimate because the loaded July 70% book is
VALUE-IDENTICAL to the May-June book that governed June (WORKLOG OQ-10, 0
differing cells across all 6 sheets). It asks: if the grid covered June,
would we reproduce their figures?

    CALCULATED 9 | HOLD 87
      77  motor (D-2)
       8  [MEMBERSHIP] insurer_allowed underivable: no membership entry for Care He...
       1  no cell fully derivable
       1  unrecognised 'Fresh Multi Year'

## 4. Engine vs the client's own working

Of the 9 that priced, 7 matched an oracle row by policy number:

    RATE agrees (<= 0.0001 pct pt) : 5 / 7
    NET PAYABLE agrees (<= 1 paisa): 4 / 7

Every one of the three divergences is explained, and none is an
arithmetic defect. On the money-difference row the chain is:

    ours  : rate=10.0000 gross=2193.64 gst=0.00 final=2193.64 tds%=1.0000 tds=21.94   net=2171.71
    theirs: rate=0.1     gross=2193.644067 gst=0 final=2193.644067 tds%=0.02  tds=43.87 net=2149.77

Rate, gross and GST reproduce their working TO THE PAISE. The engine's
arithmetic is confirmed against real client figures.

## 5. Findings

**F-1 - the testing file has NO expected-payout figures.** Its
`RATE TO POSP` / `AMOUNT TO POSP` columns are completely empty - no values
and no formulas (verified with and without cached-value reads). The
2026-08-07 intake record's "ready-made oracle" line was wrong and is
corrected there. The real oracle is the `June Master Payout` sheet of the
V2 book.

**F-2 - the client's June working applied a FLAT 2% TDS to every row**
(all 202 computed rows, 121 Regular + 81 SAAS). The platform applies the
per-partner basis (finance 2.10: organisation 2%, individual 1%), so it
deducts 1% where the master says individual. This is real money and it is
a finance question, not a bug: either the master's individual flags are
wrong, or the manual June sheet used a blanket 2%. It is the same question
as the API's `tds_percentage_rate` 2/1/0 values already with Pooja.

**F-3 - everything real is dated 2026-07-01.** Grid versions AND partner
slab assignments. Consequence for the July run: **any policy in the July
closure book issued before 1 July will hold the same way.** The June file
spans issue dates from 2025-11 to 2026-07. Finance must decide what
governs pre-July issue dates before the July cycle, or those rows hold.

**F-4 - a portability row prices to ZERO where the client paid 10%.**
Health / Care / Portability / SAAS slab: the grid cell is an explicit
0.0000, so the engine returns CALCULATED with a zero payout rather than a
HOLD. The client's June sheet paid 10% on it. Needs finance: is the book's
0 for portability correct, or should that cell be ABSENT (which would
route to HOLD instead of silently paying nothing)? A zero-rate cell is the
one shape that produces a silent nil without surfacing.

**F-5 - one rate gap needs adjudication.** Health / ICICI Lombard / Fresh /
plan "Elevate" / SA >= 10L: our grid resolves 21.5%, the client's sheet
paid 26%. The resolver also reports `no active BandScheme for
HEALTH.age_sa_band`, so an age dimension that may discriminate that row is
underivable. Finance decides which cell governs.

**F-6 - the name-gap list is the July pre-act.** After the ten certain
aliases, 277 rows still hold on names, and the binding constraint is now
PARTNERS, not insurers: all 277 have an unresolved partner spelling (24
distinct), and 70 of those also have an unresolved insurer (14 distinct);
zero rows are blocked on an insurer alone. The 14 insurer spellings are 12
real companies missing from the master plus 2 that are PLAN names sitting
in the company column (`HDFC Life Smart Pension Plus`, `ICICI Pru iProtect
Smart Plus`). The 24 partner spellings need a human decision - short forms
(`Tirupati`, `LKP`, `Mega Financial Services`) and near-misses
(`Prithvi Money` vs a longer master name). `Kotak Mahindra
General Insurance Company Limited` and `Zurich Kotak General Insurance
Company India Limited` may be the same company post-acquisition - asked,
never guessed. Doing these BEFORE the July book lands converts most of
July's name holds into priced rows.

## 6. What was deliberately NOT done

- `run_calc_cycle --apply` - the harness classifier refused the command and
  it was not worked around (the s63 STOP-and-ask pattern). It would only
  persist 96 HOLD records; the read-only probe already produced the
  answer. The command is left for Tanish to run if the records are wanted.
- No insurer created (see F-6 - a wrong identity in the master is worse
  than a held row, and those rows hold at rate resolution anyway).
- No grid loaded or re-dated, no engine edit, no hosted write, no send.
