"""seed_partner_slabs - create the two finance-pinned partner slabs as
PartnerSlab DATA rows (S-6, pre-bless groundwork).

Pinned in writing (finance 1.1, 2026-07-11, approved 2026-07-13):
Type 1 = 70% = Regular Partners; Type 2 = 85% = SAAS Partners; more may
come and partners can move (hence the effective-dated assignment table).
slab_pct is INFORMATIONAL/AUDIT ONLY - never a multiplier (the per-slab
grid cell is already the final rate, session-20 re-bless).

Seeds SLAB definitions only. It deliberately does NOT assign any partner:
real-partner assignment waits on the Partner Data sheet + the SAAS-at-0%
0/70/85 disposition (WORKLOG section 5). Idempotent; creates are audited.

Run: .venv\\Scripts\\python backend\\manage.py seed_partner_slabs
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from core import db_target, models

SLABS = (
    dict(code='TYPE_1', label='Regular Partners (70%)',
         slab_pct=Decimal('70'), ordering=1),
    dict(code='TYPE_2', label='SAAS Partners (85%)',
         slab_pct=Decimal('85'), ordering=2),
)
SOURCE_REF = ('finance reply 2026-07-11 item 1.1 (Pooja Shedge), approved '
              '2026-07-13')


class Command(BaseCommand):
    help = 'Seed the two finance-1.1 partner slabs (no partner assignment).'

    @transaction.atomic
    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        created = 0
        for spec in SLABS:
            slab, made = models.PartnerSlab.objects.get_or_create(
                code=spec['code'],
                defaults=dict(label=spec['label'],
                              slab_pct=spec['slab_pct'],
                              ordering=spec['ordering']))
            if made:
                created += 1
                models.AuditLog.objects.create(
                    actor=None, action='PARTNER_SLAB_SEEDED',
                    entity_type='PartnerSlab', entity_id=str(slab.pk),
                    before_values=None,
                    after_values=dict(code=slab.code, label=slab.label,
                                      slab_pct=str(slab.slab_pct),
                                      source_ref=SOURCE_REF))
        self.stdout.write(self.style.SUCCESS(
            'partner slabs: %d created, %d total'
            % (created, models.PartnerSlab.objects.count())))
