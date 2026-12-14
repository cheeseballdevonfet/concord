r"""THE s101 RATE ACTS - the three settled rate answers, applied as DATA.

SEAM (a) + (c). Writes NOTHING without --apply; the whole transaction rolls
back at the end of a dry run and you still see the full before/after.

Tanish, 2026-08-25, verbatim: "Build sprint, in parallel, on what's already
settled ... Seam (a), dossier, your go." Brief: docs/SPRINT_SETTLED_BUILD_PLAN.md.

THE THREE ACTS, in order, in ONE transaction (applied whole or not at all):

  [1] HDFC ERGO + Star Health + Bajaj Allianz -> health_rate_row
      (grid_name_maps _HEALTH_S101,
      through the audited grid_membership.add_alias service - the SAME path
      map_grid_names takes). HDFC lands as a five-row CANDIDATE SET plus two
      plan-name refinements ('OPTIMA SECURE PLUS' -> the Optima Secure row,
      her own 17.5%; 'Optima Secure' -> the two rows the book labels Optima
      Secure). The resolver prices a policy on a set only when every reading
      agrees, and HOLDs naming each reading otherwise.
  [2] RateRule HEALTH PORTABILITY_SAAS_5 (D-26 amended, Pooja 2026-08-25:
      "we have been giving 5% to the SAAS partners for portcases ... there
      should be a review of these cases before we create a final payout on
      Concord"). FORCE_RATE 5 when business_type=PORTABILITY and the partner
      reads the TYPE_2 slab. The review is the approval chain, which now
      shows the rule and her reason on every such record.
  [3] The multi-year base confirmation for 2800000046893900 000 ONLY (D-25
      as amended 2026-08-25: "we have received the commission on the entire
      net premium, so we are giving it 17.5 as per the fresh grid rate").
      An audited per-policy attribute; every OTHER multi-year policy stays
      held by core/multi_year_guard.py until C-04 settles.
  [4] calc_runs.run_cycle(2026-07) and a whole-cycle diff: exactly the
      predicted records may move, and their figures are checked against
      Pooja's own working (her 25-Aug sheet) where she computed them.

PREDICTED (measured on the sandbox before this ran; the run prints the truth):
  2800000046893900 000  HOLD -> CALCULATED 17.5000, net 10,704.12 (hers)
  B9410060              HOLD -> CALCULATED  5.0000, net  1,374.21 (hers)
  37617957202600        HOLD -> CALCULATED  5.0000, net  1,571.01 (she left
                        it uncomputed; the frozen formula gives this)
  2856 2087 9206 0300 000  HOLD (membership) -> CALCULATED 0 -> ZERO PAYOUT
                        HELD FOR REVIEW (the D-26 disposition, like Abchlor)
  2856 2055 1857 5703 000  HOLD, now naming the deductibles reading (15%
                        vs 2.8% x4) - the one fact nobody has given us.
  Nothing else in the cycle moves.

MIGRATION. This act needs migration 0031 (MembershipEntry.alternatives). It
REFUSES while it is pending; run it first, deliberately:
    .venv\Scripts\python backend\manage.py migrate core
(hosted migrates itself at deploy - render.yaml startCommand). --migrate runs
it from here for a SANDBOX rehearsal only.

USAGE:
    .venv\Scripts\python scripts\s101_rate_acts.py                # dry run
    .venv\Scripts\python scripts\s101_rate_acts.py --apply        # local
    .\scripts\hosted_apply.ps1 -Act s101_rate_acts.py             # hosted
    .venv\Scripts\python scripts\s101_rate_acts.py --sandbox <copy.sqlite3> --migrate --apply
"""
import argparse
import os
import sys
import traceback
from datetime import date
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument('--sandbox', default='')
_pre_opts, _ = _pre.parse_known_args()
if _pre_opts.sandbox:
    if os.environ.get('DATABASE_URL'):
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set - '
                         'pick one target.')
    path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's101-rate-acts-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.core.management import call_command            # noqa: E402
from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import (approvals, calc_runs, db_target, grid_membership,    # noqa: E402
                  grid_name_maps, ingestion, models, multi_year_guard,
                  rate_rules)

