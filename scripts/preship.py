#!/usr/bin/env python
"""preship.py - single-command STATIC gate harness (generic template).

CONTRACT (keep these; other scripts and docs depend on them):
- One command runs every static gate. Exit 0 = pass, 1 = fail,
  2 = fail under --hook (the Claude Code Stop-hook convention: exit 2 +
  stderr text is fed back to the agent, which is then expected to fix the
  violations or STOP and escalate - never work around a gate).
- --fast skips only the slow audit subprocess (turn-end hook speed); it
  prints a note that FULL preship is still required before any commit/ship.
- The summary line format is load-bearing: context_pack.py greps for
  '== preship summary:'. Do not reword it without updating that script.
- This harness claims STATIC proof only. Dynamic verification (build, run,
  metric re-derivation) is run separately and its output pasted - a claim
  that depends on a dynamic step without the pasted run is still a rule
  violation (see DEFINITION_OF_DONE.md).
- Skips are LOGGED, never silent. A silent skip is a fake green.

GATES SHIPPED IN THE TEMPLATE (grow yours from real incidents):
  1. ascii_scan    - shrink-only non-ASCII ratchet over authored files
  2. syntax        - py_compile / node --check / brace+NUL checks
  3. freeze        - frozen-region + whole-file md5 (scripts/freeze_region.py)
  4. behavior      - optional behavioral gate command (runs even in --fast:
                     "the output layer is what ships")
  5. audit         - subprocess scripts/audit.py (skipped by --fast)
  6. audit_log     - scripts/audit_log.py --validate over the 2026-08
                     system-wide-audit findings log (runs even in --fast;
                     an evidence-free finding must never enter the log)
  7. fix_proof     - scripts/fix_proof.py: reverts each behaviourally
                     changed source file and demands the new tests notice
                     (runs even in --fast - it is the one gate that exists
                     because a fully green suite lied)
  8. alias_declared- manage.py check_alias_declarations: the only gate here
                     that reads live DATA, because the defect it catches is
                     a disagreement between tracked source and the database
  9. docs          - scripts/doc_consistency.py: every doc declared with a
                     STATUS, no retired number restated as fact in a live
                     doc, every D-nn and every doc path resolves

The shrink-only baseline pattern generalizes to ANY countable lint (lint
warnings, TODO count, deprecated-API calls): grandfather the current counts
per file, fail on any NEW offender or increase, note-but-pass on shrink,
regenerate only via an explicit flag reserved for sanctioned edits.
"""
import json
import os
import re
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))

# WORKTREE-GATES-1: a walk stops at a directory that is another checkout
# (Claude Code's `.claude/worktrees/<name>/`) - see checkout_paths.py.
import checkout_paths  # noqa: E402

# ---------------------------------------------------------------------------
# PROJECT CONFIG (EDIT ME)
# ---------------------------------------------------------------------------
ASCII_EXTS = {'.py', '.js', '.ts', '.tsx', '.css', '.html', '.md', '.cs',
              '.json5'}
EXCLUDE_DIRS = {'obj', 'bin', 'node_modules', '.git', '__pycache__',
                'archive', 'dist', 'build', '.venv', 'venv', 'target',
                'staticfiles',   # collectstatic output (gitignored; Django
#   admin's vendored JS is non-ASCII upstream code, never authored here)
                'Online data Workings',   # real client data - never lint
                'correspondence',   # outbound email drafts (prose, not
#   source): tracked for audit but exempt from the ASCII/source gates so
#   emails can use rich typography. Send-log home is WORKLOG section 2.
                'design-reference'}   # frontend/design-reference: the received
