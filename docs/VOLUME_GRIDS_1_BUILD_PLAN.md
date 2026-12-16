# VOLUME-GRIDS-1 - volume-based and partner-specific grids: build plan

Date: 2026-12-14. **BUILT the same day on synthetic data (D-98); nothing from these books is loaded.** See "What is built" and "What is held".
Source: Pooja's mail (`correspondence/2026-12-10-pooja-mail-volume-grids-RAW.md`)
and the five workbooks in `client_data/grids_OND_2026-12-10/` (opened,
md5 taken, parsed). No timelines or cost here. The books are reviewed:
see "Review findings".

## What is built (2026-12-14, D-98)

- **The slab, per partner per insurer per month** (`volume_slabs`): fresh
  net premium from the month's uploads against the slab floors. Worked
  out live, never stored. Each insurer alone.
- **The conditions**: health share, motor share, health fresh mix. Not the
  claims ratio (D-97). Pocket is left out (D-101).
- **Settings** (`VolumeConfig`): three floors and four percents, dated,
  set by Finance or Admin on the screen, audited. No default in code.
- **Pricing**: the slab is a grid dimension (`commitment_slab`). The
  resolver asks `volume_slabs` for the policy's slab; the loader and the
  frozen engine are unchanged. Renewal and portability price whatever the
  slab is.
- **The screen**: Volume Slabs (rail, CONFIG). The settings, then each
  volume partner's conditions and insurer lines, with the reason for
  every hold.
- **The two slab sheets as data** (`grid_slab_specs`): every slab cell of
  both "Partner Slab Grid" sheets parses, md5 and anchors pinned. Health
  fresh at 10 lakh and above 52 cells; motor 120 cells. Proven on a
  synthetic sheet end to end: load, activate, price at the shown rate.
- **The whole volume health grid as data** (2026-12-15, D-102). Fresh
  below 10 lakh from the slab book (40 cells; Manipal 23.2% at No
  Commitment). Portability and renewal from the volume health book, only
  the rows and columns it shows (48 cells: Tata AIG renewal 12%, Niva
  Bupa 13%, 10% below 10 lakh; portability 0%). They carry no slab, so
  they price whatever the slab is.
- **One health grid from two files** (`grid_join`). The two halves are
  joined into one block before the draft step: 140 cells. A rate both
  files carry, or an insurer they put in different rows, is refused. The
  loader, the resolver and the engine are unchanged.
- **Life** for a volume partner: the one sheet the all-lines volume book
  shows. It is the July 85% life block, 216 of 216 cells.
- **Insurer names to the volume rows** (2026-12-15, `grid_name_maps`,
  table `health_volume_row`): 46 declared pairs. Each canonical name
  goes to the row the volume books list it in (Raheja with Manipal,
  Niva Bupa and IndusInd in the cluster). HDFC keeps the standard
  grid's plan rules, re-pointed row for row. Personal Accident has its
  own pair per insurer. Proven on the two real files: a policy named as
  the master names it prices at the rate the sheet shows. Chola has no
  health name in the master and holds.
  `map_grid_names` skips these pairs in a month with no volume grid.
- **The SBI / New India / United line by age** (2026-12-15). One row
  keyed on the standard grid's own age and sum-insured bands (D-86).
  Renewal 7 / 6 / 3 for under 45, 45 to 59, above 60; 3 below 10 lakh.
  Fresh 15 / 9 / 3 at 10 lakh and above. Fresh below 10 lakh holds (the
  sheet prints two figures). Age blank or exactly 60 holds. Only
  National has a declared name; SBI, New India and United hold.
- **Motor insurer lists** (2026-12-15). The motor slab sheet's own
  "CAT A - ..." and "CAT B - ..." cells are read into the table
  `motor_volume_category`; 17 declared names. Tata AIG private car OD
  prices 18.0 at No Commitment and 20.7 at Rs 2 lakh on the real file.
  Reliance, United and Chola have no declared name and hold.
- **Loaded from the screen** (2026-12-15, D-103). Grid Loads offers
  three volume layouts: health (two files, uploaded together), motor,
  life. The grid type `VOL_85` is made on the first stage. The DRAFT
  step puts the declared names on. Activate is Finance or Admin; motor
  needs its second key. Proven through the real endpoints on the four
  real files, test database only: 140 + 120 + 216 cells, policies price
  at the shown rates. A volume file that would change a list or band
  the standard grids read is refused at the DRAFT step.

