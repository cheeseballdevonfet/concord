"""RECON-1 stage 1 - the DECLARED per-insurer statement layouts.

One declaration per real insurer-statement LAYOUT, derived by OPENING the 17
real files in `client_data/reincomingcommissionconcord/` (Rashi, 2026-08-26)
and reading their actual header rows - never guessed from filenames. This
module is the SINGLE SOURCE for how each insurer's statement maps to the
canonical MIS columns (recon.MIS_COLUMNS): the dry-run report parses through
UNSAVED MisColumnMapping instances built from these declarations (zero
database writes), and the stage-2 apply act will write the same declarations
as audited MisColumnMapping rows via recon.save_mapping - so declared and
applied can never drift apart without a diff showing it.

RULES (the general rule, not the bug):
- A statement is only ever read through its DECLARED layout. A file with no
  declared layout is refused loudly, never parsed by generic header-guessing.
- A layout pins the insurer BY ITS MASTER CANONICAL NAME. If the master has
  no such insurer (Reliance today), the pin resolves to None and every row of
  that file surfaces as an ERROR ("Unresolved insurer") - a finding, never a
  silent skip.
- Column labels are copied VERBATIM from the real header rows. Both sides of
  the match go through normalize.normalize_name (parse_mis_workbook does
  this), so case/whitespace differences cannot bite.

PREMIUM-COLUMN CHOICES ARE PROVISIONAL BY DESIGN: stage 1 measures each
choice against the book (the dry-run report prints the per-file variance
census); a column that measures wrong is corrected HERE before stage 2 ever
writes a mapping row. Notes on the judgment calls:
- IFFCO prices on its "Net premium" column: the BOOK's net_premium equals it
  EXACTLY on 4 of 4 matchable policies (842.52 / 1231.92 / 1332.22 /
  1410.10), while "Gross Premium" is off by the GST factor on every one.
  (An earlier draft declared Gross on a one-sample inference; an
  independent refuter measured all four and inverted it, s107. The July
  variance census could not have caught this - 0 IFFCO records are in the
  July reconcilable scope.)
- The "reliance july" statement is INDUSIND business: all 6 of the book's
  IndusInd General Insurance policies appear in the file (6/6 overlap,
  measured s107 - the client's own book files this business under
  IndusInd, the master has no Reliance row). Its "NET_PREMIUM" column is
  the book match (6/6 within Re 1; "PremiumAmount" is the commissionable
  base, off by up to Rs 2519). The Reliance-vs-IndusInd equivalence is
  the client's own filing, but stage 2 must still put it to Tanish
  before a mapping row is written.
- "FinalIRDAComm" understates incoming on any row that also carries
  TP/reward commission (no total column exists in the file) - surfaced,
  acceptable for a flag-only path.
- HDFC/Reliance policy numbers carry a leading Excel text-marker apostrophe
  ("'2302207545846200"); normalize.normalize_policy_no already strips it
  (verified first-hand on the real values).
"""

