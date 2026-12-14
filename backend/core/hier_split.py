"""HIER-1 slice 4: the split of a partner's commission down its team.

WHAT IT SPLITS. The partner's commission on one policy BEFORE GST and TDS
(CommissionRecord.gross_referral; D-92). The engine is not touched and the
partner's own figures never change: this runs AFTER the calculation, on the
stored record, and a split problem holds the SPLIT, never the payout.

HOW. The seller is the member whose code the policy row carries. The chain
is the seller and everyone above them on the policy's issue date. The rule
in force on that date gives each LEVEL a share of the commission; level 0 is
the partner. A level with nobody in the chain goes where the rule says (the
partner, or the seller). Each share is rounded to the paisa and whatever is
left over by rounding goes to the partner, so the lines always add up to
the commission exactly.

NEVER A GUESS. No seller code, a code not on the team list, a seller or
anyone above them not active that day, no approved rule, no issue date:
each one HOLDS that policy's split with the reason.

ESTIMATED / FINAL. A split is Estimated, and re-worked on every run, until
the partner's payout for that record is generated; then it is Final and is
never re-worked. The chain is kept the first time it is read, so a later
team change moves no old money. A cancelled policy's Final split is
reversed line for line in the recovery's cycle (D-61).
"""
from decimal import Decimal, ROUND_HALF_UP

from django.db import transaction
from django.utils import timezone

from core import hier_rules, hier_team, models

ZERO = Decimal('0.00')
HUNDRED = Decimal('100')
CENT = Decimal('0.01')

# The policy-file attribute that carries the seller's member code
# (ingestion.ATTRIBUTE_FIELDS lists it; a source template maps the column).
SELLER_ATTRIBUTE = 'seller_code'

SPLIT_RUN_ROLES = hier_team.HIER_EDIT_ROLES
SPLIT_RUN = 'hier_split_run'

FINAL_BATCH_STATUSES = (
    models.PayoutBatchStatus.GENERATED,
    models.PayoutBatchStatus.STAGED,
    models.PayoutBatchStatus.SENT,
    models.PayoutBatchStatus.PAID,
)


class SplitError(ValueError):
    """A split act that cannot go ahead. The message is shown to the user."""


def can_run(user):
    return hier_team.can_edit(user)


def _q(amount):
    return amount.quantize(CENT, rounding=ROUND_HALF_UP)


def seller_key_of(policy):
    attrs = policy.product_attributes or {}
    return hier_team.code_key(attrs.get(SELLER_ATTRIBUTE))


# ---------------------------------------------------------------- the sum

def split_amounts(base, shares, chain, unfilled_to):
    """PURE. The lines of one split.

    base        the commission before GST and TDS, to the paisa.
    shares      [(level, share_pct)] - the rule; they add up to 100.
    chain       [(member_id, level)] top down, the seller LAST.
    unfilled_to SplitUnfilledTo: who takes a level nobody in the chain
                sits at.

    Returns [{'member_id', 'level', 'share_pct', 'amount', 'kind'}];
    member_id None is the partner. The amounts add up to `base` exactly.
    ValueError when the inputs break a rule - the caller holds, it never
    pays on a bad input."""
    if not isinstance(base, Decimal) or base != _q(base):
        raise ValueError('The commission must be an amount to the paisa.')
    if not chain:
        raise ValueError('The chain is empty.')
    if unfilled_to not in models.SplitUnfilledTo.values:
        raise ValueError('The rule does not say who takes an empty level.')
    total = sum((pct for _level, pct in shares), Decimal('0'))
    if total != HUNDRED:
        raise ValueError('The shares add up to %s, not 100.' % total)
    by_level = {}
    for member_id, level in chain:
        if level in by_level or level < 1:
            raise ValueError('The chain has a bad level.')
        by_level[level] = member_id
    seller_id = chain[-1][0]
    lines = []
    seen_levels = set()
    for level, pct in shares:
        if level in seen_levels or level < 0 or pct < 0:
            raise ValueError('The rule has a bad line.')
        seen_levels.add(level)
        if pct == 0 and level != 0:
            continue
        amount = _q(base * pct / HUNDRED)
        if level == 0:
            member_id, kind = None, models.SplitLineKind.SHARE
        elif level in by_level:
            member_id, kind = by_level[level], models.SplitLineKind.SHARE
        else:
            kind = models.SplitLineKind.UNFILLED
            member_id = (None if unfilled_to == models.SplitUnfilledTo.PARTNER
                         else seller_id)
        lines.append({'member_id': member_id, 'level': level,
                      'share_pct': pct, 'amount': amount, 'kind': kind})
    remainder = base - sum((ln['amount'] for ln in lines), ZERO)
    if remainder != 0:
        lines.append({'member_id': None, 'level': 0,
                      'share_pct': Decimal('0'), 'amount': remainder,
                      'kind': models.SplitLineKind.ROUNDING})
    if sum((ln['amount'] for ln in lines), ZERO) != base:
        raise ValueError('The lines do not add up to the commission.')
    return lines


