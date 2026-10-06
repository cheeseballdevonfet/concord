r"""s112 D-79 - record finance's confirmation on the three OD-only motor
policies, so they price on the sheet's OD. Tanish's GO: chat, 2026-10-06
("build the wrong month warning now and other fixes").

SEAM (c). Writes NOTHING without --apply; the dry run records inside a
transaction, shows the result, and rolls back.

WHO DECIDED IT. Pooja, three times - 2026-09-09, 2026-10-05, and
2026-10-06 item 6, "Correct.", to the sentence that carried the Rs 742.46
and its cause (correspondence/2026-10-06-pooja-reply-RAW.md line 31): the
three pay on the sheet's OD amounts as they stand.

WHAT IT DOES. For `2302208785952800000`, `2302208792083300000` and
`D280319913` it records policy_facts.OD_BASE_CONFIRMED = the policy's own
stored od_amount, through the one audited writer. It prices NOTHING -
RE-PRICE afterwards, belted by her sheet, then re-run reconciliation:
    scripts\reprice_against_sheet.py --cycle 2026-07 --apply --actor <admin>
    scripts\recon_cycle_run.py --rerun --apply --actor <admin>

BELTS. Each number must name exactly one July policy; that policy must be
motor, with a stored OD above its net premium, and its record must be on
HOLD on the OD-above-net reason (or already confirmed - a stated no-op).
The set of policies that hold stops must be exactly these three. Any drift
refuses the whole act.

USAGE:
    .venv\Scripts\python scripts\s112_d79_od_policies.py --actor admin   # dry
    .venv\Scripts\python scripts\s112_d79_od_policies.py --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s112_d79_od_policies.py -ActArgs '--actor','tanish.ahire'
"""
import argparse
import os
import re
import sys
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
    os.environ['CONCORD_SECRET_KEY'] = 's112-d79-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, models, policy_facts           # noqa: E402

CYCLE = date(2026, 7, 1)
# letters-and-digits form -> as her sheet spells it
THREE = ('2302208785952800000', '2302208792083300000', 'D280319913')
MARK = 'EXCEEDS its net premium'


def say(msg=''):
    print(msg, flush=True)


def _key(policy_no):
    return re.sub(r'[^A-Z0-9]', '', (policy_no or '').upper())


def main():
    ap = argparse.ArgumentParser(description='s112 D-79 OD policies')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s112 D-79 OD POLICIES: %s' % ('APPLY - this WRITES' if opts.apply
                                       else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <a finance or admin user>.')
    if actor.role not in (models.Role.ADMIN, models.Role.FINANCE):
        raise SystemExit('REFUSED: %s (%s) - confirming a pricing base is a '
                         'Finance / Admin act.' % (actor.username, actor.role))

    july = list(models.Policy.objects
                .filter(ingestion_batch__cycle_month=CYCLE)
                .select_related('partner', 'commission_record'))
    by_key = {}
    for p in july:
        by_key.setdefault(_key(p.policy_no), []).append(p)

    problems, plan, done = [], [], 0
    for number in THREE:
        hits = by_key.get(number, [])
        if len(hits) != 1:
            problems.append('%s names %d July policies, expected 1'
                            % (number, len(hits)))
            continue
        p = hits[0]
        rec = getattr(p, 'commission_record', None)
        if (p.product != models.ProductLine.MOTOR or p.od_amount is None
                or p.net_premium is None or p.od_amount <= p.net_premium):
            problems.append('%s is not a motor policy with an OD above its '
                            'net premium (od %s, net %s)'
                            % (p.policy_no, p.od_amount, p.net_premium))
            continue
        if policy_facts.od_base_confirmed(p):
            done += 1
            say('    already confirmed: %s (od %s)' % (p.policy_no, p.od_amount))
            continue
        if (rec is None or rec.status != models.CommissionStatus.HOLD
                or MARK not in (rec.hold_reason or '')):
            problems.append('%s is not on the OD-above-net hold (record %s)'
                            % (p.policy_no, rec and rec.status))
            continue
        plan.append(p)
        say('    %-24s %-34s od %10s  net %10s'
            % (p.policy_no, p.partner.name[:34], p.od_amount, p.net_premium))

    others = sorted(
        p.policy_no for p in july
        if _key(p.policy_no) not in THREE
        and getattr(p, 'commission_record', None) is not None
        and MARK in (p.commission_record.hold_reason or ''))
    if others:
        problems.append('other policies are on the same hold and are NOT '
                        'part of the decision: %s' % ', '.join(others))
    if problems:
        say('')
        say('*** REFUSED - nothing written:')
        for line in problems:
            say('    ! %s' % line)
        return 1
    if not plan:
        say('')
        say('NOTHING TO DO - all three already carry the confirmation.')
        return 0

    with transaction.atomic():
        for p in plan:
            policy_facts.confirm(p, policy_facts.OD_BASE_CONFIRMED,
                                 str(p.od_amount), actor)
        for p in plan:
            p.refresh_from_db()
            if not policy_facts.od_base_confirmed(p):
                raise SystemExit('ABORTED: %s did not take the confirmation.'
                                 % p.policy_no)
        if not opts.apply:
            transaction.set_rollback(True)
    say('')
    if not opts.apply:
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    say('APPLIED: %d confirmation(s) recorded, %d already there. NOW '
        'RE-PRICE (reprice_against_sheet.py), then re-run reconciliation.'
        % (len(plan), done))
    return 0


if __name__ == '__main__':
    sys.exit(main())