CYCLE = date(2026, 7, 1)
HEALTH = models.ProductLine.HEALTH
HDFC = 'HDFC ERGO General Insurance Company Limited'
STAR = 'Star Health and Allied Insurance Co Ltd'
BAJAJ = 'Bajaj Allianz General Insurance Company Limited'
MULTI_YEAR_POLICY = '2800000046893900 000'
MULTI_YEAR_NOTE = (
    'D-25 amended 2026-08-25: Pooja, mail item 6, verbatim "we have received '
    'the commission on the entire net premium, so we are giving it 17.5 as '
    'per the fresh grid rate"; WhatsApp "do the same in your sheet". THIS '
    'POLICY ONLY - the general rule is CONTESTED (C-04).')
RULE_REASON = (
    'D-26 amended (Pooja, 2026-08-25, verbatim): "we have been giving 5% to '
    'the SAAS partners for portcases. going forward we will do the same. But '
    'there should be a review of these cases before we create a final payout '
    'on Concord." Regular partners stay at the grid\'s 0.')
MAP_NOTE = ('s101 (docs/SPRINT_SETTLED_BUILD_PLAN.md) - Tanish 2026-08-25 '
            '"Seam (a), dossier, your go".')

# What the sandbox rehearsal predicted (WORKLOG s101). Net figures marked
# "hers" are read off her 25-Aug working, columns 40-46.
EXPECTED_MOVES = {
    MULTI_YEAR_POLICY: ('CALCULATED', Decimal('17.5000'),
                        Decimal('10704.12'), 'hers'),
    'B9410060': ('CALCULATED', Decimal('5.0000'), Decimal('1374.21'),
                 'hers'),
    '37617957202600': ('CALCULATED', Decimal('5.0000'), Decimal('1571.01'),
                       'formula (she left it uncomputed)'),
    '2856 2087 9206 0300 000': ('HOLD', None, None,
                                'zero -> ZERO PAYOUT HELD FOR REVIEW'),
}
# A HOLD -> HOLD move is invisible to a status/rate/net diff (s101 review),
# so the two HDFC holds are checked on the REASON the act predicts.
EXPECTED_HOLD_FRAGMENTS = {
    '2856 2055 1857 5703 000': ('ROW_HDFC_NONPREF_DEDUCT -> 15.0000',
                                'ROW_HDFC_OPTIMA_SECURE -> 2.8000'),
    '2856 2087 9206 0300 000': (calc_runs.ZERO_HOLD_PREFIX.split(' (')[0],
                                'Agreed candidate readings'),
}
HOLD_REASON_CHANGES = tuple(EXPECTED_HOLD_FRAGMENTS)


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
    """Keyed on the policy PK (policy_no is not unique - models.py); each
    row carries policy_no for display and the hold reason for the diff."""
    rows = {}
    qs = (models.CommissionRecord.objects
          .filter(policy__ingestion_batch__cycle_month=CYCLE)
          .values_list('policy_id', 'policy__policy_no', 'status',
                       'net_payable', 'rate_used', 'hold_reason'))
    for pk, policy_no, status, net, rate, hold in qs:
        rows[pk] = {'policy_no': policy_no, 'status': status, 'net': net,
                    'rate': rate, 'hold': (hold or '')}
    return rows


def by_policy_no(rows):
    return {r['policy_no']: r for r in rows.values()}


