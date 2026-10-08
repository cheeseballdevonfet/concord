"""GAP-S1j: the per-partner, per-QUARTER, per-SEGMENT aggregate - the
primitive this platform did not have.

WHY IT DID NOT EXIST, AND WHY THREE RULES NEED IT. Concord is strictly
per-policy: Policy is 1:1 with CommissionRecord and engine.calculate_for_policy
carries no cross-policy state. That is deliberate and stays true - the engine
is pure and per-policy, and this module lives ABOVE it (it never imports
engine.py, the payout_holds discipline, pinned by test). But three separate
rules are stated by the client in terms the per-policy world cannot express:

  * the 50/50 HEALTH renewal hold's RELEASE test (grid note 9 / D-41);
  * the minimum-business gate (30% fresh per FY / 7.5% per quarter) - which
    is ADVISORY, see below;
  * the Life PLUS incremental additive, keyed on the partner's premium
    collected in a quarter (still DEFERRED with the client).

Pooja settled the GRAIN, recorded FULL: "Yes, per quarter and per segment,
as discussed with the team" (2026-07-11). It reaches the answer index twice
- rows 64 and 94 - but that is ONE statement recorded twice by us, not two:
row 94 cites the verbatim transcription of her mail and row 64 cites our own
ANSWER-LOG of the same mail, whose header says so. The rule is settled; the
corroboration is single, and saying otherwise would be inventing weight the
record does not carry. This module computes exactly that grain and nothing
else.

WHAT IT DELIBERATELY DOES NOT DO: it does not release anything, it does not
write, and it does not decide. RELEASE IS NOT BUILT (payout_holds.py:37) and
this module does not build it - REL-1 is the release act and it is client-
gated. What is here is the MEASUREMENT the act will read.

WHAT IS SETTLED, and is therefore built in:
  * the fresh policy must be HEALTH - "fresh policy must be of health to
    qualify as we are holding only health payout" (Pooja, 2026-08-25; D-36).
    The product scope comes from payout_holds.HOLD_PRODUCT, imported, never
    redeclared;
  * a PORTABILITY case COUNTS as fresh - "Yes port case business can be
    considered under fresh in this case" (same answer; D-36);
  * the denominator is the partner's TOTAL business in the quarter, NOT its
    fresh business. D-41 says so in the register's own words: 'NOT "7.5% of
    fresh business" - a first draft of this row said that and was corrected
    on review; a builder reading it would have built the wrong test';
  * no carry-forward - "we settle quarter to quarter so if at the end of the
    quarter the partner is not qualified to release the payout, we will not
    carry forward it next quarter" (Pooja, 2026-08-25; D-36). An assessment
    is bounded to ONE quarter and never reaches into another.

WHAT IS OPEN, and is therefore NOT decided here:
  * PREMIUM OR POLICY COUNT. Nothing in DECISIONS.md or the answer index
    settles it; D-36 and D-41 both name "premium-vs-count" as unanswered.
    So this module measures BOTH and REFUSES to return a verdict until a
    caller names the basis. There is no default: a silently-picked basis is
    a silently-wrong release, and an unreleased rupee is recoverable while a
    released one is not (the payout_holds asymmetry, applied here);
  * THE QUARTER BOUNDARY. "Quarters are the financial ones (Apr-Jun,
    Jul-Sep, Oct-Dec, Jan-Mar)" is OUR annotation in the answer index's
    remainder field - the client's own words on that row are "Will discuss
    this further in meet." (DEFERRED). So the convention is DECLARED here,
    named in every result, and never presented as settled;
  * the 5-lakh sum insured (Rashi, 2026-08-05) - under-specified in two ways
    (whose sum insured, and whether exactly 5,00,000 qualifies), so it is
    not a condition here;
  * grid note 5's 70/30 clause, which D-41 records as unreconciled with
    note 9. Not implemented, and not silently folded into note 9's test.

SETTLED SINCE (2026-10-07, D-81 - and it supersedes parts of the two lists
above, which are kept as the history of what was open when):
  * THE THRESHOLD IS 30% of the partner's total, not note 9's 7.5% -
    Pooja 2026-10-06 "We will consider 30% fresh condition", confirmed
    2026-10-07;
  * THE PERIOD is the quarter OR the financial year so far, whichever is
    met first - her "correct" to exactly that sentence (2026-10-07). So an
    assessment is no longer bounded to one quarter: assess_release measures
    both and says which, if either, is met. The quarter-to-quarter
    "no carry-forward" of D-36 survives only inside the quarter test;
  * A TOP UP COUNTS as fresh business for this measure - her "yes" (same
    message; D-78). The cycle-level HOLD predicate is unchanged: she was
    asked about the measure, not about what stops a hold;
  * THE 5-LAKH FLOOR: a fresh policy counts only at a sum insured of
    5,00,000 or more, exactly 5,00,000 included (D-77, tested on the fresh
    policy's own sum insured);
  * THE BASIS is net premium within health (D-63).
What is STILL not here: the release ACT. This module measures; it releases
nothing and writes nothing.

AND ONE THING THAT MUST NOT BE BUILT: the minimum-business gate is ADVISORY,
not a payout gate - "it's advisory" (2026-07-15, recorded FULL). The grid's
own wording is mandatory-sounding ("Referral Fees shall be paid only wherein
there is Minimum 30% Fresh ..."), and building the document's words instead
of the client's answer would retroactively suppress a whole year of referral
fees. Nothing in this module suppresses a payout.

MONEY DISCIPLINE: every total is summed in PYTHON from the per-row Decimals
and quantized HALF_UP to paise - never a database Sum() (GAP-S1d, the
foot-to-the-paise rule this repo states in ledger.py, invoices.py, reports.py
and dashboard.py).

Seams: (a) nothing computes or re-computes commission - this reads stored
figures and policy facts; (b) nothing is sent; (c) it READS commission data,
so a caller running it against a real database needs that sign-off.
"""
from dataclasses import dataclass
from datetime import date
from decimal import Decimal, ROUND_HALF_UP

