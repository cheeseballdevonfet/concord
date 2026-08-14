"""G-5: archive superseded DocumentConfig rows that are still ACTIVE.

THE DEFECT. `document_config._resolve` picks
`.order_by('-effective_month', '-id').first()`. Local carries TWO unarchived
`HOME_STATE_CODE` rows on the SAME effective month - id=1 value `27`
(a dev fixture) and id=2 value `19` (the correct one, per the GST certificate
read first-hand 2026-08-06). `19` wins ONLY because it happens to hold the
higher id. That is a tiebreak, not a decision: a restore or a re-seed that
re-sequenced ids would silently flip the GST home state on every outbound
document, and no one would see it happen.

WHAT THIS CHANGES TODAY: nothing. The resolver's answer before and after is
identical, and the script REFUSES to run if that is not true. It removes the
accident, not the answer.

WHAT THIS DOES NOT DO: decide C-01. Kolkata `19` vs Mumbai `27` is CONTESTED
and stays contested. If the answer turns out to be Mumbai, the correct move is
a NEW versioned, audited row - never resurrecting a dev fixture that happens
to hold the right number. Archiving the fixture makes that path the only path.

USAGE:
    .venv\\Scripts\\python scripts\\fix_stale_document_config.py           # dry run
    .venv\\Scripts\\python scripts\\fix_stale_document_config.py --apply
"""
import argparse
import os
import sys
from collections import defaultdict

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'stale-config-act-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, document_config, models        # noqa: E402

NOTE = ('G-5: superseded row archived so the in-force value stops depending '
        'on an id tiebreak. Does not decide C-01.')


def say(m=''):
    print(m, flush=True)


def resolved_now(keys, as_of):
    return {k: document_config._resolve(k, as_of) for k in keys}


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    actor = models.User.objects.filter(username=opts.actor).first()

    live = list(models.DocumentConfig.objects.filter(is_archived=False))
    by_key = defaultdict(list)
    for row in live:
        by_key[row.key].append(row)

    # Only rows sharing the winning month can be shadowed by a tiebreak; an
    # older month is legitimately superseded by date and must be left alone.
    dupes = {}
    for key, rows in by_key.items():
        top = max(r.effective_month for r in rows)
        same = [r for r in rows if r.effective_month == top]
        if len(same) > 1:
            dupes[key] = sorted(same, key=lambda r: -r.id)

    say('')
    say('ACTIVE DocumentConfig rows: %d across %d keys'
        % (len(live), len(by_key)))
    if not dupes:
        say('No key has two active rows on its newest month - nothing to do.')
        return 0

    as_of = max(r.effective_month for r in live)
    before = resolved_now(sorted(by_key), as_of)

    say('')
    say('KEYS WITH A TIEBREAK (newest month, >1 active row):')
    to_archive = []
    for key, rows in dupes.items():
        winner = rows[0]                      # -id, same effective_month
        say('  %s @ %s' % (key, winner.effective_month))
        for r in rows:
            tag = 'WINS (highest id)' if r is winner else 'shadowed -> ARCHIVE'
            say('     id=%-4s value=%-38s %s' % (r.id, str(r.value)[:38], tag))
            if r is not winner:
                to_archive.append(r)

    rc = 0
    with transaction.atomic():
        for row in to_archive:
            row.is_archived = True
            row.save(update_fields=['is_archived'])
            models.AuditLog.objects.create(
                actor=actor, action='DOCUMENT_CONFIG_ARCHIVED',
                entity_type='DocumentConfig', entity_id=str(row.pk),
                before_values={'key': row.key, 'value': str(row.value),
                               'effective_month': str(row.effective_month),
                               'is_archived': False},
                after_values={'is_archived': True, 'note': NOTE})

        after = resolved_now(sorted(by_key), as_of)
        say('')
        say('RESOLVED VALUE, BEFORE vs AFTER:')
        drifted = []
        for key in sorted(before):
            b, a = before[key], after[key]
            same = str(b) == str(a)
            say('  %-20s %-30s -> %-30s %s'
                % (key, str(b)[:30], str(a)[:30],
                   'unchanged' if same else '*** CHANGED ***'))
            if not same:
                drifted.append(key)

        if drifted:
            say('')
            say('REFUSING: archiving moved the in-force value for %s. This '
                'script exists to remove an ACCIDENT, never to change an '
                'answer. Rolling back.' % ', '.join(drifted))
            transaction.set_rollback(True)
            return 1

        say('')
        say('%d row(s) archived, %d resolved values unchanged.'
            % (len(to_archive), len(before)))
        if not opts.apply:
            transaction.set_rollback(True)
            say('DRY RUN COMPLETE - rolled back. Nothing above was kept.')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