- **Her answers of 2026-12-16 built the same day (D-105,
  VOLUME-RULES-1)**: a missed health or motor share reads the slab
  lines at No Commitment; the fresh mix is the whole health book;
  Life, SME and Travel with no volume grid of their own read the 85%
  grid (TYPE_2, same share checked, recorded as `grid_from`). Health
  and motor never fall back.

## What is held

Anything unanswered holds the policy with the reason; nothing is guessed.

| Held | Until |
|------|-------|
| Every volume partner's fresh health and motor policy | the seven settings are set (Pocket share is 0, D-101) |
| A health line whose whole-book fresh mix cannot be settled (unsure plan types straddle 30%) | the plan type is corrected |
| A line with a policy not settled as fresh, when it could change the slab | the plan type is corrected |
| A volume partner's fresh Personal Accident policy | a volume book shows a cell for it (G13, ours). The rate is settled: 15% (her 2026-07-10 answer) |
| A volume partner's Life, SME or Travel policy with no volume grid AND no ACTIVE 85% grid for it | the 85% grid is active (D-105) |
| Fresh below 10 lakh on the SBI / New India / United line | never read: two rows say "SI 10L and above", the third already covers below 10 lakh |
| A policy of SBI, New India, United or Chola (health); Reliance, United or Chola (motor) | the insurer has a name in the master and a declared pair |
| Activating the volume grids on their server | Rashi approved 2026-12-15 (D-104); waits on Srinivas's pull; theirs to press (D-103) |
| The BimaFirst / Pay Maaster grid | G11 |

Not built: the BimaFirst grid. No partner is on the volume grid type.

Round 3, three asks (Pocket dropped, D-101; SME / Travel added
2026-12-15), drafted, not sent:
`correspondence/2026-12-14-whatsapp-pooja-volume-grids-round3-DRAFT.md`.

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

**Two "85% for volume partner" books**: the July 85% book with the same
rates, health and motor rows regrouped, and a new Pocket sheet. Detail
under "Review findings".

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
| G1 | ANSWERED 2026-12-14 (D-97): the partner's fresh net premium with each insurer in the month. A row that names several insurers: each alone (G12, D-100) | Pooja |
| G2 | ANSWERED 2026-12-14 (D-97): November 2026 | Pooja |
| G3 | ANSWERED 2026-12-14 (D-97): one grid for both; Master Pay is PAY MAASTER FINTECH (pAY) | Pooja |
| G4 | ANSWERED 2026-12-14 (D-97): Concord checks the notes' conditions except the claims ratio | Pooja |
| G5 | ANSWERED 2026-12-14 (D-97): no, Pocket is not paid through Concord for now | Pooja |
| G6 | CLOSED 2026-12-15: Rashi approved the volume grids and the BimaFirst / Pay Maaster grid (D-104). It gated ACTIVATE on their server, not our build (D-103) | Rashi |
| G7 | CLOSED 2026-12-14: every slab cell is formatted 0.0%, so D-08 pays the one-decimal value shown (0.206975 is 20.7%) | Ours |
| G8 | CORRECTED 2026-12-14 (D-100): the second Tata AIG and Niva Bupa rows are HIDDEN rows. As the sheet shows, each sits in one row: Tata AIG renewal 12%, Niva Bupa 13% (10% below 10 lakh). CONFIRMED 2026-12-14 (D-102): "okay give as it shows" | Pooja |
| G9 | CORRECTED 2026-12-14 (D-100): the 27% sits in a Fresh column the 85% volume health sheet does not show. Fresh is the slab book (23.2%); it is not the 70% grid (22.0%). CONFIRMED 2026-12-14 (D-102): "go as per the grid shows. 23.2" | Pooja |
| G10 | BimaFirst grid: what the dates in its Age column mean. ANSWERED 2026-12-14 (D-102): vehicle age, 1 to 10 years and 1 to 3 years. The basis half is CLOSED, ours: car comprehensive is paid on OD - the vehicle matrix wins over a grid note (D-03, her 2026-07-11 answer 1.3), so its note 2 does not move it | Pooja |
| G11 | BimaFirst grid. Re-read 2026-12-15: seating IS on the policy (passenger count); vehicle age and fuel type are not. ANSWERED 2026-12-16 (D-106) except the segment: minimum missed and off the grid pay the 85% grid; vehicle age and fuel type are added to the policy file (we owe her the Excel); "General Central" is Generali Central; Niva Bupa 3.0 / 2.0 is in the plan name. What a "segment" is: she asked us to explain; reply drafted (`correspondence/2026-12-16-mail-pooja-reply-segment-meeting-DRAFT.md`). Nothing built | Pooja |
| G13 | Personal Accident FRESH for a volume partner: the slab book has no PA row and the volume health sheet hides its Fresh column (PA renewal 12% is shown). The RATE is settled, 15% (her 2026-07-10 answer, "all PA cases are handled as Fresh(15% and renewal 12%)") - not asked again. Open: no shown cell to load it from, and the loader refuses a hidden one; the policy holds until the file shows it | Ours |
| G14 | SME and Travel for a volume partner: their sheets are hidden in the all-lines volume book, which shows Life only. ANSWERED 2026-12-16 (D-105): SME, Travel and Life are paid on the 85% grid | Pooja |
| G12 | A health slab row names several insurers ("Manipal Cigna, Iffco Tokio, Tata AIG, Raheja"): is the commitment met with each insurer alone or with the row together. ANSWERED 2026-12-14 (D-100): separately, as built | Pooja |

