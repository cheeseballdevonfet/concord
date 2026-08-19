# Pooja's answers, 2026-08-19 - the PA line and the zero-premium row

> **RECEIVED 2026-08-19**, from Pooja to Tanish (message + one screenshot of
> the health grid, with the Personal Accident block at the foot of the grid
> circled). Answers the last two of the four items restated in
> `2026-08-15-concord-status-and-open-items-SENT.md`.
>
> **NOTHING HAS BEEN APPLIED.** Both answers change which grid row prices a
> policy (seam (a)) on the live July book (seam (c)). This file records what
> was said and what it settles; it is not a change.

## Verbatim

> "Whether the Tata AIG group personal accident policy takes the Tata AIG
> line. vv__PA policy will take health Grid PA section in the end of the Grid
>
> Policy 7700057776 - dated 3 July 2025, with a zero premium. ---Correct its
> a Multi year renewal policy whose payout already. So 0 given"

The screenshot shows the health grid's closing block - `Personal Accident` /
`PA`, `Fresh 12.0%`, `Renewal 10.0%` - ringed by hand.

## 1. Group Personal Accident - answered, and NOT the way we inferred

D-16 recorded an INFERENCE: that her 2026-08-14 line *"For Tata AIG, it will
be the Tata AIG line"* also covered Group Personal Accident, and the SME
`TATA_AIG_GMC` row was therefore the likely home for `0239922493`
(Rs 30,508.47). It was deliberately left unapplied pending one confirming
line. **The confirming line says something different**: a PA policy prices on
the HEALTH grid's PA row, not on an SME line at all.

This is why the row was left out of `sme_sub_line_map` on 2026-08-14. Had the
inference been applied, the policy would have priced on the wrong grid.

**Measured, not assumed** (local database, this session):

| | |
|---|---|
| Policy | `0239922493` |
| Partner | Money2me Finance Private Limited |
| Insurer | Tata AIG General Insurance Company Limited |
| `type_of_policy` | `Group Personal Accident` |
| `plan_type` | `Fresh` |
| Net premium | Rs 30,508.47 |
| Today | `product=SME`, HOLD, `[DIMENSION] no cell is fully derivable` |

The health grid already carries the row she circled, on both partner books:

```
slab TYPE_1 (70%)  ROW_PA  FRESH 12.0000  RENEWAL 10.0000   <- the circled cell
slab TYPE_2 (85%)  ROW_PA  FRESH 15.0000  RENEWAL 12.0000
```

Money2me resolves to **TYPE_2** (`PartnerSlabAssignment`, source=ASSIGNMENT),
so this policy prices on the 85% book's PA cell, 15.0000 - the two books
differing per cell is the blessed design (D-05 / D-08), not a discrepancy with
her screenshot.

**The act this implies is OURS and is the travel-reclassification shape
(D-17), not an SME mapping**: the policy has to leave SME for HEALTH, which
`ingestion.TYPE_OF_POLICY_PRODUCT_OVERRIDES` does at the front door for the
next book, plus a one-row correction for the row already ingested. It needs
Tanish's seam (a) + (c) go and its own dry run. NOT taken here.

**Predicted effect when it lands** (stated in advance so it can be checked):
priced 40 -> 41, held 102 -> 101, and **partners stays 15** - Money2me already
has a priced July record (`0239922157`, Rs 22,993.39 net payable), so no new
partner joins the payable set. The rupee figure is deliberately not predicted:
it comes off the engine, not off arithmetic done here.

## 2. Policy `7700057776` - answered: zero is correct

Her answer: it is a multi-year RENEWAL whose payout was already taken in an
earlier year, so nothing is due now.

Measured: `7700057776`, Prithvi Money IMF Pvt. Ltd, Tata AIG, `Fire
Insurance`, `plan_sub_type` MULTI- YEAR, issue date **2025-07-03**, net
premium **0.00**. It holds today on `No TDS % configured for
tds_basis=ORGANISATION on-or-before 2025-07-03` - the 2025 issue date sitting
before any configured TDS row, not the SME mapping.

So the zero is CONFIRMED CORRECT and the row needs a disposition that says so
rather than a rate. Prithvi Money already has priced July records, so closing
this one moves no partner count either.

## What these two answers do NOT settle

- **Fresh multi-year - CORRECTED 2026-08-19 (revision 2).** This section
  first said the whole question was still open and would be "put to her
  afresh". Half of that was wrong: she had ALREADY given the RULE on
  2026-08-11 (item 21, verbatim *"will come under Fresh. And the net premium
  will be divided by the tenure of the policy(e.g Tenure)"*), now registered
  as D-25. It was missed because that mail is filed as
  `correspondence/11jul2026_mail.md` - a July filename on an 11-August mail.
  What is genuinely open is the TENURE NUMBER for `2800000046893900 000`
  (Rs 62,221), which is nowhere we can reach: `PT` and `PPT` are empty on all
  252 rows and the remark column that was to carry it is not in our copy. The
  mail now asks for that number, not for the rule.
- Nothing here touches motor, the HDFC ERGO health rows, the zero-rate
  portability trio, the unreadable date, the partner details, the GST
  registration or the payment terms. All 13 of those remain open and are the
  content of `2026-08-19-consolidated-queries-DRAFT.md`.