#   design handoff (DESIGN_GUIDE + README + .dc.html prototypes). Reference we
#   maintain and correct, NOT authored ship-source (the real React UI is built
#   FROM it and stays ASCII) - exempt from the ASCII/source gates so it keeps
#   its rupee/glyph/arrow typography. Matched by directory basename.
# repo-relative path fragments of GENERATED files to skip (never lint output):
GENERATED_PATTERNS = ['.mockup.html']
#   docs/mockup-specs/*.mockup.html: Mockup Spec Protocol design artifacts -
#   received Claude Design mockups, a visual/structural REFERENCE we rebuild
#   FROM (never ship-source), ASCII-exempt like design-reference so they keep
#   their font/glyph typography. The authored .md SPECS in that dir stay
#   scanned (they ARE ship-source). See docs/MOCKUP_SPEC_PROTOCOL.md.
ASCII_BASELINE = os.path.join(ROOT, 'scripts', 'ascii_baseline.json')
PY_COMPILE_DIRS = ['scripts', 'backend']   # every *.py must compile
NODE_CHECK_FILES = []              # authored .js entry points for node --check
NODE_CHECK_CAP = 8 * 1024 * 1024   # larger files: skip WITH a printed note
BRACE_NUL_FILES = []               # e.g. ['src/Core/Big.cs'] -> {} balance + 0 NULs
AUDIT_SCRIPT = os.path.join(ROOT, 'scripts', 'audit.py')
# 2026-08 system-wide audit (docs/SPRINT_SYSTEM_AUDIT_PLAN.md 2.4): the
# findings log is append-only evidence; --validate rejects any record that
# does not carry its own proof. Cheap (one small file), so it runs in
# --fast too.
AUDIT_LOG_SCRIPT = os.path.join(ROOT, 'scripts', 'audit_log.py')
# The anti-workaround gate (2026-08-20). Cheap: it no-ops unless backend
# source actually changed behaviour, and costs ~8s when it does, so it runs
# in --fast too. A fix nobody can disprove is not a fix.
FIX_PROOF_SCRIPT = os.path.join(ROOT, 'scripts', 'fix_proof.py')
FIX_PROOF_TIMEOUT = 420
AUDIT_FINDINGS = os.path.join(ROOT, 'docs', 'audit-2026-08',
                              'FINDINGS.jsonl')
AUDIT_LOG_TIMEOUT = 30
# s106 ALIAS-DECLARE-1: the one gate here that reads live DATA. One
# Django start (~0.5s measured), so it runs in --fast too.
ALIAS_DECLARED_TIMEOUT = 60
# DOC-TRUTH-1 (s106). Pure file reads over the doc estate, ~1s.
DOC_CONSISTENCY_SCRIPT = os.path.join(ROOT, 'scripts',
                                      'doc_consistency.py')
DOC_CONSISTENCY_TIMEOUT = 120
# Behavioral gate command, e.g. ['node', 'app/behavior_check.js'].
# Contract for the gate you build (from the source system's render harness):
#   exit 0 = all assertions pass; exit 1 = an assertion FAILED;
#   exit 2 = the HARNESS ITSELF is broken (sources unreadable, bundle threw
#   at load, bridge not wired) - distinguish "gate failed" from "gate is
#   sick" and assert the executed-assertion count > 0 before reporting pass,
#   or a refactor can make the gate vacuous-pass with zero assertions run.
# Sprint 0: the Django test suite via scripts/behavior_gate.py (exit 0 =
# green, 1 = assertion failed, 2 = harness sick / zero tests executed).
# sys.executable runs the wrapper; the wrapper itself picks the .venv
# interpreter for Django.
BEHAVIOR_GATE = [sys.executable,
                 os.path.join(ROOT, 'scripts', 'behavior_gate.py')]
# BEHAVIOR_TIMEOUT must stay BELOW the Stop-hook timeout in
# .claude/settings.json (360s): the behavior gate runs even under --fast,
# and an inner timeout above the outer one means the harness kills the whole
# hook - no summary, no exit-2 feedback, a silent fake-green turn end.
# The WHOLE --fast run must fit too: at 120s it did not (measured 152s on
# 2026-12-07), so every turn end was cut off and left the parallel suite's
# test copies (backend/default_N.sqlite3) behind. Raised to 240s then,
# and to 360s on 2026-12-08 (the slowest timed run had 10s to spare).
BEHAVIOR_TIMEOUT = 90
AUDIT_TIMEOUT = 600                # full mode only (pre-commit/manual - no
                                   # 360s hook budget applies there)
# ---------------------------------------------------------------------------

RESULTS = []   # (gate, name, ok, detail)
# fix_proof's own summary line, captured by gate_fix_proof. None = it never
# printed one, which is itself something the final line must admit rather
# than paper over.
FIX_PROOF_SCOPE = None


