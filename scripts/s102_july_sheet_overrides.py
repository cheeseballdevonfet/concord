r"""THE JULY SHEET OVERRIDES - two records set to her sheet figure, as audited
maker-checker EDITs in the approval chain.

SEAM (a) + (c). Writes NOTHING without --apply; the whole transaction rolls
back at the end of a dry run and you still see the full before/after.

THE ANSWERS BEING APPLIED. Pooja, 2026-08-26, the 25-Aug follow-up:
  item 2 - `0239921479` (Group Mediclaim, Tata AIG, Nuarch, Rs 1,63,669):
           the grid's Tata AIG line is 5% (D-16); her sheet has 4%.
           Verbatim: "Follow what we have on master payout sheet for this
           case". Her working: 4% -> gross 5,548.09, GST 998.66, TDS 110.96,
           NET 6,435.78.
  item 3 - `4011/E/448187453/00/000` (Professional Indemnity, ICICI Lombard,
           Bluegrid, Rs 30,000): the liability line on Bluegrid's book is
           12%; her sheet has 15%. Verbatim: "For this case, follow the
           master payout." Her working: 15% -> gross 3,813.56, GST 686.44,
           TDS 76.27, NET 4,423.73.
And her closing rule for everything else, verbatim: "we will go by the rule
of grids for Concord. For a few policies, you might find there is a
difference; there will be a review and post review that hold policy will be
released . E.g multi year policies, Policies where there is conflict in
incoming commission and outgoing commission."

WHY AN EDIT AND NOT A RULE OR A GRID CHANGE. The grid stays the rule (her
closing sentence, and D-16 stands: Group Mediclaim IS the Tata AIG line).
These two are ONE-OFF, THIS-MONTH exceptions she named per policy, which is
precisely what approvals.decide(EDIT) exists for: a maker-checker override of
a single record's money set, refused without a stated reason (DR-2), the
before/after and the reason on the Approval row and the AuditLog row, and
the record STAYS at its step so the chain still signs it. Nothing in
engine.py or any grid cell moves; a rule keyed on a policy number would live
in config forever for a month-long exception.

HOW THE FIGURES ARE MADE. Never by hand: the full money set at her rate
comes from the frozen engine's own public compute_amounts (the same
arithmetic that priced every other record), on the policy's net premium, the
record's own TDS %, the GST % in force on its date, and the partner's GST
registration. The act then REQUIRES the resulting net to equal her sheet
figure to the paise - a mismatch rolls back.

WHAT A RE-RUN DOES. calc_runs never recomputes a record that is in the chain
(current_step set) - the act enqueues each record first when it is not
already at the first step, then EDITs, then runs a whole-cycle recompute
inside the same transaction and REQUIRES both records to keep their edited
figures and nothing else to move. So the s101 re-ingest act's recompute, and
every later run, leaves them alone. A record that is APPROVED, REJECTED or
already past the first step is REFUSED, not edited. ON HOSTED THIS IS
EXPECTED TO FIRE: 39 of local's 40 CALCULATED July records are APPROVED
there under the e2e test-account signatures of 2026-08-14 (WORKLOG s101
follow-on 2), and both of these records are among local's 40 - so the D-E3
decision about those signatures comes BEFORE this act on hosted, not after.
The refusal is whole (SystemExit propagates out of the transaction; nothing
half-written - proven on a copy with one record set APPROVED).

USAGE:
    .venv\Scripts\python scripts\s102_july_sheet_overrides.py --actor <user>          # dry run
    .venv\Scripts\python scripts\s102_july_sheet_overrides.py --actor <user> --apply  # local
    .\scripts\hosted_apply.ps1 -Act s102_july_sheet_overrides.py                       # hosted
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
    os.environ['CONCORD_SECRET_KEY'] = 's102-overrides-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import (approvals, calc_runs, db_target, engine,  # noqa: E402
                  models)

CYCLE = date(2026, 7, 1)
ANSWER_FILE = ('correspondence/'
               'pooja_followup_questions_answers_recieved_26aug2026.md')
# policy_no -> (grid rate the record must carry NOW, her rate, her NET, her
# words, the line they are on)
OVERRIDES = {
    '0239921479': (
        Decimal('5.0000'), Decimal('4'), Decimal('6435.78'),
        'Follow what we have on master payout sheet for this case', 10),
    '4011/E/448187453/00/000': (
        Decimal('12.0000'), Decimal('15'), Decimal('4423.73'),
        'For this case, follow the master payout.', 12),
}
FIRST_STEP = models.APPROVAL_CHAIN[0]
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


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
    rows = {}
    qs = (models.CommissionRecord.objects
          .filter(policy__ingestion_batch__cycle_month=CYCLE)
          .values_list('policy_id', 'policy__policy_no', 'status',
                       'net_payable', 'rate_used', 'hold_reason',
                       'current_step'))
    for pk, policy_no, status, net, rate, hold, step in qs:
        rows[pk] = {'policy_no': policy_no, 'status': status, 'net': net,
                    'rate': rate, 'hold': (hold or ''), 'step': step or ''}
    return rows


def pending_migrations():
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def reason_for(policy_no, words, line):
    return ('s102 July sheet override (Pooja, 2026-08-26, %s line %d, '
            'verbatim "%s"): %s priced by the grid; for THIS July record her '
            'master payout sheet figure applies. Figures from '
            'engine.compute_amounts at her rate; the grid stays the rule '
            '(her closing note the same day).' % (ANSWER_FILE, line, words,
                                                   policy_no))


def find_record(policy_no):
    qs = list(models.Policy.objects.filter(
        ingestion_batch__cycle_month=CYCLE, policy_no=policy_no))
    if len(qs) != 1:
        raise SystemExit('REFUSING: expected exactly 1 policy %s in the July '
                         'cycle, found %d.' % (policy_no, len(qs)))
    policy = qs[0]
    record = getattr(policy, 'commission_record', None)
    if record is None:
        raise SystemExit('REFUSING: %s has no commission record.' % policy_no)
    return policy, record


def act_1_edit(actor, policy_no, grid_rate, her_rate, her_net, words, line):
    say('')
    say('[1] %s: grid %s -> her sheet %s%% (net %s)' % (
        policy_no, grid_rate, her_rate, money(her_net)))
    policy, record = find_record(policy_no)
    if record.status != models.CommissionStatus.CALCULATED:
        raise SystemExit(
            'REFUSING: %s is %s, not CALCULATED - an EDIT can only correct an '
            'in-flight record. (APPROVED here = the 2026-08-14 e2e rehearsal '
            'signatures on hosted; that state needs its own decision.)'
            % (policy_no, record.status))
    if record.rate_used != grid_rate:
        raise SystemExit(
            'REFUSING: %s carries rate %s, expected the grid figure %s - the '
            'database is not in the state this act was written for.'
            % (policy_no, record.rate_used, grid_rate))
    if record.current_step and record.current_step != FIRST_STEP:
        raise SystemExit(
            'REFUSING: %s is already at step %s - someone has signed it; '
            'this act corrects records at the first step only.'
            % (policy_no, record.current_step))
    partner = policy.partner
    as_of = policy.issue_date or policy.start_date
    config = engine.resolve_config(as_of)
    tds_pct = config.tds_pct.get(partner.tds_basis)
    if tds_pct is None or record.tds_pct != tds_pct:
        raise SystemExit(
            'REFUSING: %s TDS on record %s vs config %s as of %s.'
            % (policy_no, record.tds_pct, tds_pct, as_of))
    amounts = engine.compute_amounts(
        net_premium=policy.net_premium, referral_rate=her_rate,
        tds_pct=tds_pct, gst_pct=config.gst_pct,
        gst_registered=partner.gst_registered)
    say('    engine.compute_amounts(%s, %s%%, tds %s, gst %s, registered=%s)'
        % (policy.net_premium, her_rate, tds_pct, config.gst_pct,
           partner.gst_registered))
    say('    -> gross %s  gst %s  final %s  tds %s  NET %s' % (
        money(amounts['gross_referral']), money(amounts['gst_amount']),
        money(amounts['final_referral']), money(amounts['tds_amount']),
        money(amounts['net_payable'])))
    if amounts['net_payable'] != her_net:
        raise SystemExit(
            'REFUSING: the engine at %s%% gives net %s; her sheet says %s. '
            'Her working and ours differ - do not apply, ask.'
            % (her_rate, amounts['net_payable'], her_net))
    say('    matches her sheet NET %s to the paise' % money(her_net))
    if not record.current_step:
        approvals.enqueue(record, actor=actor)
        say('    enqueued at %s (audited: approval_enqueue)' % FIRST_STEP)
    else:
        say('    already at %s' % record.current_step)
    edits = {
        'rate_used': str(her_rate.quantize(Decimal('0.0001'))),
        'gross_referral': str(amounts['gross_referral']),
        'gst_amount': str(amounts['gst_amount']),
        'final_referral': str(amounts['final_referral']),
        'tds_pct': str(record.tds_pct),
        'tds_amount': str(amounts['tds_amount']),
        'net_payable': str(amounts['net_payable']),
    }
    record, approval = approvals.decide(
        record, actor, models.ApprovalDecision.EDIT,
        comment=reason_for(policy_no, words, line), edits=edits)
    record.refresh_from_db()
    say('    EDIT applied: Approval id=%s step=%s; record now %s %s / net %s'
        % (approval.pk, approval.step, record.status, record.rate_used,
           money(record.net_payable)))
    return record.pk


def act_2_rerun_and_diff(actor, before, edited_pks):
    say('')
    say('[2] RECOMPUTE calc_runs.run_cycle(%s) - the edited records must '
        'be left alone' % CYCLE)
    summary = calc_runs.run_cycle(
        CYCLE, actor=actor,
        note='s102 July sheet overrides: re-run proof that in-chain '
             'edits survive.')
    d = summary.as_dict()
    for k in ('scope', 'computed', 'calculated', 'held', 'to_hold',
              'to_calculated', 'unchanged', 'zero_held', 'remark_held',
              'multi_year_held', 'pa_row_held', 'skipped_total', 'skipped'):
        say('    %-18s %s' % (k, d.get(k)))
    after = snapshot()
    rc = 0
    say('')
    say('[3] WHAT MOVED (status / rate / net / step, or the hold reason)')
    moved = []
    for pk in sorted(set(before) | set(after)):
        x, y = before.get(pk), after.get(pk)
        if x is None or y is None or (
                x['status'], x['net'], x['rate'], x['hold'], x['step']) != (
                y['status'], y['net'], y['rate'], y['hold'], y['step']):
            moved.append(pk)
    for pk in moved:
        x, y = before.get(pk, {}), after.get(pk, {})
        pn = (y or x).get('policy_no', '?')
        say('    %-26s %s/%s/%s/%s  ->  %s/%s/%s/%s' % (
            pn[:26], x.get('status'), x.get('rate'), money(x.get('net')),
            x.get('step') or '-', y.get('status'), y.get('rate'),
            money(y.get('net')), y.get('step') or '-'))
    say('')
    say('[4] AGAINST THE PREDICTION')
    edited_policy_pks = set()
    for pn, (_grid, her_rate, her_net, _w, _l) in OVERRIDES.items():
        y = next((r for r in after.values() if r['policy_no'] == pn), None)
        if y is None:
            say('    %-26s MISSING  ***' % pn)
            rc = 1
            continue
        pk = next(k for k, r in after.items() if r['policy_no'] == pn)
        edited_policy_pks.add(pk)
        ok = (y['status'] == 'CALCULATED'
              and y['rate'] == her_rate.quantize(Decimal('0.0001'))
              and y['net'] == her_net and y['step'] == FIRST_STEP)
        say('    %-26s %s/%s/%s at %s  expected CALCULATED/%s/%s at %s  %s'
            % (pn[:26], y['status'], y['rate'], money(y['net']),
               y['step'] or '-', her_rate.quantize(Decimal('0.0001')),
               money(her_net), FIRST_STEP, 'OK' if ok else '*** DIFFERS ***'))
        if not ok:
            rc = 1
    reworded = []
    for pk in moved:
        if pk in edited_policy_pks or pk not in before or pk not in after:
            continue
        x, y = before[pk], after[pk]
        if not (x['status'] == 'HOLD' == y['status']
                and (x['net'], x['rate'], x['step']) == (
                    y['net'], y['rate'], y['step'])):
            continue
        fragments = EXPECTED_REWORDED.get(y['policy_no'], ())
        if any(f in y['hold'] for f in fragments):
            reworded.append(y['policy_no'])
            say('    HOLD -> HOLD, reason re-worded as predicted (no money '
                'moved): %s' % y['policy_no'])
        else:
            say('    *** HOLD -> HOLD on %s with an UNPREDICTED reason: %s'
                % (y['policy_no'], y['hold'][:160]))
    unexpected = sorted(before[pk]['policy_no'] for pk in moved
                        if pk not in edited_policy_pks and pk in before
                        and before[pk]['policy_no'] not in reworded)
    if unexpected:
        say('    *** UNEXPECTED movers: %s ***' % unexpected)
        rc = 1
    else:
        say('    nothing else in the cycle moved: OK')
    say('')
    say('    payable net: %s -> %s' % (
        money(sum((r['net'] or 0) for r in before.values()
                  if r['status'] == 'CALCULATED')),
        money(sum((r['net'] or 0) for r in after.values()
                  if r['status'] == 'CALCULATED'))))
    return rc


def main():
    ap = argparse.ArgumentParser(description='s102 July sheet overrides.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the Approval + AuditLog rows '
                         '- MUST exist and must be allowed to act at the '
                         'first approval step (ADMIN or OPERATIONS).')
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
    if not approvals.can_act(getattr(actor, 'role', None), FIRST_STEP):
        say('REFUSING: %s has role %r, which may not act at %s.' % (
            actor.username, getattr(actor, 'role', None), FIRST_STEP))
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
    rc = 0
    try:
        with transaction.atomic():
            edited = []
            for pn, (grid, her_rate, her_net, words, line) in (
                    OVERRIDES.items()):
                edited.append(act_1_edit(actor, pn, grid, her_rate, her_net,
                                         words, line))
            rc = act_2_rerun_and_diff(actor, before, edited)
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

    if opts.apply and rc == 0:
        say('')
        say('APPLIED. Both records sit at %s with her figures and the EDIT '
            'reason on their Approval + AuditLog rows; the chain still signs '
            'them. On the HOSTED database this act is not finished until you '
            'also run an export + scripts/db_backup.py.' % FIRST_STEP)
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
