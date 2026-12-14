"""s64 RUN-SITE: the DECLARED canonical-name -> grid-token mapping pairs.

Pure data + provenance. Applied through the audited
grid_membership.add_alias service by the map_grid_names command (dry-run
by default). No Django imports beyond models' choice sets; computes
nothing.

WHAT MAY LIVE HERE: only pairs BOTH of whose sides come from a TRACKED
source - the book row labels in grid_parse_specs.py (anchor-verified
first-hand at load time, so they ARE the stored source keys) and the
canonical insurer names in EITHER the seed_reference_data command OR an
AUDITED insurer-master create: the s78 local creates (2026-08-10:
Pooja's filled name-mapping sheet answered every open company name; the
creates ran under the s77 recorded go and each carries an
insurer_created AuditLog row - the master row, not the protected sheet,
is the tracked side) and the client's own hosted creates (pooja.shedge's
2026-08-07 insurer_created rows, carried by the PROVEN 2026-08-09 hosted
dump and live-verified with zero audit drift, WORKLOG s80/s81).
Nothing is inferred from an untracked or protected source, and NO real
rate, partner name or GSTIN appears here.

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
    policy -> a member token the loaded grid already grants.

    s101: `alternatives` makes the pair a CANDIDATE SET - the token could be
    member_value OR any alternative, and nothing on the policy says which.
    The resolver prices such a policy only when every reading agrees
    (rate_resolver._base_cell_lookup); otherwise it holds naming each
    reading. Every value must already be a legal token of the table."""
    product: str
    table: str
    source_key: str
    member_value: str
    provenance: str
    match_attrs: dict = field(default_factory=dict)
    alternatives: tuple = ()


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

# s78 additions (docs/SPRINT_DEMO_READY_PLAN.md slice 1 Act 4, the s77
# recorded go): canonical names = the audited s78 insurer-master creates
# off Pooja's filled sheet; tokens = the same anchor-verified book rows as
# above. The byte-obvious pairs ONLY - every ambiguous family stays in the
# exclusion list below with its reason.
_HEALTH_S78 = (
    ('Royal Sundaram General Insurance Company Limited', 'ROW_CLUSTER_9',
     "book row B22 cluster lists 'Royal' (map_grid_names --list, s78); "
     "the s78 master row is the sole Royal Sundaram entity"),
    ('Raheja QBE General Insurance Co Ltd', 'ROW_CLUSTER_9',
     "book row B22 cluster lists 'Raheja'; the s78 master row is the "
     "sole Raheja entity"),
    ('Niva Bupa Health Insurance Company Limited', 'ROW_NIVABUPA',
     "book row B13 'Nivabupa' = the s78 master's sole Niva Bupa entity"),
    ('Manipal Cigna Health Insurance Company Limited', 'ROW_MANIPAL_CIGNA',
     "book row B7 'Manipal Cigna' = the s78 master's sole Manipal Cigna "
     "entity"),
    ('Liberty General Insurance Limited', 'ROW_ADITYA_BIRLA_LIBERTY',
     "book row B24 'Aditya Birla, Liberty' names Liberty on the row "
     "itself; the s78 master row is the sole Liberty entity"),
    ('Future Generali India Insurance Company Limited', 'ROW_CLUSTER_9',
     "book row B22 cluster lists 'Future Generali' byte-exact"),
    ('Universal Sompo General Insurance Company Limited', 'ROW_CLUSTER_9',
     "book row B22 cluster lists 'Universal Sampo' - the book's own "
     "spelling of this insurer (Pooja's fill: 'Universal Sompo')"),
)

# s81 hosted reconciliation (AUD-F1-004, docs/SPRINT_DEMO_READY_PLAN.md
# slice 4): the HOSTED master's canonical Royal Sundaram row is
# pooja.shedge's own 2026-08-07 create, spelled SHORT ('Royal Sundaram'),
# while the local canonical is the s78 LONG spelling above. Policies
# resolve to their OWN master's canonical name, so each side needs the
# pair keyed to ITS canonical; the other side's pair sits inert (no
# policy ever carries the foreign spelling after resolution). Declaring
# BOTH here keeps the module the single tracked source for both DBs -
# a verbatim replay can never twin the master because the insurer act is
# an add_alias to her row, never a second create.
_HEALTH_S81_HOSTED = (
    ('Royal Sundaram', 'ROW_CLUSTER_9',
     "book row B22 cluster lists 'Royal'; 'Royal Sundaram' is the HOSTED "
     "master's canonical spelling (pooja.shedge's audited 2026-08-07 "
     "create, proven 2026-08-09 dump + zero-drift live check s80/s81); "
     "inert locally where the canonical is the s78 long spelling"),
)

# s90 additions (docs/SPRINT_JULY_PREP_PLAN.md ACT 3, under Tanish's
# 2026-08-12 go for every applicable seam): the pairs the REAL July book
# needs. Canonical names are the s90 AUDITED insurer-master creates/rows
# (act 2, insurer_created / insurer_alias_added rows); tokens are the same
# anchor-verified book rows as above. Every one of these was previously an
# exclusion; each is promoted with the reason its exclusion no longer holds.
_HEALTH_S90 = (
    ('Aditya Birla Health Insurance Company Limited',
     'ROW_ADITYA_BIRLA_LIBERTY',
     "book row B24 is labelled 'Aditya Birla, Liberty' and NAMES Aditya "
     "Birla on the row itself - the identical basis as the Liberty pair "
     "above, which has been in force since s78. Previously unmappable for "
     "one reason only: the master had NO Aditya Birla entity, so an alias "
     "had no target (the grid knew the book's short label, the master knew "
     "nothing). The s90 act-2 create fixed that. NOT aliased onto Liberty "
     "in the MASTER - they share a book ROW but are different companies; "
     "sharing a rate row is a grid fact, not an identity."),
    ('Zurich Kotak', 'ROW_CLUSTER_9',
     "book row B22 cluster lists 'Kotak'. The exclusion note this replaces "
     "said the rename question 'rides the 2026-08-10 mail item 4h' - that "
     "is STALE: item 4h was ANSWERED by Pooja's 2026-08-10 16:40 sheet "
     "fill, which the 2026-08-11 consolidated ask lists under DELIBERATELY "
     "NOT ASKED (already answered), and the answer is recorded in our own "
     "master as an AUDITED alias - AuditLog id=1882, actor finance, "
     "2026-08-10: 'Kotak Mahindra General Insurance Company Limited' -> "
     "Zurich Kotak. So this pair bridges a SPELLING over an identity the "
     "master already asserts, not a rate decision nobody has made."),
    ('Magma HDI General Insurance Company Limited', 'ROW_CLUSTER_9',
     "book row B22 cluster lists 'Magma' byte-exact. The exclusion below "
     "said the remaining cluster-9 members 'map when the master learns "
     "them' - the s90 act-2 create is the master learning it. Buys ZERO "
     "payable rows this cycle (both July Magma rows are in-house), and is "
     "authored anyway so a future non-in-house Magma row does not hold on "
     "a spelling we had already resolved."),
)

