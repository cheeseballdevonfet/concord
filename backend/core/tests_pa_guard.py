"""s102 / D-23: a PERSONAL ACCIDENT policy priced off the health grid's own
PA row - the guard, and what it must never touch.

Pooja 2026-08-19 "PA policy will take health Grid PA section in the end of
the Grid"; 2026-08-26 "There are 2 policies: PA takes the health policy, GPA
takes SME Grid". `health_rate_row` maps every insurer to its ORDINARY row
unconditionally, so a PA policy on HEALTH with no PA-conditioned entry prices
on that ordinary row - a plausible number, no hold. These tests pin the guard
AND the three things it must leave alone: ordinary health business, an SME
group PA policy (its gate is the sub-line entry), and a record already priced
on ROW_PA.

All fixtures SYNTHETIC.
"""
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase, TestCase

from core import calc_runs, models, pa_guard
from core.tests_recon import make_calc_record, make_partner, make_policy

JUL = date(2026, 7, 1)


def make_insurer(name='Acme Health Insurance Company Ltd'):
    return models.Insurer.objects.create(canonical_name=name)


def make_batch(cycle=JUL):
    return models.IngestionBatch.objects.create(
        cycle_month=cycle, source=models.PolicySource.UPLOAD,
        status=models.IngestionBatchStatus.CONSOLIDATED)


def make_health_cell(rate_row, rate='10'):
    """A HEALTH cell whose key names a rate row (or none). The dimension
    catalog is seeded so the cell's key validates (models.RateGridCell.save
    refuses a key naming a dimension the product does not declare)."""
    slab, _ = models.PartnerSlab.objects.get_or_create(
        code='TYPE_1', defaults=dict(label='Slab TYPE_1'))
    # business_type derives from the DERIVED token (normalize
    # .normalize_transaction_type over plan_type), as production declares
    # it - not from the raw plan_type cell. RECALIBRATED 2026-09-06: this
    # fixture had source_ref='plan_type', which nobody noticed while it was
    # only used to attach a cell to a record; the first test to RESOLVE
    # through it found 'Fresh' never equalled the cell's 'FRESH'.
    for name, kind, source, weight in (
            ('business_type', models.DimensionMatchKind.EXACT,
             'business_type', 2),
            ('rate_row', models.DimensionMatchKind.MEMBERSHIP,
             'health_rate_row', 3)):
        models.RateDimension.objects.get_or_create(
            product=models.ProductLine.HEALTH, name=name, is_active=True,
            defaults=dict(match_kind=kind, source_ref=source,
                          specificity_weight=weight))
    version, _ = models.RateGridVersion.objects.get_or_create(
        product=models.ProductLine.HEALTH, partner_slab=slab,
        effective_month=JUL, status=models.GridVersionStatus.ACTIVE,
        defaults=dict(source_ref='tests_pa_guard synthetic'))
    key = {'business_type': 'FRESH'}
    if rate_row:
        key['rate_row'] = rate_row
    for cell in models.RateGridCell.objects.filter(version=version):
        if cell.key == key:
            return cell
    return models.RateGridCell.objects.create(
        version=version, key=key, rate=Decimal(rate),
        basis=models.RateBasis.NET)