def reproof_sentence():
    """What this run DID and DID NOT re-prove, for the final line.

    GATE-TRUTH-1 (s106). 'PRESHIP PASS' on a docs-only turn was read as
    "the fix holds" three times on 2026-08-28, when the run had reverted
    nothing and executed no red proof. A green that cannot distinguish
    "I checked and it holds" from "there was nothing for me to check" is
    the same defect fix_proof exists to catch, one level up.
    """
    if FIX_PROOF_SCOPE is None:
        return ('FIXES RE-PROVEN: UNKNOWN - fix_proof printed no summary, '
                'so this run cannot say what it proved.')
    m = re.search(r're-proven:\s*(\d+)\s*source file', FIX_PROOF_SCOPE)
    if m is None:
        return 'FIXES RE-PROVEN: UNKNOWN - %s' % FIX_PROOF_SCOPE
    n = int(m.group(1))
    if n == 0:
        # QUOTE fix_proof, do not paraphrase it. This branch used to
        # restate the reason in its OWN words - "no behavioural source
        # change in this diff" - and on 2026-08-29 the two drifted within
        # hours: fix_proof's wording was corrected to name WATCH_PREFIX
        # (a scripts/-only diff is NOT "no behavioural change"), and THIS
        # line, the one a human actually reads at the end of a run, kept
        # making the absolute claim. Found by reading preship's own output
        # on a diff that had changed scripts/ behaviourally.
        #
        # A paraphrase of another gate's verdict is a second source of
        # truth for the same fact, and it will drift again. So derive it.
        reason = FIX_PROOF_SCOPE.split('source file(s)', 1)[-1]
        reason = reason.strip().lstrip('-').strip().rstrip('=').strip()
        if not reason:
            return ('FIXES RE-PROVEN: NONE - and fix_proof gave no reason, '
                    'so this run cannot say why. Do not cite it as evidence '
                    'for a fix.')
        return ('FIXES RE-PROVEN: NONE - %s. Do not cite this run as '
                'evidence for one.' % reason)
    return ('FIXES RE-PROVEN: %d source file(s) reverted individually, and '
            'the tests noticed.' % n)


def check(gate, name, ok, detail=''):
    RESULTS.append((gate, name, ok, detail))
    print('  %s  [%s] %s' % ('PASS' if ok else 'FAIL', gate, name))
    if not ok and detail:
        for line in str(detail).splitlines():
            print('        ' + line)


def note(msg):
    print('  note: %s' % msg)


def is_generated(relpath):
    rp = relpath.replace('\\', '/')
    return any(pat in rp for pat in GENERATED_PATTERNS)


def walk_dirs(dirpath, dirnames):
    """The subdirectories a walk enters: not an excluded basename, and not
    another checkout (WORKTREE-GATES-1 - a nested worktree's files are its
    own checkout's to judge, never this one's)."""
    return [d for d in dirnames if d not in EXCLUDE_DIRS
            and not checkout_paths.is_other_checkout(
                os.path.join(dirpath, d))]


def authored_files():
    for dirpath, dirnames, filenames in os.walk(ROOT):
        dirnames[:] = walk_dirs(dirpath, dirnames)
        for fn in filenames:
            ext = os.path.splitext(fn)[1].lower()
            if ext not in ASCII_EXTS:
                continue
            full = os.path.join(dirpath, fn)
            rel = os.path.relpath(full, ROOT).replace('\\', '/')
            if is_generated(rel):
                continue
            yield rel, full


def nonascii_count(path):
    with open(path, 'rb') as f:
        data = f.read()
    return sum(1 for b in data if b > 0x7F)


def offending_lines(path, limit=5):
    out = []
    with open(path, 'rb') as f:
        for i, line in enumerate(f, 1):
            bad = [b for b in line if b > 0x7F]
            if bad:
                out.append('line %d: first bad byte 0x%02x' % (i, bad[0]))
                if len(out) >= limit:
                    break
    return out


def load_ascii_baseline():
    if not os.path.exists(ASCII_BASELINE):
        return None
    with open(ASCII_BASELINE, 'r', encoding='ascii') as f:
        return json.load(f).get('counts', {})


