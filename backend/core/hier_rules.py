"""HIER-1 slice 3: split rules - how a partner's commission divides by level.

A rule is a dated, numbered VERSION: level 0 is the partner itself, every
other line is a team level, and the shares add up to exactly 100 or the
rule cannot be submitted. Each share is a percentage of the partner's
commission before GST and TDS (D-92).

Scope. A partner on the GENERIC model has one partner-wide rule. A partner
on the XLNC model may have a rule per insurer + product; a partner-wide rule
is used for a policy only when no insurer + product rule covers it, and only
because someone wrote that partner-wide rule (BR-003).

Maker-checker (G4). The partner's own login or BeyondSure Operations / Admin
writes and submits; a BeyondSure Admin who neither wrote nor submitted it
approves. An approved rule is never edited: a change is a new version, and a
newer approved version with the same scope and start date replaces the old.

Every step is audited.
"""
import datetime
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from core import hier_team, models

HUNDRED = Decimal('100')
MAX_RULE_LEVEL = hier_team.MAX_LEVEL

RULE_DRAFTED = 'hier_rule_drafted'
RULE_EDITED = 'hier_rule_edited'
RULE_SUBMITTED = 'hier_rule_submitted'
RULE_APPROVED = 'hier_rule_approved'
RULE_REJECTED = 'hier_rule_rejected'
RULE_DISCARDED = 'hier_rule_discarded'


class RuleError(ValueError):
    """A rule change that breaks a rule. The message is shown to the user."""


def can_approve(user):
    return hier_team.can_admin(user)


def _require_manage(user, partner):
    if not hier_team.may_manage(user, partner):
        raise PermissionError(
            'Only BeyondSure Operations or Admin, or the partner\'s own '
            'login, may write this partner\'s split rules.')


# ---------------------------------------------------------------- cleaning

def _clean_lines(lines):
    """[(level, Decimal pct)] sorted by level. Shape only - the total is
    checked when the rule is submitted, so a draft may be saved part-done."""
    if not isinstance(lines, (list, tuple)) or not lines:
        raise RuleError('A rule needs at least the partner\'s own line '
                        '(level 0).')
    seen = {}
    for item in lines:
        if not isinstance(item, dict):
            raise RuleError('Each line needs a level and a share.')
        level = item.get('level')
        if isinstance(level, bool) or not isinstance(level, int):
            raise RuleError('A level must be a whole number.')
        if level < 0 or level > MAX_RULE_LEVEL:
            raise RuleError('A level must be between 0 and %d.'
                            % MAX_RULE_LEVEL)
        if level in seen:
            raise RuleError('Level %d is listed twice.' % level)
        try:
            pct = Decimal(str(item.get('share_pct')))
        except Exception:
            raise RuleError('The share for level %d is not a number.' % level)
        if not pct.is_finite() or pct < 0 or pct > HUNDRED:
            raise RuleError('The share for level %d must be between 0 and '
                            '100.' % level)
        if pct != pct.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP):
            raise RuleError('The share for level %d takes at most four '
                            'decimals.' % level)
        seen[level] = pct.quantize(Decimal('0.0001'), rounding=ROUND_HALF_UP)
    if 0 not in seen:
        raise RuleError('The partner\'s own line (level 0) is missing. '
                        'Enter 0 if the partner keeps nothing.')
    return sorted(seen.items())


def _clean_scope(partner, insurer_id, product):
    """(insurer or None, product or '') allowed by the partner's model."""
    setup = hier_team.get_setup(partner)
    if setup is None:
        raise RuleError('This partner has no split model yet. A BeyondSure '
                        'Admin assigns it first.')
    product = str(product or '').strip().upper()
    if insurer_id in ('', None) and not product:
        return None, ''
    if setup.split_model != models.SplitModel.XLNC:
        raise RuleError('This partner uses one rule for all its business. '
                        'A rule per insurer and product needs the "per '
                        'insurer and product" model.')
    if insurer_id in ('', None) or not product:
        raise RuleError('Pick both an insurer and a product, or neither.')
    if product not in models.ProductLine.values:
        raise RuleError('Unknown product %r.' % product)
    insurer = models.Insurer.objects.filter(pk=insurer_id).first()
    if insurer is None:
        raise RuleError('No such insurer.')
    return insurer, product