# ---------------------------------------------------------------------------
# TRAVEL, s109 (2026-09-10): the SAME spelling gap D-03 met on motor and s90
# on health, found on the travel allowlist by the April load (D-64). The
# loaded travel_insurer_allowlist carries the book's own shorthand 'Tata
# AIG' (the C6 list cell, byte-identical in the July, May-June and April
# books); the master holds exactly ONE Tata AIG entity, whose canonical
# name is what every policy carries - the reading the SME category pair
# already applies. Measured s109: the two Tata AIG travel policies on the
# July cycle (7103081561 / 7103081544, Param Investopedia, issued
# 2026-04-23) HOLD on "no membership entry for Tata AIG General Insurance
# Company Limited in travel_insurer_allowlist" in EVERY month's table. A
# spelling over an identity the master already asserts - not an insurer
# the C6 list omits, and not a rate decision.
# ---------------------------------------------------------------------------
_TRAVEL_S109 = (
    ('Tata AIG General Insurance Company Limited', 'ALLOWED',
     "the loaded travel_insurer_allowlist carries the book's own shorthand "
     "'Tata AIG' (C6 list; July, May-June and April books alike) and the "
     "master holds exactly one Tata AIG entity - the same reading as the "
     "SME category pair. Measured s109: 7103081561 / 7103081544 (Param "
     "Investopedia, 2026-04-23, TRAVEL) held on this spelling in every "
     "month's table. A spelling bridge, not a rate decision."),
)

# ---------------------------------------------------------------------------
# TRAVEL - travel_insurer_allowlist (source_field 'insurer'). The allowlist's
# members are the C6 list cell inside the protected rate book; the TODO block
# below says to author pairs from a --list read of the LOADED table against
# the master's canonical name, and NEVER to add an insurer the C6 list omits.
# That is exactly what this is: 'Care' IS on the loaded allowlist.
# ---------------------------------------------------------------------------
_TRAVEL_S90 = (
    ('Care Health Insurance Ltd', 'ALLOWED',
     "the loaded travel_insurer_allowlist carries the book's own spelling "
     "'Care' (map_grid_names --list --product TRAVEL, s90); 'Care Health "
     "Insurance Ltd' is the master's SOLE Care entity and the seed's "
     "canonical name. The allowlist is a membership gate, not a rate: the "
     "pair says this insurer is on the list the book prints, nothing more."),
)

# s101 additions (docs/SPRINT_SETTLED_BUILD_PLAN.md, Tanish 2026-08-25
# "Seam (a), dossier, your go"). Two kinds of pair land here for the first
# time, and the second changes what a pair can MEAN:
#
#   (1) Star Health joins the B22 cluster the moment the master learns it
#       (the act-E insurer create): the exact clause the TODO below has
#       carried since s90 ("they map when it learns them").
#
#   (2) HDFC ERGO. The book splits ONE insurer across FIVE rows by plan
#       family / preferred / deductible, and the master carries one
#       canonical name. Until s101 the only honest statement was "no pair"
#       - and every HDFC policy held with a reason naming some OTHER
#       insurer's cell. The candidate-set pair below states the truth
#       instead: the insurer could be any of the five rows. The resolver
#       then prices a policy on it ONLY when every reading agrees on rate
#       and basis, and holds otherwise naming each reading - which for a
#       RENEWAL is "2.8000 on four rows, 15.0000 on ROW_HDFC_NONPREF_DEDUCT",
#       the one fact (deductible plan or not) nobody has given us. Measured
#       2026-08-25 on version 16: the deductibles row is a single 15.0000
#       ANY cell (finance 2.4 "It applies to both", recorded PARTIAL), so it
#       IS a candidate reading for every transaction type.
#       The two refinements narrow that set where the record already does:
#         - plan_name 'OPTIMA SECURE PLUS' -> ROW_HDFC_OPTIMA_SECURE alone.
#           Pooja 2026-08-25 (mail item 6 + WhatsApp): 17.5% for
#           2800000046893900 000, "as per the fresh grid rate" - and 17.5000
#           is exactly the TYPE_1 FRESH / SA_GTE_10L cell of that row and
#           no other. Her own net (10,704.12) is that cell through the
#           frozen formula.
#         - plan_name 'Optima Secure' -> {ROW_HDFC_OPTIMA_SECURE,
#           ROW_HDFC_NONPREF_NONDEDUCT_OS}. Pooja 2026-08-07 (item 5): the
#           Plan Name column decides Optima-Secure-or-not; the book's own
#           labels put "Optima Secure" on rows 16 and 19 and row 19 under
#           "Non Deductibles". Preferred vs non-preferred stays UNANSWERED,
#           so it stays a two-row set: PORTABILITY / RENEWAL agree across
#           both (0 / 2.8), FRESH does not (17.5 vs 14) and holds.
#       Adjacent inputs, measured (see the dossier): 'Optima Restore',
#       'TOP UP', a blank plan -> the five-row set; a 'TOP UP' renewal
#       therefore HOLDs on the 15%-vs-2.8% disagreement rather than paying
#       2.8% on a plan the book may price at 15%.
_HEALTH_S101 = (
    ('Bajaj Allianz General Insurance Company Limited', 'ROW_BAJAJ_ALLIANZE',
     (),
     "book row B14 'Bajaj Allianze' = the master's sole Bajaj Allianz "
     "entity (the s78 create). The s78 exclusion below said to map it 'when "
     "a health/SME row actually carries it' - the 25-Aug book does: "
     "12-8453-0000012384-11 (D-34), a Bajaj health renewal Pooja prices at "
     "8% = this row's TYPE_1 RENEWAL/SA_LT_10L cell; her net 4,767.25 is "
     "that cell through the frozen formula",
     {}),
    ('Star Health and Allied Insurance Co Ltd', 'ROW_CLUSTER_9', (),
     "book row B22 cluster lists 'Star Health' byte-exact; the s101 act-E "
     "insurer-master create (off the 25-Aug book's own spelling, the "
     "SERNET renewal row) is the master learning it - the s90 TODO clause",
     {}),
    ('HDFC ERGO General Insurance Company Limited', 'ROW_HDFC_NONPREF_DEDUCT',
     ('ROW_HDFC_NONPREF_NONDEDUCT_OS', 'ROW_HDFC_NONPREF_NONDEDUCT_OTHER',
      'ROW_HDFC_OPTIMA_SECURE', 'ROW_HDFC_OTHER_THAN_OS'),
     "CANDIDATE SET: book rows B16/B17/B18/B19/B20 split HDFC ERGO five "
     "ways by plan family / preferred / deductible and nothing on a policy "
     "row picks one; the resolver prices only when every reading agrees "
     "and holds naming each reading otherwise (s101, Tanish's seam-(a) go)",
     {}),
    ('HDFC ERGO General Insurance Company Limited', 'ROW_HDFC_OPTIMA_SECURE',
     (),
     "REFINEMENT: Pooja 2026-08-25, 17.5% for 2800000046893900 000 (plan "
     "'OPTIMA SECURE PLUS') 'as per the fresh grid rate' - 17.5000 is the "
     "TYPE_1 FRESH/SA_GTE_10L cell of ROW_HDFC_OPTIMA_SECURE and no other "
     "row; her net 10,704.12 is that cell through the frozen formula",
     {'plan_name': 'OPTIMA SECURE PLUS'}),
    ('HDFC ERGO General Insurance Company Limited', 'ROW_HDFC_OPTIMA_SECURE',
     ('ROW_HDFC_NONPREF_NONDEDUCT_OS',),
     "REFINEMENT to a two-row set: Pooja 2026-08-07 item 5 - the Plan Name "
     "column decides Optima-Secure-or-not; the book labels rows B16 and B19 "
     "'Optima Secure' (B19 under 'Non Deductibles'); preferred vs "
     "non-preferred is unanswered, so both rows stay candidates",
     {'plan_name': 'Optima Secure'}),
)

