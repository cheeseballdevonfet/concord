"""GATE 1 PROBE - the PREMISE behind ALIAS-DECLARE-1, tested by execution.

WHAT THE OTHER PROBE PROVES, AND WHAT IT DOES NOT.
    alias_declare_probe.py proves that nine applied aliases are NOT
    DECLARED in grid_name_maps.PAIRS. That is a fact about two data
    structures. It says nothing about what actually happens to them, and
    docs/SPRINT_TRUST_AND_FIX_PLAN.md 3g asserts three further things that
    NO committed probe had ever executed:

        (i)   the next month's book load makes all nine vanish;
        (ii)  `manage.py map_grid_names` does not bring them back;
        (iii) "those records HOLD" - Rs 45,162.46 of already-priced SME.

    Reading the source is not allowed to settle those (the rule this whole
    sprint exists to enforce). So this probe does the thing: it loads the
    SAME books at the NEXT month on a throwaway copy of the real database,
    runs the documented recovery command, and re-resolves real policies
    through the production resolver to see what actually prices.

TWO SCENARIOS, because the nine entries do not live in the same kind of
table and the plan treated them as if they did.

    SCENARIO A - the book load alone. `sme_insurer_category` comes FROM
    the book, so a new month's load creates a fresh one. `sme_sub_line_map`
    is PLATFORM-AUTHORED (grid_membership.create_mapping_table; its audit
    row says so), so a book load does not recreate it and the resolver's
    "latest active on-or-before as_of" keeps serving the previous month's.

    SCENARIO B - the book load PLUS the per-month table create that
    actually happened for May (s104) and July (s102/sme_subline_apply).
    This is the operator's own documented act, and it is what puts the
    sub-line entries at risk.

    Reporting only one of these would be the same mistake the sprint
    exists to correct, in the other direction.

THE CONTROL - what makes the finding trustworthy
    `health_rate_row` carries 22 one-off aliases and ALL 22 ARE declared.
    They must come back, and HEALTH policies that priced at their own
    as_of must still price in August. If HEALTH breaks too, the loss is
    not about declaration at all and this probe is measuring something
    else - it prints *** PROBE BROKEN *** and exits 2 rather than
    reporting a finding.

A FLAW IN THE FIRST VERSION OF THIS PROBE, AND IN alias_declare_probe.py.
    Both keyed "is it declared?" on (table, source_key) alone. Three of
    the nine entries share ONE source_key (Tata AIG maps to three
    different sub-line tokens), so declaring one of the three would have
    made both probes report GREEN with two entries still undeclared - a
    gate that passes when it should not, on exactly the fix it exists to
    check. Declaration is now keyed on the FULL signature: table,
    source_key, the value SET (member_value plus alternatives, which is
    how add_alias stores a candidate set), and match_attrs.

EXIT CODES
    2 = PROBE BROKEN (control failed, or there was nothing to test).
    1 = RED. At least one applied client answer is absent next month
        after the documented recovery step, in either scenario.
    0 = GREEN. Every applied client answer survives a month rollover in
        BOTH scenarios.

WRITES - TO A SANDBOX COPY ONLY. It loads a grid version and applies
aliases, so it cannot be read-only. It refuses to run against
backend/db.sqlite3 and re-asserts the live connection's path after Django
starts. Make the copy yourself and pass it:

    copy backend\\db.sqlite3 %TEMP%\\sandbox.sqlite3
    .venv\\Scripts\\python docs\\probes\\s106\\book_load_loss_probe.py --db %TEMP%\\sandbox.sqlite3
"""
import argparse
import hashlib
import os
import sys
from datetime import date
from decimal import Decimal

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..', '..'))
_REAL_DB = os.path.join(_ROOT, 'backend', 'db.sqlite3')

NEXT_MONTH = date(2026, 8, 1)
NEXT_AS_OF = date(2026, 8, 15)
LOADED_MONTH = date(2026, 7, 1)

# The platform-authored table the per-month operator act re-creates. Read
# from the audit trail rather than assumed - see scenario B.
PLATFORM_TABLE = 'sme_sub_line_map'


