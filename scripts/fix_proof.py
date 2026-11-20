#!/usr/bin/env python
r"""fix_proof.py - the ANTI-WORKAROUND gate. Proves a fix is a fix.

WHY THIS EXISTS. Tanish, 2026-08-20, after I shipped a change whose tests
all passed and which was wrong in two places anyway - both found only
because he asked "are you sure?": "i cannot ALWAYS FLAG THIS SHIT... tests
made to satisfy the problem temporarily so that u can say the test was
passed n that test was just a funnel u made urself so that the test
qualifies.. its definitely not unbiased".

He is right that a test I write to accompany my own fix is not evidence of
anything by itself. A test that would ALSO pass without the fix proves
nothing at all. So this gate does not ask me whether I proved it. It takes
my fix away and demands my own tests notice.

WHAT IT ENFORCES (each from a real incident, none of it self-reported):

  1. RED PROOF, PER FILE. For every backend source file whose BEHAVIOUR
     changed, that file alone is reverted to the baseline in a throwaway
     git worktree - every other change still in place - and the new or
     changed tests are run against it. At least one must FAIL. A file
     whose fix can be removed with every test still green did not need
     that fix, or the tests are a funnel. Both are a stop.

  2. A BEHAVIOUR CHANGE CARRIES A TEST. Source behaviour changed and no
     test changed anywhere -> stop. Comment/docstring/formatting-only
     edits are exempt, and that exemption is COMPUTED (AST equality with
     docstrings stripped), never asserted.

  3. NO QUIET WEAKENING. An existing test that loses assertions, or
     disappears, without the word RECALIBRAT* in the new text saying why
     -> stop. Gate-trap discipline: a gate that fails is tightened in the
     same commit, never relaxed to fit the code.

  4. A MONEY-PATH CHANGE CARRIES A DOSSIER. Any change to the modules
     that decide what a partner is paid needs an entry in
     docs/FIX_DOSSIER.md answering five questions - the five that would
     have caught the last three defects between them. The gate checks the
     entry exists, names the files, and has all five sections filled. It
     cannot check that the answers are GOOD; it can make them exist,
     be specific, and be readable by someone other than me.

BASELINE. Uncommitted changes present -> baseline is HEAD (we are proving
the working tree, which is also what the pre-commit hook proves). Clean
tree -> baseline is HEAD~1 (we are proving the last commit). Override with
--baseline REF.

WHAT IT DOES NOT CLAIM. It is a floor, not a ceiling. It cannot tell a
deep fix from a shallow one that happens to be red-proven, and it does not
look at scripts/ (act scripts are proven by their own dry run against real
data). It only makes the cheapest lies impossible.

USAGE:
    python scripts/fix_proof.py                # prove the current change
    python scripts/fix_proof.py --baseline REF
    python scripts/fix_proof.py --explain      # print the five questions
"""
import argparse
import ast
import os
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'scripts'))
import checkout_paths  # noqa: E402


def venv_python():
    """The interpreter the red proof runs the suite with: this checkout's
    venv, or - from a linked worktree, which has none (WORKTREE-GATES-1) -
    the main checkout's. One lookup, shared with behavior_gate."""
    return checkout_paths.venv_python(ROOT)


VENV_PY = venv_python()
DOSSIER = os.path.join(ROOT, 'docs', 'FIX_DOSSIER.md')

# Source we can red-prove: the Django app, whose behaviour the suite runs.
WATCH_PREFIX = 'backend/'
# FEGATE-1's last part (s107 follow-on 38): the STANDING harness is watched
# too - by NAME, never by prefix. scripts/ also holds one-off act scripts
# (motorcat1.py, pa1_apply.py, ...) that are proven by rehearsal on a
# sandbox copy of the real database and would otherwise demand a red test
# each; and freeze_region.py, whose re-pin commits change its own hash
# literals under a bless (it requires the recompute in the same commit and
# nothing more). The named files are the ones every turn depends on. Their
# tests live in backend/core/tests_harness.py - INSIDE the django suite the
# red proof runs - and import each script by path, so the worktree's copy
# (the reverted one) is the one under test.
WATCHED_HARNESS = (
    'scripts/fix_proof.py',
    'scripts/preship.py',
    'scripts/audit_log.py',
    'scripts/doc_consistency.py',
    'scripts/db_backup.py',
    'scripts/behavior_gate.py',
    'scripts/ask_check.py',
    'scripts/audit.py',
    'scripts/context_pack.py',
    'scripts/state_line.py',
    'scripts/checkout_paths.py',
)