# D-82 (finance, 2026-10-07, WhatsApp, verbatim "correct" to "HDFC ERGO
# renewals: we pay 2.8% unless the policy is marked as a deductible plan").
# The five-row set above holds every HDFC renewal with no telling plan name,
# because the Deductibles row reads 15% and the other four read 2.8%. Her
# answer removes that one reading for a RENEWAL that is NOT marked
# deductible: its candidates are the four non-deductible rows, which agree,
# so it prices - at whatever those four cells say for its slab and sum
# insured, never a typed 2.8.
#   - `business_type` is the canonical transaction (RENEWAL only: her words
#     are about renewals; a FRESH or PORTABILITY policy keeps the five-row
#     set and whatever it did before);
#   - `deductible_plan` is the resolver's TOTAL boolean
#     (normalize.is_deductible_plan - the Plan Name says "deductible"). A
#     policy that IS marked does not match this entry and falls back to the
#     five-row set, i.e. it HOLDS as before: she said what such a policy
#     does not pay, not what it does;
#   - `health_pa_segment: False` keeps a Personal Accident renewal on its
#     own ROW_PA entry (s99) instead of making the two entries rivals.
# A renewal that also carries an 'Optima Secure' plan name matches that
# entry too; neither refines the other, the union is still within the four
# rows, and they agree.
_HEALTH_D82 = (
    ('HDFC ERGO General Insurance Company Limited',
     'ROW_HDFC_NONPREF_NONDEDUCT_OS',
     ('ROW_HDFC_NONPREF_NONDEDUCT_OTHER', 'ROW_HDFC_OPTIMA_SECURE',
      'ROW_HDFC_OTHER_THAN_OS'),
     "D-82: Pooja 2026-10-07 (WhatsApp), 'correct' to 'HDFC ERGO renewals: "
     "we pay 2.8% unless the policy is marked as a deductible plan' - a "
     "renewal not marked deductible is on one of the four non-deductible "
     "rows (B16/B17/B19/B20), never the Deductibles row B18; her July sheet "
     "pays the three such renewals 2.8%",
     {'business_type': 'RENEWAL', 'deductible_plan': False,
      'health_pa_segment': False}),
)

# EXCLUDED FROM HEALTH, each for a stated reason (never a silent omission):
#   - HDFC rows as PLAIN single-row pairs: STILL excluded (the s101 pairs
#     above are a candidate SET and plan-conditioned refinements, never a
#     name-only pin to one row's rate). A blank plan name resolves to the
#     five-row set and holds on the deductibles reading; that is the
#     correct failure until the variant definitions arrive (the call Pooja
#     accepted, 2026-08-25).
#   - ROW_PA (B36 'PA'): a Personal Accident ROW, not an insurer - its
#     source is a product/segment discriminator nobody has pinned.
#   - ROW_SBI_NI_UNITED (B29 'SBI, New India, United'): STILL EXCLUDED, and
#     the reason CHANGED at s90. 'The New India Assurance Company Limited'
#     IS now in the tracked master (the s90 act-2 create), so the old reason
#     ("none of those three is in the tracked master") no longer applies -
#     but TWO harder ones do, and they are not ours to answer:
#       (i) the row bands by CUSTOMER AGE. The age_sa_band dimension is
#           ACTIVE with a full vocabulary and NO BandScheme loaded, because
#           age has never been a captured input and no closure file - July
#           included - carries one. Mapping the name would move those rows
#           from a clear "unknown insurer" hold to an age-band hold, which
#           looks like progress and is not;
#       (ii) mail item 25 is open: the loaded PRIMARY block's own label is
#           'SBI, New India, United', while the non-primary N29/W29 blocks
#           read 'National, SBI, New India, United, Oriental'. Pooja owes
#           one line confirming which block governs.
#     NOTE, unchanged and still load-bearing: 'National Insurance Company
#     Limited' (which IS in the master) is a DIFFERENT insurer from
#     'New India' - do not map it here.
#   - 'Bajaj Allianz General Insurance Company Limited': EXCLUDED s78-s100
#     ("map it only under its own enumerated act when a health/SME row
#     actually carries it") - PROMOTED s101 above: the 25-Aug book carries
#     a Bajaj health renewal (12-8453-0000012384-11, D-34).
#   - 'IndusInd General Insurance' / 'Shriram General Insurance Company
#     Limited' (s78 master rows): no health book row carries either
#     (mail items 4f/4g); their rows HOLD at rate resolution.
#   - 'HDFC Life' / 'ICICI Pru Life' (s78 master rows): LIFE insurers -
#     the life chart maps by PLAN name (life_plan_alias), and the real
#     plan-spelling pairs are still owed (only 2 June life rows; the
#     chart-shape question rides the 2026-08-10 mail).
#   - The remaining cluster-9 members (Chola / Star Health): still not in
#     the tracked master; they map when it learns them. (Magma WAS in this
#     clause until s90 - the master learned it, so it is now a pair.)
#   - The Oriental Insurance Company Limited: no health row carries it.

# ---------------------------------------------------------------------------
# SME - sme_insurer_category (source_field 'insurer'; the table's own entries
# are the book's Cat A / Cat B membership spellings, loaded from the C4/D4
# cells). s97: OUR half of the 2026-08-12 item-2 thread.
# ---------------------------------------------------------------------------
# Pooja pushed back on item 2 and she was right about her half - but part of
# that ask was never hers. The loaded table is keyed on the rate book's SHORT
# spellings ('Tata Aig', 'ICICI') while real policies carry the insurer
# master's canonical LONG names, so the two could never meet. That is a
# name-spelling gap we close ourselves through this exact mechanism, the same
# s64/s78/s90 class - not a question for the client.
#
# MEASURED on the loaded July book (2026-08-12, read-only probe): 40 SME
# policies across four insurers - ICICI Lombard 17, Tata AIG 18, IndusInd 4,
# Care Health 1. The first two ARE in the table under a short spelling; the
# last two are genuinely ABSENT from it, and those two - and only those two -
# are the category question that went to Pooja.
_SME_S97 = (
    ('Tata AIG General Insurance Company Limited', 'CAT_A',
     "loaded sme_insurer_category entry 'Tata Aig' -> CAT_A; the master "
     "holds exactly one Tata AIG entity, so the long canonical name and the "
     "book's short spelling are the same insurer"),
    ('ICICI Lombard General Insurance Company Limited', 'CAT_A',
     "loaded sme_insurer_category entry 'ICICI' -> CAT_A; the master holds "
     "exactly one ICICI GENERAL entity (ICICI Prudential is life and carries "
     "no SME business), the same reading already applied to the health "
     "ROW_ICICI pair"),
)

# s106 additions (ALIAS-DECLARE-1, docs/SPRINT_TRUST_AND_FIX_PLAN.md 3g).
# NOT new decisions - these NINE pairs were already APPLIED to the live
# tables by one-off audited acts (s102 / s104 / sme_subline_apply), and
# every one of them encodes an answer Pooja has already given. They were
# never DECLARED here, which is the whole defect: `map_grid_names` replays
# only what this tuple carries, so the next month's book load left them
# behind and the documented recovery step did not bring them back.
#
# MEASURED, not asserted (docs/probes/s106/book_load_loss_probe.py, on a
# sandbox copy of the real database, 2026-08-28):
#   - book load alone            -> 2 of the 9 lost (both
#                                   sme_insurer_category, which IS a book
#                                   table so a new month recreates it
#                                   empty of aliases). Rs 935.07 of the
#                                   equivalent next-month business stops
#                                   pricing.
#   - book load + the per-month  -> ALL 9 lost, Rs 45,162.46 stops
#     create of the platform-       pricing. This is the operator's own
#     authored sub-line table       documented act (s102 did it for July,
#                                   s104 for May), so it is the realistic
#                                   case, not the pessimistic one.
# The July records already calculated are NOT affected either way: a
# policy resolves at its own as_of and keeps its own month's tables (D-43).
#
# The tokens are the SME block's own declared vocabulary
# (grid_parse_specs._SME_ROWS, carried on the sub_line / category
# RateDimensions); the canonical names are the insurer master's. Both
# sides tracked, per this module's rule.
_SME_S106_CATEGORY = (
    ('Care Health Insurance Ltd', 'CAT_A',
     "D-18, Pooja 2026-08-14: Care Health and IndusInd are Cat A. The "
     "book's own C4/D4 category lists name neither insurer, so there was "
     "no token to point at until she answered - which is why the TODO "
     "block below used to call this 'NOT ours to guess'. It was answered "
     "on 2026-08-14 and applied to the live table the same day; declaring "
     "it here is what makes the answer survive the next book load"),
    ('IndusInd General Insurance', 'CAT_A',
     "D-18, Pooja 2026-08-14, the same answer as Care Health above. Four "
     "July SME policies (Rs 935.07 of net payable) price through this "
     "single pair; without it they HOLD on an underivable category"),
)

