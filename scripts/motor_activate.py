"""MOTOR ACTIVATION (s107) - the four config acts that turn the released
motor code path on, against the database this shell points at.

Runs ONLY with the session's recorded go (ledger s107 follow-on 12: "do
these items then u have my go", banked for the motor build). DRY-RUN BY
DEFAULT - prints exactly what each act would write. The four acts, in
dependency order:

  1. RateDimension(MOTOR, vehicle_row).source_ref = 'vehicle_row' - the
     dimension row predates the derivation and carries '' (the D-03 gate
     4 hole); the code's parse spec now declares it, and the LIVE row
     must match. Audited.
  2. Load the MotorBasisRule matrix (finance 1.3, approved s24) at
     effective 2026-07-01 - motor_basis.load_motor_basis_matrix, already
     idempotent + audited per row.
  3. Apply the declared MOTOR name pairs (grid_name_maps._MOTOR_S107)
     via the audited map_grid_names machinery.
  4. ACTIVATE the two DRAFT July motor grid versions (TYPE_1 + TYPE_2)
     via grid_loader.activate_version - the explicit audited act; only
     DRAFTs activate.

Rehearse on a SANDBOX COPY first (scripts convention); the live apply is
its own act. USAGE:
    .venv\\Scripts\\python scripts\\motor_activate.py                # dry run
    .venv\\Scripts\\python scripts\\motor_activate.py --apply --actor admin
"""
import argparse
import os
import sys
from datetime import date

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 'motor-activate-throwaway'
    print('Note: supplied a throwaway CONCORD_SECRET_KEY for this local '
          'command (it signs nothing here).', flush=True)

import django                                              # noqa: E402
django.setup()

from django.core.management import call_command            # noqa: E402
from django.contrib.auth import get_user_model             # noqa: E402

from core import grid_loader, models, motor_basis          # noqa: E402

MONTH = date(2026, 7, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--apply', action='store_true',
                    help='write (default: dry-run, nothing written)')
    ap.add_argument('--actor',
                    help='username for the audit rows (required with '
                         '--apply)')
    args = ap.parse_args()
    target = ('DATABASE_URL' if os.environ.get('DATABASE_URL')
              else 'local sqlite')
    print('database: %s | %s' % (target,
                                 'APPLY' if args.apply else 'DRY-RUN'))
    actor = None
    if args.apply:
        if not args.actor:
            print('REFUSING: --apply needs --actor <username>.')
            return 2
        actor = get_user_model().objects.filter(
            username=args.actor).first()
        if actor is None:
            print('REFUSING: no user %r on this database.' % args.actor)
            return 2

    # --- Act 1: the dimension's derived source_ref -----------------------
    dim = models.RateDimension.objects.filter(
        product=models.ProductLine.MOTOR, name='vehicle_row').first()
    if dim is None:
        print('act 1: NO vehicle_row dimension on this database - the '
              'motor grid was never loaded here; STOP.')
        return 2
    if dim.source_ref == 'vehicle_row':
        print('act 1: NO-OP - vehicle_row.source_ref already set')
    elif not args.apply:
        print("act 1: would set vehicle_row.source_ref '' -> "
              "'vehicle_row' (dim id=%s)" % dim.pk)
    else:
        before = dim.source_ref
        dim.source_ref = 'vehicle_row'
        dim.save(update_fields=['source_ref'])
        models.AuditLog.objects.create(
            actor=actor, action='rate_dimension_source_ref_set',
            entity_type='RateDimension', entity_id=str(dim.pk),
            before_values={'source_ref': before},
            after_values={'source_ref': 'vehicle_row',
                          'authority': 'MOTOR release, s107 follow-on 13; '
                                       'ledger-banked go'})
        print("act 1: SET vehicle_row.source_ref -> 'vehicle_row', "
              'audited')

    # --- Act 2: the basis matrix -----------------------------------------
    if not args.apply:
        missing = sum(
            1 for vt, pt, _b in motor_basis.MATRIX_1_3
            if not models.MotorBasisRule.objects.filter(
                vehicle_type=vt, policy_type=pt, effective_month=MONTH,
                is_archived=False).exists())
        print('act 2: would load %d of 16 matrix cells at %s'
              % (missing, MONTH))
    else:
        created, skipped = motor_basis.load_motor_basis_matrix(
            MONTH, actor=actor)
        print('act 2: matrix loaded - %d created, %d already present'
              % (created, skipped))

    # --- Act 3: the declared motor pairs ----------------------------------
    argv = ['--month', str(MONTH), '--product', 'MOTOR']
    if args.apply:
        argv += ['--apply', '--actor', args.actor,
                 '--note', 'MOTOR release s107 follow-on 13, banked go']
    print('act 3: map_grid_names %s' % ' '.join(argv))
    call_command('map_grid_names', *argv)

    # --- Act 4: activate the two DRAFT July versions ----------------------
    drafts = list(models.RateGridVersion.objects.filter(
        product=models.ProductLine.MOTOR,
        status=models.GridVersionStatus.DRAFT,
        effective_month=MONTH).select_related('partner_slab'))
    if not drafts:
        print('act 4: NO DRAFT motor versions at %s - nothing to activate '
              '(already active, or never loaded).' % MONTH)
    for v in drafts:
        if not args.apply:
            print('act 4: would ACTIVATE version id=%s slab=%s (%d cells)'
                  % (v.pk, v.partner_slab.code,
                     models.RateGridCell.objects.filter(version=v).count()))
        else:
            grid_loader.activate_version(v, actor=actor)
            print('act 4: ACTIVATED version id=%s slab=%s'
                  % (v.pk, v.partner_slab.code))

    if args.apply:
        active = models.RateGridVersion.objects.filter(
            product=models.ProductLine.MOTOR,
            status=models.GridVersionStatus.ACTIVE).count()
        print('read-back: ACTIVE motor versions now %d; basis rules %d; '
              'motor membership pairs applied per map_grid_names above'
              % (active, models.MotorBasisRule.objects.filter(
                  is_archived=False).count()))
    return 0


if __name__ == '__main__':
    sys.exit(main())