def write_ascii_baseline():
    counts = {}
    for rel, full in authored_files():
        n = nonascii_count(full)
        if n:
            counts[rel] = n
    payload = {
        '_comment': ('Shrink-only grandfather baseline for non-ASCII bytes '
                     'in authored files. Pre-existing violations are a '
                     'CEILING, not a license: counts may only decrease. '
                     'Regenerate ONLY for sanctioned edits, via '
                     'python scripts/preship.py --update-ascii-baseline'),
        'counts': {k: counts[k] for k in sorted(counts)},
    }
    with open(ASCII_BASELINE, 'w', encoding='ascii', newline='\n') as f:
        json.dump(payload, f, indent=2)
        f.write('\n')
    return counts


def gate_ascii():
    baseline = load_ascii_baseline()
    if baseline is None:
        note('no ascii baseline yet - treating baseline as empty; run '
             '--update-ascii-baseline to grandfather current state')
        baseline = {}
    stale = []
    for rel, full in authored_files():
        n = nonascii_count(full)
        base = baseline.get(rel, 0)
        if n > base:
            detail = ('%d non-ASCII bytes (baseline %d). New violations are '
                      'forbidden; fix them (do not regenerate the baseline '
                      'to chase green).\n' % (n, base)
                      + '\n'.join(offending_lines(full)))
            check('ascii', rel, False, detail)
        elif n < base:
            stale.append(rel)
    for rel in baseline:
        if not os.path.exists(os.path.join(ROOT, rel)):
            stale.append(rel + ' (gone)')
    if stale:
        note('ascii baseline is stale (counts shrank) for: %s - consider '
             '--update-ascii-baseline' % ', '.join(stale[:10]))
    if not any(r[0] == 'ascii' and not r[2] for r in RESULTS):
        check('ascii', 'no new/increased non-ASCII in authored files', True)


def gate_syntax():
    ok_all = True
    for d in PY_COMPILE_DIRS:
        full_d = os.path.join(ROOT, d)
        if not os.path.isdir(full_d):
            continue
        for dirpath, dirnames, filenames in os.walk(full_d):
            dirnames[:] = [x for x in walk_dirs(dirpath, dirnames)
                           if x != '__pycache__']
            for fn in sorted(filenames):
                if not fn.endswith('.py'):
                    continue
                p = os.path.join(dirpath, fn)
                rel = os.path.relpath(p, ROOT).replace('\\', '/')
                r = subprocess.run([sys.executable, '-m', 'py_compile', p],
                                   capture_output=True, text=True)
                if r.returncode != 0:
                    ok_all = False
                    check('syntax', 'py_compile %s' % rel, False,
                          (r.stderr or r.stdout).strip()[-500:])
    node = shutil.which('node')
    for rel in NODE_CHECK_FILES:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            check('syntax', 'node --check %s' % rel, False, 'file not found')
            ok_all = False
            continue
        if node is None:
            note('node not on PATH - SKIPPED node --check %s (logged, not '
                 'silent)' % rel)
            continue
        if os.path.getsize(p) > NODE_CHECK_CAP:
            note('%s over %d bytes - SKIPPED node --check (logged, not '
                 'silent)' % (rel, NODE_CHECK_CAP))
            continue
        r = subprocess.run([node, '--check', p], capture_output=True,
                           text=True)
        if r.returncode != 0:
            ok_all = False
            check('syntax', 'node --check %s' % rel, False,
                  (r.stderr or r.stdout).strip()[-500:])
    for rel in BRACE_NUL_FILES:
        p = os.path.join(ROOT, rel)
        if not os.path.exists(p):
            check('syntax', 'brace/NUL %s' % rel, False, 'file not found')
            ok_all = False
            continue
        with open(p, 'rb') as f:
            data = f.read()
        nuls = data.count(b'\x00')
        braces = data.count(b'{') - data.count(b'}')
        if nuls or braces:
            ok_all = False
            check('syntax', 'brace/NUL %s' % rel, False,
                  'NUL bytes: %d (must be 0); brace delta: %+d (must be 0). '
                  'Suspect tool corruption (tail truncation / NUL padding).'
                  % (nuls, braces))
    if ok_all:
        check('syntax', 'compile/balance checks', True)


def gate_freeze():
    try:
        import freeze_region
    except ImportError as e:
        check('freeze', 'import freeze_region', False, str(e))
        return
    for name, ok, detail in freeze_region.check_all(ROOT):
        check('freeze', name, ok, detail)


