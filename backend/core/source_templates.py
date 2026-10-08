"""The inbound closure-export column layouts, as TRACKED DATA (s71).

WHY THIS MODULE EXISTS
----------------------
The layout that parses the client's real closure export lived as ONE ROW of
the developer's local sqlite database and nowhere else. The API surface is a
read-only ListAPIView, no management command wrote one, and /admin/ is
unreachable on the hosted instance (bootstrap_users deliberately never sets
is_staff). So the hosted platform - the one four approvers were going to use -
could not read the client's file at all, and the map itself had never been
written down anywhere a human could review it.

The root cause was not "hosted is missing a row". It was that a load-bearing
piece of configuration existed only as a side effect of a local test pass.
This module is the fix: the map is tracked, reviewable, diffable data, and
`manage.py ensure_source_template` is the audited, dry-run-default way to put
it into any database.

Rates, GST%, TDS% and the motor basis matrix are CONFIG, not code; a column
map is the same kind of thing, and it now lives under the same discipline.

TWO LAYOUTS, NOT ONE (s90, 2026-08-12)
--------------------------------------
The client's export is not a stable format. June's book and the July book
label four of the same 23 fields differently, so this module tracks BOTH and
`TRACKED` is keyed by name. They COEXIST rather than supersede: neither file
contains the other's spellings (matching is byte-exact, see below), June's
row is the source_template FK of two CONSOLIDATED batches under
on_delete=PROTECT, and re-pointing a template a real book was already parsed
with is exactly what ensure_source_template's --update-map guard exists to
make loud. Each layout carries its own first-hand provenance block below.

THE HEADER STRINGS ARE MATCHED BYTE-EXACT
-----------------------------------------
core.ingestion reads the sheet's header row, applies `str(cell).strip()` and
nothing else - no case folding, no whitespace collapse, no alias fallback (see
ingestion._get). A value here that is "tidied up" therefore matches NOTHING
and every row silently resolves that field to None. Do not normalise these
strings; they are a record of what the file actually says.

This module imports NOTHING from core (not even models) - it is pure data, and
it never touches the money path (seam (a) untouched).
"""

# ---------------------------------------------------------------------------
# Client closure export - the "hybrid headers" layout
# ---------------------------------------------------------------------------
# PROVENANCE, verified first-hand 2026-08-09 against
# client_data/'concord testing data june.xlsx'
# (md5 455ba104337bd797d5261c0db39617b6 - the file Pooja uploaded during the
# June test pass; the same bytes the working local template row was derived
# from). Sheet 'Sheet', headers on row 1 (header_row_index 0), 385 rows.
#
# WHY IT IS CALLED "HYBRID": the export mixes two header vocabularies in one
# row - four lowercase snake_case labels straight out of a system export
# ('policy_no', 'partner', 'net_premium' and a MISLEADING 'insurer') sitting
# beside title-case business labels ('Plan Type', 'Sum Assured', ...).
#
# THE TRAP, and why it is worth this many lines: column B is LABELLED
# 'insurer' and actually holds CUSTOMER names. Proof inside the same file -
# it carries a SECOND header block at sheet row 311, and there the identical
# column is labelled 'Customer Name' while column AA is labelled
# 'Company Name'. Verified by reading the rows either side:
#     row 2   B='ADITYA RAVINDRA GOKHALE'  AA='ICICI Lombard General ...'
#     row 311 B='Customer Name'            AA='Company Name'   (the 2nd header)
#     row 312 B='Mata Din Bhoot'           AA='Care Health Insurance Ltd'
# So `insurer` maps to column AA, 'Company Names' (PLURAL - it differs from
# the Master Payout template's singular 'Company Name'), and the column
# labelled 'insurer' is NOT mapped at all. Mapping the obvious-looking header
# would have pointed every policy's insurer at a customer's name, and the D2
# resolver would have held the entire book against an unknown insurer.
#
# THE INVISIBLE CHARACTER: the real file's net-premium header is
# '\xa0net_premium' - it carries a LEADING NON-BREAKING SPACE. The mapped
# value below is the plain 'net_premium' because ingestion strips the header
# before matching and str.strip() removes U+00A0 (it is whitespace to Python).
# Both facts are true and both matter: the file has the character, the map
# must not.
#
# customer_name is DELIBERATELY UNMAPPED (OQ-9: PII - production capture and
# retention are still the client's decision), even though column B holds it.
# `segment` and `remark` have no column in this export. (The JULY map below
# now maps `remark` anyway, ahead of the column - see the note on that key.
# This hybrid/June map is a HISTORICAL layout and is left as the file was.)
#
# RISK, stated rather than assumed: this is JUNE's shape. If July's book
# differs, this map is wrong - sniff the real headers the hour the file lands
# and re-derive with `ensure_source_template --update-map`.

