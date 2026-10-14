"""PREM-FIX-1 (s107 follow-on 46): correcting the PRICING BASE of a
consolidated policy - the route the platform did not have.

WHY IT EXISTS. Everything the platform prices on comes from the front
door, and the front door is one-way by design: `consolidate_batch` CREATES
a Policy and never updates one, `PolicyAdmin` is read-only, no API writes a
policy, and a corrected re-upload of the same identity is HELD as an
identity conflict rather than silently overwriting what is stored. That is
right for a book: what arrived is what arrived. But it left one shape with
no exit - a stored premium that is WRONG. The s107 follow-on 45 refuter
round found it as a trap under the new twin-premium hold: when a policy
number arrives under two partners with two premiums and the OTHER copy is
the right one, this copy's premium has to move, and nothing could move it.

WHAT THIS IS. The narrowest possible write: the two fields the engine
prices ON - `net_premium` (every product's base) and `od_amount` (the
motor OD basis, D-03) - corrected on ONE policy, with a reason, audited
before and after, and stamped on the policy. Nothing else is touchable
here: the identity (insurer, number, date, customer) is what de-duplication
is built on, and moving it is a different act.

THE RECORD IS HELD, NOT LEFT. Correcting the base makes any computed
figure on that policy STALE - it was derived from the old premium, and a
CALCULATED or RECONCILED record is payable on every screen and document
until a run recomputes it. So the correction puts the record on HOLD with
a reason naming the change: a HOLD carries NULL money, pays nothing, and
is recomputed by the next calculation run. The correction never computes
anything itself (seam (a) is not crossed - no formula, rate or basis is
touched, only the input the client sent us wrongly).

WHAT IT REFUSES, before writing anything. The second refuter round
(s107 follow-on 46) found the first version refusing three states by hand
and naming exits that did not exist - the very FM-13 shape it was written
to close. So the refusal is no longer a hand-written list: it is
`calc_runs.classify`, the run's OWN predicate for "will this record be
recomputed". If the run would SKIP the record, the correction is refused,
because the platform would then carry a policy whose base and whose stored
figures disagree with nothing to reconcile them. Each refusal states the
truth about that state, including where no route exists:
  - APPROVED / REJECTED: terminal by design (D-10) - nothing un-approves a
    record and the run skips it. Refused, and said plainly.
  - in the approval chain: SEND BACK until it leaves the chain at the first
    step (D-10) returns it to the run; then correct.
  - in a payout batch: the figure is footed. Withdrawing a STAGED batch is
    a status act that does NOT unlink members, so there is no unlink route
    today - refused, and the gap is on the backlog, not hidden here.
  - reconciliation VERIFIED (a MATCHED item, or a released hold): the run
    protects those figures for good, so a corrected base would never reach
    them. Refused.
  - a NON-PAYABLE partner's policy: allowed. Nothing is ever computed for
    it, so nothing can go stale (in-house rows, D-04).
"""
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation

from django.db import transaction

from core import calc_runs, models, normalize, policy_facts

# The fields the engine prices ON. Grow this list only for another field a
# rate or a basis is computed from - never for a descriptive one.
CORRECTABLE = ('net_premium', 'od_amount')
AUDIT_ACTION = 'policy_premium_corrected'
# PREM-FIX-SCREEN (2026-10-14): the money tier corrects a base on the payout
# drawer too - the same act as scripts/correct_policy_premium.py.
CORRECT_ROLES = (models.Role.FINANCE, models.Role.ADMIN)
HOLD_PREFIX = 'BASE CORRECTED (PREM-FIX-1, 2026-09-07). '

