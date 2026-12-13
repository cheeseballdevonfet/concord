# VOLUME-GRIDS-1 - volume-based and partner-specific grids: build plan

Date: 2026-12-14. Nothing is built and nothing from these books is loaded.
Source: Pooja's mail (`correspondence/2026-12-10-pooja-mail-volume-grids-RAW.md`)
and the five workbooks in `client_data/grids_OND_2026-12-10/` (opened,
md5 taken). No timelines or cost here. The review is NOT complete: see
"Not done yet".

## What she asked

New grids for SaaS partners except XLNC and Money2me:

1. **Volume-based grids**: the rate depends on the partner's business in
   the month.
2. **Partner-specific grids** for two new partners, BIMafirst and Master
   Pay.

## What the books say

**Health and Motor slab grids** ("Partner Slab Grid" sheet, one book each):

- Four slabs: No Commitment, Rs 2 lakh, Rs 5 lakh, Rs 10 lakh.
- Health: a FRESH rate per insurer block at each slab, for sum insured
  10 lakh and above; below 10 lakh is 0.8 x that rate. Renewal and
  portability do not move with the slab.
- Motor: a rate per vehicle row for Cat A and Cat B insurers at each slab.
  Some rows are static (no uplift).
- Slab rates are formulas: standard rate x 1.15 / 1.30 / 1.45, so cells
  show values like 0.206975.
- The notes add gates: Health at least 20% of the partner's book, Motor
  20%, Pocket 10%; fresh to port/renewal mix at least 30:70 or the
  partner drops to No Commitment; a claims-ratio cut; renewals-only
  partners get 50% now and 50% held.

**Two "85% for volume partner" books**: the July 85% book reshaped. Health
insurers regrouped; a new Pocket Insurance block and sheet; the motor
Cat A list now names Bajaj, IndusInd, Zuno and Universal Sompo; the Go
Digit two-wheeler TP special row appears gone; SME columns moved by two.

**BimaFirst / Paymaster book**: one sheet, one grid, with a minimum fresh
business of Rs 2 lakh per segment, per insurer, per month.

## What it changes in Concord

- Today a partner has ONE grid type per period (TYPE_1 / TYPE_2,
  `partner_slabs.slab_for`) and a policy's rate does not depend on other
  policies. A volume slab makes the rate depend on the partner's month.
- So the rate for a month is only final when the month's business is
  loaded. The run needs a step that works out each partner's slab (per
  insurer block, if that is the basis) before pricing, and shows it.
- New grid types are DATA, loaded through the grid loader with a declared
  shape (`grid_parse_specs`) and proven by the oracle (`grid_proof`).
  The four-slab axis is a new dimension.
- The gates need figures Concord does not hold (claims ratio). Either she
  sets the slab each month, or the gate stays outside Concord.
- The Grid API (GRID-API-1) can only show the No Commitment rate until the
  slab is known, and must say so.
- Partner master: Hansol Fintech (code BIMAFIRS) was already there; PAY
  MAASTER FINTECH PRIVATE LIMITED (code pAY) came in with the 2026-12-14
  partner sync.

## Gates - close before build starts

| # | Gate | Owner |
|---|------|-------|
| G1 | What sets the slab: the mail says the partner's total net premium in the month; the grid notes say fresh premium with that insurer or insurer block | Pooja |
| G2 | The first month these grids apply to (the books are dated 6 Nov 2026; October is already run) | Pooja |
| G3 | One grid for both BIMafirst and Master Pay? Is Master Pay = PAY MAASTER FINTECH (pAY)? | Pooja |
| G4 | Who applies the gates in the notes (book share, 30:70 mix, claims ratio): Concord, or she sets the slab each month | Pooja |
| G5 | Is Pocket paid through Concord at all (its rates are "as discussed with your RM") | Pooja |
| G6 | Rashi's approval, asked for in the mail | Rashi |
| G7 | Displayed-value rule (D-08) for formula cells like 0.206975: the cell formats are not checked yet | Ours |

## Seams

- **(a)** A new rate basis is blessed calculation logic. It needs a
  sign-off and red-green proof against the books before any rate moves.
- **(c)** Loading the books and a rehearsal on real months each need a go.

## Not done yet

- A semantic comparison of the two volume-partner 85% books against the
  loaded TYPE_2 grid, through the parser (only a cell-by-cell diff exists).
- The number formats of the slab cells (G7).
- The BimaFirst / Paymaster book against the 2026-11-02 Bimafirst rates
  (`correspondence/2026-11-02-pooja-mail-bimafirst-rates-RAW.md`).

## Next step

Put G1 to G5 to Pooja
(`correspondence/2026-12-14-whatsapp-pooja-volume-grids-asks-DRAFT.md`).
