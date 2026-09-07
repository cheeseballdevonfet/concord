"""W-1 (BUILDABLE-NOW sprint) - the ZERO-PAYOUT SWEEP.

THE ONE FAILURE SHAPE THAT IS NOT LOUD. Everything else the platform can get
wrong routes to HOLD: an unresolved rate, an ambiguous motor basis, a
reconciliation mismatch. Each one carries NULL money, a reason, and a red
chip on every screen. A resolved rate of ZERO does none of that. It produces
status CALCULATED, a complete and internally consistent money set, no hold
reason - a record that LOOKS FINISHED and pays nothing. It is the only shape
that violates NO SILENT WRONG PAYOUT without tripping anything.

It is not hypothetical. The June test pass found a Care portability cell
resolving to an explicit 0.0000 where the client actually pays 10%.

WHAT THIS MODULE IS. A read-only projection over records the engine has
ALREADY computed: it groups and reports, it recomputes nothing, and engine.py
is deliberately not imported (seam (a) untouched). It is surfaced three ways
off ONE service - the seventh Reports & MIS entry (so the screen and the
.xlsx export come from machinery that already exists), the
`manage.py zero_sweep` command, and this function for any future caller.

WHAT COUNTS AS A FINDING. Every record ASSERTING A PAYABLE FIGURE - that is
models.MONEY_REQUIRED_STATUSES, the same single source the DB money
constraint uses, so an already-APPROVED zero is swept too (it is worse, not
out of scope) - where the policy carries a positive net premium and the
payout is nothing. A HOLD is NOT a finding: it is already loud, and
duplicating the hold list here would bury the silent rows this exists for.

EXPLAINED vs UNEXPLAINED. One zero is deliberate: a code-change first-year
renewal pays NIL for any product (finance C6 / GAP-S1h), which the engine
writes as an EXPLICIT NIL carrying FORCE_NIL provenance. Those rows are
still listed - finance confirms every zero, that is the whole gate - but
they are marked so the unexplained ones are triaged first.

TOTALS are summed in PYTHON over the per-row Decimals (GAP-S1d / OQ-12b),
never a database Sum().
"""
from decimal import Decimal

from core import models, payouts

ZERO = Decimal('0')

# The engine's explicit-NIL marker (engine.py step 7: a CODE_CHANGE
# transaction forces rate 0 with this provenance). Read as DATA off the
# stored applied_rules snapshot - this module never calls the engine.
FORCE_NIL = 'FORCE_NIL'


def _is_zero(value):
    return value is not None and value == ZERO


def _explained(record):
    """(explained, provenance) for a zero-payout record.

    EXPLAINED means the engine recorded WHY it paid nothing. Today there is
    exactly one such rule; a future deliberate-NIL rule joins this function,
    never a caller's copy of it."""
    applied = record.applied_rules or {}
    gate = applied.get('transaction_gate') or {}
    if gate.get('outcome') == FORCE_NIL:
        return True, ('%s: %s (%s)'
                      % (FORCE_NIL,
                         gate.get('authority') or 'no authority recorded',
                         gate.get('transaction_type') or 'transaction type '
                                                         'not recorded'))
    # s101: a TERMINAL RateRule (FORCE_NIL, or FORCE_RATE at 0) that priced
    # the record is the second deliberate zero - the rule row carries the
    # reason finance gave. Read off the stored provenance, never re-derived.
    # s107 follow-on 45 (refuter): a FORCE_RATE rule explains a zero only
    # when the rate it forces IS zero. A flat 10% rule explains the RATE,
    # not paying nothing - on a zero premium it would have made every
    # zero-base record 'explained' and silent.
    rule = _terminal_rule(applied)
    if rule is not None and (rule.get('outcome') == FORCE_NIL
                             or (rule.get('outcome') == 'FORCE_RATE'
                                 and _is_nil_value(rule.get('value')))):
        return True, ('RateRule %s: %s -> %s'
                      % (rule.get('code') or '?', rule.get('outcome'),
                         rule.get('value') if rule.get('value') is not None
                         else 'NIL'))
    return False, _unexplained_provenance(record, applied)


def _is_nil_value(value):
    """A forced rate that is zero, read off the stored provenance string."""
    if value is None:
        return False
    try:
        return Decimal(str(value)) == ZERO
    except (ArithmeticError, ValueError):
        return False


def explained_for(record):
    """s107 follow-on 45: the ONE reading of 'the engine recorded WHY this
    pays nothing', exposed for the zero-premium guard - (explained,
    provenance), exactly what the sweep itself applies. A second copy of the
    rule in another module would be the real defect."""
    return _explained(record)


def _terminal_rule(applied):
    for entry in applied.get('rules') or []:
        if entry.get('role') == 'terminal':
            return entry
    return None


def _unexplained_provenance(record, applied):
    """Where the zero came from, in the operator's words - so the person
    triaging knows WHICH grid cell to look at rather than which policy."""
    cell = applied.get('cell') or {}
    if cell:
        version = applied.get('version') or {}
        return ('Grid cell #%s (%s) resolved rate %s%s'
                % (cell.get('id', '?'),
                   cell.get('signature') or 'no signature recorded',
                   cell.get('rate', '?'),
                   ', version effective %s' % version['effective_month']
                   if version.get('effective_month') else ''))
    # s101: an AGREED candidate reading has no single cell - the resolver
    # priced the record because every candidate row said the same thing.
    # Name the rows and the rate; never fall through to "no provenance".
    agreed = applied.get('membership_candidates') or {}
    if agreed:
        parts = []
        for dim_name, info in sorted(agreed.items()):
            readings = info.get('readings') or {}
            parts.append('%s could be any of %s; every reading resolved '
                         'rate %s' % (dim_name,
                                      ', '.join(sorted(readings)),
                                      info.get('agreed_rate', '?')))
        version = applied.get('version') or {}
        return ('Agreed candidate readings (%s)%s'
                % ('; '.join(parts),
                   ', version effective %s' % version['effective_month']
                   if version.get('effective_month') else ''))
    rule = _terminal_rule(applied)
    if rule is not None:
        return ('RateRule %s (%s %s) replaced the grid cell'
                % (rule.get('code') or '?', rule.get('outcome'),
                   rule.get('value')))
    if record.rate_grid_id is not None:
        return 'Legacy rate-grid row #%s' % record.rate_grid_id
    return ('No rate provenance recorded on this record - it predates the '
            'D2 resolver or was written by hand.')