# Canonical MIS column -> the statement's verbatim header label. Keys must be
# members of recon.MIS_COLUMNS (tests enforce it). 'insurer' is deliberately
# unmapped everywhere: no real statement carries a per-row insurer column -
# the pinned insurer covers every row (recon._classify_mis_cell's
# default_insurer path).
STATEMENT_LAYOUTS = {
    'ABHI_JULY': {
        'insurer': 'Aditya Birla Health Insurance Company Limited',
        'sheet_name': 'Commision Statement',   # sic - the client's spelling
        'header_row_index': 0,
        # D-80 (Pooja 2026-10-06, verbatim "Aditya Birla Base"): the margin
        # check compares the payout with the BASE commission only. MEASURED
        # on the July statement: 'Base Commission Amt' 11,752.12 +
        # 'Incentive Commission Amt' 14,179.09 = 'Total Comm Amt' 25,931.20
        # (the column read until 2026-10-06). Less counted as received can
        # only ADD holds; it steers a flag, never a payout figure.
        'column_map': {
            'policy_no': 'Policy Number',
            'premium': 'Gross Premium',
            'incoming_commission': 'Base Commission Amt',
        },
    },
    'ICICI_LOMBARD': {
        'insurer': 'ICICI Lombard General Insurance Company Limited',
        'sheet_name': '',
        'header_row_index': 0,
        # RECON-MATCH-1 (s109 follow-on 10), measured on the July files: the
        # health policies print as '4225/1000815738/00/0000' where the book
        # carries '100081573800' (the 10-digit core + '00') - 5 July records;
        # the long motor / SME forms compare letters-and-digits only, which
        # also matches a book number carrying a stray trailing comma.
        # WIDENED 2026-10-09, measured on the August cycle 1 and cycle 6
        # files: the wrap is <4-digit product code>/<core>/<2 digits>/0000
        # and the book carries the core PLUS those 2 digits. '4225' and '00'
        # were only what July happened to hold - August prints 4226, 4193
        # and 4008, and '/01/' on a renewal ('4226/1000140767/01/0000' is
        # the book's '100014076701'). The old rule scored 4 August policies
        # NOT_FOUND that the statement lists; July's 26 matches are the same
        # under both. The key is the 12 digits, so a renewal ('01') never
        # meets its own first year ('00'). A last block other than '0000'
        # is still not unwrapped.
        'policy_no_book_pattern': '([0-9]{12})',
        'policy_no_statement_pattern': '[0-9]{4}([0-9]{12})0000',
        'column_map': {
            # MEASURED, not guessed: the BOOK stores the LONG form
            # ('3001/399890195/01/000'), which the statement carries in
            # POL_NUM_TXT; the short POLICY_NUMBER column matched 0 of 50
            # rows on the first dry run.
            'policy_no': 'POL_NUM_TXT',
            # MEASURED: PREMIUM_FOR_PAYOUTS is the COMMISSIONABLE base, not
            # the premium - it reads 0 on an advance-booked SME row whose
            # GWP (3000) equals the book's premium exactly. GWP is the
            # column that corresponds to the book's net_premium.
            'premium': 'GWP',
            'incoming_commission': 'ACTUAL_COMMISSION',
        },
    },
    'IFFCO_TOKIO': {
        'insurer': 'IFFCO Tokio General Insurance Company Limited',
        'sheet_name': 'Data',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'Policy number',
            # MEASURED (refuter, s107): the book's net_premium equals this
            # column exactly on 4/4 matchable rows; 'Gross Premium' is the
            # pre-GST figure and misses by 128-215 on every one.
            'premium': 'Net premium',
            'incoming_commission': 'Total Eligible',
        },
    },
    'MAGMA_HDI': {
        'insurer': 'Magma HDI General Insurance Company Limited',
        'sheet_name': '',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'Policy No',
            'premium': 'Sum of NET_PREM',
            'incoming_commission': 'Sum of Total Commission',
        },
    },
    'NIVA_BUPA': {
        'insurer': 'Niva Bupa Health Insurance Company Limited',
        'sheet_name': 'Retail',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'Policy/Proposal#',
            'premium': 'Amount',
            'incoming_commission': 'Commission Amt',
        },
    },
    'TATA_AIG': {
        'insurer': 'Tata AIG General Insurance Company Limited',
        'sheet_name': 'Report',
        'header_row_index': 0,
        # RECON-MATCH-1 (s109 follow-on 10), measured on the July file: the
        # statement prints the 10-digit core; the book carries it with a
        # 2- or 4-digit endorsement suffix ('617063256400' = core + '00',
        # '6206496433 00 00' = core + '0000', '6204802313 01 00' = core +
        # '0100', '0239792220-02' = core + '02'). 28 of the 35 July records
        # the exact key scored NOT_FOUND are in the file under their core.
        'policy_no_book_pattern': '([0-9]{10})(?:[0-9]{2}|[0-9]{4})',
        'policy_no_statement_pattern': '([0-9]{10})',
        # RECON-POSTINGS-1 (D-76, Pooja 2026-10-05 "Consider it received"),
        # measured on the July file: 12 policies carry two rows that differ
        # in sap_doc_posting_no - the weekly cycle (e.g. 3100573436, OD 15%)
        # and the monthly line (3100702791, 3%) - on the same premium.
        'posting_ref_column': 'sap_doc_posting_no',
        'column_map': {
            'policy_no': 'Policy_No',
            'premium': 'Total_Premium',
            'incoming_commission': 'Total_commission',
        },
    },
    'CARE_HEALTH': {
        'insurer': 'Care Health Insurance Ltd',
        'sheet_name': 'PolicyWise',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'Policy No',
            'premium': 'Premium',
            'incoming_commission': 'Total Amount',
        },
    },
    'HDFC_ERGO': {
        'insurer': 'HDFC ERGO General Insurance Company Limited',
        'sheet_name': '',
        'header_row_index': 0,
        # RECON-MATCH-1 (s109 follow-on 10): the spacing question below,
        # decided - HDFC ERGO's 19-digit certificate numbers compare on their
        # digits alone, so the space-grouped book spellings match (4 July
        # records). The patterns capture the whole form.
        'policy_no_book_pattern': '(.+)',
        'policy_no_statement_pattern': '(.+)',
        'column_map': {
            # MEASURED, not guessed: the BOOK stores the 19-digit
            # certificate form ('2302208737702500000'), which the statement
            # carries in Certificate_Num; the 16-digit Policy_Num column
            # matched 0 of 48 rows on the first dry run. Book rows whose
            # number is SPACE-GROUPED ('2302 2086 8800 9200 000') still
            # cannot match - normalize_policy_no preserves internal spaces
            # by a recorded anti-collision rule - and the dry run surfaces
            # exactly how many; that spacing question is its own decision.
            'policy_no': 'Certificate_Num',
            'premium': 'Premium_For_Commission',
            'incoming_commission': 'TOTAL_COMM',
        },
    },
    'GO_DIGIT': {
        # The .xlsb Rashi sent on 2026-08-26 was refused by decision (a
        # binary parser on the money path). Pooja's 2026-09-09 item 1 said
        # "Attached" but nothing new arrived, so the SAME file was
        # converted here on 2026-09-10 with Excel 16.0 (open read-only,
        # Save As .xlsx): 44 rows x 78 columns, sheet ABHCS7367M - 42
        # policy rows (39 distinct numbers: D256266462 appears four times,
        # three of them all-zero rows the loader stages as duplicates) plus
        # a totals footer with a blank policy number. MEASURED against the
        # July book (s109, re-measured by a refuter): 22 of the 27 July Go
        # Digit policies appear; `net_premium` equals the book's net premium
        # on 21 of the 22 within Re 1 - 13 to the paise, 8 with a sub-rupee
        # difference (e.g. 13,344.97 vs 13,345.00) that the platform's
        # PREMIUM_TOLERANCE of 0 scores as MISMATCH, by design - and
        # D277506094 differs by 612.90 (5,440.40 vs 4,827.50), the one
        # material mismatch. The 22nd, D280319913, is a calc HOLD (C-07)
        # and so outside reconciliation scope. `net_premium_coll` equals
        # `net_premium` on every policy row. `TOTAL_AMT` = IRDA_AMT +
        # REWARD_AMT is the insurer's total payment to the broker - the
        # reading Care Health's 'Total Amount' takes (its reward is inside
        # the total too); HDFC ERGO's TOTAL_COMM and IndusInd's FinalIRDAComm
        # read the BASE. Which side check 3 should compare is finance's
        # open question (docs/INSURER_MIS_FORMATS.md 3.1; DECISIONS still-
        # open 5(e)). MEASURED on the July run (s109): with TOTAL_AMT none
        # of the 21 scored Go Digit items trips out>=in; with IRDA_AMT six
        # would (e.g. D276212636: partner net 4,865.81 vs base 2,474.85 vs
        # total 10,311.88). The column steers that FLAG, never a payout
        # figure - the engine prices from the grid, not from a statement.
        # `od_premium` / `tp_premium` are the insurer's own OD/TP split -
        # C-07's evidence, not read here. 20 rows are policies not on the
        # July book (4 carry Month Jun-2026, 16 Jul-2026); a statement row
        # with no book record is not a verdict - the reconciler scores book
        # records.
        # ANSWERED - D-80 (Pooja 2026-10-06, verbatim "Go Digit IRDA"): the
        # margin check compares the payout with the IRDA amount only, so
        # the column read is IRDA_AMT (41,270.14 on the July statement), not
        # TOTAL_AMT (61,455.92 = IRDA_AMT + REWARD_AMT 20,185.78), which was
        # read until 2026-10-06. Less counted as received: it can only ADD
        # holds - the six measured above.
        'insurer': 'Go Digit General Insurance Limited',
        'sheet_name': '',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'policy_number',
            'premium': 'net_premium',
            'incoming_commission': 'IRDA_AMT',
        },
    },
    'MANIPAL_CIGNA': {
        # s109 follow-on 5 (2026-09-14): Tanish shared 'MANIPAL 01-15 Jul
        # 26_1686979.xls' - a genuine OLE2 .xls (the same class as Shriram),
        # converted with Excel 16.0 (open read-only, Save As .xlsx) into
        # client_data/converted-2026-09-14/ and copied into the drop as
        # '... (converted).xlsx' (md5 e936d7ac8a415dc3722f94cef3370482).
        # Four sheets: 'Summary' (one broker-level row: commission 13,479.43,
        # TDS 1,347.94, net 12,131.49, credited 2026-07-22, cycle "01-15
        # Jul'26"), 'Sheet2' (two GST-state rows), 'Sheet3' (the per-policy
        # rows - 5: four July SARVA policies + one May renewal
        # LIFETM050060502 not on the book), 'Sheet4' (an empty header).
        # MEASURED against the July book: 'Policy Number' equals the book's
        # number on 4 of the 8 July Manipal Cigna policies (the other four
        # are issued 20-28 Jul - the 16-31 Jul statement, not yet received);
        # 'Net Premium' carries paise (20336.06 / 22403.18 / 22480.49 /
        # 20436.81) where the client's sheet - and therefore the book -
        # carries whole rupees (20336 / 22403 / 22480 / 20437), so all four
        # score MISMATCH under PREMIUM_TOLERANCE 0 by 0.06-0.49: the first
        # real case where the client's rounding, not a wrong figure, trips
        # the check - surfaced, not hidden. 'Commission' is the base
        # (12.71% of the paise premium; GST separate, no reward column).
        'insurer': 'Manipal Cigna Health Insurance Company Limited',
        'sheet_name': 'Sheet3',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'Policy Number',
            'premium': 'Net Premium',
            'incoming_commission': 'Commission',
        },
    },
    'RAHEJA_QBE': {
        # s109 follow-on 5 (2026-09-14): Tanish shared 'raheja july.xlsx'
        # (md5 0b3ed71e8b0e345212e68fdf693711f5): sheet 'Summary' (a pivot -
        # Sum of COMMISSION 2,586.30, Sum of Paid Reward 3,203.69) and sheet
        # 'Data', 57 columns, 5 policy rows - EVERY one a July book policy.
        # MEASURED: 'PREMIUM' equals the book's net premium to the paise on
        # all 5. 'POLICY NUMBER' is the CORE of the book's number on 4 of 5
        # (book 010H002955800000 = '010' + 'H0029558' + '00000'), hence the
        # declared wrap; the fifth is an online policy the book carries as
        # QH006091, which the statement holds only in 'Online Policy No'
        # (its 'POLICY NUMBER' reads H0028410) - it scores NOT_FOUND from the
        # book's side under this layout, a hold for a human, never a guess;
        # a second-key match is a follow-up only if it recurs. 'COMMISSION'
        # (15% of premium; the header appears TWICE, columns P and BE, same
        # values) is the base; 'Paid Reward' equals it on three rows and is
        # 25% of premium on two - it is the TOTAL paid, base included, so it
        # is the incoming read here (the same totals reading as Go Digit and
        # Care; the base-vs-total question of INSURER_MIS_FORMATS 3.1 is item
        # 6 of the 14-Sep mail). 'RECEIVABLE' is premium net of commission,
        # not a payout. The duplicate header is avoided by reading a unique
        # column for every mapped field.
        'insurer': 'Raheja QBE General Insurance Co Ltd',
        'sheet_name': 'Data',
        'header_row_index': 0,
        'policy_no_prefix': '010',
        'policy_no_suffix': '00000',
        'column_map': {
            'policy_no': 'POLICY NUMBER',
            'premium': 'PREMIUM',
            'incoming_commission': 'Paid Reward',
        },
    },
    'ZURICH_KOTAK': {
        'insurer': 'Zurich Kotak',
        'sheet_name': '',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'POLICY NO',
            'premium': 'OUR SHARE OF PREMIUM GWP',
            'incoming_commission': 'Total Commission',
        },
    },
    'RELIANCE': {
        # The file is BRANDED Reliance but the business is IndusInd's:
        # MEASURED s107, all 6 of the book's 'IndusInd General Insurance'
        # policies appear in this file (6/6 policy-number overlap, 4 of
        # them in the July reconcilable scope) and the master has no
        # Reliance row - the client's own book already files this business
        # under IndusInd. Pinning IndusInd is therefore the client's own
        # equivalence, not ours - but STAGE 2 MUST CONFIRM IT WITH TANISH
        # before writing a MisColumnMapping row from this declaration.
        'insurer': 'IndusInd General Insurance',
        'sheet_name': '',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'PolicyNumber',
            # MEASURED (refuter, s107): NET_PREMIUM matches the book 6/6
            # within Re 1; 'PremiumAmount' is the commissionable base and
            # misses by up to Rs 2519 (110722623110083577: 7487 vs 10006).
            'premium': 'NET_PREMIUM',
            'incoming_commission': 'FinalIRDAComm',
        },
    },
    'ROYAL_SUNDARAM': {
        'insurer': 'Royal Sundaram General Insurance Company Limited',
        'sheet_name': 'Commission_NonMarine',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'POLICY ID',
            'premium': 'GROSS WRITTEN PREMIUM',
            'incoming_commission': 'TOTAL COMMISSION',
        },
    },
    # STMT-AUG-1 (2026-10-07): three insurers whose first statement came
    # with the August package (client_data/reincomingcommissionconcord_7oct2026,
    # 17:07). Each column is MEASURED against the book on every row of the
    # file that carries a book policy - see the notes; none is inferred from
    # a label. (Zuno's file was first read as having no heading row over
    # its policy rows. That was a misreading - the headings are on its
    # fourth row - corrected 2026-10-08; see 'ZUNO' below.)
    'NATIONAL': {
        # 'NATIONAL AUGUST.xlsx', sheet 'Sheet1': four lead rows (a sales
        # channel code), the headings on the fifth. 3 of its 7 rows are
        # August book policies; 'Premium Amount' equals the book's net
        # premium on all 3 (10,201.01 / 44,187.00 / 17,109.00 against
        # 10,201 / 44,187 / 17,109). 'Commission Amount' is the row's whole
        # commission (it equals 'OD/Other Commission' + the TP column, the
        # latter empty on health).
        'insurer': 'National Insurance Company Limited',
        'sheet_name': 'Sheet1',
        'header_row_index': 4,
        'column_map': {
            'policy_no': 'Policy No',
            'premium': 'Premium Amount',
            'incoming_commission': 'Commission Amount',
        },
    },
    'SHRIRAM': {
        # 'SHRIRAM.xls' is a genuine OLE2 workbook (REFUSED_FILES explains
        # why it is not parsed in place); re-saved as .xlsx it has one
        # sheet, 'COMMISSION_MAILTRIGGER', headings on the first row. 5 of
        # its 7 rows are August book policies; 'GrossAmt' equals the book's
        # net premium on all 5 (33,771 / 4,907 / 11,962 / 18,547 / 20,106 -
        # the first within Re 1 of 33,771.19). 'PremiumForComm' is the
        # COMMISSIONABLE base (the OD part on a package policy: 2,338 of
        # 18,547), not the premium. 'TotalCommAmt' = 'ODCommAmt' +
        # 'TPCommAmt' on every row.
        'insurer': 'Shriram General Insurance Company Limited',
        'sheet_name': 'COMMISSION_MAILTRIGGER',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'Dpollno',
            'premium': 'GrossAmt',
            'incoming_commission': 'TotalCommAmt',
        },
    },
    'FUTURE_GENERALI': {
        # 'future general july.xlsx', sheet 'Sheet1': a two-row month /
        # intermediary block, then the headings on the seventh row (187
        # columns). ONE policy row, a July book policy: 'GWP' 15,387.45
        # against the book's 15,387.00. Commission: 'COMMISSION' 1,761.22 is
        # the base ('IRDA1'); 'Total Com' 2,289.22 adds 'IRDA2' 528. Which of
        # the two the margin check should read is finance's per-insurer call
        # (D-80) and has not been asked for this insurer, so the BASE is
        # read: less counted as received can only ADD a hold, never clear
        # one. One row is one sample - re-measure on the next statement.
        'insurer': 'Future Generali India Insurance Company Limited',
        'sheet_name': 'Sheet1',
        'header_row_index': 6,
        'column_map': {
            'policy_no': 'POLICY_NO',
            'premium': 'GWP',
            'incoming_commission': 'COMMISSION',
        },
    },
    'ZUNO': {
        # 'ZUNO august.xlsx', sheet 'Sheet1' (the August package's own file;
        # the copy finance re-sent on 2026-10-08 is cell-for-cell the same).
        # Rows 1-2 are the month's payment summary; the policy rows' own
        # headings are on the FOURTH row, 42 columns, 12 policy rows in two
        # blocks, each closed by a total line that carries no policy number
        # (staged as an error row and matched to nothing).
        # MEASURED on the 3 rows that are August book policies:
        # 'Premium_Before_GST' equals the book's net premium on 2 (9,047.04
        # and 12,786.36) and differs on the third (3,100.54 against
        # 3,362.72 - a real difference for the statement check to show).
        # Commission: 'Total' is 'IRDA' + 'Reward'; which of them the margin
        # check should count is finance's per-insurer call (D-80) and Zuno
        # is not on her list, so the BASE ('IRDA') is read - less counted as
        # received can only ADD a hold, never clear one.
        # POLICY NUMBER: the statement pads every number to 17 digits with
        # leading zeros ('00000000610308452'); the book writes the health
        # ones bare ('610308452') and the motor ones padded. Both sides
        # compare with the leading zeros dropped.
        'insurer': 'Zuno General Insurance Ltd',
        'sheet_name': 'Sheet1',
        'header_row_index': 3,
        'policy_no_book_pattern': '0*([0-9A-Z]+)',
        'policy_no_statement_pattern': '0*([0-9A-Z]+)',
        'column_map': {
            'policy_no': 'Policy_Number',
            'premium': 'Premium_Before_GST',
            'incoming_commission': 'IRDA',
        },
    },
    # STMT-SEP-1 (2026-10-31): three of the statements that came with the
    # 31-Oct files, each column measured against hosted's book. Max Life is
    # NOT declared: it has no master insurer and none of its three policies
    # is in the book (all third-year), so a layout would read nothing.
    'CHOLA': {
        # 'CHOLA.xlsx', sheet 'Sheet1', 48 columns and one total line. Two
        # SME fire policies; both numbers equal the September file's, and
        # 'NET_PREMIUM' is within Re 1 of it on both. 'IRDA' is the base and
        # 'Slab B AMT' comes on top: which the margin check reads is
        # finance's per-insurer call (D-80), not asked yet, so the BASE is
        # read, as FUTURE_GENERALI. Both policies are in-house today.
        'insurer': 'Cholamandalam MS General Insurance Company Limited',
        'sheet_name': 'Sheet1',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'POLICY_NO',
            'premium': 'NET_PREMIUM',
            'incoming_commission': 'IRDA',
        },
    },
    'HDFC_LIFE': {
        # 'hdfclife ... SHRIGODA INSURANCE BROKERS LIMITED.xlsx' (one file a
        # fortnight), sheet 'Master data', not the 'Summary' before it. A
        # new policy prints two rows on one premium: 'Commission Type' BC
        # and PC, each its own 'ORIGAMT'. Nobody has said both count as
        # received, so no posting column is declared and such a policy HOLDS
        # as ambiguous (RECON-POSTINGS-1). On finance's word, declare
        # 'Commission Type' here. Three of the four policies are in the
        # September file; 'Premium amt' equals it on two.
        'insurer': 'HDFC Life',
        'sheet_name': 'Master data',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'Policy No',
            'premium': 'Premium amt',
            'incoming_commission': 'ORIGAMT',
        },
    },
    'UNIVERSAL_SOMPO': {
        # 'universal sompo august.xlsx', sheet 'Sheet1', 134 columns with
        # repeated headings. MEASURED, not guessed: 'policyNo' and
        # 'final_Policy_No' are the insurer's own numbers and match nothing;
        # 'ilpos_Policy_Number' is the number the book carries (two of three
        # rows are book policies, 'net_Premium' equal on both). 'gwp' repeats
        # the file's total on every row, so it is not a premium. 'total_amount'
        # is the row's whole commission.
        'insurer': 'Universal Sompo General Insurance Company Limited',
        'sheet_name': 'Sheet1',
        'header_row_index': 0,
        'column_map': {
            'policy_no': 'ilpos_Policy_Number',
            'premium': 'net_Premium',
            'incoming_commission': 'total_amount',
        },
    },
}

