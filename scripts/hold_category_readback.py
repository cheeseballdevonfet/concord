r"""READ BACK migration 0039 - did the category actually move out of the
reason text, on whichever instance this is pointed at?

READ-ONLY BY CONSTRUCTION: no transaction, no service that writes, no
--apply. Run it bare for local, or through scripts/hosted_read.ps1 for the
hosted instance.

WHY. 0039 rewrites `hold_reason` and fills `hold_category` on EXISTING
commission records - a data migration over real rows. On local it printed
what it did and was read back by hand; on hosted it runs inside the start
command's `migrate --noinput`, where nobody sees the output. A data
migration nobody read back is a claim.

WHAT IT ASSERTS, in words rather than exit codes:
  - no record still carries a '[CATEGORY] ' prefix in its reason;
  - every record that carries a category carries one of the declared
    members;
  - a BLANK category on a held record is fine and means "not a resolver
    hold" - the count is reported so it can be sanity-checked, never
    treated as an error.

Run:
    .venv\Scripts\python scripts\hold_category_readback.py
    .\scripts\hosted_read.ps1 -Act hold_category_readback.py
"""
import collections
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / 'backend'))
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'concord.settings')

import django                                            # noqa: E402

django.setup()

from core import db_target, models                       # noqa: E402

PREFIX = re.compile(r'^\[([A-Z_]+)\]\s*')


def main():
    db_target.print_banner(print)
    print('READ-ONLY: this act writes nothing and has no --apply.')
    print('')

    held = models.CommissionRecord.objects.exclude(hold_reason='')
    total = held.count()
    prefixed, categorised, blank, unknown = [], 0, 0, []
    counts = collections.Counter()
    declared = set(models.ResolveHoldCategory.values)

    for row in held.iterator():
        if PREFIX.match(row.hold_reason or ''):
            prefixed.append(row.pk)
        if row.hold_category:
            categorised += 1
            counts[row.hold_category] += 1
            if row.hold_category not in declared:
                unknown.append((row.pk, row.hold_category))
        else:
            blank += 1

    print('records carrying a hold_reason : %d' % total)
    print('  with a category              : %d' % categorised)
    print('  with a BLANK category        : %d  (not a resolver hold - a '
          'gate above it. Expected, not an error.)' % blank)
    print('  STILL carrying a [..] prefix : %d' % len(prefixed))
    print('')
    print('by category: %s' % (dict(counts) or '(none)'))
    print('')

    ok = True
    if prefixed:
        ok = False
        print('PROBLEM: %d record(s) still carry the prefix 0039 was meant '
              'to move: %s' % (len(prefixed), prefixed[:20]))
        print('  Either 0039 has not run here, or those reasons carry a '
              'leading bracket that is NOT a declared category - which 0039 '
              'leaves alone on purpose (a human-typed bracket is content).')
    if unknown:
        ok = False
        print('PROBLEM: %d record(s) carry a category that is not a declared '
              'member: %s' % (len(unknown), unknown[:10]))

    print('VERDICT:', 'CLEAN - the category is a column here'
          if ok else 'SOMETHING TO LOOK AT (above)')
    return 0


if __name__ == '__main__':
    sys.exit(main())
