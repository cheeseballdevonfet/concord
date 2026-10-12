"""Deterministic name / policy-number normalisation (Sprint 2, M1+M2).

Pure functions, ZERO Django imports, so both models.py and the ingestion /
grid services import them with no cycle. These handle only TRIVIAL noise
(case, surrounding + internal whitespace) - the SAFE, mechanical part of
normalisation. SEMANTIC variants ("MMPL - Naman Pansari" -> "MMPL",
"ICICI (Kolkata)" -> the Lombard master) are NOT guessed here: they are
mapped by explicit alias rows (InsurerAlias / PartnerAlias), so a wrong
merge is a data decision a human made, never a silent transform.

WHY conservative: aggressively stripping suffixes ("Ltd", "Company") or
punctuation risks merging two DISTINCT entities into one payout bucket -
exactly the NO SILENT WRONG PAYOUT failure. Unmatched names route to HELD
(surfaced), never to a guessed partner/insurer.
"""
import re

_WS = re.compile(r'\s+')

# Excel's TEXT-marker prefix. A leading apostrophe (rendered as a backtick by
# some exporters, and stored as one in the client's own closure book) forces a
# numeric-looking cell to be kept as text. It is a FORMATTING instruction to
# the spreadsheet, NOT part of the identifier: the client never sees it in
# their own sheet, and the insurer's MIS never carries it. Left in place it
# made 20 of 35 payable July records unreconcilable and printed on 81 of 129
# partner-MIS rows (AUD-P1-001 / AUD-P1-005, 2026-08-12).
# Backtick, straight apostrophe, and the two smart quotes Word/Excel
# substitutes - spelled with chr() so this authored file stays ASCII.
_TEXT_MARKERS = '`\'' + chr(0x2018) + chr(0x2019)


def strip_text_marker(value):
    """Drop leading Excel text-marker character(s) and surrounding whitespace,
    PRESERVING case and internal spacing - the identifier exactly as the
    client sees it in their own cell. This is the SINGLE SOURCE of the
    stripping rule: `normalize_policy_no` applies it before its own folding,
    and ingestion applies it to the value it STORES, so the stored number and
    the match key can never disagree about the tick.

    Only LEADING markers go. An apostrophe anywhere else is content and is
    kept. A cell of nothing but markers yields '' - which is a MISSING policy
    number, surfaced as an ERROR row, never a fabricated identifier."""
    if value is None:
        return ''
    return str(value).strip().lstrip(_TEXT_MARKERS).strip()


def normalize_name(value):
    """Casefold + collapse whitespace. The matching key for partner/insurer
    aliases: 'CENTRUM ' and 'Centrum' collapse to the same key; 'MMPL' and
    'MMPL - Naman Pansari' do NOT (that needs an explicit alias)."""
    if value is None:
        return ''
    return _WS.sub(' ', str(value).strip().lower())


def normalize_policy_no(value):
    """Strip the Excel text marker, then upper-case + collapse whitespace.
    Policy numbers are compared as identifiers: '620 6247263' and
    '620  6247263' collapse; case is folded to upper. Internal single spaces
    are PRESERVED (removing them could collide two genuinely different
    numbers). The leading-marker strip is deliberately here rather than only
    at ingestion, so a tick surviving on EITHER side of a match - our stored
    number or an insurer MIS cell - can still never break the join."""
    if value is None:
        return ''
    return _WS.sub(' ', strip_text_marker(value).upper())


def normalize_token(value):
    """Upper-case + collapse whitespace: the TRIVIAL-noise canonical form
    for grid-resolution tokens (S-1: Policy.vehicle_type from the Master
    Payout 'Vehicle Type' column). Content is NEVER rewritten ('Pvt Car'
    -> 'PVT CAR', not 'PVT_CAR' or a guessed class): the mapping from
    these tokens to grid vocabulary is versioned DATA, so an unrecognised
    token stays visibly itself and HOLDs downstream."""
    if value is None:
        return ''
    return _WS.sub(' ', str(value).strip().upper())


