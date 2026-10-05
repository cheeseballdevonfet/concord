r"""s112 NO STATEMENT - record that four insurers sent no July statement
(D-74). Tanish's GO: chat, 2026-10-05.

SEAM (c). Writes NOTHING without --apply; the dry run records inside a
transaction, shows the result, and rolls back.

WHO DECIDED IT. Pooja, 2026-10-05, on the insurers that sent no July
statement: "Keep it for review in the system. We usually hold such
payouts. But if the partner is SAAS and provides us good business we
release the payout for them and then reconcile the data when we receive
the statement. ... Keep the Policies for review and we can give approval
per partner for hold or release". So each such record is put ON HOLD with
the reason on it, and releasing it stays finance's per-partner act on the
Reconciliation screen. This act releases NOTHING.

WHAT IT DOES. For each of the four insurers her 16-Sep mail named - Bajaj
Allianz (8 policies), Zuno (5), Universal Sompo (3), Future Generali (1) -
it calls recon.record_no_statement, the same audited service the
Reconciliation screen's "No statement received" panel calls.

BELTS. The four are found by NAME among the cycle's uncovered insurers
(recon.uncovered_by_insurer - the canonical spelling differs between the
two instances); each must be found exactly once, must NOT have sent a
statement, and must carry exactly the pinned record count. Any drift
refuses the whole act. An insurer already recorded is reported and skipped
(the service itself refuses a second record: nothing is waiting).
Manipal Cigna is deliberately NOT here: it sent its 01-15 July file, so
its four other policies are NOT_FOUND-held by the re-run, not by this.

USAGE:
    .venv\Scripts\python scripts\s112_no_statement.py --actor admin   # dry
    .venv\Scripts\python scripts\s112_no_statement.py --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s112_no_statement.py -ActArgs '--actor','tanish.ahire'
"""
import argparse
import os
import sys
import traceback
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument('--sandbox', default='')
_pre_opts, _ = _pre.parse_known_args()
if _pre_opts.sandbox:
    if os.environ.get('DATABASE_URL'):
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set.')
    _path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(_path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % _path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + _path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's112-nostatement-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, models, recon                  # noqa: E402

CYCLE = date(2026, 7, 1)
# name fragment (lower case) -> the record count her 16-Sep mail named and
# the local read-back of 2026-10-05 confirmed.
EXPECTED = (
    ('bajaj', 8),
    ('zuno', 5),
    ('universal', 3),
    ('future generali', 1),
)
NOTE = ('Insurer has not sent the July statement (Pooja, 3 Sep and 5 Oct '
        '2026). Held for review; release is the per-partner decision of '
        'finance (D-74)')


class _Rollback(Exception):
    pass


def say(msg=''):
    print(msg, flush=True)


def main():
    ap = argparse.ArgumentParser(description='s112 no-statement records')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s112 NO STATEMENT: %s' % ('APPLY - this WRITES' if opts.apply
                                    else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <a user who may import '
                         'insurer statements>.')
    if not recon.can_upload_mis(actor):
        raise SystemExit('REFUSED: %s (%s) may not record a no-statement.'
                         % (actor.username, actor.role))

    groups = recon.uncovered_by_insurer(CYCLE)
    say('')
    say('UNCOVERED insurers for %s (no run evaluated these records):'
        % CYCLE.strftime('%B %Y'))
    for g in groups:
        say('    %-52s %2d record(s)  net %10s  %s'
            % (g['insurer'][:52], g['records'], g['net_payable'],
               'SENT A STATEMENT' if g['has_statement'] else 'no statement'))

    plan, problems, already = [], [], 0
    for fragment, count in EXPECTED:
        hits = [g for g in groups if fragment in g['insurer'].lower()]
        if not hits:
            # Already recorded on an earlier run of this act?
            done = models.ReconciliationRun.objects.filter(
                cycle_month=CYCLE,
                original_filename__istartswith='NO STATEMENT RECEIVED',
                original_filename__icontains=fragment).exists()
            if done:
                already += 1
                say('    already recorded: %s' % fragment)
                continue
            problems.append('%r: no uncovered insurer matches' % fragment)
            continue
        if len(hits) > 1:
            problems.append('%r matches %d insurers' % (fragment, len(hits)))
            continue
        g = hits[0]
        if g['has_statement']:
            problems.append('%s DID send a statement - re-run, do not '
                            'record' % g['insurer'])
        elif g['records'] != count:
            problems.append('%s has %d uncovered record(s), expected %d'
                            % (g['insurer'], g['records'], count))
        elif g['insurer_id'] is None:
            problems.append('%s has no master insurer row' % g['insurer'])
        else:
            plan.append((models.Insurer.objects.get(pk=g['insurer_id']),
                         count))
    if problems:
        say('')
        say('*** REFUSED - the database is not the state this act was '
            'written for:')
        for p in problems:
            say('      ' + p)
        return 1
    if not plan:
        say('')
        say('Nothing to do - all four are already recorded.')
        return 0

    before_open = models.ReconciliationItem.objects.filter(
        cycle_month=CYCLE, hold_state=models.HoldState.OPEN).count()
    try:
        with transaction.atomic():
            say('')
            total = 0
            for insurer, count in plan:
                run, report = recon.record_no_statement(
                    CYCLE, insurer, actor, NOTE)
                if (report['total'], report['not_found'],
                        report['on_hold']) != (count, count, count):
                    raise SystemExit(
                        'run for %s reported %s, expected %d held - '
                        'refusing.' % (insurer.canonical_name, report, count))
                total += count
                say('    RECORDED run %d  %-44s %d record(s) ON HOLD'
                    % (run.pk, insurer.canonical_name[:44], count))
            after_open = models.ReconciliationItem.objects.filter(
                cycle_month=CYCLE, hold_state=models.HoldState.OPEN).count()
            say('')
            say('OPEN holds for the cycle: %d -> %d (+%d)'
                % (before_open, after_open, after_open - before_open))
            if after_open - before_open != total:
                raise SystemExit('expected +%d open holds - refusing.'
                                 % total)
            left = [g for g in recon.uncovered_by_insurer(CYCLE)]
            say('uncovered insurers left: %d %s'
                % (len(left), [g['insurer'][:24] for g in left]))
            if not opts.apply:
                raise _Rollback()
    except _Rollback:
        say('')
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    except SystemExit:
        raise
    except Exception:                                        # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        return 1
    say('')
    say('APPLIED. %d insurer(s) recorded%s; the records sit under Pending '
        'payout holds - release is finance\'s per-partner act.'
        % (len(plan), (' (%d already were)' % already) if already else ''))
    return 0


if __name__ == '__main__':
    sys.exit(main())
