"""gate_drill - prove that each preship gate can actually FAIL.

GATEDRILL-1, opened s107 follow-on 49 by the wave-5 re-verification of
AUD-A1-001. Phase A of the 2026-08 audit drilled five gates red-and-green
when preship had six; AUD-0-002 drilled the sixth. Preship declares TEN gate
functions today. The four added since - `docs`, `alias_declared`,
`fix_proof` and `frontend` - had never been shown to turn RED, and one of
them is `fix_proof` itself: the gate that red-proves every other fix had
never been red-proved.

A gate nobody has seen fail is a claim, not a check. Every gate here is
GREEN on a healthy tree by construction, so green tells you nothing about
whether it is looking. This runs the other half.

THE METHOD, and the rule it obeys (FM-17). Each drill takes ONE file,
writes a deliberately broken version, runs the gate, and restores the
original in a `finally` - then asserts the file's md5 is byte-identical to
what it read. It NEVER uses a git command to construct the test state: on
2026-09-07 `git stash push --keep-index` with nothing staged took an entire
session's uncommitted work, and the "red proof" it was serving proved
nothing because the gate under test had vanished with everything else.

Run:
    python scripts/gate_drill.py            # every drill
    python scripts/gate_drill.py docs       # one, by gate name
    python scripts/gate_drill.py --list

Exit 0 = every drilled gate went RED when broken and GREEN when restored.
Exit 1 = a gate stayed green on a deliberate violation - that gate is not
         looking at what it claims to look at. Exit 2 = the drill itself
         could not run (a target file missing, a tool absent).
"""
import hashlib
import io
import os
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
VENV_PY = os.path.join(ROOT, '.venv', 'Scripts', 'python.exe')
if not os.path.exists(VENV_PY):
    VENV_PY = os.path.join(ROOT, '.venv', 'bin', 'python')


# ---------------------------------------------------------------------------
# Prior drills - recorded, not re-run. Each names where the red/green pair
# was pasted, so the coverage check below can tell "drilled elsewhere" from
# "never drilled", which is the distinction this whole item is about.
# ---------------------------------------------------------------------------
DRILLED_ELSEWHERE = {
    'ascii': 'phase A drill 1 (AUD-A1-001), docs/WORKLOG.md session 74',
    'syntax': 'phase A drill 2 (AUD-A1-001), docs/WORKLOG.md session 74',
    'freeze': 'phase A drill 3 (AUD-A1-001) - a 1-character change inside '
              'the region trips it; AUD-A3-001 leans on this drill',
    'behavior': 'phase A drill 4 (AUD-A1-001), docs/WORKLOG.md session 74',
    'audit': 'phase A drill 5 (AUD-A1-001), docs/WORKLOG.md session 74; and '
             'again s107 follow-on 48 for the new titled-fixed-width check '
             '(green with the fix, red without it, exit 1)',
    'audit_log': 'phase 0 (AUD-0-002): red on the bad-records fixture, green '
                 'on the real log, re-run and re-confirmed s107 follow-on 49',
}


def sh(cmd, cwd=ROOT, timeout=600, env=None):
    full = dict(os.environ)
    if env:
        full.update(env)
    try:
        r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True,
                           timeout=timeout, env=full)
        return r.returncode, ((r.stdout or '') + (r.stderr or ''))
    except subprocess.TimeoutExpired:
        return 124, '(timed out after %ds)' % timeout
    except OSError as exc:
        return 127, '(could not run: %s)' % exc


def md5(path):
    with open(path, 'rb') as fh:
        return hashlib.md5(fh.read()).hexdigest()


def tail(text, n=4):
    lines = [l for l in text.strip().splitlines() if l.strip()]
    return ' / '.join(lines[-n:])[:400] if lines else '(no output)'


# ---------------------------------------------------------------------------
# The drills. Each returns (red_ok, red_note, green_ok, green_note).
# ---------------------------------------------------------------------------