def _fail(msg):
    raise SystemExit('PROBE REFUSED: %s' % msg)


def _same_file(a, b):
    try:
        return os.path.samefile(a, b)
    except OSError:
        return (os.path.normcase(os.path.abspath(a))
                == os.path.normcase(os.path.abspath(b)))


def _md5(path):
    h = hashlib.md5()
    with open(path, 'rb') as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b''):
            h.update(chunk)
    return h.hexdigest()


def boot(db_path):
    """Point Django at the sandbox BEFORE it ever opens a connection, then
    prove where it actually landed."""
    db_path = os.path.abspath(db_path)
    if not os.path.isfile(db_path):
        _fail('--db %s does not exist. Copy backend/db.sqlite3 to a '
              'throwaway path first.' % db_path)
    if os.path.isfile(_REAL_DB) and _same_file(db_path, _REAL_DB):
        _fail('--db points at backend/db.sqlite3 - the REAL local book. '
              'This probe writes (it loads a grid version and applies '
              'aliases). Pass a copy.')
    sys.path.insert(0, os.path.join(_ROOT, 'backend'))
    sys.path.insert(0, _HERE)
    os.environ['CONCORD_SANDBOX_DB'] = db_path
    os.environ['DJANGO_SETTINGS_MODULE'] = 'sandbox_settings'
    import django
    django.setup()
    from django.db import connections
    live = str(connections['default'].settings_dict['NAME'])
    if not _same_file(live, db_path):
        _fail('Django opened %s, not the sandbox %s. Refusing to continue.'
              % (live, db_path))
    if os.path.isfile(_REAL_DB) and _same_file(live, _REAL_DB):
        _fail('Django opened the REAL database. Refusing to continue.')
    print('  sandbox: %s' % live)
    print('  md5    : %s' % _md5(live))
    return live


def _attrs_sig(attrs):
    return tuple(sorted((str(k), str(v)) for k, v in (attrs or {}).items()))


def _values_sig(member_value, alternatives):
    """add_alias stores a candidate set as member_value (the smallest) plus
    alternatives, so the SET is the identity - not the single value."""
    values = {str(member_value)}
    values.update(str(v) for v in (alternatives or ()))
    return frozenset(values)


def declared_signatures(grid_name_maps):
    return {(p.table, p.source_key, _values_sig(p.member_value,
                                                p.alternatives),
             _attrs_sig(p.match_attrs)) for p in grid_name_maps.PAIRS}


def applied_entries(models, month):
    """[(table, source_key, values, attrs, member_value, note)] - what a
    human actually APPLIED in `month`, from the audit trail."""
    rows = models.AuditLog.objects.filter(action='MEMBERSHIP_ALIAS_ADDED')
    if not rows.exists():
        _fail('no MEMBERSHIP_ALIAS_ADDED rows in the sandbox - nothing to '
              'test. Refusing to report a clean result.')
    out, seen_keys = [], 0
    for a in rows:
        av = a.after_values or {}
        if av.get('effective_month') != month.isoformat():
            continue
        key = av.get('source_key')
        if not key:
            continue
        seen_keys += 1
        out.append((av.get('table'), key,
                    _values_sig(av.get('member_value'),
                                av.get('alternatives')),
                    _attrs_sig(av.get('match_attrs')),
                    av.get('member_value'), (av.get('note') or '')[:40]))
    if not seen_keys:
        _fail('audit rows for %s carried no source_key - the payload shape '
              'changed. Refusing to report.' % month)
    return out


def resolve_all(models, rate_resolver, product, as_of=None):
    """{policy_no: (status, hold_reason)} through the PRODUCTION resolver."""
    out = {}
    for policy in models.Policy.objects.filter(product=product):
        when = as_of or policy.issue_date or policy.start_date
        if when is None:
            continue
        res = rate_resolver.resolve_rate(policy, as_of=when)
        out[policy.policy_no] = (res.status, res.hold_reason[:78])
    return out


def priced(rows):
    return {k for k, (status, _r) in rows.items() if status != 'HOLD'}


