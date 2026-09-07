"""s63 partner-load S-3: bulk effective-dated slab assignment for the
partners a COMMITTED vendor-sync batch created/matched (DRY-RUN by default).

Assigns each such partner the slab whose CODE EQUALS the partner's
partner_type - the finance-pinned mapping (Regular = TYPE_1 = 70% slab;
SAAS = TYPE_2 = 85% slab; s24, restated in the BLESS sign-off package for
signature). The command NEVER crosses types and NEVER re-derives the
mapping: --partner-type selects WHICH population this invocation assigns,
so the seam-(c) sign-off's Regular/SAAS SPLIT is honoured operationally -
the SAAS run happens ONLY under its explicit sign-off line (OQ-11
residual); without it SAAS partners stay slab-UNASSIGNED and their
policies HOLD at rate-resolution STEP 0, the safe failure. Nothing is
guessed.

Per-partner skips are LOUD: a partner that already has ANY active
assignment rows is left untouched (moving a partner is a deliberate
per-partner act, never a bulk side effect). Writes go through
partner_slabs.assign_slab - every assignment lands as an audited
PARTNER_SLAB_ASSIGNED AuditLog row. Slab assignment is Finance/Admin
(partners.SLAB_ASSIGN_ROLES) at the API; this command is the operator bulk
path - pass --actor to attribute the audit rows to the acting user.

Usage:
  manage.py assign_partner_slabs --batch 7 --partner-type TYPE_1 \
      --effective-month 2026-07-01 [--apply] [--actor finance] [--note "..."]
"""
from datetime import date

from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from core import db_target, models, partner_slabs


class Command(BaseCommand):
    help = ('s63 partner-load S-3: bulk-assign the same-code slab to the '
            'partners of a COMMITTED vendor-sync batch, one partner_type '
            'per invocation (dry-run unless --apply).')

    def add_arguments(self, parser):
        parser.add_argument('--batch', required=True, type=int,
                            help='VendorSyncBatch id (must be COMMITTED).')
        parser.add_argument('--partner-type', required=True,
                            choices=list(models.PartnerType.values),
                            help='Which population to assign this run '
                                 '(the Regular/SAAS sign-off split).')
        parser.add_argument('--effective-month', required=True,
                            help='First-of-month date, e.g. 2026-07-01.')
        parser.add_argument('--apply', action='store_true',
                            help='Write the assignments (default: dry-run, '
                                 'nothing written).')
        parser.add_argument('--actor', default='',
                            help='Username to attribute the audit rows to.')
        parser.add_argument('--note', default='',
                            help='Provenance / sign-off reference recorded '
                                 'on each assignment.')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        try:
            month = date.fromisoformat(options['effective_month'])
        except ValueError:
            raise CommandError('--effective-month %r is not a date '
                               '(YYYY-MM-DD).' % options['effective_month'])
        if month.day != 1:
            raise CommandError('--effective-month must be the FIRST day of '
                               'the month (got %s).' % month)

        ptype = options['partner_type']
        batch = models.VendorSyncBatch.objects.filter(
            pk=options['batch']).first()
        if batch is None:
            raise CommandError('VendorSyncBatch %s does not exist.'
                               % options['batch'])
        if batch.status != models.VendorSyncBatchStatus.COMMITTED:
            raise CommandError(
                'Batch %s is %s - only a COMMITTED batch\'s partners are '
                'assignable (commit first).' % (batch.pk, batch.status))

        slab = models.PartnerSlab.objects.filter(code=ptype).first()
        if slab is None:
            raise CommandError(
                'No PartnerSlab with code %r exists - seed the slabs '
                '(seed_partner_slabs) before assigning.' % ptype)

        actor = None
        if options['actor']:
            actor = models.User.objects.filter(
                username=options['actor']).first()
            if actor is None:
                raise CommandError('--actor %r: no such user.'
                                   % options['actor'])

        partners = (models.Partner.objects.filter(
            vendor_rows__batch=batch,
            vendor_rows__status=models.VendorRowStatus.COMMITTED,
            partner_type=ptype).distinct().order_by('name'))

        plan, skipped = [], []
        for partner in partners:
            if partner.slab_assignments.filter(is_archived=False).exists():
                skipped.append((partner, 'already has active assignment '
                                         'rows - left untouched'))
                continue
            plan.append(partner)

        mode = 'APPLY' if options['apply'] else 'DRY-RUN'
        self.stdout.write(
            '%s: batch %s, partner_type %s -> slab %s, effective %s'
            % (mode, batch.pk, ptype, slab.code, month))
        for partner, why in skipped:
            self.stdout.write('  SKIP  %s: %s' % (partner.name, why))

        if not options['apply']:
            for partner in plan:
                self.stdout.write('  would assign  %s' % partner.name)
            self.stdout.write(self.style.SUCCESS(
                'Dry-run: %d would be assigned, %d skipped. Nothing '
                'written.' % (len(plan), len(skipped))))
            return

        with transaction.atomic():
            for partner in plan:
                partner_slabs.assign_slab(partner, slab, month, actor=actor,
                                          note=options['note'][:200])
                self.stdout.write('  assigned  %s' % partner.name)
        self.stdout.write(self.style.SUCCESS(
            'Applied: %d assigned (audited), %d skipped.'
            % (len(plan), len(skipped))))
