r"""GRID-1 - load the MAY-JUNE grids so a May or June policy prices on the
May-June book instead of holding.

SEAM (a) + (c). Writes NOTHING without --apply; the whole transaction rolls
back at the end of a dry run and you still see the full before/after.

THE ANSWER BEING APPLIED. Pooja, 2026-08-26, verbatim: "we will apply the
grids as per the month policy" (D-43 / D-48). `as_of` is the POLICY ISSUE
DATE at both entry points (rate_resolver.py:879, engine.py:265;
calc_runs.py:461 passes no override), so a May or June policy must find a
grid version, a slab assignment and a set of membership tables effective
on-or-before its own issue date. Today it finds none of the three, and the
first one it misses is the slab: all 82 PartnerSlabAssignment rows are
effective 2026-07-01, and partner_slabs.slab_for deliberately refuses to
fall back to an earlier month or to the legacy FK. That is why not one of
today's hold reasons mentions a missing grid.

ONE VERSION SET AT 2026-05-01 COVERS BOTH MONTHS. The resolver takes the
latest ACTIVE version with effective_month <= as_of, so a June policy
resolves the May set. A 2026-06-01 set would be provenance only and would
duplicate a month's worth of membership and alias work; it is deliberately
not created.

WHAT THIS WRITES, in one transaction:
  [1] the two May-June books as DRAFT versions at 2026-05-01, motor NOT
      parsed (grid_parse_specs._MAYJUN_MOTOR_SKIP - the 85% book's Cat B
      column is five live formulas over the "70 % grid" comparison strip,
      one of which caches a 0 that would store as a real 0.00 payout);
  [2] a proof, on the live database, that the load wrote NOTHING to any
      RateDimension row - the table has no effective_month, so a differing
      declaration would retroactively change how JULY resolves;
  [3] activation of those DRAFTs (there is no motor draft to refuse);
  [4] six PartnerSlabAssignment rows at 2026-05-01, from the client's own
      Partner Type column on the exact policy rows;
  [5] the 25 declared name-map pairs at 2026-05-01 (map_grid_names);
  [6] the 9 platform-authored membership entries map_grid_names does not
      carry - the sme_sub_line_map TABLE (no book declares it) with its 7
      entries, and the two sme_insurer_category aliases from D-18 - each
      cross-checked against the July table it is replayed from, and then
      the whole month checked entry-for-entry against July;
  [7] a recompute of the JULY cycle (2026-07-01) - every May/June policy
      sits in ingestion batch 9 at cycle_month 2026-07-01;
  [8] the result against the prediction below.

PREDICTED. Four policies price; nothing else in the cycle moves. The rates
were derived twice and independently: from the loaded grid cells, and from
the client's own July working (column 'Referal rates.'), which agrees on
all four. Nets are the blessed formula (round-at-END, ROUND_HALF_UP, each
figure quantized independently); she left three of the four nets
uncomputed, and her one computed net matches to the paise.

  USGI/WEBAPS/0000360/00/000  XLNC       15.0000  2,203.02  (her 0.15)
  USGI/WEBAPS/0000361/00/000  XLNC       15.0000  1,829.95  (her 0.15)
  QH006091                    Money2me   15.0000    482.03  (her 0.15)
  35-26-0002324-00            Panam      10.0000    817.31  (her 817.3084)
  ------------------------------------------------------------------
  CALCULATED 58 -> 62, HOLD 131 -> 127, payable net
  1,81,572.27 -> 1,86,904.58 (delta +5,332.31)

WHAT DOES NOT MOVE, and why - so nobody reads this sprint as bigger than
it is. Of the 19 policies carrying a 2026 pre-July date: 9 are MOTOR and
stay held (D-03, gate 1 in the engine, before the slab is ever read); 2 are
April TRAVEL (Param Investopedia) and stay held because 2026-04-23 is
before 2026-05-01 - no April grid and no April slab row; 1 is Panam's
'Top Up' which holds at the transaction-type gate, before the slab gate; 1
is Purple Finch's HDFC renewal, which holds AMBIGUOUS on the HDFC candidate
set at a July date too - not a month artifact; and 2 are SME policies whose
(insurer, type_of_policy) pair has no sme_sub_line_map entry - Tata AIG /
'Workman Insurance' and ICICI Lombard / 'Group Mediclaim'. The second of
those carries Rs 2,83,064.41 of premium. THIS SPRINT DOES NOT MOVE IT, and
it is not a grid problem: it needs the client's word on which SME row those
two policy types take.

USAGE:
    .venv\Scripts\python scripts\s104_grid1_may_june.py --actor <user>
    .venv\Scripts\python scripts\s104_grid1_may_june.py --actor <user> --apply
    .venv\Scripts\python scripts\s104_grid1_may_june.py --sandbox <copy.sqlite3> --actor admin --apply
    .\scripts\hosted_apply.ps1 -Act s104_grid1_may_june.py
"""
import argparse
import os
import sys
import traceback
from datetime import date
from decimal import Decimal

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