def live_signatures(models, as_of):
    """The alias signatures actually resolvable at `as_of` - the tables the
    resolver itself would consult (latest active on-or-before)."""
    live = set()
    names = (models.MembershipTable.objects
             .filter(is_archived=False, effective_month__lte=as_of)
             .values_list('product', 'name').distinct())
    for product, name in names:
        table = (models.MembershipTable.objects
                 .filter(product=product, name=name, is_archived=False,
                         effective_month__lte=as_of)
                 .order_by('-effective_month').first())
        if table is None:
            continue
        for entry in table.entries.all():
            live.add((name, entry.source_key,
                      _values_sig(entry.member_value, entry.alternatives),
                      _attrs_sig(entry.match_attrs)))
    return live


def load_next_month(grid_loader, grid_parse_specs, models):
    """Do what grid_load_books does, at NEXT_MONTH instead of the spec's
    own month, then activate - the real 'next month's book arrives'."""
    loaded = []
    for spec in grid_parse_specs.REAL_BOOKS:
        if spec['effective_month'] != LOADED_MONTH:
            continue
        path = os.path.join(_ROOT, spec['path_rel'])
        slab = models.PartnerSlab.objects.get(code=spec['slab_code'])
        book = grid_loader.parse_book(path, spec)
        by_id = {b['block_id']: b for b in spec['blocks']}
        for block in book.blocks:
            if not block.parsed:
                continue
            grid_loader.lint_parsed_block(block, by_id[block.block_id])
            if block.blocking:
                _fail('BLOCKING finding in %s/%s: %s'
                      % (spec['label'], block.block_id,
                         sorted({f.code for f in block.blocking})))
            version = grid_loader.persist_draft(
                block, by_id[block.block_id], slab, NEXT_MONTH,
                source_ref='s106 gate-1 probe: %s at %s'
                           % (spec['label'], NEXT_MONTH),
                rate_repr=grid_loader.RATE_REPR_DISPLAYED)
            grid_loader.activate_version(version)
            loaded.append('%s/%s' % (block.product, slab.code))
    if not loaded:
        _fail('no book spec carries effective_month %s - the probe cannot '
              'simulate a rollover it did not load.' % LOADED_MONTH)
    return loaded


