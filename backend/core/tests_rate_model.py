"""D2 dimensional grid MODEL tests (GAP-S2h): constraints, computed
signatures, and archive-and-supersede shape. Spec:
docs/RATE_GRID_MODEL_DESIGN.md section 2 + 9.

ALL FIXTURES ARE SYNTHETIC: no real referral rate, insurer mapping or
band threshold appears here (no real grid is loaded this sprint; the
bless/load sprint is finance-gated, seam (a))."""
from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.db.models.deletion import ProtectedError
from django.test import SimpleTestCase, TestCase

from core import models

MONTH = date(2026, 6, 1)


def make_slab(code='SLAB_A', pct='85'):
    return models.PartnerSlab.objects.create(
        code=code, label='Synthetic slab %s' % code,
        slab_pct=Decimal(pct) if pct is not None else None)


def make_version(product=models.ProductLine.HEALTH, slab=None, month=MONTH,
                 status=models.GridVersionStatus.ACTIVE):
    slab = slab or make_slab()
    return models.RateGridVersion.objects.create(
        product=product, partner_slab=slab, effective_month=month,
        status=status, source_ref='synthetic-fixture')


def make_dim(product=models.ProductLine.HEALTH, name='business_type',
             kind=models.DimensionMatchKind.EXACT, source_ref='plan_type',
             weight=1, group_weight=None, required=False):
    return models.RateDimension.objects.create(
        product=product, name=name, match_kind=kind, source_ref=source_ref,
        specificity_weight=weight, group_specificity_weight=group_weight,
        is_required=required)


class GridKeySignatureTests(SimpleTestCase):
    def test_sorted_and_deterministic(self):
        sig1 = models.grid_key_signature({'b': 'Y', 'a': 'X'})
        sig2 = models.grid_key_signature({'a': 'X', 'b': 'Y'})
        self.assertEqual(sig1, 'a=X|b=Y')
        self.assertEqual(sig1, sig2)

    def test_empty_key_is_star_wildcard(self):
        self.assertEqual(models.grid_key_signature({}), '*')

    def test_blank_token_refused_omit_for_any(self):
        # A blank token would be a silent second spelling of ANY.
        with self.assertRaises(ValueError):
            models.grid_key_signature({'a': ''})
        with self.assertRaises(ValueError):
            models.grid_key_signature({'a': '   '})
        with self.assertRaises(ValueError):
            models.grid_key_signature({'a': None})

    def test_separator_characters_refused(self):
        # '|' or '=' inside a token could collide two different keys.
        with self.assertRaises(ValueError):
            models.grid_key_signature({'a': 'X|Y'})
        with self.assertRaises(ValueError):
            models.grid_key_signature({'a=b': 'X'})

    def test_non_dict_refused(self):
        with self.assertRaises(ValueError):
            models.grid_key_signature(['a'])


class RateGridCellModelTests(TestCase):
    def setUp(self):
        self.version = make_version()
        make_dim(name='business_type', weight=2)
        make_dim(name='rate_row', source_ref='insurer', weight=3)

    def test_signature_and_specificity_computed_on_save(self):
        cell = models.RateGridCell.objects.create(
            version=self.version,
            key={'rate_row': 'ROW_X', 'business_type': 'FRESH'},
            rate=Decimal('11.5'))
        self.assertEqual(cell.key_signature,
                         'business_type=FRESH|rate_row=ROW_X')
        self.assertEqual(cell.specificity, 5)  # 2 + 3

    def test_unknown_dimension_refused_loudly(self):
        # A typo must not mint an unmatchable cell that never resolves.
        with self.assertRaises(ValueError) as ctx:
            models.RateGridCell.objects.create(
                version=self.version, key={'no_such_dim': 'X'},
                rate=Decimal('5'))
        self.assertIn('no_such_dim', str(ctx.exception))

    def test_wildcard_cell_allowed_specificity_zero(self):
        cell = models.RateGridCell.objects.create(
            version=self.version, key={}, rate=Decimal('7'))
        self.assertEqual(cell.key_signature, '*')
        self.assertEqual(cell.specificity, 0)

    def test_active_duplicate_signature_refused_archived_ok(self):
        models.RateGridCell.objects.create(
            version=self.version, key={'rate_row': 'ROW_X'},
            rate=Decimal('5'))
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                models.RateGridCell.objects.create(
                    version=self.version, key={'rate_row': 'ROW_X'},
                    rate=Decimal('6'))
        # Archive-and-supersede stays possible (RateGrid discipline).
        models.RateGridCell.objects.create(
            version=self.version, key={'rate_row': 'ROW_X'},
            rate=Decimal('6'), is_archived=True)

    def test_negative_rate_refused_zero_allowed(self):
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                models.RateGridCell.objects.create(
                    version=self.version, key={'rate_row': 'ROW_X'},
                    rate=Decimal('-1'))
        # An explicit 0 is a REAL 0.00 payout cell (0% != missing).
        cell = models.RateGridCell.objects.create(
            version=self.version, key={'rate_row': 'ROW_X'},
            rate=Decimal('0'))
        self.assertEqual(cell.rate, Decimal('0'))