class PaGuardPredicateTests(TestCase):
    def setUp(self):
        self.partner = make_partner('PA Partner')
        self.insurer = make_insurer()
        self.n = 0

    def _record(self, type_of_policy='Personal Accident', product=None,
                rate_row='ROW_ACME', attrs=None, status=None,
                plan_type='Fresh', segment='', cell=True):
        self.n += 1
        policy = make_policy(self.partner, self.insurer,
                             policy_no='PA-%d' % self.n,
                             product=product or models.ProductLine.HEALTH)
        policy.plan_type = plan_type
        policy.segment = segment
        merged = {'type_of_policy': type_of_policy}
        merged.update(attrs or {})
        policy.product_attributes = merged
        policy.save(update_fields=['plan_type', 'segment',
                                   'product_attributes'])
        record = make_calc_record(policy, status=status)
        if cell:
            record.rate_cell = make_health_cell(rate_row)
            record.save(update_fields=['rate_cell'])
        return record

    def test_pa_priced_on_the_ordinary_row_is_a_finding(self):
        flag = pa_guard.flag_for(self._record())
        self.assertIsNotNone(flag)
        self.assertEqual(flag['rate_row'], 'ROW_ACME')
        self.assertIn('PERSONAL ACCIDENT', flag['note'])
        self.assertIn('row ROW_ACME', flag['note'])
        self.assertIn('D-23', flag['note'])

    def test_pa_priced_on_the_pa_row_is_the_settled_case(self):
        self.assertIsNone(pa_guard.flag_for(
            self._record(rate_row=pa_guard.PA_ROW_TOKEN)))

    def test_pa_with_no_rate_cell_is_a_finding(self):
        # An agreed candidate reading or a rule-priced record: the client
        # named ONE row, not a set of readings and not a forced rate.
        flag = pa_guard.flag_for(self._record(cell=False))
        self.assertIsNotNone(flag)
        self.assertIsNone(flag['rate_row'])
        self.assertIn('not a grid cell', flag['note'])

    def test_unlisted_spellings_still_flag(self):
        # FAILS SAFE: a spelling nobody listed must hold, never price on the
        # ordinary row. Whole-word PA / GPA and 'accident' anywhere.
        for token in ('PERSONAL ACCIDENT', 'Personal Accident Cover',
                      'Individual PA', 'PA', 'Accident Shield',
                      'Group Personal Accident'):
            with self.subTest(token=token):
                self.assertIsNotNone(
                    pa_guard.flag_for(self._record(type_of_policy=token)))

    def test_the_flag_reads_every_naming_field(self):
        # The health file carries plan names in `type_of_policy` today, but
        # PA may arrive in the plan name, the sub type or the segment.
        cases = (
            dict(type_of_policy='Family',
                 attrs={'plan_name': 'Smart Personal Accident'}),
            dict(type_of_policy='Family',
                 attrs={'plan_sub_type': 'PA'}),
            dict(type_of_policy='Family', segment='Accident'),
            dict(type_of_policy='Family', plan_type='PA Fresh'),
        )
        for case in cases:
            with self.subTest(case=case):
                self.assertIsNotNone(pa_guard.flag_for(self._record(**case)))

    def test_ordinary_health_business_is_never_touched(self):
        # 'Sarvah Param' contains 'Pa' inside a word; 'Health QuBE - Super
        # Saver' has neither token. Neither is PA business.
        for token in ('Family', 'Individual', 'Sarvah Param', 'Elevate',
                      'Health QuBE - Super Saver', 'Care Supreme'):
            with self.subTest(token=token):
                self.assertIsNone(
                    pa_guard.flag_for(self._record(type_of_policy=token)))

    def test_an_sme_group_pa_policy_is_not_this_guards_business(self):
        # GPA takes the SME grid (2026-08-26). Its gate is the sub-line
        # entry: no entry, no cell, HOLD there - never a health question.
        self.assertIsNone(pa_guard.flag_for(self._record(
            type_of_policy='Group Personal Accident',
            product=models.ProductLine.SME)))

    def test_a_zero_rate_record_is_the_zero_sweeps_business(self):
        # s102 review (silent-pay lens): a code-change PA renewal is NIL by
        # the blessed C6 rule - rate 0, no cell. It pays nothing on any row,
        # so it is not a wrong-row finding; before this it was re-held on
        # every run with a reason naming a candidate reading or a rule.
        record = self._record(cell=False)
        record.rate_used = Decimal('0')
        record.gross_referral = Decimal('0.00')
        record.final_referral = Decimal('0.00')
        record.tds_amount = Decimal('0.00')
        record.net_payable = Decimal('0.00')
        record.save()
        self.assertIsNone(pa_guard.flag_for(record))

    def test_a_hold_is_not_a_finding(self):
        self.assertIsNone(pa_guard.flag_for(self._record(
            status=models.CommissionStatus.HOLD)))

    def test_sweep_lists_findings_only(self):
        finding = self._record()
        self._record(type_of_policy='Family')
        self._record(rate_row=pa_guard.PA_ROW_TOKEN)
        out = pa_guard.sweep(models.CommissionRecord.objects.all())
        self.assertEqual(out['totals']['policies'], 1)
        self.assertEqual(out['rows'][0]['record_id'], finding.pk)
        self.assertEqual(out['rows'][0]['rate_row'], 'ROW_ACME')


