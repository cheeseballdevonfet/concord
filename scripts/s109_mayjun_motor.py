r"""s109 MAY-JUNE MOTOR - load the May-June motor grid for both slabs, the
motor basis matrix and the declared motor name pairs at 2026-05-01, and
give the partners with May/June-dated policies a slab from that month.

WHY (s109 follow-on 10). The July cycle carries May- and June-dated motor
policies; D-43 prices each on its own month's grid, but the May-June motor
block was never loaded (_MAYJUN_MOTOR_SKIP), so all of them HOLD - while
finance's own July sheet pays them, at the rates the May-June books print.
Measured the same day: the 70% May-June motor block equals the July 70%
block on every cell, and the 85% one equals July's on every cell except
five Cat B formula cells July left blank, which stay undeclared
(grid_parse_specs.MAYJUN_MOTOR_BOOKS; tests_grid_mayjun.MayJuneMotorBook
Tests parse both books to prove it).

WHAT IT DOES, inside ONE transaction (a dry run rolls everything back):
  [1] parse + lint the two motor-only specs (md5-pinned May-June files);
  [2] persist + activate MOTOR/TYPE_1 and MOTOR/TYPE_2 @ 2026-05-01, each
      with exactly as many cells as the ACTIVE July motor version of its
      slab (the books are cell-equal - a different count refuses);
  [3] the finance 1.3 motor basis matrix @ 2026-05-01 (the same 16 rows as
      July - the matrix is finance's rule, not a month's rate);
  [4] map_grid_names --month 2026-05-01 --product MOTOR (the declared
      pairs, D-56 and the canonical aliases, onto the May table);
  [5] a slab from 2026-05-01 for every partner with a May/June-dated policy
      on the July cycle and no slab effective on its date - the SAME slab
      the partner holds for July (D-29: the Partner Type column IS the
      slab, and finance's July file states it once, not per month);
  [6] nothing else moves: no other grid version, no commission record (the
      re-price is scripts/reprice_against_sheet.py, belted by the sheet).

USAGE:
    .venv\Scripts\python scripts\s109_mayjun_motor.py                        # dry run
    .venv\Scripts\python scripts\s109_mayjun_motor.py --sandbox <copy> --actor admin --apply
    .venv\Scripts\python scripts\s109_mayjun_motor.py --apply --actor tanish.ahire
    .\scripts\hosted_apply.ps1 -Act s109_mayjun_motor.py -ActArgs '--actor','tanish.ahire'
"""
import argparse
import io
import os
import sys
import traceback
from datetime import date
from pathlib import Path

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
    os.environ['CONCORD_SECRET_KEY'] = 's109-mayjun-motor-throwaway'

import django                                              # noqa: E402
django.setup()

from django.core.management import call_command            # noqa: E402
from django.db import transaction                          # noqa: E402
from core import (db_target, grid_loader, grid_parse_specs,  # noqa: E402
                  models, motor_basis, partner_slabs)
from core.management.commands.grid_load_books import (  # noqa: E402
    blocking_version_for)

MONTH = date(2026, 5, 1)
JULY = date(2026, 7, 1)
CYCLE = JULY
NOTE = ('s109 follow-on 10: May-June motor (D-43). The partner holds the '
        'same slab for May-June as for July (D-29: Partner Type is the '
        'slab, stated once in finance\'s July file).')


class _Rollback(Exception):
    pass


def say(msg=''):
    print(msg, flush=True)


def versions_snapshot():
    return {v.pk: (str(v.product), v.partner_slab.code,
                   str(v.effective_month), v.status)
            for v in models.RateGridVersion.objects.select_related(
                'partner_slab')}


def slab_effective_on(partner, day):
    return (models.PartnerSlabAssignment.objects
            .filter(partner=partner, is_archived=False,
                    effective_month__lte=day)
            .order_by('-effective_month').first())