def watched(rel):
    """Is `rel` (repo-relative) a file this gate red-proves?"""
    rel = rel.replace('\\', '/')
    return rel.startswith(WATCH_PREFIX) or rel in WATCHED_HARNESS
TEST_RE = re.compile(r'(^|/)tests[^/]*\.py$')

# The modules that decide what a partner is PAID. A behavioural change to
# any of these needs a dossier entry. Grow this list, never shrink it
# without saying why in the same commit.
MONEY_PATH = (
    'backend/core/engine.py',
    'backend/core/rate_resolver.py',
    'backend/core/payout_holds.py',
    'backend/core/calc_runs.py',
    # s109 follow-on 4 (ADJ-1): an adjustment is money with no policy row
    # behind it; this service is the only writer of its figures' inputs
    # and of its release. Money-steering by construction.
    'backend/core/adjustments.py',
    # s109 follow-on 7 (ADJ-1 build note 4): the ONE selection of which
    # released adjustment lines print on a payout, and the two link
    # writers - it decides what a batch foots. Money-steering.
    'backend/core/adjustment_lines.py',
    'backend/core/config_service.py',
    'backend/core/ingestion.py',
    'backend/core/grid_loader.py',
    'backend/core/grid_membership.py',
    # s106: a declared PAIR is what makes a client answer survive a
    # book load, and it selects the rate row a policy prices on.
    # Adding one is a money-steering change and earns a dossier
    # entry like any other. Added the same day nine of them turned
    # out to be applied-but-undeclared.
    'backend/core/grid_name_maps.py',
    'backend/core/grid_parse_specs.py',
    # s107 (MOTOR release): the declared vehicle-row derivation selects
    # WHICH grid row a motor policy prices on, and its matrix-cell
    # derivation selects WHICH basis multiplies the rate. Money-steering
    # both ways.
    'backend/core/motor_vehicle_rows.py',
    'backend/core/motor_basis.py',
    'backend/core/partner_slabs.py',
    # s107 follow-on 46 (PREM-FIX-1): the ONE writer of a consolidated
    # policy's pricing base (net premium, motor OD). It changes the INPUT
    # the engine computes on - money-steering by definition.
    'backend/core/premium_corrections.py',
    'backend/core/recon.py',
    'backend/core/recon_config.py',
    # s107 (RECON-1 stage 1): a declared statement layout selects WHICH
    # premium and commission figures reconciliation compares for an
    # insurer - it steers holds, which steer payouts. Same reasoning
    # that put grid_name_maps here.
    'backend/core/recon_statement_maps.py',
    'backend/core/invoices.py',
    # s113 (LATE-RELEASE-1): the ONE decision of which payout pays a
    # payable record - its own cycle's, or the partner's next one once
    # that has closed - and of which cycle's 50% rule a carried record is
    # split under. Wrong here is a policy paid twice or a hold defeated.
    'backend/core/payout_carry.py',
    'backend/core/payouts.py',
    'backend/core/ledger.py',
    'backend/core/zero_sweep.py',
    'backend/core/misfile.py',
    # XLS-XLSB-1 (2026-11-20): reads insurer statements in the two old
    # binary Excel formats. What it returns IS the premium and commission
    # reconciliation compares - money-steering like misfile beside it.
    'backend/core/misbinary.py',
    'backend/core/normalize.py',
)