class RateGridVersionModelTests(TestCase):
    def test_single_active_version_per_key(self):
        slab = make_slab()
        make_version(slab=slab)
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                make_version(slab=slab)
        # DRAFT and ARCHIVED history is unconstrained.
        make_version(slab=slab, status=models.GridVersionStatus.DRAFT)
        make_version(slab=slab, status=models.GridVersionStatus.ARCHIVED)

    def test_default_status_is_draft(self):
        # Activation must be an explicit act, never a creation side
        # effect.
        v = models.RateGridVersion.objects.create(
            product=models.ProductLine.TRAVEL, partner_slab=make_slab(),
            effective_month=MONTH)
        self.assertEqual(v.status, models.GridVersionStatus.DRAFT)


class PartnerSlabModelTests(TestCase):
    def test_pct_nullable_and_non_negative(self):
        make_slab(code='S_NULL', pct=None)  # explicit unknown is legal
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                make_slab(code='S_NEG', pct='-1')

    def test_code_unique(self):
        make_slab(code='S_DUP')
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                make_slab(code='S_DUP')

    def test_partner_slab_fk_nullable_and_protected(self):
        slab = make_slab(code='S_FK')
        partner = models.Partner.objects.create(
            name='Synthetic partner', partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION,
            partner_slab=slab)
        self.assertEqual(partner.partner_slab.code, 'S_FK')
        with self.assertRaises(ProtectedError):
            slab.delete()


class RateDimensionModelTests(TestCase):
    def test_weight_must_be_positive(self):
        # A 0-weight concrete match would be indistinguishable from ANY.
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                make_dim(name='d_zero', weight=0)

    def test_scope_requires_lower_group_weight(self):
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                make_dim(name='d_s1',
                         kind=models.DimensionMatchKind.SCOPE,
                         weight=3, group_weight=None)
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                make_dim(name='d_s2',
                         kind=models.DimensionMatchKind.SCOPE,
                         weight=3, group_weight=3)  # not strictly lower
        make_dim(name='d_s3', kind=models.DimensionMatchKind.SCOPE,
                 weight=3, group_weight=1)

    def test_non_scope_must_not_carry_group_weight(self):
        # A stray value would silently never be read.
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                make_dim(name='d_x', weight=2, group_weight=1)

    def test_one_active_dimension_per_name(self):
        make_dim(name='d_uniq')
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                make_dim(name='d_uniq')


class RateRuleModelTests(TestCase):
    def _rule(self, code='R', outcome=models.RateRuleOutcome.FORCE_NIL,
              value=None, terminal=True, priority=10):
        return models.RateRule.objects.create(
            product=models.ProductLine.SME, code=code, priority=priority,
            condition={}, required_inputs=[], outcome_type=outcome,
            outcome_value=Decimal(value) if value is not None else None,
            is_terminal=terminal, reason='synthetic rule',
            effective_month=MONTH)

    def test_outcome_value_shape_enforced(self):
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                self._rule(code='R1',
                           outcome=models.RateRuleOutcome.FORCE_HOLD,
                           value='5')  # gates carry no value
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                self._rule(code='R2',
                           outcome=models.RateRuleOutcome.FORCE_RATE,
                           value=None)  # a NULL replacement rate
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                self._rule(code='R3',
                           outcome=models.RateRuleOutcome.FORCE_RATE,
                           value='-2')  # a negative replacement rate
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                self._rule(code='R4',
                           outcome=models.RateRuleOutcome.RATE_DELTA,
                           value=None, terminal=False)
        # A NEGATIVE delta is legal (EMI -5pp).
        self._rule(code='R5', outcome=models.RateRuleOutcome.RATE_DELTA,
                   value='-5', terminal=False)

    def test_terminal_flag_tied_to_outcome(self):
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                self._rule(code='R6',
                           outcome=models.RateRuleOutcome.FORCE_NIL,
                           terminal=False)
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                self._rule(code='R7',
                           outcome=models.RateRuleOutcome.RATE_DELTA,
                           value='-5', terminal=True)

    def test_versioning_partial_unique(self):
        self._rule(code='R8')
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                self._rule(code='R8')  # same code+month, both active
        models.RateRule.objects.filter(code='R8').update(is_archived=True)
        self._rule(code='R8')  # supersede-by-archive works