from core import models, normalize, payout_holds, payouts

PAISE = Decimal('0.01')
ZERO = Decimal('0')
HUNDRED = Decimal(100)

# THE QUARTER CONVENTION, DECLARED RATHER THAN ASSUMED. The Indian financial
# year starts in April, so Q1 = Apr-Jun. The client has NOT confirmed this:
# the only statement of it on record is our own annotation beside an answer
# whose verbatim is "Will discuss this further in meet.". Every assessment
# carries this label so a reader can see which convention produced it, and
# so the day it is confirmed (or corrected) the change is one constant and
# every stored explanation still says what it meant.
FY_START_MONTH = 4
QUARTER_CONVENTION = 'INDIAN_FY_APR'

# The two ways "business" can be measured. premium-vs-count is OPEN with the
# client (D-36, D-41), so this is a closed vocabulary a caller must choose
# from EXPLICITLY - there is deliberately no default.
MEASURE_PREMIUM = 'PREMIUM'
MEASURE_COUNT = 'COUNT'
MEASURES = (MEASURE_PREMIUM, MEASURE_COUNT)

# THE CLIENT'S BASIS (D-63). Pooja, 2026-09-09 item 2(a), verbatim "Net
# Premium always (Within Health)" - the answer to "is the 7.5% measured by
# net premium, or by number of policies?" (our 19-Aug item 17, skipped in
# her 25-Aug reply, asked again 09-Sep). Declared here with its provenance
# so a release caller can name it; test_release still REFUSES a caller that
# names none, because "the caller picked" and "the client said" are
# different facts and only the second is on record. The other two REL-1
# parameters (her "70% 30%" line vs note 5; Rashi's 5-lakh floor) were
# deferred to the 2026-09-09 call and are NOT declared.
CLIENT_MEASURE = MEASURE_PREMIUM
CLIENT_MEASURE_PROVENANCE = (
    'Pooja 2026-09-09 item 2(a), verbatim "Net Premium always (Within '
    'Health)" - correspondence/2026-09-09-pooja-answers-RAW.md; D-63')