_pre = argparse.ArgumentParser(add_help=False)
_pre.add_argument('--sandbox', default='')
_pre_opts, _ = _pre.parse_known_args()
if _pre_opts.sandbox:
    if os.environ.get('DATABASE_URL'):
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set - '
                         'pick one target.')
    path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's104-grid1-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                                # noqa: E402
django.setup()

from django.core.management import call_command                # noqa: E402
from django.db import connection, transaction                  # noqa: E402
from django.db.migrations.executor import MigrationExecutor    # noqa: E402
from core import (approvals, calc_runs, db_target,             # noqa: E402
                  grid_membership, grid_parse_specs, models,
                  partner_slabs)

CYCLE = date(2026, 7, 1)
MONTH = date(2026, 5, 1)
SME = models.ProductLine.SME
ANSWER = ('Pooja, 2026-08-26 (D-43): "we will apply the grids as per the '
          'month policy".')
NOTE = ('s104 GRID-1 (2026-08-27): the May-June books at 2026-05-01. %s'
        % ANSWER)

# ---------------------------------------------------------------------------
# [4] The six slab rows, and the evidence for each.
#
# The client's own July master carries a 'Partner Type' column (col 31) on
# every policy row. Read first-hand 2026-08-27 on the pre-July rows of
# `client_data/Master payout July __to be shared for Tanish.xlsx`; the row
# numbers are hers. Regular = TYPE_1 = the 70% book, SAAS = TYPE_2 = the
# 85% book (the s24 direction re-confirmed 2026-08-03). No partner shows a
# conflicting type on any of its rows, and each one's own Partner.partner_type
# agrees - three sources, no disagreement.
# ---------------------------------------------------------------------------
SLAB_ROWS = (
    ('XLNC E-COMMERCE PRIVATE LIMITED', 'TYPE_2',
     "her rows 268/269/274/275/276, Partner Type 'SAAS'"),
    ('Money2me Finance Private Limited', 'TYPE_2',
     "her row 267, Partner Type 'SAAS'"),
    ('Panam Capital Market LLP', 'TYPE_1',
     "her rows 271/272, Partner Type 'Regular'"),
    ('Purple Finch', 'TYPE_1',
     "her row 256, Partner Type 'Regular'"),
    ('Sandeep Indrakant Gandhi Huf', 'TYPE_1',
     "her row 263 ('Mega Financial Services'), Partner Type 'Regular'"),
    ('Bluegrid Financial Services LLP', 'TYPE_1',
     "her row 264 ('BlueGrid Financial Services'), Partner Type 'Regular'"),
)

# ---------------------------------------------------------------------------
# [6] The 9 membership entries `map_grid_names` does NOT carry.
#
# `grid_name_maps.PAIRS` holds 25 declared pairs (22 health_rate_row, 2
# sme_insurer_category, 1 travel_insurer_allowlist) and map_grid_names
# applies those at any month. The other 9 platform-authored entries were
# written by earlier one-off acts and live only in the database, so they are
# declared here and CROSS-CHECKED against the July table before being
# replayed - if July has drifted from this list the act refuses rather than
# writing a set nobody has seen.
#
#   sme_sub_line_map (7): D-15 Fire, D-16 Group Mediclaim, D-37 group PA,
#       plus the ICICI Professional Indemnity and IndusInd Burglary pairs.
#       NO BOOK DECLARES THIS TABLE - _sme_block declares only
#       sme_insurer_category - so the TABLE itself must be created too.
#   sme_insurer_category (2): D-18, Pooja 2026-08-14 verbatim "It will come
#       under Cat A. (will be added in Grid going forward)".
# ---------------------------------------------------------------------------
TATA = 'Tata AIG General Insurance Company Limited'
ICICI = 'ICICI Lombard General Insurance Company Limited'
INDUSIND = 'IndusInd General Insurance'
CARE = 'Care Health Insurance Ltd'