class HealthPaSegmentRowTests(TestCase):
    """PA-1 / D-60: a health policy whose SEGMENT is the PA segment prices
    on ROW_PA through an ordinary membership refinement, and the guard
    finds it settled. Everything else the guard used to hold, it still
    holds - the predicate is unchanged."""

    ACME = 'Acme Health Insurance Company Ltd'

    def setUp(self):
        from core.tests_engine import seed_full_config
        from core.tests_rate_resolver import make_table
        seed_full_config()
        self.partner = make_partner('PA Row Partner',
                                    partner_type=models.PartnerType.TYPE_1,
                                    gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        slab, _ = models.PartnerSlab.objects.get_or_create(
            code='TYPE_1', defaults=dict(label='Slab TYPE_1'))
        self.partner.partner_slab = slab
        self.partner.save(update_fields=['partner_slab'])
        # Two cells on the row dimension: the insurer's ordinary row and
        # the grid's own PA block - and a membership table that maps the
        # insurer to its ordinary row PLUS the PA refinement, exactly the
        # pair grid_name_maps declares for every health insurer.
        make_health_cell('ROW_ACME', '10')
        make_health_cell('ROW_PA', '12')
        make_table(product=models.ProductLine.HEALTH, name='health_rate_row',
                   source_field='insurer', month=JUL,
                   entries=((self.ACME, 'ROW_ACME'),
                            (self.ACME, 'ROW_PA',
                             {'health_pa_segment': True})))
        self.insurer = make_insurer(self.ACME)
        self.batch = make_batch()

    def _policy(self, policy_no, segment, type_of_policy='Personal Accident'):
        policy = make_policy(self.partner, self.insurer, policy_no=policy_no,
                             net_premium='30000.00', batch=self.batch)
        policy.plan_type = 'Fresh'
        policy.segment = segment
        policy.product_attributes = {'type_of_policy': type_of_policy}
        policy.save(update_fields=['plan_type', 'segment',
                                   'product_attributes'])
        return policy

    def _resolve(self, policy):
        from core import rate_resolver
        return rate_resolver.resolve_rate(policy, as_of=JUL)

    def test_the_pa_segment_prices_on_the_pa_row(self):
        for i, spelling in enumerate(('Health-PA', 'Health - PA',
                                      'health -PA', 'Health- PA',
                                      'HEALTH-PA')):
            result = self._resolve(self._policy('PA-SEG-%d' % i, spelling))
            self.assertFalse(result.is_hold, (
                spelling, result.hold_reason,
                (result.applied_rules or {}).get('dimensions')))
            self.assertEqual(result.rate, Decimal('12'), spelling)
            self.assertEqual(result.cell.key['rate_row'], 'ROW_PA', spelling)

    def test_the_pa_segment_is_the_settled_case_for_the_guard(self):
        from core import pa_guard
        policy = self._policy('PA-SEG-OK', 'Health-PA')
        calc_runs.run_cycle(JUL)
        record = policy.commission_record
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.rate_used, Decimal('12.0000'))
        self.assertIsNone(pa_guard.flag_for(record))

    def test_a_blank_segment_is_decidably_not_pa(self):
        """THE LINE THAT PROTECTS THE 55. The PA refinement sits beside the
        ordinary entry for every insurer; a policy whose segment was never
        captured must find it decidably False - the ordinary row wins as
        before - not undecidable, which would hold the whole health book."""
        result = self._resolve(self._policy('PA-SEG-BLANK', '', 'Family'))
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.cell.key['rate_row'], 'ROW_ACME')

    def test_ordinary_health_business_still_takes_its_own_row(self):
        result = self._resolve(self._policy('PA-SEG-HEALTH', 'Health',
                                            'Family'))
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('10'))
        self.assertEqual(result.cell.key['rate_row'], 'ROW_ACME')

    def test_a_blank_segment_pa_policy_is_still_caught_by_the_guard(self):
        """The backstop the rule retires from the happy path but not from
        the run: a PA policy whose segment cell is blank prices on the
        ordinary row and the guard holds it off the naming fields."""
        from core import pa_guard
        policy = self._policy('PA-SEG-BLANK-PA', '', 'Personal Accident')
        calc_runs.run_cycle(JUL)
        record = policy.commission_record
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertTrue(record.hold_reason.startswith(
            calc_runs.PA_ROW_HOLD_PREFIX))
        self.assertIsNotNone(pa_guard.flag_for)

    def test_an_insurer_with_no_pa_pair_holds_on_no_membership(self):
        other = make_insurer('Other Health Insurance Co')
        policy = make_policy(self.partner, other, policy_no='PA-SEG-OTHER',
                             net_premium='30000.00', batch=self.batch)
        policy.plan_type = 'Fresh'
        policy.segment = 'Health-PA'
        policy.save(update_fields=['plan_type', 'segment'])
        result = self._resolve(policy)
        self.assertTrue(result.is_hold)
        self.assertIn('no membership entry', result.hold_reason)

    def test_a_rival_refinement_ties_and_holds(self):
        """KNOWN TIE, DELIBERATE (grid_name_maps): a plan_name refinement
        and the PA refinement both refine the ordinary entry and neither
        refines the other. A policy matching both is a rival match and
        HOLDs naming both - never a silent pick."""
        table = models.MembershipTable.objects.get(
            product=models.ProductLine.HEALTH, name='health_rate_row')
        make_health_cell('ROW_ACME_PLUS', '11')
        models.MembershipEntry.objects.create(
            table=table, source_key=self.ACME, member_value='ROW_ACME_PLUS',
            match_attrs={'plan_name': 'Acme Plus'})
        policy = self._policy('PA-SEG-TIE', 'Health-PA')
        policy.product_attributes = {'type_of_policy': 'Personal Accident',
                                     'plan_name': 'Acme Plus'}
        policy.save(update_fields=['product_attributes'])
        result = self._resolve(policy)
        self.assertTrue(result.is_hold, result.rate)