# THE CLIENT'S THRESHOLD AND PERIOD (D-81). Pooja, WhatsApp 2026-10-07,
# verbatim "correct" to: "30% rule: we release the 50% when fresh business
# is 30% of the partner's total, over the quarter or over the year so far,
# whichever comes first." Declared with its provenance, like the basis
# above; test_release still takes the threshold from its caller.
CLIENT_THRESHOLD_PCT = Decimal('30')
CLIENT_THRESHOLD_PROVENANCE = (
    'Pooja 2026-10-07 (WhatsApp), verbatim "correct" - 30% of the '
    "partner's total, over the quarter or over the year so far, whichever "
    'comes first - correspondence/2026-10-07-pooja-whatsapp-answers-RAW.md '
    'line 19; D-81')

# THE 5-LAKH FLOOR (D-77). A fresh policy counts towards the release only
# when its OWN sum insured is 5,00,000 or more - "2. Yes" to "is exactly
# 5,00,000 included" (2026-10-05) and "for 5 lakh condition, only fresh
# business will be counted for this" (2026-10-06). A fresh policy with no
# sum insured on record is NOT counted: nothing says it clears the floor,
# and under-counting fresh holds money, which is the recoverable side.
FRESH_SUM_INSURED_FLOOR = Decimal('500000')
FRESH_SUM_INSURED_PROVENANCE = (
    'Pooja 2026-10-05 mail B item 5 and 2026-10-06 item 8; D-77')

PERIOD_QUARTER = 'QUARTER'
PERIOD_YEAR_TO_DATE = 'YEAR_TO_DATE'

# Which transaction types count as FRESH for the release test. PORTABILITY is
# in the set because the client put it there (D-36); it is NOT in the set the
# cycle-level hold predicate uses, and that difference is deliberate - see
# FRESH_DIFFERS_FROM_HOLD_PREDICATE below.
FRESH_TRANSACTIONS = (normalize.TRANSACTION_FRESH,
                      normalize.TRANSACTION_PORTABILITY)

# WHY THIS SET IS WIDER THAN payout_holds.derive_holds's, ON PURPOSE. The
# cycle-level predicate holds money unless a canonical FRESH health policy
# appears, and treats PORTABILITY as NOT defeating the hold - deliberately
# conservative, because an over-hold is recoverable at release and an
# over-pay is not. This module runs at the other end of the same rule: it
# measures what would RELEASE the money, where the client has since answered
# that portability counts. Same rule, two ends, and the asymmetry is the
# safe direction at both.
FRESH_DIFFERS_FROM_HOLD_PREDICATE = True


def _q(value):
    return (value or ZERO).quantize(PAISE, rounding=ROUND_HALF_UP)


@dataclass(frozen=True)
class Quarter:
    """One financial quarter, as three cycle months."""
    label: str            # '2026-Q2' - the FY quarter, not the calendar one
    months: tuple         # (date, date, date) - each the 1st of its month
    convention: str = QUARTER_CONVENTION
    # D-81: the same shape also carries "the financial year so far" (April
    # through a given month) - see year_to_date. A period is its months.
    kind: str = PERIOD_QUARTER

    @property
    def start(self):
        return self.months[0]

    @property
    def end_month(self):
        return self.months[-1]


def quarter_of(month):
    """The financial quarter containing `month` (a date; day ignored).

    Q1 Apr-Jun, Q2 Jul-Sep, Q3 Oct-Dec, Q4 Jan-Mar, labelled by the FY's
    starting calendar year - so 2027-01-01 is 2026-Q4, not 2027-Q1. The
    convention is DECLARED (see FY_START_MONTH), not client-confirmed.
    """
    if month is None:
        raise ValueError('quarter_of needs a month; None is not a period.')
    offset = (month.month - FY_START_MONTH) % 12
    index = offset // 3
    fy_year = month.year if month.month >= FY_START_MONTH else month.year - 1
    first = FY_START_MONTH + index * 3
    months = []
    for step in range(3):
        m = first + step
        y = fy_year + (m - 1) // 12
        months.append(date(y, ((m - 1) % 12) + 1, 1))
    return Quarter(label='%d-Q%d' % (fy_year, index + 1),
                   months=tuple(months))


