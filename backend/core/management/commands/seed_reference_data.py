"""seed_reference_data - register the insurer master + a provisional source
template so a fresh environment can ingest (M1/M2, Sprint 2).

Idempotent (get_or_create). Seeds ONLY structural reference data - public
insurer company names and column-header maps. It does NOT seed partners
(partner names are business data and the raw-category -> tier mapping is a
finance decision) and NO real commission figures. Partners are populated
separately (admin / a partner-master import).

Run: .venv\\Scripts\\python backend\\manage.py seed_reference_data
"""
from django.core.management.base import BaseCommand
from django.db import transaction

from core import models, normalize

# Canonical insurer names (public entities) with known raw variants seen in
# real exports. The canonical name resolves itself via normalized_key; only
# SEMANTIC variants need an explicit alias.
INSURERS = [
    ('Care Health Insurance Ltd', []),
    ('Go Digit General Insurance Limited', ['Go Digit General Insuran']),
    ('HDFC ERGO General Insurance Company Limited',
     ['HDFC Ergo', 'HDFC ERGO General Insuran']),
    ('ICICI Lombard General Insurance Company Limited',
     ['ICICI Lombard General In', 'ICICI (Kolkata)', 'ICICI Lombard']),
    ('National Insurance Company Limited', ['National Insurance Compa']),
    ('Tata AIG General Insurance Company Limited',
     ['Tata AIG General Insuran', 'Tata AIG']),
    ('The Oriental Insurance Company Limited', ['Oriental Insurance']),
    ('Zuno General Insurance Ltd', ['Zuno General Insurance']),
    ('IFFCO Tokio General Insurance Company Limited', ['IFFCO TOKIO']),
]

# One provisional SourceTemplate for the real "Customer Report" export
# (headers on row index 3). column_map is best-effort and OQ-5 (template lock)
# is still open; partner has no clean column in that export, so those rows
# will HELD as unresolved-partner until a partner-bearing source is used.
CUSTOMER_REPORT_TEMPLATE = dict(
    name='Customer Report Export',
    source=models.PolicySource.UPLOAD,
    sheet_name='',
    header_row_index=3,
    column_map={
        'policy_no': 'Policy Number',
        'product': 'Segment',
        'segment': 'Product Name',
        'plan_type': 'Policy Type',
        'insurer': 'Insurer Company',
        'partner': 'Organization Name',
        'net_premium': 'Net Premium',
        'sum_insured': 'Sum Insured',
        'issue_date': 'Policy Inception Date',
    },
)


class Command(BaseCommand):
    help = 'Seed insurer master + a provisional source template (M1/M2).'

    @transaction.atomic
    def handle(self, *args, **options):
        ins_created = alias_created = 0
        for canonical, aliases in INSURERS:
            insurer, made = models.Insurer.objects.get_or_create(
                canonical_name=canonical)
            ins_created += 1 if made else 0
            for raw in aliases:
                key = normalize.normalize_name(raw)
                if models.InsurerAlias.objects.filter(
                        normalized_key=key).exists():
                    continue
                models.InsurerAlias.objects.create(insurer=insurer,
                                                   raw_name=raw)
                alias_created += 1

        tmpl, tmade = models.SourceTemplate.objects.get_or_create(
            name=CUSTOMER_REPORT_TEMPLATE['name'],
            defaults=CUSTOMER_REPORT_TEMPLATE)

        self.stdout.write(self.style.SUCCESS(
            'insurers: %d new (%d total); aliases: %d new; template %r: %s'
            % (ins_created, models.Insurer.objects.count(), alias_created,
               tmpl.name, 'created' if tmade else 'exists')))
