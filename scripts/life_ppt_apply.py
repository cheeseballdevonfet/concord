"""LIFE-PPT-1 - apply Pooja's 2026-08-07 answer (item 2): Life PPT 1-4
takes the PPT 5 slab, "for all months INCLUDING July".

WHAT IT DOES, per affected month (every month holding an ACTIVE LIFE
ppt_band scheme): supersede the active scheme (the audited archive -
grid_loader.supersede_band_scheme, the sole is_archived writer), then
recreate it from the CURRENT declared spec (grid_parse_specs._life_block,
PPT_5 = [1,5]) through grid_loader.ensure_band_scheme - the same code a
book load runs. Cells, versions and memberships are untouched: the book's
rates do not change, only which PPT values bin onto the PPT_5 column.

SEAM (a): a band steers which cell prices a policy - run ONLY under the
session's recorded sign-off. SEAM (c): a real-database write - fresh
`db_backup.py --out <file>` first, and the apply is Tanish's own act.
Exposure today is ZERO on both instances (no LIFE policy is loaded); the
act exists so the FIRST Life book does not hold on a question the client
answered on 2026-08-07.

DRY-RUN BY DEFAULT: prints current schemes and the planned change,
writes nothing.

USAGE:
    .venv\\Scripts\\python scripts\\life_ppt_apply.py                # plan
    .venv\\Scripts\\python scripts\\life_ppt_apply.py --apply --actor admin
    (hosted: set DATABASE_URL first, same as every hosted act)
"""
import argparse
import os
import sys
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'life-ppt-apply-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.contrib.auth import get_user_model             # noqa: E402

from core import grid_loader, grid_parse_specs, models     # noqa: E402

REASON = ("LIFE-PPT-1: PPT 1-4 take the PPT 5 slab - Pooja 2026-08-07 "
          "(grid numbered answers item 2), 'for all months INCLUDING "
          "July'. Spec widened PPT_5 [5,5] -> [1,5]; scheme recreated "
          "from the declared spec.")

# The binning probe the read-back asserts: value -> expected band label.
EXPECT = {0: 'PPT_0', 1: 'PPT_5', 2: 'PPT_5', 3: 'PPT_5', 4: 'PPT_5',
          5: 'PPT_5', 6: 'PPT_6', 9: 'PPT_9', 10: 'PPT_10_14',
          14: 'PPT_10_14', 15: 'PPT_15_PLUS'}


def bin_value(scheme, value):
    """Bin one numeric value against a scheme's intervals (the same
    containment shape rate_resolver._derive_band applies)."""
    v = Decimal(value)
    hits = []
    for i in scheme.intervals.all():
        lo_ok = (i.lower is None
                 or (v >= i.lower if i.lower_inclusive else v > i.lower))
        hi_ok = (i.upper is None
                 or (v <= i.upper if i.upper_inclusive else v < i.upper))
        if lo_ok and hi_ok:
            hits.append(i.label)
    return hits


def show(scheme, tag):
    ivs = ['%s[%s%s,%s%s]' % (
        i.label,
        '>=' if i.lower_inclusive else '>',
        'inf' if i.lower is None else i.lower.normalize(),
        'inf' if i.upper is None else i.upper.normalize(),
        '<=' if i.upper_inclusive else '<')
        for i in scheme.intervals.all().order_by('id')]
    print('  %s scheme pk=%s %s: %s'
          % (tag, scheme.pk, scheme.effective_month, ' '.join(ivs)))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true',
                    help='write (default: dry-run plan, nothing written)')
    ap.add_argument('--actor',
                    help='username for the audit rows (required with '
                         '--apply)')
    args = ap.parse_args()

    target = ('DATABASE_URL' if os.environ.get('DATABASE_URL')
              else 'local sqlite')
    print('database: %s' % target)

    sspec = grid_parse_specs._life_block()['band_schemes'][0]
    ppt5 = [i for i in sspec['intervals'] if i['label'] == 'PPT_5'][0]
    print('declared spec PPT_5: [%s, %s] (the answer says [1, 5])'
          % (ppt5['lower'], ppt5['upper']))
    if ppt5['lower'] != '1' or ppt5['upper'] != '5':
        print('REFUSING: the declared spec does not carry the answer - '
              'this build is stale. git pull first.')
        return 2

    schemes = list(models.BandScheme.objects.filter(
        product=models.ProductLine.LIFE, dimension_name='ppt_band',
        is_archived=False).order_by('effective_month'))
    if not schemes:
        print('REFUSING: no ACTIVE LIFE ppt_band scheme on this database.')
        return 2
    todo = []
    for s in schemes:
        show(s, 'ACTIVE')
        stale = bin_value(s, 3) != ['PPT_5']
        print('    ppt=3 bins to %s -> %s'
              % (bin_value(s, 3) or 'NOTHING (holds)',
                 'NEEDS THE ANSWER APPLIED' if stale else 'already current'))
        if stale:
            todo.append(s)
    print('LIFE policies on this database: %d (exposure today)'
          % models.Policy.objects.filter(
              product=models.ProductLine.LIFE).count())

    if not todo:
        print('NOTHING TO DO: every active scheme already bins PPT 1-4 '
              'onto PPT_5.')
        return 0
    if not args.apply:
        print('\nDRY-RUN: nothing written. Would supersede + recreate %d '
              'scheme(s): %s. Take a fresh backup (db_backup.py --out '
              '<file>), then re-run with --apply --actor <username>.'
              % (len(todo), ', '.join(str(s.effective_month)
                                      for s in todo)))
        return 0
    if not args.actor:
        print('REFUSING: --apply needs --actor <username>.')
        return 2
    actor = get_user_model().objects.filter(username=args.actor).first()
    if actor is None:
        print('REFUSING: no user %r on this database.' % args.actor)
        return 2

    for s in todo:
        grid_loader.supersede_band_scheme(
            actor, models.ProductLine.LIFE, 'ppt_band',
            s.effective_month, REASON)
        print('  superseded pk=%s @%s (audited)' % (s.pk,
                                                    s.effective_month))
        fresh, created = grid_loader.ensure_band_scheme(
            actor, models.ProductLine.LIFE, s.effective_month, sspec)
        print('  recreated  pk=%s @%s created=%s (audited)'
              % (fresh.pk, fresh.effective_month, created))

    # Read the verification back from the DATABASE, not from the loop.
    print('\nread-back (off the database):')
    ok = True
    for s in models.BandScheme.objects.filter(
            product=models.ProductLine.LIFE, dimension_name='ppt_band',
            is_archived=False).order_by('effective_month'):
        show(s, 'ACTIVE')
        for value, expect in sorted(EXPECT.items()):
            got = bin_value(s, value)
            if got != [expect]:
                ok = False
                print('    MISMATCH ppt=%s -> %s (expected %s)'
                      % (value, got, expect))
        print('    all %d probe values bin as the answer says: %s'
              % (len(EXPECT), 'YES' if ok else 'NO - see above'))
    audits = models.AuditLog.objects.filter(
        action__in=['BAND_SCHEME_SUPERSEDED', 'BAND_SCHEME_CREATED'])
    print('band-scheme audit rows (all-time): %d' % audits.count())
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
