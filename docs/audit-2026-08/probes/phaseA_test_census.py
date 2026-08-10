#!/usr/bin/env python
"""phaseA_test_census.py - Phase A2 (test-suite honesty) static census.

READ-ONLY probe (docs/SPRINT_SYSTEM_AUDIT_PLAN.md, PHASE A / A2): parses
every backend/**/test*.py with ast and writes NOTHING. It answers, per
file and in total:

- how many test classes and test methods (def test_*) exist;
- every use of skip machinery: @skip/@skipIf/@skipUnless/@expectedFailure
  decorators (class or method), `raise SkipTest`, `self.skipTest(`;
- per test method, whether an ASSERTION IS REACHABLE:
    direct     - a bare `assert`, any self.assert*/self.fail call
                 (assertRaises as a call or a `with` context manager both
                 appear as Call nodes and are counted);
    via-helper - no direct assertion, but the method calls a helper
                 (resolved BY NAME across the module, transitively to
                 depth 3) that asserts. Name-level resolution is a
                 deliberate OVER-approximation: it can only under-count
                 offenders, so the offender list is a floor, not a claim
                 of completeness;
    NONE       - no assertion found even through helpers (the offender
                 list, file:line);
- TRIVIAL assertions: `assert True`, assertTrue(<truthy constant>),
  assertEqual/assertIs with byte-identical left and right ASTs;
- test methods whose assertions ALL sit inside for/while bodies
  (loop-only: an empty iterable would assert nothing) and methods whose
  assertions ALL sit under an `if` (conditional-only). Both lists need
  human judgment - a loop over a literal list is fine - so they are
  reported, not condemned.

Exit code is ALWAYS 0: this is a census, not a gate. The numbers feed
AUD-A2-* records in docs/audit-2026-08/FINDINGS.jsonl.
"""
import ast
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))          # probes/
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))   # repo root
BACKEND = os.path.join(ROOT, 'backend')

ASSERTY_ATTRS_PREFIX = 'assert'
SKIP_NAMES = ('skip', 'skipIf', 'skipUnless', 'expectedFailure',
              'skip_unless_symlink', 'skipTest', 'SkipTest')


def test_files():
    out = []
    for dirpath, dirnames, filenames in os.walk(BACKEND):
        dirnames[:] = [d for d in dirnames
                       if d not in ('__pycache__', 'migrations', 'node_modules')]
        for fn in filenames:
            if fn.startswith('test') and fn.endswith('.py'):
                out.append(os.path.join(dirpath, fn))
    return sorted(out)


def dec_name(dec):
    """Best-effort dotted name of a decorator expression."""
    node = dec
    if isinstance(node, ast.Call):
        node = node.func
    parts = []
    while isinstance(node, ast.Attribute):
        parts.append(node.attr)
        node = node.value
    if isinstance(node, ast.Name):
        parts.append(node.id)
    return '.'.join(reversed(parts))


def called_names(fn_node):
    """Names of everything this function calls: self.foo() -> 'foo',
    foo() -> 'foo', mod.foo() -> 'foo' (name-level, deliberately loose)."""
    names = set()
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Call):
            f = node.func
            if isinstance(f, ast.Attribute):
                names.add(f.attr)
            elif isinstance(f, ast.Name):
                names.add(f.id)
    return names


def asserts_directly(fn_node):
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Assert):
            return True
        if isinstance(node, ast.Call):
            f = node.func
            attr = f.attr if isinstance(f, ast.Attribute) else (
                f.id if isinstance(f, ast.Name) else '')
            if attr.startswith(ASSERTY_ATTRS_PREFIX) or attr == 'fail':
                return True
    return False


def trivial_asserts(fn_node):
    """(lineno, text) of assertions that cannot fail / compare x to x."""
    out = []
    for node in ast.walk(fn_node):
        if isinstance(node, ast.Assert):
            t = node.test
            if isinstance(t, ast.Constant) and t.value:
                out.append((node.lineno, 'bare assert on truthy constant'))
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute):
            attr = node.func.attr
            args = node.args
            if attr == 'assertTrue' and len(args) >= 1 \
                    and isinstance(args[0], ast.Constant) and args[0].value:
                out.append((node.lineno, 'assertTrue(<truthy constant>)'))
            if attr in ('assertEqual', 'assertIs') and len(args) >= 2 \
                    and ast.dump(args[0]) == ast.dump(args[1]):
                out.append((node.lineno,
                            '%s(X, X) identical operand ASTs' % attr))
    return out


def assert_positions(fn_node):
    """For each assertion, whether every enclosing block up to the method
    is a loop / an if. Returns (n_asserts, all_in_loop, all_in_if)."""
    results = []

    def walk(node, in_loop, in_if):
        for child in ast.iter_child_nodes(node):
            child_loop = in_loop or isinstance(node, (ast.For, ast.While))
            child_if = in_if or isinstance(node, ast.If)
            is_assert = isinstance(child, ast.Assert)
            if isinstance(child, ast.Call):
                f = child.func
                attr = f.attr if isinstance(f, ast.Attribute) else ''
                if attr.startswith(ASSERTY_ATTRS_PREFIX) or attr == 'fail':
                    is_assert = True
            if is_assert:
                results.append((child_loop
                                or isinstance(node, (ast.For, ast.While)),
                                child_if or isinstance(node, ast.If)))
            walk(child, child_loop, child_if)

    walk(fn_node, False, False)
    if not results:
        return (0, False, False)
    return (len(results),
            all(r[0] for r in results),
            all(r[1] for r in results))


