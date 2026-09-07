"""grid_load_books - load the REAL referral-grid books as DRAFT D2
versions (BLESS step 4d; seam (c) - run ONLY under an explicit session
sign-off; see correspondence/BLESS-signoff-ANSWER-LOG.md).

parse (md5-pinned) -> lint -> persist_draft per primary block, under the
BLESSED DISPLAYED rate representation (OQ-15(d)): each cell stores its
own format's rendering, audited per cell. Slab mapping + effective month
come from the specs (70% -> TYPE_1, 85% -> TYPE_2, 2026-07-01), never
typed free-hand. DRAFT ONLY - activation is the separate explicit act
(`manage.py grid_activate`). Refuses ANY blocking finding; skips a
(product, slab, month) key that already has a non-archived version
(re-run safe, never a silent duplicate draft).

Run: .venv\\Scripts\\python backend\\manage.py grid_load_books
"""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from core import db_target, grid_loader, grid_parse_specs, models


def blocking_version_for(product, slab, effective_month):
    """The version that BLOCKS a load of (product, slab, month), or None.

    The loader skips any key holding a non-ARCHIVED version (DRAFT or
    ACTIVE) - re-run safe, never a silent duplicate draft. This is the
    SINGLE SOURCE of that existence check (the command below and the
    HOSTED-REAL pin test import it): a hosted DB whose synthetic July
    versions are still ACTIVE therefore blocks the real book load until
    an EXPLICIT archive act (retire_dev_fixtures) frees the key."""
    return (models.RateGridVersion.objects
            .filter(product=product, partner_slab=slab,
                    effective_month=effective_month)
            .exclude(status=models.GridVersionStatus.ARCHIVED)
            .first())


class Command(BaseCommand):
    help = ('Load the md5-pinned real grid books as DRAFT D2 versions '
            '(seam (c) - session sign-off required). DRAFT only.')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        root = Path(settings.BASE_DIR).parent
        loaded, skipped = [], []
        for spec in grid_parse_specs.REAL_BOOKS:
            # The load provenance rides the SPEC, never a literal in this
            # command: a second book (the May-June entries, s104) loaded
            # through the same code path must not inherit the July BLESS's
            # date and sign-off reference. Checked BEFORE the file is
            # touched - it is a property of the spec, and a spec that
            # cannot say which act loads it has no business opening a rate
            # book. A missing load_ref is refused rather than defaulted:
            # a stored source_ref naming the wrong act is unauditable.
            if not spec.get('load_ref'):
                raise CommandError(
                    'spec %r carries no load_ref - every stored grid '
                    'version names the ACT that loaded it; add one rather '
                    'than inheriting another act\'s provenance'
                    % spec['label'])
            path = root / spec['path_rel']
            if not path.exists():
                raise CommandError('book not found: %s' % path)
            try:
                slab = models.PartnerSlab.objects.get(
                    code=spec['slab_code'])
            except models.PartnerSlab.DoesNotExist:
                raise CommandError(
                    'PartnerSlab %r not seeded - run seed_partner_slabs '
                    'first (the finance-1.1 slab definitions)'
                    % spec['slab_code'])
            month = spec['effective_month']
            book = grid_loader.parse_book(str(path), spec)
            if book.findings:
                blocking = [f for f in book.findings
                            if f.severity == grid_loader.SEV_BLOCKING]
                if blocking:
                    raise CommandError(
                        'BLOCKING book finding(s) for %s: %s - nothing '
                        'persisted' % (spec['label'],
                                       sorted({f.code for f in blocking})))
            by_id = {b['block_id']: b for b in spec['blocks']}
            for block in book.blocks:
                if not block.parsed:
                    continue
                spec_block = by_id[block.block_id]
                grid_loader.lint_parsed_block(block, spec_block)
                if block.blocking:
                    raise CommandError(
                        'BLOCKING finding(s) in %s/%s: %s - nothing '
                        'further persisted'
                        % (spec['label'], block.block_id,
                           sorted({f.code for f in block.blocking})))
                existing = blocking_version_for(block.product, slab, month)
                if existing is not None:
                    skipped.append('%s/%s@%s -> version %s already %s'
                                   % (block.product, slab.code, month,
                                      existing.pk, existing.status))
                    continue
                version = grid_loader.persist_draft(
                    block, spec_block, slab, month,
                    source_ref=('%s: %s md5=%s block=%s repr=DISPLAYED'
                                % (spec['load_ref'], spec['label'],
                                   spec['md5'], block.block_id)),
                    rate_repr=grid_loader.RATE_REPR_DISPLAYED)
                loaded.append('%s/%s@%s -> DRAFT version %s (%d cells)'
                              % (block.product, slab.code, month,
                                 version.pk, version.cells.count()))
        for line in loaded:
            self.stdout.write(self.style.SUCCESS('LOADED  ' + line))
        for line in skipped:
            self.stdout.write(self.style.WARNING('SKIPPED ' + line))
        self.stdout.write(self.style.SUCCESS(
            'grid_load_books: %d DRAFT versions persisted, %d keys '
            'skipped (already present). NOTHING activated.'
            % (len(loaded), len(skipped))))