def gate_behavior():
    if not BEHAVIOR_GATE:
        note('no behavior gate configured yet - add one the first time an '
             'output-layer bug ships that counts/parse checks missed')
        return
    try:
        r = subprocess.run(BEHAVIOR_GATE, cwd=ROOT, capture_output=True,
                           text=True, timeout=BEHAVIOR_TIMEOUT)
    except subprocess.TimeoutExpired:
        check('behavior', ' '.join(BEHAVIOR_GATE), False,
              'TIMED OUT after %ds - a timeout is a FAILURE, never a silent '
              'skip' % BEHAVIOR_TIMEOUT)
        return
    tail = '\n'.join(((r.stdout or '') + (r.stderr or '')).splitlines()[-8:])
    if r.returncode == 2:
        tail = ('HARNESS SICK (exit 2): the gate itself is broken '
                '(sources/bridge/loader), not an assertion failure. Fix the '
                'harness before trusting any green.\n') + tail
    check('behavior', ' '.join(BEHAVIOR_GATE), r.returncode == 0, tail)
    if r.returncode == 0 and tail:
        note('behavior gate: %s' % tail.splitlines()[-1])


def gate_alias_declared():
    """s106 (ALIAS-DECLARE-1): no client answer may exist ONLY as history.

    An alias a human applied to a membership table steers a rate. The
    per-month re-run replays only what core/grid_name_maps.py PAIRS
    declares, so an applied-but-undeclared alias is deleted by the next
    book load and nothing brings it back. On 2026-08-28 the local database
    held nine of them and every one encoded an answer Pooja had already
    given (D-15 / D-16 / D-18 / D-37); measured on a sandbox copy, the
    rollover cost Rs 45,162.46 of equivalent SME business.

    Runs against whatever database this checkout is configured for. It is
    the one gate here that reads DATA rather than source, because the
    defect IS a disagreement between tracked source and live data - no
    static check can see it. ~0.5s (one Django start).

    A MISSING DATABASE IS A SKIP WITH A NOTE, NEVER A PASS. A fresh clone
    or CI has no db.sqlite3, and silently printing PASS there would be the
    vacuous green this sprint's sibling item (GATE-TRUTH-1) exists to
    stamp out. Exit 2 from the command means the same thing - a database
    with no alias acts in it proves nothing - and is reported, not
    swallowed.
    """
    db = os.path.join(ROOT, 'backend', 'db.sqlite3')
    if not os.environ.get('DATABASE_URL') and not os.path.exists(db):
        note('alias_declared: no backend/db.sqlite3 and no DATABASE_URL - '
             'SKIPPED, not passed. This gate compares tracked declarations '
             'against live data; with no database it proves nothing.')
        return
    venv_py = os.path.join(ROOT, '.venv', 'Scripts', 'python.exe')
    if not os.path.exists(venv_py):
        venv_py = os.path.join(ROOT, '.venv', 'bin', 'python')
    if not os.path.exists(venv_py):
        note('alias_declared: no .venv interpreter - SKIPPED, not passed.')
        return
    cmd = [venv_py, os.path.join(ROOT, 'backend', 'manage.py'),
           'check_alias_declarations', '--quiet']
    try:
        r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                           timeout=ALIAS_DECLARED_TIMEOUT)
    except subprocess.TimeoutExpired:
        check('alias_declared', 'check_alias_declarations', False,
              'TIMED OUT after %ds - a timeout is a FAILURE, never a silent '
              'skip' % ALIAS_DECLARED_TIMEOUT)
        return
    out = ((r.stdout or '') + (r.stderr or '')).strip()
    if r.returncode == 2:
        note('alias_declared: the database holds no applied aliases - '
             'nothing to check, so this is NOT a pass.')
        return
    check('alias_declared', 'every applied alias is declared in PAIRS',
          r.returncode == 0, '\n'.join(out.splitlines()[-14:]))