def _clean_unfilled(value):
    if value not in models.SplitUnfilledTo.values:
        raise RuleError(
            'Say who gets a level\'s share when nobody in the seller\'s '
            'line sits at that level: the partner, or the seller.')
    return value


def _clean_day(value):
    try:
        return hier_team._clean_day(value, 'The start date')
    except hier_team.TeamError as exc:
        raise RuleError(str(exc))


def _scope_filter(partner, insurer, product):
    qs = models.SplitRule.objects.filter(partner=partner, product=product)
    return (qs.filter(insurer__isnull=True) if insurer is None
            else qs.filter(insurer=insurer))


def rule_dict(rule, with_lines=True):
    out = {
        'id': rule.pk,
        'partner_id': rule.partner_id,
        'insurer_id': rule.insurer_id,
        'insurer': rule.insurer.canonical_name if rule.insurer_id else None,
        'product': rule.product or None,
        'product_label': (models.ProductLine(rule.product).label
                          if rule.product else None),
        'scope_label': ('%s - %s' % (rule.insurer.canonical_name,
                                     models.ProductLine(rule.product).label)
                        if rule.insurer_id else 'All business'),
        'effective_from': rule.effective_from.isoformat(),
        'version_no': rule.version_no,
        'status': rule.status,
        'status_label': models.SplitRuleStatus(rule.status).label,
        'unfilled_to': rule.unfilled_to,
        'unfilled_to_label': models.SplitUnfilledTo(rule.unfilled_to).label,
        'note': rule.note,
        'created_by': _who(rule.created_by),
        'created_by_id': rule.created_by_id,
        'created_at': rule.created_at.isoformat(),
        'submitted_by': _who(rule.submitted_by),
        'submitted_by_id': rule.submitted_by_id,
        'submitted_at': (rule.submitted_at.isoformat()
                         if rule.submitted_at else None),
        'decided_by': _who(rule.decided_by),
        'decided_at': (rule.decided_at.isoformat()
                       if rule.decided_at else None),
        'decision_note': rule.decision_note,
    }
    if with_lines:
        lines = [{'level': ln.level, 'share_pct': str(ln.share_pct)}
                 for ln in rule.lines.all()]
        out['lines'] = lines
        out['total_pct'] = str(sum((Decimal(ln['share_pct']) for ln in lines),
                                   Decimal('0')))
    return out


def _who(user):
    if user is None:
        return None
    return user.get_full_name() or user.username


def _audit_lines(rule):
    return {str(ln.level): str(ln.share_pct) for ln in rule.lines.all()}


def _audit_dict(rule):
    return {'partner': rule.partner.name,
            'scope': ('%s / %s' % (rule.insurer.canonical_name, rule.product)
                      if rule.insurer_id else 'ALL'),
            'effective_from': rule.effective_from.isoformat(),
            'version_no': rule.version_no, 'status': rule.status,
            'unfilled_to': rule.unfilled_to, 'lines': _audit_lines(rule)}


# ---------------------------------------------------------------- writing

@transaction.atomic
def create_draft(partner, actor, effective_from, lines, unfilled_to,
                 insurer_id=None, product='', note=''):
    _require_manage(actor, partner)
    insurer, product = _clean_scope(partner, insurer_id, product)
    day = _clean_day(effective_from)
    cleaned = _clean_lines(lines)
    unfilled = _clean_unfilled(unfilled_to)
    models.Partner.objects.select_for_update().filter(pk=partner.pk).first()
    top = (_scope_filter(partner, insurer, product)
           .aggregate(top=Max('version_no'))['top'] or 0)
    rule = models.SplitRule.objects.create(
        partner=partner, insurer=insurer, product=product,
        effective_from=day, version_no=top + 1,
        status=models.SplitRuleStatus.DRAFT, unfilled_to=unfilled,
        note=' '.join(str(note or '').split())[:500], created_by=actor)
    models.SplitRuleLine.objects.bulk_create([
        models.SplitRuleLine(rule=rule, level=level, share_pct=pct)
        for level, pct in cleaned])
    models.AuditLog.objects.create(
        actor=actor, action=RULE_DRAFTED, entity_type='SplitRule',
        entity_id=str(rule.pk), before_values=None,
        after_values=_audit_dict(rule))
    return rule


def _locked(rule_id):
    rule = (models.SplitRule.objects.select_for_update()
            .select_related('partner', 'insurer').filter(pk=rule_id).first())
    if rule is None:
        raise KeyError(rule_id)
    return rule


