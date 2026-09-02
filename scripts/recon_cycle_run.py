"""RECON-1 stage 3 - THE LIVE RECONCILE: one merged run per insurer over
the real insurer statements, against the database this shell points at.

THE FIRST REAL RECONCILIATION. Everything it does was rehearsed on
sandbox copies of the real database three times (s107; the last two runs
reproduced each other and the stage-1 dry run to the record) and the
mechanism is refuter-hardened (D-50): per-insurer scope keyed on the
insurer FK, one MERGED run per insurer (a weekly file can never destroy
its sibling's verdicts), a loud warning on any zero-record run, and the
per-record coverage note at the pay point for everything left untouched.

WHAT IT WRITES (seam (c) - run ONLY with the session's recorded go, and
ONLY after a fresh `python scripts/db_backup.py`): ReconciliationRun +
InsurerMisRow + ReconciliationItem rows, OPEN payout holds where the
statement disagrees or is silent about a scoped record,
`incoming_commission` mirrored onto MATCHED records, STAGED notifications
(never dispatched - seam (b)), and one audit row per run. It changes NO
money figure - reconciliation flags and holds, it never computes.

DRY-RUN BY DEFAULT: prints the exact plan (insurer -> files -> scope) and
writes nothing. Refuses to run onto a cycle that already has runs UNLESS
--rerun is passed - the corrected re-run is its own explicit decision,
and the motor release made it (s107: the July re-price recomputed 35
records whose standing verdicts now describe superseded figures, and
run_calc_cycle said RE-RUN RECONCILIATION out loud). A re-run creates
NEW runs over the CURRENT scope (the newly priced motor records enter
reconciliation for the first time); recon.reconcile_run's own
re-upload-as-correction model does the rest - each record's prior OPEN
hold is SUPERSEDED by its fresh verdict and a same-cycle re-run never
inflates cycles_carried.

USAGE:
    .venv\\Scripts\\python scripts\\recon_cycle_run.py              # plan
    .venv\\Scripts\\python scripts\\recon_cycle_run.py --apply --actor admin
    .venv\\Scripts\\python scripts\\recon_cycle_run.py --rerun --apply --actor admin
    .venv\\Scripts\\python scripts\\recon_cycle_run.py --readback   # zero writes
    (hosted: set DATABASE_URL first, same as every hosted act)
"""
import argparse
import os
import sys
from collections import defaultdict
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'recon-cycle-run-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.contrib.auth import get_user_model             # noqa: E402

from core import calc_runs, models, recon, recon_statement_maps  # noqa: E402

DROP = os.path.join(ROOT, 'client_data', 'reincomingcommissionconcord')
CYCLE = date(2026, 7, 1)


def gather_plan():
    """[(insurer, mapping_row, [filenames])] for every drop file with an
    ACTIVE mapping row on THIS database; prints what is skipped and why."""
    by_insurer = defaultdict(list)
    for fname in sorted(os.listdir(DROP)):
        if fname in recon_statement_maps.REFUSED_FILES:
            print('  skip %-48s refused by decision: %s'
                  % (fname, recon_statement_maps.REFUSED_FILES[fname][:40]))
            continue
        layout_name = recon_statement_maps.FILE_LAYOUTS.get(fname)
        if layout_name is None:
            print('  skip %-48s NO DECLARED LAYOUT - declare it first'
                  % fname)
            continue
        row = models.MisColumnMapping.objects.filter(
            name='RECON-1 %s' % layout_name, is_active=True).first()
        if row is None or not row.insurer_id:
            print('  skip %-48s no active pinned mapping row on this '
                  'database (layout %s)' % (fname, layout_name))
            continue
        by_insurer[row.insurer_id].append((fname, row))
    return by_insurer


