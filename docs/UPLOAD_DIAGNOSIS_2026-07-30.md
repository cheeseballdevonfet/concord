# Hosted-demo upload diagnosis - "concord testing data" (2026-07-30)

**Trigger.** Pooja tested the hosted demo (https://concord-81gy.onrender.com)
with her own closure book and reported: *"the data is not being processed,
possibly due to formatting issues. Please check and let us know if there are
any formatting requirements we need to follow."* Two workbooks arrived,
`docs/concord testing data.xlsx` and `docs/concord testing data (1).xlsx`.

**Verdict, up front: it is NOT a formatting problem.** The file parses
correctly and its headers already match the seeded Master Payout template.
Every row is refused because the hosted demo's PARTNER and INSURER masters
hold synthetic fixture names only - the platform is refusing to invent a
partner or an insurer, which is the NO SILENT WRONG PAYOUT rule working as
designed. The defect that IS ours is that the screen never says so in those
words, and offers no route to fix it.

All figures below were produced first-hand this session against a
Render-equivalent database (`migrate` + `seed_dev_data`, which itself calls
`seed_reference_data`) in a throwaway scratchpad SQLite. No repo database was
touched and no real data was loaded or committed - seam (c) untouched.

---

## 1. Reproduction

Both workbooks x both seeded templates. Every combination yields ZERO usable
rows:

| File | Template | Rows | VALID | HELD | ERROR |
|------|----------|------|-------|------|-------|
| `concord testing data.xlsx` | Master Payout Sheet | 384 | **0** | 344 | 40 |
| `concord testing data.xlsx` | Customer Report Export | 381 | **0** | 0 | 381 |
| `concord testing data (1).xlsx` | Master Payout Sheet | 383 | **0** | 0 | 383 |
| `concord testing data (1).xlsx` | Customer Report Export | 380 | **0** | 0 | 380 |

Batch status in all four cases: `VALIDATED`.

## 2. The proof that the file is fine

Same file, same template, same code - but with the file's own partner and
insurer names present in the masters (throwaway simulation, discarded):

```
SIMULATED masters: 47 partner creations, 30 insurer creations

WITH the real names in the masters -> batch VALIDATED, 384 rows
   VALID     343
   ERROR      40
   DUPLICATE   1
```

**343 of 384 rows (89%) go VALID the moment the masters know the names.**
Nothing about the layout, headers, dates or money columns had to change.

## 3. Root causes, ranked by rows affected

### (1) Partner master - 384 of 384 rows. THE blocker.

49 distinct partner names in the file; **0 resolve**. The hosted instance
carries only the six synthetic fixture partners from `seed_dev_data`
(`SCENARIO_PARTNERS`): Sundar Associates, Patel and Co, GreenLeaf Advisors,
Anand Insure, Meridian Risk Advisors, GreenCabs Mobility.

This is not fixable by seeding names alone. `models.Partner.partner_type` is
`CharField(choices=PartnerType.choices)` with **no default and no null** -
a Partner cannot exist without one, and `partner_type` selects WHICH rate grid
applies. Inventing it is a wrong rate, i.e. exactly the silent wrong payout the
platform is built to refuse. `vendor_sync.REQUIRED_FOR_CREATE` blocks new
partners for the same reason.

The three fields that unblock this were asked for on 2026-07-23
(`correspondence/2026-07-23-subbroker-list-fields-team-DRAFT.md`, SENT) and
are still unanswered: what a blank GSTIN means, whether "Business Category"
is the partner type, and the TDS basis per partner.

### (2) Insurer master - approx. 250 rows.

48 distinct insurer spellings; roughly 30 do not resolve. Seeded master is 9
insurers + 12 aliases (`seed_reference_data.INSURERS`). Absent entirely: Niva
Bupa, Royal Sundaram, Manipal Cigna, Raheja QBE, Universal Sompo, IndusInd,
Liberty, Shriram, Aditya Birla, Zurich Kotak, National.

**The file supplies the mapping itself.** Column AD `Company Clean` is the
client's own canonical resolution - 48 raw spellings collapsed to 28 canonical
names, including the short forms our resolver cannot safely guess:

| Raw | Their canonical |
|-----|-----------------|
| `HDFC` | HDFC ERGO General Insurance Company Limited |
| `ICICI` | ICICI Lombard General Insurance Company Limited |
| `BAJAJ` | Bajaj Allianz General Insurance Company Limited |
| `KOTAK` | Kotak Mahindra General Insurance Company Limited |
| `NATIONAL` | National Insurance Company Limited |
| `FUTURE` | Future Generali India Insurance Company Limited |

Note two things before adopting it wholesale. First, they collapse the HEALTH
entity into the GENERAL one in several places (`Tata Aig Health`,
`Zuno Health`, `Go Digit Health`, `Liberty Health` all map to the General
company) - and the referral grid is keyed by insurer, so that collapse can
change a rate. Second, their own cleaning carries two canonicals for the same
group in two cases (`Care Health` -> "Care Insurance Limited" but
`Care Health Insurance Ltd` -> itself; `Hdfc Ergo Health` -> "HDFC ERGO
Insurance Limited" but `HDFC` -> "HDFC ERGO General Insurance Company
Limited"). Adopt the unambiguous entries; confirm the health-vs-general ones.

### (3) Segment / product line - 30 rows ERROR.

`ingestion.map_product` matches a `ProductLine` value or label exactly. These
fail: `Health-Travel` (21 rows), `Health - Travel` (8), `Health-PA` (1).

The grid already has homes for both, which is why this must not be guessed:

- **Travel** is its own sheet and product line (`grid_parse_specs._travel_block`,
  `Travel_Grids`), a single flat rate with an 8-member insurer allowlist. So
  `Health-Travel -> ProductLine.TRAVEL` is plausible - but it is a
  rate-bearing mapping, not a spelling fix.
- **PA** is a ROW INSIDE the health grid: `ROW_PA` is a member of the health
  `rate_row` vocabulary (`grid_parse_specs._HEALTH_DIMENSIONS`). So `Health-PA`
  is most likely `ProductLine.HEALTH` plus a PA rate-row - not a new product
  line at all.

Both need one confirmation from the client. Note also the inconsistency this
exposes: insurers and partners each have an alias table, but product-line
recognition is an exact match against enum members with no alias layer.

### (4) Genuine data issues in the file - 10 rows.

- **8 rows** have a blank `Policy No.` (sheet rows 5, 43, 46, 71, 118, 283,
  299, 301).
- **1 row** carries a policy number Excel already corrupted: it arrived as a
  NUMBER with more than 15 significant digits (`28000000410490998784`), so the
  trailing digits are lost upstream of us. `ingestion.numeric_id_precision_lost`
  catches it and asks for a re-export as TEXT rather than storing a corrupted
  identifier.
- **1 row** (sheet row 312) repeats the header labels as data
  (`Segment`, `Partner Name`, `Policy No.`, `Company Name`).
- **1 duplicate** of row 222, detected and flagged as such.

---

## 4. The two files are the same data

`concord testing data (1).xlsx` is not a different book. It is the first file
with one row removed, three columns dropped and five renamed. Matching on
(policy no, customer name, issue date):

```
B rows: 383 | matched uniquely into A: 383 | unmatched: 0 | matched-but-differing: 0
A rows with no B counterpart: 1   (the row with a blank policy number)
```

The renames:

| In file A | In file (1) |
|-----------|-------------|
| `Policy No.` | `policy_no` |
| `Net Premium Paid` | `net_premium` |
| `Partner Name Cleaned` | `partner` |
| `Company Clean` | `Company Names` |
| **`Customer Name`** | **`insurer`**  <- mislabelled |

Dropped: `Partner Name` (raw), `Partner Name Cleaned Raw`, `Company Name` (raw).

So file (1) is an attempt to pre-clean and rename to what Concord was assumed
to want. The intent is right - it feeds the CANONICAL partner and insurer
columns rather than the raw ones. The one error is that the customer-name
column got the header `insurer`.

Two corrections to note, because both are easy to assert and both are wrong:

- The `net_premium` header in file (1) carries a leading non-breaking space
  (`\xa0`). It does **not** break our parser: `ingestion.parse_workbook`
  applies `str(c).strip()` to every header cell, and Python's `strip()`
  removes `\xa0`.
- Even with a template mapped perfectly to file (1)'s real layout - taking
  partner from `partner` and insurer from `Company Names` - the outcome
  against the current demo masters is still **0 VALID, 344 HELD, 39 ERROR**.
  The masters are the whole story.

---

## 5. What is ours to fix

The refusal is correct. The surfacing is not.

1. **A green success banner over a total failure.** `Closure.tsx:105-115`
   builds the flash and `:182-187` renders it inside `.cl-flash` - background
   `var(--ok-bg)`, a `--ok`-coloured tick (`closure.css:20-33`). Pooja's screen
   said, in success green:
   `[tick] Staged concord testing data.xlsx - 384 rows: 0 valid, 0 duplicate, 40 error, 344 held.`
   The counts were honest; the tone was not. The batch word next to it,
   "Validated", is neutral-toned and reads as a pass.

2. **The issue rollup does not roll up.** `Closure.tsx:145-156` groups by the
   FULL reason string, and the reason embeds the offending name
   (`ingestion.py` uses `%r`). Result: **57 near-identical cards**, 21 of them
   covering a single row, in an unbounded stack (`.cl-issues` has no
   max-height). What was needed was two lines: "30 insurer names are not in
   the master" and "49 partner names are not in the master".

3. **The product error never names the value.** The message is
   `product (unknown/blank product line)`. `map_product` discards the input and
   `raw` is not serialized, so `Health-Travel` is undiscoverable from the UI -
   the row just shows a dash, indistinguishable from an empty cell.

4. **Every prescribed fix has no route.** The reason says "add it to the
   insurer master or an alias, then re-ingest". There is no insurer-alias
   endpoint (deliberately - `views.py:427-436`), no partner-create endpoint
   (`PartnerListView` is GET-only), no re-stage endpoint, and the Django admin
   is unreachable on the hosted instance (`seed_dev_data` sets no `is_staff`
   and `render.yaml` runs no `createsuperuser`). Partner ALIAS add does exist,
   via the Partner drawer, for Ops/Finance/Admin.

5. **A demo artifact is in the client-facing template picker.**
   `seed_dev_data` creates a `SourceTemplate` named `(demo) unreadable upload`
   (mapping only `policy_no`) to exercise the INGEST_FAILED path.
   `SourceTemplateListView` lists active templates `order_by('name')`, so on
   the hosted instance it sorts FIRST, above "Customer Report Export" and
   "Master Payout Sheet". Picking it yields 384 ERROR rows reading
   `Missing/invalid required field(s): policy_no, product, insurer, partner,
   net_premium` - which is precisely what "a formatting issue" looks like.
   (Verified idempotent - a second boot does not add a second copy.)

6. **`IngestionConsolidateView` has no role gate and no `VALID > 0` guard**
   (`views.py:152-165`). Only the UI disables the button. A direct POST would
   flip a batch to CONSOLIDATED with zero policies and emit an
   INGEST_CONSOLIDATED notification. Not what the client hit, but a real hole
   found on the way.

---

## 6. Incidental find, unrelated to this upload

`invoices._totals` still documents itself as *"gross + GST - TDS = net foots
exactly at the batch level"* (`invoices.py:151-154`). That was true before the
D-1 rounding change and is false since s55. The engine's own docstring is
explicit that round-at-END *"TRADES the exact re-sum property"*
(`engine.py:43-45`). Verified first-hand over 20,000 synthetic rows through
the real `engine.compute_amounts`:

```
worked row net_premium=1000.37 rate=29 tds=2 gst=18:
   gross_referral   245.85
   gst_amount        44.25
   tds_amount         4.92
   net_payable      285.19
   245.85 + 44.25 - 4.92 = 285.18   vs stored net_payable = 285.19

per-row re-sum mismatch: 6449 / 20000 rows (32.24%), max |delta| = 0.01
```

`_totals` sums the four columns independently, and the payout advice prints
all four - so an outbound document can already fail to foot by a few paise.
The net itself is right (it is summed from the authoritative per-row
`net_payable`); what is wrong is the stale claim and the fact that a partner
adding up the printed lines will sometimes not get the printed total.

This is a consequence of a finance-signed decision (D-1), so the resolution is
a finance question - does the DOCUMENT foot, or is each figure individually
accurate against the source sheet - not a unilateral code change. Logged, not
fixed. The suite cannot currently catch it: `tests_invoices._payable` builds
fixtures as `net_payable = g + x - t`, i.e. footing by construction.
