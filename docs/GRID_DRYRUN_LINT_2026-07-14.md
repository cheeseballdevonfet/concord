# Grid workbook DRY-RUN lint report (S-3, GAP-S2i preview)

Generated 2026-07-14 by `manage.py grid_dryrun_lint` (pre-bless groundwork sprint).

**Seam statement:** parse -> lint -> report ONLY. NO grid was loaded, NO row persisted, nothing blessed or frozen; the real books were opened READ-ONLY. Loading stays gated on the OQ-15 written answers (seam (a)).

Only the primary partner-grid blocks are parsed; every other block is ENUMERATED with its reason - WHICH block/month is in force is exactly what OQ-15 asks finance, never guessed here.

## 85pct book (May-June, file 2026_07 (1))

Sheets: `Health_Regular`, `Travel_Grids`, `Life_Grids`, `Life_Regular`, `Motor_ Grids`, `SME Grids` (hidden: `Life_Regular`)

- **INFO** `hidden_sheet` at `85pct book (May-June, file 2026_07 (1))!Life_Regular`: sheet 'Life_Regular' is HIDDEN but parsed like any other - hidden is not deleted

### `health_main` (HEALTH) - PARSED

- cells: 90 (absent: 0, unparseable: 0, text-rate: 1); membership entries: 22
- rate span: 0% .. 29.14285714285713700%

- **WARN** `rate_exceeds_4dp` at `Health_Regular!C7`: rate 29.14285714285713700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E7`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G7`: rate 26.7142857142857100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I7`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C8`: rate 29.14285714285713700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E8`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G8`: rate 21.85714285714285600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I8`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C10`: rate 29.14285714285713700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G10`: rate 26.10714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C11`: rate 26.10714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E11`: rate 7.28571428571428400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G11`: rate 22.46428571428571200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I11`: rate 7.28571428571428400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C13`: rate 18.21428571428571300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E13`: rate 9.71428571428571400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G13`: rate 15.78571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I13`: rate 7.28571428571428400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C14`: rate 20.64285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G14`: rate 18.21428571428571300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I14`: rate 9.71428571428571600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C16`: rate 21.24999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E16`: rate 3.399999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G16`: rate 16.99999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I16`: rate 3.399999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C17`: rate 16.99999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E17`: rate 3.399999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G17`: rate 12.74999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I17`: rate 3.399999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C19`: rate 16.99999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E19`: rate 3.399999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G19`: rate 8.49999999999999800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I19`: rate 3.399999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C20`: rate 12.74999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E20`: rate 3.399999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I20`: rate 3.399999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C22`: rate 17.60714285714285500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G22`: rate 14.5714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I22`: rate 9.71428571428571600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C24`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E24`: rate 7.28571428571428400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G24`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I24`: rate 7.28571428571428400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C25`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E25`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G25`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I25`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C30`: rate 14.5714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E30`: rate 7.28571428571428400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G30`: rate 3.035714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I30`: rate 3.035714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E33`: rate 6.07142857142857100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C36`: rate 14.57142857142856900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!D36`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **INFO** `text_rate_extracted` at `Health_Regular!B18`: extracted from text 'HDFC :Non Prefered(Deductibles) - 15%'

### `travel_main` (TRAVEL) - PARSED

- cells: 1 (absent: 0, unparseable: 0, text-rate: 0); membership entries: 8
- rate span: 12.14285714285714300% .. 12.14285714285714300%

- **WARN** `rate_exceeds_4dp` at `Travel_Grids!D6`: rate 12.14285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED

### `life_main` (LIFE) - PARSED

- cells: 216 (absent: 0, unparseable: 0, text-rate: 0); membership entries: 24
- rate span: 0% .. 53.9999999999999900%

- **WARN** `rate_exceeds_4dp` at `Life_Grids!J8`: rate 41.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K8`: rate 41.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!G11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E12`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J12`: rate 41.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J13`: rate 15.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K13`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E15`: rate 22.50000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K15`: rate 53.9999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E16`: rate 16.99999999999999800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F16`: rate 21.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J16`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F17`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H17`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I17`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F18`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H18`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I18`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F19`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H19`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I19`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F20`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H20`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I20`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E21`: rate 15.99999999999999800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E22`: rate 15.99999999999999800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E23`: rate 22.50000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K23`: rate 53.9999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E24`: rate 16.99999999999999800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F24`: rate 21.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J24`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J25`: rate 15.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K25`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J26`: rate 15.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K26`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED

