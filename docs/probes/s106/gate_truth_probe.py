"""GATE 1 PROBE - GATE-TRUTH-1 (docs/SPRINT_TRUST_AND_FIX_PLAN.md 3b).

THE DEFECT UNDER TEST
    On a turn that changed no backend behaviour, `scripts/fix_proof.py`
    runs ZERO checks and prints `== fix_proof: 0 check(s), 0 failed ==`,
    preship reports `PASS [fix_proof]` and ends with `PRESHIP PASS`. Every
    word of that is true and none of it means what it is read to mean: the
    run re-proved nothing about any earlier fix. It was pasted as evidence
    three times on 2026-08-28 (WORKLOG s105 follow-ons).

    A green that cannot distinguish "I checked and it holds" from "there
    was nothing for me to check" is the same failure as a test that passes
    with the fix reverted - which is what fix_proof itself exists to catch.

WHAT THIS PROBE DOES
    CASE A (the defect): makes a DOCS-ONLY change to a scratch file it
    creates and deletes, then runs fix_proof and preship --fast over it.
    The run must SAY, in its own summary, that it re-proved nothing.

    CASE B (the CONTROL): runs fix_proof against a baseline that really
    does carry behavioural change, discovered from git history rather than
    hardcoded. It must report checks > 0 and must NOT claim vacuity.
    Without this, a "fix" that unconditionally prints "re-proves nothing"
    would pass case A - condemning everything discriminates nothing.

EXIT CODES
    2 = PROBE BROKEN (dirty tree, or no control baseline could be found,
        or case A did not reach the 0-check state it exists to measure).
    1 = RED. The vacuous run does not admit it is vacuous.
    0 = GREEN. It does, and the control still reports real proof.

READ-ONLY apart from one scratch file under docs/, which it creates and
removes in a finally block. It refuses to start on a dirty tree so that
file is always distinguishable from real work.

SLOW ON PURPOSE (a few minutes): case A runs the real preship and case B
runs the real red-proof. A probe that stubbed either would be measuring
its own stub.
"""
import os
import re
import subprocess
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_ROOT = os.path.abspath(os.path.join(_HERE, '..', '..', '..'))
SCRATCH = os.path.join(_ROOT, 'docs', 'gate_truth_probe_scratch.md')
PY = sys.executable

# The words that would make the vacuum visible. Matched case-insensitively
# and loosely on purpose: this probe checks that the run SAYS SO, not that
# it says it in one blessed phrasing.
VACUITY = re.compile(r'(re-?prove[sd]?\s+nothing'
                     r'|nothing\s+(was\s+)?re-?proven'
                     r'|proves\s+nothing'
                     r'|no\s+fix(es)?\s+re-?proven)', re.I)


def git(*args):
    return subprocess.run(('git',) + args, cwd=_ROOT, capture_output=True,
                          text=True).stdout


def run(cmd, timeout):
    r = subprocess.run(cmd, cwd=_ROOT, capture_output=True, text=True,
                       timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def fix_proof_checks(text):
    """The N from '== fix_proof: N check(s), ...', or None."""
    m = re.search(r'==\s*fix_proof:\s*(\d+)\s*check', text)
    return int(m.group(1)) if m else None


def broken(msg):
    print('')
    print('  *** PROBE BROKEN *** %s' % msg)
    return 2


def case_a():
    """A docs-only diff. fix_proof has nothing to prove; does it say so?"""
    print('  CASE A - a docs-only change (nothing to re-prove)')
    with open(SCRATCH, 'w', encoding='ascii', newline='') as fh:
        fh.write('scratch file written by docs/probes/s106/'
                 'gate_truth_probe.py - deleted by the same run\n')
    try:
        _code, fp = run([PY, os.path.join(_ROOT, 'scripts', 'fix_proof.py')],
                        timeout=600)
        _code2, ps = run([PY, os.path.join(_ROOT, 'scripts', 'preship.py'),
                          '--fast'], timeout=900)
    finally:
        if os.path.exists(SCRATCH):
            os.remove(SCRATCH)

    checks = fix_proof_checks(fp)
    print('    fix_proof reported %s check(s)' % checks)
    if checks != 0:
        return None, broken(
            'case A was supposed to produce a diff with NOTHING to prove, '
            'but fix_proof ran %s check(s). The tree is not in the state '
            'this probe measures, so its verdict would be meaningless.'
            % checks)

    fp_says = bool(VACUITY.search(fp))
    ps_says = bool(VACUITY.search(ps))
    summary = [ln.strip() for ln in fp.splitlines()
               if ln.strip().startswith('== fix_proof:')]
    final = [ln.strip() for ln in ps.splitlines()
             if ln.strip().startswith('PRESHIP PASS')
             or ln.strip().startswith('PRESHIP FAIL')]
    print('    fix_proof summary : %s' % (summary[-1] if summary else '(none)'))
    print('    preship final line: %s' % (final[-1] if final else '(none)'))
    print('    fix_proof admits it re-proved nothing: %s' % fp_says)
    print('    preship  admits it re-proved nothing: %s' % ps_says)
    return (fp_says and ps_says), None


def control():
    """A baseline that DOES carry behavioural change. Discovered from
    history, never hardcoded - a pinned SHA would rot into a second
    defect."""
    print('')
    print('  CONTROL - a baseline that really does carry behavioural change')
    shas = [s for s in git('log', '-n', '40', '--format=%H').split()
            if s.strip()]
    for sha in shas[1:12]:
        code, out = run([PY, os.path.join(_ROOT, 'scripts', 'fix_proof.py'),
                         '--baseline', sha], timeout=1800)
        checks = fix_proof_checks(out)
        if checks:
            print('    baseline %s -> %d check(s), exit %d'
                  % (sha[:12], checks, code))
            says = bool(VACUITY.search(out))
            print('    claims it re-proved nothing: %s' % says)
            if says:
                return None, broken(
                    'the CONTROL run performed %d real check(s) and STILL '
                    'claimed it re-proved nothing. The message is '
                    'unconditional, so it carries no information and case '
                    'A passing means nothing.' % checks)
            return True, None
    return None, broken(
        'no baseline in the last 12 commits produced a single fix_proof '
        'check, so there is no working case to contrast the vacuous one '
        'against. Refusing to report a finding.')


def main():
    print('GATE-TRUTH-1 gate-1 probe: does a green run admit what it did '
          'NOT prove?')
    if git('status', '--porcelain').strip():
        return broken('the working tree is dirty. This probe creates its '
                      'own docs-only change and must be able to tell it '
                      'apart from real work. Commit or stash first.')

    a_ok, err = case_a()
    if err is not None:
        return err
    c_ok, err = control()
    if err is not None:
        return err

    print('')
    if not a_ok:
        print('  RED - a run that re-proved NOTHING reports 0 check(s), '
              '0 failed and PRESHIP PASS, and says nowhere that it proved '
              'nothing. That output has been pasted as evidence for fixes '
              'it never touched.')
        return 1
    print('  GREEN - the vacuous run names its own vacuity, and the '
          'control (%s) still reports real proof without claiming it.'
          % ('checks > 0' if c_ok else '?'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