SUB_LINE_TABLE = 'sme_sub_line_map'
SUB_LINE_SOURCE_FIELD = 'insurer'

# (source_key, member_value, match_attrs, why)
SUB_LINE_ENTRIES = (
    (TATA, 'TATA_AIG_GMC', {'type_of_policy': 'Group Mediclaim'},
     'D-16, Pooja 2026-08-14: "For Tata AIG, it will be the Tata AIG line."'),
    (TATA, 'FIRE_PREFERRED_REFERRED', {'type_of_policy': 'Fire Insurance'},
     'D-15, Pooja 2026-08-14: "go for Preferred unless specifically '
     'mentioned in the remarks column"'),
    (TATA, 'GMC_GPA_GTLI', {'type_of_policy': 'Group Personal Accident'},
     'D-37, Pooja 2026-08-26: "PA takes the health policy, GPA takes SME '
     'Grid"'),
    (ICICI, 'LIABILITY_ALL', {'type_of_policy': 'Professional Indemnity'},
     'the SME LIABILITY row'),
    (ICICI, 'FIRE_PREFERRED_REFERRED', {'type_of_policy': 'Fire Insurance'},
     'D-15'),
    (INDUSIND, 'FIRE_PREFERRED_REFERRED', {'type_of_policy': 'Fire Insurance'},
     'D-15'),
    (INDUSIND, 'BURGLARY', {'type_of_policy': 'Burglary Insurance'},
     'the SME BURGLARY row'),
)

# (table, source_key, member_value, why)
EXTRA_ALIASES = (
    ('sme_insurer_category', INDUSIND, 'CAT_A', 'D-18 (Pooja 2026-08-14)'),
    ('sme_insurer_category', CARE, 'CAT_A', 'D-18 (Pooja 2026-08-14)'),
)

# ---------------------------------------------------------------------------
# [8] The prediction. Rate from the grid cells AND from her own column 40;
# net by the blessed formula.
# ---------------------------------------------------------------------------
EXPECTED = {
    'USGI/WEBAPS/0000360/00/000': (
        Decimal('15.0000'), Decimal('2203.02'),
        'TYPE_2 Health FRESH/ROW_CLUSTER_9/SA_LT_10L (G22); her 0.15'),
    'USGI/WEBAPS/0000361/00/000': (
        Decimal('15.0000'), Decimal('1829.95'),
        'TYPE_2 Health FRESH/ROW_CLUSTER_9/SA_LT_10L (G22); her 0.15'),
    'QH006091': (
        Decimal('15.0000'), Decimal('482.03'),
        'TYPE_2 Health FRESH/ROW_CLUSTER_9/SA_LT_10L (G22); her 0.15'),
    '35-26-0002324-00': (
        Decimal('10.0000'), Decimal('817.31'),
        'TYPE_1 Health FRESH/ROW_ADITYA_BIRLA_LIBERTY/SA_GTE_10L (C24); '
        'her 0.1, her net 817.3084'),
}
EXPECTED_DELTA = Decimal('5332.31')

# Three records go HOLD -> HOLD with a NEW reason: the slab row lets them
# past resolution step 0, so they now hold on the gate that was always
# behind it. A re-worded hold moves no money, but absorbing one silently is
# how a wrong hold cause ships, so each is PREDICTED here by a fragment of
# its new reason and anything else is an unexplained mover.
#
# The two SME causes, read first-hand off the July sme_sub_line_map: the
# hold MESSAGE names the jewellers cell (the highest-specificity candidate
# the resolver got furthest on), but the CAUSE is that neither policy's
# (insurer, type_of_policy) pair has an entry at all - Tata AIG carries
# Group Mediclaim / Fire / Group PA but not 'Workman Insurance', and ICICI
# Lombard carries Professional Indemnity / Fire but not 'Group Mediclaim'.
# Which SME row each takes is a client answer, not a grid load. NOTHING in
# this sprint moves them, including the Rs 2,83,064.41 one.
EXPECTED_REWORDED = {
    # Purple Finch, HDFC ERGO renewal. Pre-existing and NOT a month
    # artifact - the identical hold appears at a July date.
    '2866 2074 3757 0801 000': (
        '[MEMBERSHIP] AMBIGUOUS membership',
        'the HDFC candidate set does not price identically'),
    # Sandeep Indrakant Gandhi Huf, Tata AIG, 'Workman Insurance'.
    '5190094589': (
        '[DIMENSION] no cell is fully derivable',
        'no sme_sub_line_map entry for Tata AIG + Workman Insurance'),
    # Bluegrid, ICICI Lombard, 'Group Mediclaim'. Rs 2,83,064.41.
    '4016/x/100076671600': (
        '[DIMENSION] no cell is fully derivable',
        'no sme_sub_line_map entry for ICICI Lombard + Group Mediclaim'),
}

