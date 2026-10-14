"""MY-1 (2026-10-14): a multi-year policy paid on its premium DIVIDED BY ITS
TERM - finance's rule (D-40: "use the rule, divide it by tenure and still
keep it hold for review and post-review it will be given").

THE SHAPE. A multi-year policy is priced by the frozen engine on its full
base and held by the run site (core.multi_year_guard) until Finance
confirms the base on the record (core.hold_confirm): the full premium
(MY-FULL-1) or - here - the premium divided by the term. The term is typed
by Finance in that confirmation (pre-filled from the file's PT column when
it carries one) and recorded on the policy as
policy_facts.MULTI_YEAR_BASE = "DIVIDE_BY_TERM:<years>".

WHERE THE DIVISION HAPPENS. Not in engine.py (md5-frozen). The base the
rate multiplies is divided here; the five figures are then derived by the
engine's own public compute_amounts, through approvals.formula_set - the
one derivation the approve-time belt also checks - at the only production
run site (calc_runs). The divided base is rounded to the paisa
(ROUND_HALF_UP) BEFORE the rate is applied, so the drawer's chain
("premium / 3 years = 1,169.33, x rate ...") foots exactly.

IF THE FILE'S TERM CHANGES. A confirmation names its term; if the policy
carries a PT that differs, the confirmation confirms nothing and the policy
holds again (the OD-base confirmation's staleness rule).

WHAT IT MUST NEVER DO: guess a term, divide a policy nobody confirmed, or
divide an annual policy."""
from decimal import ROUND_HALF_UP, Decimal

from core import policy_facts

PAISA = Decimal('0.01')


def usable_term(value):
    """A term in whole years that can divide a premium, or None."""
    try:
        term = int(value)
    except (TypeError, ValueError):
        return None
    if str(value).strip() != str(term):
        return None
    lo, hi = policy_facts.MULTI_YEAR_TERM_RANGE
    return term if lo <= term <= hi else None


def file_term(policy):
    """The policy's own term from the file (PT), when it is usable."""
    return usable_term(policy.pt) if policy.pt is not None else None


def confirmed_term(policy):
    """The term Finance confirmed for dividing this policy's premium, or
    None - also None when the file's PT now says a different term."""
    raw = str(policy_facts.value(policy, policy_facts.MULTI_YEAR_BASE) or '')
    prefix = policy_facts.MULTI_YEAR_DIVIDE + ':'
    if not raw.startswith(prefix):
        return None
    term = usable_term(raw[len(prefix):])
    if term is None:
        return None
    if policy.pt is not None and policy.pt != term:
        return None
    return term


def divided(amount, term):
    """`amount` / `term`, to the paisa, ROUND_HALF_UP (D-06)."""
    return (Decimal(amount) / Decimal(term)).quantize(
        PAISA, rounding=ROUND_HALF_UP)