def gate_docs():
    """DOC-TRUTH-1 (s106): the documentation estate, checked.

    Tanish, 2026-08-29: "too many scattered and stale docs.. its super
    fatal.. cause u cannot keep track of stuff and make mistakes."

    Every doc is declared with a STATUS in docs/DOC_REGISTRY.jsonl, retired
    numbers may not be restated as fact in a live doc, every D-nn resolves,
    and every doc path named in code or prose exists. Before this, status
    lived in freeform prose and nothing checked any of it - which is how a
    live backlog item kept telling sessions that motor was blocked on the
    client seven weeks after it was answered.

    Cheap (file reads only), so it runs in --fast too: staleness arrives one
    edit at a time, and a check that runs weekly would catch it weekly.
    """
    if not os.path.exists(DOC_CONSISTENCY_SCRIPT):
        check('docs', 'scripts/doc_consistency.py exists', False,
              'missing - it is the gate that keeps a dead doc from looking '
              'alive; it must not disappear')
        return
    try:
        r = subprocess.run([sys.executable, DOC_CONSISTENCY_SCRIPT],
                           cwd=ROOT, capture_output=True, text=True,
                           timeout=DOC_CONSISTENCY_TIMEOUT)
    except subprocess.TimeoutExpired:
        check('docs', 'scripts/doc_consistency.py', False,
              'TIMED OUT after %ds - a timeout is a FAILURE, never a silent '
              'skip' % DOC_CONSISTENCY_TIMEOUT)
        return
    out = ((r.stdout or '') + (r.stderr or '')).strip()
    if r.returncode == 2:
        check('docs', 'scripts/doc_consistency.py', False,
              'CHECKER SICK (exit 2): it could not run at all, which is not '
              'the same as the docs being fine.\n'
              + '\n'.join(out.splitlines()[-6:]))
        return
    check('docs', 'the doc estate is declared and consistent',
          r.returncode == 0, '\n'.join(out.splitlines()[-24:]))
    if r.returncode == 0:
        for line in out.splitlines():
            if line.strip().startswith('GOVERNS '):
                note('docs: ' + line.strip())


def gate_audit_log():
    # Both files are TRACKED: the script is phase 0's deliverable and the
    # log is append-only history. Either going missing is a failure, never
    # a silent skip.
    if not os.path.exists(AUDIT_LOG_SCRIPT):
        check('audit_log', 'scripts/audit_log.py exists', False,
              'missing - phase 0 of the system-wide audit built it; it '
              'must not disappear')
        return
    if not os.path.exists(AUDIT_FINDINGS):
        check('audit_log', 'docs/audit-2026-08/FINDINGS.jsonl exists',
              False, 'missing - the findings log is append-only history; '
              'it must not disappear')
        return
    try:
        r = subprocess.run([sys.executable, AUDIT_LOG_SCRIPT, '--validate',
                            '--file', AUDIT_FINDINGS],
                           cwd=ROOT, capture_output=True, text=True,
                           timeout=AUDIT_LOG_TIMEOUT)
    except subprocess.TimeoutExpired:
        check('audit_log', 'audit_log.py --validate', False,
              'TIMED OUT after %ds - a timeout is a FAILURE, never a '
              'silent skip' % AUDIT_LOG_TIMEOUT)
        return
    tail = '\n'.join(((r.stdout or '') + (r.stderr or ''))
                     .splitlines()[-12:])
    check('audit_log', 'audit_log.py --validate', r.returncode == 0, tail)


def gate_fix_proof():
    """THE ANTI-WORKAROUND GATE. Takes each behaviourally changed source
    file away and demands the new/changed tests go RED; refuses a quietly
    weakened test; refuses a money-path change with no reasoning recorded
    in docs/FIX_DOSSIER.md. Runs in --fast as well: the whole point is that
    it runs on EVERY turn, not when someone remembers to ask."""
    if not os.path.exists(FIX_PROOF_SCRIPT):
        check('fix_proof', 'scripts/fix_proof.py exists', False,
              'missing - it is the gate that proves a fix is not a funnel, '
              'and it must not disappear')
        return
    try:
        r = subprocess.run([sys.executable, FIX_PROOF_SCRIPT], cwd=ROOT,
                           capture_output=True, text=True,
                           timeout=FIX_PROOF_TIMEOUT)
    except subprocess.TimeoutExpired:
        check('fix_proof', 'scripts/fix_proof.py', False,
              'TIMED OUT after %ds - a timeout is a FAILURE, never a silent '
              'skip' % FIX_PROOF_TIMEOUT)
        return
    out = (r.stdout or '') + (r.stderr or '')
    if r.returncode == 2:
        check('fix_proof', 'scripts/fix_proof.py', False,
              'HARNESS SICK (exit 2): the prover itself is broken, not a '
              'failed proof. Fix it before trusting any green.\n'
              + '\n'.join(out.splitlines()[-10:]))
        return
    check('fix_proof', 'scripts/fix_proof.py', r.returncode == 0,
          '\n'.join(out.splitlines()[-16:]))
    # GATE-TRUTH-1 (s106): remember WHAT fix_proof actually proved,
    # so the final line can say it. Captured whatever the verdict -
    # a failed run still has a scope, and the old code surfaced it
    # only on green.
    global FIX_PROOF_SCOPE
    for line in out.splitlines():
        if line.startswith('== fix_proof:'):
            FIX_PROOF_SCOPE = line.strip()
            if r.returncode == 0:
                note(line.strip())


