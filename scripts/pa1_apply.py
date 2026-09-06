r"""PA-1 (D-60) - the data half: segments backfilled, the PA row declared.

SEAM (a) + (c). Writes NOTHING without --apply; a dry run rolls the whole
transaction back and still shows the full before/after.

THE ANSWER BEING APPLIED. Pooja, 2026-09-03 answer 5.2, verbatim: "PA
policy in health will always come as health -PA as a segment"
(`correspondence/2026-09-03-pooja-answers-RAW.md` line 50). With her
2026-08-19 "PA policy will take health Grid PA section in the end of the
Grid" (D-23), that settles both halves: WHICH row (ROW_PA) and HOW a policy
is recognised as PA (its SEGMENT).

WHAT THE CODE HALF SHIPPED (this act refuses on a build without it):
  - `normalize.is_health_pa_segment` - ONE home for the two spellings;
  - ingestion: `segment` FALLS BACK to the cell the product line was read
    from when a layout maps no `segment` column (every tracked layout maps
    none, so the field was '' BY CONSTRUCTION on every policy - the F-8
    Remark scar, recurring);
  - the resolver: a TOTAL derived input `health_pa_segment`, and membership
    conditions read through the same input path as every other field;
  - grid_name_maps: one ROW_PA pair per declared health insurer, keyed on
    that boolean.

WHAT THIS ACT WRITES, IN THREE STEPS:
  [1] BACKFILL. Every staged row whose layout maps no `segment` column and
      whose segment is '' gets the raw value of its own product cell - the
      exact value the front door now derives, read from the row's own
      provenance (`IngestionRow.raw`), never guessed - and its consolidated
      Policy gets the same. WHY: `segment` is part of the CONTENT signature
      (ingestion._content_sig), so without this a re-upload of an
      already-loaded book would surface one CONFLICT per row ('' vs
      'Health'). Loud, not silent - but 189 conflicts is noise, and the
      fix is to make stored history agree with the rule. Identity
      (policy_dedup_key) does not include segment, so nothing duplicates.
  [2] THE PA ROW. One `health_rate_row` entry per declared health insurer
      (WHEN health_pa_segment=True -> ROW_PA), through the audited
      grid_membership.add_alias service - the same path every other
      declared pair takes, so `map_grid_names` re-applies it on a month
      roll and the alias_declared gate covers it.
  [3] RECOMPUTE July. PREDICTED: NOTHING MOVES. No July policy carries the
      PA segment (the one Health-PA row in the book was Tirupati's, held at
      staging, never a policy), and for every other policy the new
      condition is decidably False, so the ordinary row wins exactly as
      before. A mover here is a defect, and the act rolls back on one.

MEASURED 2026-09-06 on the local database (all 189 policies, one linked
row each): Motor 116, Health 55, SME 13, Health-Travel 4, Sme 1 - every
value a true raw cell, including the F-5 travel row the book segments
'Sme'. 532 of 597 staged rows blank.

USAGE:
    .venv\Scripts\python scripts\pa1_apply.py --actor admin          # dry run
    .venv\Scripts\python scripts\pa1_apply.py --actor admin --apply  # local
    .\scripts\hosted_apply.ps1 -Act pa1_apply.py                      # hosted
    .venv\Scripts\python scripts\pa1_apply.py --sandbox <copy.sqlite3> \
        --actor admin --apply

AFTER AN APPLY: no FIGURE moves, but the calc run's timestamp advances, and
the platform's own readback invariant ("covered records whose latest item
PREDATES the last calc run") is timestamp-based - so it will report every
covered record as stale until reconciliation re-runs. Re-run it; it costs
minutes and keeps the ledger's own check true. On HOSTED the act is not
finished until you also run an export + scripts/db_backup.py.
"""
import argparse
import os
import sys
import traceback
from collections import Counter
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
    os.environ['CONCORD_SECRET_KEY'] = 'pa1-apply-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.db import connection, transaction              # noqa: E402
