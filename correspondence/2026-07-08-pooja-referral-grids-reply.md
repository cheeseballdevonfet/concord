# Received: Pooja Shedge - Referral-fee grids + tier clarification (2026-07-08)

> EVIDENCE RECORD (received correspondence). This is the AUTHORITATIVE client/
> finance reply to the session-11 tier-clarification email
> (`correspondence/2026-07-06-finance-tier-clarification.md`, sent 2026-07-07).
> It is the reply the engine re-bless has been BLOCKED on. Source of truth for
> the numbers = the two attached PDFs under `client_data/` (protected read-only
> source drop). This file transcribes them for citation; where the PDF's visual
> table extracts AMBIGUOUSLY as text, the cell is marked [CONFIRM] rather than
> guessed (NO SILENT WRONG PAYOUT applies to transcription too).

## 1. The email (verbatim)

From: Pooja Shedge
Date: 2026-07-08 4:35 PM
To: Tanish; cc Rashi

> Dear Tanish,
>
> The referral rates are determined based on the Partner Type. Currently, we
> have two partner types:
>
> Partner Type 1 - 85% Slab
> Partner Type 2 - 70% Slab
>
> Each partner type has its own referral fee grid. For example, the referral
> rate for ManipalCigna is 29% for a Type 1 (85% Slab) partner, whereas it is
> approximately 23% for a Type 2 (70% Slab) partner.
>
> Accordingly, the applicable referral rate is selected based on the partner's
> assigned partner type. For your reference, I have attached the referral fee
> grids for both partner types. Please go through them and let me know if you
> have any questions.
>
> Regarding your queries:
>
> TDS: Yes, this is correct. TDS is 2% for organizations/GST-registered
> partners and 1% for individual partners.
>
> Tier Split: The current partner types are Type 1 (85% Slab) and Type 2 (70%
> Slab), as explained above.
>
> However, please note that the system should be designed with dynamic logic.
> At present, we have only these two partner slabs (70% and 85%), but in the
> future we may introduce additional partner slabs. Each new slab will have its
> own referral fee grid. Therefore, the referral rate should always be
> determined dynamically based on the partner type rather than being hardcoded
> for only two slabs.
>
> Please let me know if you need any further clarification.
>
> Thanks & Regards,

## 2. Attachments (source PDFs, `client_data/`)

- `Referral Grids July  for Health, Motor, Life, SME , Travel 2026_085_040626 (2).pdf`
  = **Partner Type 1 (85% slab)** grid (filename "085" = 85 slab). 5 pages.
- `Referral Grids July for Health, Motor, Life, SME , Travel 2026_07 _040626 (1).pdf`
  = **Partner Type 2 (70% slab)** grid (filename "07" = 70 slab). 5 pages.

Both PDFs cover the SAME five products, one page each: Health (p1), Travel
(p2), Life (p3), Motor (p4), SME (p5). The two grids are INDEPENDENTLY
AUTHORED (Type-1 uses whole-percent cells, Type-2 uses one-decimal cells);
Type-2 approximates Type-1 x (70/85) but is rounded per-cell, so Type-2 must
NOT be derived by formula - both grids are loaded verbatim.

## 3. What the numbers confirm (arithmetic check)

Type-2 ~= Type-1 x (70/85 = 0.8235), rounded per cell. Examples (Fresh, SA>=10L):

| Insurer        | Type 1 (85%) | x 70/85 | Type 2 (70%) grid |
|----------------|--------------|---------|-------------------|
| Manipal Cigna  | 29%          | 23.9%   | 24.0%             |
| Iffco Tokio    | 29%          | 23.9%   | 24.0%             |
| ICICI          | 26%          | 21.4%   | 21.5%             |
| Nivabupa       | 18%          | 14.8%   | 15.0%             |
| Bajaj Allianz  | 21%          | 17.3%   | 17.0%             |
| HDFC Optima    | 21%          | 17.3%   | 17.5%             |
| Care           | 12%          |  9.9%   | 10.0%             |

=> The "85% / 70% slab" IS the partner tier, and it is EXPRESSED AS WHICH GRID
you read. The grid rate is the FINAL referral rate for that partner type. There
is NO separate tier multiplier to apply on top (applying one would double-count).

## 4. HEALTH grid (p1) - transcription

Rate depends on: insurer, transaction type (Fresh / Portability / Renewal),
Sum-Assured band (Rs.10L & More | Rs.10L & Below), and - for the SBI/New India/
United cluster - an AGE x SA sub-matrix. Portability = 0% for every listed row.

Format: `Fresh / Portability / Renewal` per SA band. T1 = 85% grid, T2 = 70% grid.