def year_to_date(month):
    """The financial year SO FAR: April of `month`'s financial year through
    `month` itself, as a period of cycle months (D-81: the 30% may be met
    "over the quarter or over the year so far"). Same April convention as
    quarter_of, declared, named on every result."""
    if month is None:
        raise ValueError('year_to_date needs a month; None is not a period.')
    fy_year = month.year if month.month >= FY_START_MONTH else month.year - 1
    months = []
    y, m = fy_year, FY_START_MONTH
    while (y, m) <= (month.year, month.month):
        months.append(date(y, m, 1))
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return Quarter(label='FY%d to %s' % (fy_year, month.strftime('%b %Y')),
                   months=tuple(months), kind=PERIOD_YEAR_TO_DATE)


@dataclass(frozen=True)
class PeriodAssessment:
    """What one partner's quarter looks like in ONE product line.

    Every figure is a measurement, never a decision. `qualifies` is not a
    field here on purpose: a verdict needs a basis the client has not given,
    and it is produced only by test_release(), which refuses without one.
    """
    partner_id: int
    quarter: Quarter
    product: str

    total_premium: Decimal
    total_count: int
    fresh_premium: Decimal
    fresh_count: int
    # The portability slice of `fresh`, kept separate for explainability:
    # it is fresh BY DECISION (D-36), not by the policy's own word, and a
    # reader is entitled to see how much of the ratio it carries.
    portability_premium: Decimal
    portability_count: int

    held_amount: Decimal
    held_record_count: int

    # Every cycle month that contributed, so an empty quarter is visibly
    # empty rather than indistinguishable from a missing month.
    months_with_records: tuple

    # How many in-scope policies carry a NEGATIVE net premium. Measured,
    # never inferred, because it is the one input that can make a share of
    # a total exceed the total: a -95,000 renewal beside a 1,00,000 fresh
    # nets a 5,000 denominator and reads as 2000%. rate_resolver already
    # refuses such a policy as a referral base ("Net premium missing or
    # negative"), and the record stays in scope HELD - so this arrives, and
    # a premium-basis ratio computed over it is arithmetic about nothing.
    negative_premium_count: int = 0

    # D-78 / D-81: the Top Up slice of `fresh` (fresh by the client's
    # "yes", shown separately like portability), and the fresh-typed
    # policies LEFT OUT by the sum-insured floor when one was applied
    # (D-77) - so a reader sees what the ratio carries and what it dropped.
    top_up_premium: Decimal = ZERO
    top_up_count: int = 0
    below_floor_premium: Decimal = ZERO
    below_floor_count: int = 0
    fresh_floor: Decimal = None

    @property
    def premium_basis_problem(self):
        """Why the PREMIUM basis cannot be measured for this quarter, or
        None when it can. Empty quarters are NOT a problem - they are
        handled by is_empty, and conflating the two is what made this
        module tell a partner who wrote four policies that it "wrote no
        business at all".

        Two real states, both reachable and each needing a different
        sentence:
          * a NEGATIVE premium in scope. A share of a total cannot exceed
            the total, and netting a refused row against a good one makes
            it do exactly that. Refused rather than netted, because the
            wrong answer here is a PASS;
          * every policy at zero. The partner wrote business, so the count
            basis still measures it, but there is no premium to take a
            share OF.
        """
        if self.total_count == 0:
            return None
        if self.negative_premium_count:
            return (
                '%d of %d policies carry a NEGATIVE net premium, which the '
                'rate resolver already refuses as a referral base. A share '
                'of a total cannot exceed the total, and netting a refused '
                'row against a good one makes it do exactly that - so the '
                'premium basis is refused here rather than reported. The '
                'count basis is unaffected.'
                % (self.negative_premium_count, self.total_count))
        if self.total_premium <= ZERO:
            return (
                'This partner wrote %d policies in %s whose premiums total '
                '%s, so there is no premium to take a share of. That is not '
                'an empty quarter - the count basis still measures it.'
                % (self.total_count, self.quarter.label, self.total_premium))
        return None

    @property
    def exact_ratio_by_premium(self):
        """Fresh premium as a PERCENT of total premium, UNROUNDED, or None
        when there is no usable premium basis - either the partner wrote
        nothing at all, or premium_basis_problem says why. Returning 0
        instead would read as 'failed the test' when the truth is 'there
        was nothing to test'."""
        if self.total_count == 0 or self.premium_basis_problem is not None:
            return None
        return self.fresh_premium * HUNDRED / self.total_premium

    @property
    def exact_ratio_by_count(self):
        """Fresh policy count as a PERCENT of total policy count,
        UNROUNDED, or None for an empty quarter."""
        if self.total_count <= 0:
            return None
        return Decimal(self.fresh_count) * HUNDRED / Decimal(
            self.total_count)

    # THE ROUNDED PAIR IS FOR READING, NEVER FOR DECIDING. Quantizing before
    # a threshold comparison lets a DISPLAY rule move money: 7.4999% of
    # total business rounds to 7.50% and would pass a 7.5% test, releasing
    # money the rule holds - and releasing is the direction that cannot be
    # undone (payout_holds' own asymmetry: an over-hold is recoverable at
    # release, an over-pay is not). D-06's round-at-END says the same
    # thing: only the shown figure is quantized, never an intermediate,
    # and a threshold comparison is an intermediate.
    @property
    def ratio_by_premium(self):
        exact = self.exact_ratio_by_premium
        return None if exact is None else _q(exact)

    @property
    def ratio_by_count(self):
        exact = self.exact_ratio_by_count
        return None if exact is None else _q(exact)

    @property
    def is_empty(self):
        return self.total_count == 0

    def ratio_for(self, measure, exact=False):
        """The ratio for `measure`. `exact=True` returns it UNROUNDED, for
        a threshold comparison; the default is the 2dp reading figure."""
        if measure == MEASURE_PREMIUM:
            return (self.exact_ratio_by_premium if exact
                    else self.ratio_by_premium)
        if measure == MEASURE_COUNT:
            return (self.exact_ratio_by_count if exact
                    else self.ratio_by_count)
        raise ValueError(
            'Unknown measure %r. The basis must be one of %s, named '
            'explicitly - premium-vs-count is not settled with the client '
            '(D-36, D-41), so there is no default to fall back on.'
            % (measure, ' / '.join(MEASURES)))