# sme_sub_line_map is PLATFORM-AUTHORED (grid_membership.create_mapping_table
# makes it; no rate book carries it) and keys on 'insurer', with the policy's
# typed `type_of_policy` as the discriminator - so each pair is
# (insurer, type_of_policy) -> sub-line row. That shape is copied from the
# entries the acts actually wrote, never re-derived here.
_SME_S106_SUB_LINE = (
    ('ICICI Lombard General Insurance Company Limited',
     'FIRE_PREFERRED_REFERRED', {'type_of_policy': 'Fire Insurance'},
     "D-15, Pooja 2026-08-14 verbatim: 'go for Preferred unless "
     "specifically mentioned in the remarks column'. Grid row 7, not the "
     "Decline row 8"),
    ('ICICI Lombard General Insurance Company Limited', 'LIABILITY_ALL',
     {'type_of_policy': 'Professional Indemnity'},
     "the SME LIABILITY row - Professional Indemnity is liability "
     "business; applied s104 with the rest of the July sub-line set"),
    ('IndusInd General Insurance', 'BURGLARY',
     {'type_of_policy': 'Burglary Insurance'},
     "the SME BURGLARY row, named verbatim in the policy's Type of Policy "
     "column; applied s104"),
    ('IndusInd General Insurance', 'FIRE_PREFERRED_REFERRED',
     {'type_of_policy': 'Fire Insurance'},
     "D-15, the same Preferred/Referred reading as the ICICI pair above"),
    ('Tata AIG General Insurance Company Limited',
     'FIRE_PREFERRED_REFERRED', {'type_of_policy': 'Fire Insurance'},
     "D-15. Re-verified 2026-08-15 on the live table: the July Fire "
     "policy NI5130007328 prices at 12.0000% through this pair"),
    ('Tata AIG General Insurance Company Limited', 'GMC_GPA_GTLI',
     {'type_of_policy': 'Group Personal Accident'},
     "D-37, Pooja 2026-08-26: a GROUP personal accident policy takes the "
     "SME grid's GMC/GPA/GTLI row. This is the entry the 2026-08-14 act "
     "deliberately left out, written by s102_gpa_sme.py once she answered"),
    ('Tata AIG General Insurance Company Limited', 'TATA_AIG_GMC',
     {'type_of_policy': 'Group Mediclaim'},
     "D-16, Pooja 2026-08-14 verbatim: 'For Tata AIG, it will be the Tata "
     "AIG line' - grid row 20, not the combined GMC/GPA/GTLI row 19"),
)

# D-73 (Pooja, 2026-10-05, answering the 12-Sep six confirmations). Two
# pairs, both a confirm of what her own sheet and the grid already say:
#   * Workman: "You said it comes under Liability (All). That line is 12%,
#     same as your sheet. We pay 12%. OK?" -> "correct";
#   * Group Mediclaim for insurers OTHER than Tata AIG and HDFC takes the
#     GMC / GPA / GTLI line (4% on the 70% book, 5% on the 85%) -> "yes Tata
#     AIG and HDFC were exceptions." ICICI Lombard is the one such insurer
#     with a Group Mediclaim policy on the book today; another insurer's
#     first Group Mediclaim policy HOLDS (no entry) and takes the same pair
#     on this decision - no new client question.
_SME_S112_SUB_LINE = (
    ('Tata AIG General Insurance Company Limited', 'LIABILITY_ALL',
     {'type_of_policy': 'Workman Insurance'},
     "D-73, Pooja 2026-10-05 verbatim 'correct' to 'Workman policy "
     "5190094589 (Tata AIG) ... comes under Liability (All). That line is "
     "12% ... We pay 12%. OK?' - her 09-Sep 'Workman compensation comes "
     "under liability (All)', confirmed before applying"),
    ('ICICI Lombard General Insurance Company Limited', 'GMC_GPA_GTLI',
     {'type_of_policy': 'Group Mediclaim'},
     "D-73, Pooja 2026-10-05 verbatim 'yes Tata AIG and HDFC were "
     "exceptions.' - Group Mediclaim for every other insurer takes the "
     "GMC / GPA / GTLI line; policy 4016/x/100076671600 (Bluegrid, 70% "
     "book) pays 4%, as her sheet does"),
)

# D-84 (2026-10-07, the August testing file). Two SME names the first
# August policies carry and the July book never did. Neither is a new
# question - each is an answer already on record, declared so it is applied
# and survives the next book load:
#   * Shriram on SME is Category A. Pooja 2026-08-11, answer 23, verbatim
#     "Cat A. added in new grid attached." to "IndusInd and Shriram on SME -
#     we do not see rates for these in the grid; what rate applies?" - the
#     same sentence D-18 applied for IndusInd. The loaded category list
#     still carries no Shriram spelling, so the canonical name is paired
#     directly, as IndusInd and Care Health are.
#   * ICICI Lombard "Burglary Insurance" takes the BURGLARY row. Her
#     standing rule (2026-08-12): the SME sub-line is what the "Type of
#     policy" column says; "Burglary Insurance" names the row verbatim, the
#     reading the IndusInd pair already applies. Policy
#     4002/451319367/00/000 (Abchlor, 70% book): 11%, as her August sheet.
# The Shriram SME policy on the August file reads "Fire and burglary
# Insurance", which names no row; it was asked on 2026-10-07 rather than
# guessed between Fire (12%) and Burglary (11%), and answered Fire on
# 2026-10-08 (_SME_D86_SUB_LINE).
_SME_D84_CATEGORY = (
    ('Shriram General Insurance Company Limited', 'CAT_A',
     "D-84 - Pooja 2026-08-11 answer 23, verbatim 'Cat A. added in new "
     "grid attached.' (IndusInd and Shriram on SME); the IndusInd half was "
     "applied as D-18, this is the Shriram half, first needed by the "
     "August file"),
)
_SME_D84_SUB_LINE = (
    ('ICICI Lombard General Insurance Company Limited', 'BURGLARY',
     {'type_of_policy': 'Burglary Insurance'},
     "D-84 - the SME BURGLARY row, named verbatim in the policy's Type of "
     "Policy column (her 2026-08-12 rule: 'We refer to the column Type of "
     "policy for this'); the same reading as the IndusInd burglary pair. "
     "4002/451319367/00/000 pays 11% on the 70% book, as her August sheet"),
)