from django.db.migrations.executor import MigrationExecutor  # noqa: E402
from core import (approvals, calc_runs, db_target,          # noqa: E402
                  grid_membership, grid_name_maps, ingestion, models,
                  normalize)

CYCLE = date(2026, 7, 1)
HEALTH = models.ProductLine.HEALTH
TABLE = 'health_rate_row'
PA_KEY = 'health_pa_segment'
ANSWER_FILE = 'correspondence/2026-09-03-pooja-answers-RAW.md'
NOTE = ('PA-1 / D-60 (2026-09-06): Pooja, answer 5.2 of the 2026-08-31 '
        'mail, verbatim "PA policy in health will always come as health '
        '-PA as a segment" (%s line 50). The health grid\'s own PA block '
        '(ROW_PA), for every declared health insurer.' % ANSWER_FILE)
BACKFILL_ACTION = 'POLICY_SEGMENT_BACKFILLED'

# MEASURED on local: what the backfill writes, per (product, value).
EXPECTED_POLICY_BACKFILL = {
    ('MOTOR', 'Motor'): 116,
    ('HEALTH', 'Health'): 55,
    ('SME', 'SME'): 13,
    ('TRAVEL', 'Health-Travel'): 4,
    ('TRAVEL', 'Sme'): 1,
}
MOVED = {'n': None, 'backfilled': 0, 'added': 0}


def say(msg=''):
    print(msg, flush=True)


def money(v):
    return '-' if v is None else format(v, ',.2f')


def snapshot():
    rows = {}
    for pk, no, status, net, rate, hold in (
            models.CommissionRecord.objects
            .filter(policy__ingestion_batch__cycle_month=CYCLE)
            .values_list('policy_id', 'policy__policy_no', 'status',
                         'net_payable', 'rate_used', 'hold_reason')):
        rows[pk] = {'no': no, 'status': status, 'net': net, 'rate': rate,
                    'hold': hold or ''}
    return rows


def payable(rows):
    return sum((r['net'] or Decimal('0')) for r in rows.values()
               if r['status'] == models.CommissionStatus.CALCULATED)


def pending_migrations():
    executor = MigrationExecutor(connection)
    plan = executor.migration_plan(executor.loader.graph.leaf_nodes())
    return [str(m) for m, _backwards in plan]


def pa_pairs():
    return [p for p in grid_name_maps.PAIRS
            if p.table == TABLE and p.match_attrs == {PA_KEY: True}]


def preconditions():
    say('[0] PRECONDITIONS')
    if not hasattr(normalize, 'is_health_pa_segment'):
        raise SystemExit('REFUSING: this build has no '
                         'normalize.is_health_pa_segment - it predates '
                         'PA-1. Deploy first.')
    say('    build carries is_health_pa_segment: OK (%s)'
        % ', '.join(repr(k) for k in normalize.HEALTH_PA_SEGMENT_KEYS))
    pairs = pa_pairs()
    sources = {p.source_key for p in grid_name_maps.PAIRS
               if p.table == TABLE}
    if not pairs or len(pairs) != len(sources):
        raise SystemExit('REFUSING: %d PA pairs declared for %d health '
                         'insurers - the build disagrees with itself.'
                         % (len(pairs), len(sources)))
    say('    %d PA pairs declared, one per declared health insurer: OK'
        % len(pairs))
    table = (models.MembershipTable.objects
             .filter(product=HEALTH, name=TABLE, is_archived=False,
                     effective_month__lte=CYCLE)
             .order_by('-effective_month').first())
    if table is None:
        raise SystemExit('REFUSING: no %s table in force for %s.'
                         % (TABLE, CYCLE))
    say('    %s in force: id=%s effective %s (%d entries)'
        % (TABLE, table.pk, table.effective_month, table.entries.count()))
    if not models.RateGridCell.objects.filter(
            version__product=HEALTH,
            version__status=models.GridVersionStatus.ACTIVE,
            key__rate_row='ROW_PA').exists():
        raise SystemExit('REFUSING: no ACTIVE health version carries a '
                         'ROW_PA cell - the PA row would map to nothing.')
    say('    ROW_PA is a cell on an ACTIVE health version: OK')
    pa_now = [p for p in models.Policy.objects.filter(
        ingestion_batch__cycle_month=CYCLE)
        if normalize.is_health_pa_segment(p.segment)]
    say('    July policies already carrying the PA segment: %d' % len(pa_now))