# ---------------------------------------------------------------------------
# Transaction type (S-4, GAP-S1h ingestion side)
# ---------------------------------------------------------------------------

# The canonical transaction-type vocabulary - SINGLE SOURCE (downstream
# grid vocabularies / the bless-sprint engine wiring import these, never
# redeclare). Members pinned in writing: the grids' Fresh / Portability
# ('Port') / Renewal columns, plus finance 2.9 (2026-07-11, approved
# 2026-07-13): 'code change' is ITS OWN value - it appears only in the
# first (NIL) year and the Lead Sheet marks later years plain 'renewal'.
TRANSACTION_FRESH = 'FRESH'
TRANSACTION_PORTABILITY = 'PORTABILITY'
TRANSACTION_RENEWAL = 'RENEWAL'
TRANSACTION_CODE_CHANGE = 'CODE_CHANGE'
TRANSACTION_TYPES = (
    TRANSACTION_FRESH,
    TRANSACTION_PORTABILITY,
    TRANSACTION_RENEWAL,
    TRANSACTION_CODE_CHANGE,
)

# Trivial-noise variants ONLY (case / whitespace / the grids' own 'Port'
# abbreviation / the code-change hyphen spelling). NOTHING semantic is
# guessed: a plan type finance has not pinned in writing stays
# unrecognised (-> HOLD downstream) - never folded into FRESH/RENEWAL.
# TOPUP-APPLY-1 (s112, D-78): 'Top Up' IS now pinned. Pooja 2026-08-07:
# "The 'Plan Type' column will contain the details for all types of Top-up
# policies. If the cell contains the word 'Top-up', the payout should be
# considered under the Fresh category." Her July sheet pays the one such
# policy (26-26-0002561-00) at the Fresh rate, to the paisa. EXACT
# spellings of the bare token only: her next answer says a SUPER top-up
# arrives as a Renewal and takes Renewal rates, so a cell that says more
# than 'Top Up' ('Super Top Up', 'Top Up Renewal') is NOT decided here and
# still HOLDs.
# s101 (D-25, Pooja 2026-08-11 item 21 verbatim "will come under Fresh";
# re-affirmed 2026-08-25 "as per the fresh grid rate"): a multi-year policy
# in its first year is FRESH business. The client's own token is
# 'Fresh Multi-Year'; the hyphen/space forms are the same trivial-noise
# class as 'code-change' above. WHAT THIS DOES NOT DECIDE: the premium BASE
# (full premium vs divided by tenure) is CONTESTED (DECISIONS C-04) - that
# question rides is_multi_year() below into a run-site HOLD, never into a
# guessed base here.
# 2026-10-12 (D-87; Pooja on `3005/404471821/01/000`, plan type 'MultiYear':
# 2026-10-08 "new policy", 2026-10-12 "Policy Motor - Tenure 3 year"): the
# August book writes the type as the bare word. Same rule (D-25: a
# multi-year policy "will come under Fresh"), same trivial-noise forms. It
# still HOLDs - is_multi_year() flags it and the run site holds it until
# finance confirms the base on the screen (core.hold_confirm). C-04 is
# settled since (D-40: divide by the term, hold, release after review);
# the division is not built, the hold is.
MULTI_YEAR_FRESH_SPELLINGS = ('fresh multi-year', 'fresh multi year',
                              'fresh multiyear',
                              'multiyear', 'multi-year', 'multi year')

_TRANSACTION_MAP = {
    'fresh': TRANSACTION_FRESH,
    'portability': TRANSACTION_PORTABILITY,
    'port': TRANSACTION_PORTABILITY,
    'renewal': TRANSACTION_RENEWAL,
    'code change': TRANSACTION_CODE_CHANGE,
    'code-change': TRANSACTION_CODE_CHANGE,
}
_TRANSACTION_MAP.update(
    {spelling: TRANSACTION_FRESH for spelling in MULTI_YEAR_FRESH_SPELLINGS})