SECTIONS = (
    ('1. THE GENERAL RULE',
     'State the rule the fix implements WITHOUT naming the bug. If it can '
     'only be stated as "make <this input> work", it is a patch, not a '
     'rule.\n'
     'INCIDENT: s99 membership specificity was written as "make the PA '
     'entry win", so ranking by len(match_attrs) looked correct. Stated as '
     'a rule - "an entry wins when it states everything the other states '
     'and more" - the count is obviously not it.'),
    ('2. ADJACENT INPUTS',
     'A MEASURED table: the input you fixed, plus its neighbours - a '
     'different casing/spelling, a missing attribute, an extra one, '
     'another insurer/partner/slab/month - and what each one does NOW. '
     'Measured, not reasoned.\n'
     'INCIDENT: s99. The fixed input priced correctly. '
     "'GROUP  personal Accident' - the same token, different casing - "
     'priced at 10.0000 where 15.0000 was owed, with no hold on it.'),
    ('3. THE SAME VALUE ELSEWHERE',
     'Name every other layer that reads the same field or token, and show '
     'they read it the SAME WAY. Two layers reading one value two ways is '
     'how a silent wrong number gets in.\n'
     'INCIDENT: s99. ingestion read Type of Policy through '
     'normalize_name; rate_resolver compared it verbatim. Each was '
     'defensible alone.'),
    ('4. SURVIVES REGENERATION',
     'What happens to this fix when the data under it is re-loaded, rolled '
     'to a new month, re-ingested, or re-published? If it evaporates, say '
     'what catches that.\n'
     'INCIDENT: s99 / U-06. Membership refinements do not carry into a new '
     "month's table. That was fail-safe until a generic entry survived "
     'beside a dropped refinement.'),
    ('5. IF I AM WRONG, DOES IT HOLD OR DOES IT PAY?',
     'Assume the fix is subtly wrong. Does the system HOLD and surface, or '
     'does it produce a plausible number? A number is not shippable - go '
     'back and make the failure mode a hold.\n'
     'INCIDENT: the standing product rule. NO SILENT WRONG PAYOUT.'),
)


# s101 (2026-08-25): the FIRST time the red proof ran INSIDE the pre-commit
# hook it fell over on the hook's own environment. git exports
# GIT_INDEX_FILE (as the RELATIVE '.git/index'), GIT_DIR and friends to a
# hook, and `git worktree add` in a child process resolves that relative
# index path against the NEW worktree - 'wt/.git/index.lock: No such file
# or directory'. Every commit between fix_proof's birth and s101 was
# doc-only, so the worktree path had never run under a hook. Every git and
# test subprocess here gets a copy of the environment with the hook's
# variables removed: the worktree is its own repository view and must not
# inherit the parent's index. A gate that cannot run inside the hook is a
# gate that only runs when someone remembers to.
_HOOK_GIT_VARS = ('GIT_INDEX_FILE', 'GIT_DIR', 'GIT_WORK_TREE',
                  'GIT_PREFIX', 'GIT_COMMON_DIR', 'GIT_OBJECT_DIRECTORY',
                  'GIT_ALTERNATE_OBJECT_DIRECTORIES')


def clean_env():
    env = dict(os.environ)
    for name in _HOOK_GIT_VARS:
        env.pop(name, None)
    return env


def sh(args, cwd=ROOT, check=True):
    r = subprocess.run(args, cwd=cwd, capture_output=True, text=True,
                       errors='replace', env=clean_env())
    if check and r.returncode != 0:
        raise RuntimeError('%s failed (%d): %s'
                           % (' '.join(args), r.returncode,
                              (r.stderr or r.stdout or '').strip()[:400]))
    return r.stdout or ''


def git(*args, **kw):
    return sh(['git'] + list(args), **kw)


def file_at(ref, path):
    """File content at a git ref, or None when it did not exist there."""
    r = subprocess.run(['git', 'show', '%s:%s' % (ref, path)], cwd=ROOT,
                       capture_output=True, text=True, errors='replace',
                       env=clean_env())
    return None if r.returncode != 0 else (r.stdout or '')