def pending_migrations():
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(
        executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def hdfc_canonical():
    """The insurer master's canonical spelling for HDFC ERGO in THIS
    database - policies carry it, and the set must be keyed to it."""
    insurer = ingestion.resolve_insurer(HDFC)
    if insurer is None:
        raise SystemExit('REFUSING: the insurer master does not resolve %r '
                         '- the HDFC set has nothing to key on.' % HDFC)
    return insurer.canonical_name


def s101_pairs():
    # health_rate_row only: the same insurers also carry volume-grid pairs
    # (health_volume_row, 2026-12-15), which are not part of this act.
    return [p for p in grid_name_maps.pairs_for(HEALTH)
            if p.source_key in (HDFC, STAR, BAJAJ)
            and p.table == 'health_rate_row']


def act_1_pairs(actor):
    say('[1] health_rate_row: the HDFC candidate set + refinements, Star '
        'Health, Bajaj Allianz')
    canonical = hdfc_canonical()
    if canonical != HDFC:
        raise SystemExit(
            'REFUSING: this master spells HDFC ERGO %r, not %r. Declare the '
            'pair for THIS spelling in grid_name_maps (the s81 Royal '
            'Sundaram precedent) before applying.' % (canonical, HDFC))
    added = present = 0
    for pair in s101_pairs():
        result = grid_membership.add_alias(
            pair.product, pair.table, pair.source_key, pair.member_value,
            as_of=CYCLE, actor=actor, note=MAP_NOTE,
            match_attrs=pair.match_attrs, alternatives=pair.alternatives)
        shown = '/'.join((pair.member_value,) + tuple(pair.alternatives))
        state = 'ADDED  ' if result.created else 'present'
        say('    %s %s -> %s%s' % (
            state, pair.source_key, shown,
            ('  WHEN %s' % pair.match_attrs) if pair.match_attrs else ''))
        for note in result.notes:
            say('        note: %s' % note[:140])
        if result.created:
            added += 1
        else:
            present += 1
    say('    entries added %d, already present %d' % (added, present))
    return added


def act_2_rule(actor):
    say('')
    say('[2] RateRule HEALTH PORTABILITY_SAAS_5 (FORCE_RATE 5 when '
        'PORTABILITY and slab TYPE_2)')
    if not models.PartnerSlab.objects.filter(code='TYPE_2',
                                             is_active=True).exists():
        raise SystemExit('REFUSING: no active PartnerSlab TYPE_2 here.')
    live = models.RateRule.objects.filter(
        product=HEALTH, code='PORTABILITY_SAAS_5', is_archived=False,
        effective_month=CYCLE).first()
    if live is not None:
        say('    already present: id=%s %s %s' % (
            live.pk, live.condition, live.outcome_value))
        return False
    rule = rate_rules.create_rule(
        HEALTH, 'PORTABILITY_SAAS_5', 10,
        {'business_type': 'PORTABILITY', 'partner_slab': 'TYPE_2'},
        models.RateRuleOutcome.FORCE_RATE, '5', CYCLE,
        reason=RULE_REASON, actor=actor, note=MAP_NOTE)
    say('    created id=%s priority %s %s -> %s %s (audited: %s)' % (
        rule.pk, rule.priority, rule.condition, rule.outcome_type,
        rule.outcome_value, rate_rules.AUDIT_ACTION))
    return True


def act_3_multi_year(actor):
    say('')
    say('[3] multi-year base confirmation for %s' % MULTI_YEAR_POLICY)
    qs = list(models.Policy.objects.filter(
        ingestion_batch__cycle_month=CYCLE, policy_no=MULTI_YEAR_POLICY))
    if len(qs) != 1:
        raise SystemExit('REFUSING: expected exactly 1 policy %s in the '
                         'July cycle, found %d.' % (MULTI_YEAR_POLICY,
                                                    len(qs)))
    policy = qs[0]
    attrs = dict(policy.product_attributes or {})
    checks = (
        ('plan_type', policy.plan_type, 'Fresh Multi-Year'),
        ('insurer', policy.insurer, hdfc_canonical()),
        ('plan_name', attrs.get('plan_name'), 'OPTIMA SECURE PLUS'),
        ('net_premium', policy.net_premium, Decimal('62221.00')),
    )
    for label, have, want in checks:
        if have != want:
            raise SystemExit('REFUSING: %s has %s=%r, expected %r - the '
                             'database is not in the state this act was '
                             'written for.' % (MULTI_YEAR_POLICY, label,
                                               have, want))
    if attrs.get(multi_year_guard.CONFIRMED_BASE_ATTR) == (
            multi_year_guard.FULL_PREMIUM):
        say('    already confirmed: %s=%s' % (
            multi_year_guard.CONFIRMED_BASE_ATTR,
            multi_year_guard.FULL_PREMIUM))
        return False
    before = dict(attrs)
    attrs[multi_year_guard.CONFIRMED_BASE_ATTR] = multi_year_guard.FULL_PREMIUM
    policy.product_attributes = attrs
    policy.save(update_fields=['product_attributes'])
    models.AuditLog.objects.create(
        actor=actor, action='POLICY_ATTRIBUTE_CONFIRMED',
        entity_type='Policy', entity_id=str(policy.pk),
        before_values={'product_attributes': before},
        after_values={'product_attributes': attrs,
                      'attribute': multi_year_guard.CONFIRMED_BASE_ATTR,
                      'value': multi_year_guard.FULL_PREMIUM,
                      'note': MULTI_YEAR_NOTE[:400]})
    say('    %s: %s = %s (audited: POLICY_ATTRIBUTE_CONFIRMED)' % (
        policy.policy_no, multi_year_guard.CONFIRMED_BASE_ATTR,
        multi_year_guard.FULL_PREMIUM))
    return True


# What the run moved, for the closing line (a re-run moves nothing).
MOVED = {'n': None}


def act_4_run_and_diff(actor, before):
    say('')
    say('[4] RECOMPUTE calc_runs.run_cycle(%s)' % CYCLE)
    summary = calc_runs.run_cycle(
        CYCLE, actor=actor,
        note='s101 rate acts: HDFC candidate set, SAAS portability rule, '
             'multi-year confirmation.')
    d = summary.as_dict()
    for k in ('scope', 'computed', 'calculated', 'held', 'to_hold',
              'to_calculated', 'unchanged', 'zero_held', 'remark_held',
              'multi_year_held', 'pa_row_held', 'skipped_total'):
        say('    %-18s %s' % (k, d.get(k)))
    after = snapshot()
    say('')
    say('[5] WHAT MOVED (status / rate / net, or the hold reason)')
    moved = []
    MOVED['n'] = None
    for pk in sorted(set(before) | set(after)):
        x, y = before.get(pk), after.get(pk)
        if x is None or y is None or (
                x['status'], x['net'], x['rate'], x['hold']) != (
                y['status'], y['net'], y['rate'], y['hold']):
            moved.append(pk)
    rc = 0
    for pk in moved:
        x, y = before.get(pk, {}), after.get(pk, {})
        pn = (y or x).get('policy_no', '?')
        say('    %-26s %s/%s/%s  ->  %s/%s/%s%s' % (
            pn[:26], x.get('status'), x.get('rate'), money(x.get('net')),
            y.get('status'), y.get('rate'), money(y.get('net')),
            '  [hold reason changed]' if x.get('hold') != y.get('hold')
            else ''))
    after_by_no = by_policy_no(after)
    moved_nos = {(after.get(pk) or before.get(pk))['policy_no']
                 for pk in moved}
    say('')
    say('[6] AGAINST THE PREDICTION')
    for pn, (status, rate, net, source) in EXPECTED_MOVES.items():
        y = after_by_no.get(pn)
        if y is None:
            say('    %-26s MISSING from the cycle  ***' % pn)
            rc = 1
            continue
        ok = (y['status'] == status and y['rate'] == rate
              and y['net'] == net)
        say('    %-26s %s/%s/%s  expected %s/%s/%s [%s]  %s' % (
            pn[:26], y['status'], y['rate'], money(y['net']), status, rate,
            money(net), source, 'OK' if ok else '*** DIFFERS ***'))
        if not ok:
            rc = 1
    for pn, fragments in EXPECTED_HOLD_FRAGMENTS.items():
        y = after_by_no.get(pn) or {}
        hold = y.get('hold') or ''
        ok = y.get('status') == 'HOLD' and all(f in hold for f in fragments)
        say('    %-26s hold reason carries %s  %s' % (
            pn[:26], ' + '.join(repr(f) for f in fragments),
            'OK' if ok else '*** DIFFERS ***'))
        if not ok:
            rc = 1
    MOVED['n'] = len(moved)
    unexpected = sorted(moved_nos - set(EXPECTED_MOVES)
                        - set(EXPECTED_HOLD_FRAGMENTS))
    if unexpected:
        say('    *** UNEXPECTED movers (not in the prediction): %s ***'
            % unexpected)
        rc = 1
    say('')
    say('[7] HOLD REASONS on the two HDFC policies now')
    for pn in HOLD_REASON_CHANGES:
        y = after_by_no.get(pn)
        say('    %s: %s' % (pn, (y or {}).get('hold') or '(none)'))
    say('')
    say('    CALCULATED records: %d -> %d; HOLD: %d -> %d' % (
        sum(1 for r in before.values() if r['status'] == 'CALCULATED'),
        sum(1 for r in after.values() if r['status'] == 'CALCULATED'),
        sum(1 for r in before.values() if r['status'] == 'HOLD'),
        sum(1 for r in after.values() if r['status'] == 'HOLD')))
    total_before = sum((r['net'] or 0) for r in before.values()
                       if r['status'] == 'CALCULATED')
    total_after = sum((r['net'] or 0) for r in after.values()
                      if r['status'] == 'CALCULATED')
    say('    payable net: %s -> %s (delta %s)' % (
        money(total_before), money(total_after),
        money(total_after - total_before)))
    return rc


def main():
    ap = argparse.ArgumentParser(description='s101 rate acts.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit rows - MUST exist '
                         'in the target database (the act refuses '
                         'otherwise; an audit row with no actor reads as '
                         'system-initiated).')
    ap.add_argument('--sandbox', default='',
                    help='Path to a THROWAWAY sqlite copy to rehearse on.')
    ap.add_argument('--migrate', action='store_true',
                    help='Run pending migrations first (sandbox rehearsal '
                         'only - on a real database run manage.py migrate '
                         'yourself, deliberately).')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    if opts.sandbox:
        say('SANDBOX: %s' % opts.sandbox)
    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        # s101 review: a seam-(a)+(c) act taken under Tanish's recorded go
        # must carry a real actor on every audit row, never NULL ("system").
        say('REFUSING: no user %r in this database. Pass --actor with one '
            'of: %s' % (opts.actor, ', '.join(sorted(
                models.User.objects.values_list('username', flat=True)))))
        return 2
    # s102 follow-on 3: a membership / rule WRITE for July's money is gated
    # like a first-step decision - ADMIN or OPERATIONS - never a viewer or
    # finance account (the s102 acts carried this; this one did not).
    if not approvals.can_act(getattr(actor, 'role', None),
                             models.APPROVAL_CHAIN[0]):
        say('REFUSING: %s has role %r, which may not write July data '
            '(ADMIN or OPERATIONS).' % (actor.username,
                                        getattr(actor, 'role', None)))
        return 2
    say('ACTOR: %s (%s)' % (actor.username, actor.role))

    pending = pending_migrations()
    if pending:
        say('PENDING MIGRATIONS: %s' % ', '.join(pending))
        if opts.migrate:
            if not opts.sandbox:
                say('REFUSING: --migrate is for a --sandbox rehearsal only; '
                    'on a real database run manage.py migrate core '
                    'yourself (hosted migrates at deploy).')
                return 2
            call_command('migrate', 'core', interactive=False, verbosity=1)
        else:
            say('REFUSING: migration 0031 must be applied first:')
            say('    .venv\\Scripts\\python backend\\manage.py migrate core')
            return 2
    else:
        say('MIGRATIONS: none pending')

    before = snapshot()
    say('records in the July cycle: %d' % len(before))
    say('')
    rc = 0
    try:
        with transaction.atomic():
            act_1_pairs(actor)
            act_2_rule(actor)
            act_3_multi_year(actor)
            rc = act_4_run_and_diff(actor, before)
            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept.')
            elif rc != 0:
                transaction.set_rollback(True)
                say('')
                say('*** THE RUN DID NOT MATCH THE PREDICTION - rolled back, '
                    'nothing kept. Investigate before applying. ***')
    except SystemExit:
        raise
    except Exception:                                      # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0 and MOVED['n'] == 0:
        say('')
        say('ALREADY IN PLACE - nothing new was written: every entry was '
            'present and no record moved (this re-run added one calc-run '
            'audit row and nothing else).')
    elif opts.apply and rc == 0:
        say('')
        say('APPLIED. On the HOSTED database this act is not finished until '
            'you also run an export + scripts/db_backup.py (the 3-day '
            'recovery window rule).')
        say('')
        say('OPERATING RULE (DECISIONS R-9): a build older than 08a1c43 reads '
            'a candidate-set entry as a single pin on its member_value - '
            'for HDFC that is the 15% deductibles row. NEVER roll the web '
            'service back past 08a1c43 while this data is in place; archive '
            'the HDFC set entry first if you must.')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
