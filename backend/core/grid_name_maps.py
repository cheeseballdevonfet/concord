"""s64 RUN-SITE: the DECLARED canonical-name -> grid-token mapping pairs.

Pure data + provenance. Applied through the audited
grid_membership.add_alias service by the map_grid_names command (dry-run
by default). No Django imports beyond models' choice sets; computes
nothing.

WHAT MAY LIVE HERE: only pairs BOTH of whose sides come from a TRACKED
source - the book row labels in grid_parse_specs.py (anchor-verified
first-hand at load time, so they ARE the stored source keys) and the
canonical insurer names in the seed_reference_data command. Nothing is
inferred from an untracked or protected source, and NO real rate, partner
name or GSTIN appears here.

WHAT DELIBERATELY DOES NOT: every family whose spellings only exist in the
protected books or in ops data that has not arrived yet. Those are named
TODO blocks below with WHO supplies them - an unmapped policy HOLDs, which
is the safe failure. Guessing a pair here would silently mis-rate every
policy under that name (NO SILENT WRONG PAYOUT).

A pair carries its own provenance string; map_grid_names prints it, so the
human reviewing the dry-run before the gated apply sees WHY each pair
exists without opening this file.
"""
from dataclasses import dataclass, field

from core import models

H = models.ProductLine.HEALTH
L = models.ProductLine.LIFE
S = models.ProductLine.SME
T = models.ProductLine.TRAVEL


@dataclass(frozen=True)
class NamePair:
    """One mapping: a source spelling the resolver will meet on a real
    policy -> a member token the loaded grid already grants."""
    product: str
    table: str
    source_key: str
    member_value: str
    provenance: str
    match_attrs: dict = field(default_factory=dict)


# ---------------------------------------------------------------------------
# HEALTH - health_rate_row (source_field 'insurer'; the table's own entries
# are the book's B-column row labels, grid_parse_specs._HEALTH_ROW_LABELS).
# Canonical names come from seed_reference_data.INSURERS.
# ---------------------------------------------------------------------------

_HEALTH = (
    ('IFFCO Tokio General Insurance Company Limited', 'ROW_IFFCO_TOKIO',
     "book row B8 'Iffco Tokio' = the master's sole IFFCO Tokio entity"),
    ('Tata AIG General Insurance Company Limited', 'ROW_TATA_AIG',
     "book row B10 'Tata AIG' = the master's sole Tata AIG entity"),
    ('Care Health Insurance Ltd', 'ROW_CARE',
     "book row B25 'Care' = the master's sole Care entity"),
    ('Go Digit General Insurance Limited', 'ROW_CLUSTER_9',
     "book row B22 cluster lists 'Go Digit' among its nine insurers"),
    ('Zuno General Insurance Ltd', 'ROW_CLUSTER_9',
     "book row B22 cluster lists 'Zuno' among its nine insurers"),
    ('ICICI Lombard General Insurance Company Limited', 'ROW_ICICI',
     "book row B11 'ICICI' - REVIEW BEFORE APPLY: the master holds exactly "
     "one ICICI general/health entity (ICICI Prudential is life and "
     "appears only on the Life sheet), so the row is unambiguous WITHIN "
     "the master; confirm with finance if their book ever means another"),
)

# EXCLUDED FROM HEALTH, each for a stated reason (never a silent omission):
#   - EVERY HDFC row (B16/B17/B18/B19/B20 -> ROW_HDFC_OPTIMA_SECURE /
#     ROW_HDFC_OTHER_THAN_OS / ROW_HDFC_NONPREF_DEDUCT /
#     ROW_HDFC_NONPREF_NONDEDUCT_OS / ROW_HDFC_NONPREF_NONDEDUCT_OTHER):
#     the book splits ONE insurer across five rows by plan family /
#     preferred / deductible, and the master carries a single HDFC ERGO
#     canonical name. A name-only pair would pin every HDFC health policy
#     to one arbitrary row's rate. Needs the discriminator answer
#     (SPRINT_RUN_SITE_PLAN section 5 ask) plus match_attrs pairs.
#   - ROW_PA (B36 'PA'): a Personal Accident ROW, not an insurer - its
#     source is a product/segment discriminator nobody has pinned.
#   - ROW_SBI_NI_UNITED (B29 'SBI, New India, United'): none of those three
#     is in the tracked master. NOTE for whoever adds them: 'National
#     Insurance Company Limited' (which IS in the master) is a DIFFERENT
#     insurer from 'New India' - do not map it here.
#   - ROW_MANIPAL_CIGNA / ROW_NIVABUPA / ROW_BAJAJ_ALLIANZE /
#     ROW_ADITYA_BIRLA_LIBERTY and the remaining cluster-9 members: not in
#     the tracked master yet; they map when the real insurer master lands.
#   - The Oriental Insurance Company Limited: no health row carries it.

PAIRS = [NamePair(H, 'health_rate_row', source, token, why)
         for source, token, why in _HEALTH]


# ---------------------------------------------------------------------------
# TODO blocks - NOT authorable from tracked sources. Each names its owner.
# ---------------------------------------------------------------------------
#
# TRAVEL / travel_insurer_allowlist  (source_field 'insurer')
#   The allowlist's members are the C6 list cell inside the protected rate
#   book; the tracked spec does not carry the spellings. Author them from a
#   `map_grid_names --list --product TRAVEL` read of the loaded table (part
#   of the gated act), pairing each listed spelling with the master's
#   canonical name. NEVER add an insurer the C6 list omits - the allowlist
#   exists precisely to HOLD unlisted travel insurers.
#
# LIFE / life_plan_alias  (source_field product_attributes['plan_name'])
#   Needs the real plan spellings ops uses on Life closure rows - they
#   arrive with the first real Life book. One pair per spelling; the 24
#   book tokens are in grid_parse_specs._LIFE_PLAN_ROWS.
#
# SME / sme_insurer_category  (SCOPE, source_field 'insurer')
#   Cat A / Cat B membership spellings live in the book's C4/D4 cells; read
#   them with --list and pair against the master, same as TRAVEL.
#
# SME / sme_sub_line_map  (source_field 'segment' - the platform-authored
#   table create_mapping_table makes; the dimension re-declaration ships in
#   S-3 and only takes effect on the real DB at the gated re-load)
#   OWED BY FINANCE: which raw policy SEGMENT maps to which sub-line token
#   (grid_parse_specs._SME_ROWS). Segment alone cannot decide every row -
#   Fire preferred-vs-decline and the CAR/CPM size splits need either a
#   match_attrs discriminator or finance's explicit word that a segment
#   value maps 1:1.


def declared_products():
    """Products that actually have declared pairs (so the command can loop
    without inventing empty work)."""
    return {p.product for p in PAIRS}


def pairs_for(product):
    return [p for p in PAIRS if p.product == product]
