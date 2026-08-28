"""s106 GATE (ALIAS-DECLARE-1): every applied client answer must be
DECLARED, not just applied.

THE FAILURE THIS CATCHES, MEASURED. Membership entries reach a table two
ways: the book load creates them, or a human applies one as a one-off
audited act to encode an answer the client gave. The documented per-month
re-run, `manage.py map_grid_names`, replays ONLY what
`core/grid_name_maps.py` PAIRS declares. An alias applied but never
declared therefore exists solely as audit history, and the next month's
book load drops it for good.

On 2026-08-28 the live database held NINE such entries, and every one was
a decision Pooja had already given us in writing - D-15 (Fire
Preferred/Referred), D-16 (Tata AIG GMC), D-18 (Care Health and IndusInd
are Cat A) and D-37 (group PA takes the GMC/GPA/GTLI row). Measured on a
sandbox copy by `docs/probes/s106/book_load_loss_probe.py`: after a next
month book load plus the per-month table create the operator actually
performs, all nine were gone, `map_grid_names` did not restore them, and
Rs 45,162.46 of equivalent SME business stopped pricing. Nothing pays a
wrong number - the records HOLD, which is the safe failure - but a
paid-for client answer leaves the platform silently, and the most likely
way anyone notices is by re-asking a question that was already answered.

WHY A GATE AND NOT A HABIT. The nine were applied across three separate
sessions by three separate scripts, each of which recorded the answer
faithfully in its own audit row. Nobody was careless; there was simply
nothing that compared the two lists. `scripts/ask_check.py` scores an
outbound draft against the client's recorded words - this scores our own
database against our own declarations.

EXIT CODES
    0 = every live applied alias is declared.
    1 = at least one is not (each named, with the table and month).
    2 = nothing to check: the database holds no applied aliases at all, so
        a pass would be vacuous. Reported as a distinct state rather than
        a green, because "0 undeclared out of 0" is not evidence.

Run:
    .venv\\Scripts\\python backend\\manage.py check_alias_declarations
"""
from django.core.management.base import BaseCommand

from core import grid_membership, grid_name_maps, models


class Command(BaseCommand):
    help = ('Fail if any alias a human applied is live but not declared in '
            'grid_name_maps.PAIRS (it would not survive a book load).')

    def add_arguments(self, parser):
        parser.add_argument(
            '--quiet', action='store_true',
            help='Print only failures (for use inside another gate).')

    def handle(self, *args, **options):
        quiet = options['quiet']
        applied = (models.AuditLog.objects
                   .filter(action=grid_membership.ALIAS_AUDIT_ACTION)
                   .count())
        if not applied:
            self.stdout.write(self.style.WARNING(
                'check_alias_declarations: no MEMBERSHIP_ALIAS_ADDED rows '
                'in this database - nothing to check. Refusing to report a '
                'pass, because 0 undeclared out of 0 proves nothing.'))
            return self._exit(2)

        undeclared = grid_membership.undeclared_live_aliases(
            grid_membership.declared_signatures(grid_name_maps.PAIRS))
        if not undeclared:
            if not quiet:
                self.stdout.write(self.style.SUCCESS(
                    'check_alias_declarations: %d applied alias act(s), '
                    'every live one declared in grid_name_maps.PAIRS - a '
                    'book load would restore all of them.' % applied))
            return self._exit(0)

        self.stdout.write(self.style.ERROR(
            'check_alias_declarations: %d LIVE alias(es) applied by a human '
            'are NOT declared in core/grid_name_maps.PAIRS. The next book '
            'load drops them and map_grid_names will NOT bring them back:'
            % len(undeclared)))
        for table, month, source_key, member_value, attrs in undeclared:
            self.stdout.write(
                '  %-24s %-12s %-46s -> %s%s'
                % (table, month, source_key[:46], member_value,
                   ('  attrs=%s' % attrs) if attrs else ''))
        self.stdout.write(
            'FIX: add each one to grid_name_maps.PAIRS with its provenance '
            '(which client answer or act it encodes), then re-run. Declaring '
            'it is what makes the answer survive the next month.')
        return self._exit(1)

    def _exit(self, code):
        # CommandError would print a traceback-ish "CommandError:" line for
        # what is a normal gate verdict; SystemExit carries the code cleanly
        # to both a shell and subprocess.run.
        raise SystemExit(code)