class MembershipModelTests(TestCase):
    def setUp(self):
        self.table = models.MembershipTable.objects.create(
            product=models.ProductLine.HEALTH, name='synthetic_rows',
            source_field='insurer', effective_month=MONTH)

    def test_entry_signature_computed_and_unique(self):
        e1 = models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X', member_value='ROW_1')
        self.assertEqual(e1.entry_signature, 'INS_X|{}')
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                models.MembershipEntry.objects.create(
                    table=self.table, source_key='INS_X',
                    member_value='ROW_2')
        # Same source_key with DIFFERENT attrs is a distinct entry (the
        # HDFC composite-variant shape).
        e2 = models.MembershipEntry.objects.create(
            table=self.table, source_key='INS_X',
            match_attrs={'variant': 'PREF'}, member_value='ROW_2')
        self.assertEqual(e2.entry_signature, 'INS_X|{"variant":"PREF"}')

    def test_match_attrs_must_be_dict(self):
        with self.assertRaises(ValueError):
            models.MembershipEntry.objects.create(
                table=self.table, source_key='INS_Y',
                match_attrs=['not', 'a', 'dict'], member_value='ROW_1')

    def test_one_active_table_per_key(self):
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                models.MembershipTable.objects.create(
                    product=models.ProductLine.HEALTH,
                    name='synthetic_rows', source_field='insurer',
                    effective_month=MONTH)
        models.MembershipTable.objects.create(
            product=models.ProductLine.HEALTH, name='synthetic_rows',
            source_field='insurer', effective_month=MONTH,
            is_archived=True)


class BandModelTests(TestCase):
    def test_one_active_scheme_per_key(self):
        models.BandScheme.objects.create(
            product=models.ProductLine.HEALTH, dimension_name='sa_band',
            source_field='sum_insured', effective_month=MONTH)
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                models.BandScheme.objects.create(
                    product=models.ProductLine.HEALTH,
                    dimension_name='sa_band', source_field='sum_insured',
                    effective_month=MONTH)

    def test_interval_contains_respects_inclusivity(self):
        scheme = models.BandScheme.objects.create(
            product=models.ProductLine.LIFE, dimension_name='ppt_band',
            source_field='product_attributes.ppt', effective_month=MONTH)
        interval = models.BandInterval.objects.create(
            scheme=scheme, label='B_5_9', lower=Decimal('5'),
            lower_inclusive=True, upper=Decimal('10'),
            upper_inclusive=False)
        self.assertTrue(interval.contains(Decimal('5')))
        self.assertTrue(interval.contains(Decimal('9.99')))
        self.assertFalse(interval.contains(Decimal('10')))
        self.assertFalse(interval.contains(Decimal('4.99')))
        exclusive = models.BandInterval.objects.create(
            scheme=scheme, label='B_GT_10', lower=Decimal('10'),
            lower_inclusive=False, upper=None)
        self.assertFalse(exclusive.contains(Decimal('10')))
        self.assertTrue(exclusive.contains(Decimal('10.01')))