| Insurer / row | T1 [SA>=10L] | T1 [SA<10L] | T2 [SA>=10L] | T2 [SA<10L] |
|---|---|---|---|---|
| Manipal Cigna | 29/0/12 | 27/0/12 | 24.0/0/10.0 | 22.0/0/10.0 |
| Iffco Tokio | 29/0/12 | 22/0/12 | 24.0/0/10.0 | 18.0/0/10.0 |
| Tata AIG | 29/0/13 | 26/0/13 | 24.0/0/10.5 | 21.5/0/10.5 |
| ICICI | 26/0/7 | 22/0/7 | 21.5/0/6.0 | 18.5/0/6.0 |
| Nivabupa | 18/0/10 | 16/0/7 | 15.0/0/8.0 | 13.0/0/6.0 |
| Bajaj Allianz | 21/0/13 | 18/0/10 | 17.0/0/10.5 | 15.0/0/8.0 |
| HDFC Optima Secure | 21/0/3 | 17/0/3 | 17.5/0/2.8 | 14.0/0/2.8 |
| HDFC (Other than OS) | 17/0/3 | 13/0/3 | 14.0/0/2.8 | 10.5/0/2.8 |
| HDFC Non-Pref (Non-Deductibles) Optima Secure | 17/0/3 | 9/0/3 | 14.0/0/2.8 | 7.0/0/2.8 |
| HDFC Non-Pref (Non-Deductibles) other than OS | 13/0/3 | 0/0/3 | 10.5/0/2.8 | 0.0/0/2.8 |
| Star Health, Kotak, Universal Sompo, Go Digit, Chola, Magma, Zuno, Future Generali, Royal, Raheja | 18/0/13 | 15/0/10 | 14.5/0/10.5 | 12.0/0/8.0 |
| Aditya Birla, Liberty | 12/0/7 | 12/0/7 | 10.0/0/6.0 | 10.0/0/6.0 |
| Care | 12/0/12 | 12/0/12 | 10.0/0/10.0 | 10.0/0/10.0 |

Additional health rules (from the same page):
- HDFC Non-Preferred (Deductibles) = 15% (flat note; band mapping [CONFIRM]).
- **Care: Renewals for Ages 60 and above = 6%** (age override).
- **SBI, New India, United** = an AGE x SA sub-matrix: rows are "AGE <45 & SA>=10L",
  "AGE 45-59 & SA>=10L", "AGE >60 AND/OR SA<10L". Text extraction of the exact
  cells is AMBIGUOUS. [CONFIRM against the source PDF - T1 fragments seen:
  15/0/7, 3/0/3, 9/0/6; T2 fragments: 12/0/6, 2.5/0/2.5, 7/0/5.]
- **Personal Accident (PA)**: Fresh/Renewal only. T1 = 15% / 12%; T2 = 12% / 10%.
- Note: **Individual Personal Accident policy = 5%** (overrides the PA row).

Health page notes (both grids):
1. Any code-change case: renewal payout for the 1st year is NIL; subsequent
   renewals as per grid.
2-4. Referral-fee architecture reviewed/revised periodically; variable fee
   applies only to the scheme/period's new premium; quarters = financial quarters.
5. Eligibility: fees paid only where Min 30% Fresh Premium business and Max 70%
   Renewal/Porting in a FY, AND Min 7.50% Fresh business in a quarter.
6. **All rates are inclusive of GST and are applicable on the net premium amount.**
7. **Payouts lower by 5% absolute on EMI & Discounted plans.**
8. Individual PA policy = 5%.
9. **50/50 renewal hold**: if business is only renewals, payout = 50% of total,
   remaining 50% held until 7.5% Fresh business of the partner's total business
   is achieved quarterly.
10. Renewals done independently by partners must be informed by the 20th of the
    month to be included in payout; later additions excluded.
11. Manual services (other than portal services) are subject to charges.

## 5. TRAVEL grid (p2)

Flat rate for Domestic & International Travel, insurers = HDFC, Tata AIG,
Reliance, Royal Sundaram, United India, National, New India, Care.
- **Type 1 (85%) = 12%. Type 2 (70%) = 10.0%.**
Notes: rates inclusive of GST on net premium; -5% absolute on EMI/discounted;
same quarter/eligibility notes as Health.

## 6. LIFE grid (p3)

Rate depends on: insurer + category, Type of Plan (Pure Term / Savings-Investment
/ Annuity-Pension), and **Premium Paying Term (PPT) band** (columns: 0, 5, 6, 7,
8, 9, 10-14, 15+), plus a separate **Renewals** rate column. The PPT matrix is
IDENTICAL across T1 and T2 in the extracted text (Life appears NOT tier-scaled -
[CONFIRM] whether Life uses one grid for both partner types).