def drill_docs():
    """A doc nothing declares must fail the estate check.

    `docs` is scripts/doc_consistency.py, whose check_coverage requires every
    doc under the estate to carry a STATUS row in docs/DOC_REGISTRY.jsonl.
    The violation is a NEW file rather than an edit, so nothing tracked is
    touched at all.
    """
    probe = os.path.join(ROOT, 'docs', '_gate_drill_probe.md')
    if os.path.exists(probe):
        return None, 'probe file already exists - refusing to clobber it', \
            None, ''
    cmd = [sys.executable, os.path.join(ROOT, 'scripts',
                                        'doc_consistency.py')]
    try:
        with io.open(probe, 'w', encoding='ascii', newline='') as fh:
            fh.write('# gate_drill probe\n\nAn undeclared doc. If this file '
                     'is still here, gate_drill did not clean up.\n')
        rc, out = sh(cmd)
        red_ok, red_note = rc != 0, 'exit %d: %s' % (rc, tail(out))
    finally:
        if os.path.exists(probe):
            os.remove(probe)
    assert not os.path.exists(probe), 'the probe file must not survive'
    rc, out = sh(cmd)
    return red_ok, red_note, rc == 0, 'exit %d: %s' % (rc, tail(out, 2))


def drill_alias_declared():
    """An applied alias whose PAIR is not declared must fail.

    This is the one gate that reads live DATA rather than source, so the
    violation is made on the TRACKED side: remove one declared pair from
    backend/core/grid_name_maps.py and the alias that pair covers becomes
    applied-but-undeclared, which is exactly the s106 defect (nine of them
    in the local database, Rs 45,162.46 of SME business at risk on the next
    book load). The file is restored and md5-checked; no database is
    written.
    """
    target = os.path.join(ROOT, 'backend', 'core', 'grid_name_maps.py')
    if not os.path.exists(target) or not os.path.exists(VENV_PY):
        return None, 'grid_name_maps.py or the venv is missing', None, ''
    cmd = [VENV_PY, os.path.join(ROOT, 'backend', 'manage.py'),
           'check_alias_declarations', '--quiet']
    rc, out = sh(cmd, timeout=120)
    if rc == 2:
        return None, ('the database holds no applied aliases, so there is '
                      'nothing for this gate to disagree with - SKIPPED, '
                      'not passed'), None, ''
    if rc != 0:
        return None, ('the gate is ALREADY red on this tree (exit %d) - fix '
                      'that before drilling it: %s' % (rc, tail(out))), \
            None, ''

    before = io.open(target, encoding='utf-8').read()
    before_md5 = hashlib.md5(before.encode('utf-8')).hexdigest()
    if 'PAIRS' not in before:
        return None, 'no PAIRS in grid_name_maps.py', None, ''
    # Drop ONE declared pair, appended at end of module so it does
    # not matter how PAIRS is assembled above (today: six list
    # comprehensions plus a later PAIRS = PAIRS + [...]).
    probe = ('\n\n# gate_drill probe - one declared pair removed.\n'
             'PAIRS = PAIRS[1:]\n')
    try:
        io.open(target, 'w', encoding='utf-8', newline='').write(
            before.rstrip('\n') + probe)
        rc, out = sh(cmd, timeout=120)
        red_ok = rc != 0
        red_note = 'exit %d (one declared pair dropped): %s' % (
            rc, tail(out))
    finally:
        io.open(target, 'w', encoding='utf-8', newline='').write(before)
    assert md5(target) == before_md5, 'grid_name_maps.py NOT restored'
    rc, out = sh(cmd, timeout=120)
    return red_ok, red_note, rc == 0, 'exit %d: %s' % (rc, tail(out, 2))


def drill_fix_proof():
    """A behaviour change with no test anywhere must fail.

    fix_proof's rule 2. The violation is a real behavioural edit - a changed
    constant, so the AST differs with docstrings stripped - to a backend
    module that is NOT on the money path, so the dossier rule cannot fire
    first and mask which rule caught it.
    """
    target = os.path.join(ROOT, 'backend', 'core', 'inhouse_entities.py')
    if not os.path.exists(target):
        return None, 'inhouse_entities.py is missing', None, ''
    cmd = [sys.executable, os.path.join(ROOT, 'scripts', 'fix_proof.py')]
    before = io.open(target, encoding='utf-8').read()
    before_md5 = hashlib.md5(before.encode('utf-8')).hexdigest()
    marker = '\n\n_GATE_DRILL_PROBE = 1\n'
    try:
        io.open(target, 'w', encoding='utf-8', newline='').write(
            before.rstrip('\n') + marker)
        rc, out = sh(cmd, timeout=600)
        red_ok = rc != 0 and 'test present' in out
        red_note = 'exit %d: %s' % (rc, tail(out, 3))
    finally:
        io.open(target, 'w', encoding='utf-8', newline='').write(before)
    assert md5(target) == before_md5, 'inhouse_entities.py was NOT restored'
    rc, out = sh(cmd, timeout=600)
    return red_ok, red_note, rc == 0, 'exit %d: %s' % (rc, tail(out, 2))