FRONTEND_DIR = os.path.join(ROOT, 'frontend')
# FEGATE-1. Split by COST, measured 2026-08-29 on this machine: test 3s,
# typecheck 9s, lint 22s. The tests are the ones that catch a behaviour
# change, and 3s is cheap enough to pay at every turn end; typecheck and
# lint are worth 31s at COMMIT time (the pre-commit hook runs full preship)
# but not at every turn. Same treatment the audit subprocess already gets.
FRONTEND_STEPS = (
    ('test', ['run', 'test'], True),
    ('typecheck', ['run', 'typecheck'], False),
    ('lint', ['run', 'lint'], False),
)
FRONTEND_TIMEOUT = 300


def _npm():
    """The npm executable, or None. On Windows npm is a .cmd shim, which
    subprocess cannot exec from a bare 'npm' without a shell - resolve it
    properly rather than reaching for shell=True."""
    for name in ('npm.cmd', 'npm'):
        found = shutil.which(name)
        if found:
            return found
    return None


def gate_frontend(fast):
    """FEGATE-1 (s106): 16 frontend test files, 206 tests, and until now NO
    GATE ON ANY MACHINE RAN THEM.

    PROVEN before it was written, the way this repo requires: a deliberately
    broken assertion in frontend/src/lib/format.test.ts left `PRESHIP PASS -
    8 gate(s) passed` completely unchanged, while `npm run test` reported
    '1 failed | 205 passed'. The suite could see it; nothing asked the
    suite. `npm run build` does run tsc, but only at Render DEPLOY time -
    which is AFTER the commit, and (Auto-Deploy is On Commit) after it has
    already reached the client-facing instance.

    A MISSING TOOLCHAIN IS A LOGGED SKIP, NEVER A PASS - the same rule the
    alias_declared gate follows for a missing database. If npm or
    node_modules is absent the gate says so out loud and the CI workflow,
    which always installs them, is the backstop. What must never happen is a
    green that means "I could not look".
    """
    if not os.path.isdir(FRONTEND_DIR):
        note('no frontend/ directory - frontend gate not applicable')
        return
    npm = _npm()
    if npm is None:
        note('FRONTEND GATE SKIPPED: npm is not on PATH. This is a SKIP, '
             'not a pass - .github/workflows/ci.yml runs these steps on '
             'every push and is the backstop.')
        return
    if not os.path.isdir(os.path.join(FRONTEND_DIR, 'node_modules')):
        note('FRONTEND GATE SKIPPED: frontend/node_modules is missing (run '
             '`npm ci` in frontend/). This is a SKIP, not a pass - CI '
             'installs and runs them on every push.')
        return
    for name, args, always in FRONTEND_STEPS:
        if fast and not always:
            note('--fast: frontend %s SKIPPED (measured slow). Full preship '
                 'runs it, and the pre-commit hook runs full preship.' % name)
            continue
        try:
            r = subprocess.run([npm] + args, cwd=FRONTEND_DIR,
                               capture_output=True, text=True,
                               timeout=FRONTEND_TIMEOUT)
        except subprocess.TimeoutExpired:
            check('frontend', 'npm run %s' % name, False,
                  'TIMED OUT after %ds - a timeout is a FAILURE, never a '
                  'silent skip' % FRONTEND_TIMEOUT)
            continue
        out = (r.stdout or '') + (r.stderr or '')
        tail = '\n'.join(out.splitlines()[-12:])
        check('frontend', 'npm run %s' % name, r.returncode == 0, tail)