HYBRID_TEMPLATE_NAME = 'Client closure export (hybrid headers)'

# Insertion order is the file's own column order, so a diff against the sheet
# reads top-to-bottom.
HYBRID_HEADERS = {
    'policy_no': 'policy_no',
    'product': 'Segment',
    'plan_type': 'Plan Type',
    'insurer': 'Company Names',
    'partner': 'partner',
    'net_premium': 'net_premium',
    'sum_insured': 'Sum Assured',
    'issue_date': 'Policy Issue Date',
    'vehicle_type': 'Vehicle Type',
    'ppt': 'PPT',
    'type_of_policy': 'Type Of Policy',
    'plan_sub_type': 'Plan Sub Type',
    'plan_name': 'Plan Name',
    'od_amount': 'OD',
    'tp_amount': 'TP',
    'gst_amount': 'GST',
    'login_date': 'Login Date',
    'ncb': 'NCB',
    'pt': 'PT',
    'lead_status': 'Lead Status',
    'vehicle_no': 'Vehicle No',
    'vehicle_make_model': 'Vehicle Make/Model',
    'fuel_type': 'Fuel Type',
}

HYBRID_TEMPLATE = {
    'name': HYBRID_TEMPLATE_NAME,
    # models.PolicySource.UPLOAD - spelled as its value rather than imported,
    # so this module stays import-free data (the command resolves it).
    'source': 'UPLOAD',
    'sheet_name': '',          # the first sheet
    'header_row_index': 0,     # row 1
    'column_map': HYBRID_HEADERS,
    # AUD-E1-004: this file's own data proves it. Measured 2026-09-07
    # over the staged rows: 121 and 132 rows respectively whose FIRST
    # component is > 12 - which can only be day-first - and ZERO rows
    # proving the opposite. Declared rather than assumed, so the ~99
    # ambiguous rows (both components <= 12) are read by a stated
    # contract instead of a silent global default.
    'date_format': 'DAY_FIRST',
}


# ---------------------------------------------------------------------------
# Client closure export - JULY 2026 layout
# ---------------------------------------------------------------------------
# PROVENANCE, verified first-hand 2026-08-12 by reading the real file's row 1
# with openpyxl: client_data/'Tanish_July_test Files.xlsx'
# (md5 797364752b9b07768ad4d1b08ccab81a - the July closure book attached to
# Pooja's 2026-08-11 21:29 mail). Sheet 'Master Final Sheet', 29 columns A..AC,
# headers on row 1 (header_row_index 0), 252 data rows.
#
# WHY A SECOND ENTRY RATHER THAN --update-map ON THE HYBRID ONE. The June RISK
# note above said to re-derive when July's shape differed. It differs - but
# the two maps must COEXIST, not supersede, for three verified reasons:
#   1. they genuinely conflict. Neither file contains the other's spellings
#      and ingestion._get matches BYTE-EXACT with no alias fallback, so one
#      merged map cannot read both books;
#   2. the hybrid row is the `source_template` FK of two CONSOLIDATED June
#      batches under on_delete=PROTECT - June's history must keep parsing;
#   3. tests_source_templates pins the hybrid map's 23 pairs, and editing
#      them in place would be re-pointing a template a real book was parsed
#      with (exactly what ensure_source_template's --update-map guard exists
#      to make loud).
#
# FOUR of the 23 mapped fields moved; the other 19 match June byte-exact:
#     policy_no    'policy_no'      -> 'Policy No.'
#     insurer      'Company Names'  -> 'Company Name'   (now SINGULAR)
#     partner      'partner'        -> 'Partner Name'
#     net_premium  'net_premium'    -> 'Net Premium Paid'
# July also ADDS columns June had none of, none of them mapped: 'Partner Name
# raw' (C), 'Partner Name Cleaned' (AC), 'Final Total Premium' (Y),
# 'RATE TO POSP' (Z), 'AMOUNT TO POSP' (AA).
#
# THE ONE DECISION THAT CAN GO QUIETLY WRONG - which partner column.
# The sheet carries THREE. `partner` maps to column B 'Partner Name', the
# client's CLEANED name, and NOT to column C 'Partner Name raw':
#   - column B has ALREADY folded 'BeyondSure Private Limited (SIBL)',
#     'RAGHAV SIBL' and 'RAGHAV SIBL(TIRUPATI)' into 'Tirupati', which is
#     in-house and correctly HOLDS (mail items 14/15);
#   - column C is the raw spelling and differs from B on 91 of the 252 rows,
#     so reading it would resolve those 8 SIBL rows to the PAYABLE master
#     partner id=9 and mint referral commission on BeyondSure's own book;
#   - column AC 'Partner Name Cleaned' is byte-identical to B on all 252
#     rows, so it is a redundant copy, not a third opinion.
# This is a one-line wrong-payout fork. It is recorded here, not left to
# whoever next reads the sheet.
#
# 'Company Name' (L) is the INSURER here - unlike June, this book has no
# misleading 'insurer'-labelled customer column, and no second header block.
#
# customer_name stays UNMAPPED (OQ-9 PII, as in June) even though column D is
# labelled exactly that. NOTE, because it is not obvious: customer_name is
# part of ingestion's de-dup identity, so mapping it later CHANGES what counts
# as a duplicate row.
#
# NOT CARRIED: 'Sum Assured' (T) is blank on the two Zuno health rows and
# 'PT'/'PPT' (R/S) are empty on all 252 - real gaps in the source file, not
# mapping gaps. A mapped-but-empty column holds; that is the intended failure.

