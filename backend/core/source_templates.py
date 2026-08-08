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
# `segment` and `remark` have no column in this export.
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


# The tracked templates, by name. Add a layout here (with its provenance
# comment) rather than creating one by hand in a database.
TRACKED = {
    HYBRID_TEMPLATE_NAME: HYBRID_TEMPLATE,
}


def spec_for(name):
    """The tracked spec for `name`, or None. Callers decide how loud to be."""
    return TRACKED.get(name)


def names():
    """Every tracked template name (stable order)."""
    return list(TRACKED)