def _strip_docstrings(tree):
    for node in ast.walk(tree):
        if not isinstance(node, (ast.Module, ast.ClassDef,
                                 ast.FunctionDef, ast.AsyncFunctionDef)):
            continue
        body = node.body
        if (body and isinstance(body[0], ast.Expr)
                and isinstance(body[0].value, ast.Constant)
                and isinstance(body[0].value.value, str)):
            node.body = body[1:] or [ast.Pass()]
    return tree


def semantic_dump(source):
    """AST with docstrings removed - equal dumps mean the only edit was
    comments, docstrings or whitespace. Returns None if it will not parse."""
    try:
        return ast.dump(_strip_docstrings(ast.parse(source)))
    except SyntaxError:
        return None


def behaviourally_changed(before, after):
    if before is None or after is None:
        return True
    a, b = semantic_dump(before), semantic_dump(after)
    if a is None or b is None:
        return before != after
    return a != b


def test_functions(source):
    """{'Class.method': (semantic_dump, assertion_count, text)} for every
    test_* method."""
    out = {}
    if source is None:
        return out
    try:
        tree = ast.parse(source)
    except SyntaxError:
        return out
    for cls in ast.walk(tree):
        if not isinstance(cls, ast.ClassDef):
            continue
        for fn in cls.body:
            if not isinstance(fn, (ast.FunctionDef, ast.AsyncFunctionDef)):
                continue
            if not fn.name.startswith('test'):
                continue
            asserts = 0
            for node in ast.walk(fn):
                if isinstance(node, ast.Raise):
                    asserts += 1
                elif isinstance(node, ast.Assert):
                    asserts += 1
                elif (isinstance(node, ast.Call)
                      and isinstance(node.func, ast.Attribute)
                      and node.func.attr.startswith('assert')):
                    asserts += 1
            body = ast.Module(body=list(fn.body), type_ignores=[])
            out['%s.%s' % (cls.name, fn.name)] = (
                ast.dump(_strip_docstrings(body)), asserts,
                ast.get_source_segment(source, fn) or '')
    return out


# ---------------------------------------------------------------------------
# The dossier
# ---------------------------------------------------------------------------

def parse_dossier():
    """[{files: set, red: str, sections: {name: body}}] - one per '## ' entry."""
    if not os.path.exists(DOSSIER):
        return []
    text = open(DOSSIER, encoding='ascii', errors='replace').read()
    entries = []
    for chunk in re.split(r'^## ', text, flags=re.MULTILINE)[1:]:
        files, red, sections, current = set(), '', {}, None
        for line in chunk.splitlines():
            stripped = line.strip()
            # s109 follow-on 4 (refuter): seven entries wrote their five
            # section headers in bold ('**1. THE GENERAL RULE.** ...') and
            # this parser read them as 0 of 5 sections - they passed only
            # because an OLDER entry covered the same file. Bold is how a
            # human writes the header; strip it, never fail on it.
            stripped = re.sub(r'^\*\*(.+?)\*\*', r'\1', stripped)
            m = re.match(r'^FILES:\s*(.+)$', stripped)
            if m:
                for p in re.split(r'[,\s]+', m.group(1)):
                    if p:
                        files.add(p.replace('\\', '/'))
                continue
            m = re.match(r'^RED PROOF:\s*(.*)$', stripped)
            if m:
                red = m.group(1).strip()
                continue
            hit = None
            for name, _ in SECTIONS:
                if stripped.startswith(name):
                    hit = name
                    break
            if hit:
                current = hit
                sections[hit] = stripped[len(hit):].strip()
                continue
            if current:
                sections[current] = (sections[current] + ' '
                                     + stripped).strip()
        entries.append({'files': files, 'red': red, 'sections': sections})
    return entries