JULY_TEMPLATE_NAME = 'Client closure export (July 2026 headers)'

# Insertion order is the file's own column order (A..AC), so a diff against
# the sheet reads top-to-bottom.
JULY_HEADERS = {
    'product': 'Segment',                       # A
    'partner': 'Partner Name',                  # B  - NOT C, see above
    'login_date': 'Login Date',                 # E
    'issue_date': 'Policy Issue Date',          # F
    'policy_no': 'Policy No.',                  # G
    'type_of_policy': 'Type Of Policy',         # H
    'plan_type': 'Plan Type',                   # I
    'plan_sub_type': 'Plan Sub Type',           # J
    'plan_name': 'Plan Name',                   # K
    'insurer': 'Company Name',                  # L  - SINGULAR in July
    'vehicle_no': 'Vehicle No',                 # M
    'vehicle_make_model': 'Vehicle Make/Model',  # N
    'vehicle_type': 'Vehicle Type',             # O
    'fuel_type': 'Fuel Type',                   # P
    'ncb': 'NCB',                               # Q
    'pt': 'PT',                                 # R
    'ppt': 'PPT',                               # S
    'sum_insured': 'Sum Assured',               # T
    'od_amount': 'OD',                          # U
    'tp_amount': 'TP',                          # V
    'net_premium': 'Net Premium Paid',          # W
    'gst_amount': 'GST',                        # X
    'lead_status': 'Lead Status',               # AB
    # NO SUCH COLUMN IN THE JULY FILE - mapped ahead of it ON PURPOSE (s98).
    # D-22 settles that the Fire Preferred-vs-Decline flag lives in a `Remark`
    # column (Pooja, WhatsApp 2026-08-14: "Let's keep it as a column
    # 'Remark '"), and `remark_guard` exists to HOLD a Fire policy that
    # carries one. But the guard reads `Policy.remark`, ingestion fills that
    # field only from `column_map['remark']`, and this map had no such key -
    # so the value could never land and the guard could never fire, not even
    # on the first real remark it was written to catch. Mapping it NOW costs
    # nothing and closes that: _get() returns None for a header the file does
    # not have (ingestion.py _get -> column_map lookup, then raw.get), so
    # `remark` stays '' on this book and the 252-row ingest is byte-identical;
    # the only header validation is the duplicate check, which ignores absent
    # labels. Her trailing space is harmless - parse_workbook strips every
    # header before matching (ingestion.py:378), so 'Remark ' matches 'Remark'.
    'remark': 'Remark',
    # NO SUCH COLUMNS IN ANY FILE RECEIVED SO FAR - mapped ahead of them ON
    # PURPOSE (MOTOR-PARAMS-1; the s98 `remark` precedent directly above).
    # Pooja's 2026-08-27 mail names six columns to be "available in the
    # system" for FUTURE motor calculations. Vehicle Make/Model (col N) was
    # already mapped; these are the other five, spelled exactly as her mail
    # spells them. _get() returns None for a header a file lacks, so every
    # existing book ingests byte-identically; the day her sheet carries the
    # columns they land in product_attributes with no code change. They are
    # CAPTURED, never computed on - none is a motor pricing input today.
    'vehicle_age': 'Vehicle Age',
    'gvw': 'GVW',
    'vehicle_zone': 'Vehicle Zone',
    'total_passengers': 'Total Passengers',
    'vehicle_cc': 'Vehicle CC',
}