def scope_by_month(quarter):
    """{cycle month: [records]} for the quarter's three cycles.

    payouts.scope_for_cycle is the SINGLE source of what is on a cycle's
    sheet (REJECTED already excluded, HOLD records included - the sheet
    surfaces an unresolved figure, it never hides one). A quarter is its
    three cycles and nothing else; there is no separate notion of scope
    here to drift from that one.

    KEYED BY MONTH, and that is the point rather than a convenience. The
    month a record belongs to is the cycle it was read under, so it is
    already known here; asking `record.policy.ingestion_batch.cycle_month`
    for it would be a SECOND source for the same fact and an N+1 besides -
    scope_for_cycle's select_related spans policy, policy__partner and
    rate_grid, NOT the batch (payouts.py:449), so each such touch is its
    own query. Widening that select_related to suit this one caller would
    change a query four other callers share.
    """
    return {month: payouts.scope_for_cycle(month)
            for month in quarter.months}


NOT_FRESH = 'NOT_FRESH'
BELOW_FLOOR = 'BELOW_FLOOR'
COUNTED_FRESH = 'COUNTED_FRESH'


def fresh_state(policy, fresh_floor=None):
    """(transaction token, state) for one policy: is it fresh business for
    the release measure? THE one predicate - assess() counts with it and
    largest_fresh_policy() picks with it, so the policy named as a
    release's reason is always one the share actually counted.

    NOT_FRESH: its transaction is not a fresh one. BELOW_FLOOR (D-77): it
    is fresh-typed but its own sum insured is under the floor, or unknown -
    exactly the floor counts. COUNTED_FRESH otherwise."""
    tx = normalize.normalize_transaction_type(policy.plan_type)
    if tx not in FRESH_TRANSACTIONS:
        return tx, NOT_FRESH
    if fresh_floor is not None and (policy.sum_insured is None
                                    or policy.sum_insured < fresh_floor):
        return tx, BELOW_FLOOR
    return tx, COUNTED_FRESH