### `motor_main` (MOTOR) - PARSED

- cells: 37 (absent: 3, unparseable: 0, text-rate: 5); membership entries: 15
- rate span: 0% .. 42.00%

- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!C6`: rate 18.21428571428571300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D6`: rate 10.92857142857142800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!C7`: rate 36.42857142857142700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D7`: rate 2.428571428571428500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!C9`: rate 18.21428571428571300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D9`: rate 10.92857142857142800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!C10`: rate 26.7142857142857100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D10`: rate 2.428571428571428500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!C13`: rate 10.92857142857142800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D13`: rate 4.85714285714285600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D16`: rate 32.78571428571428500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!C18`: rate 18.21428571428571300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!C20`: rate 13.35714285714285600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D22`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D23`: rate 21.85714285714285600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D24`: rate 30.35714285714285500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D25`: rate 26.7142857142857100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D26`: rate 25.49999999999999500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D29`: rate 7.28571428571428400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D30`: rate 4.85714285714285600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D31`: rate 3.64285714285714300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **INFO** `text_rate_extracted` at `Motor_ Grids!C11`: extracted from text 'Go Digit - 27%'
- **INFO** `text_rate_extracted` at `Motor_ Grids!C23`: extracted from text 'Tata, Reliance - 22%'
- **INFO** `text_rate_extracted` at `Motor_ Grids!C24`: extracted from text 'Go Digit- 30%'
- **INFO** `text_rate_extracted` at `Motor_ Grids!C25`: extracted from text 'Royal - 27%'
- **INFO** `text_rate_extracted` at `Motor_ Grids!C26`: extracted from text 'HDFC - 26%'

### `sme_main` (SME) - PARSED

- cells: 36 (absent: 2, unparseable: 0, text-rate: 0); membership entries: 16
- rate span: 4.85714285714285700% .. 19.42857142857142800%

- **WARN** `rate_exceeds_4dp` at `SME Grids!C7`: rate 14.5714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D7`: rate 9.71428571428571600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C8`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D8`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C9`: rate 7.28571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D9`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C10`: rate 7.28571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D10`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C13`: rate 14.5714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D13`: rate 9.71428571428571600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C14`: rate 7.28571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D14`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C15`: rate 7.28571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D15`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C16`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D16`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C19`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D19`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C20`: rate 6.071428571428571400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C21`: rate 9.10714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C24`: rate 14.5714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D24`: rate 9.71428571428571600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C25`: rate 7.28571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D25`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C26`: rate 7.28571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D26`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C29`: rate 13.3571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D29`: rate 9.71428571428571600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C32`: rate 13.35714285714285600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D32`: rate 7.28571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C33`: rate 13.3571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D33`: rate 9.71428571428571600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C34`: rate 7.28571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D34`: rate 4.85714285714285700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C37`: rate 15.78571428571428600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D37`: rate 19.42857142857142800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED

### `health_large_n` (HEALTH) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Health_Regular!N2`: health_large_n: Large Partner block #1; in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `health_large_w` (HEALTH) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Health_Regular!W2`: health_large_w: Large Partner block #2 (duplicate title); in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `health_feb_changes` (HEALTH) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Health_Regular!AM2`: health_feb_changes: the "Feb Grid changes" strip (incl. the HDFC "all" sub-blocks AK/AU); month-applicability is OQ-15(a)

### `life_second_matrix` (LIFE) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Life_Grids!?`: life_second_matrix: second Life matrix at O..Y (higher rates, unlabelled ownership) + the AB..AJ delta strip; in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `life_plus_additive` (LIFE) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Life_Grids!B36`: life_plus_additive: the Life PLUS quarterly additive is a RATE_DELTA rule family, not grid cells; finance 3.2: may be scrapped - deliberately not modelled yet

