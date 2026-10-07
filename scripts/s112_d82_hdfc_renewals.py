r"""s112 D-82 - an HDFC ERGO renewal not marked as a deductible plan is on
the four non-deductible rows. Tanish's GO: chat, 2026-10-06 ("u got all
permisions"), on the answer he relayed 2026-10-07.

SEAM (a) + (c). Writes NOTHING without --apply; the dry run does every write
inside a transaction, shows the result, and rolls back.

WHO DECIDED IT. Pooja, WhatsApp 2026-10-07 08:33, "correct" to "HDFC ERGO
renewals: we pay 2.8% unless the policy is marked as a deductible plan"
(correspondence/2026-10-07-pooja-whatsapp-answers-RAW.md).

WHAT IT DOES. Adds the ONE declared pair (grid_name_maps._HEALTH_D82) to
every live `health_rate_row` table through grid_membership.add_alias - the
audited route. It prices NOTHING. RE-PRICE afterwards, belted by her sheet,
then re-run reconciliation:
    scripts\reprice_against_sheet.py --cycle 2026-07 --apply --actor <admin>
    scripts\recon_cycle_run.py --rerun --apply --actor <admin>

BELTS. Exactly one D-82 pair must be declared; a table that already carries
it is a stated no-op; the membership service refuses anything ambiguous.

USAGE:
    .venv\Scripts\python scripts\s112_d82_hdfc_renewals.py --actor admin   # dry
    .venv\Scripts\python scripts\s112_d82_hdfc_renewals.py --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s112_d82_hdfc_renewals.py -ActArgs '--actor','tanish.ahire'
"""
import argparse
import os
import sys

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
    os.environ['CONCORD_SECRET_KEY'] = 's112-d82-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, grid_membership, grid_name_maps  # noqa: E402
from core import models                                    # noqa: E402

H = models.ProductLine.HEALTH
TABLE = 'health_rate_row'
NOTE = ('D-82: Pooja 2026-10-07 (WhatsApp) "correct" - HDFC ERGO renewals '
        'pay the non-deductible rate unless marked as a deductible plan')


def say(msg=''):
    print(msg, flush=True)


def main():
    ap = argparse.ArgumentParser(description='s112 D-82 HDFC renewals')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s112 D-82 HDFC RENEWALS: %s' % ('APPLY - this WRITES' if opts.apply
                                         else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <a finance or admin user>.')
    if actor.role not in (models.Role.ADMIN, models.Role.FINANCE):
        raise SystemExit('REFUSED: %s (%s) - a rate-row rule is a Finance / '
                         'Admin act.' % (actor.username, actor.role))

    pairs = [p for p in grid_name_maps.PAIRS
             if p.table == TABLE and 'deductible_plan' in (p.match_attrs or {})]
    if len(pairs) != 1:
        raise SystemExit('REFUSED: expected the 1 declared D-82 pair, found '
                         '%d.' % len(pairs))
    pair = pairs[0]
    tables = list(models.MembershipTable.objects
                  .filter(product=H, name=TABLE, is_archived=False)
                  .order_by('effective_month'))
    if not tables:
        raise SystemExit('REFUSED: no live %s table.' % TABLE)

    added = 0
    with transaction.atomic():
        for table in tables:
            result = grid_membership.add_alias(
                H, TABLE, pair.source_key, pair.member_value,
                as_of=table.effective_month, actor=actor, note=NOTE,
                match_attrs=dict(pair.match_attrs),
                alternatives=tuple(pair.alternatives))
            if result.table.pk != table.pk:
                raise SystemExit(
                    'REFUSED: the in-force table for %s is %s, not %s.'
                    % (table.effective_month, result.table.pk, table.pk))
            added += int(result.created)
            say('    %s  table %d (%s): %s WHEN %s -> %s'
                % ('ADDED          ' if result.created else 'already present',
                   table.pk, table.effective_month, pair.source_key[:24],
                   dict(pair.match_attrs),
                   sorted((pair.member_value,) + tuple(pair.alternatives))))
            for note in getattr(result, 'notes', None) or ():
                say('        note: %s' % str(note)[:200])
        if not opts.apply:
            transaction.set_rollback(True)
    say('')
    if not opts.apply:
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    say('APPLIED: the pair added to %d table(s), already on %d. NOW RE-PRICE '
        '(reprice_against_sheet.py), then re-run reconciliation.'
        % (added, len(tables) - added))
    return 0


if __name__ == '__main__':
    sys.exit(main())