# ---------------------------------------------------------------------------
# MOTOR - motor_insurer_category (source_field 'insurer'). The table's 15
# source keys are the book's own row-4 Cat A / Cat B list strings, read in
# full and loaded anchor-verified. These pairs map the master's canonical
# names onto the book's shorthand keys - the s107 motor release act, under
# Tanish's recorded go (ledger s107 follow-on 12).
#
# DELIBERATELY ABSENT, each with its reason:
#   - 'United', 'Chola': book keys with NO master canonical row - a pair
#     needs both sides tracked; the master learns them when their business
#     first appears.
#   - 'Reliance': STILL NOT mapped to IndusInd, and now it never needs to
#     be. D-51 settles the STATEMENT file only. The question the exclusion
#     was holding open - does the book's motor 'Reliance' key cover
#     IndusInd - is answered by naming IndusInd's OWN category directly
#     (D-56 below), so nothing is ever inferred from one insurer's key to
#     another's business.
#   - Shriram WAS absent until D-86 (2026-10-08): the 85 book's Cat A list
#     carries 'Sriram' but the 70 book's own C4 list does not, and the one
#     product-scoped table serves both slabs - so a pair would have priced
#     a TYPE_1 Shriram motor policy on a book that left it out. The August
#     file brought the first such policies, they held, the question was
#     asked, and finance answered Cat A for the Regular book as well
#     (_MOTOR_D86_CATEGORY, declared after PAIRS' other motor entries).
# ---------------------------------------------------------------------------
M = models.ProductLine.MOTOR

_MOTOR_S107 = (
    ('Go Digit General Insurance Limited', 'CAT_A',
     "book Cat A key 'Go Digit' = the master's sole Go Digit entity"),
    ('Tata AIG General Insurance Company Limited', 'CAT_A',
     "book Cat A key 'Tata' = the master's sole Tata AIG entity"),
    ('ICICI Lombard General Insurance Company Limited', 'CAT_A',
     "book Cat A key 'ICICI' - the master's sole ICICI general entity "
     "(ICICI Pru is life; motor cannot mean it)"),
    ('HDFC ERGO General Insurance Company Limited', 'CAT_A',
     "book Cat A key 'HDFC' - the master's sole HDFC general entity "
     "(HDFC Life is life; motor cannot mean it)"),
    ('Zurich Kotak', 'CAT_A',
     "book Cat A key 'Kotak' = the master's Zurich Kotak (the renamed "
     "Kotak Mahindra General - both old spellings are its aliases)"),
    ('Royal Sundaram General Insurance Company Limited', 'CAT_A',
     "book Cat A key 'Royal' = the master's sole Royal Sundaram entity"),
    ('IFFCO Tokio General Insurance Company Limited', 'CAT_B',
     "book Cat B key 'Iffco Tokio' = the master's sole IFFCO Tokio "
     "entity"),
    ('Future Generali India Insurance Company Limited', 'CAT_B',
     "book Cat B key 'Future Genarali' (the book's own typo) = the "
     "master's sole Future Generali entity"),
    ('The New India Assurance Company Limited', 'CAT_B',
     "book Cat B key 'New India' = the master's sole New India entity"),
    ('Magma HDI General Insurance Company Limited', 'CAT_B',
     "book Cat B key 'Magma' = the master's sole Magma entity"),
    ('National Insurance Company Limited', 'CAT_B',
     "book Cat B key 'National' = the master's sole National entity"),
)

# The hosted-canonical twin (the _HEALTH_S81_HOSTED precedent, hit AGAIN
# and MEASURED on the first live motor re-calc, 2026-09-01: hosted priced
# 77 where local priced 82, and the five divergent records were exactly
# hosted's five Royal Sundaram motor policies holding on category -
# AUD-F1-004: hosted's master canonical is the SHORT spelling, local's
# the LONG, and policies resolve to their OWN master's spelling, so each
# side needs the pair keyed to ITS canonical; the other side's sits
# inert).
_MOTOR_S107_HOSTED = (
    ('Royal Sundaram', 'CAT_A',
     "book Cat A key 'Royal'; 'Royal Sundaram' is the HOSTED master's "
     "canonical spelling (pooja.shedge's audited 2026-08-07 create) - "
     "measured 2026-09-01: without this pair hosted's 5 Royal motor "
     "policies held on category while local's priced (77 vs 82); inert "
     "locally where the canonical is the s78 long spelling"),
)

# MOTORCAT-1 (D-56, 2026-09-03): the four insurers that were on NEITHER of
# the book's row-4 lists. Pooja answered the standing motor-category ask -
# `correspondence/2026-09-03-pooja-answers-RAW.md` line 47, verbatim "We
# take them in Cat A." - and that is the LAST client-blocked item on motor.
#
# THESE PAIRS ARE A DIFFERENT KIND FROM EVERY MOTOR PAIR ABOVE, and the
# difference is the point. The others map a master canonical name onto a
# key the BOOK already grants ('Go Digit' -> Go Digit General Insurance
# Limited): the book decides, the pair only spells. These four appear in
# NEITHER row-4 string - read in full, twice (2026-08-28 and again
# 2026-09-03 against the md5-pinned July and May-June books) - so the
# CATEGORY itself comes from her mail, not from the sheet. Both SIDES are
# still tracked, which is what this module requires: the canonical names
# are the same audited master rows the health and SME pairs above already
# use, CAT_A is a token the loaded book grants, and the assignment is a
# tracked correspondence file quoted verbatim. Nothing here is inferred
# from an insurer's category on another grid - the s105 correction
# measured that an SME category does NOT transfer to motor (Magma, IFFCO
# Tokio and Chola are each motor CAT_B and SME CAT_A).
#
# THE HOSTED-CANONICAL TWIN is NOT guessed here (the AUD-F1-004 scar:
# hosted's Royal Sundaram canonical is the short spelling, local's the
# long, and a guessed twin is a made-up master row). scripts/motorcat1.py
# MEASURES it instead: it reads the DISTINCT insurer spellings the target
# database's own July motor policies carry and REFUSES to apply while any
# of them has no entry, naming the exact string to declare. A missing twin
# therefore surfaces as a loud refusal on the hosted run, never as five
# quietly unpriced policies.
_MOTOR_S107_CATEGORY_ANSWER = (
    ('Bajaj Allianz General Insurance Company Limited', 'CAT_A',
     "D-56, Pooja 2026-09-03 answer 4, verbatim 'We take them in Cat A.' - "
     "on NEITHER book row-4 list; the master's sole Bajaj Allianz entity "
     "(the same canonical row as the health pair)"),
    ('Zuno General Insurance Ltd', 'CAT_A',
     "D-56, Pooja 2026-09-03 answer 4, verbatim 'We take them in Cat A.' - "
     "on NEITHER book row-4 list, and on no SME grid either; the master's "
     "sole Zuno entity (the same canonical row as the health pair)"),
    ('IndusInd General Insurance', 'CAT_A',
     "D-56, Pooja 2026-09-03 answer 4, verbatim 'We take them in Cat A.' - "
     "on NEITHER book row-4 list; the master's sole IndusInd entity (the "
     "same canonical row as the SME pairs). This answers IndusInd's motor "
     "category DIRECTLY, so the book's 'Reliance' key is never stretched "
     "to cover it"),
    ('Universal Sompo General Insurance Company Limited', 'CAT_A',
     "D-56, Pooja 2026-09-03 answer 4, verbatim 'We take them in Cat A.' - "
     "on NEITHER book row-4 list; the master's sole Universal Sompo entity "
     "(the same canonical row as the health pair, where the book spells it "
     "'Universal Sampo')"),
)

# ---------------------------------------------------------------------------
# D-86 (2026-10-08) - Pooja's answers to the 15-point August message
# (correspondence/2026-10-08-pooja-whatsapp-august-answers-RAW.md). Each
# pair below is one of her lines; the rate it lands on was read off the
# loaded grid and set beside her own August sheet before it was declared.
# ---------------------------------------------------------------------------
_D86 = 'D-86 - Pooja 2026-10-08 (WhatsApp), '

