"""U-5 (omnibus): Partner master tests.

Starts with partner_code - the stable backend business key (user directive
2026-07-14: prefer code over id/name for backend joins; the UI shows the
name). The field is nullable+unique on purpose: uniqueness must bind ONLY on
codes that are actually assigned, while many partners sit unassigned until the
partner-data Excels arrive. This file grows as the Partners API/screen land.
"""
from django.db import IntegrityError, transaction
from django.test import TestCase

from core import models


def _partner(name, **kwargs):
    return models.Partner.objects.create(
        name=name,
        partner_type=models.PartnerType.TYPE_1,
        gst_registered=True,
        tds_basis=models.TdsBasis.ORGANISATION,
        **kwargs)


class PartnerCodeTests(TestCase):
    def test_assigned_code_is_unique(self):
        _partner('Alpha Corp', partner_code='P0001')
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                _partner('Beta Corp', partner_code='P0001')

    def test_many_partners_may_have_no_code(self):
        # The whole point of null=True: uniqueness must NOT collapse every
        # unassigned partner into one row. Several NULL codes coexist.
        a = _partner('Gamma Corp')
        b = _partner('Delta Corp')
        c = _partner('Epsilon Corp')
        self.assertIsNone(a.partner_code)
        self.assertIsNone(b.partner_code)
        self.assertIsNone(c.partner_code)
        self.assertEqual(models.Partner.objects.filter(
            partner_code__isnull=True).count(), 3)

    def test_distinct_codes_coexist(self):
        _partner('Zeta Corp', partner_code='MMPL')
        _partner('Eta Corp', partner_code='SGI')
        self.assertEqual(
            set(models.Partner.objects.exclude(partner_code__isnull=True)
                .values_list('partner_code', flat=True)),
            {'MMPL', 'SGI'})