# ---------------------------------------------------------------- the run

def _hold(code, detail=''):
    return {'code': code, 'detail': detail[:300]}


def _resolve(record, split, index, book, reread_team):
    """Work out one priced record. Returns a dict with either 'hold' or
    'lines' (+ rule, seller, chain, as_of, frozen)."""
    policy = record.policy
    key = seller_key_of(policy)
    out = {'seller_code': key, 'seller': None, 'rule': None, 'chain': None,
           'as_of': policy.issue_date, 'reuse_chain': False}
    if not key:
        out['hold'] = _hold(models.SplitHoldCode.NO_SELLER)
        return out
    day = policy.issue_date
    if day is None:
        out['hold'] = _hold(models.SplitHoldCode.NO_DATE)
        return out
    frozen = (split is not None and split.chain_frozen_at is not None
              and split.seller_code == key and not reread_team)
    if frozen:
        chain = [(link.member_id, link.level) for link in split.chain.all()]
        chain.sort(key=lambda item: item[1])
        out['seller'] = split.seller
        out['as_of'] = split.chain_as_of
        out['reuse_chain'] = True
    else:
        member = index.by_key.get(key)
        if member is None:
            out['hold'] = _hold(models.SplitHoldCode.SELLER_UNKNOWN,
                                'Code on the policy: %s' % key)
            return out
        out['seller'] = member
        try:
            chain = [(m.pk, level) for m, level in index.chain(member.pk, day)]
        except hier_team.ChainError as exc:
            out['hold'] = _hold(exc.code, exc.detail)
            return out
    out['chain'] = chain
    rule = book.rule_for(policy.insurer_ref_id, policy.product, day)
    if rule is None:
        out['hold'] = _hold(
            models.SplitHoldCode.NO_RULE,
            'Policy date %s, %s.' % (day.isoformat(), policy.insurer))
        return out
    out['rule'] = rule
    shares = [(ln.level, ln.share_pct) for ln in rule.lines.all()]
    out['lines'] = split_amounts(record.gross_referral, shares, chain,
                                 rule.unfilled_to)
    return out


def _reverse(split, cancellation):
    """A Final split whose policy was cancelled: mirror every line in the
    recovery's cycle - when the recovery is the full commission. Anything
    else is flagged, never pro-rated."""
    recovery = getattr(cancellation, 'recovery', None)
    if (recovery is None
            or recovery.status == models.RecoveryStatus.NOTHING_PAID
            or recovery.gross_referral != split.base_amount):
        detail = ('No recovery of paid figures is recorded.'
                  if recovery is None
                  or recovery.status == models.RecoveryStatus.NOTHING_PAID
                  else 'Recovery %s against a commission of %s.'
                  % (recovery.gross_referral, split.base_amount))
        if (split.hold_code != models.SplitHoldCode.REVERSAL_MISMATCH
                or split.hold_detail != detail):
            split.hold_code = models.SplitHoldCode.REVERSAL_MISMATCH
            split.hold_detail = detail
            split.save()
        return 'reversal_flagged'
    originals = [ln for ln in split.lines.all()
                 if ln.kind != models.SplitLineKind.REVERSAL]
    models.SplitLine.objects.bulk_create([
        models.SplitLine(
            split=split, member_id=ln.member_id, level=ln.level,
            share_pct=ln.share_pct, amount=-ln.amount,
            kind=models.SplitLineKind.REVERSAL,
            cycle_month=recovery.recovery_cycle, reverses=ln)
        for ln in originals])
    split.status = models.SplitStatus.REVERSED
    split.hold_code = ''
    split.hold_detail = ''
    split.reversed_at = timezone.now()
    split.save()
    return 'reversed'