G1 to G5 are back (D-97). G8, G9, G10 and G12 are the second round,
sent 2026-12-14 11:05 am:
`correspondence/2026-12-14-whatsapp-pooja-volume-grids-round2-SENT.md`.
Her reply 1:28 pm (D-100): G12 separately; G8 and G9 a screenshot;
G10 not answered. Reply with two pictures SENT 2026-12-14, not
answered yet:
`correspondence/2026-12-14-whatsapp-pooja-volume-grids-round2-reply-SENT.md`.

## Seams

- **(a)** A new rate basis is blessed calculation logic. It needs a
  sign-off and red-green proof against the books before any rate moves.
- **(c)** Loading the books and a rehearsal on real months each need a go.

## Review findings (2026-12-14; books opened and parsed, nothing loaded)

**CORRECTION 2026-12-14.** This review read hidden rows and columns as
live. In the 85% volume health sheet rows 8, 10 and 13 (Iffco Tokio,
Tata AIG, Nivabupa) are hidden, Fresh column C is hidden and Fresh
column G has zero width: it shows portability and renewal only. In the
all-lines 85% volume book every sheet but Life_Grids is hidden. Read
as shown, the two-row and the 27% findings below do not arise (G8,
G9). Since the same day the loader refuses a rate or an insurer
list on a cell the sheet does not show (`cell_not_shown`), so a book
shape for the volume books can only name rows the sheet shows.

**MOTOR RE-READ 2026-12-15, hidden state respected.** The motor finding
below was read off `Motor_ Grids` in the all-lines volume book. That
whole sheet is hidden (and inside it row 14 and columns F to R and V to
X). A volume partner's motor rates are the motor slab book's "Partner
Slab Grid" sheet, which hides no row and no column: 18 vehicle rows,
Cat A and Cat B, four slabs, 120 cells, declared and proven. That sheet
has no Go Digit two-wheeler TP row and no "CV - PCV - 3 Wheeler -
Shriram" row, and its Cat A list names Bajaj, IndusInd, Zuno and
Universal Sompo - so those three points hold on the shown sheet too.
"The GCV insurer rows are numbers, not text" was about the hidden sheet
only and falls away. The all-lines volume book shows ONE sheet,
Life_Grids; its Health, Motor, SME, Travel and Pocket sheets are all
hidden. Life, SME and Travel there read cell for cell as the July 85%
book (216, 36 and 1 cells, re-run 2026-12-15).

