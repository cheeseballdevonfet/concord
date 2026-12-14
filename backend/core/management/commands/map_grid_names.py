"""s64 RUN-SITE S-2: apply canonical-name -> grid-token mapping pairs
(DRY-RUN by default).

The rate books name their rows in book shorthand; real policies carry the
insurer master's canonical name (or a real plan spelling). Until the two
are bridged every real policy HOLDs at rate resolution - correct, but
nothing is payable. This command applies the declarative pairs in
core/grid_name_maps.py through the audited grid_membership.add_alias
service (one MEMBERSHIP_ALIAS_ADDED row per pair).

DISCIPLINE (mirrors assign_partner_slabs):
  - DRY-RUN unless --apply: prints per pair what WOULD happen (add /
    already-present no-op / LOUD refusal / undecidable-sibling warning)
    and writes nothing;
  - --actor attributes the audit rows to a real user; --note records the
    sign-off reference on every row;
  - refusals are printed and COUNTED, never swallowed; with --apply the
    run ABORTS before writing anything if any pair refuses (a mapping set
    is applied whole or not at all - a half-applied set silently rates
    some policies and holds others);
  - --list prints the in-force tables' entries instead of applying
    anything: how you author the next pairs against what is ACTUALLY
    loaded.

SEAM: applying REAL pairs to the blessed July tables steers real rates -
a gated act (docs/SPRINT_RUN_SITE_PLAN.md section 4). This command is the
mechanism; the sign-off is the permission.

Usage:
  manage.py map_grid_names --product HEALTH --month 2026-07-01 --list
  manage.py map_grid_names --month 2026-07-01 [--product HEALTH] \
      [--apply] [--actor finance] [--note "sign-off ref"]
"""
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core import db_target, grid_membership, grid_name_maps, models