# Point 8: "Bajaj Allianz travel (10% in your sheet). Not in the travel grid
# list. Add it? -- correct". The list is the book's C6 cell; she adds this
# insurer to it in words. Regular grid 10%, her sheet 10%.
_TRAVEL_D86 = (
    ('Bajaj Allianz General Insurance Company Limited', 'ALLOWED',
     _D86 + "point 8, verbatim 'correct' to 'Bajaj Allianz travel ... Not in "
     "the travel grid list. Add it?' - the master's sole Bajaj Allianz "
     "entity; policy 12-9910-0010540602-00 pays 10% on the 70% book, as her "
     "August sheet"),
)

# National Insurance on health is on the PSU row. Answered twice in August
# and never applied, because the row is priced by AGE and no file carried
# one; the August file is the first that does (core.health_age_band).
_HEALTH_D86 = (
    ('National Insurance Company Limited', 'ROW_SBI_NI_UNITED',
     "D-86 - Pooja 2026-08-11, verbatim 'added in PSU companies in both "
     "partner grids.', and 2026-08-12, 'New grid I have shared with you, "
     "have this insurance company in the same slab.' - National is on the "
     "book's B29 PSU row with SBI, New India and United; applied now that "
     "the AGE column arrives (her point 13 of 2026-10-08)"),
)

# Point 9: "it will go under other than OS(Optima Secure) for every case.
# for this particular case it was 17.5. for future usage you will give it as
# per the grid." - the plan named My-Health Medisure takes the book's
# 'Other than OS' row (B17). 14% on the 70% book at 10 lakh and above; her
# August sheet paid these three 17.5% and says so - Concord goes by the grid
# (D-44) and the difference is hers to see at review.
_HEALTH_D86_PLAN = (
    ('HDFC ERGO General Insurance Company Limited', 'ROW_HDFC_OTHER_THAN_OS',
     (),
     _D86 + "point 9, verbatim 'it will go under other than OS(Optima "
     "Secure) for every case. ... for future usage you will give it as per "
     "the grid.' - HDFC My-Health Medisure, named in the Plan Name column",
     {'plan_name': 'My-Health Medisure'}),
)

# Point 10: "it will fall in 5 ppt column. its actually 1-5 column." The
# PPT side was already binned that way (LIFE-PPT-1); what held the policy
# was the plan name, which no row label carries. It is a term plan (Type of
# policy 'Term Life Insurance') of HDFC Life, and the book's 'HDFC Life Term
# Plan' row at PPT 5 pays 28% - the figure on her own sheet for this policy.
_LIFE_D86 = (
    ('HDFC Life Click 2 Protect Supreme', 'HDFC_LIFE_TERM',
     _D86 + "point 10, verbatim 'it will fall in 5 ppt column. its actually "
     "1-5 column.' - policy 31225495 (Term Life Insurance, HDFC Life); the "
     "book's 'HDFC Life Term Plan' row at PPT 5 is 28%, her sheet's own "
     "figure"),
)

# Point 12: 'SME "Fire and burglary Insurance" (12% in your sheet). Fire
# row? yes'. The Fire row every other 'Fire Insurance' pair takes (Preferred
# unless a Remark says otherwise - D-22, remark_guard). 12% on the 70% book.
_SME_D86_SUB_LINE = (
    ('Shriram General Insurance Company Limited', 'FIRE_PREFERRED_REFERRED',
     {'type_of_policy': 'Fire and burglary Insurance'},
     _D86 + "point 12, verbatim 'yes' to 'SME \"Fire and burglary "
     "Insurance\" (12% in your sheet). Fire row?' - policy "
     "334026/48/27/000011 pays 12% on the 70% book, as her August sheet"),
)

# Point 11: "Shriram motor, Regular partner (12% in your sheet). Not in the
# Regular grid list. Cat A? - Cat A (added in new grids)". This is the
# answer the s107 exclusion below was waiting for: the 85% book's list
# carries 'Sriram', the 70% book's did not, and one table serves both - she
# now says Cat A for the Regular book too, so one pair is right for both.
_MOTOR_D86_CATEGORY = (
    ('Shriram General Insurance Company Limited', 'CAT_A',
     _D86 + "point 11, verbatim 'Cat A (added in new grids)' to 'Shriram "
     "motor, Regular partner ... Not in the Regular grid list. Cat A?' - "
     "the 85% book's own list already reads 'Sriram' as Cat A"),
)

PAIRS = (
    [NamePair(H, 'health_rate_row', source, token, why)
     for source, token, why in (_HEALTH + _HEALTH_S78 + _HEALTH_S81_HOSTED
                                + _HEALTH_S90 + _HEALTH_D86)]
    + [NamePair(H, 'health_rate_row', source, token, why,
                match_attrs=dict(attrs), alternatives=tuple(alts))
       for source, token, alts, why, attrs in (_HEALTH_S101 + _HEALTH_D82
                                               + _HEALTH_D86_PLAN)]
    + [NamePair(T, 'travel_insurer_allowlist', source, token, why)
       for source, token, why in _TRAVEL_S90 + _TRAVEL_S109 + _TRAVEL_D86]
    + [NamePair(L, 'life_plan_alias', source, token, why)
       for source, token, why in _LIFE_D86]
    + [NamePair(S, 'sme_insurer_category', source, token, why)
       for source, token, why in (_SME_S97 + _SME_S106_CATEGORY
                                  + _SME_D84_CATEGORY)]
    + [NamePair(S, 'sme_sub_line_map', source, token, why,
                match_attrs=dict(attrs))
       for source, token, attrs, why in (_SME_S106_SUB_LINE
                                          + _SME_S112_SUB_LINE
                                          + _SME_D84_SUB_LINE
                                          + _SME_D86_SUB_LINE)]
    + [NamePair(M, 'motor_insurer_category', source, token, why)
       for source, token, why in (_MOTOR_S107 + _MOTOR_S107_HOSTED
                                  + _MOTOR_S107_CATEGORY_ANSWER
                                  + _MOTOR_D86_CATEGORY)]
)

# ---------------------------------------------------------------------------
# HEALTH - the PERSONAL ACCIDENT row, for EVERY declared health insurer
# (PA-1 / D-60, 2026-09-06).
# ---------------------------------------------------------------------------
# Pooja, 2026-09-03 answer 5.2, verbatim: "PA policy in health will always
# come as health -PA as a segment". And 2026-08-19: "PA policy will take
# health Grid PA section in the end of the Grid" (D-23), with the block
# circled by hand: `Personal Accident | PA | Fresh | Renewal`, ROW_PA - a
# STANDALONE block with NO insurer column. Her sentence is about PA
# policies, not about any one insurer.
#
# WHY ONE PAIR PER DECLARED INSURER, GENERATED. The health_rate_row table is
# keyed on the insurer, so "any insurer's PA policy -> ROW_PA" can only be
# said as one conditioned entry per insurer - the s99 shape, re-keyed. The
# set is GENERATED from the health pairs declared above rather than typed:
# an insurer declared later gets its PA pair the moment its ordinary pair is
# declared, and one that is not declared at all HOLDs on 'no membership
# entry', which is the correct fail-safe (the guard below it holds the rest).
#
# THE KEY IS A TOTAL BOOLEAN, NOT A SPELLING. `health_pa_segment` is derived
# by the resolver from normalize.is_health_pa_segment - one home for both
# spellings of the segment, shared with the front door. It is True/False for
# EVERY policy, never absent, so this entry is never 'undecidable': for the
# 55 health policies loaded before segments were captured it is decidably
# False and the ordinary row wins exactly as before.
#
# KNOWN TIE, DELIBERATE: HDFC ERGO also carries the s101 plan_name-conditioned
# refinements. An HDFC PA policy that ALSO carries one of those plan names
# matches two entries neither of which refines the other - rivals - and
# HOLDs naming both. Fail-safe, and no such policy exists.
_HEALTH_PA_SOURCES = tuple(sorted(
    {p.source_key for p in PAIRS if p.table == 'health_rate_row'}))