class PaPairsDeclarationTests(SimpleTestCase):
    """The generated PA pairs: exactly one per declared health insurer, all
    ROW_PA, all keyed on the one total boolean, and that key used by
    nothing else."""

    def test_one_pa_pair_per_declared_health_insurer(self):
        from core import grid_name_maps
        health = [p for p in grid_name_maps.PAIRS
                  if p.table == 'health_rate_row']
        pa = [p for p in health
              if p.match_attrs == {'health_pa_segment': True}]
        sources = {p.source_key for p in health}
        self.assertEqual(len(pa), len(sources))
        self.assertEqual({p.source_key for p in pa}, sources)
        for p in pa:
            self.assertEqual(p.member_value, 'ROW_PA', p.source_key)
            self.assertEqual(p.alternatives, (), p.source_key)
            self.assertIn('D-60', p.provenance)
            self.assertIn('health -PA as a segment', p.provenance)

    def test_the_key_is_used_only_for_the_pa_row(self):
        from core import grid_name_maps
        # 2026-12-15 (VOLUME-GRIDS-1): the volume grid's own health table
        # carries the same key, for its own PA row. Two tables, one rule.
        pa_row = {'health_rate_row': 'ROW_PA', 'health_volume_row': 'VROW_PA'}
        for p in grid_name_maps.PAIRS:
            if 'health_pa_segment' in (p.match_attrs or {}):
                self.assertIn(p.table, pa_row)
                flag = p.match_attrs['health_pa_segment']
                self.assertIsInstance(flag, bool)
                if flag:
                    self.assertEqual(p.member_value, pa_row[p.table])
                else:
                    # D-82 (2026-10-07, RECALIBRATED): a pair may say it is
                    # NOT about PA policies, so it is no rival of the PA
                    # entry. It must then keep off the PA row entirely.
                    self.assertNotIn(
                        pa_row[p.table],
                        (p.member_value,) + tuple(p.alternatives))