MOVED = {'n': None}


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def pending_migrations():
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def snapshot():
    """Keyed on the policy PK - policy_no is not unique (models.py)."""
    rows = {}
    qs = (models.CommissionRecord.objects
          .filter(policy__ingestion_batch__cycle_month=CYCLE)
          .values_list('policy_id', 'policy__policy_no', 'status',
                       'net_payable', 'rate_used', 'hold_reason'))
    for pk, policy_no, status, net, rate, hold in qs:
        rows[pk] = {'policy_no': policy_no, 'status': status, 'net': net,
                    'rate': rate, 'hold': hold or ''}
    return rows


def dimension_snapshot():
    return {(d.product, d.name): (
        d.match_kind, d.source_ref, tuple(d.token_vocabulary or ()),
        d.specificity_weight, d.group_specificity_weight, d.is_required,
        d.is_active)
        for d in models.RateDimension.objects.all()}


def entry_set(month):
    """Every membership entry in force AT EXACTLY `month`, EXCLUDING MOTOR
    - used to compare the new month against July entry for entry.

    Motor is excluded because it is the one product this act deliberately
    does not load, so its table legitimately does not exist at the new
    month. That absence is asserted separately and positively, rather than
    being swallowed by a comparison that skipped it quietly."""
    import json
    out = set()
    for table in models.MembershipTable.objects.filter(
            effective_month=month, is_archived=False).exclude(
                product=models.ProductLine.MOTOR):
        for e in table.entries.all():
            out.add((str(table.product), table.name, table.source_field,
                     e.source_key,
                     json.dumps(e.match_attrs or {}, sort_keys=True),
                     e.member_values()))
    return out


# ---------------------------------------------------------------------------


def preconditions():
    say('[0] PRECONDITIONS')
    pending = pending_migrations()
    if pending:
        raise SystemExit('REFUSING: pending migration(s) %s - migrate first '
                         '(hosted migrates at deploy).' % ', '.join(pending))
    say('    migrations: none pending')

    specs = [s for s in grid_parse_specs.REAL_BOOKS
             if s['effective_month'] == MONTH]
    if len(specs) != 2:
        raise SystemExit('REFUSING: expected 2 book specs at %s, found %d - '
                         'this build does not carry the GRID-1 specs.'
                         % (MONTH, len(specs)))
    for spec in specs:
        book = os.path.join(ROOT, spec['path_rel'])
        if not os.path.exists(book):
            raise SystemExit('REFUSING: book not on disk: %s' % book)
        parsed = {str(b['product']) for b in spec['blocks']
                  if b.get('parse', True)}
        if str(models.ProductLine.MOTOR) in parsed:
            raise SystemExit(
                'REFUSING: spec %r parses MOTOR. The May-June Cat B column '
                'is formula-derived and D18 caches a 0 that would store as '
                'a real 0.00 payout rate.' % spec['label'])
        say('    spec OK: %-38s %s  parsed=%s'
            % (spec['label'][:38], spec['slab_code'],
               ','.join(sorted(parsed))))

    existing = models.RateGridVersion.objects.filter(effective_month=MONTH)
    if existing.exists():
        raise SystemExit(
            'REFUSING: %d RateGridVersion row(s) already exist at %s - this '
            'act runs once per database.' % (existing.count(), MONTH))
    rows = models.PartnerSlabAssignment.objects.filter(
        effective_month=MONTH, is_archived=False)
    if rows.exists():
        raise SystemExit('REFUSING: %d slab assignment(s) already effective '
                         '%s.' % (rows.count(), MONTH))
    tables = models.MembershipTable.objects.filter(
        effective_month=MONTH, is_archived=False)
    if tables.exists():
        raise SystemExit('REFUSING: %d MembershipTable(s) already effective '
                         '%s.' % (tables.count(), MONTH))
    say('    nothing at %s yet: 0 versions, 0 slab rows, 0 membership '
        'tables' % MONTH)

    july_versions = models.RateGridVersion.objects.filter(
        effective_month=CYCLE, status=models.GridVersionStatus.ACTIVE).count()
    if july_versions != 8:
        raise SystemExit(
            'REFUSING: expected 8 ACTIVE July versions (4 products x 2 '
            'slabs), found %d - the July grid is not in the state this act '
            'was written against.' % july_versions)
    say('    July: %d ACTIVE versions' % july_versions)

    for name, slab_code, _why in SLAB_ROWS:
        partner = models.Partner.objects.filter(name=name).first()
        if partner is None:
            raise SystemExit('REFUSING: no partner named %r.' % name)
        if partner.partner_type != slab_code:
            raise SystemExit(
                'REFUSING: %s carries partner_type %r but this act would '
                'assign %s - the client sheet and the master disagree; do '
                'not guess.' % (name, partner.partner_type, slab_code))
        if partner.slab_assignments.filter(
                is_archived=False, effective_month__lte=MONTH).exists():
            raise SystemExit('REFUSING: %s already has a slab row effective '
                             'on-or-before %s.' % (name, MONTH))
    say('    the six partners exist, and each one\'s partner_type agrees '
        'with the slab this act assigns')

    for pn in EXPECTED:
        n = models.Policy.objects.filter(
            ingestion_batch__cycle_month=CYCLE, policy_no=pn).count()
        if n != 1:
            raise SystemExit('REFUSING: expected exactly 1 policy %s in the '
                             'July cycle, found %d.' % (pn, n))
    say('    the four predicted policies are present, one row each')