def act_1_backfill():
    say('')
    say('[1] BACKFILL segment from each row\'s OWN product cell')
    rows_done = 0
    policy_counts = Counter()
    mismatched = []
    qs = (models.IngestionRow.objects
          .filter(segment='')
          .select_related('batch__source_template', 'policy'))
    for row in qs.iterator():
        template = row.batch.source_template
        if template is None or template.column_map.get('segment'):
            continue
        label = template.column_map.get('product')
        if not label:
            continue
        value = ingestion._cell_str((row.raw or {}).get(label)).strip()
        if not value:
            continue
        row.segment = value
        row.save(update_fields=['segment'])
        rows_done += 1
        policy = row.policy
        if policy is not None and policy.segment == '':
            policy.segment = value
            policy.save(update_fields=['segment'])
            policy_counts[(str(policy.product), value)] += 1
        elif policy is not None and policy.segment != value:
            mismatched.append((policy.policy_no, policy.segment, value))
    say('    staged rows backfilled : %d' % rows_done)
    say('    policies backfilled    : %d' % sum(policy_counts.values()))
    for (product, value), n in sorted(policy_counts.items(),
                                      key=lambda kv: -kv[1]):
        say('        %-8s %-16r %d' % (product, value, n))
    if mismatched:
        say('    *** %d polic(ies) already carried a DIFFERENT segment from '
            'their own row - not touched, and this is a refusal: %s ***'
            % (len(mismatched), mismatched[:5]))
        raise SystemExit('REFUSING: stored segment disagrees with the '
                         'row\'s own cell; investigate before applying.')
    left = models.Policy.objects.filter(
        segment='', ingestion_rows__isnull=False).distinct().count()
    say('    policies still blank with a linked row: %d' % left)
    MOVED['backfilled'] = sum(policy_counts.values())
    return dict(policy_counts), left


def act_2_pa_row(actor):
    say('')
    say('[2] %s: WHEN %s=True -> ROW_PA, per declared health insurer'
        % (TABLE, PA_KEY))
    added = 0
    for pair in pa_pairs():
        result = grid_membership.add_alias(
            HEALTH, TABLE, pair.source_key, pair.member_value, as_of=CYCLE,
            actor=actor, note=NOTE, match_attrs=dict(pair.match_attrs))
        added += 1 if result.created else 0
        say('    %-52s %s' % (pair.source_key[:52],
                              'ADDED' if result.created else 'already present'))
        for note in result.notes:
            say('        note: %s' % note[:160])
    MOVED['added'] = added
    return added


