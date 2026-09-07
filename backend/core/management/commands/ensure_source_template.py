"""s71 LAUNCH-BLOCKERS slice D: put a TRACKED inbound column layout into this
database (DRY-RUN by default).

The layout that parses the client's closure export existed only as a row of
the developer's local sqlite. The hosted instance had no way to acquire it:
the API is read-only, /admin/ is unreachable there (bootstrap_users never sets
is_staff), and there was no command. This is that command.

DISCIPLINE (mirrors map_grid_names / assign_partner_slabs):
  - DRY-RUN unless --apply: prints exactly what WOULD happen and writes
    nothing;
  - create-by-name, then ADDITIVE key merge - a key an operator added by hand
    is never removed;
  - a CHANGED existing key REFUSES unless --update-map is passed, and prints
    before -> after for every one of them. This is the whole point of the
    command: a template quietly re-pointed at the wrong column mis-prices an
    entire book, and nothing downstream would look wrong;
  - every write is audited (source_template_created /
    source_template_map_updated);
  - --actor attributes the audit row to a real user; --note records the
    sign-off reference.

The map is DATA about a FILE FORMAT - it is not a rate, and it computes no
money (seam (a) untouched). Applying it to a real database is a seam-(c) act
and belongs in the runbook.

Usage:
  manage.py ensure_source_template --list
  manage.py ensure_source_template [--template NAME] [--apply]
      [--update-map] [--actor pooja] [--note "sign-off ref"]
"""
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core import db_target, models, source_templates


