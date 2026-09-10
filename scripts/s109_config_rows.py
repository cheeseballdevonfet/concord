r"""s109 CONFIG ROWS - two client answers that live as effective-dated
config, never as code: the pre-2026 GST / TDS rates (D-68) and the May-June
renewal hold percent (D-57).

SEAM (c). Writes NOTHING without --apply; the dry run appends inside a
transaction, shows the resolver's before/after, and rolls back.

WHAT IS BEING APPLIED, AND WHO DECIDED IT.

  (1) D-68 - Pooja, 2026-09-09 item 8, verbatim "Rates were in force. TDS,
      GST logic was also same." - to "For a policy dated before 1 January
      2026 (one so far, at zero premium), were GST 18% and TDS 2%
      (organisation) / 1% (individual) also the rates in force then?".
      Today GST_PCT and both TDS_PCT rows start at 2026-01-01 and nothing
      sits before them, so any earlier-dated policy HOLDs at the engine's
      config step (F-6). Three rows are appended effective 2025-04-01 - the
      financial-year start that covers the one pre-2026 policy on the books
      (`7700057776`, issued 2025-07-03). Dates before 2025-04-01 stay
      unconfigured and keep HOLDing: her answer was to "before 1 January
      2026 (one so far)", not to all history.

  (2) D-57 - Pooja, 2026-09-03 answer 5.3, verbatim "I have applied a 50%
      hold in May, June, and this July as well." RENEWAL_HOLD_PCT is seeded
      at 2026-07-01 with nothing before it, so a May or June payout run
      could not apply the rule at all. One row, 50 effective 2026-05-01.

Every row goes through config_service.append_config - the ONLY write path,
which validates key / qualifier / value / month and audits each append with
the value that was in force before it.

WHAT IT REFUSES: a row already in force at the exact (key, qualifier,
month) with the same value is reported as already applied and skipped; a
DIFFERENT value already at that exact key is REFUSED (a change to a money
percent is its own decision, never overwritten by this act).

USAGE:
    .venv\Scripts\python scripts\s109_config_rows.py                 # dry run
    .venv\Scripts\python scripts\s109_config_rows.py --apply --actor admin
    .\scripts\hosted_apply.ps1 -Act s109_config_rows.py -ActArgs '--actor','tanish.ahire'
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
        raise SystemExit('REFUSING: --sandbox and DATABASE_URL both set.')
    _path = os.path.abspath(_pre_opts.sandbox).replace('\\', '/')
    if not os.path.exists(_path):
        raise SystemExit('REFUSING: sandbox file %s does not exist.' % _path)
    os.environ['DATABASE_URL'] = 'sqlite:///' + _path
if os.environ.get('DATABASE_URL') and not os.environ.get(
        'CONCORD_SECRET_KEY'):
    os.environ['CONCORD_SECRET_KEY'] = 's109-config-throwaway'

import django                                              # noqa: E402
django.setup()

from django.db import transaction                          # noqa: E402
from core import config_service, db_target, models         # noqa: E402

K = models.ConfigKey
ROWS = (
    # key, qualifier, value, effective_month, note
    (K.GST_PCT, '', Decimal('18'), date(2025, 4, 1),
     'D-68: Pooja 2026-09-09 item 8 "Rates were in force. TDS, GST logic '
     'was also same." - pre-2026 rate, FY 2025-26 start (F-6). s109.'),
    (K.TDS_PCT, 'ORGANISATION', Decimal('2'), date(2025, 4, 1),
     'D-68: Pooja 2026-09-09 item 8 "Rates were in force. TDS, GST logic '
     'was also same." - pre-2026 rate, FY 2025-26 start (F-6). s109.'),
    (K.TDS_PCT, 'INDIVIDUAL', Decimal('1'), date(2025, 4, 1),
     'D-68: Pooja 2026-09-09 item 8 "Rates were in force. TDS, GST logic '
     'was also same." - pre-2026 rate, FY 2025-26 start (F-6). s109.'),
    (K.RENEWAL_HOLD_PCT, '', Decimal('50'), date(2026, 5, 1),
     'D-57: Pooja 2026-09-03 answer 5.3 "I have applied a 50% hold in May, '
     'June, and this July as well." - the May-June hold percent. s109.'),
)
PROBE_DATES = (date(2025, 3, 1), date(2025, 4, 1), date(2025, 7, 3),
               date(2026, 5, 1), date(2026, 7, 1))


class _Rollback(Exception):
    pass


def say(msg=''):
    print(msg, flush=True)


def show():
    for key, qual, _v, _m, _n in ROWS:
        line = []
        for d in PROBE_DATES:
            line.append('%s=%s' % (d, config_service.resolve_value(
                key, qual, d) if hasattr(config_service, 'resolve_value')
                else _effective(key, qual, d)))
        say('  %-16s %-13s %s' % (key, qual or '(global)', '  '.join(line)))


def _effective(key, qual, d):
    row = (models.CalcConfig.objects
           .filter(key=key, qualifier=qual, is_archived=False,
                   effective_month__lte=d)
           .order_by('-effective_month', '-id').first())
    return None if row is None else row.value


def main():
    ap = argparse.ArgumentParser(description='s109 config rows (D-68, D-57)')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--actor', default='')
    ap.add_argument('--sandbox', default='')
    opts = ap.parse_args()

    db_target.print_banner(say)
    say('s109 CONFIG ROWS: %s' % ('APPLY - this WRITES' if opts.apply
                                   else 'DRY RUN - nothing is kept'))
    actor = None
    if opts.actor:
        actor = models.User.objects.filter(username=opts.actor).first()
        if actor is None:
            raise SystemExit('No user %r on this instance.' % opts.actor)
    if opts.apply and actor is None:
        raise SystemExit('REFUSED: --apply needs --actor.')

    say('')
    say('BEFORE (value in force at each probe date)')
    show()
    rc = 0
    try:
        with transaction.atomic():
            say('')
            for key, qual, value, month, note in ROWS:
                in_force = _effective(key, qual, month)
                exact = (models.CalcConfig.objects
                         .filter(key=key, qualifier=qual,
                                 effective_month=month, is_archived=False)
                         .first())
                if exact is not None and exact.value == value:
                    say('  already applied: %s %s = %s @ %s (row %s)'
                        % (key, qual or '(global)', value, month, exact.pk))
                    continue
                if exact is not None:
                    say('  *** REFUSED: %s %s @ %s already holds %s, not %s '
                        '- a change to a money percent is its own decision.'
                        % (key, qual or '(global)', month, exact.value,
                           value))
                    rc = 1
                    continue
                row = config_service.append_config(
                    key, qual, value, month, actor=actor, note=note)
                say('  APPENDED %s %s = %s effective %s (row %s; in force '
                    'before: %s)' % (key, qual or '(global)', value, month,
                                     row.pk, in_force))
            say('')
            say('AFTER')
            show()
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
    except Exception:                                        # noqa: BLE001
        say('')
        say('ABORTED - nothing was written:')
        traceback.print_exc()
        return 1
    if rc:
        return 1
    if opts.apply:
        say('')
        say('APPLIED. Each row is audited by config_service.append_config. '
            'The pre-2026 policy 7700057776 re-prices on the next cycle run '
            '(it moves from the TDS-config hold to the zero-premium hold, '
            'D-24).')
    return 0


if __name__ == '__main__':
    sys.exit(main())