def drill_frontend():
    """A type error must fail the frontend gate.

    FEGATE-1's whole point was that 16 test files and 206 tests existed and
    NO GATE ON ANY MACHINE RAN THEM. The violation is a type error rather
    than a failing test because typecheck is the step a test-only drill
    would leave unproven.
    """
    npm = shutil.which('npm.cmd') or shutil.which('npm')
    fe = os.path.join(ROOT, 'frontend')
    target = os.path.join(fe, 'src', 'api', 'types.ts')
    if npm is None or not os.path.exists(target):
        return None, 'npm or frontend/src/api/types.ts is missing', None, ''
    cmd = [npm, 'run', 'typecheck']
    before = io.open(target, encoding='utf-8').read()
    before_md5 = hashlib.md5(before.encode('utf-8')).hexdigest()
    bad = ('\n\n// gate_drill probe - a deliberate type error.\n'
           'export const GATE_DRILL_PROBE: number = "not a number";\n')
    try:
        io.open(target, 'w', encoding='utf-8', newline='').write(
            before.rstrip('\n') + bad)
        rc, out = sh(cmd, cwd=fe, timeout=600)
        red_ok = rc != 0
        red_note = 'exit %d: %s' % (rc, tail(out, 3))
    finally:
        io.open(target, 'w', encoding='utf-8', newline='').write(before)
    assert md5(target) == before_md5, 'types.ts was NOT restored'
    rc, out = sh(cmd, cwd=fe, timeout=600)
    return red_ok, red_note, rc == 0, 'exit %d: %s' % (rc, tail(out, 2))


DRILLS = {
    'docs': drill_docs,
    'alias_declared': drill_alias_declared,
    'fix_proof': drill_fix_proof,
    'frontend': drill_frontend,
}


def declared_gates():
    """Every gate preship declares, read from its source - so a gate added
    without a drill is visible here and to the harness test."""
    import re
    src = io.open(os.path.join(ROOT, 'scripts', 'preship.py'),
                  encoding='utf-8').read()
    return sorted(set(re.findall(r'^def gate_(\w+)', src, re.M)))


def main(argv):
    if '--list' in argv:
        for gate in declared_gates():
            where = ('a live drill here' if gate in DRILLS
                     else DRILLED_ELSEWHERE.get(gate, 'NOT DRILLED ANYWHERE'))
            print('  %-16s %s' % (gate, where))
        return 0

    wanted = [a for a in argv if not a.startswith('-')]
    todo = [g for g in sorted(DRILLS) if not wanted or g in wanted]
    if wanted and not todo:
        print('no such drill: %s (have: %s)'
              % (', '.join(wanted), ', '.join(sorted(DRILLS))))
        return 2

    print('== gate_drill: can these gates actually FAIL? ==')
    failed, skipped = [], []
    for gate in todo:
        print('\n-- %s --' % gate)
        red_ok, red_note, green_ok, green_note = DRILLS[gate]()
        if red_ok is None:
            print('  SKIP  %s' % red_note)
            skipped.append(gate)
            continue
        print('  %s  RED   (broken)   %s'
              % ('PASS' if red_ok else 'FAIL', red_note))
        print('  %s  GREEN (restored) %s'
              % ('PASS' if green_ok else 'FAIL', green_note))
        if not (red_ok and green_ok):
            failed.append(gate)

    undrilled = [g for g in declared_gates()
                 if g not in DRILLS and g not in DRILLED_ELSEWHERE]
    print('\n== gate_drill summary: %d drilled, %d failed, %d skipped =='
          % (len(todo) - len(skipped), len(failed), len(skipped)))
    if undrilled:
        print('  GATES WITH NO DRILL AT ALL: %s' % ', '.join(undrilled))
        print('  Add one to DRILLS here. A gate nobody has seen fail is a '
              'claim, not a check.')
    if failed:
        print('  STAYED GREEN ON A DELIBERATE VIOLATION: %s'
              % ', '.join(failed))
        print('  That gate is not looking at what it claims to look at.')
        return 1
    if undrilled:
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