### `life_hidden_regular` (LIFE) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Life_Regular!B1`: life_hidden_regular: HIDDEN sheet duplicating Life_Grids with DIVERGING values (e.g. Term PPT-5 differs); in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `motor_second_block` (MOTOR) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Motor_ Grids!J4`: motor_second_block: partial second motor block at J..L (own Cat A/B lists incl. Bajaj/Oriental); in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `sme_large` (SME) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `SME Grids!F2`: sme_large: Large Partner SME block; in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `health_second_partner_grid` (HEALTH) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Health_Regular!BE2`: health_second_partner_grid: 85-book-only SECOND "Partner Health Grid" with DIVERGING values (e.g. Manipal Fresh>=10L 24pct vs the B-block 29.14pct); in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `motor_70pct_comparison` (MOTOR) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Motor_ Grids!U3`: motor_70pct_comparison: 85-book-only "70 % grid" comparison strip; reference only, not this book's grid

### `sme_partner_sme_grid_q` (SME) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `SME Grids!Q2`: sme_partner_sme_grid_q: 85-book-only second "Partner SME Grid" block (Q2:R37, hardcoded values) - the s24 NEW FINDING, asked in OQ-15(b)

## 70pct book (May-June, file 2026_07 _ 70% (1))

Sheets: `Health_Regular`, `Travel_Grids`, `Life_Grids`, `Life_Regular`, `Motor_ Grids`, `SME Grids` (hidden: `Life_Regular`)

- **INFO** `hidden_sheet` at `70pct book (May-June, file 2026_07 _ 70% (1))!Life_Regular`: sheet 'Life_Regular' is HIDDEN but parsed like any other - hidden is not deleted

### `health_main` (HEALTH) - PARSED

- cells: 90 (absent: 0, unparseable: 0, text-rate: 1); membership entries: 22
- rate span: 0% .. 24.00%

- **WARN** `rate_exceeds_4dp` at `Health_Regular!E10`: rate 10.50000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I10`: rate 10.50000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E14`: rate 10.50000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I14`: rate 8.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E16`: rate 2.799999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G16`: rate 13.99999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I16`: rate 2.799999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C17`: rate 13.99999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E17`: rate 2.799999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I17`: rate 2.799999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C19`: rate 13.99999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E19`: rate 2.799999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G19`: rate 6.99999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I19`: rate 2.799999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E20`: rate 2.799999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I20`: rate 2.799999999999999700% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E22`: rate 10.50000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!G22`: rate 12.00000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!I22`: rate 8.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!C30`: rate 12.00000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E30`: rate 5.99999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Health_Regular!E33`: rate 4.999999999999999600% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **INFO** `text_rate_extracted` at `Health_Regular!B18`: extracted from text 'HDFC :Non Prefered(Deductibles) - 15%'

### `travel_main` (TRAVEL) - PARSED

- cells: 1 (absent: 0, unparseable: 0, text-rate: 0); membership entries: 8
- rate span: 10.0% .. 10.0%

### `life_main` (LIFE) - PARSED

- cells: 216 (absent: 0, unparseable: 0, text-rate: 0); membership entries: 24
- rate span: 0% .. 53.9999999999999900%

- **WARN** `rate_exceeds_4dp` at `Life_Grids!J8`: rate 41.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K8`: rate 41.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!G11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I11`: rate 11.49999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E12`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J12`: rate 41.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J13`: rate 15.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K13`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E15`: rate 22.50000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K15`: rate 53.9999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E16`: rate 16.99999999999999800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F16`: rate 21.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J16`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F17`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H17`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I17`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F18`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H18`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I18`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F19`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H19`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I19`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F20`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!H20`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!I20`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E21`: rate 15.99999999999999800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E22`: rate 15.99999999999999800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E23`: rate 22.50000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K23`: rate 53.9999999999999900% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!E24`: rate 16.99999999999999800% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!F24`: rate 21.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J24`: rate 35.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J25`: rate 15.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K25`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!J26`: rate 15.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Life_Grids!K26`: rate 22.00000000000000300% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED

### `motor_main` (MOTOR) - PARSED

- cells: 28 (absent: 6, unparseable: 0, text-rate: 5); membership entries: 14
- rate span: 2.00% .. 32.00%

- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D13`: rate 3.999999999999999400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D28`: rate 3.999999999999999400% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `Motor_ Grids!D29`: rate 3.000000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **INFO** `text_rate_extracted` at `Motor_ Grids!C11`: extracted from text 'Go Digit - 23%'
- **INFO** `text_rate_extracted` at `Motor_ Grids!C22`: extracted from text 'Tata, Reliance - 18%'
- **INFO** `text_rate_extracted` at `Motor_ Grids!C23`: extracted from text 'Go Digit- 25%'
- **INFO** `text_rate_extracted` at `Motor_ Grids!C24`: extracted from text 'Royal - 22%'
- **INFO** `text_rate_extracted` at `Motor_ Grids!C25`: extracted from text 'HDFC - 21%'

### `sme_main` (SME) - PARSED

- cells: 36 (absent: 2, unparseable: 0, text-rate: 0); membership entries: 16
- rate span: 4.00% .. 16.00%

- **WARN** `rate_exceeds_4dp` at `SME Grids!C7`: rate 12.00000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D7`: rate 8.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C9`: rate 6.000000000000000500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C10`: rate 6.000000000000000500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C13`: rate 12.00000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D13`: rate 8.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C14`: rate 6.000000000000000500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C15`: rate 6.000000000000000500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C24`: rate 12.00000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D24`: rate 8.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C25`: rate 6.000000000000000500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C26`: rate 6.000000000000000500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C29`: rate 11.00000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D29`: rate 8.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D32`: rate 6.000000000000000500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C33`: rate 11.00000000000000100% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!D33`: rate 8.00000000000000200% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED
- **WARN** `rate_exceeds_4dp` at `SME Grids!C34`: rate 6.000000000000000500% does not fit the D2 4dp column - blocking for an EXACT-representation load (OQ-15(d)); informational for DISPLAYED

### `health_large_n` (HEALTH) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Health_Regular!N2`: health_large_n: Large Partner block #1; in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `health_large_w` (HEALTH) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Health_Regular!W2`: health_large_w: Large Partner block #2 (duplicate title); in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `health_feb_changes` (HEALTH) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Health_Regular!AM2`: health_feb_changes: the "Feb Grid changes" strip (incl. the HDFC "all" sub-blocks AK/AU); month-applicability is OQ-15(a)