# Real filename -> declared layout. EXACTLY the files on disk; the dry-run
# runner refuses a drop-directory file that is in neither this dict nor
# REFUSED_FILES (a new statement must be declared, never generically guessed).
FILE_LAYOUTS = {
    'ABHI july Shrigoda@2027.xlsx': 'ABHI_JULY',
    'ICICI CYLE 1.csv': 'ICICI_LOMBARD',
    'ICICI CYLE 2.csv': 'ICICI_LOMBARD',
    'IFFCO TOKIO.xlsx': 'IFFCO_TOKIO',
    'MAGMA.xlsx': 'MAGMA_HDI',
    'NIVA BUPA.xlsx': 'NIVA_BUPA',
    'TATA_Jul26_1st_Cycle_1st_to_31st_2126380000.xlsx': 'TATA_AIG',
    'care july.xlsx': 'CARE_HEALTH',
    'hdfc _193_BC100104.zip': 'HDFC_ERGO',
    'hdfc 1_193_BC100104_EXM.zip': 'HDFC_ERGO',
    'go digit (converted).xlsx': 'GO_DIGIT',
    'MANIPAL 01-15 Jul 26_1686979 (converted).xlsx': 'MANIPAL_CIGNA',
    'raheja july.xlsx': 'RAHEJA_QBE',
    'kotak.csv': 'ZURICH_KOTAK',
    'reliance july.csv': 'RELIANCE',
    'roal july week 3.xls': 'ROYAL_SUNDARAM',
    'roal july week 4.xls': 'ROYAL_SUNDARAM',
    'royal july week 2.xls': 'ROYAL_SUNDARAM',
}