def _one(record, split, cancellation, index, book, partner, cycle,
         reread_team):
    if split is not None and split.status == models.SplitStatus.REVERSED:
        return 'final_kept'
    if split is not None and split.status == models.SplitStatus.FINAL:
        if cancellation is not None:
            return _reverse(split, cancellation)
        return 'final_kept'
    if cancellation is not None:
        if split is None:
            split = models.PolicySplit(commission_record=record,
                                       partner=partner, cycle_month=cycle)
        else:
            split.lines.all().delete()
            split.chain.all().delete()
        split.status = models.SplitStatus.CANCELLED
        split.hold_code = ''
        split.hold_detail = ''
        split.base_amount = None
        split.rule = None
        split.chain_frozen_at = None
        split.chain_as_of = None
        split.save()
        return 'cancelled'
    if (record.status not in models.MONEY_REQUIRED_STATUSES
            or record.gross_referral is None):
        if split is not None:
            split.delete()          # the partner's own figure is not there
        return 'not_priced'

    found = _resolve(record, split, index, book, reread_team)
    if split is None:
        split = models.PolicySplit(commission_record=record, partner=partner,
                                   cycle_month=cycle)
    split.base_amount = record.gross_referral
    split.seller_code = found['seller_code'][:60]
    split.seller = found['seller']
    split.rule = found['rule']
    if 'hold' in found:
        split.status = models.SplitStatus.HOLD
        split.hold_code = found['hold']['code']
        split.hold_detail = found['hold']['detail']
        if not found['reuse_chain']:
            split.chain_frozen_at = None
            split.chain_as_of = None
        split.save()
        split.lines.all().delete()
        if not found['reuse_chain']:
            split.chain.all().delete()
        return 'hold'
    split.status = models.SplitStatus.ESTIMATED
    split.hold_code = ''
    split.hold_detail = ''
    if not found['reuse_chain']:
        split.chain_as_of = found['as_of']
        split.chain_frozen_at = timezone.now()
    split.save()
    if not found['reuse_chain']:
        split.chain.all().delete()
        models.SplitChainMember.objects.bulk_create([
            models.SplitChainMember(split=split, member_id=member_id,
                                    level=level)
            for member_id, level in found['chain']])
    split.lines.all().delete()
    models.SplitLine.objects.bulk_create([
        models.SplitLine(split=split, member_id=ln['member_id'],
                         level=ln['level'], share_pct=ln['share_pct'],
                         amount=ln['amount'], kind=ln['kind'],
                         cycle_month=cycle)
        for ln in found['lines']])
    batch = record.payout_batch
    if batch is not None and batch.status in FINAL_BATCH_STATUSES:
        split.status = models.SplitStatus.FINAL
        split.finalized_at = timezone.now()
        split.save()
        return 'final_now'
    return 'estimated'


@transaction.atomic
def run(partner, cycle, actor, reread_team=False):
    """Work out (or re-work) the split of every record of `partner` in
    `cycle`. Returns the counts. Final splits are left alone; `reread_team`
    reads the chain again for the ones still Estimated or on hold."""
    if not can_run(actor):
        raise PermissionError(
            'Only BeyondSure Operations or Admin runs a split.')
    setup = hier_team.get_setup(partner)
    if setup is None or not setup.is_active:
        raise SplitError('%s has no active split model.' % partner.name)
    if not isinstance(reread_team, bool):
        raise SplitError('reread_team must be true or false.')
    models.Partner.objects.select_for_update().filter(pk=partner.pk).first()
    index = hier_team.PlacementIndex(partner)
    book = hier_rules.RuleBook(partner, setup)
    records = list(
        models.CommissionRecord.objects
        .filter(policy__partner=partner,
                policy__ingestion_batch__cycle_month=cycle)
        .select_related('policy', 'payout_batch')
        .order_by('policy__policy_no', 'pk'))
    existing = {
        s.commission_record_id: s for s in
        models.PolicySplit.objects
        .filter(commission_record__in=[r.pk for r in records])
        .select_related('seller').prefetch_related('chain', 'lines')}
    cancellations = {
        c.policy_id: c for c in
        models.PolicyCancellation.objects
        .filter(policy__in=[r.policy_id for r in records])
        .select_related('recovery')}
    counts = {'estimated': 0, 'final_now': 0, 'final_kept': 0, 'hold': 0,
              'cancelled': 0, 'reversed': 0, 'reversal_flagged': 0,
              'not_priced': 0}
    for record in records:
        outcome = _one(record, existing.get(record.pk),
                       cancellations.get(record.policy_id), index, book,
                       partner, cycle, reread_team)
        counts[outcome] += 1
    models.AuditLog.objects.create(
        actor=actor, action=SPLIT_RUN, entity_type='Partner',
        entity_id=str(partner.pk), before_values=None,
        after_values={'partner': partner.name, 'cycle': cycle.isoformat(),
                      'reread_team': reread_team, 'records': len(records),
                      'counts': counts})
    return dict(counts, records=len(records))


