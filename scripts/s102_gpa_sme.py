r"""THE GROUP PERSONAL ACCIDENT ACT - `0239922493` onto the SME grid's own row.

SEAM (a) + (c). Writes NOTHING without --apply; the whole transaction rolls
back at the end of a dry run and you still see the full before/after.

THE ANSWER BEING APPLIED. Pooja, 2026-08-26, answering the 25-Aug follow-up
item 1 (health PA row at 15% vs her sheet's 0.05), verbatim: "There are 2
policies: PA takes the health policy, GPA takes SME Grid". `0239922493`
(Money2me, Tata AIG, Rs 30,508.47) is typed 'Group Personal Accident' - a
GROUP policy - so it is SME business and prices on the SME grid's
GMC/GPA/GTLI row: 5.0000 on the TYPE_2 book, which is exactly the 0.05 her
own July working carries against it. This CLOSES R-5 and corrects D-23 (the
08-19 reading that sent group PA to the health grid). scripts/
s99_pa_reclassify.py is SUPERSEDED and refuses to run.

WHAT THIS WRITES - ONE ROW OF DATA, no code, the D-15 / D-16 shape:
  sme_sub_line_map: 'Tata AIG General Insurance Company Limited'
      WHEN type_of_policy = 'Group Personal Accident' -> GMC_GPA_GTLI
through the audited grid_membership.add_alias service (the same path the
2026-08-14 SME act took for Group Mediclaim and Fire). Tata AIG ONLY: the
GMC/GPA/GTLI row is a category row and another insurer's group PA MAY belong
there too, but her answer named no other insurer and none has such a policy;
an insurer with no entry HOLDs, which is the loud outcome we want for the
first one that appears.

WHY THE FRONT DOOR HAD TO CHANGE FIRST. Since s99 the front door re-pointed
every 'Group Personal Accident' row to HEALTH (ingestion
.TYPE_OF_POLICY_PRODUCT_OVERRIDES). Left in place, the 25-Aug re-ingest would
stage this policy's row as an identity conflict and the NEXT group PA policy
would land on HEALTH and price on the insurer's ordinary health row. Removed
in s102 (the tests now pin GPA -> SME); this act REFUSES on a build that
still re-points, so it can never run ahead of that deploy.

PREDICTED (her sheet gives the rate; she left the net uncomputed, so the
frozen formula supplies it - the same reading as 37617957202600 in s101):
  0239922493   HOLD ([DIMENSION] no cell derivable) -> CALCULATED 5.0000,
               net 1,499.57 (30,508.47 x 5% / 1.18 = 1,292.73 gross;
               + GST 232.69 - TDS 2% 25.85)
  Nothing else in the cycle moves. The three other 'Group Personal
  Accident' policies on this database sit in the June TEST batch 7,
  outside the July cycle and retired by the re-ingest act's
  --retire-june-tests.

USAGE:
    .venv\Scripts\python scripts\s102_gpa_sme.py --actor <user>          # dry run
    .venv\Scripts\python scripts\s102_gpa_sme.py --actor <user> --apply  # local
    .\scripts\hosted_apply.ps1 -Act s102_gpa_sme.py                       # hosted
    .venv\Scripts\python scripts\s102_gpa_sme.py --sandbox <copy.sqlite3> --actor admin --apply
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
    os.environ['CONCORD_SECRET_KEY'] = 's102-gpa-sme-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import (approvals, calc_runs, db_target,          # noqa: E402
                  grid_membership, ingestion, models)

CYCLE = date(2026, 7, 1)
SME = models.ProductLine.SME
TABLE = 'sme_sub_line_map'
TATA = 'Tata AIG General Insurance Company Limited'
TYPE_TOKEN = 'Group Personal Accident'
ROW = 'GMC_GPA_GTLI'
POLICY_NO = '0239922493'
ANSWER_FILE = ('correspondence/'
               'pooja_followup_questions_answers_recieved_26aug2026.md')
NOTE = ('s102 (2026-08-26): Pooja, follow-up item 1, verbatim "There are 2 '
        'policies: PA takes the health policy, GPA takes SME Grid" (%s line '
        '8). Group PA -> the SME GMC/GPA/GTLI row; her sheet 0.05. Closes '
        'R-5, corrects D-23.' % ANSWER_FILE)

# Her sheet: 'Referal rates.' 0.05; NET PAYABLE left blank -> the formula.
EXPECTED = {
    POLICY_NO: ('CALCULATED', Decimal('5.0000'), Decimal('1499.57'),
                'her rate 0.05; net by the frozen formula (she left it '
                'uncomputed)'),
}
# A HOLD -> HOLD change that only re-words a reason is the CURRENT BUILD
# restating a hold, and the only one this act may absorb is PREDICTED here
# (the s102 review: an open tolerance would list-and-commit a WRONG hold
# cause, e.g. a membership collision caused by a new entry). When this act
# runs BEFORE the rate act, `2800000046893900 000` moves from the pre-s101
# "Unrecognised transaction/plan type 'Fresh Multi-Year'" to the resolver's
# "[MEMBERSHIP] no cell is fully derivable ... no membership entry for HDFC
# ERGO ..." (Fresh Multi-Year is FRESH since s101 and the HDFC set is not
# written yet); after the rate act it is CALCULATED and nothing re-words.
EXPECTED_REWORDED = {
    '2800000046893900 000': ('no membership entry',
                             calc_runs.MULTI_YEAR_HOLD_PREFIX),
}
# What the run moved, for the closing line (a re-run moves nothing).
MOVED = {'n': None}


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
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
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def preconditions():
    say('[0] PRECONDITIONS')
    # The build must have stopped re-pointing group PA to HEALTH.
    got = ingestion.apply_type_of_policy_product_override(
        SME, {'type_of_policy': TYPE_TOKEN})
    if got != SME:
        raise SystemExit(
            'REFUSING: this build re-points %r to %s at the front door - '
            'it predates the s102 correction. Deploy first.' % (TYPE_TOKEN,
                                                                got))
    say('    front door keeps %r on SME: OK' % TYPE_TOKEN)
    qs = list(models.Policy.objects.filter(
        ingestion_batch__cycle_month=CYCLE, policy_no=POLICY_NO))
    if len(qs) != 1:
        raise SystemExit('REFUSING: expected exactly 1 policy %s in the July '
                         'cycle, found %d.' % (POLICY_NO, len(qs)))
    policy = qs[0]
    attrs = policy.product_attributes or {}
    checks = (
        ('product', policy.product, SME),
        ('insurer', policy.insurer, TATA),
        ('type_of_policy', attrs.get('type_of_policy'), TYPE_TOKEN),
        ('net_premium', policy.net_premium, Decimal('30508.47')),
    )
    for label, have, want in checks:
        if have != want:
            raise SystemExit('REFUSING: %s has %s=%r, expected %r - the '
                             'database is not in the state this act was '
                             'written for.' % (POLICY_NO, label, have, want))
    record = getattr(policy, 'commission_record', None)
    state = (record.status if record is not None else '(no record)')
    say('    %s: SME / %s / %s / %s -> record %s' % (
        POLICY_NO, TATA[:20], TYPE_TOKEN, policy.net_premium, state))
    if record is not None and record.status not in (
            models.CommissionStatus.HOLD, models.CommissionStatus.CALCULATED):
        raise SystemExit('REFUSING: record is %s - a terminal record cannot '
                         'be recomputed by this act.' % record.status)
    table = models.MembershipTable.objects.filter(
        product=SME, name=TABLE, is_archived=False,
        effective_month__lte=CYCLE).order_by('-effective_month').first()
    if table is None:
        raise SystemExit('REFUSING: no %s table in force for %s.' % (TABLE,
                                                                     CYCLE))
    say('    %s in force: id=%s effective %s (%d entries)' % (
        TABLE, table.pk, table.effective_month, table.entries.count()))


def act_1_entry(actor):
    say('')
    say('[1] %s: %s WHEN type_of_policy=%r -> %s' % (TABLE, TATA, TYPE_TOKEN,
                                                    ROW))
    result = grid_membership.add_alias(
        SME, TABLE, TATA, ROW, as_of=CYCLE, actor=actor, note=NOTE,
        match_attrs={'type_of_policy': TYPE_TOKEN})
    say('    %s' % ('ADDED' if result.created else 'already present'))
    for note in result.notes:
        say('        note: %s' % note[:160])
    return result.created


def act_2_run_and_diff(actor, before):
    say('')
    say('[2] RECOMPUTE calc_runs.run_cycle(%s)' % CYCLE)
    summary = calc_runs.run_cycle(
        CYCLE, actor=actor,
        note='s102 GPA -> SME GMC/GPA/GTLI (Pooja 2026-08-26 item 1).')
    d = summary.as_dict()
    for k in ('scope', 'computed', 'calculated', 'held', 'to_hold',
              'to_calculated', 'unchanged', 'zero_held', 'remark_held',
              'multi_year_held', 'pa_row_held', 'skipped_total'):
        say('    %-18s %s' % (k, d.get(k)))
    after = snapshot()
    say('')
    say('[3] WHAT MOVED (status / rate / net, or the hold reason)')
    moved = []
    for pk in sorted(set(before) | set(after)):
        x, y = before.get(pk), after.get(pk)
        if x is None or y is None or (
                x['status'], x['net'], x['rate'], x['hold']) != (
                y['status'], y['net'], y['rate'], y['hold']):
            moved.append(pk)
    for pk in moved:
        x, y = before.get(pk, {}), after.get(pk, {})
        pn = (y or x).get('policy_no', '?')
        say('    %-26s %s/%s/%s  ->  %s/%s/%s%s' % (
            pn[:26], x.get('status'), x.get('rate'), money(x.get('net')),
            y.get('status'), y.get('rate'), money(y.get('net')),
            '  [hold reason changed]' if x.get('hold') != y.get('hold')
            else ''))
    if not moved:
        say('    (nothing)')
    MOVED['n'] = len(moved)
    after_by_no = by_policy_no(after)
    moved_nos = {(after.get(pk) or before.get(pk))['policy_no']
                 for pk in moved}
    rc = 0
    say('')
    say('[4] AGAINST THE PREDICTION')
    for pn, (status, rate, net, source) in EXPECTED.items():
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
    reworded = []
    for pk in moved:
        x, y = before.get(pk), after.get(pk)
        if not (x and y and x['status'] == 'HOLD' == y['status']
                and (x['net'], x['rate']) == (y['net'], y['rate'])):
            continue
        fragments = EXPECTED_REWORDED.get(y['policy_no'], ())
        if any(f in y['hold'] for f in fragments):
            reworded.append(y['policy_no'])
            say('    HOLD -> HOLD, reason re-worded as predicted (no money '
                'moved): %s' % y['policy_no'])
        else:
            say('    *** HOLD -> HOLD on %s with an UNPREDICTED reason: %s'
                % (y['policy_no'], y['hold'][:160]))
    unexpected = sorted(moved_nos - set(EXPECTED) - set(reworded))
    if unexpected:
        say('    *** UNEXPECTED movers (not in the prediction): %s ***'
            % unexpected)
        rc = 1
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
    ap = argparse.ArgumentParser(description='s102 group PA -> SME act.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit rows - MUST exist '
                         'in the target database (the act refuses '
                         'otherwise).')
    ap.add_argument('--sandbox', default='',
                    help='Path to a THROWAWAY sqlite copy to rehearse on.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    if opts.sandbox:
        say('SANDBOX: %s' % opts.sandbox)
    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        say('REFUSING: no user %r in this database. Pass --actor with one '
            'of: %s' % (opts.actor, ', '.join(sorted(
                models.User.objects.values_list('username', flat=True)))))
        return 2
    # s102 review: a membership WRITE for July's money is gated like a
    # first-step decision - ADMIN or OPERATIONS - never a viewer or finance
    # account (add_alias itself has no role gate when called directly).
    if not approvals.can_act(getattr(actor, 'role', None),
                             models.APPROVAL_CHAIN[0]):
        say('REFUSING: %s has role %r, which may not write July data '
            '(ADMIN or OPERATIONS).' % (actor.username,
                                        getattr(actor, 'role', None)))
        return 2
    say('ACTOR: %s (%s)' % (actor.username, actor.role))
    pending = pending_migrations()
    if pending:
        say('REFUSING: pending migration(s) %s - migrate first.' %
            ', '.join(pending))
        return 2
    say('MIGRATIONS: none pending')

    before = snapshot()
    say('records in the July cycle: %d' % len(before))
    say('')
    rc = 0
    try:
        with transaction.atomic():
            preconditions()
            act_1_entry(actor)
            rc = act_2_run_and_diff(actor, before)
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
        say('ALREADY IN PLACE - nothing new was written: the entry was '
            'present and no record moved (this re-run added one calc-run '
            'audit row and nothing else).')
    elif opts.apply and rc == 0:
        say('')
        say('APPLIED. On the HOSTED database this act is not finished until '
            'you also run an export + scripts/db_backup.py (the 3-day '
            'recovery window rule).')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
