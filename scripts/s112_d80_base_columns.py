r"""s112 D-80 - the margin check reads the BASE column for Go Digit and
Aditya Birla Health. Tanish's GO: chat, 2026-10-06 ("build the wrong month
warning now and other fixes").

SEAM (c). Writes NOTHING without --apply; the dry run shows what it would
change.

WHO DECIDED IT. Pooja, 2026-10-06, item 9, per insurer: "Go Digit IRDA",
"Aditya Birla Base" (correspondence/2026-10-06-pooja-reply-RAW.md lines
40-45). The other four she listed already read the column that carries
everything she named - they do not move.

WHAT IT DOES. The declared layouts (core/recon_statement_maps.py) now read
IRDA_AMT and 'Base Commission Amt'. This act writes that one difference
onto the two stored statement layouts ('RECON-1 GO_DIGIT', 'RECON-1
ABHI_JULY') through recon.save_mapping, the audited route. It changes no
verdict by itself - RE-RUN RECONCILIATION afterwards:
    scripts\recon_cycle_run.py --rerun --apply --actor <admin>
Less counted as received can only ADD holds; no payout figure moves.

BELTS. Each stored row must equal its declaration on every field EXCEPT
the incoming-commission column, and that column must be the one read until
now (TOTAL_AMT / 'Total Comm Amt') - anything else may be an operator's
edit and refuses the whole act. A row already on the new column is a
stated no-op, so a second run is safe.

USAGE:
    .venv\Scripts\python scripts\s112_d80_base_columns.py --actor admin   # dry
    .venv\Scripts\python scripts\s112_d80_base_columns.py --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s112_d80_base_columns.py -ActArgs '--actor','tanish.ahire'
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
    os.environ['CONCORD_SECRET_KEY'] = 's112-d80-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, models, recon                  # noqa: E402
from core import recon_statement_maps                      # noqa: E402

# layout -> the column read until now.
MOVES = {
    'GO_DIGIT': 'TOTAL_AMT',
    'ABHI_JULY': 'Total Comm Amt',
}
KEY = 'incoming_commission'


def say(msg=''):
    print(msg, flush=True)


def same_but_for_incoming(row, mapping):
    """The stored row equals the declaration on every field except the
    incoming-commission column."""
    return (row.insurer_id == mapping.insurer_id
            and row.sheet_name == mapping.sheet_name
            and row.header_row_index == mapping.header_row_index
            and (row.policy_no_prefix or '') == (mapping.policy_no_prefix or '')
            and (row.policy_no_suffix or '') == (mapping.policy_no_suffix or '')
            and (row.policy_no_book_pattern or '')
            == (mapping.policy_no_book_pattern or '')
            and (row.policy_no_statement_pattern or '')
            == (mapping.policy_no_statement_pattern or '')
            and (getattr(row, 'posting_ref_column', '') or '')
            == (getattr(mapping, 'posting_ref_column', '') or '')
            and row.is_active
            and {k: v for k, v in (row.column_map or {}).items() if k != KEY}
            == {k: v for k, v in mapping.column_map.items() if k != KEY})


def main():
    ap = argparse.ArgumentParser(description='s112 D-80 base columns')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s112 D-80 BASE COLUMNS: %s' % ('APPLY - this WRITES' if opts.apply
                                        else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <a user who may edit '
                         'statement layouts>.')
    if actor.role not in (models.Role.ADMIN, models.Role.FINANCE):
        raise SystemExit('REFUSED: %s (%s) - which column the margin check '
                         'reads is a Finance / Admin decision.'
                         % (actor.username, actor.role))

    plan, problems, done = [], [], 0
    for layout, old in MOVES.items():
        mapping, insurer = recon_statement_maps.build_mapping(layout)
        new = mapping.column_map[KEY]
        row = models.MisColumnMapping.objects.filter(name=mapping.name).first()
        if row is None:
            problems.append('%s: no stored layout of that name' % mapping.name)
            continue
        if insurer is None:
            problems.append('%s: pinned insurer missing from the master'
                            % mapping.name)
            continue
        if not same_but_for_incoming(row, mapping):
            problems.append('%s differs from its declaration in more than '
                            'the incoming column - it may carry an '
                            "operator's edit" % mapping.name)
            continue
        current = (row.column_map or {}).get(KEY)
        if current == new:
            done += 1
            say('    already on %-22r %s' % (new, mapping.name))
        elif current == old:
            plan.append((row, old, new))
            say('    %-20s %r -> %r' % (mapping.name, old, new))
        else:
            problems.append('%s reads %r - neither the column read until '
                            'now (%r) nor the decided one (%r)'
                            % (mapping.name, current, old, new))
    if problems:
        say('')
        say('*** REFUSED - nothing written:')
        for p in problems:
            say('    ! %s' % p)
        return 1
    if not plan:
        say('')
        say('NOTHING TO DO - both layouts already read the decided column.')
        return 0

    with transaction.atomic():
        for row, _old, new in plan:
            recon.save_mapping(
                actor, {'column_map': dict(row.column_map, **{KEY: new})},
                instance=row)
        for row, _old, new in plan:
            row.refresh_from_db()
            if row.column_map.get(KEY) != new:
                raise SystemExit('ABORTED: %s did not take the change.'
                                 % row.name)
        if not opts.apply:
            transaction.set_rollback(True)
    say('')
    if not opts.apply:
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    say('APPLIED: %d layout(s) changed, %d already there. NOW RE-RUN '
        'RECONCILIATION (recon_cycle_run.py --rerun).' % (len(plan), done))
    return 0


if __name__ == '__main__':
    sys.exit(main())