def act_1_load(before_dims):
    say('')
    say('[1] LOAD the May-June books as DRAFT at %s' % MONTH)
    call_command('grid_load_books')
    drafts = models.RateGridVersion.objects.filter(
        effective_month=MONTH, status=models.GridVersionStatus.DRAFT)
    say('    -> %d DRAFT version(s) at %s' % (drafts.count(), MONTH))
    if drafts.count() != 8:
        raise SystemExit('REFUSING: expected 8 DRAFT versions (4 products x '
                         '2 slabs, motor omitted), got %d.' % drafts.count())
    if drafts.filter(product=models.ProductLine.MOTOR).exists():
        raise SystemExit('REFUSING: a MOTOR draft was created at %s.' % MONTH)

    say('')
    say('[2] PROOF: the load wrote nothing to any RateDimension row')
    after = dimension_snapshot()
    if after != before_dims:
        changed = [k for k in sorted(set(before_dims) | set(after))
                   if before_dims.get(k) != after.get(k)]
        for key in changed:
            say('    *** %s: %r -> %r' % (key, before_dims.get(key),
                                          after.get(key)))
        raise SystemExit(
            'REFUSING: the load CHANGED %d RateDimension row(s). The table '
            'has no effective_month, so this would retroactively change how '
            'JULY resolves.' % len(changed))
    say('    %d dimension rows, byte-identical before and after' % len(after))


def act_3_activate():
    say('')
    say('[3] ACTIVATE the %s drafts' % MONTH)
    call_command('grid_activate', '--month', MONTH.isoformat())
    active = models.RateGridVersion.objects.filter(
        effective_month=MONTH, status=models.GridVersionStatus.ACTIVE)
    say('    -> %d ACTIVE at %s' % (active.count(), MONTH))
    if active.count() != 8:
        raise SystemExit('REFUSING: expected 8 ACTIVE at %s, got %d.'
                         % (MONTH, active.count()))
    july = models.RateGridVersion.objects.filter(
        effective_month=CYCLE, status=models.GridVersionStatus.ACTIVE).count()
    if july != 8:
        raise SystemExit(
            'REFUSING: the July ACTIVE count moved from 8 to %d - '
            'activate_version is supposed to archive only within the same '
            'effective_month.' % july)
    say('    July still has 8 ACTIVE - activation did not cross months')


def act_4_slabs(actor):
    say('')
    say('[4] SIX PartnerSlabAssignment rows at %s' % MONTH)
    for name, slab_code, why in SLAB_ROWS:
        partner = models.Partner.objects.get(name=name)
        slab = models.PartnerSlab.objects.get(code=slab_code)
        partner_slabs.assign_slab(
            partner, slab, MONTH, actor=actor,
            note=('s104 GRID-1: %s. %s' % (why, ANSWER))[:200])
        say('    %-34s -> %s   (%s)' % (name[:34], slab_code, why))
    n = models.PartnerSlabAssignment.objects.filter(
        effective_month=MONTH, is_archived=False).count()
    if n != len(SLAB_ROWS):
        raise SystemExit('REFUSING: wrote %d slab rows, expected %d.'
                         % (n, len(SLAB_ROWS)))


