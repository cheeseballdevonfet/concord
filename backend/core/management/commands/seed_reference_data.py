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

from core import db_target, models, normalize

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


# The client's Master Payout sheet format (client_data/'Master Payout Sheet
# format.xlsx', headers verified first-hand 2026-07-14: N='Vehicle Type',
# R='PPT' - the S-1/GAP-S2g grid-resolution columns finance pinned in the
# 2026-07-11 reply, approved 2026-07-13). The HDFC variant discriminator
# columns (finance 2.4) are captured into product_attributes. Note the sheet
# carries TWO partner columns ('Partner Name' col B and 'Partner Name.' col
# Z - distinct labels); B is the mapped one.
MASTER_PAYOUT_TEMPLATE = dict(
    name='Master Payout Sheet',
    source=models.PolicySource.UPLOAD,
    sheet_name='',
    header_row_index=0,
    column_map={
        'policy_no': 'Policy No.',
        'product': 'Segment',
        'plan_type': 'Plan Type',
        'insurer': 'Company Name',
        'partner': 'Partner Name',
        'net_premium': 'Net Premium Paid',
        'sum_insured': 'Sum Assured',
        'issue_date': 'Policy Issue Date',
        'vehicle_type': 'Vehicle Type',
        'ppt': 'PPT',
        'type_of_policy': 'Type Of Policy',
        'plan_sub_type': 'Plan Sub Type',
        'plan_name': 'Plan Name',
        # U-1(i): the A1 output-contract columns (headers verified
        # first-hand against client_data/'Master Payout Sheet format.xlsx'
        # 2026-07-14: C/D/P/Q/T/U/W/Y/AA + the vehicle block K/M/O).
        # customer_name is PII (OQ-9: dev/synthetic capture only until
        # the client settles production capture/retention).
        'od_amount': 'OD',
        'tp_amount': 'TP',
        'gst_amount': 'GST',
        'customer_name': 'Customer Name',
        'login_date': 'Login Date',
        'ncb': 'NCB',
        'pt': 'PT',
        'lead_status': 'Lead Status',
        'remark': 'Rational if changes in the policy/ remark',
        'vehicle_no': 'Vehicle No',
        'vehicle_make_model': 'Vehicle Make/Model',
        'fuel_type': 'Fuel Type',
    },
)


class Command(BaseCommand):
    help = 'Seed insurer master + a provisional source template (M1/M2).'

    @transaction.atomic
    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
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
        mp_tmpl, mp_made = models.SourceTemplate.objects.get_or_create(
            name=MASTER_PAYOUT_TEMPLATE['name'],
            defaults=MASTER_PAYOUT_TEMPLATE)
        # S-1: an EXISTING Master Payout template gains the new mapped
        # columns idempotently (never clobbers other keys an operator set).
        if not mp_made:
            merged = dict(mp_tmpl.column_map)
            changed = False
            for key, label in MASTER_PAYOUT_TEMPLATE['column_map'].items():
                if key not in merged:
                    merged[key] = label
                    changed = True
            if changed:
                mp_tmpl.column_map = merged
                mp_tmpl.save(update_fields=['column_map'])

        self.stdout.write(self.style.SUCCESS(
            'insurers: %d new (%d total); aliases: %d new; template %r: %s; '
            'template %r: %s'
            % (ins_created, models.Insurer.objects.count(), alias_created,
               tmpl.name, 'created' if tmade else 'exists',
               mp_tmpl.name, 'created' if mp_made else 'exists (merged)')))
