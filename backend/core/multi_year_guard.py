"""s101 / C-04: the multi-year premium BASE the platform cannot yet stand
behind.

THE GAP, in one sentence: a multi-year policy is FRESH business (D-25, settled
2026-08-11 and re-affirmed 2026-08-25), but WHAT THE RATE MULTIPLIES is
contested - the 2026-08-11 answer divides the net premium by the tenure, the
2026-08-25 answer pays 17.5% on the FULL premium for `2800000046893900 000`
"as we have received the commission on the entire net premium". Two answers,
fourteen days apart, and the second gives a reason (how the insurer paid)
that is not in our data. DECISIONS C-04; asked as the 2026-08-25 follow-up
item 5.

Once `normalize` reads 'Fresh Multi-Year' as FRESH, the blessed engine prices
such a policy on the FULL net premium (that is what the frozen formula does
with every FRESH policy) - correct for the one policy she confirmed, and a
plausible number with nothing to look at for the NEXT one if the general rule
turns out to be divide-by-tenure. NO SILENT WRONG PAYOUT: that next one must
HOLD.

WHAT THIS MODULE IS. The narrowest possible guard, the remark_guard shape: a
read-only predicate over records the engine has ALREADY computed. It
recomputes nothing, imports no engine, decides no rate and no base. It
answers one question - "was this multi-year policy priced on a base nobody
has confirmed for it?" - and the run site turns a yes into a HOLD.

WHAT CONFIRMS A BASE. An explicit, audited, PER-POLICY fact on the policy:
`product_attributes[CONFIRMED_BASE_ATTR] == FULL_PREMIUM`, written by an act
script quoting the client's words for THAT policy (the s101 act writes it for
`2800000046893900 000` from her 2026-08-25 sentence). It is per-policy on
purpose: her answer was about one policy and one insurer payment, not a rule.
The key is platform-authored (the `concord:` namespace ingestion excludes
from the client-row signature), so a re-ingest of the same book stages the
row as a DUPLICATE, never as an identity conflict against our own note.

SINCE 2026-10-12 (MY-FULL-1) the confirmation is also Finance's act on the
held record (core.hold_confirm, "Pay on the full premium") - the same
attribute, the same audited writer (policy_facts). C-04 itself is settled
(D-40: divide by the term, hold, release after review); the DIVISION is
not built (MY-1), so the only base that can be confirmed is the full
premium - what her own sheet did for both multi-year policies so far.

WHEN C-04 SETTLES this guard is retired (full premium always) or the tenure
becomes ingested data and the base logic changes under its own bless - either
way a CODE change with a dossier. It is deliberately NOT a config row: a
config row that relaxes a refusal does so silently, with no test going red
(docs/CONFIG_BOUNDARY.md, the rule that overrides both).
"""
from core import models, multi_year_base, normalize

# Platform-authored per-policy attribute (see ingestion.PLATFORM_ATTR_PREFIX).
CONFIRMED_BASE_ATTR = 'concord:multi_year_base'
FULL_PREMIUM = 'FULL_PREMIUM'


def is_multi_year_policy(policy):
    """The ONE reading of the multi-year flag for a stored policy: plan type
    or plan sub type, through normalize.is_multi_year."""
    attrs = policy.product_attributes or {}
    return normalize.is_multi_year(policy.plan_type,
                                   attrs.get('plan_sub_type'))


def confirmed_base(policy):
    """The confirmed base token on the policy, or None."""
    attrs = policy.product_attributes or {}
    value = attrs.get(CONFIRMED_BASE_ATTR)
    return value if value else None


def flag_for(record):
    """None when the record is not a finding, else the verdict.

    A FINDING is a record that (a) asserts a payable figure, (b) belongs to a
    multi-year policy, and (c) carries no confirmed base. All three are
    required: a HOLD is already loud, an annual policy has no tenure question,
    and a policy whose base the client confirmed is the settled case."""
    if record.status not in models.MONEY_REQUIRED_STATUSES:
        return None
    policy = record.policy
    if not is_multi_year_policy(policy):
        return None
    base = confirmed_base(policy)
    if base == FULL_PREMIUM:
        return None
    # MY-1 (2026-10-14): a base divided by a confirmed term is settled too.
    if multi_year_base.confirmed_term(policy) is not None:
        return None
    return {
        'plan_type': policy.plan_type or '',
        'plan_sub_type': (policy.product_attributes or {}).get(
            'plan_sub_type', ''),
        'confirmed_base': base,
        # Authored HERE so the hold reason, any chip and any report word the
        # same fact once.
        'note': (
            'This is a MULTI-YEAR policy priced on its full net premium '
            '(%s). Finance\'s rule divides a multi-year premium by its '
            'term (D-40). Finance confirms the base on this record - the '
            'premium divided by its term, or the full premium - and the '
            'next calculation run prices it.'
            % (policy.net_premium if policy.net_premium is not None
               else 'premium missing')),
    }


def sweep(records):
    """Findings over an already-scoped iterable - the reporting projection of
    the SAME predicate, so a screen and the run site can never disagree."""
    rows = []
    for record in records:
        flag = flag_for(record)
        if flag is None:
            continue
        policy = record.policy
        rows.append({
            'record_id': record.id,
            'policy_no': policy.policy_no,
            'partner': policy.partner.name,
            'insurer': policy.insurer,
            'plan_type': flag['plan_type'],
            'rate_used': record.rate_used,
            'net_payable': record.net_payable,
            'note': flag['note'],
        })
    rows.sort(key=lambda r: (r['partner'], r['policy_no']))
    return {'rows': rows, 'totals': {'policies': len(rows)}}