def largest_fresh_policy(partner_id, period, product=None, scope=None,
                         fresh_floor=None):
    """The counted-fresh policy with the largest net premium in `period`
    for this partner, or None - the evidence a release names (REL-1: 'the
    qualifying fresh policy that justified the release'). Ties go to the
    lower policy number, so the pick is stable."""
    product = payout_holds.HOLD_PRODUCT if product is None else product
    scope = scope_by_month(period) if scope is None else scope
    best = None
    for records in scope.values():
        for record in records:
            policy = record.policy
            if policy.partner_id != partner_id or policy.product != product:
                continue
            if fresh_state(policy, fresh_floor)[1] != COUNTED_FRESH:
                continue
            key = (-(policy.net_premium or ZERO), policy.policy_no)
            if best is None or key < best[0]:
                best = (key, policy)
    return None if best is None else best[1]


def assess(partner_id, quarter, product=None, scope=None, fresh_floor=None):
    """Measure ONE partner's quarter in ONE product line.

    `fresh_floor` (D-77): when given, a fresh-typed policy counts as fresh
    only if its own sum insured is at least that much; one below it, or
    with no sum insured on record, stays in the total and is reported in
    below_floor_*. None applies no floor - the release caller passes
    FRESH_SUM_INSURED_FLOOR (assess_release does).

    Pure - reads and returns, writes nothing. `scope` may be supplied by a
    caller that already holds the quarter's records (the plans_for_scope
    precedent: one read serves a whole-cycle sweep) and is the same
    {month: records} shape scope_by_month returns; when omitted it is read.
    A caller passing its own scope owns what is in it - this measures what
    it is given, which is why the months it actually saw are reported back
    on the result.

    A partner with no business in the quarter is NOT an error: it comes back
    empty, with ratios of None, because 'wrote nothing' and 'wrote nothing
    fresh' are different facts and only one of them is a failed test.
    """
    product = payout_holds.HOLD_PRODUCT if product is None else product
    scope = scope_by_month(quarter) if scope is None else scope

    total_premium = ZERO
    fresh_premium = ZERO
    port_premium = ZERO
    total_count = fresh_count = port_count = negatives = 0
    top_up_premium = below_premium = ZERO
    top_up_count = below_count = 0
    months = set()

    for month, records in scope.items():
        for record in records:
            policy = record.policy
            if policy.partner_id != partner_id or policy.product != product:
                continue
            premium = policy.net_premium or ZERO
            if premium < ZERO:
                negatives += 1
            total_premium += premium
            total_count += 1
            months.add(month)
            tx, state = fresh_state(policy, fresh_floor)
            if state == NOT_FRESH:
                continue
            if state == BELOW_FLOOR:
                below_premium += premium
                below_count += 1
                continue
            fresh_premium += premium
            fresh_count += 1
            if tx == normalize.TRANSACTION_PORTABILITY:
                port_premium += premium
                port_count += 1
            # D-78 / D-81 (2026-10-07): a Top Up COUNTS as fresh business
            # for the release measure - the client's "yes". Until then it
            # was left out (TOPUP-APPLY-1). The slice is kept so a reader
            # sees how much of the ratio it carries.
            if normalize.is_top_up(policy.plan_type):
                top_up_premium += premium
                top_up_count += 1

    held_amount = ZERO
    held_rows = 0
    for amount in (models.CommissionHold.objects
                   .filter(status=models.HoldStatus.HELD,
                           record__policy__partner_id=partner_id,
                           record__policy__product=product,
                           record__policy__ingestion_batch__cycle_month__in=
                           list(quarter.months))
                   .values_list('held_amount', flat=True)):
        held_amount += amount or ZERO
        held_rows += 1

    return PeriodAssessment(
        partner_id=partner_id, quarter=quarter, product=product,
        total_premium=_q(total_premium), total_count=total_count,
        fresh_premium=_q(fresh_premium), fresh_count=fresh_count,
        portability_premium=_q(port_premium), portability_count=port_count,
        held_amount=_q(held_amount), held_record_count=held_rows,
        months_with_records=tuple(sorted(months)),
        negative_premium_count=negatives,
        top_up_premium=_q(top_up_premium), top_up_count=top_up_count,
        below_floor_premium=_q(below_premium), below_floor_count=below_count,
        fresh_floor=fresh_floor)