# What each of the run's skip reasons means for a correction. The KEYS are
# calc_runs' own constants: a reason the run grows and this map does not
# know is refused with a generic sentence rather than waved through.
_REFUSALS = {
    calc_runs.SKIP_APPROVED: (
        'record %(pk)s is APPROVED. Approvals are terminal by design (D-10): '
        'nothing un-approves a record, and the calculation run skips it - so a '
        'corrected base would never reach its figures, and the policy and the '
        'record would disagree for good. Refused. Correct the base BEFORE '
        'sign-off; money already paid on a wrong figure is a Recovery (D-61).'),
    calc_runs.SKIP_REJECTED: (
        'record %(pk)s is REJECTED - terminal, skipped by the run, and it '
        'carries no payable figure. Refused: a correction would never reach '
        'it. The policy prices again only through a fresh record.'),
    calc_runs.SKIP_IN_CHAIN: (
        'record %(pk)s is in the approval chain at %(step)s: correcting the '
        'base under a figure someone is signing would leave the two '
        'disagreeing. SEND BACK until it leaves the chain at the first step '
        '(D-10 - it returns to the calculation run), then correct.'),
    calc_runs.SKIP_BATCHED: (
        'record %(pk)s is in payout batch %(batch)s: its figure has been '
        'footed into a package, and the run skips it. Refused rather than '
        'left disagreeing. Withdrawing a STAGED batch is a STATUS act that '
        'does NOT unlink its members: take the record out of the payout '
        'first ("Take out of payout" on the record, once the payout is back '
        'to Generated), then correct.'),
    calc_runs.SKIP_RECON_VERIFIED: (
        'record %(pk)s carries a VERIFIED reconciliation (a MATCHED item, or '
        'a hold a human released). The run protects those figures for good '
        'and never recomputes them, so a corrected base would never reach '
        'them. Refused. If the insurer statement is what is right, the '
        'premium question belongs there, not here.'),
}


def _amount(field, value):
    try:
        amount = Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        raise ValueError('%s %r is not an amount.' % (field, value))
    if not amount.is_finite():
        raise ValueError('%s %r is not a finite amount.' % (field, value))
    if amount < 0:
        raise ValueError(
            '%s cannot be negative (%s). A negative base is not a correction; '
            'nothing written.' % (field, amount))
    # STORED money: the blessed mode (D-06 / D-1), the same one the front
    # door writes with (ingestion._store_money). A bare quantize here would
    # round half-even and the audit gate says so - correctly.
    return amount.quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)


def can_correct(user):
    """True when `user` may correct a policy's base on the screen."""
    return bool(user is not None and getattr(user, 'is_active', False)
                and getattr(user, 'role', None) in CORRECT_ROLES)


def outlook(record, user):
    """The drawer's payload: whether this user may correct the record's
    policy base, why not right now (blocked_reason, None when it may), and
    the two figures as stored. Role-locked: absent outside the money tier."""
    if not can_correct(user):
        return {'can_correct': False, 'blocked': None,
                'net_premium': None, 'od_amount': None}
    policy = record.policy
    return {'can_correct': True,
            'blocked': blocked_reason(policy),
            'net_premium': (str(policy.net_premium)
                            if policy.net_premium is not None else None),
            'od_amount': (str(policy.od_amount)
                          if policy.od_amount is not None else None)}


def blocked_reason(policy):
    """Why this policy's base may not be corrected right now, or None.

    Derived from `calc_runs.classify` - the run's own answer to "will this
    record be recomputed" - so this can never drift from the run's skip
    set. A record the run would skip must not have its base moved: its
    stored figures would stay on the old premium with nothing to reconcile
    them (the s107 follow-on 46 refuter round's find). A NON-PAYABLE
    partner's policy is the one skip that is safe: nothing is ever computed
    for it."""
    record = getattr(policy, 'commission_record', None)
    if record is None or record.pk is None:
        return None
    reason, _stale = calc_runs.classify(policy)
    if reason is None or reason == calc_runs.SKIP_NON_PAYABLE:
        return None
    template = _REFUSALS.get(reason)
    if template is None:
        return ('the calculation run would SKIP record %s (%r), so a '
                'corrected base would never reach its figures. Refused.'
                % (record.pk, reason))
    return template % {'pk': record.pk, 'step': record.current_step,
                       'batch': record.payout_batch_id}


def _hold_stale_record(record, summary):
    """Put a record whose base just moved on HOLD, with the change named.

    Its stored figures were derived from the OLD premium: until the next
    run recomputes them they must not be payable anywhere, and a HOLD is
    how this platform says that (NULL money + a reason, the shape every
    run-site guard uses). `applied_rules` is KEPT so the cell that produced
    the old figure is still named for whoever triages."""
    record.status = models.CommissionStatus.HOLD
    record.hold_reason = (
        HOLD_PREFIX + '%s. The figures on this record were computed on the '
        'old base and are not payable until the next calculation run for its '
        'cycle recomputes them.' % summary)[:500]
    record.rate_used = None
    record.gross_referral = None
    record.gst_amount = None
    record.final_referral = None
    record.tds_pct = None
    record.tds_amount = None
    record.net_payable = None
    record.save(update_fields=[
        'status', 'hold_reason', 'rate_used', 'gross_referral', 'gst_amount',
        'final_referral', 'tds_pct', 'tds_amount', 'net_payable',
        'updated_at'])