def check_dossier(money_files, results):
    entries = parse_dossier()
    for path in sorted(money_files):
        covering = [e for e in entries if path in e['files']]
        if not covering:
            results.append((
                False, 'dossier: %s' % path,
                'MONEY-PATH CHANGE WITH NO DOSSIER ENTRY. Append one to '
                'docs/FIX_DOSSIER.md with "FILES: %s" and all five '
                'sections. Run --explain for the questions and the '
                'incident each came from.' % path))
            continue
        entry = max(covering, key=lambda e: len(e['sections']))
        missing = [n for n, _ in SECTIONS
                   if len(entry['sections'].get(n, '')) < 25]
        if missing:
            results.append((
                False, 'dossier: %s' % path,
                'entry found but these sections are empty or a stub: %s'
                % '; '.join(missing)))
        elif len(entry['red']) < 10:
            results.append((
                False, 'dossier: %s' % path,
                'entry has no "RED PROOF:" line naming which test fails '
                'when this file is reverted'))
        else:
            results.append((True, 'dossier: %s' % path, ''))


# ---------------------------------------------------------------------------
# The red proof
# ---------------------------------------------------------------------------

def run_tests(worktree, labels, timeout):
    manage = os.path.join(worktree, 'backend', 'manage.py')
    r = subprocess.run([VENV_PY, manage, 'test', '--noinput', '-v', '1']
                       + labels,
                       cwd=os.path.join(worktree, 'backend'),
                       capture_output=True, text=True, errors='replace',
                       timeout=timeout, env=clean_env())
    out = (r.stdout or '') + (r.stderr or '')
    m = re.search(r'^Ran (\d+) tests? in', out, re.MULTILINE)
    return r.returncode, (int(m.group(1)) if m else 0), out


def red_proof(baseline, prod_files, labels, results, timeout):
    """Revert ONE production file at a time in a throwaway worktree; the
    changed tests must notice."""
    tmp = tempfile.mkdtemp(prefix='fixproof_')
    wt = os.path.join(tmp, 'wt')
    try:
        git('worktree', 'add', '--detach', wt, baseline)
        # Bring the worktree up to the CURRENT state for every changed
        # file, so each revert below isolates exactly one file.
        changed_now = [p for p in git(
            'diff', '--name-only', baseline).splitlines() if p.strip()]
        changed_now += [p for p in git(
            'ls-files', '--others', '--exclude-standard').splitlines()
            if p.strip()]
        for rel in sorted(set(changed_now)):
            if not rel.endswith('.py'):
                continue
            src, dst = os.path.join(ROOT, rel), os.path.join(wt, rel)
            if not os.path.exists(src):
                if os.path.exists(dst):
                    os.remove(dst)
                continue
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            shutil.copyfile(src, dst)

        # Sanity: with everything current, the changed tests must be GREEN.
        code, ran, out = run_tests(wt, labels, timeout)
        if ran == 0:
            results.append((False, 'red proof',
                            'HARNESS SICK: 0 tests ran for labels %s - a '
                            'vacuous result is a fake green.\n%s'
                            % (' '.join(labels),
                               '\n'.join(out.splitlines()[-12:]))))
            return
        if code != 0:
            results.append((False, 'red proof',
                            'the changed tests are RED with the fix IN '
                            'place - fix them before proving anything.\n%s'
                            % '\n'.join(out.splitlines()[-12:])))
            return

        for rel in sorted(prod_files):
            dst = os.path.join(wt, rel)
            base_src = file_at(baseline, rel)
            keep = open(dst, encoding='ascii', errors='replace').read() \
                if os.path.exists(dst) else None
            try:
                if base_src is None:
                    if os.path.exists(dst):
                        os.remove(dst)      # the file is NEW in this change
                else:
                    with open(dst, 'w', encoding='ascii',
                              errors='replace', newline='') as fh:
                        fh.write(base_src)
                code, ran, out = run_tests(wt, labels, timeout)
            finally:
                if keep is not None:
                    with open(dst, 'w', encoding='ascii',
                              errors='replace', newline='') as fh:
                        fh.write(keep)
            if ran == 0 and code != 0:
                results.append((
                    True, 'red proof: %s' % rel,
                    'the suite could not even load without it'))
                continue
            if code == 0:
                results.append((
                    False, 'red proof: %s' % rel,
                    'ALL %d changed test(s) STILL PASS with this file '
                    'reverted to %s. The fix is unproven: either the tests '
                    'do not reach it, or they were written to fit the code '
                    'rather than the behaviour. Write a test that FAILS '
                    'without it.' % (ran, baseline[:12])))
            else:
                failed = re.findall(r'^(FAIL|ERROR): (\S+)', out,
                                    re.MULTILINE)
                names = ', '.join(sorted({n for _, n in failed})[:4]) \
                    or 'see output'
                results.append((
                    True, 'red proof: %s' % rel,
                    'reverting it turns these RED: %s' % names))
    finally:
        try:
            git('worktree', 'remove', '--force', wt, check=False)
        except Exception:
            pass
        shutil.rmtree(tmp, ignore_errors=True)
        subprocess.run(['git', 'worktree', 'prune'], cwd=ROOT,
                       capture_output=True, env=clean_env())