def main():
    files = test_files()
    total_methods = 0
    total_classes = 0
    offenders = []          # no assertion reachable
    trivial = []            # trivially-true assertions
    loop_only = []
    cond_only = []
    skips = []
    subtest_uses = 0
    per_file = []

    for path in files:
        rel = os.path.relpath(path, ROOT).replace('\\', '/')
        with open(path, 'r', encoding='utf-8') as f:
            tree = ast.parse(f.read(), filename=rel)

        # module-wide name -> directly-asserts map (functions AND methods)
        direct_map = {}
        call_map = {}
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                direct_map.setdefault(node.name, False)
                if asserts_directly(node):
                    direct_map[node.name] = True
                call_map.setdefault(node.name, set()).update(
                    called_names(node))

        def asserts_via(name, depth=0, seen=None):
            seen = seen or set()
            if name in seen or depth > 3:
                return False
            seen.add(name)
            if direct_map.get(name):
                return True
            return any(asserts_via(c, depth + 1, seen)
                       for c in call_map.get(name, ())
                       if c in direct_map)

        n_methods = 0
        n_classes = 0
        for cls in [n for n in tree.body if isinstance(n, ast.ClassDef)]:
            n_classes += 1
            for dec in cls.decorator_list:
                dn = dec_name(dec)
                if any(s in dn for s in SKIP_NAMES):
                    skips.append('%s:%d class %s @%s'
                                 % (rel, cls.lineno, cls.name, dn))
            for m in cls.body:
                if not isinstance(m, (ast.FunctionDef, ast.AsyncFunctionDef)):
                    continue
                for dec in m.decorator_list:
                    dn = dec_name(dec)
                    if any(s in dn for s in SKIP_NAMES):
                        skips.append('%s:%d %s.%s @%s'
                                     % (rel, m.lineno, cls.name, m.name, dn))
                if not m.name.startswith('test'):
                    continue
                n_methods += 1
                loc = '%s:%d %s.%s' % (rel, m.lineno, cls.name, m.name)
                direct = asserts_directly(m)
                helper = (not direct
                          and any(asserts_via(c) for c in called_names(m)
                                  if c in direct_map))
                if not direct and not helper:
                    offenders.append(loc)
                for lineno, why in trivial_asserts(m):
                    trivial.append('%s:%d %s.%s - %s'
                                   % (rel, lineno, cls.name, m.name, why))
                n_ass, all_loop, all_if = assert_positions(m)
                if n_ass and all_loop:
                    loop_only.append(loc)
                if n_ass and all_if:
                    cond_only.append(loc)
        # skip machinery used anywhere in the module body (raise SkipTest /
        # self.skipTest) - line-level scan via ast
        for node in ast.walk(tree):
            if isinstance(node, ast.Raise):
                exc = node.exc
                name = ''
                if isinstance(exc, ast.Call):
                    exc = exc.func
                if isinstance(exc, ast.Name):
                    name = exc.id
                elif isinstance(exc, ast.Attribute):
                    name = exc.attr
                if name == 'SkipTest':
                    skips.append('%s:%d raise SkipTest' % (rel, node.lineno))
            if isinstance(node, ast.Call) \
                    and isinstance(node.func, ast.Attribute) \
                    and node.func.attr == 'skipTest':
                skips.append('%s:%d self.skipTest(...)' % (rel, node.lineno))
            if isinstance(node, ast.Call) \
                    and isinstance(node.func, ast.Attribute) \
                    and node.func.attr == 'subTest':
                subtest_uses += 1

        total_methods += n_methods
        total_classes += n_classes
        per_file.append((rel, n_classes, n_methods))

    print('== phase A2 test census (static, ast; writes nothing) ==')
    print('test files: %d | test classes: %d | test methods (def test_*): %d'
          % (len(files), total_classes, total_methods))
    print('subTest() call sites: %d' % subtest_uses)
    print('')
    print('-- skip machinery (%d) --' % len(skips))
    for s in skips:
        print('  ' + s)
    print('')
    print('-- test methods with NO reachable assertion, even via module '
          'helpers (%d) --' % len(offenders))
    for o in offenders:
        print('  ' + o)
    print('')
    print('-- trivially-true assertions (%d) --' % len(trivial))
    for t in trivial:
        print('  ' + t)
    print('')
    print('-- methods whose assertions are ALL inside for/while (%d; '
          'judgment needed, an empty iterable asserts nothing) --'
          % len(loop_only))
    for l in loop_only:
        print('  ' + l)
    print('')
    print('-- methods whose assertions are ALL under an if (%d; judgment '
          'needed) --' % len(cond_only))
    for c in cond_only:
        print('  ' + c)
    print('')
    print('-- per file --')
    for rel, nc, nm in per_file:
        print('  %-55s classes %2d  methods %3d' % (rel, nc, nm))
    return 0


if __name__ == '__main__':
    sys.exit(main())
