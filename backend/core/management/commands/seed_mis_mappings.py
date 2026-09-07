"""seed_mis_mappings - seed the per-insurer MIS column mappings (DR-1,
RECON-MIS-MAP) from the 2026-07-15 reference pack (docs/INSURER_MIS_FORMATS.md
section 2) + the 2026-07-19 TATA AIG statement (section 2b).

Each real insurer names the same concept differently - which is exactly why a
per-insurer MisColumnMapping is REQUIRED, not a best-effort alias guess (closes
spec 9c "MIS format not locked"). These files are SINGLE-INSURER statements
(insurer -> BeyondSure), so they carry NO per-row insurer column: the mapping
pins the insurer via its FK and recon uses it as the row default. Only the
canonical MIS_COLUMNS that a row supplies are mapped here (policy_no / premium /
incoming_commission); 'insurer' comes from the FK.

CONFIG, NOT CODE + NO REAL ROW LOADED (seam (c)): a mapping is how to READ a
format, never the data. The column labels below are the s34 inspection headers -
verify first-hand against the live file before trusting a mapping in production
(insurer files drift), then edit via the mapping editor / admin. Idempotent;
every write is audited through recon.save_mapping.

Format quirks HANDLED since DR-1c (s40): the importer byte-sniffs the on-disk
container (misfile.py) - HDFC's TAB-SEPARATED-TEXT-named-.xls and ICICI's CSV
import as-is, and Go Digit's broker-code-named single sheet reads via the
blank-sheet first-sheet rule. The tests exercise every schema in its TRUE
container (tests_recon_dr1.INSURER_SPECS fmt + tests_recon_formats).

Run: .venv\\Scripts\\python backend\\manage.py seed_mis_mappings
"""
from django.core.management.base import BaseCommand

from core import db_target, models, recon

# (mapping name, insurer canonical_name, column_map, sheet_name). column_map maps
# ONLY the canonical MIS columns the row itself carries; 'insurer' is the pinned
# FK default. Premium/commission source picked per section 2 (provisional -
# editable). header_row_index defaults to 0 (row 1) for every real file.
MAPPINGS = (
    dict(
        name='Care Health - PolicyWise',
        insurer='Care Health Insurance Ltd',
        column_map={
            'policy_no': 'Policy No',
            'premium': 'Premium',
            'incoming_commission': 'Commission',
        },
        sheet_name='PolicyWise',   # Summary is the bill rollup; PolicyWise = per-policy
    ),
    dict(
        name='HDFC Ergo - Commission statement',
        insurer='HDFC ERGO General Insurance Company Limited',
        column_map={
            'policy_no': 'Policy_Num',
            'premium': 'Premium_For_Commission',
            'incoming_commission': 'TOTAL_COMM',
        },
        sheet_name='',             # single "sheet" (real file is TSV-as-.xls; sniffed, DR-1c)
    ),
    dict(
        name='ICICI Lombard - Cycle statement',
        insurer='ICICI Lombard General Insurance Company Limited',
        column_map={
            'policy_no': 'POLICY_NUMBER',
            'premium': 'PREMIUM_FOR_PAYOUTS',
            'incoming_commission': 'ACTUAL_COMMISSION',
        },
        sheet_name='',             # real file is CSV (sniffed, DR-1c)
    ),
    dict(
        name='Go Digit - Payout statement',
        insurer='Go Digit General Insurance Limited',
        column_map={
            'policy_no': 'policy_number',
            'premium': 'net_premium',
            'incoming_commission': 'IRDA_AMT',
        },
        sheet_name='',             # single sheet named by a broker code -> first sheet
    ),
    # TATA AIG (2026-07-19 real Jun26 cycle-1 statement): ONE 29-col schema
    # across TWO data sheets ('Non Health' + 'Health') -> one mapping per
    # sheet, same column_map. Trailing TDS aggregate rows (Reason='TDS', no
    # Policy_No) parse to ERROR rows at import - expected + LOUD, never
    # silently dropped (docs/INSURER_MIS_FORMATS.md section 3.5).
    dict(
        name='TATA AIG - Non Health',
        insurer='Tata AIG General Insurance Company Limited',
        column_map={
            'policy_no': 'Policy_No',
            'premium': 'Total_Premium',
            'incoming_commission': 'Total_commission',
        },
        sheet_name='Non Health',
    ),
    dict(
        name='TATA AIG - Health',
        insurer='Tata AIG General Insurance Company Limited',
        column_map={
            'policy_no': 'Policy_No',
            'premium': 'Total_Premium',
            'incoming_commission': 'Total_commission',
        },
        sheet_name='Health',
    ),
)


class Command(BaseCommand):
    help = ('Seed the per-insurer MIS column mappings (DR-1) from the '
            '2026-07-15 reference pack. Idempotent; audited.')

    def handle(self, *args, **options):
        # AUD-P6-006 (s107 follow-on 51): say WHICH database before
        # anything else, dry-run included - a dry-run against the
        # wrong one is still wrong.
        db_target.print_banner(self.stdout.write)
        created = updated = skipped = 0
        for spec in MAPPINGS:
            insurer = (models.Insurer.objects
                       .filter(canonical_name=spec['insurer']).first())
            if insurer is None:
                skipped += 1
                self.stderr.write(self.style.WARNING(
                    'SKIP %r - insurer %r not in the master (run '
                    'seed_reference_data first).'
                    % (spec['name'], spec['insurer'])))
                continue
            existing = (models.MisColumnMapping.objects
                        .filter(name=spec['name']).first())
            data = dict(
                name=spec['name'],
                insurer=insurer,
                column_map=spec['column_map'],
                sheet_name=spec['sheet_name'],
                header_row_index=0,
                is_active=True,
            )
            # SEEDCLOBBER-1 (refuter s107): a re-run must never overwrite
            # an OPERATOR-EDITED row back to the seed. A row that matches
            # the seed is a NO-OP; a row that DIFFERS is REFUSED loudly -
            # the operator's audited edit outranks a convenience seeder
            # (the same refuse-on-drift contract recon_apply_mappings.py
            # has). A missing row is still created, audited, as before.
            if existing is not None:
                same = (existing.insurer_id == insurer.id
                        and existing.column_map == spec['column_map']
                        and existing.sheet_name == spec['sheet_name']
                        and existing.header_row_index == 0
                        and existing.is_active)
                if same:
                    skipped += 1
                    continue
                skipped += 1
                self.stderr.write(self.style.WARNING(
                    'REFUSED %r - the row on this database DIFFERS from '
                    'the seed (an operator edit, or drift). This seeder '
                    'never overwrites; change it through the mapping '
                    'editor / recon.save_mapping with an actor.'
                    % spec['name']))
                continue
            # Audited through the service (validates canonical keys, writes the
            # before/after AuditLog that IS the version history). actor=None =
            # system-seeded.
            recon.save_mapping(None, data, instance=None)
            created += 1

        self.stdout.write(self.style.SUCCESS(
            'MIS mappings: %d created, %d updated, %d skipped (%d total).'
            % (created, updated, skipped,
               models.MisColumnMapping.objects.count())))
