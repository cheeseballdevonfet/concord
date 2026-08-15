"""THE REMARK-COLUMN MAP ACT (F-8, second half) - put the tracked `remark`
mapping into THIS database's SourceTemplate row.

Writes NOTHING without --apply.

WHY IT EXISTS AS AN ACT SCRIPT. The code half of F-8 shipped in s98:
`source_templates.JULY_HEADERS` now maps `remark -> 'Remark'`. But a tracked
map is CODE and the `SourceTemplate` row is DATA - ingestion reads the ROW.
`manage.py ensure_source_template` is the audited write path for that row, and
it is easy to run against local; running it against HOSTED means setting
DATABASE_URL by hand, which is exactly the step that has now failed three
times at this keyboard. Wrapping it as an act makes it reachable through
`scripts\\hosted_apply.ps1 -Act s98_remark_map_apply.py`, which takes a proven
backup first, dry-runs, asks for a typed APPLY, and clears DATABASE_URL
afterwards.

WHAT IS AT STAKE (F-8 / AUD-E2E-011). `remark_guard` HOLDs a Fire policy
priced on the ASSUMED Preferred row while carrying a remark nothing has read.
It reads `Policy.remark`, which ingestion fills only from
`column_map['remark']`. Until that key is in the ROW, the field is '' by
construction and the guard cannot fire - so a `Fire (Decline)` row prices
12.0000% against the Decline cell's 5.0000%, about three times over, silently.

WHY IT IS SAFE TO RUN BEFORE THE COLUMN EXISTS. `ingestion._get` returns None
for a header the file does not carry, and the only header validation is a
DUPLICATE check that ignores absent labels - so a book without a Remark column
ingests byte-identically. `parse_workbook` strips every header before
matching, so Pooja's `'Remark '` binds to `'Remark'`.

PURELY ADDITIVE. The change is an ADDED key, not a changed one, so
`--update-map` is deliberately NOT passed: if this database ever holds a
DIFFERENT value for `remark`, the command refuses rather than overwriting it,
and that refusal is the correct outcome - a changed mapping steers money and
belongs in a human's hands.

USAGE:
    .venv\\Scripts\\python scripts\\s98_remark_map_apply.py            # dry run
    .venv\\Scripts\\python scripts\\s98_remark_map_apply.py --apply    # local
    .\\scripts\\hosted_apply.ps1 -Act s98_remark_map_apply.py          # hosted
"""
import argparse
import os
import sys
import traceback

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'remark-map-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.core.management import call_command            # noqa: E402
from core import db_target, models, source_templates       # noqa: E402

TEMPLATE = source_templates.JULY_TEMPLATE_NAME
NOTE = ('F-8 / AUD-E2E-011: map the Remark column D-22 settles (Pooja, '
        'WhatsApp 2026-08-14) so remark_guard can read it. Additive; the '
        'July book has no such column and ingests unchanged.')


def say(msg=''):
    print(msg, flush=True)


def show(label):
    row = models.SourceTemplate.objects.filter(name=TEMPLATE).first()
    if row is None:
        say('  %s: NO SUCH TEMPLATE ROW in this database' % label)
        return None
    cmap = row.column_map or {}
    say('  %s: %d keys | remark -> %r'
        % (label, len(cmap), cmap.get('remark')))
    return cmap.get('remark')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true',
                    help='Write it. Without this nothing is written.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit row.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply else 'DRY RUN'))
    say('TEMPLATE: %s' % TEMPLATE)
    say('')

    before = show('BEFORE')
    if before == 'Remark':
        say('')
        say('ALREADY APPLIED - this database already maps remark -> '
            "'Remark'. Nothing to do.")
        return 0
    if before is not None:
        say('')
        say('REFUSING: this database maps remark -> %r, not the tracked '
            "'Remark'. A CHANGED mapping steers which column money is read "
            'from - resolve it by hand, deliberately.' % before)
        return 2

    # The command REFUSES an actor it cannot find (correctly - an audit row
    # must not name a user who does not exist). 'tanish.ahire' is a real user
    # on hosted and not on local, so resolve it here and SAY which way it
    # went, rather than letting the same command work on one database and
    # abort on the other.
    actor = opts.actor
    if actor and not models.User.objects.filter(username=actor).exists():
        say('')
        say('NOTE: no user %r in THIS database - the audit row will carry no '
            'actor. (Expected on local; on hosted it would mean the '
            'username is wrong.)' % actor)
        actor = ''
    say('ACTOR: %s' % (actor or '(none)'))

    rc = 0
    try:
        say('')
        say('ensure_source_template%s' % (' --apply' if opts.apply else ''))
        say('-' * 60)
        call_command('ensure_source_template', template=TEMPLATE,
                     apply=opts.apply, actor=actor, note=NOTE)
        say('-' * 60)
        say('')
        after = show('AFTER ')
        if opts.apply and after != 'Remark':
            say('')
            say('*** THE WRITE DID NOT LAND - remark is still %r. ***'
                % after)
            rc = 1
        elif not opts.apply:
            say('')
            say('DRY RUN COMPLETE - nothing was written.')
    except Exception:                                      # noqa: BLE001
        say('')
        say('ABORTED:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0:
        say('')
        say('APPLIED. On the HOSTED database this act is not finished until '
            'you also run an export + scripts/db_backup.py (the 3-day '
            'recovery window rule) - hosted_apply.ps1 does that for you.')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