class Command(BaseCommand):
    help = ('s71: ensure a TRACKED inbound source template exists in this '
            'database (dry-run unless --apply).')

    def add_arguments(self, parser):
        parser.add_argument(
            '--template', default=source_templates.HYBRID_TEMPLATE_NAME,
            help='Which tracked template to ensure (default: the client '
                 'closure export). --list prints them all.')
        parser.add_argument('--list', action='store_true',
                            help='Print the tracked templates and exit '
                                 '(writes nothing).')
        parser.add_argument('--apply', action='store_true',
                            help='Write it (default: dry-run, nothing '
                                 'written).')
        parser.add_argument(
            '--update-map', action='store_true',
            help='Also apply CHANGED keys on an existing row. Without this a '
                 'change REFUSES - a silent re-point mis-prices a whole book.')
        parser.add_argument('--actor', default='',
                            help='Username to attribute the audit row to.')
        parser.add_argument('--note', default='',
                            help='Provenance / sign-off reference recorded on '
                                 'the audit row.')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        if options['list']:
            for name in source_templates.names():
                spec = source_templates.TRACKED[name]
                self.stdout.write('%s  (sheet %r, header row %d, %d columns)'
                                  % (name, spec['sheet_name'],
                                     spec['header_row_index'] + 1,
                                     len(spec['column_map'])))
                for key, label in spec['column_map'].items():
                    self.stdout.write('    %-20s -> %r' % (key, label))
            return

        spec = source_templates.spec_for(options['template'])
        if spec is not None and spec['source'] not in models.PolicySource.values:
            # source_templates.py is deliberately import-free DATA, so it
            # spells the source as a string. That string is checked HERE
            # against the single source (models.PolicySource): Django does not
            # validate choices on save, so a typo would write a value outside
            # the vocabulary and silently defeat every source= filtered query.
            raise CommandError(
                'Tracked template %r declares source %r, which is not a '
                'PolicySource member (%s). Fix core/source_templates.py.'
                % (spec['name'], spec['source'],
                   ', '.join(models.PolicySource.values)))
        if spec is None:
            raise CommandError(
                '--template %r is not tracked. Known: %s. A layout is added '
                'to core/source_templates.py WITH its provenance, never '
                'invented here.'
                % (options['template'], ', '.join(source_templates.names())))

        actor = None
        if options['actor']:
            actor = models.User.objects.filter(
                username=options['actor']).first()
            if actor is None:
                raise CommandError('--actor %r: no such user.'
                                   % options['actor'])
        note = options['note'][:200]

        mode = 'APPLY' if options['apply'] else 'DRY-RUN'
        self.stdout.write('%s: template %r' % (mode, spec['name']))

        existing = models.SourceTemplate.objects.filter(
            name=spec['name']).first()

        if existing is None:
            self._create(spec, actor, note, options['apply'])
            return

        # Classify every tracked key against what is stored.
        added, changed = {}, {}
        for key, label in spec['column_map'].items():
            current = existing.column_map.get(key)
            if current is None:
                added[key] = label
            elif current != label:
                changed[key] = (current, label)

        # THE OTHER FOUR FIELDS decide whether the template is USABLE AT ALL,
        # and comparing only the column map would let this command say "no
        # change" over a row that reads the wrong header row, the wrong sheet
        # or is switched off and therefore absent from the upload picker.
        # They are treated exactly like a changed key: reported, and REFUSED
        # without --update-map.
        settings_diff = {}
        for field, want in (('sheet_name', spec['sheet_name']),
                            ('header_row_index', spec['header_row_index']),
                            ('source', spec['source']),
                            # AUD-E1-004: which way round this layout writes
                            # D/M/Y dates. It belongs here and not in the
                            # column map because it is a property of the
                            # FILE, not of a column - and like the others, a
                            # change to it is refused without --update-map.
                            ('date_format', spec.get('date_format', '')),
                            ('is_active', True)):
            have = getattr(existing, field)
            if have != want:
                settings_diff[field] = (have, want)

        # Keys an operator added by hand. NEVER removed - only stated, so the
        # "matches" claim below is about a row we have actually looked at.
        extra = sorted(set(existing.column_map) - set(spec['column_map']))

        for key, (before, after) in sorted(changed.items()):
            self.stdout.write(self.style.ERROR(
                '  CHANGED  %-20s %r -> %r' % (key, before, after)))
        for field, (before, after) in sorted(settings_diff.items()):
            self.stdout.write(self.style.ERROR(
                '  CHANGED  %-20s %r -> %r' % (field, before, after)))
        for key, label in added.items():
            self.stdout.write('  would add  %-20s -> %r' % (key, label))
        for key in extra:
            self.stdout.write(
                '  kept (not tracked)  %-20s -> %r'
                % (key, existing.column_map[key]))

        blocking = len(changed) + len(settings_diff)
        if blocking and not options['update_map']:
            summary = ('%d changed key(s), %d changed setting(s), %d would be '
                       'added.' % (len(changed), len(settings_diff),
                                   len(added)))
            if options['apply']:
                raise CommandError(
                    'REFUSED, nothing written: %s A template quietly '
                    'pointing at a different column mis-prices a whole book. '
                    'Re-derive the map from the REAL file, then re-run with '
                    '--update-map.' % summary)
            self.stdout.write(self.style.ERROR(
                'Dry-run: %s Re-run with --update-map to apply the changes. '
                'Nothing written.' % summary))
            return

        if not added and not blocking:
            # THE PROOF the tracked copy is faithful to the row that actually
            # parsed the client's file: applying it changes nothing. The claim
            # covers the pairs AND the four settings; any extra operator key
            # is listed above rather than folded into "matches".
            extra_note = ''
            if extra:
                extra_note = '; %d extra operator key(s) kept' % len(extra)
            self.stdout.write(self.style.SUCCESS(
                'no change - the stored row matches the tracked one '
                '(%d columns, sheet/header/source/active all equal)%s. '
                'Nothing written.'
                % (len(spec['column_map']), extra_note)))
            return

        if not options['apply']:
            self.stdout.write(self.style.SUCCESS(
                'Dry-run: %d would be added, %d key(s) + %d setting(s) would '
                'be changed. Nothing written.'
                % (len(added), len(changed), len(settings_diff))))
            return

        self._merge(existing, added, changed, settings_diff, actor, note)

    # -- writes ----------------------------------------------------------

    def _create(self, spec, actor, note, apply_it):
        self.stdout.write('  would create  %r with %d columns'
                          % (spec['name'], len(spec['column_map'])))
        if not apply_it:
            self.stdout.write(self.style.SUCCESS(
                'Dry-run: 1 would be created. Nothing written.'))
            return
        with transaction.atomic():
            tmpl = models.SourceTemplate.objects.create(
                name=spec['name'], source=spec['source'],
                sheet_name=spec['sheet_name'],
                header_row_index=spec['header_row_index'],
                date_format=spec.get('date_format', ''),
                column_map=dict(spec['column_map']), is_active=True)
            models.AuditLog.objects.create(
                actor=actor, action='source_template_created',
                entity_type='SourceTemplate', entity_id=str(tmpl.pk),
                before_values=None,
                after_values={'name': tmpl.name, 'source': tmpl.source,
                              'sheet_name': tmpl.sheet_name,
                              'header_row_index': tmpl.header_row_index,
                              'date_format': tmpl.date_format,
                              'column_map': dict(tmpl.column_map),
                              'note': note})
        self.stdout.write(self.style.SUCCESS(
            'Created %r (%d columns), audited.'
            % (tmpl.name, len(tmpl.column_map))))

    def _merge(self, existing, added, changed, settings_diff, actor, note):
        before_map = dict(existing.column_map)
        before_settings = {f: getattr(existing, f) for f in settings_diff}
        merged = dict(existing.column_map)
        merged.update(added)
        for key, (_before, after) in changed.items():
            merged[key] = after
        fields = ['column_map']
        for field, (_before, after) in settings_diff.items():
            setattr(existing, field, after)
            fields.append(field)
        with transaction.atomic():
            existing.column_map = merged
            existing.save(update_fields=fields)
            models.AuditLog.objects.create(
                actor=actor, action='source_template_map_updated',
                entity_type='SourceTemplate', entity_id=str(existing.pk),
                before_values={'column_map': before_map,
                               'settings': before_settings},
                after_values={'column_map': merged,
                              'added': dict(added),
                              'changed': {k: [b, a] for k, (b, a)
                                          in changed.items()},
                              'settings_changed': {k: [b, a] for k, (b, a)
                                                   in settings_diff.items()},
                              'note': note})
        self.stdout.write(self.style.SUCCESS(
            'Updated %r: %d added, %d key(s) + %d setting(s) changed, audited.'
            % (existing.name, len(added), len(changed), len(settings_diff))))
