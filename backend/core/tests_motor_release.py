"""MOTOR RELEASE (s107) - the seam-(a) act, red-proven. Runs in the
preship gate.

WHAT WAS RELEASED, under Tanish's recorded go (ledger s107 follow-on 12):
the flat product==MOTOR holds in the engine (frozen region) and the
resolver's STEP 0 are gone. In their place, three derivations - all
declared single-source data, all holding per-gap with the gap named:
  1. vehicle_row derives from vehicle_type + type_of_policy + insurer
     (motor_vehicle_rows - measured spellings of the real July book);
  2. the insurer CATEGORY resolves through grid_name_maps' declared motor
     pairs (the book's own Cat A / Cat B keys);
  3. the OD/TP BASIS gates against the versioned MotorBasisRule matrix,
     the grid cell's own stored basis must AGREE, and an OD row
     multiplies the rate by od_amount - never net premium.

Fixtures are SYNTHETIC. The golden figures are hand-derived from the
blessed formula (D-05/D-06): gross = base x rate% / (1 + gst%), quantized
ROUND_HALF_UP at the end.
"""
from datetime import date
from decimal import Decimal

from django.test import SimpleTestCase, TestCase

from core import (engine, grid_name_maps, models, motor_basis,
                  motor_vehicle_rows, rate_resolver)
from core.tests_rate_resolver import (CYCLE, make_cell, make_dim,
                                      make_partner, make_policy, make_slab,
                                      make_table, make_version, seed_config)

M = models.ProductLine.MOTOR
GO_DIGIT = 'Go Digit General Insurance Limited'
INDUSIND = 'IndusInd General Insurance'
TATA = 'Tata AIG General Insurance Company Limited'


class RawMapTests(SimpleTestCase):
    """The declared spellings ARE the July book's - all 8 policy-type and
    all 3 vehicle-type spellings measured 2026-08-31, nothing else."""

    def test_every_measured_policy_type_spelling_maps(self):
        for raw, want in (
                ('Bundle', 'BUNDLE'),
                ('OD', 'OD'),
                ('Own Damage - 1 year OD', 'OD'),
                ('Own Damage - 1 year  OD', 'OD'),   # the double space
                ('Comprehensive', 'PACKAGE_COMPREHENSIVE'),
                ('Comprehensive - 1 year OD and 1 year TP',
                 'PACKAGE_COMPREHENSIVE'),
                ('TP', 'TP'),
                ('Third Party - 1 year TP', 'TP')):
            from core import normalize
            token = motor_vehicle_rows.RAW_POLICY_TYPES.get(
                normalize.normalize_token(raw))
            self.assertEqual(token, want, raw)

    def test_an_unmeasured_spelling_is_not_guessed(self):
        self.assertNotIn('LIABILITY ONLY',
                         motor_vehicle_rows.RAW_POLICY_TYPES)


class DeriveVehicleRowTests(TestCase):
    def setUp(self):
        self.partner = make_partner()

    def policy(self, vt, top, insurer=TATA, **kw):
        p = make_policy(self.partner, product=M, insurer=insurer,
                        attrs={'type_of_policy': top}, **kw)
        p.vehicle_type = vt
        p.save(update_fields=['vehicle_type'])
        return p

    def test_the_july_books_own_combinations(self):
        for vt, top, insurer, want in (
                ('PVT - 4W', 'Comprehensive', TATA, 'PVT4W_OD_BUNDLE_COMP'),
                ('PVT - 4W', 'Bundle', TATA, 'PVT4W_OD_BUNDLE_COMP'),
                ('PVT - 4W', 'Third Party - 1 year TP', TATA,
                 'PVT4W_TP_ONLY'),
                ('PVT - 2W', 'Own Damage - 1 year OD', TATA,
                 'PVT2W_OD_BUNDLE_COMP'),
                ('PVT - 2W', 'TP', TATA, 'PVT2W_TP_ONLY'),
                ('CV - GCV', 'Comprehensive - 1 year OD and 1 year TP',
                 GO_DIGIT, 'CV_GCV_GO_DIGIT'),
                ('CV - GCV', 'TP', TATA, 'CV_GCV_TATA_RELIANCE')):
            present, token, why = motor_vehicle_rows.derive_vehicle_row(
                self.policy(vt, top, insurer))
            self.assertTrue(present, why)
            self.assertEqual(token, want, (vt, top, insurer))

    def test_go_digit_two_wheeler_tp_holds_naming_both_rows(self):
        """6 real July policies; no plan name or make picks between the
        book's two rows - held, never guessed."""
        present, token, why = motor_vehicle_rows.derive_vehicle_row(
            self.policy('PVT - 2W', 'Third Party - 1 year TP', GO_DIGIT))
        self.assertFalse(present)
        self.assertIn('Motor Bike', why)
        self.assertIn('TWO book rows', why)

    def test_indusind_cv_gcv_still_holds_after_the_category_answer(self):
        """D-56 gave IndusInd its CATEGORY; this hold is the VEHICLE ROW
        and survives it. The book's only GCV rows are 'Tata, Reliance',
        'Go Digit, Royal' and the catch-all, and whether IndusInd is the
        'Reliance' of that row is a question about the ROW, which she has
        not been asked. Naming the category never widened a row."""
        present, token, why = motor_vehicle_rows.derive_vehicle_row(
            self.policy('CV - GCV', 'TP', INDUSIND))
        self.assertFalse(present)
        self.assertIn('Reliance', why)

    def test_an_unlisted_cv_insurer_takes_the_books_catch_all(self):
        present, token, _w = motor_vehicle_rows.derive_vehicle_row(
            self.policy('CV - GCV', 'TP',
                        'Bajaj Allianz General Insurance Company Limited'))
        self.assertTrue(present)
        self.assertEqual(token, 'CV_GCV_OTHER')

    def test_a_blank_vehicle_type_holds_with_the_reason(self):
        present, _t, why = motor_vehicle_rows.derive_vehicle_row(
            self.policy('', 'TP'))
        self.assertFalse(present)
        self.assertIn('vehicle_type is blank', why)