def act_3_recompute(actor, before):
    say('')
    say('[3] RECOMPUTE calc_runs.run_cycle(%s) - predicted: nothing moves'
        % CYCLE)
    summary = calc_runs.run_cycle(
        CYCLE, actor=actor,
        note='PA-1: the PA segment row declared; no July policy carries it '
             '(Pooja 2026-09-03 answer 5.2).').as_dict()
    for k in ('scope', 'computed', 'to_hold', 'to_calculated', 'unchanged',
              'recon_stale', 'skipped_total'):
        say('    %-16s %s' % (k, summary.get(k)))
    after = snapshot()
    moved, reworded = [], []
    for pk in sorted(set(before) | set(after)):
        x, y = before.get(pk), after.get(pk)
        if x is None or y is None:
            moved.append(pk)
            continue
        if (x['status'], x['net'], x['rate']) != (y['status'], y['net'],
                                                  y['rate']):
            moved.append(pk)
        elif x['hold'] != y['hold']:
            reworded.append(pk)
    say('')
    say('[4] AGAINST THE PREDICTION')
    rc = 0
    for pk in moved:
        x, y = before.get(pk, {}), after.get(pk, {})
        say('    *** MOVED %-22s %s/%s/%s -> %s/%s/%s ***'
            % ((y or x).get('no', '?'), x.get('status'), x.get('rate'),
               money(x.get('net')), y.get('status'), y.get('rate'),
               money(y.get('net'))))
        rc = 1
    for pk in reworded:
        say('    *** HOLD REASON CHANGED on %s: %s ***'
            % (after[pk]['no'], after[pk]['hold'][:140]))
        rc = 1
    MOVED['n'] = len(moved) + len(reworded)
    say('    records moved: %d (expected 0)  %s'
        % (len(moved), 'OK' if not moved else '*** DIFFERS ***'))
    say('    hold reasons changed: %d (expected 0)  %s'
        % (len(reworded), 'OK' if not reworded else '*** DIFFERS ***'))
    delta = payable(after) - payable(before)
    say('    payable net: %s -> %s (delta %s, expected 0.00)  %s'
        % (money(payable(before)), money(payable(after)), money(delta),
           'OK' if delta == 0 else '*** DIFFERS ***'))
    if delta != 0:
        rc = 1
    return rc


def check_backfill(policy_counts, left):
    say('')
    say('[5] THE BACKFILL AGAINST THE PREDICTION')
    rc = 0
    for key in sorted(set(EXPECTED_POLICY_BACKFILL) | set(policy_counts)):
        want = EXPECTED_POLICY_BACKFILL.get(key, 0)
        got = policy_counts.get(key, 0)
        ok = want == got
        say('    %-8s %-16r got %3d  expected %3d  %s'
            % (key[0], key[1], got, want, 'OK' if ok else '*** DIFFERS ***'))
        if not ok:
            rc = 1
    say('    policies still blank with a linked row: %d (expected 0)  %s'
        % (left, 'OK' if left == 0 else '*** DIFFERS ***'))
    if left:
        rc = 1
    # The invariant that makes a re-upload agree with stored history:
    # every consolidated policy's segment equals its own row's.
    bad = 0
    for row in (models.IngestionRow.objects
                .filter(policy__isnull=False)
                .select_related('policy').iterator()):
        if row.policy.segment != row.segment:
            bad += 1
    say('    consolidated rows whose policy disagrees on segment: %d '
        '(expected 0)  %s' % (bad, 'OK' if bad == 0 else '*** DIFFERS ***'))
    if bad:
        rc = 1
    return rc


def main():
    ap = argparse.ArgumentParser(description='PA-1: segments backfilled, '
                                             'the PA row declared.')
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
            preconditions()
            counts, left = act_1_backfill()
            act_2_pa_row(actor)
            rc = act_3_recompute(actor, before)
            rc = check_backfill(counts, left) or rc
            if rc == 0 and MOVED['backfilled']:
                models.AuditLog.objects.create(
                    actor=actor, action=BACKFILL_ACTION,
                    entity_type='Policy', entity_id='*',
                    before_values={'segment': ''},
                    after_values={'policies': MOVED['backfilled'],
                                  'by_product_and_value': {
                                      '%s|%s' % k: v
                                      for k, v in counts.items()},
                                  'rule': 'segment <- the product cell, '
                                          'where the layout maps no '
                                          'segment column (PA-1 / D-60)',
                                  'note': NOTE})
                say('')
                say('    one %s audit row written' % BACKFILL_ACTION)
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

    if opts.apply and rc == 0 and not MOVED['backfilled'] \
            and not MOVED['added']:
        say('')
        say('ALREADY IN PLACE - nothing new was written.')
    elif opts.apply and rc == 0:
        say('')
        say('APPLIED. No figure moved - but the calc run timestamp advanced, '
            'so the reconciliation readback will call every covered record '
            'stale until you re-run reconciliation; do that. On the HOSTED '
            'database the act is not finished until you also run an export '
            '+ scripts/db_backup.py.')
    return rc


if __name__ == '__main__':
    raise SystemExit(main())