def _kind(record):
    """WHICH figure is zero. A zero RATE is the dangerous one (a grid cell
    says pay nothing); a zero GROSS under a non-zero rate is arithmetic on a
    tiny premium; a zero NET under a non-zero gross means the deductions ate
    it. They are different investigations, so they are not merged."""
    if _is_zero(record.rate_used):
        return 'zero_rate', 'Rate is zero'
    if _is_zero(record.gross_referral):
        return 'zero_gross', 'Rate is non-zero but gross rounds to zero'
    return 'zero_net', 'Gross is non-zero but nothing is payable'


def _is_finding(record):
    """A record asserting a payable figure, on a positive premium, that pays
    nothing. Money fields are NOT NULL for these statuses (the GAP-S1c
    constraint), but the check stays None-safe rather than trusting it."""
    if record.status not in models.MONEY_REQUIRED_STATUSES:
        return False
    premium = record.policy.net_premium
    if premium is None or premium <= ZERO:
        return False
    return (_is_zero(record.rate_used)
            or _is_zero(record.gross_referral)
            or _is_zero(record.net_payable))


def flag_for(record):
    """s92: the ONE-RECORD projection of this module - None when the record
    is not a zero-payout finding, else the same verdict `sweep` reports.

    WHY IT EXISTS. Everything above was already correct and already surfaced -
    on a REPORT. AUD-B4-001's actual sting is the last clause of its own
    sentence: "the only surfacing mechanism is a report nobody must open".
    The July run made that concrete - three Portability rows priced at
    Rs 0.00 on Rs 94,409 of premium, sitting in the payout list as ordinary
    CALCULATED rows with an empty hold reason, indistinguishable from a row
    that paid properly.

    So this is deliberately NOT new logic. It is the SAME predicate, the SAME
    explained/unexplained rule and the SAME provenance string, exposed
    per-record so the warning can travel to where the decision is actually
    made (the payout row, the drawer, and the approval queue) instead of
    waiting on a screen someone has to think to visit. A second copy of the
    rule would be the real defect - the sweep and the row chip must never be
    able to disagree about what a zero is.

    It RECLASSIFIES NOTHING: display_status, the money and the record status
    are untouched, so no total moves and no filter changes meaning. It only
    makes a silent row visible."""
    if not _is_finding(record):
        return None
    explained, provenance = _explained(record)
    kind, kind_label = _kind(record)
    return {
        'kind': kind,
        'kind_label': kind_label,
        'explained': explained,
        'provenance': provenance,
        # The sentence the UI shows verbatim. Authored HERE so the chip, the
        # drawer and the approval pane cannot word the same fact three ways.
        'note': (
            '%s and this policy pays nothing on a premium of %s. %s'
            % (kind_label, record.policy.net_premium,
               ('The engine recorded WHY: %s. Confirm it still applies.'
                % provenance) if explained else
               ('NO rule explains it - %s. A zero rate raises no hold and '
                'looks identical to a completed row, so confirm it with '
                'finance BEFORE approving.' % provenance))),
    }


def sweep(records):
    """The findings over an already-scoped iterable of CommissionRecords.

    Takes records rather than a cycle so the Reports screen can pass its
    partner/insurer/product-filtered scope and the command can pass the whole
    cycle, off ONE body - the two can never disagree about what a zero is."""
    rows = []
    for record in records:
        if not _is_finding(record):
            continue
        policy = record.policy
        explained, provenance = _explained(record)
        kind, kind_label = _kind(record)
        rows.append({
            'record_id': record.id,
            'policy_no': policy.policy_no,
            'partner': policy.partner.name,
            'insurer': policy.insurer,
            'product': policy.product,
            'product_label': models.ProductLine(policy.product).label,
            'status': record.status,
            'net_premium': policy.net_premium,
            'rate_used': record.rate_used,
            'gross_referral': record.gross_referral,
            'net_payable': record.net_payable,
            'kind': kind,
            'kind_label': kind_label,
            'explained': explained,
            'provenance': provenance,
        })

    rows.sort(key=lambda r: (r['explained'], r['partner'], r['policy_no']))
    unexplained = [r for r in rows if not r['explained']]
    return {
        'rows': rows,
        'totals': {
            'policies': len(rows),
            'unexplained': len(unexplained),
            'explained': len(rows) - len(unexplained),
            # Premium AT RISK: what the book earned nothing on. Summed in
            # Python from the per-row Decimals, never a DB Sum().
            'net_premium': sum((r['net_premium'] for r in rows), ZERO),
            'net_premium_unexplained': sum(
                (r['net_premium'] for r in unexplained), ZERO),
        },
    }


def sweep_cycle(cycle_month):
    """The findings over a whole cycle's Master Payout scope
    (payouts.scope_for_cycle - the SINGLE source of what is on the sheet)."""
    return sweep(payouts.scope_for_cycle(cycle_month))
