"""BeyondSure's OWN business entities, as TRACKED DATA (W-3, s71).

WHY THIS MODULE EXISTS
----------------------
Some of the rows in the client's closure book are not a partner's business at
all - they are BeyondSure's own direct business, booked in the closure data
and DELIBERATELY EXCLUDED from the commission payout. Those rows have no
partner in the master, so they HOLD, and the Business Closure screen tells the
operator that a name is blocking her file. The obvious, well-meant fix -
"create the missing partner" - is the WRONG one: creating it attaches a slab
and MINTS REFERRAL PAYOUTS ON THE CLIENT'S OWN BUSINESS.

Until 2026-08-09 that rule was guarded by nothing but a line in a sprint doc.
`partners.PARTNER_EDIT_ROLES` includes OPERATIONS, and the create-master modal
sits on the Closure screen - exactly where an Operations user lands at the
moment the screen is telling her names are blocking her file. This module is
the machine-enforced version of the rule.

PROVENANCE, first-hand
----------------------
Pooja (client, Operations) in writing on 2026-08-08, 5:00 pm, answering the
partner-gap question directly:

    "Tirupati is our in-house business so any business done under us
     directly. Comes under the tirupati"

EXTENDED 2026-08-12 (s90 ACT 1 of the July prep sprint) by her 2026-08-11
21:29 mail, archived verbatim at correspondence/11jul2026_mail.md:

    item 14, on BeyondSure Private Limited (SIBL):  "no payout. its under
        Tiupati."   [her spelling]
    item 15, on Tirupati and the Biki Banerjee employee business:  "correct"

The July book's own hidden Sheet1 corroborates in DATA rather than prose:
its raw -> clean partner map sends 'BeyondSure Private Limited (SIBL)',
'RAGHAV SIBL', 'RAGHAV SIBL(TIRUPATI)', 'POSP SURESH KR PODDAR' and 'AMAN'
all to 'Tirupati'.

VERIFIED AGAINST HER OWN FIGURES rather than taken on the wording: the June
Master Payout V2 sheet contains ZERO rows under Tirupati - no referral rate,
no net payable - while the closure/testing file for the same month carries
them. The arithmetic corroborates: closure file 383 rows, payout sheet 242,
difference 141, of which Tirupati is 140. It is the single largest blocked
name in the July book too (102 rows).

COUNT CORRECTED s107 follow-on 48 (AUD-G1-008 / AUD-G1-017). This block
said 123. That is the count of rows whose first-reported HOLD REASON names
Tirupati; the count by COLUMN - partner_raw = 'Tirupati' - is 140 rows /
Rs 44,83,827.75, and both figures come off the SAME database (batch 6):
AUD-G1-004 showed 140 - 123 = 17 rows / Rs 12,28,942.70 reconciling inside
it. Counting by first-reported reason when you mean by column is FM-16, and
here it understated the in-house share by those 17 rows. Read the reason
string as ONE of possibly several reasons, never as the population.

WHAT THE RIGHT ANSWER IS, AND WHY IT IS NOT HERE
------------------------------------------------
The correct end state is RECOGNISED-AND-EXCLUDED - a non-payable marker, or
an ingestion-level exclusion, so those rows report as in-house rather than as
an unresolved name. Which of those it should be is a finance decision that
has not been made, and NO SILENT WRONG PAYOUT says the safe interim state is
the one we already have: the rows HOLD, loudly, and nothing pays. This module
only makes sure nobody accidentally converts that safe hold into a payout.

MATCHING - TWO TIERS
--------------------
Everything keys on `normalize.normalize_name` - the SAME key
`resolve_partner` matches on, so case, padding and whitespace variants are
covered by construction.

TIER 1, `IN_HOUSE_ENTITIES` - matches an exact normalised name OR any name
whose FIRST TOKEN equals a declared entry's first token ("Tirupati
Enterprises", "TIRUPATI INSURANCE").

Rule 2 is deliberately broad. A new spelling of the client's OWN book is far
likelier than an unrelated partner that happens to share a distinctive head
token, and the cost of the two mistakes is not symmetric: a wrong refusal
costs a conversation, a wrong creation pays real money on business that earns
none. When a genuinely different partner IS refused, the fix is to amend this
tracked list under review - which is exactly the right amount of friction.

BECAUSE OF THE HEAD-TOKEN RULE, ONLY DISTINCTIVE ENTITY NAMES BELONG IN TIER
1. A generic head token would refuse half the partner master.

TIER 2, `IN_HOUSE_EXACT_SPELLINGS` - exact normalised name ONLY, no head
token. It exists because s90 found a name that is genuinely in-house and
whose head token is genuinely NOT distinctive, and there was previously
nowhere to put it:

    'BeyondSure Private Limited'  (item 14 - in-house, no payout)
    head token 'beyondsure', which ALSO matches master partner id=60
    'Beyondsure - An initiative by RI Zones 4, 5, 6 and 7' (code ROTARY) -
    a REAL, DIFFERENT, payable partner. Verified 2026-08-12 by running the
    head token over all 80 master partner names.

Putting it in tier 1 would have refused a legitimate partner's future
aliases and commit-blocked it on every vendor sync. Tier 2 is the honest
trade: narrower cover, no false refusal. If more SIBL spellings turn up,
they get added here as literals - NOT by widening the token.

WHAT THIS MODULE CANNOT DO, STATED SO NOBODY ASSUMES OTHERWISE
--------------------------------------------------------------
It guards WRITES ONLY - create_partner, add_alias, vendor-sync commit. It
does not retire a partner that already exists. Master partner id=9
'BeyondSure Private Limited' (code SIBL) is in the master TODAY as an
ordinary payable partner with 18 consolidated June policies and 0 commission
records, and adding it here does NOT change that: a June calc run would
still compute referral commission on the client's own book. Retiring it
needs a non-payable marker checked at ingestion (a migration) or a
destructive delete of real source data - a finance decision, deliberately
not taken here. See docs/SPRINT_JULY_PREP_PLAN.md ACT 5.

This module imports only core.normalize (a pure module with no Django
imports) so the normalisation key can never drift from the resolver's. It
touches no model, computes no money (seam (a) untouched), and everything it
does NARROWS what can be written - which is why it needs no new sign-off.
"""
from core import normalize

