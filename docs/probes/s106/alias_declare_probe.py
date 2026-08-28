"""GATE 1 PROBE - ALIAS-DECLARE-1 (docs/SPRINT_TRUST_AND_FIX_PLAN.md 3g).

PROVES THE DEFECT IS REAL, BY EXECUTION, BEFORE ANYTHING IS BUILT.

THE DEFECT UNDER TEST
    Membership entries reach a table two ways: created by the book load, or
    added by a one-off audited act applying a client answer. The documented
    per-month re-run, `manage.py map_grid_names`, replays ONLY what is
    declared in `core.grid_name_maps.PAIRS`. Any alias applied as a one-off
    act and never added to PAIRS is therefore LOST at the next month's book
    load and is NOT restored by the documented recovery step.

WHY IT MATTERS
    The undeclared entries are the client's own answers (D-15 / D-16 / D-18 /
    D-37). Losing them does not pay a wrong number - the affected records
    HOLD, which is fail-safe - but a recorded, already-answered client
    decision silently leaves the platform, and the likeliest way anyone
    notices is by re-asking the client something already answered.

THE CONTROL - this is what makes the probe trustworthy
    `health_rate_row` carries 22 one-off alias acts and ALL 22 ARE declared
    in PAIRS. If this probe ever reports health as undeclared too, the probe
    is broken, not the data: the finding is that SOME tables are covered and
    others are not. A probe that condemns everything discriminates nothing.

EXIT CODES
    1 = RED. Undeclared aliases exist (the defect is real, today).
    0 = GREEN. Every applied alias is declared; a month rollover would
        restore all of them. This is what GATE 3 must produce, with the
        control still passing.

READ-ONLY. Opens the database through Django's ORM and writes nothing. Run:
    .venv\\Scripts\\python docs\\probes\\s106\\alias_declare_probe.py
"""
import os
import sys
from collections import defaultdict
from decimal import Decimal

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..', '..'))
sys.path.insert(0, os.path.join(_ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

import django  # noqa: E402
django.setup()

from core import grid_name_maps, models  # noqa: E402

# Tables whose aliases are known-covered today. They are the CONTROL: the
# probe must keep reporting 0 undeclared for these, or it is not measuring
# what it claims to.
CONTROL_TABLES = ('health_rate_row', 'travel_insurer_allowlist')


def applied_aliases():
    """{(table, effective_month): {(source_key, member_value, note)}} from the
    AUDIT TRAIL - what a human actually applied, not what the book created.

    Reads `after_values` (the audit row's own payload). NOTE: an earlier
    version of this probe keyed off `AuditLog.object_repr`, a field that does
    not exist on this model, and silently reported ZERO alias acts for every
    table while 68 rows plainly existed. It was caught only because the
    control contradicted itself. Hence: assert the shape.
    """
    rows = models.AuditLog.objects.filter(action='MEMBERSHIP_ALIAS_ADDED')
    total = rows.count()
    if not total:
        raise SystemExit('PROBE BROKEN: no MEMBERSHIP_ALIAS_ADDED rows at all '
                         '- either the audit trail is empty or the action '
                         'name changed. Refusing to report a clean result.')
    out = defaultdict(set)
    seen_keys = 0
    for a in rows:
        av = a.after_values or {}
        table, month = av.get('table'), av.get('effective_month')
        key = av.get('source_key')
        if key:
            seen_keys += 1
        out[(table, month)].add(
            (key, av.get('member_value'),
             _values_sig(av.get('member_value'), av.get('alternatives')),
             _attrs_sig(av.get('match_attrs')),
             (av.get('note') or '')[:52]))
    if not seen_keys:
        raise SystemExit('PROBE BROKEN: %d audit rows carried no source_key - '
                         'the payload shape changed. Refusing to report.'
                         % total)
    return out, total


def _attrs_sig(attrs):
    return tuple(sorted((str(k), str(v)) for k, v in (attrs or {}).items()))


def _values_sig(member_value, alternatives):
    """add_alias stores a candidate set as member_value (the smallest) PLUS
    alternatives, so the SET is the entry's identity, not the single
    value."""
    values = {str(member_value)}
    values.update(str(v) for v in (alternatives or ()))
    return frozenset(values)


def declared():
    """The FULL signature of every declared pair.

    s106 CORRECTION - this used to return {(table, source_key)} only, and
    that made the probe a funnel on exactly the fix it exists to check.
    Three of the nine undeclared entries share ONE source_key (Tata AIG
    maps to three different sub-line rows, discriminated by
    type_of_policy), so declaring one of the three would have flipped this
    probe GREEN with two client answers still undeclared. Found while
    writing book_load_loss_probe.py, before the fix was declared - not
    after it went green."""
    return {(p.table, p.source_key,
             _values_sig(p.member_value, p.alternatives),
             _attrs_sig(p.match_attrs)) for p in grid_name_maps.PAIRS}


def sme_exposure():
    """Rupees riding on the undeclared entries: SME prices only through
    sub_line + category, both of which are affected."""
    priced = [r for r in models.CommissionRecord.objects
              .filter(policy__product='SME', status='CALCULATED')
              .select_related('policy')]
    return len(priced), sum((r.net_payable or Decimal(0)) for r in priced)


def main():
    decl = declared()
    applied, n_rows = applied_aliases()
    print('ALIAS-DECLARE-1 gate-1 probe')
    print('  grid_name_maps.PAIRS declares %d pairs' % len(grid_name_maps.PAIRS))
    print('  MEMBERSHIP_ALIAS_ADDED audit rows: %d' % n_rows)
    print()
    print('  %-26s %-12s %-7s %s' % ('table', 'month', 'applied', 'UNDECLARED'))

    undeclared, control_bad = [], []
    for (table, month), rows in sorted(applied.items(),
                                       key=lambda kv: (kv[0][0] or '',
                                                       kv[0][1] or '')):
        missing = sorted(
            (r for r in rows
             if (table, r[0], r[2], r[3]) not in decl),
            key=lambda r: (r[0] or '', r[1] or ''))
        print('  %-26s %-12s %-7d %d' % (table, month, len(rows), len(missing)))
        for src, member, _values, _attrs, note in missing:
            print('        LOST -> %-44s %-22s (%s)' % (src[:44], member, note))
            undeclared.append((table, month, src, member))
            if table in CONTROL_TABLES:
                control_bad.append((table, src))

    print()
    if control_bad:
        print('  *** PROBE BROKEN *** the CONTROL tables %s reported %d '
              'undeclared aliases. They are known-covered; if they fail, this '
              'probe is not discriminating and its finding must not be '
              'believed.' % (', '.join(CONTROL_TABLES), len(control_bad)))
        return 2

    n_sme, rupees = sme_exposure()
    print('  CONTROL OK: %s report 0 undeclared, so the probe discriminates.'
          % ', '.join(CONTROL_TABLES))
    print('  SME records priced today: %d, net payable Rs %s' % (n_sme, rupees))
    print()
    if undeclared:
        months = sorted({m for _t, m, _s, _v in undeclared})
        per_month = len(undeclared) // max(len(months), 1)
        print('  RED - %d undeclared alias(es) across %d month(s) (~%d per '
              'month).' % (len(undeclared), len(months), per_month))
        print('  These are applied client answers that the next book load '
              'deletes and')
        print('  `map_grid_names` does NOT restore. Rs %s of SME net payable '
              'rides on them.' % rupees)
        return 1

    print('  GREEN - every applied alias is declared in PAIRS; a month '
          'rollover restores all of them.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