**Slab cells.** Every rate cell on both "Partner Slab Grid" sheets is
formatted 0.0% (health 104 cells, motor 120). Each is a formula: a hidden
input sheet x the 85% partner share. The 1.15 / 1.30 / 1.45 uplifts only
pre-fill that input; the book calls them "a pre-fill assumption, not a
rule". The slab books carry six hidden sheets each.

**The two 85% books through the July parser**, block by block, against
the pinned July 85% book:

- Travel 1 of 1, Life 216 of 216, SME 36 of 36 cells: same rate, same
  format, same cell.
- Health does not parse on the July shape (row labels changed). Read by
  label, every rate is the July rate. The names moved: row 7 is now
  "Manipal Cigna, Iffco Tokio, Tata AIG, Raheja" while Iffco Tokio and
  Tata AIG keep their own rows; Niva Bupa and IndusInd join the Star
  cluster while Niva Bupa keeps its own row. Tata AIG renewal shows 13%
  in one row and 12% in the other; Niva Bupa renewal 10% and 13%. The
  loader refuses an insurer in two rows (G8).
- Motor does not parse (rows moved). Read by label, every rate is the July
  rate. Gone: the Go Digit two-wheeler TP row (27%) and "CV - PCV - 3
  Wheeler - Shriram". Cat A adds Bajaj, IndusInd, Zuno and Universal
  Sompo. The GCV insurer rows are numbers now, not text.
- The "Health port renewal" book holds Health only, the same sheet.
- The Pocket sheet holds ranges ("45% - 65%"), not rates. Not loadable.

**Slab books against the 85% book.** For fresh at 10 lakh and above the
No Commitment column is the 85% rate as displayed (18.214 shows 18).
Below 10 lakh it is not: the slab book gives 0.8 x the fresh rate
(Manipal 23.2%), the 85% book gives 26.7% (G9). The motor slab book's
"Partner Slab Grid" sheet names Bajaj, IndusInd, Zuno and Universal
Sompo in Cat A, as the 85% book does; only its Read Me list leaves
them out (corrected 2026-12-14 on a second reading of cell C4).

**BimaFirst / Paymaster book.** Not the 85% shape: one rate per insurer
per line (two-wheeler TP, OD and comprehensive; car comprehensive; car
TP; school bus; three-wheeler TP; health for four insurers), 0.00% format.

- Far above the 85% book: two-wheeler TP 49 to 58.5% against 27%; school
  bus up to 71% against 42%.
- Against Bimafirst's asks of 2026-11-02: two-wheeler TP asked 60.5,
  given 49 to 58.5; two-wheeler OD asked 59.5, given 38 to 50; car asked
  26.5, given 16 to 29; Niva Bupa asked 31 to 33, given 28 to 30; Aditya
  Birla asked 31, given 28. Care is not on the grid.
- Against July incoming as read 2026-11-02 (a handful of policies): the
  grid pays ICICI two-wheeler TP 50.05% where incoming read 8%, Go Digit
  57.5% against 27%, Aditya Birla fresh 28% against a 15% base. Incoming
  for October to December is not held, so this is a flag, not a finding.
- Its note 2 puts every rate on net premium. For a car comprehensive
  policy the approved basis is the OD premium (D-03) (G10).
- The Age column of the car tables holds dates (1 Oct 2026, 1 Mar 2026);
  most likely "1-10" and "1-3" years turned into dates by Excel (G10).
- It needs fuel type (three-wheeler), seating (school bus) and a health
  product variant ("3.O", "2.O"), none of which a policy carries (G11).
- "General Central", SBI, Chola and United match no insurer in the local
  master.

## Next step

G1 to G5 answered 2026-12-14 (D-97,
`correspondence/2026-12-14-pooja-whatsapp-volume-grids-answers-RAW.md`).
The second round is fully answered (D-100, D-102). Send the third round
(three asks; sent 2026-12-15 in the consolidated mail). G6 is closed:
Rashi approved 2026-12-15 (D-104). The health, motor and
life shapes are declared and proven (2026-12-15), and the canonical
insurer names are mapped to the volume rows. The screen load is built
(D-103). Theirs, on their server, after Srinivas's pull: upload the
four files on Grid Loads for November, activate, move the partners to
"Volume partners (85%)" in the partner drawer, set the seven settings
on Volume Slabs. Each is a real-data act and none is ours.