# TIER 1 - exact match OR head-token match. Add only with written client
# confirmation and record it above. DISTINCTIVE head tokens only: check the
# token against the live partner master before adding (s90 did).
#   'Tirupati'       - Pooja 2026-08-08 (the original W-3 entry).
#   'SIBL'           - mail item 14. Head token 'sibl' verified 2026-08-12 to
#                      match no master partner name (it is partner id=9's
#                      partner_CODE, which this module never reads).
#   'Biki Banerjee'  - mail item 15, the employee business. Head token 'biki'
#                      verified to match no master partner name. The July book
#                      does NOT fold it into Tirupati (unlike the SIBL
#                      spellings), so it needs its own entry.
IN_HOUSE_ENTITIES = (
    'Tirupati',
    'SIBL',
    'Biki Banerjee',
)

# TIER 2 - EXACT normalised spelling only, never a head token. Entries whose
# head token would refuse a real partner (see the module docstring).
#
# EXTENDED 2026-08-15 (s98). The docstring has named the July book's hidden
# Sheet1 map since s90 - five raw spellings, all sent to 'Tirupati' - but only
# ONE of them was ever declared here. Executed `is_in_house` against all five:
# 'BeyondSure Private Limited (SIBL)' returns True; 'RAGHAV SIBL',
# 'RAGHAV SIBL(TIRUPATI)', 'POSP SURESH KR PODDAR' and 'AMAN' all return
# **False**, because tier 1 matches on the HEAD token and none of them begins
# with a declared one. The module documented the client's own map and then
# guarded a fifth of it.
#
# They go in TIER 2, not tier 1, and that is forced by the module's own rule:
# 'raghav', 'posp' and 'aman' are exactly the kind of NON-distinctive head
# token the docstring forbids widening on - 'posp' is an IRDAI category (Point
# Of Sales Person) and 'aman' is a common given name, so either would refuse
# real partners wholesale on a future book.
#
# Verified before adding, the s90 way, on BOTH instances (hosted 72 partners,
# local 74): no exact partner NAME and no PartnerAlias normalised key equals
# any of the four, and none has any Policy attached. So this narrows future
# writes only - it retires nothing and moves no money today.
IN_HOUSE_EXACT_SPELLINGS = (
    'BeyondSure Private Limited',
    'BeyondSure Private Limited (SIBL)',
    'RAGHAV SIBL',
    'RAGHAV SIBL(TIRUPATI)',
    'POSP SURESH KR PODDAR',
    'AMAN',
)

_KEYS = frozenset(normalize.normalize_name(n) for n in IN_HOUSE_ENTITIES)
_HEAD_TOKENS = frozenset(k.split(' ')[0] for k in _KEYS if k)
_EXACT_KEYS = frozenset(normalize.normalize_name(n)
                        for n in IN_HOUSE_EXACT_SPELLINGS)

# Every declared spelling, tier 1 first - the order matched_entity reports in.
_ALL_DECLARED = IN_HOUSE_ENTITIES + IN_HOUSE_EXACT_SPELLINGS


def is_in_house(name):
    """True if `name` is (or looks like) one of BeyondSure's own entities."""
    key = normalize.normalize_name(name)
    if not key:
        return False
    if key in _KEYS or key in _EXACT_KEYS:
        return True
    return key.split(' ')[0] in _HEAD_TOKENS


def matched_entity(name):
    """WHICH declared entity `name` matched, for the refusal message - or
    None. An exact match (either tier) wins over a head-token one."""
    key = normalize.normalize_name(name)
    if not key:
        return None
    for declared in _ALL_DECLARED:
        if normalize.normalize_name(declared) == key:
            return declared
    head = key.split(' ')[0]
    for declared in IN_HOUSE_ENTITIES:
        if normalize.normalize_name(declared).split(' ')[0] == head:
            return declared
    return None


def refusal_reason(name, act='create'):
    """The LOUD refusal text. It says what the entity is, what would happen,
    and what to do instead - a refusal an operator cannot act on is just an
    obstacle."""
    declared = matched_entity(name) or name
    return (
        '%r is BeyondSure\'s own in-house business (%r), not a referral '
        'partner. Business written directly under BeyondSure is booked in '
        'the closure file but is NOT paid commission - the client confirmed '
        'this in writing on 2026-08-08, and their own payout sheet carries '
        'zero rows for it. To %s it here would attach a rate slab and pay '
        'referral commission on the client\'s own business. These rows are '
        'MEANT to hold: leave them held and raise the in-house exclusion '
        'with finance. If this is genuinely a different partner that only '
        'shares the name, say so - the in-house list is tracked data '
        '(core/inhouse_entities.py) and amending it is a reviewed change, '
        'not a form field.'
        % (name, declared, act))