### `life_second_matrix` (LIFE) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Life_Grids!?`: life_second_matrix: second Life matrix at O..Y (higher rates, unlabelled ownership) + the AB..AJ delta strip; in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `life_plus_additive` (LIFE) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Life_Grids!B36`: life_plus_additive: the Life PLUS quarterly additive is a RATE_DELTA rule family, not grid cells; finance 3.2: may be scrapped - deliberately not modelled yet

### `life_hidden_regular` (LIFE) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Life_Regular!B1`: life_hidden_regular: HIDDEN sheet duplicating Life_Grids with DIVERGING values (e.g. Term PPT-5 differs); in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `motor_second_block` (MOTOR) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `Motor_ Grids!J4`: motor_second_block: partial second motor block at J..L (own Cat A/B lists incl. Bajaj/Oriental); in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

### `sme_large` (SME) - ENUMERATED (not parsed)

- **INFO** `block_enumerated_unparsed` at `SME Grids!F2`: sme_large: Large Partner SME block; in-force choice is OQ-15 (follow-up with finance, sent by Tanish) - never guessed here

## Summary

- findings: 0 BLOCKING, 233 WARN, 33 INFO

## Standing notes (ride every report)

- (g) RULE-INPUT PROXY: gross_premium = net_premium + source-reported GST is a PROXY pending F2 (the true gross may carry non-GST components). The net-premium leg of the SME >=10L gate triggers independently, so the proxy can only OVER-hold, never under-hold below the net threshold.
- RATE PRECISION / OQ-15(d): `rate_exceeds_4dp` warnings mark cells whose exact-fraction rate does not fit the D2 4dp percent column. If finance blesses the EXACT representation, widening the column is a LOAD PRECONDITION; under DISPLAYED they are informational. The loader hard-refuses lossy quantization at persist time either way.
- DB-dependent lints (GAP-S2i (c) delta-priority, (d) rule-basis, (e) dimension-audit, (f) grid-write-audit) are exercised by the synthetic-fixture test suite; they have nothing to check in a dry-run because NO rules/dimensions/rows were persisted.
- The motor basis cross-check ran against the finance-1.3 matrix (S-2, `motor_basis.MATRIX_1_3`) purely in memory.