def report_scenario(label, targets, live, models, rate_resolver, base_sme,
                    nets):
    """Print one scenario's losses + what stops pricing. Returns
    (lost, fell, rupees)."""
    next_sme = resolve_all(models, rate_resolver, models.ProductLine.SME,
                           as_of=NEXT_AS_OF)
    lost = [t for t in targets if t[:4] not in live]
    fell = sorted(priced(base_sme) - priced(next_sme))
    gained = sorted(priced(next_sme) - priced(base_sme))
    rupees = sum((nets.get(p) or Decimal(0)) for p in fell)

    print('')
    print('  %s' % label)
    print('    aliases a human applied: %d, SURVIVE: %d, LOST: %d'
          % (len(targets), len(targets) - len(lost), len(lost)))
    for table, source_key, _v, _a, member, note in sorted(
            lost, key=lambda t: (t[0], t[1], t[4] or '')):
        print('      LOST %-22s %-44s -> %-24s (%s)'
              % (table, source_key[:44], member, note))
    print('    SME priced next month: %d of %d (baseline %d)'
          % (len(priced(next_sme)), len(next_sme), len(priced(base_sme))))
    for policy_no in fell:
        print('      NOW HOLDS  %-24s Rs %-10s %s'
              % (policy_no, nets.get(policy_no), next_sme[policy_no][1]))
    if gained:
        print('    NOTE %d policy(ies) price next month that did NOT at '
              'their own as_of: %s. Not a defect and not caused by this '
              'rollover - they are pre-July policies whose own month has '
              'no loaded book, so a later book is the first one they meet. '
              'Named rather than silently dropped from the comparison.'
              % (len(gained), ', '.join(gained)))
    print('    MEASURED EXPOSURE: Rs %s of net payable across %d policy'
          '(ies) - the value of the business that stops pricing, NOT the '
          'whole SME cycle.' % (rupees, len(fell)))
    return lost, fell, rupees


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--db', required=True,
                    help='Path to a THROWAWAY copy of backend/db.sqlite3.')
    args = ap.parse_args()

    print('ALIAS-DECLARE-1 gate-1 probe #2: what a month rollover does')
    boot(args.db)

    from django.core.management import call_command
    from core import (grid_loader, grid_membership, grid_name_maps,
                      grid_parse_specs, models, rate_resolver)

    # THE TARGET SET IS EVERY ALIAS A HUMAN APPLIED - deliberately NOT
    # "the ones PAIRS does not declare". An earlier version selected
    # targets by undeclaredness, which made the probe REFUSE TO RUN the
    # moment the fix landed: it measured the fix's own precondition
    # instead of the fix's effect, so it could never be the GREEN half of
    # a red-green. Selecting on the audit trail alone means this probe
    # answers the question that actually matters - does an applied client
    # answer survive next month - whatever PAIRS happens to say.
    declared = declared_signatures(grid_name_maps)
    targets = applied_entries(models, LOADED_MONTH)
    undeclared_now = [e for e in targets if e[:4] not in declared]
    print('  PAIRS declares %d signature(s); %d alias(es) applied at %s; '
          '%d of those undeclared today'
          % (len(declared), len(targets), LOADED_MONTH,
             len(undeclared_now)))
    if not targets:
        _fail('no aliases were applied at %s - there is no case to '
              'measure.' % LOADED_MONTH)

    nets = {r.policy.policy_no: r.net_payable
            for r in models.CommissionRecord.objects
            .filter(policy__product='SME').select_related('policy')}
    base_sme = resolve_all(models, rate_resolver, models.ProductLine.SME)
    base_health = resolve_all(models, rate_resolver,
                              models.ProductLine.HEALTH)
    print('')
    print('  BASELINE, each policy at its own as_of')
    print('    SME    priced %d of %d' % (len(priced(base_sme)),
                                          len(base_sme)))
    print('    HEALTH priced %d of %d' % (len(priced(base_health)),
                                          len(base_health)))
    if not priced(base_sme) or not priced(base_health):
        _fail('the baseline prices nothing for SME or HEALTH - there is no '
              'working case to compare against, so nothing this probe '
              'reports afterwards would mean anything.')

    print('')
    print('  SIMULATING THE NEXT MONTH: the same books loaded at %s'
          % NEXT_MONTH)
    loaded = load_next_month(grid_loader, grid_parse_specs, models)
    print('    activated %d version(s): %s' % (len(loaded),
                                               ', '.join(sorted(loaded))))
    print('  RUNNING THE DOCUMENTED RECOVERY: map_grid_names --apply')
    call_command('map_grid_names', month=NEXT_MONTH.isoformat(), apply=True,
                 note='s106 gate-1 probe (sandbox)', verbosity=0)

    live_a = live_signatures(models, NEXT_AS_OF)
    lost_a, _fell_a, rupees_a = report_scenario(
        'SCENARIO A - book load only', targets, live_a, models,
        rate_resolver, base_sme, nets)

    print('')
    print('  CONTROL - health_rate_row aliases are DECLARED, so they must '
          'come back')
    health_applied = [e for e in targets if e[0] == 'health_rate_row']
    health_missing = [e for e in health_applied if e[:4] not in live_a]
    next_health = resolve_all(models, rate_resolver,
                              models.ProductLine.HEALTH, as_of=NEXT_AS_OF)
    health_lost = priced(base_health) - priced(next_health)
    print('    applied health aliases live next month: %d of %d'
          % (len(health_applied) - len(health_missing), len(health_applied)))
    print('    HEALTH policies priced next month: %d (baseline %d)'
          % (len(priced(next_health)), len(priced(base_health))))
    if health_missing or health_lost:
        print('')
        print('  *** PROBE BROKEN *** the CONTROL failed: %d applied '
              'health alias(es) missing, %d health policy(ies) stopped '
              'pricing. A DECLARED alias not returning means the rollover '
              'itself is broken, not the declaration gap - this probe is '
              'measuring the wrong thing and its finding must not be '
              'believed.' % (len(health_missing), len(health_lost)))
        return 2
    print('    CONTROL OK: every applied health alias returned and no '
          'health policy stopped pricing.')

    # SCENARIO B - the operator's own per-month act, the one that actually
    # happened for May (s104) and July (s102). Only then is the
    # platform-authored table superseded.
    print('')
    print('  SCENARIO B setup: the per-month create of the '
          'platform-authored %s table (what s102 and s104 each did)'
          % PLATFORM_TABLE)
    # source_field is READ from the table already in force, never typed.
    # An earlier version of this probe hardcoded 'segment' - the real table
    # keys on 'insurer' - so the August table read a field no SME policy
    # carries and EVERY SME policy held. That looked like a catastrophic
    # alias loss and was the probe's own bug. Derive it.
    prior = (models.MembershipTable.objects
             .filter(product=models.ProductLine.SME, name=PLATFORM_TABLE,
                     is_archived=False, effective_month__lte=NEXT_AS_OF)
             .order_by('-effective_month').first())
    if prior is None:
        _fail('no %s table exists to copy source_field from - scenario B '
              'cannot be set up honestly.' % PLATFORM_TABLE)
    print('    source_field copied from the table in force: %r'
          % prior.source_field)
    grid_membership.create_mapping_table(
        models.ProductLine.SME, PLATFORM_TABLE, prior.source_field,
        NEXT_MONTH,
        note='s106 gate-1 probe (sandbox): the per-month operator act')
    call_command('map_grid_names', month=NEXT_MONTH.isoformat(), apply=True,
                 note='s106 gate-1 probe scenario B (sandbox)', verbosity=0)
    live_b = live_signatures(models, NEXT_AS_OF)
    lost_b, fell_b, rupees_b = report_scenario(
        'SCENARIO B - book load PLUS the per-month table create', targets,
        live_b, models, rate_resolver, base_sme, nets)

    # THE JULY RECORDS - MEASURED, not asserted.
    #
    # This block used to be an unconditional print saying "the July records
    # themselves are untouched in both scenarios". It sat outside every
    # comparison: the probe computed the baseline BEFORE the rollover and
    # never re-resolved afterwards, so the sentence would have printed
    # unchanged even if July had broken. An independent sweep of this
    # session's own work found it - a claim asserted rather than tested,
    # inside the probe written to stop exactly that. Now it re-resolves
    # every SME policy at its OWN as_of after both scenarios and compares.
    after_own = resolve_all(models, rate_resolver, models.ProductLine.SME)
    moved = sorted((priced(base_sme) ^ priced(after_own)))
    print('')
    if moved:
        print('  *** THE JULY RECORDS MOVED *** %d policy(ies) resolve '
              'differently at their OWN as_of after the rollover, which '
              'contradicts D-43 (a policy keeps its own month\'s tables). '
              'This is a bigger finding than the one this probe was built '
              'for - stop and investigate before trusting anything above:'
              % len(moved))
        for policy_no in moved:
            was = 'priced' if policy_no in priced(base_sme) else 'HELD'
            now = 'priced' if policy_no in priced(after_own) else 'HELD'
            print('      %-24s %s -> %s  %s'
                  % (policy_no, was, now, after_own[policy_no][1]))
        return 2
    print('  MEASURED: the July records are untouched - all %d SME policies '
          'resolve identically at their own as_of after both scenarios '
          '(D-43: a policy keeps its own month\'s tables). Nothing already '
          'calculated changes.' % len(after_own))
    print('')
    if lost_a or lost_b:
        print('  RED - applied client answers do not survive a month '
              'rollover and map_grid_names does not restore them.')
        print('    scenario A: %d of %d lost, Rs %s stops pricing'
              % (len(lost_a), len(targets), rupees_a))
        print('    scenario B: %d of %d lost, Rs %s stops pricing'
              % (len(lost_b), len(targets), rupees_b))
        print('  Report the MEASURED numbers, never the assumed ones.')
        return 1

    print('  GREEN - every applied client answer survives a month rollover '
          'in BOTH scenarios.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