def motor_grid(slab=None, rate='16', token='PVT4W_OD_BUNDLE_COMP',
               basis=models.RateBasis.OD, with_category=True):
    """A minimal ACTIVE synthetic motor grid: one cell keyed on
    vehicle_row (+ category when with_category), dims wired like
    production (vehicle_row EXACT/derived; category SCOPE over
    motor_insurer_category)."""
    slab = slab or make_slab()
    version = make_version(product=M, slab=slab)
    make_dim(product=M, name='vehicle_row', source_ref='vehicle_row',
             weight=2)
    key = {'vehicle_row': token}
    if with_category:
        make_dim(product=M, name='category',
                 kind=models.DimensionMatchKind.SCOPE,
                 source_ref='motor_insurer_category', weight=3,
                 group_weight=1)
        make_table(product=M, name='motor_insurer_category',
                   source_field='insurer',
                   entries=((TATA, 'CAT_A'),))
        key['category'] = 'CAT_A'
    make_cell(version, key, rate, basis=basis)
    return slab, version


class EngineMotorMoneyTests(TestCase):
    """The frozen-region release itself: base selection, the matrix gate,
    and the disagreement hold - golden figures hand-derived."""

    def setUp(self):
        seed_config()
        self.slab, self.version = motor_grid()
        motor_basis.load_motor_basis_matrix(date(2026, 6, 1))
        self.partner = make_partner(slab=self.slab)

    def motor_policy(self, vt='PVT - 4W', top='Comprehensive',
                     insurer=TATA, net='12000.00', od='5000.00'):
        p = make_policy(self.partner, product=M, insurer=insurer,
                        net=net, od_amount=od,
                        attrs={'type_of_policy': top})
        p.vehicle_type = vt
        p.save(update_fields=['vehicle_type'])
        return p

    def test_an_od_basis_row_computes_from_od_amount(self):
        """gross = 5000 x 16% / 1.18 = 677.9661... -> 677.97 - the OD
        amount, NOT the 12000 net premium (which would give 1627.12; the
        first draft of this docstring said 1626.78, corrected by a
        refuter's hand-check)."""
        result = engine.calculate_for_policy(self.motor_policy())
        self.assertEqual(result.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(result.gross_referral, Decimal('677.97'))
        self.assertEqual(result.applied_rules['motor_basis']['base_field'],
                         'od_amount')
        self.assertEqual(result.applied_rules['motor_basis']['basis'], 'OD')

    def test_a_gst_inclusive_od_amount_holds_never_prices(self):
        """Refuter s107 (REAL, Rs 742.46 live): 3 July policies store
        od_amount = net x 1.18 - the GST-INCLUSIVE figure. An ex-GST OD
        component can never exceed the net premium it is part of, so
        od > net HOLDS naming both figures (zero July false positives,
        measured before the gate was written)."""
        result = engine.calculate_for_policy(
            self.motor_policy(net='3298.00', od='3892.00'))
        self.assertEqual(result.status, models.CommissionStatus.HOLD)
        self.assertIn('EXCEEDS', result.hold_reason)
        self.assertIn('3892', result.hold_reason)
        self.assertIn('3298', result.hold_reason)

    def test_a_zero_od_amount_holds_never_mints_a_zero_record(self):
        """od == 0 on an OD-basis row is a data blank; pricing it would
        mint an all-zero CALCULATED record (the AUD-E1-002 class). The
        ENGINE's own gate is exercised via the CODE_CHANGE path, where no
        resolver belt runs before it - the refuter measured the plain
        path satisfied by the resolver's belt instead."""
        p = self.motor_policy(od='0.00')
        p.plan_type = 'Code Change'
        p.save(update_fields=['plan_type'])
        result = engine.calculate_for_policy(p)
        self.assertEqual(result.status, models.CommissionStatus.HOLD)
        self.assertIn('od_amount', result.hold_reason)

    def test_a_motor_code_change_with_a_derivable_basis_pays_nil(self):
        """Motor + CODE_CHANGE: the forced-NIL rule applies to every
        product, and the basis gate still runs (NET here) - an explicit
        0.00 CALCULATED record, never a hold, never a paying rate."""
        p = self.motor_policy(vt='PVT - 2W', top='TP')
        p.plan_type = 'Code Change'
        p.save(update_fields=['plan_type'])
        result = engine.calculate_for_policy(p)
        self.assertEqual(result.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(result.net_payable, Decimal('0.00'))
        self.assertEqual(result.rate_used, Decimal('0.00'))

    def test_a_net_basis_row_computes_from_net_premium(self):
        """2W TP: matrix says NET -> base 12000: 12000 x 16% / 1.18 =
        1627.1186... -> 1627.12 (cell reused for rate; basis NET)."""
        models.RateGridCell.objects.all().delete()
        make_cell(self.version, {'vehicle_row': 'PVT2W_TP_ONLY',
                                 'category': 'CAT_A'}, '16',
                  basis=models.RateBasis.NET)
        result = engine.calculate_for_policy(
            self.motor_policy(vt='PVT - 2W', top='TP'))
        self.assertEqual(result.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(result.gross_referral, Decimal('1627.12'))
        self.assertEqual(result.applied_rules['motor_basis']['base_field'],
                         'net_premium')

    def test_cell_vs_matrix_disagreement_holds(self):
        """The cell says NET where the matrix says OD (PVT 4W
        comprehensive) - neither side is silently trusted."""
        models.RateGridCell.objects.all().delete()
        make_cell(self.version, {'vehicle_row': 'PVT4W_OD_BUNDLE_COMP',
                                 'category': 'CAT_A'}, '16',
                  basis=models.RateBasis.NET)
        result = engine.calculate_for_policy(self.motor_policy())
        self.assertEqual(result.status, models.CommissionStatus.HOLD)
        self.assertIn('DISAGREEMENT', result.hold_reason)

    def test_od_basis_with_no_od_amount_holds(self):
        result = engine.calculate_for_policy(self.motor_policy(od=None))
        self.assertEqual(result.status, models.CommissionStatus.HOLD)
        self.assertIn('od_amount', result.hold_reason)

    def test_an_unloaded_matrix_holds(self):
        models.MotorBasisRule.objects.all().delete()
        result = engine.calculate_for_policy(self.motor_policy())
        self.assertEqual(result.status, models.CommissionStatus.HOLD)
        self.assertIn('motor basis', result.hold_reason.lower())

    def test_an_uncategorised_insurer_still_holds(self):
        """Bajaj is on neither book list (Pooja's open ask): its category
        never resolves, the CAT_A cell is blocked, and the record holds -
        the release must not have widened what prices."""
        result = engine.calculate_for_policy(
            self.motor_policy(
                insurer='Bajaj Allianz General Insurance Company Limited'))
        self.assertEqual(result.status, models.CommissionStatus.HOLD)

    def test_a_non_motor_od_cell_is_still_refused(self):
        """The tightened defence-in-depth: OD basis outside motor remains
        a refusal, release or no release. The policy carries an od_amount
        so the RESOLVER's own od-presence belt passes and the ENGINE's
        motor-only refusal is the one proven here."""
        slab2 = make_slab('SLAB_H')
        v = make_version(product=models.ProductLine.HEALTH, slab=slab2)
        make_cell(v, {}, '10', basis=models.RateBasis.OD)
        partner2 = make_partner(name='P2', slab=slab2)
        result = engine.calculate_for_policy(
            make_policy(partner2, product=models.ProductLine.HEALTH,
                        od_amount='3000'))
        self.assertEqual(result.status, models.CommissionStatus.HOLD)
        self.assertIn('motor-only', result.hold_reason)


class MotorSpecDeclarationTests(SimpleTestCase):
    """The parse spec must DECLARE the derived source_ref: a future motor
    grid load that recreated the dimension without it would silently
    re-open the seven-week hole this release closed (a vehicle_row with
    an empty source_ref made every motor policy underivable, D-03 gate 4)."""

    def test_the_spec_declares_the_derived_source_ref(self):
        from core import grid_parse_specs
        dim = grid_parse_specs._MOTOR_DIMENSIONS['vehicle_row']
        self.assertEqual(dim.get('source_ref'), 'vehicle_row')

    def test_every_emittable_token_is_a_spec_row_token(self):
        """THE PARALLEL-LIST GUARD (refuter s107): motor_vehicle_rows'
        emittable tokens and grid_parse_specs' row vocabulary are two
        recordings of the same fact. A spec rename without the map would
        silently turn every priced motor row into a hold - this pin makes
        it a red test instead."""
        from core import grid_parse_specs
        spec_tokens = {token for _l, token, _b, _m
                       in grid_parse_specs._MOTOR_ROWS_85.values()}
        emittable = ({'PVT4W_TP_ONLY', 'PVT4W_OD_BUNDLE_COMP',
                      'PVT2W_OD_BUNDLE_COMP', 'PVT2W_TP_ONLY'}
                     | set(motor_vehicle_rows._CV_GCV_BY_INSURER.values())
                     | {motor_vehicle_rows._CV_GCV_OTHER})
        self.assertEqual(emittable - spec_tokens, set())


class MotorPairsDeclarationTests(SimpleTestCase):
    """The declared motor aliases: only legal tokens, only the book's two
    categories, the four insurers Pooja answered carrying CAT_A with her
    mail on the pair, and 'Shriram' still OUT."""

    ANSWERED_CAT_A = ('Bajaj Allianz General Insurance Company Limited',
                      'Zuno General Insurance Ltd',
                      'IndusInd General Insurance',
                      'Universal Sompo General Insurance Company Limited')

    def motor_pairs(self):
        return [p for p in grid_name_maps.PAIRS
                if p.table == 'motor_insurer_category']

    def test_sixteen_pairs_all_category_tokens(self):
        """RECALIBRATED three times: 12 -> 11 (the Shriram pair DROPPED -
        the 70 book's own Cat A list omits 'Sriram' and one
        product-scoped table serves both slabs), 11 -> 12 (the
        HOSTED-canonical Royal Sundaram twin ADDED after the first live
        re-calc measured hosted pricing 77 where local priced 82 - the
        five divergent records were hosted's Royal motor policies
        holding on category; the _HEALTH_S81_HOSTED precedent), and
        12 -> 16 (MOTORCAT-1 / D-56: Pooja answered the standing
        category ask on 2026-09-03)."""
        pairs = self.motor_pairs()
        self.assertEqual(len(pairs), 16)
        self.assertIn('Royal Sundaram',
                      {p.source_key for p in pairs})
        for p in pairs:
            self.assertIn(p.member_value, ('CAT_A', 'CAT_B'), p.source_key)
            self.assertEqual(p.alternatives, (), p.source_key)

    def test_the_four_answered_insurers_are_cat_a(self):
        """D-56. Every one of them is on NEITHER of the book's row-4
        lists, so these four pairs are the only motor pairs whose
        CATEGORY comes from correspondence rather than the sheet."""
        by_source = {p.source_key: p for p in self.motor_pairs()}
        for name in self.ANSWERED_CAT_A:
            self.assertIn(name, by_source)
            self.assertEqual(by_source[name].member_value, 'CAT_A', name)
            self.assertEqual(by_source[name].match_attrs, {}, name)

    def test_each_answered_pair_carries_her_words_and_the_decision(self):
        """The provenance is the whole safety of these four: a reader who
        cannot see the category in the book must be able to see WHERE it
        came from without leaving the file."""
        by_source = {p.source_key: p for p in self.motor_pairs()}
        for name in self.ANSWERED_CAT_A:
            why = by_source[name].provenance
            self.assertIn('D-56', why, name)
            self.assertIn('2026-09-03', why, name)
            self.assertIn('We take them in Cat A.', why, name)
            self.assertIn('NEITHER book row-4 list', why, name)

    def test_shriram_is_still_absent(self):
        sources = {p.source_key for p in self.motor_pairs()}
        # Refuter s107: the 70 book's Cat A list has no 'Sriram' - a
        # slab-agnostic pair would guess. Her 2026-09-03 answer named four
        # insurers and Shriram was not one of them.
        self.assertNotIn('Shriram General Insurance Company Limited',
                         sources)


class SurfacePropagationTests(TestCase):
    """Refuter s107: the release changed what the money IS; these pin the
    surfaces that SAY what it is - the basis label, the drawer's chain
    base, the approval re-derivation, and the activation command's own
    words. Every one was measured stale before this round."""

    def setUp(self):
        seed_config()
        self.slab, self.version = motor_grid()
        motor_basis.load_motor_basis_matrix(date(2026, 6, 1))
        self.partner = make_partner(slab=self.slab)
        p = make_policy(self.partner, product=M, insurer=TATA,
                        net='12000.00', od_amount='5000.00',
                        attrs={'type_of_policy': 'Comprehensive'})
        p.vehicle_type = 'PVT - 4W'
        p.save(update_fields=['vehicle_type'])
        self.record = engine.record_commission(p)
        self.assertEqual(self.record.status,
                         models.CommissionStatus.CALCULATED)

    def test_the_basis_label_names_the_base_the_engine_used(self):
        from core import payouts
        self.assertEqual(payouts.calc_basis_label(self.record),
                         'OD premium (finance 1.3)')
        held = models.CommissionRecord(
            policy=self.record.policy,
            status=models.CommissionStatus.HOLD, applied_rules={})
        self.assertEqual(payouts.calc_basis_label(held),
                         'Unresolved (OD vs TP)')

    def test_the_drawer_chain_starts_at_the_true_base(self):
        from core import serializers as ser
        data = ser.PayoutDetailSerializer(self.record).data
        self.assertEqual(data['calc_base'],
                         {'field': 'od_amount', 'label': 'OD premium',
                          'value': '5000.00'})
        self.assertEqual(data['calc_basis'], 'OD premium (finance 1.3)')

    def test_approvals_rederive_from_the_records_own_base(self):
        """figures_off_formula must foot an od-base record - the old
        net-premium re-derivation would refuse every edited motor record
        forever at final APPROVE (the coupling PROPAGATION_MAP warned
        about, taught this round)."""
        from core import approvals
        self.assertEqual(approvals.figures_off_formula(self.record), [])

    def test_grid_activate_no_longer_blames_a_retired_deferral(self):
        from io import StringIO

        from django.core.management import call_command
        slab_ga = make_slab('SLAB_GA')
        make_version(product=M, slab=slab_ga,
                     status=models.GridVersionStatus.DRAFT,
                     month=date(2026, 8, 1))
        # A non-motor draft so the command proceeds to its LEFT-DRAFT
        # warning loop (motor alone raises 'no DRAFT versions').
        make_version(product=models.ProductLine.HEALTH, slab=slab_ga,
                     status=models.GridVersionStatus.DRAFT,
                     month=date(2026, 8, 1))
        out = StringIO()
        call_command('grid_activate', '--month', '2026-08-01',
                     stdout=out, stderr=out)
        text = out.getvalue()
        self.assertNotIn('D-2', text)
        self.assertIn('include-motor', text)


class ResolverMotorReleaseTests(TestCase):
    """STEP 0's refusal is gone: a motor policy with a full synthetic grid
    RESOLVES; one with gaps holds per-gap with the gap named."""

    def setUp(self):
        seed_config()
        self.slab, self.version = motor_grid()
        self.partner = make_partner(slab=self.slab)

    def test_motor_resolves_with_a_full_grid(self):
        p = make_policy(self.partner, product=M, insurer=TATA,
                        od_amount='4000', attrs={'type_of_policy': 'OD'})
        p.vehicle_type = 'PVT - 4W'
        p.save(update_fields=['vehicle_type'])
        result = rate_resolver.resolve_rate(p, as_of=CYCLE)
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('16'))
        self.assertEqual(result.basis, str(models.RateBasis.OD))

    def test_the_go_digit_ambiguity_reason_reaches_the_hold(self):
        p = make_policy(self.partner, product=M, insurer=GO_DIGIT,
                        attrs={'type_of_policy': 'TP'})
        p.vehicle_type = 'PVT - 2W'
        p.save(update_fields=['vehicle_type'])
        result = rate_resolver.resolve_rate(p, as_of=CYCLE)
        self.assertTrue(result.is_hold)
        self.assertIn('Motor Bike', result.hold_reason)