@transaction.atomic
def correct_premium(policy, changes, reason, actor):
    """Correct `policy`'s pricing base, audited. `changes` is a {field: value}
    dict over CORRECTABLE. Every violation is a LOUD ValueError BEFORE
    anything is written. Returns {'changed': {field: {'from','to'}},
    'record_held': bool, 'record_note': str or None}."""
    if not reason or not str(reason).strip():
        raise ValueError('a correction states its REASON (what the client '
                         'sent, what is right, who said so); nothing written.')
    if actor is None:
        raise ValueError('a correction names its actor - the audit row '
                         'carries who did it; nothing written.')
    if not changes or not isinstance(changes, dict):
        raise ValueError('Nothing to correct - supply at least one of: %s.'
                         % ', '.join(CORRECTABLE))
    unknown = [f for f in changes if f not in CORRECTABLE]
    if unknown:
        raise ValueError(
            'Not correctable through this route: %s. The correctable fields '
            'are the ones the engine prices ON: %s. The identity fields '
            '(insurer, policy number, issue date, customer) are what '
            'de-duplication is built on - moving one is a different act.'
            % (', '.join(sorted(unknown)), ', '.join(CORRECTABLE)))

    # Validate everything before touching the instance.
    wanted = {f: _amount(f, v) for f, v in changes.items()}
    changed = {f: {'from': getattr(policy, f), 'to': v}
               for f, v in wanted.items() if getattr(policy, f) != v}
    if not changed:
        raise ValueError('Nothing to correct - every figure already holds the '
                         'value given; no audit row written.')

    blocked = blocked_reason(policy)
    if blocked:
        raise ValueError('REFUSED: %s' % blocked)

    # The identity must NOT move: the premium is not part of it. Re-derived
    # from the CORRECTED values and compared before anything is written - a
    # belt, not an assumption (the first version compared a key the write
    # could not have changed, which is no check at all).
    before_key = policy.dedup_key
    for field, change in changed.items():
        setattr(policy, field, change['to'])
    would_be = normalize.policy_dedup_key(
        policy.insurer, policy.policy_no, policy.issue_date,
        policy.customer_name)
    if would_be != before_key:
        raise ValueError(
            'ABORT: correcting the base would move the policy IDENTITY (%r -> '
            '%r). The de-duplication rule now includes a corrected field; this '
            'act must be re-thought before it is used again. Nothing written.'
            % (before_key, would_be))

    before = {f: str(c['from']) if c['from'] is not None else None
              for f, c in changed.items()}
    after = {f: str(c['to']) for f, c in changed.items()}
    summary = '; '.join('%s %s -> %s' % (f, before[f], after[f])
                        for f in sorted(changed))
    policy.save(update_fields=list(changed) + ['updated_at'])

    record = getattr(policy, 'commission_record', None)
    held = record is not None and record.pk is not None
    if held:
        _hold_stale_record(record, summary)

    models.AuditLog.objects.create(
        actor=actor, action=AUDIT_ACTION,
        entity_type='Policy', entity_id=str(policy.pk),
        before_values={'fields': before, 'policy_no': policy.policy_no},
        after_values={'fields': after, 'policy_no': policy.policy_no,
                      'reason': str(reason).strip(),
                      'record_held': record.pk if held else None})
    # Stamped on the policy too, so the correction travels with the row.
    # (What a READER sees is the record's hold reason, which names the same
    # change verbatim on every screen that renders a hold; this stamp is the
    # policy-side provenance beside the audit row.)
    policy_facts.confirm(policy, policy_facts.PREMIUM_CORRECTED,
                         summary + ' | ' + str(reason).strip(), actor=actor)

    note = None
    if held:
        note = ('record %s is now HELD on the corrected base: its old figures '
                'are gone and nothing pays on it until the next calculation '
                'run for its cycle recomputes it.' % record.pk)
    return {'changed': changed, 'record_held': held, 'record_note': note}
