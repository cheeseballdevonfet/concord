r"""MOTORCAT-1 - the four insurers Pooja put in Cat A, and July re-priced.

SEAM (a) + (c). Writes NOTHING without --apply; a dry run rolls the whole
transaction back and still shows you the full before/after.

THE ANSWER BEING APPLIED. Pooja, 2026-09-03 17:53, answering ask 4 of the
2026-08-31 mail ("Bajaj Allianz, Zuno, IndusInd and Universal Sompo are on
neither motor category list - which category does each fall under?"),
verbatim: "We take them in Cat A." Raw transcript
`correspondence/2026-09-03-pooja-answers-RAW.md` line 47; D-56.

WHY THESE FOUR PAIRS ARE UNLIKE EVERY OTHER MOTOR PAIR. The others map a
master canonical name onto a key the BOOK already grants. These four are on
NEITHER of the book's row-4 list strings - read in full twice, 2026-08-28
and again 2026-09-03 against the md5-pinned July and May-June books - so the
CATEGORY comes from her mail, not from the sheet. That is why the pairs
carry her words in their provenance and why this act exists rather than a
bare `map_grid_names --apply`: an assignment the book cannot confirm is
worth a prediction it has to match.

NOT COST-NEUTRAL, AND THAT IS HER CALL. Cat A pays MORE than Cat B in every
row of both books. She was asked which category and answered Cat A; the
platform does not second-guess a rate the client owns. What it does do is
refuse to move anything she did not name.

UNLIKE SHRIRAM, ONE ANSWER COVERS BOTH BOOKS. The Shriram pair is still
excluded because the 70 book's own Cat A list omits it while the 85 book's
carries it, and ONE product-scoped table serves both slabs - so a pair would
price a TYPE_1 Shriram policy on a book that excludes it. These four are
absent from BOTH books' lists, so no book contradicts her answer for either
slab.

WHAT THIS WRITES: four MembershipEntry rows in the in-force
`motor_insurer_category` table, through the audited
grid_membership.add_alias service (one MEMBERSHIP_ALIAS_ADDED row each),
then one `calc_runs.run_cycle` over July. No rate, no formula, no grid
version and no policy is touched.

THE HOSTED-CANONICAL TWIN IS MEASURED, NEVER GUESSED (AUD-F1-004: hosted's
Royal Sundaram canonical is the SHORT spelling, local's the LONG, and the
first live motor re-calc priced 77 on hosted where local priced 82). After
the pairs are added this act reads the DISTINCT insurer spellings the
TARGET database's own July motor policies carry and REFUSES while any of
them has no category entry, naming the exact string to declare. A missing
twin surfaces as a loud refusal, never as quietly unpriced policies.

PREDICTED - MEASURED 2026-09-03 on a throwaway copy of the local database
(md5 d9354f615a0656718586dde20e9cd54e), and the act rolls back if reality
differs: EXACTLY 15 records move, every one HOLD -> CALCULATED, nothing
moves to HOLD, and the cycle's payable net rises by Rs 7,095.57. Every rate
below is a cell already loaded from the blessed book - 15/18 = the OD
bundle/comp rows on TYPE_1/TYPE_2, 27 = the TYPE_2 two-wheeler TP row.

USAGE:
    .venv\Scripts\python scripts\motorcat1.py --actor <user>          # dry run
    .venv\Scripts\python scripts\motorcat1.py --actor <user> --apply  # local
    .\scripts\hosted_apply.ps1 -Act motorcat1.py                       # hosted
    .venv\Scripts\python scripts\motorcat1.py --sandbox <copy.sqlite3> \
        --actor admin --apply

AFTER AN APPLY: 82 of the cycle's reconciliation verdicts go stale (the
records were re-priced), so re-run reconciliation - the same follow-on the
motor release needed. On HOSTED the act is not finished until you also run
an export + scripts/db_backup.py.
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
    os.environ['CONCORD_SECRET_KEY'] = 'motorcat1-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import (approvals, calc_runs, db_target,          # noqa: E402
                  grid_membership, grid_name_maps, models)

CYCLE = date(2026, 7, 1)
MOTOR = models.ProductLine.MOTOR
TABLE = 'motor_insurer_category'
ANSWER_FILE = 'correspondence/2026-09-03-pooja-answers-RAW.md'
ANSWERED = ('Bajaj Allianz General Insurance Company Limited',
            'Zuno General Insurance Ltd',
            'IndusInd General Insurance',
            'Universal Sompo General Insurance Company Limited')
NOTE = ('MOTORCAT-1 / D-56 (2026-09-03): Pooja, answer 4 of the 2026-08-31 '
        'mail, verbatim "We take them in Cat A." (%s line 47). The four '
        'insurers on NEITHER of the book row-4 lists.' % ANSWER_FILE)

# MEASURED, not predicted from the book: policy_no -> (rate, net payable).
# Every one is HOLD -> CALCULATED; nothing else in the cycle moves.
EXPECTED = {
    'OG-27-2495-1802-00001415': (Decimal('18.0000'), Decimal('192.34')),
    'OG-27-2495-1802-00001475': (Decimal('18.0000'), Decimal('188.27')),
    'OG-27-2495-1802-00001483': (Decimal('18.0000'), Decimal('190.04')),
    'OG-27-2495-1802-00001520': (Decimal('15.0000'), Decimal('208.06')),
    'OG-27-2495-1802-00001543': (Decimal('18.0000'), Decimal('191.64')),
    'OG-27-2495-1802-00001567': (Decimal('18.0000'), Decimal('188.63')),
    'OG-27-2495-1806-00000093': (Decimal('27.0000'), Decimal('277.37')),
    '00000001000336399': (Decimal('27.0000'), Decimal('2154.44')),
    '00000001000339405': (Decimal('27.0000'), Decimal('965.08')),
    '00000001000343320': (Decimal('27.0000'), Decimal('965.08')),
    '00000001000353715': (Decimal('27.0000'), Decimal('247.91')),
    '00000001000357096': (Decimal('27.0000'), Decimal('247.91')),
    '110722623080008576': (Decimal('15.0000'), Decimal('94.43')),
    '110722623110083577': (Decimal('15.0000'), Decimal('932.70')),
    'USGI/WEBAG/1328150/00/000': (Decimal('18.0000'), Decimal('51.67')),
}
EXPECTED_DELTA = Decimal('7095.57')
MOVED = {'n': None}


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
    rows = {}
    for pk, no, status, net, rate, hold, insurer, product in (
            models.CommissionRecord.objects
            .filter(policy__ingestion_batch__cycle_month=CYCLE)
            .values_list('policy_id', 'policy__policy_no', 'status',
                         'net_payable', 'rate_used', 'hold_reason',
                         'policy__insurer', 'policy__product')):
        rows[pk] = {'no': no, 'status': status, 'net': net, 'rate': rate,
                    'hold': hold or '', 'insurer': insurer,
                    'product': product}
    return rows


def payable(rows):
    return sum((r['net'] or Decimal('0')) for r in rows.values()
               if r['status'] == models.CommissionStatus.CALCULATED)


def pending_migrations():
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def in_force_table():
    return (models.MembershipTable.objects
            .filter(product=MOTOR, name=TABLE, is_archived=False,
                    effective_month__lte=CYCLE)
            .order_by('-effective_month').first())


def declared_pairs():
    return [p for p in grid_name_maps.PAIRS
            if p.table == TABLE and p.source_key in ANSWERED]


def preconditions():
    say('[0] PRECONDITIONS')
    pairs = declared_pairs()
    if len(pairs) != len(ANSWERED):
        raise SystemExit(
            'REFUSING: grid_name_maps declares %d of the %d answered '
            'insurers. This build predates MOTORCAT-1 - deploy first (an '
            'applied alias that is not declared is one book load from '
            'vanishing).' % (len(pairs), len(ANSWERED)))
    for pair in pairs:
        if pair.member_value != 'CAT_A':
            raise SystemExit('REFUSING: %s is declared %s, not CAT_A - the '
                             'build disagrees with her answer.'
                             % (pair.source_key, pair.member_value))
    say('    the four pairs are declared, all CAT_A: OK')
    table = in_force_table()
    if table is None:
        raise SystemExit('REFUSING: no %s table in force for %s.'
                         % (TABLE, CYCLE))
    say('    %s in force: id=%s effective %s (%d entries)'
        % (TABLE, table.pk, table.effective_month, table.entries.count()))
    counts = {}
    for insurer in (models.Policy.objects
                    .filter(ingestion_batch__cycle_month=CYCLE, product=MOTOR)
                    .values_list('insurer', flat=True)):
        counts[insurer] = counts.get(insurer, 0) + 1
    if not counts:
        raise SystemExit('REFUSING: this database has no July motor '
                         'policies - it is not the cycle this act is for.')
    say('    July motor policies: %d across %d insurer spellings'
        % (sum(counts.values()), len(counts)))
    for name in ANSWERED:
        say('        %-52s %d' % (name[:52], counts.get(name, 0)))
    return counts


def act_1_pairs(actor):
    say('')
    say('[1] %s: the four answered insurers -> CAT_A' % TABLE)
    added = 0
    for pair in declared_pairs():
        result = grid_membership.add_alias(
            MOTOR, TABLE, pair.source_key, pair.member_value, as_of=CYCLE,
            actor=actor, note=NOTE)
        added += 1 if result.created else 0
        say('    %-52s %s' % (pair.source_key[:52],
                              'ADDED' if result.created else 'already present'))
        for note in result.notes:
            say('        note: %s' % note[:160])
    return added


def act_1b_no_unmapped_spelling(counts):
    """THE HOSTED-CANONICAL TWIN CHECK. Every insurer spelling this
    database's own July motor policies carry must now have a category
    entry. A spelling with none is either a master divergence (the
    AUD-F1-004 shape) or an insurer nobody has categorised - both are
    refusals, because both end as policies that quietly do not price."""
    say('')
    say('[1b] EVERY July motor insurer spelling has a category entry')
    table = in_force_table()
    keys = set(table.entries.values_list('source_key', flat=True))
    missing = sorted((name, n) for name, n in counts.items()
                     if name not in keys)
    for name, n in missing:
        say('    *** NO ENTRY: %r (%d July motor polic%s) ***'
            % (name, n, 'y' if n == 1 else 'ies'))
    if missing:
        raise SystemExit(
            'REFUSING: %d insurer spelling(s) on this database\'s own July '
            'motor policies have no %s entry (named above). If one is a '
            'canonical spelling this checkout has never seen - the hosted '
            'twin shape - declare it in core/grid_name_maps.py with its '
            'provenance and redeploy. Never applied half-mapped: the '
            'unmapped ones would sit silently unpriced.'
            % (len(missing), TABLE))
    say('    all %d spellings mapped: OK' % len(counts))


def act_2_run_and_diff(actor, before):
    say('')
    say('[2] RECOMPUTE calc_runs.run_cycle(%s)' % CYCLE)
    summary = calc_runs.run_cycle(
        CYCLE, actor=actor,
        note='MOTORCAT-1: the four insurers to CAT_A (Pooja 2026-09-03 '
             'answer 4).').as_dict()
    for k in ('scope', 'computed', 'calculated', 'held', 'to_hold',
              'to_calculated', 'unchanged', 'recon_stale', 'zero_held',
              'skipped_total'):
        say('    %-16s %s' % (k, summary.get(k)))
    after = snapshot()

    say('')
    say('[3] WHAT MOVED')
    moved = []
    for pk in sorted(set(before) | set(after)):
        x, y = before.get(pk), after.get(pk)
        if x is None or y is None or (
                x['status'], x['net'], x['rate'], x['hold']) != (
                y['status'], y['net'], y['rate'], y['hold']):
            moved.append(pk)
    for pk in moved:
        x, y = before.get(pk, {}), after.get(pk, {})
        row = y or x
        say('    %-26s %-30s %s/%s/%s -> %s/%s/%s'
            % (row.get('no', '?')[:26], (row.get('insurer') or '')[:30],
               x.get('status'), x.get('rate'), money(x.get('net')),
               y.get('status'), y.get('rate'), money(y.get('net'))))
    if not moved:
        say('    (nothing)')
    MOVED['n'] = len(moved)

    say('')
    say('[4] AGAINST THE PREDICTION')
    rc = 0
    after_by_no = {r['no']: r for r in after.values()}
    before_by_no = {r['no']: r for r in before.values()}
    for no in sorted(EXPECTED):
        rate, net = EXPECTED[no]
        y = after_by_no.get(no)
        if y is None:
            say('    %-26s MISSING from the July cycle ***' % no[:26])
            rc = 1
            continue
        was = before_by_no.get(no, {})
        ok = (y['status'] == models.CommissionStatus.CALCULATED
              and y['rate'] == rate and y['net'] == net
              and was.get('status') == models.CommissionStatus.HOLD)
        say('    %-26s %s %s/%s  expected HOLD -> CALCULATED %s/%s  %s'
            % (no[:26], was.get('status'), y['rate'], money(y['net']),
               rate, money(net), 'OK' if ok else '*** DIFFERS ***'))
        if not ok:
            rc = 1
    moved_nos = {(after.get(pk) or before.get(pk))['no'] for pk in moved}
    unexpected = sorted(moved_nos - set(EXPECTED))
    if unexpected:
        say('    *** UNEXPECTED movers (she named four insurers; these are '
            'not among their records): %s ***' % unexpected)
        rc = 1
    to_hold = sorted(after[pk]['no'] for pk in moved
                     if pk in after
                     and after[pk]['status'] == models.CommissionStatus.HOLD)
    if to_hold:
        say('    *** MOVED TO HOLD - a category answer must only release: '
            '%s ***' % to_hold)
        rc = 1

    say('')
    delta = payable(after) - payable(before)
    say('    CALCULATED %d -> %d; HOLD %d -> %d'
        % (sum(1 for r in before.values()
               if r['status'] == models.CommissionStatus.CALCULATED),
           sum(1 for r in after.values()
               if r['status'] == models.CommissionStatus.CALCULATED),
           sum(1 for r in before.values()
               if r['status'] == models.CommissionStatus.HOLD),
           sum(1 for r in after.values()
               if r['status'] == models.CommissionStatus.HOLD)))
    say('    payable net: %s -> %s (delta %s, expected %s)  %s'
        % (money(payable(before)), money(payable(after)), money(delta),
           money(EXPECTED_DELTA),
           'OK' if delta == EXPECTED_DELTA else '*** DIFFERS ***'))
    if delta != EXPECTED_DELTA:
        rc = 1
    stale = summary.get('recon_stale') or 0
    if stale:
        say('')
        say('    NOTE: %d reconciliation verdict(s) are now STALE (their '
            'records were re-priced). Re-run reconciliation after this '
            'act - a standing verdict that predates a re-price is not '
            'evidence.' % stale)
    return rc


def main():
    ap = argparse.ArgumentParser(description='MOTORCAT-1: the four '
                                             'answered insurers -> CAT_A.')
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
        say('REFUSING: %s has role %r, which may not write July data '
            '(ADMIN or OPERATIONS).' % (actor.username,
                                        getattr(actor, 'role', None)))
        return 2
    say('ACTOR: %s (%s)' % (actor.username, actor.role))
    pending = pending_migrations()
    if pending:
        say('REFUSING: pending migration(s) %s - migrate first.'
            % ', '.join(pending))
        return 2
    say('MIGRATIONS: none pending')

    before = snapshot()
    say('records in the July cycle: %d (payable %s)'
        % (len(before), money(payable(before))))
    say('')
    rc = 0
    try:
        with transaction.atomic():
            counts = preconditions()
            act_1_pairs(actor)
            act_1b_no_unmapped_spelling(counts)
            rc = act_2_run_and_diff(actor, before)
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
    except Exception:                                      # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        rc = 1

    if opts.apply and rc == 0 and MOVED['n'] == 0:
        say('')
        say('ALREADY IN PLACE - nothing new was written: the four entries '
            'were present and no record moved.')
    elif opts.apply and rc == 0:
        say('')
        say('APPLIED. Two things remain: re-run reconciliation (the '
            're-priced records staled their verdicts), and on the HOSTED '
            'database an export + scripts/db_backup.py (the 3-day recovery '
            'window rule).')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