# The bare top-up token (space / hyphen / joined - the same trivial-noise
# class as 'code-change'). It PRICES as Fresh; whether it also counts as
# fresh BUSINESS for the renewal-only 50% hold is a different question the
# client has not answered - is_top_up() below lets those readers keep it
# out (payout_holds.derive_holds, partner_period), so the open half fails
# towards holding.
TOP_UP_SPELLINGS = ('top up', 'top-up', 'topup')
_TRANSACTION_MAP.update(
    {spelling: TRANSACTION_FRESH for spelling in TOP_UP_SPELLINGS})

# The multi-year FLAG, separate from the transaction type on purpose: the
# 25-Aug July book also carries it in `Plan Sub Type` ('MULTI- YEAR ' on
# 7700057776, D-24) beside a plain 'Fresh' plan type. THE FLAG FAILS SAFE
# (s101 review): it gates a HOLD, so a spelling it does not recognise must
# err towards flagging - 'Multi Year (3 Yrs)', an en-dash, 'MultiYear' all
# flag; only a sub type with no 'multi' in it does not. An over-hold is
# recoverable at release; a full-premium payout on a divided-base policy is
# not. The transaction TYPE above stays exact-match: it decides a RATE.
_MULTI_YEAR_SUB_TYPE_RE = re.compile(r'multi')


def normalize_transaction_type(value):
    """Raw plan/transaction-type cell -> canonical member of
    TRANSACTION_TYPES, or None when unrecognised. None means the caller
    KEEPS the raw value distinct and the policy HOLDs downstream (NO
    SILENT WRONG PAYOUT) - this function never guesses a member. WIRED
    into the engine in the BLESS sprint (GAP-S1h, 2026-08-03, seam (a)
    under session sign-off): engine.calculate_for_policy gates on this -
    CODE_CHANGE -> explicit NIL, RENEWAL -> is_renewal, None -> HOLD -
    and the resolver derives the 'business_type' grid token from it."""
    key = normalize_name(value)
    if not key:
        return None
    return _TRANSACTION_MAP.get(key)


def is_top_up(plan_type):
    """True when the plan-type cell is the bare top-up token (one of
    TOP_UP_SPELLINGS after the casefold + whitespace-collapse the transaction
    normaliser uses). The SINGLE predicate: the hold composition and the
    release measure read it from here, so a top-up cannot be fresh business
    to one of them and not to the other."""
    return normalize_name(plan_type) in TOP_UP_SPELLINGS


def is_multi_year(plan_type, plan_sub_type=None):
    """True when the source row says the policy is MULTI-YEAR - by its plan
    type ('Fresh Multi-Year' and the trivial-noise variants) or by its plan
    sub type ('MULTI- YEAR '). The SINGLE predicate for the flag: the run
    site (core.multi_year_guard) and any future tenure logic read it from
    here, so one row can never be multi-year to one layer and annual to
    another. Reads the same casefold + whitespace-collapse the transaction
    normaliser uses. FAIL-SAFE: any plan type or sub type carrying 'multi'
    flags (the flag gates a HOLD, so the unknown spelling must hold, never
    pay); an annual row has no such word and is untouched."""
    if _MULTI_YEAR_SUB_TYPE_RE.search(normalize_name(plan_type)):
        return True
    return bool(_MULTI_YEAR_SUB_TYPE_RE.search(normalize_name(plan_sub_type)))


def policy_dedup_key(insurer, policy_no, issue_date, customer_name):
    """Business-identity key for de-duplication (GAP-S2a; 4th part DR-4).

    Identity = (canonical insurer, normalised policy number, issue date,
    normalised customer name). The customer part is the 2026-07-15
    domain-review amendment: real policy numbers collide across customers,
    so the same insurer/number/date under a DIFFERENT customer is
    legitimately a DISTINCT Policy - never folded into one identity, and
    no longer a conflict. A RENEWAL is the same policy number in a new
    period -> a DIFFERENT issue_date -> a DIFFERENT key -> a distinct
    Policy. An exact re-upload collapses to the same key -> caught as a
    DUPLICATE. issue_date may be None and customer_name may be ''/None
    (undated / unnamed source rows); the key still forms, and two such
    rows alike in every other part are treated as one identity
    (documented limit - undated rows also route to HOLD at calc for
    having no cycle date). Accepted trade-off, recorded with the
    amendment: a re-upload that RESPELLS the customer beyond case/
    whitespace stages a second policy instead of a conflict (the 'extra
    0' number variance + spelling drift are the ops discussion the
    review deferred). The customer part is LAST on purpose: a pre-DR-4
    key is exactly this key minus its final '|<customer>' part, which is
    what the 0018 data migration appends."""
    ins = normalize_name(insurer)
    pol = normalize_policy_no(policy_no)
    day = issue_date.isoformat() if issue_date else ''
    cust = normalize_name(customer_name)
    return '%s|%s|%s|%s' % (ins, pol, day, cust)