class Command(BaseCommand):
    help = ('s64 RUN-SITE: apply the declared canonical-name -> grid-token '
            'mapping pairs (dry-run unless --apply), or --list what is '
            'loaded.')

    def add_arguments(self, parser):
        parser.add_argument('--month', required=True,
                            help='First-of-month date the mapping applies '
                                 'to, e.g. 2026-07-01 (picks the in-force '
                                 'membership table).')
        parser.add_argument('--product', default='',
                            choices=[''] + list(models.ProductLine.values),
                            help='Limit to one product (default: every '
                                 'product with declared pairs).')
        parser.add_argument('--list', action='store_true',
                            help='Print the in-force tables + entries and '
                                 'exit (authoring aid; writes nothing).')
        parser.add_argument('--apply', action='store_true',
                            help='Write the pairs (default: dry-run, '
                                 'nothing written).')
        parser.add_argument('--actor', default='',
                            help='Username to attribute the audit rows to.')
        parser.add_argument('--note', default='',
                            help='Provenance / sign-off reference recorded '
                                 'on every row.')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        try:
            month = date.fromisoformat(options['month'])
        except ValueError:
            raise CommandError('--month %r is not a date (YYYY-MM-DD).'
                               % options['month'])
        if month.day != 1:
            raise CommandError('--month must be the FIRST day of the month '
                               '(got %s).' % month)

        products = ([options['product']] if options['product']
                    else sorted(grid_name_maps.declared_products()))

        if options['list']:
            listed = [options['product']] if options['product'] else sorted(
                models.ProductLine.values)
            for product in listed:
                for name, eff, rows in grid_membership.list_entries(
                        product, month):
                    self.stdout.write('%s / %s (effective %s) - %d entries'
                                      % (product, name, eff, len(rows)))
                    for source_key, member_value, attrs, alts in rows:
                        suffix = ('  attrs=%s' % attrs) if attrs else ''
                        shown = '/'.join((member_value,) + tuple(alts))
                        if alts:
                            suffix += '  [CANDIDATE SET]'
                        self.stdout.write('    %s -> %s%s'
                                          % (source_key, shown, suffix))
            return

        actor = None
        if options['actor']:
            actor = models.User.objects.filter(
                username=options['actor']).first()
            if actor is None:
                raise CommandError('--actor %r: no such user.'
                                   % options['actor'])

        pairs, skipped = [], []
        for product in products:
            for pair in grid_name_maps.pairs_for(product):
                # A table of a grid type this month does not have (the
                # volume grid's rows) is not a refusal: its pairs wait for
                # that grid, and the rest of the set still applies.
                if ((pair.product, pair.table)
                        in grid_name_maps.OPTIONAL_TABLES
                        and not models.MembershipTable.objects.filter(
                            product=pair.product, name=pair.table,
                            is_archived=False,
                            effective_month__lte=month).exists()):
                    skipped.append(pair)
                    continue
                pairs.append(pair)
        for key in sorted({(p.product, p.table) for p in skipped}):
            self.stdout.write(
                '  skipped  %s / %s: %d pair(s) - no such table is in '
                'force for %s (that grid type is not loaded); nothing to '
                'map yet' % (key[0], key[1],
                             sum(1 for p in skipped
                                 if (p.product, p.table) == key), month))
        if not pairs:
            self.stdout.write(self.style.WARNING(
                'No pairs declared for %s - core/grid_name_maps.py carries '
                'only what tracked sources support; the rest are named TODO '
                'blocks awaiting the finance/ops answers.'
                % (options['product'] or 'any product')))
            # ...but an APPLY still has to answer for the whole database.
            # This early return used to skip the undeclared-alias check
            # entirely, so narrowing scope to a product with no pairs
            # (MOTOR, LIFE) reported success and exit 0 with a client
            # answer live and undeclared - the gate switched off exactly
            # where an operator narrows scope. Found by an independent
            # sweep of this session's own work.
            if options['apply']:
                self._refuse_undeclared()
            return

        mode = 'APPLY' if options['apply'] else 'DRY-RUN'
        self.stdout.write('%s: %d declared pair(s), month %s'
                          % (mode, len(pairs), month))

        # PASS 1 - classify every pair against the DB without writing.
        # A refusal here aborts the apply: the set lands whole or not at all.
        plan, refusals, noops = [], [], []
        for pair in pairs:
            try:
                with transaction.atomic():
                    result = grid_membership.add_alias(
                        pair.product, pair.table, pair.source_key,
                        pair.member_value, as_of=month, actor=actor,
                        note=options['note'][:200],
                        match_attrs=pair.match_attrs,
                        alternatives=pair.alternatives)
                    created = result.created
                    notes = list(result.notes)
                    # Never keep pass-1 writes: this pass only classifies.
                    transaction.set_rollback(True)
            except ValueError as exc:
                refusals.append((pair, str(exc)))
                continue
            if created:
                plan.append((pair, notes))
            else:
                noops.append(pair)

        for pair, why in refusals:
            self.stdout.write(self.style.ERROR(
                '  REFUSED  %s / %s: %s -> %s: %s'
                % (pair.product, pair.table, pair.source_key,
                   pair.member_value, why)))
        for pair in noops:
            self.stdout.write('  already present  %s / %s: %s -> %s'
                              % (pair.product, pair.table, pair.source_key,
                                 pair.member_value))
        for pair, notes in plan:
            self.stdout.write('  would add  %s / %s: %s -> %s%s'
                              % (pair.product, pair.table, pair.source_key,
                                 '/'.join((pair.member_value,)
                                          + tuple(pair.alternatives)),
                                 ('  attrs=%s' % pair.match_attrs)
                                 if pair.match_attrs else ''))
            # The provenance rides the dry-run so the human signing off
            # sees WHY each pair exists without opening the data module.
            self.stdout.write('      why: %s' % pair.provenance)
            for note in notes:
                self.stdout.write(self.style.WARNING('      NOTE %s' % note))

        if refusals:
            summary = ('%d refused, %d would add, %d already present.'
                       % (len(refusals), len(plan), len(noops)))
            if options['apply']:
                raise CommandError(
                    'ABORTED before writing anything: %s A mapping set is '
                    'applied whole or not at all - fix the refusals and '
                    're-run.' % summary)
            self.stdout.write(self.style.ERROR(
                'Dry-run: %s Nothing written.' % summary))
            return

        if not options['apply']:
            self.stdout.write(self.style.SUCCESS(
                'Dry-run: %d would be added, %d already present, 0 refused. '
                'Nothing written.' % (len(plan), len(noops))))
            return

        # PASS 2 - write, in ONE transaction (whole-or-nothing).
        added = 0
        with transaction.atomic():
            for pair, _notes in plan:
                result = grid_membership.add_alias(
                    pair.product, pair.table, pair.source_key,
                    pair.member_value, as_of=month, actor=actor,
                    note=options['note'][:200],
                    match_attrs=pair.match_attrs,
                    alternatives=pair.alternatives)
                for note in result.notes:
                    self.stdout.write(self.style.WARNING(
                        '      NOTE %s' % note))
                if result.created:
                    added += 1
                    self.stdout.write('  added  %s / %s: %s -> %s'
                                      % (pair.product, pair.table,
                                         pair.source_key,
                                         pair.member_value))
        self.stdout.write(self.style.SUCCESS(
            'Applied: %d added (audited), %d already present.'
            % (added, len(noops))))

        self._refuse_undeclared()

    def _refuse_undeclared(self):
        # s106 (ALIAS-DECLARE-1). An apply is the moment this database's
        # aliases are supposed to be brought up to what is DECLARED. If a
        # live alias a human applied has no pair here, this command just
        # silently failed to carry it - and the next book load will drop
        # it. Say so, and exit non-zero: any write already made stands (it
        # was correct), but the operator must not read "Applied: N added"
        # as "every answer is safe". Called only on --apply, so a dry-run
        # or a --list stays a pure read.
        #
        # DELIBERATELY NOT SCOPED to --product/--month. The question is not
        # "did this run carry its own pairs" but "does this database hold
        # an answer that a rollover would lose", and that is a property of
        # the whole database. A HEALTH-only apply failing on an SME alias
        # is surprising, which is why the message names the table.
        undeclared = grid_membership.undeclared_live_aliases(
            grid_membership.declared_signatures(grid_name_maps.PAIRS))
        if undeclared:
            lines = ['  %s @%s  %s -> %s%s'
                     % (t, m, k, v, ('  attrs=%s' % a) if a else '')
                     for t, m, k, v, a in undeclared]
            raise CommandError(
                '%d live alias(es) that a human applied are NOT declared in '
                'core/grid_name_maps.py PAIRS. This command replays only '
                'what is declared, so the next book load drops these and '
                'nothing restores them:\n%s\n'
                'Add each to PAIRS with the client answer or act it '
                'encodes, then re-run. (Gate: manage.py '
                'check_alias_declarations.)'
                % (len(undeclared), '\n'.join(lines)))
