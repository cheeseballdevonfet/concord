# Insurer MIS formats - schema catalog (2026-07-15 reference pack)

REFERENCE doc. Catalogs the column SCHEMA of the real insurer MIS statements in
the `client_data/reference_data/` pack so the reconciliation layer can be given
real per-insurer column MAPPINGS (MisColumnMapping / the U-4 editor) instead of
best-effort alias guesses. This is the recon analogue of the grid dry-run.

CONFIDENTIALITY + SEAMS. The source files are REAL client commission data (seam
(c)) and live ONLY under `client_data/reference_data/` - a git-IGNORED,
permanently read-only protected drop. This catalog records COLUMN HEADERS,
sheet names, row counts and format quirks ONLY - NO cell values, no customer
names, no policy numbers, no amounts. Nothing here loads a row: building a
column MAPPING is CONFIG (how to READ a format), not the data itself. A real
load stays seam-(c) sign-off; recon must be built/tested against SYNTHETIC
fixtures that mirror these schemas with fake values, never the real rows.

Provenance: five insurer MIS statements + one invoice template, inspected
read-only s34 (schema-only script, scratchpad). A sixth statement (TATA AIG,
Jun26 cycle 1, dropped at `client_data/` root 2026-07-19) inspected read-only
s37 - the whole `client_data/` tree is git-ignored. Do NOT commit any source
file.

---

## 1. Per-insurer format summary

| Insurer | File | On-disk format | Sheet(s) / rows | Cols | Notes |
|---------|------|----------------|-----------------|------|-------|
| Care Health | `CARE.xlsx` | real XLSX | `Summary` (7), `PolicyWise` (3,429), `Sheet2`/`Sheet3` empty | 10 / 27 | broker-level bill + per-policy; PolicyWise is the recon sheet |
| HDFC Ergo (health) | `HDFC 1-health/202606_189_BC100104_EXM.xls` | **TAB-SEPARATED TEXT** despite `.xls` | 43 rows | 43 | parse as TSV, NOT an OLE2/Excel binary |
| HDFC Ergo (motor) | `HDFC2-motor/202606_189_BC100104.xls` | **TSV-as-.xls** | 25 rows | 43 | identical 43-col schema to HDFC health |
| ICICI Lombard | `ICICI LOMBARD CYCLE 1.csv` | CSV | 75 rows | 63 | richest; `CYCLE 1` in the name = payout cycle |
| Go Digit | `go digit.xlsx` | real XLSX | 1 sheet named by a broker code (e.g. a PAN) (35) | 79 | motor-heavy; sheet title carries the intermediary id |
| TATA AIG | `client_data/TATACommission Statement Jun26_1st Cycle_1st to 30th.xlsx` | real XLSX | `Non Health` (106 data rows), `Health` (7) | 29 / 29 | ONE schema, TWO data sheets -> two mappings; trailing TDS aggregate rows (see 3.5) |
| (invoice template) | `Beyond_Sure_Invoice.docx` | DOCX | template | - | BeyondSure -> Client tax invoice (see section 4) |

Header row = row 1 in every file. `Month`/cycle values seen: `202606` (June 2026).

## 2. Canonical field -> per-insurer source column (the mapping crux)

This is the seed for MisColumnMapping. Each insurer names the SAME concept
differently - which is exactly why a per-insurer map is REQUIRED, not optional.
(Column letters are the s34 inspection positions; verify first-hand before
building a mapping - insurer files drift.)