_HEALTH_PA_WHY = (
    "D-60 / D-23: the health grid's own Personal Accident block (B35-B36, "
    "'Personal Accident | PA | Fresh | Renewal', ROW_PA) carries no insurer "
    "column; Pooja 2026-09-03 answer 5.2 verbatim 'PA policy in health will "
    "always come as health -PA as a segment'. One pair per declared health "
    "insurer, keyed on the TOTAL derived boolean health_pa_segment")

PAIRS = PAIRS + [
    NamePair(H, 'health_rate_row', source, 'ROW_PA', _HEALTH_PA_WHY,
             match_attrs={'health_pa_segment': True})
    for source in _HEALTH_PA_SOURCES
]


# ---------------------------------------------------------------------------
# HEALTH - health_volume_row, the VOLUME grid's own rows (VOLUME-GRIDS-1,
# 2026-12-15). The volume books regroup the insurers (grid_slab_specs:
# Raheja sits with Manipal Cigna, Niva Bupa in the cluster), so the volume
# grid has its own table and its own tokens (VROW_*); nothing here touches
# health_rate_row.
#
# EACH PLAIN PAIR is (canonical name, the volume books' own spelling, the
# row that spelling sits in). The canonical names are the ones the standard
# pairs above already carry, plus IndusInd, which the volume cluster row
# names and no standard health row does. tests_grid_volume_names proves
# every spelling against the row labels in grid_slab_specs and, where the
# client's books are on disk, against the parsed books.
#
# HDFC ERGO: the volume books carry the SAME five HDFC rows, label for
# label, so its candidate set and every plan-name refinement above is
# re-pointed token for token (ROW_HDFC_x -> VROW_HDFC_x), never retyped.
# PERSONAL ACCIDENT: one conditioned pair per insurer, as above (D-60).
#
# SBI / New India / United: one row read by age and sum insured, as on
# the standard grid. Only National has a declared name there (D-86), so
# only National has one here (_VOLUME_PSU); the other three still hold on
# 'no membership entry', as they do on the standard grid.
#
# THE TABLE IS OPTIONAL. It exists only in a month that has a volume grid
# loaded. OPTIONAL_TABLES says so, and map_grid_names skips these pairs,
# out loud, where the table is not in force - it never refuses the whole
# health set over a grid type the database does not have.
# ---------------------------------------------------------------------------
VOLUME_ROW_TABLE = 'health_volume_row'
VOLUME_MOTOR_TABLE = 'motor_volume_category'
OPTIONAL_TABLES = frozenset({(H, VOLUME_ROW_TABLE),
                             (M, VOLUME_MOTOR_TABLE)})

_HDFC = 'HDFC ERGO General Insurance Company Limited'

VOLUME_HEALTH_LABELS = (
    ('Manipal Cigna Health Insurance Company Limited', 'Manipal Cigna',
     'VROW_PREFERRED'),
    ('IFFCO Tokio General Insurance Company Limited', 'Iffco Tokio',
     'VROW_PREFERRED'),
    ('Tata AIG General Insurance Company Limited', 'Tata AIG',
     'VROW_PREFERRED'),
    ('Raheja QBE General Insurance Co Ltd', 'Raheja', 'VROW_PREFERRED'),
    ('ICICI Lombard General Insurance Company Limited', 'ICICI',
     'VROW_ICICI'),
    ('Bajaj Allianz General Insurance Company Limited', 'Bajaj Allianz',
     'VROW_BAJAJ_ALLIANZ'),
    ('Star Health and Allied Insurance Co Ltd', 'Star Health',
     'VROW_CLUSTER'),
    ('Zurich Kotak', 'Kotak', 'VROW_CLUSTER'),
    ('Niva Bupa Health Insurance Company Limited', 'Niva Bupa',
     'VROW_CLUSTER'),
    ('Universal Sompo General Insurance Company Limited', 'Universal Sampo',
     'VROW_CLUSTER'),
    ('Go Digit General Insurance Limited', 'Go Digit', 'VROW_CLUSTER'),
    ('Magma HDI General Insurance Company Limited', 'Magma', 'VROW_CLUSTER'),
    ('Zuno General Insurance Ltd', 'Zuno', 'VROW_CLUSTER'),
    ('Future Generali India Insurance Company Limited', 'Future Generali',
     'VROW_CLUSTER'),
    ('Royal Sundaram General Insurance Company Limited', 'Royal',
     'VROW_CLUSTER'),
    # The production master's own short spelling (see _HEALTH_S81_HOSTED).
    ('Royal Sundaram', 'Royal', 'VROW_CLUSTER'),
    ('IndusInd General Insurance', 'IndusInd', 'VROW_CLUSTER'),
    ('Aditya Birla Health Insurance Company Limited', 'Aditya Birla',
     'VROW_ADITYA_BIRLA_LIBERTY'),
    ('Liberty General Insurance Limited', 'Liberty',
     'VROW_ADITYA_BIRLA_LIBERTY'),
    ('Care Health Insurance Ltd', 'Care', 'VROW_CARE'),
)


def _volume_token(token):
    """ROW_HDFC_x -> VROW_HDFC_x: the same row, in the volume table."""
    return 'V' + token


_VOLUME_PLAIN = [
    NamePair(H, VOLUME_ROW_TABLE, source, token,
             "VOLUME-GRIDS-1: the volume health books list %r in the row "
             "%s (grid_slab_specs row labels, anchor-checked at load); %r "
             "is the master's canonical name for it, as on the standard "
             "grid" % (label, token, source))
    for source, label, token in VOLUME_HEALTH_LABELS]

_VOLUME_HDFC = [
    NamePair(H, VOLUME_ROW_TABLE, source, _volume_token(token),
             'VOLUME-GRIDS-1: the same five HDFC rows as the standard '
             'grid, re-pointed token for token. ' + why,
             match_attrs=dict(attrs),
             alternatives=tuple(_volume_token(a) for a in alts))
    for source, token, alts, why, attrs in (_HEALTH_S101 + _HEALTH_D82
                                            + _HEALTH_D86_PLAN)
    if source == _HDFC]

_VOLUME_PA = [
    NamePair(H, VOLUME_ROW_TABLE, source, 'VROW_PA',
             'VOLUME-GRIDS-1: ' + _HEALTH_PA_WHY,
             match_attrs={'health_pa_segment': True})
    for source in sorted({p.source_key
                          for p in _VOLUME_PLAIN + _VOLUME_HDFC})]