JULY_TEMPLATE = {
    'name': JULY_TEMPLATE_NAME,
    'source': 'UPLOAD',
    # PINNED EXPLICITLY, never "the first sheet": the workbook also holds
    # 'final Sheet' (266 rows - 14 MORE policies), plus two hidden working
    # sheets. Sheet ORDER is not a contract; the client named this one.
    'sheet_name': 'Master Final Sheet',
    'header_row_index': 0,     # row 1
    'column_map': JULY_HEADERS,
    # AUD-E1-004: this file's own data proves it. Measured 2026-09-07
    # over the staged rows: 121 and 132 rows respectively whose FIRST
    # component is > 12 - which can only be day-first - and ZERO rows
    # proving the opposite. Declared rather than assumed, so the ~99
    # ambiguous rows (both components <= 12) are read by a stated
    # contract instead of a silent global default.
    'date_format': 'DAY_FIRST',
}


# ---------------------------------------------------------------------------
# Client closure export - the 25-AUG 2026 JULY BOOK (Pooja's own working)
# ---------------------------------------------------------------------------
# PROVENANCE, verified first-hand 2026-08-25 by reading the real file's row 1
# with openpyxl: client_data/'Master payout July __to be shared for
# Tanish.xlsx' (md5 912e9f60b681cdf8aaeb9e887c2dacfd - the attachment to
# Pooja's 2026-08-25 15:10 reply; DECISIONS D-28 makes it THE July book).
# One sheet, 'Sheet1', 46 named columns + one unnamed trailer, headers on row
# 1, 280 data rows (276 policy numbers).
#
# WHY A THIRD ENTRY. The 23 mapped labels are the JULY ones byte-for-byte
# EXCEPT ONE, and that one is a wrong-payout fork:
#     partner   'Partner Name'  ->  'Partner Name Cleaned'
# In `Master Final Sheet` column B 'Partner Name' held the CLEANED name. In
# this file the SAME header sits on column C and holds the RAW spelling
# ('XLNC', 'LKP SECURITY PVT LTD (PAN INDIA)', 'PIPL'), while column A
# 'Partner Name Cleaned' holds the cleaned one. Measured (2026-08-25 recheck,
# U-08): reading 'Partner Name' here leaves 15 rows of ALREADY-KNOWN partners
# unresolved (11 of them XLNC, including both SAAS portability policies).
# Re-pointing template 7 is refused by design (it is the FK of the
# CONSOLIDATED batch 8), so this is its own layout.
#
# sheet_name is 'Sheet1' - pinned by name like July's, never "first sheet".
#
# customer_name stays UNMAPPED, and here that is LOAD-BEARING rather than a
# PII nicety (U-08): every one of the 143 loaded July policies has
# customer_name '' because template 7 never mapped it, and the de-dup
# identity INCLUDES the customer name. Mapping it would give all 252 known
# rows a NEW identity and the front door would create a second Policy for
# every one of them - July doubled, silently, all of it VALID.
#
# remark <- 'Remark' is carried exactly as July's map carries it: this file
# has NO 'Remark' column (its col 30 'Rational if changes in the policy' is
# empty on all 280 rows), so remark stays '' and the content signature of
# every known row matches batch 8's. Mapping col 30 instead would be a
# different reading of the same field than batch 8 took, and D-22 names
# 'Remark' as the column.
#
# NOT MAPPED (no canonical field): 'Partner Type', 'GST Non GST Status',
# 'TDS %.' and her computed rate/gross/GST/TDS/net columns 33-46 - those are
# the ORACLE the answer log reads, not ingestion inputs. 'Partner Name.'
# (col 29, the legal payee) is a naming fact for the payout advice, not a
# partner-resolution input.
#
# THE DUPLICATE HEADER, found by the front door itself on the first sandbox
# run (2026-08-25): the file carries 'GST' TWICE - col 24 (the premium's GST,
# which this map reads as gst_amount and batch 8 carried on 39 motor rows)
# and col 35 (her EMPTY template block, 0 of 280 rows filled). parse_workbook
# REFUSES a duplicate header the template maps to, correctly - so the act
# script (scripts/s101_july_reingest.py) renames the empty duplicate in the
# CORRECTED COPY it ingests, audited beside the D-34 date cell. This map
# stays 'GST' because that is the header the real column carries.