| Canonical (our field) | Care (PolicyWise) | HDFC (both) | ICICI Lombard | Go Digit |
|-----------------------|-------------------|-------------|---------------|----------|
| Policy number (match key) | `Policy No` | `Policy_Num` | `POLICY_NUMBER` / `POL_NUM_TXT` | `policy_number` |
| Premium (vs our net premium, Check 2) | `Premium` / `Total Premium` | `Premium_For_Commission` / `GWP` | `PREMIUM_FOR_PAYOUTS` / `APPLICABLE_PREMIUM_AMOUNT` | `net_premium` / `net_premium_coll` |
| Incoming commission BASE (Check 3) | `Commission` | `TOTAL_COMM` | `ACTUAL_COMMISSION` | `IRDA_AMT` |
| Reward (separate from base - see 3.1) | `Reward` + `Additional Reward` | `REWARD_OD_COMMISSION` + `REWARD_TP_COMMISSION` | (none seen) | `REWARD_AMT` |
| Total payable (base + reward) | `Total Amount` | (sum) | `ACTUAL_COMMISSION` (already total?) | `TOTAL_AMT` |
| Commission % | (implied) | `Commission_perct` (+ `COMM_OD_PERCT`/`COMM_TP_PERCT`) | `POL_COMMISSION_PERCENTAGE` / `COMMISSION_RATE_USED` | `comm_disc_rate` |
| OD premium (motor basis) | - (health) | `OD` | `MOTOR_OD_PREMIUM_AMOUNT` / `TOTAL_OD_PREMIUM_RECEIVED` | `od_premium` |
| TP premium (motor basis) | - | `TP` | `MOTOR_TP_PREMIUM_AMOUNT` / `TOTAL_TP_PREMIUM_RECEIVED` | `tp_premium` |
| OD/TP commission split | - | `COMMISSION_OD_AMT` / `COMMISSION_TP_AMT` | `ACTUAL_COMPR_OD_COMM` / `ACTUAL_COMPR_TP_COMM` | (via rate) |
| Business type (fresh/renewal) | `Business Type` | `Business_Type` | `BUSINESS_TYPE` / `YEAR_FLAG` | `policy_type` |
| Payout cycle / period | `Invoice Period` / `Commission Due Date` | `Month` / `PAYMENT_CYCLE` | `PAYOUT_CYCLE` / `IRDA_REPORTING_DATE` | `Month` |
| Intermediary (BeyondSure side) | `Broker Name` / `Agent ID` / `Parent ID` | `Parent_Name` / `COMM_AGENT_IA_CODE` | `INTERMEDIARY_CODE` / `INTERMEDIARY_NAME` (+ `CHILD_INTERMEDIARY_*`) | `imd_code` / `imd_name` |
| Insured customer | `Customer Name` | `Customer_Name` | `INSURED_CUSTOMER_NAME` | `policy_holder` / `insured_person` |
| GST | `GST No` (+ Summary `GST`) | `HDFC_ERGO_GST_No` | `GST_EXCEMPTION_FLAG` | `Gst_Flag` / `office_gst_number` / `ph_gst_number` |
| Policy dates | `Effective Date...` / `End date` | `Start_Dt` / `Expiry_Dt` | `POLICY_START_DATE` / `POLICY_END_DATE` | `risk_inc_date` / `risk_exp_date` |

### 2a. Manipal Cigna and Raheja QBE (s109 follow-on 5, 2026-09-14 - two statements Tanish shared)