class RunSitePaHoldTests(TestCase):
    """calc_runs turns a finding into a HOLD at the ONLY production run site
    - the engine's arithmetic is untouched (seam (a)); what changes is what
    the platform does with a figure that came off the wrong row."""

    def setUp(self):
        from core.tests_engine import seed_d2_cell, seed_full_config
        seed_full_config()
        self.partner = make_partner('PA Run Partner',
                                    partner_type=models.PartnerType.TYPE_1,
                                    gst=True,
                                    tds_basis=models.TdsBasis.ORGANISATION)
        slab, _ = models.PartnerSlab.objects.get_or_create(
            code='TYPE_1', defaults=dict(label='Slab TYPE_1'))
        self.partner.partner_slab = slab
        self.partner.save(update_fields=['partner_slab'])
        # The synthetic rig prices HEALTH on a {segment, insurer} cell - a
        # cell with NO rate row, exactly the ordinary-row shape the guard
        # must refuse for PA business.
        seed_d2_cell(models.ProductLine.HEALTH, 'TYPE_1', 'S',
                     'Acme Health Insurance Company Ltd', '12')
        self.insurer = make_insurer()
        self.batch = make_batch()

    def _policy(self, policy_no, type_of_policy):
        policy = make_policy(self.partner, self.insurer, policy_no=policy_no,
                             net_premium='30000.00', batch=self.batch)
        policy.plan_type = 'Fresh'
        policy.segment = 'S'
        policy.product_attributes = {'type_of_policy': type_of_policy}
        policy.save(update_fields=['plan_type', 'segment',
                                   'product_attributes'])
        return policy

    def test_pa_off_the_pa_row_is_held_with_money_nulled(self):
        policy = self._policy('PA-RUN-1', 'Personal Accident')
        summary = calc_runs.run_cycle(JUL)
        record = policy.commission_record
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertTrue(record.hold_reason.startswith(
            calc_runs.PA_ROW_HOLD_PREFIX))
        self.assertIn('not the health grid', record.hold_reason)
        self.assertIsNone(record.net_payable)
        self.assertIsNone(record.rate_used)
        # applied_rules is KEPT so the cell that produced the figure is
        # still named for whoever triages.
        self.assertEqual(record.applied_rules['cell']['rate'], '12.0000')
        self.assertEqual(summary.pa_row_held, 1)
        self.assertEqual(summary.pa_row_held_ids, [record.pk])
        self.assertEqual(summary.as_dict()['pa_row_held'], 1)

    def test_ordinary_health_business_prices_as_before(self):
        policy = self._policy('PA-RUN-2', 'Family')
        summary = calc_runs.run_cycle(JUL)
        record = policy.commission_record
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(record.rate_used, Decimal('12.0000'))
        self.assertEqual(summary.pa_row_held, 0)

    def test_a_pa_record_already_held_is_not_double_counted(self):
        # A zero-rate PA policy is held by the zero sweep FIRST; the guard
        # sees a HOLD and does nothing - one hold, one counter.
        from core.tests_engine import seed_d2_cell
        seed_d2_cell(models.ProductLine.HEALTH, 'TYPE_1', 'Z',
                     'Acme Health Insurance Company Ltd', '0')
        policy = self._policy('PA-RUN-3', 'Personal Accident')
        policy.segment = 'Z'
        policy.save(update_fields=['segment'])
        summary = calc_runs.run_cycle(JUL)
        record = policy.commission_record
        record.refresh_from_db()
        self.assertEqual(record.status, models.CommissionStatus.HOLD)
        self.assertEqual(summary.zero_held, 1)
        self.assertEqual(summary.pa_row_held, 0)