def read_back(scope_all, superseded_label):
    """Print the standing verification, read from the DATABASE (never from
    the apply loop's own counters). Zero writes - also runs standalone via
    --readback, because the first live re-run crashed on this very block
    (AuditLog's field is `timestamp`, not `created_at`) AFTER all writes
    had committed, leaving both instances applied but unread."""
    latest = {}
    superseded = 0
    for item in models.ReconciliationItem.objects.filter(
            cycle_month=CYCLE).order_by('created_at', 'id'):
        if item.commission_record_id in latest:
            superseded += 1
        latest[item.commission_record_id] = item
    verdicts = defaultdict(int)
    holds = 0
    for item in latest.values():
        verdicts[item.match_result] += 1
        holds += (item.hold_state == models.HoldState.OPEN)
    uncovered = [r for r in scope_all if r.id not in latest]
    print('standing (read back): %d covered, verdicts %s, %d OPEN holds, '
          '%d %s, %d uncovered'
          % (len(latest), dict(verdicts), holds, superseded,
             superseded_label, len(uncovered)))
    # The statement the re-run exists to make true: every covered record's
    # LATEST item postdates the last calc run, so no standing verdict
    # describes superseded figures any more. (Uncovered records - insurers
    # that sent no statement - are counted above and caught per record at
    # the pay point by invoices.unreconciled_note.)
    last_calc = models.AuditLog.objects.filter(
        action='calc_run_executed').order_by('-timestamp').first()
    if last_calc is not None:
        predating = sum(1 for item in latest.values()
                        if item.created_at < last_calc.timestamp)
        print('covered records whose latest item PREDATES the last calc run '
              '(%s): %d (0 = every standing verdict is about the current '
              'figures)' % (last_calc.timestamp.strftime('%Y-%m-%d %H:%M'),
                            predating))
    # Labels tell the truth about their own scope (s107: the first cut said
    # "this cycle" over two all-time counts; hosted's history made the lie
    # visible on the very first live run).
    print('runs this cycle: %d | mis rows (all-time): %d | '
          'recon-run audit rows (all-time, append-only): %d | '
          'notifications (all-time): %d'
          % (models.ReconciliationRun.objects.filter(
                 cycle_month=CYCLE).count(),
             models.InsurerMisRow.objects.count(),
             models.AuditLog.objects.filter(
                 action=recon.RUN_AUDIT_ACTION).count(),
             models.Notification.objects.count()))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true',
                    help='write (default: dry-run plan, nothing written)')
    ap.add_argument('--actor',
                    help='username for the runs (required with --apply)')
    ap.add_argument('--rerun', action='store_true',
                    help='re-reconcile a cycle that already has runs (the '
                         'post-recompute corrected re-run; prior OPEN holds '
                         'are superseded by fresh verdicts)')
    ap.add_argument('--readback', action='store_true',
                    help='print the standing verification only - ZERO '
                         'writes (for reading a completed apply back off '
                         'either database)')
    args = ap.parse_args()

    target = ('DATABASE_URL' if os.environ.get('DATABASE_URL')
              else 'local sqlite')
    print('database: %s' % target)
    existing = models.ReconciliationRun.objects.filter(
        cycle_month=CYCLE).count()
    if args.readback:
        if args.apply or args.rerun:
            print('REFUSING: --readback is read-only; drop --apply/--rerun.')
            return 2
        if not existing:
            print('REFUSING: no runs exist for %s - nothing to read back.'
                  % CYCLE)
            return 2
        scope_all = list(recon.default_scope_for_cycle(CYCLE))
        print('READ-BACK ONLY (zero writes): %d run(s) for %s, current '
              'scope %d record(s)' % (existing, CYCLE, len(scope_all)))
        read_back(scope_all,
                  'record(s) carrying replaced verdicts (>1 item; a re-run '
                  'replaces, never edits)')
        return 0
    if existing and not args.rerun:
        print('REFUSING: %d ReconciliationRun row(s) already exist for %s. '
              'A corrected / post-recompute re-run must be explicit: pass '
              '--rerun.' % (existing, CYCLE))
        return 2
    if args.rerun and not existing:
        print('REFUSING: --rerun passed but NO runs exist for %s - this '
              'would be the FIRST reconcile; run without --rerun.' % CYCLE)
        return 2
    if args.rerun:
        # The posture the re-run exists to clear, measured on THIS database
        # before anything is written. `_recon_posture` is the exact predicate
        # run_calc_cycle used when it counted the stale records out loud.
        scope_now = list(recon.default_scope_for_cycle(CYCLE))
        stale = sum(1 for r in scope_now if calc_runs._recon_posture(r)[1])
        verified = sum(1 for r in scope_now
                       if calc_runs._recon_posture(r)[0])
        print('RE-RUN MODE: %d standing run(s) for %s. Current scope %d '
              'record(s): %d carry unmatched (MISMATCH/NOT_FOUND, '
              'unreleased) items, %d carry MATCHED/released evidence. New '
              'runs supersede each record\'s prior OPEN hold; same-cycle '
              'carry does not age holds.'
              % (existing, CYCLE, len(scope_now), stale, verified))

    plan = gather_plan()
    scope_all = list(recon.default_scope_for_cycle(CYCLE))
    print('cycle %s: reconcilable scope %d record(s); %d insurer run(s) '
          'planned' % (CYCLE, len(scope_all), len(plan)))
    for insurer_id, files in sorted(plan.items()):
        insurer = models.Insurer.objects.get(pk=insurer_id)
        scoped = recon.scope_for_run(CYCLE, files[0][1])
        print('  %-52s %d file(s), scope %d'
              % (insurer.canonical_name, len(files), len(list(scoped))))

    if not args.apply:
        print('\nDRY-RUN: nothing written. Take a fresh backup '
              '(scripts/db_backup.py), then re-run with %s--apply --actor '
              '<username>.' % ('--rerun ' if args.rerun else ''))
        return 0
    if not args.actor:
        print('REFUSING: --apply needs --actor <username>.')
        return 2
    actor = get_user_model().objects.filter(username=args.actor).first()
    if actor is None:
        print('REFUSING: no user %r on this database.' % args.actor)
        return 2

    totals = {'matched': 0, 'mismatch': 0, 'not_found': 0, 'on_hold': 0,
              'total': 0}
    for insurer_id, files in sorted(plan.items()):
        insurer = models.Insurer.objects.get(pk=insurer_id)
        sources = []
        for fname, row in files:
            with open(os.path.join(DROP, fname), 'rb') as fh:
                sources.append((fname, fh.read(), row))
        run = models.ReconciliationRun.objects.create(
            cycle_month=CYCLE,
            original_filename='; '.join(f for f, _r in files)[:500],
            uploaded_by=actor)
        records = recon.scope_for_run(CYCLE, files[0][1])
        report = recon.reconcile_statement_sources(run, sources, records)
        for k in totals:
            totals[k] += report[k]
        print('  %-52s -> %s' % (insurer.canonical_name, report))

    print('\n== APPLIED: %d run(s); totals %s ==' % (len(plan), totals))
    read_back(scope_all,
              'supersessions (each a prior verdict this re-run replaced)'
              if args.rerun else 'supersessions (must be 0)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