AUG25_TEMPLATE_NAME = 'Client closure export (25-Aug 2026 July book)'

AUG25_HEADERS = dict(JULY_HEADERS)
AUG25_HEADERS['partner'] = 'Partner Name Cleaned'      # A - NOT C, see above

AUG25_TEMPLATE = {
    'name': AUG25_TEMPLATE_NAME,
    'source': 'UPLOAD',
    'sheet_name': 'Sheet1',
    'header_row_index': 0,     # row 1
    'column_map': AUG25_HEADERS,
    # AUD-E1-004: this file's own data proves it. Measured 2026-09-07
    # over the staged rows: 121 and 132 rows respectively whose FIRST
    # component is > 12 - which can only be day-first - and ZERO rows
    # proving the opposite. Declared rather than assumed, so the ~99
    # ambiguous rows (both components <= 12) are read by a stated
    # contract instead of a silent global default.
    'date_format': 'DAY_FIRST',
}


# ---------------------------------------------------------------------------
# Client closure export - the AUGUST 2026 file (D-86)
# ---------------------------------------------------------------------------
# PROVENANCE, read first-hand 2026-10-08 with openpyxl:
# client_data/'Testing File August Concord Testing whatsapp.xlsx' (md5
# 25b1809fd89c4524f817f1eab63a284c - the file finance sent back with her
# answers of 2026-10-08). Three sheets; the one to load is 'For use' (her
# name for it), 44 columns, headings on row 1, 350 data rows.
#
# It is the 25-Aug layout - same 23 labels, partner from 'Partner Name
# Cleaned', customer name unmapped for the same reason - on a different
# sheet name, plus the three columns this file is the first to FILL:
#   'AGE'          the customer's age on a health row (the PSU row is priced
#                  by it - core.health_age_band); finance also writes a
#                  vehicle's age there on a motor row, which keys nothing.
#   'Discription'  what the Remark beside it is ('Passengers').
#   'Remark'       the value (already mapped; ingestion.DESCRIBED_REMARKS
#                  stages a described one under its typed attribute).
# Each of the three headings appears TWICE on the sheet (columns 29-31 and
# 42-44); the first block is blank on every row, so the front door reads the
# filled one and says so (DUPCOL-1). If a later file fills both it refuses,
# loudly - which is right.
AUG26_TEMPLATE_NAME = 'Client closure export (August 2026 file)'

AUG26_HEADERS = dict(AUG25_HEADERS)
AUG26_HEADERS['age'] = 'AGE'
AUG26_HEADERS['remark_description'] = 'Discription'

AUG26_TEMPLATE = {
    'name': AUG26_TEMPLATE_NAME,
    'source': 'UPLOAD',
    'sheet_name': 'For use',
    'header_row_index': 0,     # row 1
    'column_map': AUG26_HEADERS,
    # Measured on the file's own 'Policy Issue Date' and 'Login Date'
    # columns: day-first, as the 25-Aug book (rows whose first component is
    # above 12 exist; none prove the opposite).
    'date_format': 'DAY_FIRST',
}


# The tracked templates, by name. Add a layout here (with its provenance
# comment) rather than creating one by hand in a database.
TRACKED = {
    HYBRID_TEMPLATE_NAME: HYBRID_TEMPLATE,
    JULY_TEMPLATE_NAME: JULY_TEMPLATE,
    AUG25_TEMPLATE_NAME: AUG25_TEMPLATE,
    AUG26_TEMPLATE_NAME: AUG26_TEMPLATE,
}


def spec_for(name):
    """The tracked spec for `name`, or None. Callers decide how loud to be."""
    return TRACKED.get(name)


def names():
    """Every tracked template name (stable order)."""
    return list(TRACKED)