@transaction.atomic
def update_draft(rule_id, actor, effective_from=None, lines=None,
                 unfilled_to=None, note=None):
    rule = _locked(rule_id)
    _require_manage(actor, rule.partner)
    if rule.status not in (models.SplitRuleStatus.DRAFT,
                           models.SplitRuleStatus.REJECTED):
        raise RuleError('Only a draft can be edited. This rule is %s: '
                        'start a new version instead.'
                        % models.SplitRuleStatus(rule.status).label.lower())
    before = _audit_dict(rule)
    if effective_from is not None:
        rule.effective_from = _clean_day(effective_from)
    if unfilled_to is not None:
        rule.unfilled_to = _clean_unfilled(unfilled_to)
    if note is not None:
        rule.note = ' '.join(str(note).split())[:500]
    rule.status = models.SplitRuleStatus.DRAFT
    rule.save()
    if lines is not None:
        cleaned = _clean_lines(lines)
        rule.lines.all().delete()
        models.SplitRuleLine.objects.bulk_create([
            models.SplitRuleLine(rule=rule, level=level, share_pct=pct)
            for level, pct in cleaned])
    after = _audit_dict(rule)
    if after != before:
        models.AuditLog.objects.create(
            actor=actor, action=RULE_EDITED, entity_type='SplitRule',
            entity_id=str(rule.pk), before_values=before, after_values=after)
    return rule


@transaction.atomic
def submit(rule_id, actor):
    rule = _locked(rule_id)
    _require_manage(actor, rule.partner)
    if rule.status != models.SplitRuleStatus.DRAFT:
        raise RuleError('Only a draft can be sent for approval.')
    total = sum((ln.share_pct for ln in rule.lines.all()), Decimal('0'))
    if total != HUNDRED:
        raise RuleError(
            'The shares add up to %s, not 100. Every rupee of the '
            'commission must go to someone.' % _plain(total))
    before = _audit_dict(rule)
    rule.status = models.SplitRuleStatus.SUBMITTED
    rule.submitted_by = actor
    rule.submitted_at = timezone.now()
    rule.save()
    models.AuditLog.objects.create(
        actor=actor, action=RULE_SUBMITTED, entity_type='SplitRule',
        entity_id=str(rule.pk), before_values=before,
        after_values=_audit_dict(rule))
    return rule


def _plain(value):
    text = format(value.normalize(), 'f')
    return text if '.' not in text else text.rstrip('0').rstrip('.')


@transaction.atomic
def decide(rule_id, actor, approve, note=''):
    """Approve or reject a submitted rule. BeyondSure Admin only, and never
    the person who wrote or submitted it."""
    rule = _locked(rule_id)
    if not can_approve(actor):
        raise PermissionError(
            'Only a BeyondSure Admin approves a split rule.')
    if not isinstance(approve, bool):
        raise RuleError('approve must be true or false.')
    if rule.status != models.SplitRuleStatus.SUBMITTED:
        raise RuleError('This rule is not waiting for approval.')
    if actor.pk in (rule.created_by_id, rule.submitted_by_id):
        raise RuleError(
            'You wrote or submitted this rule. A different Admin approves '
            'it.')
    note = ' '.join(str(note or '').split())[:500]
    if not approve and len(note) < 3:
        raise RuleError('Say why the rule is rejected.')
    total = sum((ln.share_pct for ln in rule.lines.all()), Decimal('0'))
    if approve and total != HUNDRED:
        raise RuleError('The shares add up to %s, not 100.' % _plain(total))
    before = _audit_dict(rule)
    replaced = []
    if approve:
        same = (_scope_filter(rule.partner, rule.insurer, rule.product)
                .filter(status=models.SplitRuleStatus.APPROVED,
                        effective_from=rule.effective_from)
                .exclude(pk=rule.pk))
        for old in same:
            old.status = models.SplitRuleStatus.SUPERSEDED
            old.save(update_fields=['status'])
            replaced.append(old.version_no)
        rule.status = models.SplitRuleStatus.APPROVED
    else:
        rule.status = models.SplitRuleStatus.REJECTED
    rule.decided_by = actor
    rule.decided_at = timezone.now()
    rule.decision_note = note
    rule.save()
    after = _audit_dict(rule)
    if replaced:
        after['replaces_versions'] = replaced
    models.AuditLog.objects.create(
        actor=actor,
        action=RULE_APPROVED if approve else RULE_REJECTED,
        entity_type='SplitRule', entity_id=str(rule.pk),
        before_values=before, after_values=after)
    return rule


