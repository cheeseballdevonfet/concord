"""SEAM (a) IMPORT PINS - the ONE shared checker (AUD-A2-003 / AUD-A2-006).

THE DEFECT THIS REPLACES. Fifteen tests across thirteen files asserted
seam-(a) independence as `assertNotIn('engine', vars(some_module))`. That is
a check on MODULE-LEVEL NAME BINDING, and by Python's import semantics it
catches exactly ONE spelling - `from core import engine`, which happens to
be the one the SANCTIONED importer (calc_runs) uses. Every idiomatic
alternative genuinely loads engine.py and leaves the pin green:

    from core.engine import record_commission   # binds 'record_commission'
    import core.engine                          # binds 'core'
    import core.engine as eng                   # binds 'eng'
    from .engine import record_commission       # binds the name imported
    def f(): from core import engine            # binds nothing at module level

So the property these tests exist to enforce - that a downstream service
computes no money because it cannot even reach the engine - was not
machine-enforced anywhere except `tests_grid_proof`, which had already
written the strong form by hand.

THE FORM USED HERE. Walk the module's AST and look at every `import` and
`from ... import` statement, at ANY depth, so a function-local import is
caught too. Prose in docstrings does not count; a name bound at runtime
cannot hide, because the source is what is read.

The old name-binding assertion is KEPT alongside the new one. It is weaker
but not worthless - it catches an engine bound onto the module by something
other than an import statement, which the AST cannot see - and dropping
assertions to add better ones is how coverage quietly shrinks.
"""
import ast

from django.test import SimpleTestCase

ENGINE_LEAF = 'engine'


def _reaches_engine(dotted):
    """Does this dotted module path name core.engine itself?

    Compared SEGMENT-WISE, never as a substring: `core.engine` and a bare
    relative `engine` are hits; `rate_resolver`, `engine_config` and
    `motor_basis` are not.
    """
    return ENGINE_LEAF in [part for part in (dotted or '').split('.') if part]


def engine_imports_in_source(source, label='<source>'):
    """Every import statement in `source` that reaches core.engine, as
    readable strings. Empty list = the seam holds for this file."""
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:                       # pragma: no cover
        return ['%s does not parse: %s' % (label, exc)]
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if _reaches_engine(alias.name):
                    found.append('line %d: import %s'
                                 % (node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom):
            module = node.module or ''
            for alias in node.names:
                # BOTH halves: `from core.engine import X` names it in the
                # module, `from core import engine` names it in the alias.
                if _reaches_engine(module) or _reaches_engine(alias.name):
                    found.append('line %d: from %s%s import %s'
                                 % (node.lineno, '.' * node.level, module,
                                    alias.name))
    return found


def engine_imports(module):
    """The same, for an imported module object."""
    path = getattr(module, '__file__', None)
    if not path:
        return ['%r has no source file to read - the seam cannot be checked'
                % getattr(module, '__name__', module)]
    with open(path, encoding='utf-8', errors='replace') as fh:
        return engine_imports_in_source(fh.read(), path)


def assert_no_engine_import(test, *modules):
    """Seam (a): none of `modules` may import the engine, in ANY spelling.

    Call from the module's own `test_..._does_not_import_engine`.
    """
    for module in modules:
        name = getattr(module, '__name__', repr(module))
        found = engine_imports(module)
        test.assertEqual(
            found, [],
            'SEAM (a): %s imports the commission engine - %s. A downstream '
            'service must not be able to reach engine.py at all; the only '
            'sanctioned importer is calc_runs, the production run site.'
            % (name, '; '.join(found)))
        # The older, weaker pin, kept: it catches an engine attached to the
        # module by something that is not an import statement.
        test.assertNotIn(ENGINE_LEAF, vars(module), name)


class EngineImportCheckerTests(SimpleTestCase):
    """The checker's own proof. A seam pin that cannot fail is worse than
    no pin, because it reads as cover."""

    EVASIONS = (
        'from core import engine',
        'from core.engine import record_commission',
        'import core.engine',
        'import core.engine as eng',
        'from .engine import record_commission',
        'from core.engine import calculate_for_policy, record_commission',
        'def compute(p):\n    from core import engine\n    return engine\n',
        'class C:\n    def go(self):\n        import core.engine\n',
        'try:\n    from core import engine\nexcept ImportError:\n    engine = None\n',
    )

    INNOCENT = (
        'from core import models',
        'from core import rate_resolver',
        'from core.rate_resolver import resolve_rate',
        'import core.recon',
        'from core import engine_free_helper',
        '"""A docstring that mentions core.engine and imports nothing."""',
        '# from core import engine  (a comment, not an import)',
    )

    def test_every_spelling_the_old_pin_missed_is_caught(self):
        for src in self.EVASIONS:
            self.assertTrue(engine_imports_in_source(src),
                            'not caught: %r' % src)

    def test_innocent_sources_are_not_flagged(self):
        for src in self.INNOCENT:
            self.assertEqual(engine_imports_in_source(src), [],
                             'false positive on: %r' % src)

    def test_the_sanctioned_importer_IS_flagged(self):
        """The anti-vacuity control. calc_runs is ALLOWED to import the
        engine - it is the production run site - so it is the one module
        the checker must light up on. A checker that finds nothing
        anywhere is indistinguishable from one that looks at nothing."""
        from core import calc_runs
        self.assertTrue(engine_imports(calc_runs),
                        'the checker found no engine import in calc_runs, '
                        'which imports it by design - the checker is blind')

    # The subset that binds NO module-level name called 'engine' - i.e.
    # the ones the old pin sailed straight past. The two `from core
    # import engine` spellings above (plain, and inside a try) DO bind
    # it, which is exactly why that one spelling was the only one the
    # old pin ever caught.
    MISSED_BY_THE_OLD_PIN = (
        'from core.engine import record_commission',
        'import core.engine',
        'import core.engine as eng',
        'from core.engine import calculate_for_policy, record_commission',
        'def compute(p):\n    from core import engine\n    return engine\n',
        'class C:\n    def go(self):\n        import core.engine\n',
    )

    def test_the_old_name_binding_pin_would_have_missed_them(self):
        """Why this module exists, stated as a test rather than as
        prose. Each source below genuinely loads engine.py and binds no
        module-level name called 'engine', so the old
        `assertNotIn('engine', vars(mod))` passed on every one of them -
        while the AST checker catches all six."""
        import types
        for src in self.MISSED_BY_THE_OLD_PIN:
            module = types.ModuleType('probe')
            exec(compile(src, 'probe', 'exec'), module.__dict__)
            self.assertFalse(
                ENGINE_LEAF in vars(module),
                'this spelling binds a module-level engine after all, '
                'so the old pin did catch it: %r' % src)
            self.assertTrue(
                engine_imports_in_source(src),
                'and the new checker must catch it: %r' % src)