# ---------------------------------------------------------------- reading

def _money(value):
    return None if value is None else str(value)


def _member_label(member):
    return None if member is None else {'id': member.pk, 'code': member.code,
                                        'name': member.name}


def _line_dict(line, members):
    member = members.get(line.member_id) if line.member_id else None
    return {'id': line.pk,
            'to': 'PARTNER' if line.member_id is None else 'MEMBER',
            'member': _member_label(member),
            'level': line.level,
            'share_pct': str(line.share_pct),
            'amount': str(line.amount),
            'kind': line.kind,
            'kind_label': models.SplitLineKind(line.kind).label,
            'cycle': line.cycle_month.isoformat()}


def _split_dict(split, members, lines=None, chain=None):
    record = split.commission_record
    policy = record.policy
    lines = list(split.lines.all()) if lines is None else lines
    chain = list(split.chain.all()) if chain is None else chain
    # reading order: the partner down the chain, the rounding line after
    # the shares, a take-back after everything it takes back
    lines = sorted(lines, key=lambda ln: (
        ln.kind == models.SplitLineKind.REVERSAL,
        ln.kind == models.SplitLineKind.ROUNDING, ln.level, ln.pk))
    to_partner = sum((ln.amount for ln in lines if ln.member_id is None), ZERO)
    to_team = sum((ln.amount for ln in lines if ln.member_id is not None),
                  ZERO)
    rule = split.rule
    return {
        'id': split.pk,
        'policy_no': policy.policy_no,
        'product': policy.product,
        'product_label': models.ProductLine(policy.product).label,
        'insurer': policy.insurer,
        'issue_date': (policy.issue_date.isoformat()
                       if policy.issue_date else None),
        'net_premium': _money(policy.net_premium),
        'status': split.status,
        'status_label': models.SplitStatus(split.status).label,
        'hold_code': split.hold_code or None,
        'hold_label': (models.SplitHoldCode(split.hold_code).label
                       if split.hold_code else None),
        'hold_detail': split.hold_detail or None,
        'base_amount': _money(split.base_amount),
        'seller_code': split.seller_code or None,
        'seller': _member_label(split.seller),
        'rule': (None if rule is None else
                 {'id': rule.pk, 'version_no': rule.version_no,
                  'effective_from': rule.effective_from.isoformat(),
                  'scope': ('insurer and product' if rule.insurer_id
                            else 'all business')}),
        'chain': [{'level': link.level,
                   'member': _member_label(members.get(link.member_id))}
                  for link in sorted(chain, key=lambda c: c.level)],
        'chain_as_of': (split.chain_as_of.isoformat()
                        if split.chain_as_of else None),
        'to_partner': str(to_partner),
        'to_team': str(to_team),
        'lines': [_line_dict(ln, members) for ln in lines],
    }


def _members_of(partner):
    return {m.pk: m for m in
            models.HierarchyMember.objects.filter(partner=partner)}


def _splits_qs(partner, cycle):
    return (models.PolicySplit.objects
            .filter(partner=partner, cycle_month=cycle)
            .select_related('commission_record__policy', 'rule', 'seller')
            .prefetch_related('lines', 'chain')
            .order_by('commission_record__policy__policy_no', 'pk'))


def cycle_rows(partner, cycle, status=None):
    members = _members_of(partner)
    qs = _splits_qs(partner, cycle)
    if status:
        if status not in models.SplitStatus.values:
            raise SplitError('Unknown status %r.' % status)
        qs = qs.filter(status=status)
    return [_split_dict(s, members) for s in qs]