| Canonical (our field) | Manipal Cigna (`MANIPAL 01-15 Jul 26_1686979.xls`, OLE2 - Excel-converted; sheet `Sheet3`) | Raheja QBE (`raheja july.xlsx`, sheet `Data`) |
|---|---|---|
| Policy number (match key) | `Policy Number` (= the book's SARVA... number, 4 of 8 July policies; the other four fall in the 16-31 Jul statement) | `POLICY NUMBER` = the CORE of the book's number: book `010H002955800000` = `010` + `H0029558` + `00000` on 4 of 5; the fifth is an online policy the book carries as `QH006091`, which the statement holds in `Online Policy No` (its `POLICY NUMBER` reads `H0028410`) |
| Premium (Check 2) | `Net Premium` - carries PAISE (20336.06) where the client's sheet and the book carry whole rupees (20336): MISMATCH by 0.06-0.49 under tolerance 0 | `PREMIUM` - equals the book's net premium to the paise on all 5 |
| Incoming commission BASE (Check 3) | `Commission` (12.71% of the paise premium; `Gross (B2B)` equals it; GST separate) | `COMMISSION` (15% of premium; the header appears TWICE - columns P and BE, same values) |
| Reward | (none) | `Paid Reward` - equals `COMMISSION` on three rows and exceeds it on two (25% of premium): it is the TOTAL paid, base included, not a reward on its own |
| Total payable | `Net Payable` (after TDS) | `Paid Reward` (see above); `RECEIVABLE` is the premium net of commission, not a payout |
| Cycle / period | `Summary` sheet: one broker row - commission 13,479.43, TDS 1,347.94, net 12,131.49, credited 2026-07-22, cycle "01-15 Jul'26" | `Summary` sheet: Sum of COMMISSION 2,586.30, Sum of Paid Reward 3,203.69 |

Declared: `MANIPAL_CIGNA` (policy_no / premium / incoming = `Policy Number` /
`Net Premium` / `Commission`) and `RAHEJA_QBE` (`POLICY NUMBER` / `PREMIUM` /
`Paid Reward`, with the declared wrap prefix `010` + suffix `00000` - the
first layout to carry one; `MisColumnMapping.policy_no_prefix / _suffix`,
applied at the one classification site). Measured on the July book: Raheja
4 MATCHED (premium exact) + 1 NOT_FOUND (the online policy); Manipal 4
MISMATCH (paise + out-above-in) + 4 NOT_FOUND (the 16-31 Jul statement is
not in yet).

### 2b. TATA AIG (s37 inspection - the seeded `TATA AIG - Non Health` / `- Health` maps)

Both sheets share one 29-column header row (row 1). Canonical picks:
`policy_no` <- `Policy_No`; `premium` <- `Total_Premium` (= `OD_Premium` +
`TP_Terrorism_premium`); `incoming_commission` <- `Total_commission`
(= `OD_Commission` + `TP_Terrorism_commission`). No per-row insurer column ->
pinned-insurer FK default (the DR-1 mechanism, working exactly as designed).
Also present: `Business_type` (ROLL OVER / RENEWAL BUSINESS / New Business /
Renewal - vocab drift within ONE file), `Package_name` (Package / SAOD / SATP -
the motor OD-TP discriminator), `TDS`, `Producer_Name` (the broker - Shrigoda
Insurance Brokers, consistent with 3.4: the intermediary is the broker, never
the referral partner), `Reason`, `GST_impact` (sheet name echoed), dates as
DD-MM-YYYY text.

### 2c. Chola, HDFC Life, Universal Sompo, Max Life (2026-10-31, STMT-SEP-1)

- **Chola:** `POLICY_NO`, `NET_PREMIUM`, `IRDA` (the base; `Slab B AMT` comes
  on top and is not read until finance says).
- **HDFC Life:** sheet `Master data`, `Policy No`, `Premium amt`, `ORIGAMT`. A
  new policy prints two rows, `Commission Type` BC and PC. They hold as
  ambiguous until finance says both count; then declare the posting column.
- **Universal Sompo:** the policy number is `ilpos_Policy_Number`.
  `final_Policy_No` is the insurer's own and matches nothing. `gwp` repeats the
  file total on every row. `net_Premium`, `total_amount`.
- **Max Life:** not declared. Sheet `Data`, `POLICY NUMBER`, `PREMIUM`, `GROSS
  AMNT`; `TOTAL GROSS ALLOCATION FN` is the statement total repeated on every
  row, never a row's commission. No master insurer and no book policy yet.

## 3. Cross-cutting findings

### 3.1 Reward is a SEPARATE component (new recon question)

Every insurer splits payout into a BASE commission + a REWARD, then a total:
Care `Commission` + `Reward` + `Additional Reward` = `Total Amount`; HDFC base
`TOTAL_COMM` + `REWARD_OD/TP_COMMISSION`; Go Digit `IRDA_AMT` + `REWARD_AMT` =
`TOTAL_AMT`. Recon Check 3 (incoming > outgoing / margin) must define whether
"incoming" = base commission ONLY or base + reward. This changes the margin
flag. -> a one-line finance confirm for the next meeting (fits alongside the
premium-tolerance value D-4). Until answered, hold rather than guess.
MEASURED 2026-09-10 (s109, Go Digit's July statement, 21 scored records):
total flags none as out>=in, base would flag six. Still unanswered; on the
call list (DECISIONS still-open 5(e)).

### 3.2 Motor OD/TP is present as real data

Three of the four insurers carry the OD and TP premium split AND the OD/TP
commission split (HDFC `OD`/`TP` + `COMMISSION_OD/TP_AMT`; ICICI
`MOTOR_OD/TP_PREMIUM_AMOUNT` + `ACTUAL_COMPR_OD/TP_COMM`; Go Digit
`od_premium`/`tp_premium`). This is exactly the input GAP-S2g wants captured on
Policy, and it lets us VALIDATE the motor basis matrix (OQ-14) against how the
insurer actually computed commission (OD-only vs net) - useful for the D-2
motor meeting. Go Digit additionally carries vehicle axes flagged as future
grid dimensions (veh_age/gvw/seating/cc/fuel/rto) - matches the reviewer's
"future consideration" answer.

### 3.3 Format quirks the importer must handle [HANDLED - DR-1c s40]

DR-1c (2026-07-20, s40) built the byte-sniffing reader (`core/misfile.py` +
`recon.parse_mis_workbook` routing): the container is decided by leading
BYTES, never the filename; delimited text (TSV/CSV) reads through the same
header/row pipeline as a sheet; UTF-16 / undelimited content fail LOUD.
XLS-XLSB-1 (2026-11-20): OLE2 legacy `.xls` (Shriram, Manipal Cigna) and
`.xlsb` (Go Digit) are READ, by `core.misbinary`, into the same rows as the
`.xlsx` save of the same workbook - measured on the six real files through
their own layouts. An `.xlsb` date cell arrives as a serial number. All six real statements dry-parsed read-only through the
production path with footings matching an independent oracle (s40).

- HDFC `.xls` are TAB-SEPARATED TEXT, not Excel binaries - sniff the bytes,
  parse as TSV. [handled: sniffed + parsed as TSV]
- Go Digit's data sheet is NAMED by a broker code (PAN-like), not "Sheet1".
  [handled: blank sheet_name = first sheet, whatever its title]
- Care has multiple sheets; only `PolicyWise` is per-policy (Summary is the
  bill-level rollup; Sheet2/Sheet3 are empty). [handled: mapping pins it]
- Column COUNT varies wildly (Care 27, HDFC 43, ICICI 63, Digit 79) - the
  per-insurer map, not a fixed layout, is the only safe reader.

### 3.4 What these files ARE (for recon semantics)

Each is an INSURER -> BROKER(BeyondSure) statement = the INCOMING/receivable
side (what the insurer pays BeyondSure). They carry the insured customer + the
BeyondSure intermediary code, NOT the referral partner. So recon still matches
by canonical insurer + policy number: OUR Master Payout row (knows the partner +
outgoing) vs the insurer MIS row (gives the incoming). Consistent with recon.py
(match on insurer + policy number; incoming vs outgoing = net_payable).

### 3.5 TATA quirks (s37)

- TDS AGGREGATE rows: each sheet ends with rows carrying `Reason='TDS'`, NO
  `Policy_No`, zero premium/commission and only a `TDS` amount (one per SAP
  posting batch). They are withholding summaries, not policies. The importer
  parses them to ERROR rows ("Missing policy_no.") - EXPECTED and LOUD, never
  silently dropped; the operator sees exactly N known structural errors per
  TATA import. A future mapping-level "skip rows where <col>=<value>" rule is
  a documented follow-up, not built.
- Footing check (read-only probe): the TDS aggregates sum to exactly 10.00%
  of the policy rows' `Total_commission` on BOTH sheets - real-world
  confirmation of the 10% TDS config value.
- TWO data sheets, one schema -> TWO seeded mappings differing only in
  `sheet_name`; a TATA statement is imported once per sheet.
- Motor rows carry the OD/TP premium AND commission split plus `Package_name`
  in {Package, SAOD, SATP} - more real evidence for the OQ-14 basis matrix
  (see 3.2).

## 4. The invoice template (`Beyond_Sure_Invoice.docx`)

A branded TAX INVOICE / BILL: BeyondSure Insurance Services (Service Provider)
-> Client. Structure (labels only): letterhead (Registered Office / IRDAI
Licence / GSTIN / PAN), Invoice No + Date + Due Date + Service Agreement Ref;
Bill-To (Client) block + Service-Provider block; HSN/SAC; a line-items table
(S.No, Description of Service, Line of Business / Policy Ref, Qty/Basis, Rate,
amount...). Replaces the U-10 TEXT-wordmark placeholder and seeds the E3
partner-billing document. NOTE direction: this is BeyondSure billing the CLIENT
(company), distinct from the demo's partner->company self-billing flow - it is
the house invoice FORMAT, reusable for both.

## 5. Implications / what to build

- DR-1 (recon hardening) should ABSORB per-insurer MIS mappings: seed
  MisColumnMapping from section 2 for Care / HDFC / ICICI / Go Digit + the
  U-4 mapping-editor UI, and add SYNTHETIC fixtures mirroring each schema (fake
  values) so recon is tested against all real layouts. Closes spec 9c "MIS
  format not locked". NO real row loaded (seam c). [DONE: mappings+editor
  DR-1a/b s35/s36; on-disk containers DR-1c s40 - section 3.3]
- Motor: fold the OD/TP columns into the GAP-S2g capture + use the real files
  (read-only) to validate the OQ-14 basis matrix for the D-2 meeting.
- Reward semantics (3.1) -> finance confirm before recon Check 3 is blessed.
- Invoice: adopt the section-4 template for the U-10 document (drop-in for the
  placeholder) once brand assets land.