Fresh referral % by PPT band [0 | 5 | 6 | 7 | 8 | 9 | 10-14 | 15+] ; Renewals:
- ICICI Pru Term (Ex. Online): 0 | 28 | 32 | 32 | 32 | 32 | 41 | 41 ; Ren 0.75
- HDFC Life Term: 0 | 28 | 32 | 32 | 32 | 32 | 36 | 36 ; 0.75
- TATA AIG Term (Ex. Online): 0 | 28 | 32 | 32 | 32 | 32 | 36 | 36 ; 0.75
- Axis Max Term: 0 | 11.5 | 11.5 | 11.5 | 11.5 | 11.5 | 25 | 30 ; 0.75
- Bajaj Allianz Term (SPG/SPGROP/ETOUCH): 0 | 35 | 36 | 36 | 36 | 36 | 41 | 42 ; 0.75
- SBI Life Term (Ex. Online): 0 | 7 | 7 | 7 | 7 | 7 | 15 | 22 ; 1.50
- ICICI Pru Par & Non-Par: 0 | 22.5 | 27 | 31 | 36 | 40 | 46 | 54 ; 0.75
- ICICI Pru GPP Flexi: 0 | 17 | 21 | 24 | 27 | 31 | 35 | 40 ; 0.75
- HDFC Life Par & Non-Par / GPP Flexi: 0 | 20 | 22 | 25 | 35 | 35 | 45 | 45 ; 0.75
- TATA AIG Par & Non-Par / GPP Flexi: 0 | 20 | 22 | 25 | 35 | 35 | 45 | 45 ; 0.75
- Axis Max Par & Non-Par / GPP Flexi: 0 | 16 | 18 | 20 | 25 | 26 | 30 | 30 ; 0.75
- Bajaj Allianz Par & Non-Par: 0 | 22.5 | 27 | 31 | 36 | 40 | 46 | 54 ; 0.75
- Bajaj Allianz GPP Flexi: 0 | 17 | 21 | 24 | 27 | 31 | 35 | 40 ; 0.75
- SBI Life Par & Non-Par / GPP Flexi: 0 | 7 | 7 | 7 | 7 | 7 | 15 | 22 ; 1.50
- (Annuity/Pension) ICICI/HDFC/TATA/Bajaj RP Annuity: 1 across all bands ; 0.75
- Axis Max RP Annuity: 1 | 4 | 4 | 4 | 4 | 4 | 4 | 4 ; 0.75
- SBI Life RP Annuity: 0 | 0.75 across bands ; 1.50

PLUS (incremental benefits) - Quarterly Insurance Premium -> incremental referral
fee (except renewals): <=50k = 0.25% ; 50k-1L = 0.35% ; 1L-1.5L = 0.45% ;
1.5L-2L = 0.75% ; 2L-2.5L = 0.95% ; 2.5L-3L = 1.15% ; 3L-4L = 1.35% ; 4L-5L = 1.75%.

## 7. MOTOR grid (p4) - resolves OQ-8 basis at cell level

Two insurer-group columns **Cat A** / **Cat B** (Cat A = Go Digit, Tata, Kotak,
Reliance, HDFC, ICICI ; Cat B = Iffco Tokio, New India, United, Chola, Magma,
Future Generali, National). Rate by **vehicle type**:

| Vehicle type | T1 CatA | T1 CatB | T2 CatA | T2 CatB |
|---|---|---|---|---|
| 4W-PVT (OD / Bundle / Comprehensive) | 18 | 11 | 15 | 9 |
| 4W-PVT (TP only) | 36 | 2 | 30 | 2 |
| 2W-PVT (OD / Bundle / Comprehensive) | 18 | 11 | 15 | 9 |
| 2W-PVT (TP only) | 27 | 2 | 22 | 2 |
| 2W-PVT (TP 'Motor Bike') - Go Digit | 27 | - | 23 | - |
| PVT - Miscellaneous | 11 | 5 | 9 | 4 |
| PCV School Bus | 39 | 33 | 32 | 27 |
| PCV - 3 Wheeler - Royal Sundaram | 18 | - | 15 | - |
| CV - Non Carrier | 13 | 9 | 11 | 7 |
| CV - GCV (Other) | 9 | 5 | 7 | 4 |
| CV - GCV - Tata, Reliance | 22 | 22 | 18 | 18 |
| CV - GCV - Go Digit | 30 | 30 | 25 | 25 |
| CV - GCV - Royal Sundaram | 27 | 27 | 22 | 22 |
| CV - GCV - HDFC | 26 | 26 | 21 | 21 |
| CV - PCV (4 to 6 Passengers) | 15 | 7 | 12 | 6 |
| CV - PCV (6 and above Passengers) | 9 | 5 | 7 | 4 |
| CV - Miscellaneous | 9 | 4 | 7 | 3 |

Motor notes (authoritative OD/TP basis - matches the 2026-07-06 finance matrix):
- **For OD + TP policies, payout is calculated ONLY on the OD component. For
  TP-only policies, on the net premium.**
- Rates inclusive of GST on net premium; -5% absolute on EMI/discounted.
- School Bus and CV Cat B rates depend on insurer discounts -> subject to change.