def act_5_name_maps(actor):
    say('')
    say('[5] map_grid_names --month %s --apply (the declared pairs)' % MONTH)
    call_command('map_grid_names', '--month', MONTH.isoformat(), '--apply',
                 *(('--actor', actor.username) if actor else ()),
                 '--note', NOTE[:200])


def act_6_platform_entries(actor):
    say('')
    say('[6] THE 9 ENTRIES map_grid_names DOES NOT CARRY')

    # Cross-check the July table this act replays from, BEFORE replaying.
    july_table = models.MembershipTable.objects.filter(
        product=SME, name=SUB_LINE_TABLE, effective_month=CYCLE,
        is_archived=False).first()
    if july_table is None:
        raise SystemExit('REFUSING: no July %s table to check against.'
                         % SUB_LINE_TABLE)
    if july_table.source_field != SUB_LINE_SOURCE_FIELD:
        raise SystemExit(
            'REFUSING: July %s keys on %r, this act would create it keyed '
            'on %r.' % (SUB_LINE_TABLE, july_table.source_field,
                        SUB_LINE_SOURCE_FIELD))
    july_pairs = {(e.source_key, e.member_value,
                   tuple(sorted((e.match_attrs or {}).items())))
                  for e in july_table.entries.all()}
    mine = {(k, v, tuple(sorted(a.items())))
            for k, v, a, _why in SUB_LINE_ENTRIES}
    if july_pairs != mine:
        for row in sorted(july_pairs - mine):
            say('    *** in JULY but not declared here: %r' % (row,))
        for row in sorted(mine - july_pairs):
            say('    *** declared here but not in JULY: %r' % (row,))
        raise SystemExit(
            'REFUSING: the July %s table has drifted from the %d entries '
            'this act was written against. Re-read it before replaying a '
            'set nobody has seen.' % (SUB_LINE_TABLE, len(SUB_LINE_ENTRIES)))
    say('    July %s: %d entries, identical to what this act replays'
        % (SUB_LINE_TABLE, len(july_pairs)))

    grid_membership.create_mapping_table(
        SME, SUB_LINE_TABLE, SUB_LINE_SOURCE_FIELD, MONTH,
        actor=actor, note=NOTE[:200])
    say('    created %s @ %s (source_field %r)'
        % (SUB_LINE_TABLE, MONTH, SUB_LINE_SOURCE_FIELD))
    for source_key, member_value, attrs, why in SUB_LINE_ENTRIES:
        result = grid_membership.add_alias(
            SME, SUB_LINE_TABLE, source_key, member_value, as_of=MONTH,
            actor=actor, note=('s104: %s' % why)[:200], match_attrs=attrs)
        say('      %-46s %-24s -> %-24s %s'
            % (source_key[:46], attrs.get('type_of_policy', ''),
               member_value, 'ADDED' if result.created else 'present'))
        for note in result.notes:
            say('          note: %s' % note[:150])

    for table_name, source_key, member_value, why in EXTRA_ALIASES:
        result = grid_membership.add_alias(
            SME, table_name, source_key, member_value, as_of=MONTH,
            actor=actor, note=('s104: %s' % why)[:200])
        say('      %-46s -> %-10s %s (%s)'
            % (source_key[:46], member_value,
               'ADDED' if result.created else 'present', why))

    say('')
    say('    MOTOR MUST HAVE NO MEMBERSHIP TABLE AT %s' % MONTH)
    motor_tables = models.MembershipTable.objects.filter(
        effective_month=MONTH, is_archived=False,
        product=models.ProductLine.MOTOR)
    if motor_tables.exists():
        raise SystemExit(
            'REFUSING: %d MOTOR membership table(s) at %s - the May-June '
            'motor block is not parsed, so nothing should have created '
            'one.' % (motor_tables.count(), MONTH))
    say('      0 motor tables at %s (July keeps its %d entries, untouched)'
        % (MONTH, models.MembershipEntry.objects.filter(
            table__effective_month=CYCLE,
            table__product=models.ProductLine.MOTOR).count()))

    say('')
    say('    EVERY OTHER TABLE, CHECKED ENTRY FOR ENTRY AGAINST JULY')
    july_set, may_set = entry_set(CYCLE), entry_set(MONTH)
    only_july = sorted(july_set - may_set)
    only_may = sorted(may_set - july_set)
    for row in only_july:
        say('      *** in July, MISSING at %s: %s / %s / %s -> %s'
            % (MONTH, row[0], row[1], row[3], '/'.join(row[5])))
    for row in only_may:
        say('      *** at %s but NOT in July: %s / %s / %s -> %s'
            % (MONTH, row[0], row[1], row[3], '/'.join(row[5])))
    if only_july or only_may:
        raise SystemExit(
            'REFUSING: the %s membership set differs from July by %d '
            'entries. A month that is missing an entry HOLDS policies '
            'silently; one that has an extra prices on something July does '
            'not.' % (MONTH, len(only_july) + len(only_may)))
    say('      %d entries at %s, identical to July' % (len(may_set), MONTH))