def is_deductible_plan(plan_name):
    """True when a plan NAME marks the policy as a deductible plan (D-82:
    finance, 2026-10-07 - an HDFC ERGO renewal pays 2.8% "unless the policy
    is marked as a deductible plan"). The mark is the word itself in the
    Plan Name cell, the one place a closure file describes the plan; the
    book's own label for that row is "Deductibles". A name that says NON
    deductible is, of course, not one - and a blank name marks nothing.
    'Top Up' is deliberately not a mark: her July sheet pays a TOP UP
    renewal 2.8%, and she confirmed that figure."""
    text = normalize_name(plan_name or '')
    if 'deductib' not in text:
        return False
    for negation in ('non deductib', 'non-deductib', 'nondeductib',
                     'no deductib', 'without deductib'):
        if negation in text:
            return False
    return True


def policy_number_prefix(insurer, policy_no):
    """The part of policy_dedup_key that says WHICH NUMBER, with its
    trailing separator: every policy of one insurer + number has a key
    that starts with it, whatever its date or customer. Built by the same
    two normalisers as the key itself, so the two cannot drift
    (RELIST-GUARD-1 finds an earlier listing of a number with it)."""
    return '%s|%s|' % (normalize_name(insurer), normalize_policy_no(policy_no))


# ---------------------------------------------------------------------------
# PA-1 (D-60, 2026-09-06): the health PERSONAL ACCIDENT segment
# ---------------------------------------------------------------------------
# Pooja, 2026-09-03 answer 5.2, verbatim: "PA policy in health will always
# come as health -PA as a segment". So the SEGMENT is how a health PA policy
# is recognised - not a plan name, not a type-of-policy spelling. The two
# spellings the closure book uses for that segment live HERE and nowhere
# else: ingestion reads them to send the row to the HEALTH grid, and the
# rate resolver reads them to put it on the grid's PA row. Two layers reading
# one token from one place is the whole point (the s99 incident was two
# layers reading it two ways).
# Four keys, not two: normalize_name folds case and runs of whitespace but
# KEEPS hyphen spacing (the front door relies on that elsewhere), and her
# own sentence spells it 'health -PA' - a space before the hyphen only. A
# test pins all four; a fifth spelling is added HERE and nowhere else.
HEALTH_PA_SEGMENT_KEYS = ('health-pa', 'health - pa', 'health -pa',
                          'health- pa')


def is_health_pa_segment(segment):
    """True when a Segment cell reads as the health PA segment, in any of
    the hyphen-spacing variants the book or the client has used (case and
    padding folded by normalize_name; hyphen spacing is NOT folded, which
    is why every variant is listed).

    TOTAL on purpose: it ALWAYS returns a bool, never None. A blank or
    absent segment is 'not the PA segment' - a definite no, not an unknown.
    That is what lets a PA-conditioned membership entry sit beside every
    insurer's ordinary entry without holding every policy whose layout
    never carried a segment column: for those the condition is decidably
    False and the ordinary row wins, exactly as before. A PA policy whose
    segment cell is genuinely blank prices on the ordinary row and is then
    caught by core.pa_guard, which reads the naming fields - the backstop
    this rule retires from the happy path but not from the run."""
    return normalize_name(segment or '') in HEALTH_PA_SEGMENT_KEYS
