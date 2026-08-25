"""s101: the audited write path for a RateRule, and the ONE reading of
"this record was priced by a rule, not by a grid cell".

WHY A SERVICE. RateRule rows are versioned CONFIG (design 2.7): a
cross-cutting override ABOVE the base grid. Until s101 nothing outside the
grid loader's lint touched them, so there was no audited way to add one -
the first real rule (D-26 amended: a SAAS partner's portability case pays 5%,
Pooja 2026-08-25) would otherwise have been a bare ORM create inside an act
script with no AuditLog row and no refusal for a duplicate. This module is
that write path. It computes no money (seam (a) untouched): the resolver
reads the row; the engine prices whatever the resolver returns.

WHY A FLAG. A terminal RateRule (FORCE_RATE / FORCE_NIL / FORCE_HOLD) REPLACES
the grid's answer. The record then carries a rate no cell explains, and an
approver looking at "5.0000" sees nothing that says WHY - which is exactly the
review Pooja asked for ("there should be a review of these cases before we
create a final payout on Concord"). flag_for reads the stored applied_rules
provenance and returns the rule's own code + reason so the payout row, the
drawer and the approval pane can show it verbatim (the zero_sweep.flag_for
pattern: ONE predicate, never a second copy per surface). It reclassifies
nothing and blocks nothing - the approval chain is the review.
"""
from decimal import Decimal

from django.db import transaction

from core import models

AUDIT_ACTION = 'RATE_RULE_CREATED'


@transaction.atomic
def create_rule(product, code, priority, condition, outcome_type,
                outcome_value, effective_month, reason, actor=None, note='',
                required_inputs=None):
    """Create ONE versioned, audited RateRule. Refuses LOUDLY on a live
    duplicate of (product, code, effective_month), a blank reason, or an
    outcome/value shape the model's own CheckConstraints would reject (so the
    refusal names the problem instead of an IntegrityError doing it)."""
    code = (code or '').strip()
    if not code:
        raise ValueError('A rule code is required.')
    reason = (reason or '').strip()
    if not reason:
        raise ValueError(
            'A rule needs a human-readable reason - it is what the hold / '
            'provenance shows, and an unexplained override is exactly the '
            'thing this platform refuses to carry.')
    models.require_first_of_month(effective_month, 'RateRule')
    if outcome_type not in models.RateRuleOutcome.values:
        raise ValueError('Unknown outcome_type %r.' % outcome_type)
    terminal = outcome_type in models.TERMINAL_RULE_OUTCOMES
    if outcome_type in (models.RateRuleOutcome.FORCE_HOLD,
                        models.RateRuleOutcome.FORCE_NIL):
        if outcome_value is not None:
            raise ValueError('%s carries no outcome_value.' % outcome_type)
    else:
        if outcome_value is None:
            raise ValueError('%s needs an outcome_value.' % outcome_type)
        outcome_value = Decimal(str(outcome_value))
        if (outcome_type == models.RateRuleOutcome.FORCE_RATE
                and outcome_value < 0):
            raise ValueError('A FORCE_RATE must be >= 0.')
    live = models.RateRule.objects.filter(
        product=product, code=code, effective_month=effective_month,
        is_archived=False).first()
    if live is not None:
        raise ValueError(
            'RateRule %s.%s@%s already exists (id %s) - a rule version is '
            'never silently replaced; archive it and insert deliberately.'
            % (product, code, effective_month, live.pk))
    rule = models.RateRule.objects.create(
        product=product, code=code, priority=int(priority),
        condition=dict(condition or {}),
        required_inputs=list(required_inputs or []),
        outcome_type=outcome_type, outcome_value=outcome_value,
        is_terminal=terminal, reason=reason[:500],
        effective_month=effective_month)
    models.AuditLog.objects.create(
        actor=actor, action=AUDIT_ACTION,
        entity_type='RateRule', entity_id=str(rule.pk),
        before_values=None,
        after_values={'product': str(product), 'code': code,
                      'priority': int(priority),
                      'condition': dict(condition or {}),
                      'required_inputs': list(required_inputs or []),
                      'outcome_type': str(outcome_type),
                      'outcome_value': (str(outcome_value)
                                        if outcome_value is not None
                                        else None),
                      'effective_month': effective_month.isoformat(),
                      'reason': reason[:500], 'note': (note or '')[:200]})
    return rule


def terminal_rule_applied(record):
    """The terminal-rule provenance entry stored on the record, or None.
    Read off `applied_rules['rules']` - never re-derived."""
    applied = record.applied_rules or {}
    for entry in applied.get('rules') or []:
        if entry.get('role') == 'terminal':
            return entry
    return None


def flag_for(record):
    """None when no terminal rule priced this record, else the verdict the
    payout row / drawer / approval pane show verbatim. Only records asserting
    a payable figure are flagged - a HOLD is already loud."""
    if record.status not in models.MONEY_REQUIRED_STATUSES:
        return None
    entry = terminal_rule_applied(record)
    if entry is None:
        return None
    rule = models.RateRule.objects.filter(pk=entry.get('id')).first()
    reason = rule.reason if rule is not None else ''
    outcome = str(entry.get('outcome') or '')
    value = entry.get('value')
    if outcome == models.RateRuleOutcome.FORCE_RATE:
        what = 'priced at %s%% by rule' % value
    elif outcome == models.RateRuleOutcome.FORCE_NIL:
        what = 'pays NIL by rule'
    else:
        what = 'decided by rule'
    return {
        'code': entry.get('code') or '',
        'outcome': outcome,
        'value': value,
        'reason': reason,
        'note': ('This record is %s %s, not by a grid cell. %s Review it '
                 'before the final payout.'
                 % (what, entry.get('code') or '',
                    ('Rule: %s' % reason) if reason
                    else 'The rule carries no reason on record.')),
    }