def main():
    ap = argparse.ArgumentParser(description='s109 May-June motor act.')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s109 MAY-JUNE MOTOR: %s' % ('APPLY - this WRITES' if opts.apply
                                     else 'DRY RUN - nothing is kept'))
    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            raise SystemExit('No user %r on this instance.' % opts.actor)
    if opts.apply and actor is None:
        raise SystemExit('REFUSED: --apply needs --actor.')

    for spec in grid_parse_specs.MAYJUN_MOTOR_BOOKS:
        if not (Path(ROOT) / spec['path_rel']).exists():
            raise SystemExit('REFUSING: book not on disk: %s'
                             % spec['path_rel'])

    before_versions = versions_snapshot()
    rec_before = {r.pk: (r.status, r.net_payable, r.hold_reason)
                  for r in models.CommissionRecord.objects.all()}
    rc = 0
    try:
        with transaction.atomic():
            created = []
            for spec in grid_parse_specs.MAYJUN_MOTOR_BOOKS:
                slab = models.PartnerSlab.objects.get(code=spec['slab_code'])
                say('')
                say('[1] PARSE + LINT %s' % spec['label'])
                book = grid_loader.parse_book(
                    str(Path(ROOT) / spec['path_rel']), spec)
                blocking = [f for f in book.findings
                            if f.severity == grid_loader.SEV_BLOCKING]
                if blocking:
                    raise SystemExit('REFUSING: book-level BLOCKING %s'
                                     % sorted({f.code for f in blocking}))
                by_id = {b['block_id']: b for b in spec['blocks']}
                parsed = [b for b in book.blocks if b.parsed]
                if [b.block_id for b in parsed] != ['motor_main']:
                    raise SystemExit('REFUSING: parsed %s, expected motor only'
                                     % [b.block_id for b in parsed])
                block = parsed[0]
                grid_loader.lint_parsed_block(block, by_id['motor_main'])
                if block.blocking:
                    raise SystemExit('REFUSING: motor BLOCKING %s' % sorted(
                        {f.code for f in block.blocking}))
                say('[2] PERSIST + ACTIVATE MOTOR/%s@%s' % (slab.code, MONTH))
                existing = blocking_version_for(block.product, slab, MONTH)
                if existing is not None:
                    say('    already version %s (%s) - skipped'
                        % (existing.pk, existing.status))
                    continue
                july = models.RateGridVersion.objects.filter(
                    product=models.ProductLine.MOTOR, partner_slab=slab,
                    effective_month=JULY,
                    status=models.GridVersionStatus.ACTIVE).first()
                if july is None:
                    raise SystemExit('REFUSING: no ACTIVE July motor version '
                                     'for %s to compare against.' % slab.code)
                version = grid_loader.persist_draft(
                    block, by_id['motor_main'], slab, MONTH, actor=actor,
                    source_ref=('%s: %s md5=%s block=motor_main '
                                'repr=DISPLAYED'
                                % (spec['load_ref'], spec['label'],
                                   spec['md5'])),
                    rate_repr=grid_loader.RATE_REPR_DISPLAYED)
                n_new, n_july = version.cells.count(), july.cells.count()
                say('    DRAFT version %s: %d cells (July %s: %d cells)'
                    % (version.pk, n_new, july.pk, n_july))
                new_cells = {(c.key_signature, str(c.rate), c.basis)
                             for c in version.cells.all()}
                july_cells = {(c.key_signature, str(c.rate), c.basis)
                              for c in july.cells.filter(is_archived=False)}
                if new_cells != july_cells:
                    say('    *** REFUSED: the May-June cells differ from '
                        'the ACTIVE July version: only May %s / only July %s'
                        % (sorted(new_cells - july_cells)[:5],
                           sorted(july_cells - new_cells)[:5]))
                    rc = 1
                grid_loader.activate_version(version, actor=actor)
                version.refresh_from_db()
                say('    ACTIVE version %s' % version.pk)
                created.append(version)

            say('')
            say('[3] MOTOR BASIS MATRIX @ %s' % MONTH)
            made, skipped = motor_basis.load_motor_basis_matrix(
                MONTH, actor=actor)
            say('    %d created, %d already present' % (made, skipped))

            say('')
            say('[4] DECLARED MOTOR NAME PAIRS @ %s' % MONTH)
            args = ['map_grid_names', '--month', MONTH.isoformat(),
                    '--product', 'MOTOR', '--apply']
            if actor is not None:
                args += ['--actor', actor.username]
            args += ['--note', 's109 follow-on 10 May-June motor']
            out = io.StringIO()
            call_command(*args, stdout=out)
            tail = [l for l in out.getvalue().splitlines() if l.strip()]
            say('    %s' % (tail[-1][:140] if tail else '(no output)'))

            say('')
            say('[5] SLABS FROM %s for May/June-dated policies' % MONTH)
            pols = (models.Policy.objects
                    .filter(ingestion_batch__cycle_month=CYCLE,
                            issue_date__gte=MONTH, issue_date__lt=JULY)
                    .select_related('partner'))
            needed = {}
            for pol in pols:
                if pol.partner_id is None:
                    continue
                if slab_effective_on(pol.partner, pol.issue_date) is None:
                    needed.setdefault(pol.partner, []).append(pol.policy_no)
            for partner, nos in sorted(needed.items(),
                                       key=lambda kv: kv[0].name):
                july_slab = slab_effective_on(partner, JULY)
                if july_slab is None:
                    say('    *** REFUSED: %s holds no July slab either.'
                        % partner.name)
                    rc = 1
                    continue
                row = partner_slabs.assign_slab(partner, july_slab.slab, MONTH,
                                                actor=actor, note=NOTE[:200])
                say('    %-40s %s from %s (assignment %s) for %s'
                    % (partner.name[:40], july_slab.slab.code, MONTH, row.pk,
                       sorted(nos)))

            say('')
            say('[6] NOTHING ELSE MAY MOVE')
            after_versions = versions_snapshot()
            changed = [pk for pk in set(before_versions) | set(after_versions)
                       if before_versions.get(pk) != after_versions.get(pk)]
            for pk in sorted(changed):
                a = after_versions.get(pk)
                ok = (pk not in before_versions and a is not None
                      and a[0] == str(models.ProductLine.MOTOR)
                      and a[2] == str(MONTH) and a[3] == 'ACTIVE')
                say('    version %s: %s -> %s %s' % (
                    pk, before_versions.get(pk), a,
                    'ok' if ok else '*** REFUSED'))
                if not ok:
                    rc = 1
            rec_after = {r.pk: (r.status, r.net_payable, r.hold_reason)
                         for r in models.CommissionRecord.objects.all()}
            if rec_after != rec_before:
                say('    *** REFUSED: a commission record moved inside '
                    'this act.')
                rc = 1
            else:
                say('    no commission record moved (the re-price is the '
                    'next act)')

            if rc:
                transaction.set_rollback(True)
                say('')
                say('*** REFUSAL(S) - rolled back, nothing kept. ***')
            elif not opts.apply:
                raise _Rollback()
    except _Rollback:
        say('')
        say('DRY RUN - rolled back. Nothing was written.')
        return 0
    except SystemExit:
        raise
    except Exception:                                        # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        return 1
    if rc:
        return 1
    if opts.apply:
        say('')
        say('APPLIED. Next: scripts/reprice_against_sheet.py.')
    return 0


if __name__ == '__main__':
    sys.exit(main())