def cycle_summary(partner, cycle):
    """Counts and totals of one partner's cycle, plus what a run would
    still have to look at (records with no split yet)."""
    by_status = {value: 0 for value in models.SplitStatus.values}
    holds = {}
    base_total = ZERO
    to_partner = ZERO
    to_team = ZERO
    drifted = 0
    for split in _splits_qs(partner, cycle):
        by_status[split.status] += 1
        if split.status == models.SplitStatus.HOLD:
            holds[split.hold_code] = holds.get(split.hold_code, 0) + 1
        if split.status in (models.SplitStatus.ESTIMATED,
                            models.SplitStatus.FINAL,
                            models.SplitStatus.REVERSED):
            base_total += split.base_amount or ZERO
        if (split.status == models.SplitStatus.FINAL
                and split.commission_record.gross_referral
                != split.base_amount):
            drifted += 1
        for ln in split.lines.all():
            if ln.cycle_month != cycle:
                continue
            if ln.member_id is None:
                to_partner += ln.amount
            else:
                to_team += ln.amount
    # Lines that count in THIS cycle but belong to an earlier cycle's
    # split: the take-back of a policy cancelled after its split was final.
    carried = (models.SplitLine.objects
               .filter(split__partner=partner, cycle_month=cycle)
               .exclude(split__cycle_month=cycle))
    carried_splits = set()
    carried_total = ZERO
    for ln in carried:
        carried_splits.add(ln.split_id)
        carried_total += ln.amount
        if ln.member_id is None:
            to_partner += ln.amount
        else:
            to_team += ln.amount
    records = (models.CommissionRecord.objects
               .filter(policy__partner=partner,
                       policy__ingestion_batch__cycle_month=cycle))
    priced = records.filter(status__in=models.MONEY_REQUIRED_STATUSES,
                            gross_referral__isnull=False).count()
    have_split = sum(by_status.values()) - by_status[models.SplitStatus.CANCELLED]
    return {
        'cycle': cycle.isoformat(),
        'records': records.count(),
        'priced_records': priced,
        'not_yet_split': max(priced - have_split, 0),
        'by_status': [{'status': value,
                       'label': models.SplitStatus(value).label,
                       'count': by_status[value]}
                      for value in models.SplitStatus.values],
        'holds': [{'code': code, 'label': models.SplitHoldCode(code).label,
                   'count': count}
                  for code, count in sorted(holds.items())],
        'commission_split': str(base_total),
        # what the partner and the team share this month: this month's
        # splits less every take-back that counts in it. The two tiles
        # beside it always add up to this.
        'shared': str(to_partner + to_team),
        'less_taken_back': str(base_total - (to_partner + to_team)),
        'to_partner': str(to_partner),
        'to_team': str(to_team),
        'final_base_changed': drifted,
        'taken_back_policies': len(carried_splits),
        'taken_back': str(carried_total),
    }


def cycles_for(partner):
    """Every cycle the partner has business or splits in, newest first."""
    seen = set(models.PolicySplit.objects.filter(partner=partner)
               .values_list('cycle_month', flat=True))
    seen |= set(models.Policy.objects
                .filter(partner=partner, ingestion_batch__isnull=False)
                .values_list('ingestion_batch__cycle_month', flat=True))
    seen |= set(models.SplitLine.objects.filter(split__partner=partner)
                .values_list('cycle_month', flat=True))
    return [c.isoformat() for c in sorted((c for c in seen if c),
                                          reverse=True)]


def partner_statement(partner, cycle):
    """What each member is owed by the partner for a cycle, and what the
    partner keeps. Lines count in the cycle they carry (a reversal counts
    in its recovery cycle)."""
    members = _members_of(partner)
    lines = (models.SplitLine.objects
             .filter(split__partner=partner, cycle_month=cycle)
             .select_related('split'))
    per = {}
    partner_total = {'ESTIMATED': ZERO, 'FINAL': ZERO, 'REVERSAL': ZERO}
    for ln in lines:
        bucket = _bucket(ln)
        if bucket is None:
            continue
        if ln.member_id is None:
            partner_total[bucket] += ln.amount
            continue
        row = per.setdefault(ln.member_id, {
            'ESTIMATED': ZERO, 'FINAL': ZERO, 'REVERSAL': ZERO,
            'policies': set()})
        row[bucket] += ln.amount
        row['policies'].add(ln.split_id)
    index = hier_team.PlacementIndex(partner)
    rows = []
    for member_id, row in per.items():
        member = members.get(member_id)
        place = index.latest(member_id)
        rows.append({
            'member': _member_label(member),
            'level': place.level if place is not None else None,
            'policies': len(row['policies']),
            'estimated': str(row['ESTIMATED']),
            'final': str(row['FINAL']),
            'reversed': str(row['REVERSAL']),
            'total': str(row['ESTIMATED'] + row['FINAL'] + row['REVERSAL']),
        })
    rows.sort(key=lambda r: (r['level'] if r['level'] is not None else 999,
                             r['member']['code'].upper()))
    return {
        'cycle': cycle.isoformat(),
        'partner_keeps': {
            'estimated': str(partner_total['ESTIMATED']),
            'final': str(partner_total['FINAL']),
            'reversed': str(partner_total['REVERSAL']),
            'total': str(sum(partner_total.values(), ZERO)),
        },
        'members': rows,
    }


