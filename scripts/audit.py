#!/usr/bin/env python
"""audit.py - bug-class checks, sentinels, and count baselines (skeleton).

This file starts nearly EMPTY on purpose. In the source system, every check
encodes a bug that ACTUALLY shipped once. Do not import another project's
check list wholesale: a check without an incident behind it dilutes the
"every check is a real scar" property and creates noise.

DESIGN RULES (keep these - they are the hard-won part):

1. THE RATCHET: a bug may not be declared closed until its CLASS is checked
   here. Coverage only grows. "A promise to be careful next sprint is not a
   fix. A programmatic gate that runs every time is."

2. BASELINES ARE TRIPWIRES, NOT GROUND TRUTH. A pinned count (tests passing,
   rows matched, routes served, bundle bytes) exists to make ANY change loud,
   not to assert the number is correct. It may be KNOWN-WRONG while a fix is
   pending. Label it so.

3. SAME-COMMIT ACKNOWLEDGEMENT: an intentional change to a protected number
   must update the baseline constant IN THE SAME COMMIT as the change - the
   baseline diff IS the sign-off record. Keep a dated history comment above
   each constant. Failure text should TEACH this procedure at the moment of
   failure (see EXPECTED example below).

4. THE HARNESS MUST NOT PROTECT THE BUG. When adding any check ask: "would
   this check block the CORRECT future fix?" If yes, either make the baseline
   adjustable under sign-off, or make it a WARN-level VISIBILITY check that
   prints the decomposition every run without blocking. Known-bad-awaiting-fix
   = WARN; cured-class regression = FAIL. Promote WARN -> FAIL when the fix
   lands.

5. SENTINELS: one permanently-running assertion per past bug, asserting the
   CURE holds. Document the red-state count in the comment ("red pre-fix:
   1,341; green after: 0"). Scope narrowly: assert "never the OLD WRONG
   output" rather than "always the expected output", and include
   keep-if-legitimate escape hatches, so valid future data cannot trip it.
   Enshrine the cure, never block the future.

6. COMPOSITION CLOSURE: when you baseline an aggregate, also assert
   identities over its decomposition (sum of parts == whole; gap between two
   metrics == the known residual class; ordering relations like
   0 < strict <= loose <= 1). A new category then cannot hide inside a green
   total, and you froze no new numbers.

7. OBSERVABILITY SIDE CHANNELS ARE NON-GATING: the summary cache write at the
   bottom is wrapped in try/except - a write failure must never change the
   audit verdict.

8. I/O leniency where the environment is flaky: unreadable inputs WARN rather
   than FAIL if your mount/filesystem has ever produced false negatives - but
   then make a companion check that reports HOW MANY inputs were actually
   readable, so a silent narrowing is visible.

Exit codes: 0 = pass (warnings allowed), 1 = any check failed.
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_PATH = os.path.join(ROOT, 'scripts', 'audit_cache.json')

CHECKS = []   # (name, ok, detail)
WARNINGS = []


def check(name, ok, detail=''):
    CHECKS.append((name, ok, detail))
    print('  %s  %s' % ('PASS' if ok else 'FAIL', name))
    if not ok and detail:
        for line in str(detail).splitlines():
            print('        ' + line)


def warn(name, detail=''):
    WARNINGS.append((name, detail))
    print('  WARN  %s' % name)
    if detail:
        print('        ' + detail)


# ---------------------------------------------------------------------------
# BASELINES (EDIT ME - grows with the project)
# ---------------------------------------------------------------------------
# History (append a dated line per recompute; the diff is the sign-off):
#   <date>  initial baseline  <who/why>
#
# Example shape - a per-unit headline-metric baseline. Per-unit granularity
# matters: a total can hide one unit inflating while another regresses.
# EXPECTED = {
#     'module_a': 123,
#     'module_b': 456,
# }
EXPECTED = {}


# ---------------------------------------------------------------------------
# CATEGORY CHECKS (add one per shipped bug class; keep the incident in the
# comment: bug id, date, what shipped, red/green counts)
# ---------------------------------------------------------------------------
def category_example():
    """Template for a baseline tripwire check. Delete or adapt.

    # BUG-001 (YYYY-MM-DD): <what actually shipped>.
    # Red pre-fix: <count>. Green after: 0.
    """
    if not EXPECTED:
        warn('no baselines configured yet',
             'add EXPECTED entries when the project has a headline metric')
        return
    # got = compute_current_counts()   # <- your probe over real outputs
    # for unit, expected in EXPECTED.items():
    #     g = got.get(unit)
    #     if g is None:
    #         warn('unit %s unreadable - narrowing coverage' % unit)
    #     elif g != expected:
    #         direction = 'INFLATED' if g > expected else 'REGRESSED'
    #         check('baseline %s' % unit, False,
    #               '%s: got %d, expected %d (%+d). If this change is '
    #               'INTENTIONAL and signed off, update EXPECTED in the same '
    #               'commit (that edit is the acknowledgement); otherwise '
    #               'find the drift.' % (direction, g, expected, g - expected))
    #     else:
    #         check('baseline %s' % unit, True)


def main():
    # Never let a print() of probe output crash the audit on a cp1252
    # console - that would corrupt the exit-code contract mid-report.
    try:
        sys.stdout.reconfigure(errors='replace')
        sys.stderr.reconfigure(errors='replace')
    except Exception:
        pass
    print('== audit ==')
    category_example()
    # category_<your_first_shipped_bug>()   # <- the ratchet grows here

    if not CHECKS and not WARNINGS:
        warn('audit has no checks yet',
             'this is expected on a fresh deploy; add the first check when '
             'the first bug ships')

    failed = [c for c in CHECKS if not c[1]]
    print('== audit summary: %d checks, %d failed, %d warnings ==' %
          (len(CHECKS), len(failed), len(WARNINGS)))

    # Non-gating summary cache for context_pack.py (rule 7 above).
    try:
        payload = {
            '_comment': ('derived by scripts/audit.py on each run; read by '
                         'scripts/context_pack.py. Do not hand-edit.'),
            'checks_run': len(CHECKS),
            'checks_failed': len(failed),
            'warnings': len(WARNINGS),
            'baseline_units': len(EXPECTED),
            # add your live headline numbers here, e.g.:
            # 'total_matched': ..., 'strict_total': ..., 'source_mix': {...},
        }
        with open(CACHE_PATH, 'w', encoding='ascii', newline='\n') as f:
            json.dump(payload, f, indent=2)
            f.write('\n')
    except Exception:
        pass   # a cache write failure must never affect the audit result

    if failed:
        print('AUDIT FAILED - DO NOT SHIP')
        return 1
    print('AUDIT PASSED')
    return 0


if __name__ == '__main__':
    sys.exit(main())
