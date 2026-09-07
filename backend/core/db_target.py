"""WHICH DATABASE AM I ABOUT TO WRITE TO (PAY-8 / AUD-P6-002).

The s95 near-miss was not a bug in any command - every guard those commands
carry worked. It was that nothing SAID which database the guards were
guarding. An empty `DATABASE_URL` resolved to the LOCAL sqlite file, a command
aimed at the hosted instance ran against the developer's own book, and 96 real
June policies came within one confirmation of deletion.

settings.py now REFUSES a present-but-empty DATABASE_URL outright. This module
is the other half: every destructive command prints its target FIRST, in one
wording, before it does anything - so the operator reads the answer instead of
inferring it from which shell they happen to be in.

Read-only: it describes the configured connection and writes nothing.
"""
from django.conf import settings

LOCAL_SQLITE = 'LOCAL sqlite file'
REMOTE = 'REMOTE database'


def describe(alias='default'):
    """{engine, name, host, port, user, kind} for a database alias. `kind` is
    the one-word answer to "is this my own box or a real instance"."""
    cfg = settings.DATABASES[alias]
    engine = (cfg.get('ENGINE') or '').rsplit('.', 1)[-1]
    host = cfg.get('HOST') or ''
    return {
        'engine': engine,
        'name': str(cfg.get('NAME') or ''),
        'host': host,
        'port': str(cfg.get('PORT') or ''),
        'user': cfg.get('USER') or '',
        'kind': LOCAL_SQLITE if engine == 'sqlite3' and not host else REMOTE,
    }


def banner(alias='default'):
    """The target block, as lines. ENGINE / NAME / HOST are named separately
    because each has been the surprising one at least once: the engine when a
    remote command fell back to sqlite, the name when two sqlite files existed,
    the host when two Postgres instances did."""
    t = describe(alias)
    return [
        '--- DATABASE TARGET ---------------------------------------------',
        '  ENGINE : %s' % t['engine'],
        '  NAME   : %s' % t['name'],
        '  HOST   : %s' % (t['host'] or '(none - local file)'),
        '  PORT   : %s' % (t['port'] or '(default)'),
        '  USER   : %s' % (t['user'] or '(none)'),
        '  THIS IS THE %s' % t['kind'],
        '-----------------------------------------------------------------',
    ]


def print_banner(write, alias='default'):
    """Print the target block through `write` (a management command's
    self.stdout.write, or plain print). Called BEFORE any destructive work,
    including before a dry-run - a dry-run against the wrong database still
    tells the operator the wrong thing about their data."""
    for line in banner(alias):
        write(line)


# ---------------------------------------------------------------------------
# WHO MUST PRINT THE BANNER (AUD-P6-006, s107 follow-on 51)
# ---------------------------------------------------------------------------
# "Every destructive command prints ENGINE / NAME / HOST before it acts" was
# stated in the U-04 row and in the PAY-8 record, and was not true: FOUR of
# twenty-five management commands printed it, and the production run site was
# not one of them.
#
# The classification is DECLARED rather than sniffed, because a static
# "does it write" scan gets it wrong here - most of these mutate through a
# SERVICE (run_calc_cycle writes nothing itself and calls calc_runs.run_cycle;
# grid_activate calls grid_loader.activate_version), so a grep for .save() /
# .objects.create() reports them as read-only. Both lists live here, in the
# module that owns the banner, and backend/core/tests_db_target.py enforces
# three things every turn: every command is in exactly one list, no command
# is in neither (a new one cannot arrive unclassified), and every WRITING
# command's source actually calls print_banner.
#
# READ-ONLY means it never mutates a row. Writing a FILE does not count -
# unresolved_export produces an .xlsx and touches no row.
READ_ONLY_COMMANDS = (
    'check_alias_declarations',
    'grid_dryrun_lint',
    'unresolved_export',
    'zero_sweep',
)
