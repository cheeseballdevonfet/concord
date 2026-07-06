"""seed_dev_data - SYNTHETIC local-dev fixtures so the S6 UI renders real
content end-to-end (users to log in as, calc config for the tier/GST panels,
and a spread of RateGrid cells for the Rate Grids screen).

DEV ONLY. Seeds NO real commission figures and NO production data (seam (c)
untouched): every value here is illustrative fixture data. Idempotent - safe
to re-run; it get_or_creates by natural key and resets demo passwords.

The percentages (GST 18 / TDS 2,1 / tier 70,85) are the documented PROPOSAL /
DESIGN_GUIDE values, not a new finance blessing - they mirror the engine's own
test fixture (core.tests_engine.seed_full_config).

Run: .venv\\Scripts\\python backend\\manage.py seed_dev_data
"""
from datetime import date
from decimal import Decimal

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction

from core import models

# Demo users, one per role. Passwords are dev-only; created via create_user so
# the shell's role gate + avatar have real identities to render.
DEMO_USERS = [
    ('finance', 'Finance123!', models.Role.FINANCE, 'Priya', 'Nair'),
    ('ops', 'Operations123!', models.Role.OPERATIONS, 'Pooja', 'Rao'),
    ('admin', 'Administrator123!', models.Role.ADMIN, 'Aarav', 'Mehta'),
    ('viewer', 'Viewer123!', models.Role.VIEWER, 'Vikram', 'Iyer'),
]

# Active calc config (percent units), effective from the start of 2026.
CONFIG_ROWS = [
    (models.ConfigKey.GST_PCT, '', '18'),
    (models.ConfigKey.TDS_PCT, models.TdsBasis.ORGANISATION, '2'),
    (models.ConfigKey.TDS_PCT, models.TdsBasis.INDIVIDUAL, '1'),
    (models.ConfigKey.TIER_PCT, models.PartnerType.TYPE_1, '70'),
    (models.ConfigKey.TIER_PCT, models.PartnerType.TYPE_2, '85'),
]
CONFIG_MONTH = date(2026, 1, 1)

JUL = date(2026, 7, 1)
APR = date(2026, 4, 1)
AUG = date(2026, 8, 1)

# Canonical insurer names as seeded by seed_reference_data (the UI shows what
# the backend stores - canonical, not the design's short mock labels).
ICICI = 'ICICI Lombard General Insurance Company Limited'
HDFC = 'HDFC ERGO General Insurance Company Limited'
CARE = 'Care Health Insurance Ltd'
TATA = 'Tata AIG General Insurance Company Limited'
DIGIT = 'Go Digit General Insurance Limited'

T1 = models.PartnerType.TYPE_1
T2 = models.PartnerType.TYPE_2

# (product, segment, insurer, partner_type, band, rate, month, archived)
GRID_CELLS = [
    # Motor 2026-07 (active) - two partner tiers, a banded row.
    ('MOTOR', 'Comprehensive', ICICI, T1, '', '12', JUL, False),
    ('MOTOR', 'Comprehensive', ICICI, T2, '', '12', JUL, False),
    ('MOTOR', 'Comprehensive', HDFC, T1, '', '11.5', JUL, False),
    ('MOTOR', 'Bundle', ICICI, T1, '', '12', JUL, False),
    ('MOTOR', 'Package', HDFC, T1, 'OD >= 50k', '13', JUL, False),
    # Motor 2026-04 (expired / archived) - gives version history.
    ('MOTOR', 'Comprehensive', ICICI, T1, '', '11.5', APR, True),
    ('MOTOR', 'Comprehensive', HDFC, T1, '', '11', APR, True),
    # Health 2026-07 (active).
    ('HEALTH', 'Family floater', CARE, T1, 'SI <= 5L', '17.5', JUL, False),
    ('HEALTH', 'Family floater', CARE, T1, 'SI > 5L', '16', JUL, False),
    ('HEALTH', 'Individual', HDFC, T1, '', '15', JUL, False),
    ('HEALTH', 'Family floater', CARE, T2, '', '17', JUL, False),
    # Health 2026-08 (scheduled - future effective month, not yet in force).
    ('HEALTH', 'Family floater', CARE, T1, 'SI <= 5L', '18', AUG, False),
    ('HEALTH', 'Individual', HDFC, T1, '', '15.5', AUG, False),
    # Life 2026-07 (active).
    ('LIFE', 'Term', ICICI, T1, '', '26', JUL, False),
    ('LIFE', 'Endowment', HDFC, T1, '', '22', JUL, False),
    # SME 2026-07 (active).
    ('SME', 'Package', DIGIT, T1, '', '9', JUL, False),
    ('SME', 'Liability', TATA, T1, 'SI >= 5L', '11', JUL, False),
    # Travel 2026-07 (active).
    ('TRAVEL', 'Annual multi-trip', TATA, T1, '', '22', JUL, False),
    ('TRAVEL', 'Single-trip', DIGIT, T1, '', '20', JUL, False),
]


class Command(BaseCommand):
    help = 'Seed SYNTHETIC dev fixtures (users, calc config, rate grids).'

    @transaction.atomic
    def handle(self, *args, **options):
        # Structural reference data (insurers + template) first.
        call_command('seed_reference_data')

        users = 0
        for username, password, role, first, last in DEMO_USERS:
            user, _ = models.User.objects.get_or_create(
                username=username,
                defaults=dict(role=role, first_name=first, last_name=last,
                              email='%s@concord.dev' % username))
            user.role = role
            user.first_name = first
            user.last_name = last
            user.set_password(password)
            user.save()
            users += 1

        cfg = 0
        for key, qual, val in CONFIG_ROWS:
            _, made = models.CalcConfig.objects.get_or_create(
                key=key, qualifier=qual, effective_month=CONFIG_MONTH,
                is_archived=False, defaults=dict(value=Decimal(val)))
            cfg += 1 if made else 0

        grids = 0
        for (product, segment, insurer, ptype, band, rate, month,
             archived) in GRID_CELLS:
            _, made = models.RateGrid.objects.get_or_create(
                product=product, segment=segment, insurer=insurer,
                partner_type=ptype, sum_insured_band=band,
                effective_month=month, is_archived=archived,
                defaults=dict(rate=Decimal(rate)))
            grids += 1 if made else 0

        self.stdout.write(self.style.SUCCESS(
            'dev fixtures: %d demo users; %d new config rows (%d total); '
            '%d new grid cells (%d total). Log in as finance / Finance123!'
            % (users, cfg, models.CalcConfig.objects.count(), grids,
               models.RateGrid.objects.count())))