def test_release(assessment, threshold_pct=None, measure=''):
    """(qualifies, reason) for the note-9 release test.

    `qualifies` is None whenever the test CANNOT be run, and the reason says
    what is missing and who owes it. That is the point of this function: the
    threshold's measurement basis is open with the client, so the honest
    answer to 'does this partner qualify' is today 'nobody has said what
    qualifying is measured in' - never a quiet False (which withholds money
    the partner may be owed) and never a quiet True.

    The caller supplies both the threshold and the basis; this module holds
    neither as a constant, because a knob whose units are undecided is worse
    than no knob (FM-13: the way out named here is the answer, not a
    default).
    """
    if measure not in MEASURES:
        return None, (
            'Cannot test the release: the measurement basis is not set. The '
            '7.5%% grid-note-9 threshold is settled (D-41) but whether it is '
            'measured by PREMIUM or by POLICY COUNT is open with the client '
            '(D-36 and D-41 both name "premium-vs-count" as unanswered). '
            'This quarter measures %s by premium and %s by count - the two '
            'do not agree in general, so naming the basis is the whole '
            'answer. Ask, then pass measure=%s or %s.'
            % (_pct(assessment.ratio_by_premium),
               _pct(assessment.ratio_by_count),
               MEASURE_PREMIUM, MEASURE_COUNT))
    if threshold_pct is None:
        return None, (
            'Cannot test the release: no threshold was given. Grid note 9 '
            'reads 7.5%% of the partner\'s TOTAL business in the quarter '
            '(D-41, and note the denominator - NOT 7.5%% of fresh '
            'business), but the figure belongs to the versioned grid, so '
            'the caller passes it rather than this module holding it.')
    # EXACT for the comparison, rounded only for the sentence - see the
    # note on ratio_by_premium.
    ratio = assessment.ratio_for(measure, exact=True)
    if ratio is None:
        if assessment.is_empty:
            return None, (
                'Cannot test the release: this partner wrote no %s business '
                'at all in %s, so there is no ratio to test. An empty '
                'quarter is not a failed quarter.'
                % (assessment.product, assessment.quarter.label))
        # NOT empty - the basis itself is unusable, and saying "wrote
        # nothing" here would be a lie about a partner who wrote business.
        return None, (
            'Cannot test the release on the %s basis: %s'
            % (measure.lower(), assessment.premium_basis_problem))
    threshold = Decimal(str(threshold_pct))
    shown = _render(ratio, threshold, ratio >= threshold)
    if ratio >= threshold:
        return True, (
            'Fresh business is %s of total by %s in %s (threshold %s%%), so '
            'the release test is met. This is a MEASUREMENT, not a release: '
            'the release itself is a Finance act on the Renewal holds '
            'screen (core.hold_release).'
            % (shown, measure.lower(), assessment.quarter.label,
               threshold))
    if assessment.quarter.kind == PERIOD_YEAR_TO_DATE:
        return False, (
            'Fresh business is %s of total by %s over %s, under the %s%% '
            'threshold, so the release test is not met for the year so far.'
            % (shown, measure.lower(), assessment.quarter.label, threshold))
    return False, (
        'Fresh business is %s of total by %s in %s, under the %s%% '
        'threshold, so the release test is not met for this quarter. No '
        'carry-forward: the client settles quarter to quarter (D-36).'
        % (shown, measure.lower(), assessment.quarter.label,
           threshold))