def act_7_run_and_diff(actor, before):
    say('')
    say('[7] RECOMPUTE calc_runs.run_cycle(%s)' % CYCLE)
    summary = calc_runs.run_cycle(
        CYCLE, actor=actor,
        note='s104 GRID-1: the May-June grids at 2026-05-01. %s' % ANSWER)
    d = summary.as_dict()
    for k in ('scope', 'computed', 'calculated', 'held', 'to_hold',
              'to_calculated', 'unchanged', 'zero_held', 'skipped_total'):
        if k in d:
            say('    %-16s %s' % (k, d.get(k)))

    after = snapshot()
    say('')
    say('[8] WHAT MOVED')
    moved = []
    for pk in sorted(set(before) | set(after)):
        x, y = before.get(pk), after.get(pk)
        if x is None or y is None or (
                x['status'], x['net'], x['rate'], x['hold']) != (
                y['status'], y['net'], y['rate'], y['hold']):
            moved.append(pk)
    for pk in moved:
        x, y = before.get(pk, {}), after.get(pk, {})
        say('    %-28s %s/%s/%s  ->  %s/%s/%s'
            % (str((y or x).get('policy_no', '?'))[:28],
               x.get('status'), x.get('rate'), money(x.get('net')),
               y.get('status'), y.get('rate'), money(y.get('net'))))
        if x.get('hold') != y.get('hold'):
            say('        hold was : %s' % (x.get('hold') or '(none)')[:150])
            say('        hold now : %s' % (y.get('hold') or '(none)')[:150])
    if not moved:
        say('    (nothing)')
    MOVED['n'] = len(moved)

    rc = 0
    after_by_no = {r['policy_no']: r for r in after.values()}
    say('')
    say('[9] AGAINST THE PREDICTION')
    for pn, (rate, net, source) in EXPECTED.items():
        y = after_by_no.get(pn)
        if y is None:
            say('    %-28s MISSING from the cycle  ***' % pn[:28])
            rc = 1
            continue
        ok = (y['status'] == models.CommissionStatus.CALCULATED
              and y['rate'] == rate and y['net'] == net)
        say('    %-28s %s/%s/%s  expected CALCULATED/%s/%s  %s'
            % (pn[:28], y['status'], y['rate'], money(y['net']), rate,
               money(net), 'OK' if ok else '*** DIFFERS ***'))
        say('        %s' % source)
        if not ok:
            rc = 1

    say('')
    say('[10] THE HOLD -> HOLD RE-WORDINGS (no money moves; each predicted)')
    reworded = []
    for pk in moved:
        x, y = before.get(pk), after.get(pk)
        if not (x and y and x['status'] == 'HOLD' == y['status']):
            continue
        if (x['net'], x['rate']) != (y['net'], y['rate']):
            say('    *** %s stayed HOLD but its money moved: %s/%s -> %s/%s'
                % (y['policy_no'], x['rate'], money(x['net']),
                   y['rate'], money(y['net'])))
            rc = 1
            continue
        fragment, why = EXPECTED_REWORDED.get(y['policy_no'], ('', ''))
        if fragment and fragment in y['hold']:
            reworded.append(y['policy_no'])
            say('    %-28s -> %s' % (y['policy_no'][:28], fragment))
            say('        cause: %s' % why)
        else:
            say('    *** %s holds with an UNPREDICTED reason: %s'
                % (y['policy_no'], y['hold'][:180]))
            rc = 1
    if not reworded:
        say('    (none)')

    moved_nos = {(after.get(pk) or before.get(pk))['policy_no']
                 for pk in moved}
    unexpected = sorted(moved_nos - set(EXPECTED) - set(reworded))
    if unexpected:
        say('    *** UNEXPECTED movers (not in the prediction): %s ***'
            % unexpected)
        rc = 1

    calc_b = sum(1 for r in before.values() if r['status'] == 'CALCULATED')
    calc_a = sum(1 for r in after.values() if r['status'] == 'CALCULATED')
    hold_b = sum(1 for r in before.values() if r['status'] == 'HOLD')
    hold_a = sum(1 for r in after.values() if r['status'] == 'HOLD')
    net_b = sum((r['net'] or 0) for r in before.values()
                if r['status'] == 'CALCULATED')
    net_a = sum((r['net'] or 0) for r in after.values()
                if r['status'] == 'CALCULATED')
    say('')
    say('    CALCULATED %d -> %d;  HOLD %d -> %d' % (calc_b, calc_a,
                                                     hold_b, hold_a))
    say('    payable net %s -> %s (delta %s, expected %s)'
        % (money(net_b), money(net_a), money(net_a - net_b),
           money(EXPECTED_DELTA)))
    if net_a - net_b != EXPECTED_DELTA:
        say('    *** THE DELTA IS NOT THE PREDICTED %s ***'
            % money(EXPECTED_DELTA))
        rc = 1
    partners_b = len({r['policy_no'] for r in before.values()
                      if r['status'] == 'CALCULATED'})
    say('    priced records: %d -> %d' % (partners_b, len(
        [r for r in after.values() if r['status'] == 'CALCULATED'])))
    return rc