@transaction.atomic
def discard(rule_id, actor):
    """Throw away a draft or a rejected rule. Anything that was ever
    approved stays for the record."""
    rule = _locked(rule_id)
    _require_manage(actor, rule.partner)
    if rule.status not in (models.SplitRuleStatus.DRAFT,
                           models.SplitRuleStatus.REJECTED):
        raise RuleError('Only a draft or a rejected rule can be discarded.')
    before = _audit_dict(rule)
    pk = rule.pk
    rule.delete()
    models.AuditLog.objects.create(
        actor=actor, action=RULE_DISCARDED, entity_type='SplitRule',
        entity_id=str(pk), before_values=before, after_values=None)


def clone(rule_id, actor, effective_from=None, insurer_id=None, product=None):
    """A new draft with the same lines: a next version of the same scope,
    or a starting point for another insurer + product (OQ-14). The copy is
    its own rule from then on."""
    source = (models.SplitRule.objects.select_related('partner')
              .filter(pk=rule_id).first())
    if source is None:
        raise KeyError(rule_id)
    same_scope = insurer_id is None and product is None
    return create_draft(
        source.partner, actor,
        effective_from if effective_from is not None
        else source.effective_from,
        [{'level': ln.level, 'share_pct': str(ln.share_pct)}
         for ln in source.lines.all()],
        source.unfilled_to,
        insurer_id=source.insurer_id if same_scope else insurer_id,
        product=source.product if same_scope else product,
        note='Copied from version %d of %s.'
             % (source.version_no,
                ('%s / %s' % (source.insurer.canonical_name, source.product))
                if source.insurer_id else 'all business'))


# ---------------------------------------------------------------- reading

def starting_lines(partner):
    """What a first draft starts on: the partner's own share from the
    setup (D-93: 30). The team levels are left for the partner to fill -
    how the rest divides is theirs to say."""
    setup = hier_team.get_setup(partner)
    if setup is None:
        return []
    return [{'level': 0, 'share_pct': str(setup.default_partner_share_pct)}]


def list_rules(partner):
    rows = (models.SplitRule.objects.filter(partner=partner)
            .select_related('insurer', 'created_by', 'submitted_by',
                            'decided_by', 'partner')
            .prefetch_related('lines')
            .order_by('insurer__canonical_name', 'product', '-effective_from',
                      '-version_no'))
    return [rule_dict(r) for r in rows]


def waiting_for_approval():
    rows = (models.SplitRule.objects
            .filter(status=models.SplitRuleStatus.SUBMITTED)
            .select_related('insurer', 'created_by', 'submitted_by',
                            'decided_by', 'partner')
            .prefetch_related('lines').order_by('submitted_at', 'pk'))
    out = []
    for r in rows:
        d = rule_dict(r)
        d['partner'] = r.partner.name
        out.append(d)
    return out


class RuleBook(object):
    """A partner's APPROVED rules, read once for a split run."""

    def __init__(self, partner, setup=None):
        self.setup = setup if setup is not None else hier_team.get_setup(partner)
        self.rules = list(
            models.SplitRule.objects
            .filter(partner=partner, status=models.SplitRuleStatus.APPROVED)
            .prefetch_related('lines')
            .order_by('-effective_from', '-version_no'))

    def _pick(self, insurer_id, product, day):
        for rule in self.rules:               # newest start date first
            if rule.insurer_id != insurer_id or rule.product != product:
                continue
            if rule.effective_from <= day:
                return rule
        return None

    def rule_for(self, insurer_id, product, day):
        """The rule in force for a policy of this insurer + product issued
        on `day`, or None. Insurer + product rules are read only on the
        XLNC model; the partner-wide rule is the fallback there and the
        only rule on the GENERIC model."""
        if self.setup is None or not self.setup.is_active:
            return None
        if not isinstance(day, datetime.date):
            return None
        if (self.setup.split_model == models.SplitModel.XLNC
                and insurer_id is not None and product):
            rule = self._pick(insurer_id, product, day)
            if rule is not None:
                return rule
        return self._pick(None, '', day)
