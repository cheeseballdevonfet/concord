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
}


# The tracked templates, by name. Add a layout here (with its provenance
# comment) rather than creating one by hand in a database.
TRACKED = {
    HYBRID_TEMPLATE_NAME: HYBRID_TEMPLATE,
    JULY_TEMPLATE_NAME: JULY_TEMPLATE,
}


def spec_for(name):
    """The tracked spec for `name`, or None. Callers decide how loud to be."""
    return TRACKED.get(name)


def names():
    """Every tracked template name (stable order)."""
    return list(TRACKED)