def main():
    ap = argparse.ArgumentParser(description='s104 GRID-1 May-June act.')
    ap.add_argument('--apply', action='store_true',
                    help='Commit. Without it everything rolls back.')
    ap.add_argument('--actor', default='tanish.ahire',
                    help='Username recorded on the audit rows - MUST exist '
                         'in the target database.')
    ap.add_argument('--sandbox', default='',
                    help='Path to a THROWAWAY sqlite copy to rehearse on.')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('MODE: %s' % ('APPLY (writing)' if opts.apply
                      else 'DRY RUN (everything rolls back at the end)'))
    if opts.sandbox:
        say('SANDBOX: %s' % opts.sandbox)
    actor = models.User.objects.filter(username=opts.actor).first()
    if actor is None:
        say('REFUSING: no user %r in this database. Pass --actor with one '
            'of: %s' % (opts.actor, ', '.join(sorted(
                models.User.objects.values_list('username', flat=True)))))
        return 2
    if not approvals.can_act(getattr(actor, 'role', None),
                             models.APPROVAL_CHAIN[0]):
        say('REFUSING: %s has role %r, which may not write cycle data '
            '(ADMIN or OPERATIONS).' % (actor.username,
                                        getattr(actor, 'role', None)))
        return 2
    say('ACTOR: %s (%s)' % (actor.username, actor.role))

    before = snapshot()
    before_dims = dimension_snapshot()
    say('records in the July cycle: %d   RateDimension rows: %d'
        % (len(before), len(before_dims)))
    say('')

    rc = 0
    try:
        with transaction.atomic():
            preconditions()
            act_1_load(before_dims)
            act_3_activate()
            act_4_slabs(actor)
            act_5_name_maps(actor)
            act_6_platform_entries(actor)
            rc = act_7_run_and_diff(actor, before)
            if dimension_snapshot() != before_dims:
                say('*** A RateDimension ROW MOVED DURING THE ACT ***')
                rc = 1
            if not opts.apply:
                transaction.set_rollback(True)
                say('')
                say('DRY RUN COMPLETE - the transaction is being rolled '
                    'back. Nothing above was kept.')
            elif rc != 0:
                transaction.set_rollback(True)
                say('')
                say('*** THE RUN DID NOT MATCH THE PREDICTION - rolled '
                    'back, nothing kept. Investigate before applying. ***')
    except SystemExit:
        raise
    except Exception:                                        # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0:
        say('')
        say('APPLIED (%d record(s) moved). On the HOSTED database this act '
            'is not finished until you also run an export + '
            'scripts/db_backup.py (the 3-day recovery window rule).'
            % (MOVED['n'] or 0))
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