@dataclass(frozen=True)
class ReleaseAssessment:
    """D-81, the client's rule in full: is the 30% met over the QUARTER or
    over the financial YEAR SO FAR - whichever comes first. Both periods
    are measured and both verdicts kept; `qualifies` is True when either is
    met, False only when BOTH are tested and unmet, and None when neither
    is met and at least one could not be tested (an untestable period is
    not a failed one). A measurement - nothing is released by reading it."""
    partner_id: int
    month: date
    quarter: PeriodAssessment
    year: PeriodAssessment
    quarter_met: object
    quarter_reason: str
    year_met: object
    year_reason: str

    @property
    def qualifies(self):
        if self.quarter_met is True or self.year_met is True:
            return True
        if self.quarter_met is False and self.year_met is False:
            return False
        return None

    @property
    def met_by(self):
        """Which period met the test FIRST in the client's sense: the
        quarter when it is met, else the year so far, else ''."""
        if self.quarter_met is True:
            return PERIOD_QUARTER
        if self.year_met is True:
            return PERIOD_YEAR_TO_DATE
        return ''

    @property
    def reason(self):
        return 'Quarter: %s Year so far: %s' % (self.quarter_reason,
                                                self.year_reason)


def assess_release(partner_id, month, product=None, quarter_scope=None,
                   year_scope=None):
    """The client's release test for ONE partner as of ONE cycle month
    (D-81): 30% of total net premium, fresh policies counted only at 5 lakh
    sum insured or more, a Top Up and a portability case counted as fresh -
    measured over the quarter containing `month` and over the financial
    year through `month`. Pure: reads, returns, writes nothing. The two
    scopes may be supplied by a caller measuring many partners at once
    (core.hold_release reads the year once); each is the {month: records}
    shape scope_by_month returns for its own period."""
    quarter = quarter_of(month)
    ytd = year_to_date(month)
    q = assess(partner_id, quarter, product=product, scope=quarter_scope,
               fresh_floor=FRESH_SUM_INSURED_FLOOR)
    y = assess(partner_id, ytd, product=product, scope=year_scope,
               fresh_floor=FRESH_SUM_INSURED_FLOOR)
    q_met, q_reason = test_release(q, CLIENT_THRESHOLD_PCT, CLIENT_MEASURE)
    y_met, y_reason = test_release(y, CLIENT_THRESHOLD_PCT, CLIENT_MEASURE)
    return ReleaseAssessment(
        partner_id=partner_id, month=date(month.year, month.month, 1),
        quarter=q, year=y, quarter_met=q_met, quarter_reason=q_reason,
        year_met=y_met, year_reason=y_reason)


def release_block(assessment, threshold_pct=None, measure=''):
    """Why a release cannot be performed, or None when only the client's
    open answers stand in the way.

    Mirrors the *_block affordance shape (withdraw_block / unlink_block):
    None means the period has held money and meets the test, so a release
    may be offered (core.hold_release is the writer and holds the role
    gate); otherwise the sentence says why not. It judges ONE period - the
    client's whichever-comes-first rule over two periods is
    hold_release's.
    """
    if assessment.held_record_count == 0:
        return ('There is no held money for this partner in %s, so there is '
                'nothing to release.' % assessment.quarter.label)
    qualifies, reason = test_release(assessment, threshold_pct, measure)
    if qualifies is True:
        return None
    return 'The held money cannot be released on this period: %s' % reason


def _render(exact, threshold, qualifies):
    """The ratio, shown at the coarsest precision that does not contradict
    the verdict.

    2dp is the reading figure everywhere else, but a THRESHOLD sentence has
    to survive being read: at 7.499% against a 7.5% threshold the 2dp
    rendering produced "Fresh business is 7.50% of total ... under the 7.5%
    threshold", which is a sentence asserting 7.50 < 7.5. The verdict was
    right and the sentence was impossible, and a reader who spots that
    stops believing the rest of the paragraph.

    So: start at 2dp and add places only until the shown figure agrees with
    the comparison that was actually made. Nobody is handed
    7.4990000000000000000000000000% unless that is what it takes.
    """
    for places in range(2, 9):
        shown = exact.quantize(Decimal(1).scaleb(-places),
                               rounding=ROUND_HALF_UP)
        if (shown >= threshold) == qualifies:
            return '%s%%' % shown
    return '%s%%' % exact


def _pct(value):
    return 'no ratio (nothing written)' if value is None else '%s%%' % value