## 8. SME grid (p5)

One insurer list (Bajaj Allianz General, Reliance, Go Digit, Chola, HDFC, ICICI,
Liberty, Kotak, Tata AIG, Royal Sundaram, SBI General, Universal Sompo, Magma,
Iffco Tokio, United India, New India). Two columns **Cat A** / **Cat B**. Rate by
segment/sub-segment:

| Segment / sub-line | T1 CatA | T1 CatB | T2 CatA | T2 CatB |
|---|---|---|---|---|
| PROPERTY - Fire (Preferred/Referred) | 15 | 10 | 12 | 8 |
| PROPERTY - Fire (Decline) | 5 | 5 | 4 | 4 |
| PROPERTY - Mega | 7 | 5 | 6 | 4 |
| PROPERTY - IAR | 7 | 5 | 6 | 4 |
| ENGINEERING - CAR/EAR (SA < 500Cr) | 15 | 10 | 12 | 8 |
| ENGINEERING - CAR/EAR (SA > 500Cr) | 7 | 5 | 6 | 4 |
| ENGINEERING - CPM (upto 10Cr) | 7 | 5 | 6 | 4 |
| ENGINEERING - CPM (> 10Cr) | 5 | 5 | 4 | 4 |
| EMPLOYEE BENEFIT - GMC/GPA/GTLI | 5 | 5 | 4 | 4 |
| EMPLOYEE BENEFIT - Tata AIG GMC | 6 | - | 5 | - |
| EMPLOYEE BENEFIT - HDFC GMC | 9 | - | 7.5 | - |
| LIABILITY - Liability (ALL) | 15 | 10 | 12 | 8 |
| LIABILITY - Aviation | 7 | 5 | 6 | 4 |
| LIABILITY - Trade Credit | 7 | 5 | 6 | 4 |
| MARINE - Marine (Specific, Open, STOP) | 13 | 10 | 11 | 8 |
| MISC - Burglary | 13 | 7 | 11 | 6 |
| MISC - Other Misc | 13 | 10 | 11 | 8 |
| MISC - Special (PET & others) | 7 | 5 | 6 | 4 |
| Jewellers Block Policy (Iffco Tokio / ICICI Lombard) | 16 | 19 | 13 | 16 |

SME notes: All other HDFC policies = 5%. Grid varies with risk/discounts. No
payout on terrorism. Cases >= INR 10 Lakh premium: one-to-one on email with SIBL
team. Declined cases = NIL. Undisclosed/referred segments: case-by-case. Rates
inclusive of GST on net premium; -5% absolute on EMI/discounted.

## 9. Deltas vs the current platform (for scoping)

1. **Tier is baked into the per-partner-type grid** (RESOLVES engine re-bless Q1):
   drop the engine's separate `x tier_pct` factor - it double-counts. (seam (a))
2. **Grid rates are GST-inclusive** (corroborates Q2 / the 2026-07-06 `/1.18`):
   every page says "rates inclusive of GST, applicable on net premium". (seam (a))
3. **Partner-type -> slab mapping is FLIPPED vs `PROPOSAL.md` sec 5 + the session-9
   standing note** (repo: Type 1 = 70%, Type 2 = 85% ; email: Type 1 = 85%,
   Type 2 = 70%). MUST be reconciled before any grid is loaded. [CONFIRM]
4. **The grid is multi-dimensional and product-shaped** - the current single
   `RateGrid.rate` keyed by (product, segment, insurer, partner_type,
   sum_insured_band) CANNOT represent: Health Fresh/Port/Renewal x SA-band x age;
   Life PPT-band x plan-type x fresh/renewal + incremental slabs; Motor CatA/B x
   vehicle-type + OD/TP basis; SME CatA/B x segment/sub-line. (This is GAP-S2c,
   now central + expanded. seam (a) resolution keying.)
5. **Cross-cutting rules not yet modelled**: -5% absolute for EMI/discounted;
   Individual PA = 5%; code-change 1st-year renewal = NIL; SME declined = NIL /
   terrorism = NIL / >=10L = manual; minimum-business eligibility (30% fresh /
   quarterly 7.5%); Portability column = 0% (confirm intent).
6. **Renewal 50/50 hold now has a stated rule** (GAP-S1b): 50% held until 7.5%
   fresh business achieved quarterly - a partner/quarter-level gate, not per-record.
7. **Dynamic partner slabs**: the two-value `PartnerType` enum must become
   data-driven (N slabs, each with its own grid) - future slabs are DATA, not code.
8. **PDF extraction is ambiguous** for the visually-structured cells (Health
   SBI/NI/United age matrix): faithful capture needs structured data entry with
   human verification, or the client supplying structured (Excel) grids. Naive
   auto-parse of these PDFs would silently mis-key rates.