# Files refused BY DECISION (s106 follow-on 12), not oversight: each needs a
# third-party binary parser that is not installed, and the existing loud
# refusal already tells the sender to re-export. Two fewer binary parsers on
# the money path is worth more than two files.
REFUSED_FILES = {
    'SHRIRAM_2026088_12_2026 4_45_09 PM.xls':
        'genuine OLE2 legacy .xls - would need xlrd; converted 2026-09-10 '
        '(client_data/converted-2026-09-10/), 5 rows, NONE on any loaded book - its '
        'layout is declared the day a Shriram policy loads, measured, not '
        'guessed',
    'go digit.xlsb':
        'binary .xlsb workbook - would need pyxlsb; converted 2026-09-10 '
        'to go digit (converted).xlsx, which IS declared (GO_DIGIT)',
}


def build_mapping_from_decl(decl, name=''):
    """The ONE constructor from a declaration dict to an UNSAVED
    MisColumnMapping + its pinned master Insurer (None when the master has
    no such insurer - the caller must surface that, never skip it). The
    dry run and the stage-2 apply both come through here, so the two can
    never construct a mapping differently (refuter finding, s107: a
    second constructor had already drifted on the name field).

    The pin resolves EXACTLY like an inbound insurer cell: exact canonical
    first, then ingestion.resolve_insurer (case/whitespace + explicit
    alias rows - deterministic, never minting). MEASURED need, s107
    follow-on 8: hosted's Royal Sundaram canonical is the SHORT spelling
    with the long form as an ALIAS (the AUD-F1-004 divergence), so an
    exact-only match refused the layout there while local resolved it -
    each instance must pin its OWN master row for the same declaration."""
    from core import ingestion, models   # local: keep import-cycle-free
    # is_active=True on BOTH routes (refuter s107): resolve_insurer already
    # enforces it, and the exact-canonical step must not be the one door a
    # deactivated insurer can still walk through. A deactivated pin resolves
    # to None -> the apply script REFUSES and the dry run surfaces it.
    insurer = models.Insurer.objects.filter(
        canonical_name=decl['insurer'], is_active=True).first()
    if insurer is None:
        insurer = ingestion.resolve_insurer(decl['insurer'])
    mapping = models.MisColumnMapping(
        name=name, insurer=insurer,
        column_map=dict(decl['column_map']),
        sheet_name=decl.get('sheet_name', ''),
        header_row_index=decl.get('header_row_index', 0),
        policy_no_prefix=decl.get('policy_no_prefix', ''),
        policy_no_suffix=decl.get('policy_no_suffix', ''),
        policy_no_book_pattern=decl.get('policy_no_book_pattern', ''),
        policy_no_statement_pattern=decl.get(
            'policy_no_statement_pattern', ''),
        posting_ref_column=decl.get('posting_ref_column', ''))
    return mapping, insurer


def build_mapping(layout_name):
    """An UNSAVED MisColumnMapping for a DECLARED layout. Saving the
    returned instance is the STAGE-2 act; stage 1 only parses through it."""
    return build_mapping_from_decl(STATEMENT_LAYOUTS[layout_name],
                                   name='RECON-1 %s' % layout_name)