class GridDataDisciplineTests(TestCase):
    """Session-22 review fixes: calendar-month keying, bounded
    signatures, token-vocabulary validation, choice-validity
    constraints, and save()-bypass guards."""

    def test_effective_month_must_be_first_of_month(self):
        # The ACTIVE partial-unique key is the exact DATE: a mid-month
        # version would silently split one month across two grids.
        slab = make_slab(code='S_FOM')
        with self.assertRaises(ValueError):
            models.RateGridVersion.objects.create(
                product=models.ProductLine.HEALTH, partner_slab=slab,
                effective_month=date(2026, 6, 15))
        with self.assertRaises(ValueError):
            models.BandScheme.objects.create(
                product=models.ProductLine.HEALTH,
                dimension_name='sa_band', source_field='sum_insured',
                effective_month=date(2026, 6, 2))
        with self.assertRaises(ValueError):
            models.MembershipTable.objects.create(
                product=models.ProductLine.HEALTH, name='rows_fom',
                source_field='insurer', effective_month=date(2026, 6, 2))
        with self.assertRaises(ValueError):
            models.RateRule.objects.create(
                product=models.ProductLine.SME, code='R_FOM', priority=1,
                outcome_type=models.RateRuleOutcome.FORCE_HOLD,
                is_terminal=True, reason='x',
                effective_month=date(2026, 6, 2))

    def test_cell_token_outside_vocabulary_refused(self):
        # A typo'd token would mint a never-matching cell that silently
        # reroutes policies to a broader cell.
        version = make_version()
        models.RateDimension.objects.create(
            product=models.ProductLine.HEALTH, name='business_type',
            match_kind=models.DimensionMatchKind.EXACT,
            source_ref='plan_type', specificity_weight=1,
            token_vocabulary=['FRESH', 'RENEWAL'])
        with self.assertRaises(ValueError) as ctx:
            models.RateGridCell.objects.create(
                version=version, key={'business_type': 'FRSH'},
                rate=Decimal('5'))
        self.assertIn('vocabulary', str(ctx.exception))

    def test_signature_length_bound_enforced_on_sqlite_too(self):
        # SQLite ignores varchar bounds; Postgres btree rows are capped.
        version = make_version()
        make_dim(name='big_dim')
        with self.assertRaises(ValueError):
            models.RateGridCell.objects.create(
                version=version, key={'big_dim': 'X' * 600},
                rate=Decimal('5'))

    def test_bulk_paths_that_bypass_save_are_refused(self):
        # A bulk write would silently desync the computed signature from
        # the key it summarises (AuditLog append-only precedent).
        version = make_version()
        make_dim(name='d1')
        cell = models.RateGridCell.objects.create(
            version=version, key={'d1': 'A'}, rate=Decimal('5'))
        with self.assertRaises(TypeError):
            models.RateGridCell.objects.filter(pk=cell.pk).update(
                key={'d1': 'B'})
        with self.assertRaises(TypeError):
            models.RateGridCell.objects.bulk_create([])
        # Non-protected fields stay updatable.
        models.RateGridCell.objects.filter(pk=cell.pk).update(note='ok')
        table = models.MembershipTable.objects.create(
            product=models.ProductLine.HEALTH, name='rows_bulk',
            source_field='insurer', effective_month=MONTH)
        entry = models.MembershipEntry.objects.create(
            table=table, source_key='INS_X', member_value='ROW_1')
        with self.assertRaises(TypeError):
            models.MembershipEntry.objects.filter(pk=entry.pk).update(
                source_key='INS_Y')

    def test_basis_and_status_validity_constraints(self):
        # An invalid basis would silently compare unequal to OD and fall
        # through to net (a wrong-basis payout); an invalid status could
        # never be superseded correctly.
        version = make_version()
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                models.RateGridCell.objects.create(
                    version=version, key={}, rate=Decimal('5'),
                    basis='GROSS')
        with transaction.atomic():
            with self.assertRaises(IntegrityError):
                models.RateGridVersion.objects.create(
                    product=models.ProductLine.SME,
                    partner_slab=make_slab(code='S_SV'),
                    effective_month=MONTH, status='LIVE')


class CommissionRecordExtensionTests(TestCase):
    def test_rate_cell_and_applied_rules_are_optional_provenance(self):
        version = make_version(product=models.ProductLine.TRAVEL)
        cell = models.RateGridCell.objects.create(
            version=version, key={}, rate=Decimal('7'))
        partner = models.Partner.objects.create(
            name='Synthetic partner CR',
            partner_type=models.PartnerType.TYPE_1, gst_registered=False,
            tds_basis=models.TdsBasis.INDIVIDUAL)
        policy = models.Policy.objects.create(
            policy_no='SYN-CR-1', partner=partner,
            product=models.ProductLine.TRAVEL, insurer='INS_X',
            net_premium=Decimal('1000'), issue_date=MONTH,
            source=models.PolicySource.UPLOAD)
        record = models.CommissionRecord.objects.create(
            policy=policy, status=models.CommissionStatus.HOLD,
            hold_reason='synthetic', rate_cell=cell,
            applied_rules={'resolver': 'D2/rate_resolver/v1'})
        self.assertEqual(record.rate_cell_id, cell.pk)

        # OPTIONAL means a record saves with NEITHER field. s107 follow-on
        # 48 (AUD-A2-005 site 5): the test never built that record, so the
        # word 'optional' in its name was unproven and the assertion above
        # only echoed the FK it had just set.
        bare_policy = models.Policy.objects.create(
            policy_no='SYN-CR-2', partner=partner,
            product=models.ProductLine.TRAVEL, insurer='INS_X',
            net_premium=Decimal('1000'), issue_date=MONTH,
            source=models.PolicySource.UPLOAD)
        bare = models.CommissionRecord.objects.create(
            policy=bare_policy, status=models.CommissionStatus.HOLD,
            hold_reason='synthetic, no provenance')
        bare.refresh_from_db()
        self.assertIsNone(bare.rate_cell_id)
        self.assertFalse(bare.applied_rules)

        # A referenced cell can be archived but never deleted.
        with self.assertRaises(ProtectedError):
            cell.delete()
