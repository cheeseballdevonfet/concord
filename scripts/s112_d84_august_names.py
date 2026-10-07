r"""s112 D-84 - three names the August file is the first to carry. Tanish's
GO: chat, 2026-10-07 ("take up what u can do next.. dont bother me").

SEAM (a) + (c). Writes NOTHING without --apply; the dry run does every write
inside a transaction, shows the result, and rolls back.

WHO DECIDED IT. Nobody new - each is an answer already on record:
  1. Shriram on SME is Category A. Pooja 2026-08-11, answer 23, "Cat A.
     added in new grid attached." (correspondence/11jul2026_mail.md:61).
  2. ICICI Lombard "Burglary Insurance" takes the SME BURGLARY row - the
     Type of policy column names it (her 2026-08-12 rule).
  3. "HDFC Life Insurance Company Limited" is the insurer the master holds
     as "HDFC Life" - a spelling, added as an insurer alias.

WHAT IT DOES. Adds the two declared pairs (grid_name_maps._SME_D84_CATEGORY
and _SME_D84_SUB_LINE) to every live table of their name through
grid_membership.add_alias, and the one insurer alias through
insurers.add_alias - the audited routes. It prices NOTHING and touches no
July policy: July carries no Shriram SME policy, no ICICI Lombard burglary
policy and no HDFC Life row (the belt below REFUSES if it does).

USAGE:
    .venv\Scripts\python scripts\s112_d84_august_names.py --actor admin   # dry
    .venv\Scripts\python scripts\s112_d84_august_names.py --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s112_d84_august_names.py -ActArgs '--actor','tanish.ahire'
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
    os.environ['CONCORD_SECRET_KEY'] = 's112-d84-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import db_target, grid_membership, grid_name_maps  # noqa: E402
from core import ingestion, insurers, models               # noqa: E402

S = models.ProductLine.SME
NOTE = ('D-84: names the August file is the first to carry - Shriram is SME '
        'Cat A (Pooja 2026-08-11 answer 23); ICICI Lombard Burglary '
        'Insurance is the BURGLARY row (Type of policy names it)')
LIFE_INSURER = 'HDFC Life'
LIFE_SPELLING = 'HDFC Life Insurance Company Limited'


def say(msg=''):
    print(msg, flush=True)


def d84_pairs():
    return [p for p in grid_name_maps.PAIRS if p.provenance.startswith('D-84')]


def policies_moved(pairs):
    """Policies already on the book that these pairs would start pricing -
    the act is for names NO loaded policy carries, so any hit refuses."""
    hits = []
    for pair in pairs:
        qs = models.Policy.objects.filter(product=S, insurer=pair.source_key)
        want = (pair.match_attrs or {}).get('type_of_policy')
        for policy in qs:
            have = (policy.product_attributes or {}).get('type_of_policy')
            if want is None or (have or '').strip() == want:
                hits.append('%s (%s, %s)' % (policy.policy_no, pair.source_key,
                                             have or '-'))
    return hits


def main():
    ap = argparse.ArgumentParser(description='s112 D-84 August names')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s112 D-84 AUGUST NAMES: %s' % ('APPLY - this WRITES' if opts.apply
                                        else 'DRY RUN - nothing is kept'))
    actor = models.User.objects.filter(username=opts.actor).first() \
        if opts.actor else None
    if actor is None:
        raise SystemExit('REFUSED: needs --actor <a finance or admin user>.')
    if actor.role not in (models.Role.ADMIN, models.Role.FINANCE):
        raise SystemExit('REFUSED: %s (%s) - a name map is a Finance / Admin '
                         'act.' % (actor.username, actor.role))

    pairs = d84_pairs()
    if len(pairs) != 2:
        raise SystemExit('REFUSED: expected the 2 declared D-84 pairs, found '
                         '%d.' % len(pairs))
    moved = policies_moved(pairs)
    if moved:
        raise SystemExit('REFUSED: %d loaded policy(ies) already carry these '
                         'names and would re-price - that needs its own '
                         're-price act: %s' % (len(moved), '; '.join(moved)))
    insurer = models.Insurer.objects.filter(
        canonical_name=LIFE_INSURER).first()
    if insurer is None:
        raise SystemExit('REFUSED: the insurer master has no %r.'
                         % LIFE_INSURER)

    added = 0
    with transaction.atomic():
        for pair in pairs:
            tables = list(models.MembershipTable.objects
                          .filter(product=pair.product, name=pair.table,
                                  is_archived=False)
                          .order_by('effective_month'))
            if not tables:
                raise SystemExit('REFUSED: no live %s table.' % pair.table)
            for table in tables:
                result = grid_membership.add_alias(
                    pair.product, pair.table, pair.source_key,
                    pair.member_value, as_of=table.effective_month,
                    actor=actor, note=NOTE,
                    match_attrs=dict(pair.match_attrs),
                    alternatives=tuple(pair.alternatives))
                if result.table.pk != table.pk:
                    raise SystemExit(
                        'REFUSED: the in-force table for %s is %s, not %s.'
                        % (table.effective_month, result.table.pk, table.pk))
                added += int(result.created)
                say('    %s  %s table %d (%s): %s %s -> %s'
                    % ('ADDED          ' if result.created
                       else 'already present', pair.table, table.pk,
                       table.effective_month, pair.source_key[:30],
                       dict(pair.match_attrs) or '', pair.member_value))
                for note in getattr(result, 'notes', None) or ():
                    say('        note: %s' % str(note)[:200])

        resolved = ingestion.resolve_insurer(LIFE_SPELLING)
        if resolved is not None and resolved.pk == insurer.pk:
            say('    already present  insurer alias: %s -> %s'
                % (LIFE_SPELLING, insurer.canonical_name))
        elif resolved is not None:
            raise SystemExit('REFUSED: %r already resolves to %r.'
                             % (LIFE_SPELLING, resolved.canonical_name))
        else:
            insurers.add_alias(insurer, LIFE_SPELLING, actor=actor)
            added += 1
            say('    ADDED            insurer alias: %s -> %s'
                % (LIFE_SPELLING, insurer.canonical_name))
        if not opts.apply:
            transaction.set_rollback(True)
    say('')
    if not opts.apply:
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    say('APPLIED: %d write(s). No policy is re-priced by this act.' % added)
    return 0


if __name__ == '__main__':
    sys.exit(main())