def gate_audit(fast):
    if fast:
        note('--fast: audit subprocess SKIPPED. Full preship still required '
             'before any commit/ship.')
        return
    if not os.path.exists(AUDIT_SCRIPT):
        note('no audit script yet (scripts/audit.py) - it grows one check '
             'per shipped bug; see its skeleton')
        return
    try:
        r = subprocess.run([sys.executable, AUDIT_SCRIPT], cwd=ROOT,
                           capture_output=True, text=True,
                           timeout=AUDIT_TIMEOUT)
    except subprocess.TimeoutExpired:
        check('audit', 'scripts/audit.py', False,
              'TIMED OUT after %ds - a timeout is a FAILURE, never a silent '
              'skip' % AUDIT_TIMEOUT)
        return
    tail = '\n'.join(((r.stdout or '') + (r.stderr or '')).splitlines()[-8:])
    check('audit', 'scripts/audit.py', r.returncode == 0, tail)


def main(argv):
    # Windows consoles/pipes are often cp1252; child-process output echoed in
    # failure details can contain arbitrary bytes. Never let a print() crash
    # the harness (that would break the exit-code contract mid-report).
    try:
        sys.stdout.reconfigure(errors='replace')
        sys.stderr.reconfigure(errors='replace')
    except Exception:
        pass
    if '--update-ascii-baseline' in argv:
        counts = write_ascii_baseline()
        print('ascii baseline regenerated: %d files with grandfathered '
              'violations. This flag is for SANCTIONED edits only.'
              % len(counts))
        return 0
    fast = '--fast' in argv
    hook = '--hook' in argv
    # A gate raising (corrupt baseline JSON, an OSError in the repo walk, a
    # freeze module raising something other than ImportError) must NOT abort
    # main() with a bare traceback: that exits 1 with no summary, and under
    # the Stop hook a non-2 exit is NON-BLOCKING - a silent fake-green turn
    # end. Turn any gate crash into a loud FAILED check so the summary +
    # exit-2 path below still runs.
    for gate_fn, gate_name in ((gate_ascii, 'ascii'), (gate_syntax, 'syntax'),
                               (gate_freeze, 'freeze'),
                               (gate_audit_log, 'audit_log'),
                               (gate_alias_declared,
                                'alias_declared'),
                               (gate_docs, 'docs'),
                               (gate_behavior, 'behavior'),
                               (gate_fix_proof, 'fix_proof')):
        try:
            gate_fn()
        except Exception as e:
            check(gate_name, '%s gate crashed (harness fault)' % gate_name,
                  False, '%s: %s' % (type(e).__name__, e))
    try:
        gate_frontend(fast)
    except Exception as e:
        check('frontend', 'frontend gate crashed (harness fault)', False,
              '%s: %s' % (type(e).__name__, e))
    try:
        gate_audit(fast)
    except Exception as e:
        check('audit', 'audit gate crashed (harness fault)', False,
              '%s: %s' % (type(e).__name__, e))
    failed = [(g, n, d) for g, n, ok, d in RESULTS if not ok]
    print('== preship summary: %d checks, %d failed ==' %
          (len(RESULTS), len(failed)))
    for g, n, _ in failed:
        print('  FAILED: [%s] %s' % (g, n))
    if failed:
        print('PRESHIP FAIL - do not commit/ship; fix or STOP and escalate.')
        if hook:
            sys.stderr.write('preship.py static gates FAILED:\n')
            for g, n, d in failed:
                first = str(d).splitlines()[0] if d else ''
                sys.stderr.write('  [%s] %s %s\n' % (g, n, first))
            sys.stderr.write('Fix the violations (or STOP and escalate); '
                             'do not work around the gate.\n')
            return 2
        return 1
    print('PRESHIP PASS - %d gate(s) passed. %s'
          % (len(RESULTS), reproof_sentence()))
    print('  (Gates are static except alias_declared, which reads '
          'live data. Dynamic verification - build/run/metrics - '
          'runs separately and its output must be pasted.)')
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
