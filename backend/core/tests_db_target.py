"""AUD-P6-006: every destructive command says WHICH database first.

THE CLAIM THAT WAS NOT TRUE. U-04 and the PAY-8 record both state "every
destructive command prints its ENGINE / NAME / HOST before it acts".
Measured s107 follow-on 51: FOUR of twenty-five management commands printed
it. The production RUN SITE (run_calc_cycle) did not. Neither did the
DRAFT -> ACTIVE blessing act, the ingest that creates a batch, the account
bootstrap, or any seeder.

WHY THE BANNER EXISTS, from db_target.banner's own docstring: ENGINE, NAME
and HOST are named separately because each has been the surprising one at
least once - the engine when a remote command fell back to sqlite, the name
when two sqlite files existed, the host when two Postgres instances did.

WHY THE LIST IS DECLARED RATHER THAN SNIFFED. Most of these mutate through
a SERVICE, so a scan for `.save()` / `.objects.create()` reports them as
read-only: run_calc_cycle writes nothing itself and calls
calc_runs.run_cycle; grid_activate calls grid_loader.activate_version. A
detector that gets the production run site wrong is worse than a list.
"""
import ast
import os
import re

from django.test import SimpleTestCase

from core import db_target

COMMANDS_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                            'management', 'commands')


def command_names():
    return sorted(f[:-3] for f in os.listdir(COMMANDS_DIR)
                  if f.endswith('.py') and f != '__init__.py')


def source_of(name):
    with open(os.path.join(COMMANDS_DIR, name + '.py'),
              encoding='utf-8', errors='replace') as fh:
        return fh.read()


class BannerCoverageTests(SimpleTestCase):

    def test_the_read_only_list_names_only_real_commands(self):
        """A declaration for a command that no longer exists is an
        exemption nobody can see - it reads as a decision and covers
        nothing. (Written this way deliberately: the first draft of this
        test asserted `names - read_only - {n for n in names if n not in
        read_only}` was empty, which is empty by construction whatever the
        code does. That is AUD-A2-004's class, closed two commits ago, and
        it went straight back in here.)"""
        names = command_names()
        self.assertGreaterEqual(len(names), 20, names)
        read_only = set(db_target.READ_ONLY_COMMANDS)
        self.assertTrue(read_only, 'the list must not be empty')
        stray = sorted(read_only - set(names))
        self.assertEqual(
            stray, [],
            'db_target.READ_ONLY_COMMANDS names commands that do not exist: '
            '%s' % ', '.join(stray))
        # The partition is real: read-only plus banner-printing must be
        # EVERY command, with no overlap and nothing left over.
        printing = {n for n in names if 'db_target.print_banner' in source_of(n)}
        self.assertEqual(read_only & printing, set())
        self.assertEqual(sorted(read_only | printing), names)

    def test_every_writing_command_prints_the_banner(self):
        read_only = set(db_target.READ_ONLY_COMMANDS)
        missing = []
        for name in command_names():
            if name in read_only:
                continue
            if 'db_target.print_banner' not in source_of(name):
                missing.append(name)
        self.assertEqual(
            missing, [],
            'these commands mutate the database and never say WHICH one: '
            '%s. Add db_target.print_banner(self.stdout.write) as the first '
            'statement of handle() - before the dry-run branch too, because '
            'a dry run against the wrong database still tells the operator '
            'the wrong thing about their data. If a command really writes '
            'no row, add it to db_target.READ_ONLY_COMMANDS with the '
            'reason.' % ', '.join(missing))

    def test_a_read_only_command_does_not_print_it(self):
        """The other direction. A banner on a read-only command trains the
        operator to scroll past the one that matters."""
        for name in db_target.READ_ONLY_COMMANDS:
            self.assertNotIn(
                'db_target.print_banner', source_of(name),
                '%s is declared read-only but prints the target banner - '
                'one of the two is wrong' % name)

    def test_the_banner_is_the_first_thing_handle_does(self):
        """Printing it AFTER the work has started is not a warning, it is a
        receipt. It must precede every branch, including the dry-run one."""
        read_only = set(db_target.READ_ONLY_COMMANDS)
        late = []
        for name in command_names():
            if name in read_only:
                continue
            tree = ast.parse(source_of(name))
            for node in ast.walk(tree):
                if not isinstance(node, ast.FunctionDef) or node.name != 'handle':
                    continue
                body = list(node.body)
                if (body and isinstance(body[0], ast.Expr)
                        and isinstance(body[0].value, ast.Constant)
                        and isinstance(body[0].value.value, str)):
                    body = body[1:]          # its docstring
                if not body:
                    continue
                first = body[0]
                text = ast.dump(first)
                if 'print_banner' not in text:
                    late.append('%s (first statement is %s)'
                                % (name, type(first).__name__))
        self.assertEqual(
            late, [],
            'the target banner must be the FIRST statement of handle(), '
            'before any branch: %s' % '; '.join(late))

    def test_the_banner_names_engine_name_and_host_separately(self):
        """Each has been the surprising one at least once, so a single
        summary line would lose the exact thing this is for."""
        lines = db_target.banner()
        text = '\n'.join(lines)
        for field in ('ENGINE', 'NAME', 'HOST', 'PORT', 'USER'):
            self.assertIn(field, text, field)
        self.assertTrue(
            any(re.search(r'THIS IS THE .+', line) for line in lines),
            'the banner must end with the one-word verdict on which kind of '
            'database this is')

    def test_the_production_run_site_is_covered(self):
        """Named on its own because it is the one that moves money: an
        --apply run of run_calc_cycle recomputes a whole cycle."""
        src = source_of('run_calc_cycle')
        self.assertIn('db_target.print_banner', src)
        self.assertIn('--apply', src)