# ---------------------------------------------------------------------------

def explain():
    print('THE FIVE QUESTIONS - docs/FIX_DOSSIER.md')
    print('Each one exists because it would have caught a real defect.\n')
    for name, why in SECTIONS:
        print(name)
        for line in why.splitlines():
            print('    ' + line)
        print('')
    return 0


def main(argv):
    try:
        sys.stdout.reconfigure(errors='replace')
    except Exception:
        pass
    ap = argparse.ArgumentParser()
    ap.add_argument('--baseline', default=None)
    ap.add_argument('--explain', action='store_true')
    ap.add_argument('--timeout', type=int, default=300)
    args = ap.parse_args(argv)
    if args.explain:
        return explain()

    if not os.path.exists(VENV_PY):
        print('HARNESS SICK: venv interpreter missing at %s' % VENV_PY)
        return 2

    baseline = args.baseline
    if baseline is None:
        dirty = bool(git('status', '--porcelain').strip())
        baseline = 'HEAD' if dirty else 'HEAD~1'
    try:
        baseline = git('rev-parse', baseline).strip()
    except RuntimeError:
        # Print the SUMMARY line here too. Returning quietly left preship
        # with nothing to surface and a recorded PASS - the vacuum of
        # GATE-TRUTH-1 in its most complete form.
        print('== fix_proof: 0 check(s), 0 failed | re-proven: 0 source '
              'file(s) - no baseline to compare against (%s), so this run '
              'RE-PROVES NOTHING about any earlier fix =='
              % (args.baseline or 'HEAD~1'))
        return 0

    names = [ln for ln in git('diff', '--name-only',
                              baseline).splitlines() if ln.strip()]
    names += [ln for ln in git('ls-files', '--others',
                               '--exclude-standard').splitlines()
              if ln.strip()]
    changed = sorted(set(n.replace('\\', '/') for n in names))

    prod, tests = [], []
    for rel in changed:
        if not watched(rel) or not rel.endswith('.py'):
            continue
        before = file_at(baseline, rel)
        after = (open(os.path.join(ROOT, rel), encoding='ascii',
                      errors='replace').read()
                 if os.path.exists(os.path.join(ROOT, rel)) else None)
        if not behaviourally_changed(before, after):
            continue
        (tests if TEST_RE.search(rel) else prod).append(rel)

    print('fix_proof: baseline %s | %d changed file(s) | %d behavioural '
          'source, %d test' % (baseline[:12], len(changed), len(prod),
                               len(tests)))
    non_watched = [c for c in changed
                   if c.endswith('.py') and not watched(c)]
    if non_watched:
        print('  note: NOT red-proven here (the django suite does not run '
              'them): %s' % ', '.join(non_watched[:6]))

    results = []

    # --- 3. no quiet weakening -------------------------------------------
    for rel in tests:
        before = test_functions(file_at(baseline, rel))
        after = test_functions(open(os.path.join(ROOT, rel),
                                    encoding='ascii',
                                    errors='replace').read())
        for name, (dump, n_assert, _) in before.items():
            if name not in after:
                whole = open(os.path.join(ROOT, rel), encoding='ascii',
                             errors='replace').read()
                if 'RECALIBRAT' not in whole and 'REMOVED' not in whole:
                    results.append((
                        False, 'weakening: %s' % name,
                        'test DELETED or renamed away from %s with no '
                        'RECALIBRAT/REMOVED note saying why. A gate that '
                        'fails is tightened, never removed.' % rel))
                continue
            new_dump, new_assert, new_text = after[name]
            if new_assert < n_assert and 'RECALIBRAT' not in new_text:
                results.append((
                    False, 'weakening: %s' % name,
                    'assertions dropped %d -> %d with no RECALIBRAT note '
                    'in the test saying why.' % (n_assert, new_assert)))

    # --- 2. a behaviour change carries a test ----------------------------
    labels = []
    for rel in tests:
        module = 'core.' + os.path.basename(rel)[:-3]
        before = test_functions(file_at(baseline, rel))
        after = test_functions(open(os.path.join(ROOT, rel),
                                    encoding='ascii',
                                    errors='replace').read())
        for name, (dump, _, _) in after.items():
            if name not in before or before[name][0] != dump:
                labels.append('%s.%s' % (module, name))

    if prod and not labels:
        results.append((
            False, 'test present',
            'these source files changed behaviour with NO new or changed '
            'test anywhere: %s. An untested behaviour change cannot be '
            'red-proven, so it does not ship.' % ', '.join(prod)))
    elif not prod:
        print('  note: no behavioural source change under %s or the named '
              'harness scripts - nothing to red-prove.' % WATCH_PREFIX)

    # --- 1. red proof -----------------------------------------------------
    if prod and labels:
        print('  proving %d file(s) against %d changed test(s)'
              % (len(prod), len(labels)))
        try:
            red_proof(baseline, prod, labels, results, args.timeout)
        except subprocess.TimeoutExpired:
            results.append((False, 'red proof',
                            'TIMED OUT after %ds - a timeout is a FAILURE, '
                            'never a silent skip.' % args.timeout))
        except Exception as e:
            results.append((False, 'red proof',
                            'harness fault: %s: %s' % (type(e).__name__, e)))

    # --- 4. dossier -------------------------------------------------------
    check_dossier([p for p in prod if p in MONEY_PATH], results)

    for ok, name, detail in results:
        print('  %s  %s' % ('PASS' if ok else 'FAIL', name))
        if detail:
            for line in str(detail).splitlines():
                print('        ' + line)
    bad = [r for r in results if not r[0]]
    # GATE-TRUTH-1 (s106). This line used to read '0 check(s), 0 failed'
    # on a turn that proved nothing, which is true and reads as "the fix
    # holds". It was pasted as evidence three times on 2026-08-20..28 for
    # fixes this gate never touched. A green must be able to say what it
    # did NOT look at, so the summary now carries its own scope - and
    # carries it in the SUMMARY rather than a note, because preship
    # surfaces only this line.
    proven = len([r for r in results if str(r[1]).startswith('red proof:')])
    scope = 're-proven: %d source file(s)' % proven
    if not results:
        # The qualifier is load-bearing and was missing in the first cut of
        # this line. fix_proof only watches WATCH_PREFIX, so a diff that
        # changes scripts/ behaviourally - including the commit that
        # shipped this very message - is NOT "no behavioural change in this
        # diff". Dropping the qualifier while keeping the absolute claim is
        # the same defect this line exists to fix.
        scope += (' - no behavioural source change under %s or the named '
                  'harness scripts (other scripts/, e.g. one-off acts, are '
                  'NOT red-proven here), so this run RE-PROVES NOTHING '
                  'about any earlier fix' % WATCH_PREFIX)
    print('== fix_proof: %d check(s), %d failed | %s =='
          % (len(results), len(bad), scope))
    if bad:
        print('FIX NOT PROVEN. Do not claim this is fixed. Do not weaken a '
              'test to get past this - that IS the thing being checked.')
        return 1
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