def _bucket(line):
    """Which column a line adds to, or None when it does not count."""
    if line.kind == models.SplitLineKind.REVERSAL:
        return 'REVERSAL'
    status = line.split.status
    if status == models.SplitStatus.ESTIMATED:
        return 'ESTIMATED'
    if status in (models.SplitStatus.FINAL, models.SplitStatus.REVERSED):
        return 'FINAL'
    return None


def member_statement(member, cycle=None, scope='own'):
    """A member's own lines (scope 'own') or the lines of everyone under
    them (scope 'team'), policy by policy. The fence: a line is shown only
    when the member sits in that split's kept chain, and only lines at the
    member's own level or below - never a sibling's, never a line above
    them, never the partner's."""
    if scope not in ('own', 'team'):
        raise SplitError('scope must be own or team.')
    links = models.SplitChainMember.objects.filter(member=member)
    if cycle is not None:
        links = links.filter(split__lines__cycle_month=cycle).distinct()
    my_level = {link.split_id: link.level for link in links}
    if not my_level:
        return {'rows': [], 'totals': _totals([]), 'cycles': []}
    splits = (models.PolicySplit.objects.filter(pk__in=list(my_level))
              .select_related('commission_record__policy')
              .prefetch_related('lines', 'chain')
              .order_by('-cycle_month',
                        'commission_record__policy__policy_no'))
    members = _members_of(member.partner)
    rows = []
    cycles = set()
    for split in splits:
        own_level = my_level[split.pk]
        below = {link.member_id: link.level for link in split.chain.all()
                 if link.level >= own_level}
        policy = split.commission_record.policy
        for ln in split.lines.all():
            if ln.member_id is None or ln.member_id not in below:
                continue
            is_own = ln.member_id == member.pk
            if (scope == 'own') != is_own:
                continue
            bucket = _bucket(_with_split(ln, split))
            if bucket is None:
                continue
            if cycle is not None and ln.cycle_month != cycle:
                continue
            cycles.add(ln.cycle_month)
            who = members.get(ln.member_id)
            rows.append({
                'cycle': ln.cycle_month.isoformat(),
                'policy_no': policy.policy_no,
                'product_label': models.ProductLine(policy.product).label,
                'insurer': policy.insurer,
                'issue_date': (policy.issue_date.isoformat()
                               if policy.issue_date else None),
                'net_premium': _money(policy.net_premium),
                'member': _member_label(who),
                'member_level': below[ln.member_id],
                'share_pct': str(ln.share_pct),
                'amount': str(ln.amount),
                'state': bucket,
                'state_label': {'ESTIMATED': 'Estimated', 'FINAL': 'Final',
                                'REVERSAL': 'Reversed'}[bucket],
                'kind_label': models.SplitLineKind(ln.kind).label,
            })
    return {'rows': rows, 'totals': _totals(rows),
            'cycles': [c.isoformat() for c in sorted(cycles, reverse=True)]}


def _with_split(line, split):
    line.split = split
    return line


def _totals(rows):
    out = {'ESTIMATED': ZERO, 'FINAL': ZERO, 'REVERSAL': ZERO}
    for row in rows:
        out[row['state']] += Decimal(row['amount'])
    return {'estimated': str(out['ESTIMATED']), 'final': str(out['FINAL']),
            'reversed': str(out['REVERSAL']),
            'total': str(sum(out.values(), ZERO)),
            'policies': len({(r['policy_no'], r['cycle']) for r in rows})}


def member_cycles(member):
    seen = set(models.SplitLine.objects
               .filter(split__chain__member=member)
               .values_list('cycle_month', flat=True))
    return [c.isoformat() for c in sorted(seen, reverse=True)]
