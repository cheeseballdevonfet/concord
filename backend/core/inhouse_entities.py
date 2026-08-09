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

VERIFIED AGAINST HER OWN FIGURES rather than taken on the wording: the June
Master Payout V2 sheet contains ZERO rows under Tirupati - no referral rate,
no net payable - while the closure/testing file for the same month carries
123. The arithmetic corroborates: closure file 383 rows, payout sheet 242,
difference 141, of which Tirupati is 123. It is the single largest blocked
name in the July book too (102 rows).

WHAT THE RIGHT ANSWER IS, AND WHY IT IS NOT HERE
------------------------------------------------
The correct end state is RECOGNISED-AND-EXCLUDED - a non-payable marker, or
an ingestion-level exclusion, so those rows report as in-house rather than as
an unresolved name. Which of those it should be is a finance decision that
has not been made, and NO SILENT WRONG PAYOUT says the safe interim state is
the one we already have: the rows HOLD, loudly, and nothing pays. This module
only makes sure nobody accidentally converts that safe hold into a payout.

MATCHING
--------
Two rules, both keyed on `normalize.normalize_name` - the SAME key
`resolve_partner` matches on, so case, padding and whitespace variants are
covered by construction:

  1. the normalised name equals a declared spelling; or
  2. its FIRST TOKEN equals a declared spelling's first token
     ("Tirupati Enterprises", "TIRUPATI INSURANCE").

Rule 2 is deliberately broad. A new spelling of the client's OWN book is far
likelier than an unrelated partner that happens to share a distinctive head
token, and the cost of the two mistakes is not symmetric: a wrong refusal
costs a conversation, a wrong creation pays real money on business that earns
none. When a genuinely different partner IS refused, the fix is to amend this
tracked list under review - which is exactly the right amount of friction.

BECAUSE OF RULE 2, ONLY DISTINCTIVE ENTITY NAMES BELONG HERE. A generic head
token would refuse half the partner master.

This module imports only core.normalize (a pure module with no Django
imports) so the normalisation key can never drift from the resolver's. It
touches no model, computes no money (seam (a) untouched), and everything it
does NARROWS what can be written - which is why it needs no new sign-off.
"""
from core import normalize

# The declared in-house spellings. Add only with written client confirmation
# and record it above; each entry's first token also blocks (rule 2).
IN_HOUSE_ENTITIES = (
    'Tirupati',
)

_KEYS = frozenset(normalize.normalize_name(n) for n in IN_HOUSE_ENTITIES)
_HEAD_TOKENS = frozenset(k.split(' ')[0] for k in _KEYS if k)


def is_in_house(name):
    """True if `name` is (or looks like) one of BeyondSure's own entities."""
    key = normalize.normalize_name(name)
    if not key:
        return False
    if key in _KEYS:
        return True
    return key.split(' ')[0] in _HEAD_TOKENS


def matched_entity(name):
    """WHICH declared entity `name` matched, for the refusal message - or
    None. An exact match wins over a head-token one."""
    key = normalize.normalize_name(name)
    if not key:
        return None
    for declared in IN_HOUSE_ENTITIES:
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