# MOTOR - motor_volume_category. The volume motor sheet carries its OWN
# two category lists (cells C4 and H4), and it names insurers the standard
# book's lists leave out (Shriram, Bajaj, IndusInd, Zuno, Universal Sompo -
# all Cat A, as finance had answered for the standard grid). Each pair is
# (canonical name, the sheet's spelling, the list that spelling is in);
# the test proves every one against grid_slab_specs.MOTOR_CAT_LISTS.
# NOT HERE: 'Reliance', 'United' and 'Chola' - no motor canonical name in
# the master (the same three the standard motor pairs leave out).
VOLUME_MOTOR_LABELS = (
    ('Go Digit General Insurance Limited', 'Go Digit', 'CAT_A'),
    ('Tata AIG General Insurance Company Limited', 'Tata', 'CAT_A'),
    ('Zurich Kotak', 'Kotak', 'CAT_A'),
    ('HDFC ERGO General Insurance Company Limited', 'HDFC', 'CAT_A'),
    ('ICICI Lombard General Insurance Company Limited', 'ICICI', 'CAT_A'),
    ('Royal Sundaram General Insurance Company Limited', 'Royal', 'CAT_A'),
    # The production master's own short spelling (_MOTOR_S107_HOSTED).
    ('Royal Sundaram', 'Royal', 'CAT_A'),
    ('Shriram General Insurance Company Limited', 'Shriram', 'CAT_A'),
    ('Bajaj Allianz General Insurance Company Limited', 'Bajaj', 'CAT_A'),
    ('IndusInd General Insurance', 'IndusInd', 'CAT_A'),
    ('Zuno General Insurance Ltd', 'Zuno', 'CAT_A'),
    ('Universal Sompo General Insurance Company Limited',
     'Universal Sompo', 'CAT_A'),
    ('IFFCO Tokio General Insurance Company Limited', 'Iffco Tokio',
     'CAT_B'),
    ('The New India Assurance Company Limited', 'New India', 'CAT_B'),
    ('Magma HDI General Insurance Company Limited', 'Magma', 'CAT_B'),
    ('Future Generali India Insurance Company Limited', 'Future Generali',
     'CAT_B'),
    ('National Insurance Company Limited', 'National', 'CAT_B'),
)

_VOLUME_MOTOR = [
    NamePair(M, VOLUME_MOTOR_TABLE, source, token,
             "VOLUME-GRIDS-1: the volume motor sheet lists %r under %s "
             "(grid_slab_specs.MOTOR_CAT_LISTS, anchor-checked at load); "
             "%r is the master's canonical name for it, as on the "
             "standard motor grid" % (label, token, source))
    for source, label, token in VOLUME_MOTOR_LABELS]

# National on the SBI / New India / United row: finance's own answer
# (_HEALTH_D86), re-pointed like the HDFC rows. The row is read by age
# (core.health_age_band), on the volume grid as on the standard one.
_VOLUME_PSU = [
    NamePair(H, VOLUME_ROW_TABLE, source, 'V' + token,
             'VOLUME-GRIDS-1: the same row as the standard grid, re-pointed. '
             + why)
    for source, token, why in _HEALTH_D86]

_VOLUME_PSU_PA = [
    NamePair(H, VOLUME_ROW_TABLE, pair.source_key, 'VROW_PA',
             'VOLUME-GRIDS-1: ' + _HEALTH_PA_WHY,
             match_attrs={'health_pa_segment': True})
    for pair in _VOLUME_PSU]

VOLUME_PAIRS = (_VOLUME_PLAIN + _VOLUME_HDFC + _VOLUME_PA + _VOLUME_PSU
                + _VOLUME_PSU_PA + _VOLUME_MOTOR)
PAIRS = PAIRS + VOLUME_PAIRS


# ---------------------------------------------------------------------------
# TODO blocks - NOT authorable from tracked sources. Each names its owner.
# ---------------------------------------------------------------------------
#
# TRAVEL / travel_insurer_allowlist  (source_field 'insurer')
#   PARTIALLY DONE at s90 - 'Care Health Insurance Ltd' is now a declared
#   pair above (the only travel insurer the July book actually carries).
#   The allowlist's members are the C6 list cell inside the protected rate
#   book; the tracked spec does not carry the spellings. Author the REST the
#   same way: a `map_grid_names --list --product TRAVEL` read of the loaded
#   table, pairing each listed spelling with the master's canonical name.
#   Still unpaired on the loaded list: HDFC, National, New India, Reliance,
#   Royal Sundaram, Tata AIG, United India - each waits for a real travel
#   row to carry it (and HDFC/New India carry their own open questions
#   above). NEVER add an insurer the C6 list omits - the allowlist exists
#   precisely to HOLD unlisted travel insurers.
#
# LIFE / life_plan_alias  (source_field product_attributes['plan_name'])
#   Needs the real plan spellings ops uses on Life closure rows - they
#   arrive with the first real Life book. One pair per spelling; the 24
#   book tokens are in grid_parse_specs._LIFE_PLAN_ROWS. CONFIRMED
#   2026-08-07 (answers item 6): the closure sheet DOES carry the plan
#   name and the spellings will NOT exactly match the grid - this
#   mechanism is the intended bridge; author pairs off the real file.
#
# SME / sme_insurer_category  (SCOPE, source_field 'insurer')
#   DONE for every SME insurer the book carries. s97 declared Tata AIG and
#   ICICI Lombard; s106 declared IndusInd and Care Health; D-84 declared
#   Shriram (the other half of her 2026-08-11 answer).
#   THIS BLOCK USED TO SAY IndusInd and Care Health were "STILL OPEN, and
#   NOT ours to guess ... asked of Pooja in the 2026-08-12 SME/HDFC
#   re-ask". THAT IS ANSWERED - Pooja replied 2026-08-14 (D-18: both are
#   Cat A) and the answer was applied to the live table the same day. The
#   sentence survived here for two weeks after the fact, which is exactly
#   how a settled question gets re-asked; `scripts/ask_check.py` scores an
#   outbound draft against her recorded words, but nothing was scoring this
#   file. The remaining loaded
#   spellings (Bajaj Allianz General, Chola, Go Digit, Hdfc, Iffco Tokio,
#   Kotak, Liberty, Magma, New India, Reliance, Royal Sundaram, Sbi General,
#   United India, Universal Sompo) carry no SME business this cycle; pair
#   them the same way when they do.
#
# SME / sme_sub_line_map  (source_field 'insurer', discriminated by the
#   typed `type_of_policy` - the platform-authored table
#   create_mapping_table makes)
#   PARTIALLY DONE at s106 - the seven pairs the July acts applied are now
#   declared above, covering Fire (D-15), Tata AIG GMC (D-16), group PA
#   (D-37), Professional Indemnity and Burglary. NOTE the header of this
#   block used to say source_field 'segment'; the table that actually
#   exists keys on 'insurer' and every entry carries a `type_of_policy`
#   match_attr. Corrected s106 by reading the live table, after a probe
#   that trusted the prose created a next-month table on the wrong field.
#   STILL OWED BY FINANCE: which raw policy SEGMENT maps to which sub-line token
#   (grid_parse_specs._SME_ROWS). Segment alone cannot decide every row -
#   Fire preferred-vs-decline and the CAR/CPM size splits need either a
#   match_attrs discriminator or finance's explicit word that a segment
#   value maps 1:1. PARTIAL ANSWERS 2026-08-07 (items 3/4/7): Fire
#   (Decline) appears VERBATIM in the Plan Type column, all other Fire =
#   "Fire Insurance" -> Preferred/Referred (encoding choice open - the
#   discriminator lives in the typed plan_type field, which match_attrs
#   cannot read); the CAR/EAR 500Cr + CPM 10Cr splits ride the captured
#   sum_insured (NO consuming mechanism yet - a spec BAND dim + re-load,
#   boundary values to pin); Jewellers Block is named verbatim in the
#   Type of Policy column (product_attributes['type_of_policy'] - a
#   match_attrs entry, though the row's EXACT insurer dim still holds
#   payment). Per-segment word for the remaining rows + the GMC triple
#   still owed - it rides the real held-cases list after the file lands.


def declared_products():
    """Products that actually have declared pairs (so the command can loop
    without inventing empty work)."""
    return {p.product for p in PAIRS}


def pairs_for(product):
    return [p for p in PAIRS if p.product == product]
