"""Commission-engine behavior tests (Sprint 1, sign-off seam (a)).

Runs inside the preship behavior gate (scripts/behavior_gate.py). Proves the
BLESSED calculation logic:
  - the full chain reproduces hand-computed synthetic goldens to the paise;
  - the back-half reproduces REAL (de-identified) May-2026 figures to within
    a paise (the real spreadsheet is the oracle);
  - every unresolved/ambiguous input routes to HOLD with NULL money + reason
    (NO SILENT WRONG PAYOUT) - motor, missing/ambiguous rate, missing config,
    renewal-hold, no cycle date;
  - config is versioned DATA: latest active value on-or-before the cycle wins,
    archived rows are ignored;
  - the GAP-S1c DB constraint rejects a CALCULATED/APPROVED record with any
    missing money field, and permits a HOLD record with NULL money.
"""
from datetime import date
from decimal import Decimal

from django.db import IntegrityError, transaction
from django.test import SimpleTestCase, TestCase

from core import engine, models
from core.golden_commission_cases import (
    ANCHOR_TOLERANCE, REAL_BACKHALF_ANCHORS, SYNTHETIC_CASES)

MONTH = date(2026, 5, 1)
CYCLE = date(2026, 5, 15)


# --------------------------------------------------------------------------
# Fixtures / seeding helpers
# --------------------------------------------------------------------------

def seed_full_config(month=MONTH):
    """A complete, valid config set for the cycle month."""
    rows = [
        (models.ConfigKey.GST_PCT, '', '18'),
        (models.ConfigKey.TDS_PCT, models.TdsBasis.ORGANISATION, '2'),
        (models.ConfigKey.TDS_PCT, models.TdsBasis.INDIVIDUAL, '1'),
        # No TIER_PCT: the tier is baked into the per-partner-type grid rate
        # (candidate re-bless), so the engine no longer resolves a tier %.
    ]
    for key, qual, val in rows:
        models.CalcConfig.objects.create(
            key=key, qualifier=qual, value=Decimal(val),
            effective_month=month)


def seed_slab(code):
    """PartnerSlab per partner-type code (TYPE_1 / TYPE_2)."""
    slab, _ = models.PartnerSlab.objects.get_or_create(
        code=code, defaults=dict(label='Slab %s' % code))
    return slab


def seed_d2_cell(product, partner_type, segment, insurer, rate,
                 month=MONTH, status=None, key=None):
    """One ACTIVE D2 grid cell the wired engine resolves (BLESS step 6:
    the engine's rate source IS the dimensional grid). Dimensions are a
    synthetic segment+insurer pair (EXACT, open vocab); `key` overrides
    the default {segment, insurer} key when a test needs a specific
    shape. Returns (version, cell)."""
    slab = seed_slab(partner_type)
    for name, source, weight in (('segment', 'segment', 1),
                                 ('insurer', 'insurer', 2)):
        models.RateDimension.objects.get_or_create(
            product=product, name=name, is_active=True,
            defaults=dict(match_kind=models.DimensionMatchKind.EXACT,
                          source_ref=source, specificity_weight=weight))
    version, _ = models.RateGridVersion.objects.get_or_create(
        product=product, partner_slab=slab, effective_month=month,
        status=status or models.GridVersionStatus.ACTIVE,
        defaults=dict(source_ref='tests_engine synthetic'))
    cell = models.RateGridCell.objects.create(
        version=version,
        key=key if key is not None else {'segment': segment,
                                         'insurer': insurer},
        rate=Decimal(rate), basis=models.RateBasis.NET)
    return version, cell


def make_partner(name, partner_type, gst_registered, tds_basis,
                 renewal_hold=False, slab=True):
    """Partner wired to its slab via the legacy FK (partner_slabs.slab_for
    fallback arm; the dated-assignment arm is covered in
    tests_partner_slabs). slab=None leaves the partner slab-less (the
    resolver HOLD path)."""
    partner = models.Partner.objects.create(
        name=name, partner_type=partner_type, gst_registered=gst_registered,
        tds_basis=tds_basis, renewal_hold_flag=renewal_hold)
    if slab:
        partner.partner_slab = seed_slab(partner_type)
        partner.save(update_fields=['partner_slab'])
    return partner


def make_policy(partner, policy_no, product, segment, insurer,
                net_premium=Decimal('10000.00'), plan_type='Fresh',
                issue_date=CYCLE):
    return models.Policy.objects.create(
        policy_no=policy_no, partner=partner, product=product,
        segment=segment, insurer=insurer, net_premium=net_premium,
        plan_type=plan_type, issue_date=issue_date,
        source=models.PolicySource.UPLOAD)


# --------------------------------------------------------------------------
# Tier 1 - pure arithmetic against synthetic full-chain goldens (exact)
# --------------------------------------------------------------------------

class SyntheticChainArithmeticTests(SimpleTestCase):
    def test_full_chain_matches_goldens_to_the_paise(self):
        for case in SYNTHETIC_CASES:
            with self.subTest(case=case['label']):
                out = engine.compute_amounts(
                    net_premium=case['net_premium'],
                    referral_rate=case['referral_rate'],
                    tds_pct=case['tds_pct'],
                    gst_pct=case['gst_pct'],
                    gst_registered=case['gst_registered'])
                for field, expected in case['expected'].items():
                    self.assertEqual(
                        out[field], expected,
                        '%s.%s: got %s expected %s' % (
                            case['label'], field, out[field], expected))
                # Round-at-END (D-1 option a) deliberately SACRIFICES exact
                # re-sum for per-figure accuracy: each stored figure is
                # quantized from its OWN full-precision value, so a stored
                # gross+GST (or final-TDS) may differ from the stored final
                # (or net) by AT MOST one paise. Assert that bound - the old
                # exact-equality invariant is gone by design (Section 15(B);
                # Case 5 is the case that exercises it: 1830.93+329.57=2160.50
                # but final=2160.49).
                self.assertLessEqual(
                    abs(out['final_referral']
                        - (out['gross_referral'] + out['gst_amount'])),
                    Decimal('0.01'))
                self.assertLessEqual(
                    abs(out['net_payable']
                        - (out['final_referral'] - out['tds_amount'])),
                    Decimal('0.01'))

    def test_choice_values_in_goldens_are_valid_members(self):
        for case in SYNTHETIC_CASES:
            self.assertIn(case['product'], models.ProductLine.values)
            self.assertIn(case['partner_type'], models.PartnerType.values)
            self.assertIn(case['tds_basis'], models.TdsBasis.values)

    def test_rounding_is_half_up_not_bankers(self):
        # Pins the BLESSED ROUND_HALF_UP policy. gross=256.25 makes both
        # gst (256.25 * 18% = 46.125) and tds (256.25 * 2% = 5.125) EXACT
        # .xx5 half-ties. HALF_UP -> 46.13 / 5.13; banker's (HALF_EVEN) or
        # HALF_DOWN would give 46.12 / 5.12. A silent regression of engine._q
        # to another mode fails HERE (nothing else in the suite would catch
        # it - all other goldens land off a tie).
        out = engine.compute_from_gross(
            Decimal('256.25'), tds_pct=Decimal('2'),
            gst_pct=Decimal('18'), gst_registered=True)
        self.assertEqual(out['gst_amount'], Decimal('46.13'))
        self.assertEqual(out['tds_amount'], Decimal('5.13'))
        self.assertEqual(out['final_referral'], Decimal('302.38'))
        self.assertEqual(out['net_payable'], Decimal('297.25'))


# --------------------------------------------------------------------------
# Tier 2 - real de-identified back-half anchors (within a paise)
# --------------------------------------------------------------------------

class RealBackHalfAnchorTests(SimpleTestCase):
    def test_backhalf_reproduces_real_may2026_figures(self):
        self.assertTrue(REAL_BACKHALF_ANCHORS, 'anchors must not be empty')
        for a in REAL_BACKHALF_ANCHORS:
            with self.subTest(gross=str(a['gross_referral'])):
                out = engine.compute_from_gross(
                    gross_referral=a['gross_referral'],
                    tds_pct=a['tds_pct'], gst_pct=a['gst_pct'],
                    gst_registered=a['gst_registered'])
                self.assertLessEqual(abs(out['gst_amount'] - a['real_gst']),
                                     ANCHOR_TOLERANCE)
                self.assertLessEqual(abs(out['tds_amount'] - a['real_tds']),
                                     ANCHOR_TOLERANCE)
                self.assertLessEqual(abs(out['net_payable'] - a['real_net']),
                                     ANCHOR_TOLERANCE)


# --------------------------------------------------------------------------
# Full engine integration: resolve config + grid, persist, snapshot
# --------------------------------------------------------------------------

class EngineIntegrationTests(TestCase):
    def setUp(self):
        seed_full_config()

    def test_synthetic_cases_end_to_end_persisted(self):
        for i, case in enumerate(SYNTHETIC_CASES):
            with self.subTest(case=case['label']):
                seg, ins = 'Seg%d' % i, 'Insurer %d' % i
                partner = make_partner(
                    'Partner %d' % i, case['partner_type'],
                    case['gst_registered'], case['tds_basis'])
                _version, cell = seed_d2_cell(
                    case['product'], case['partner_type'], seg, ins,
                    case['referral_rate'])
                policy = make_policy(
                    partner, 'POL-%d' % i, case['product'], seg, ins,
                    net_premium=case['net_premium'])

                rec = engine.record_commission(policy)

                self.assertEqual(rec.status, models.CommissionStatus.CALCULATED)
                self.assertEqual(rec.hold_reason, '')
                for field, expected in case['expected'].items():
                    self.assertEqual(getattr(rec, field), expected)
                # Explainability snapshots persisted from the resolved config.
                self.assertEqual(rec.rate_used, case['referral_rate'])
                self.assertEqual(rec.tds_pct, case['tds_pct'])
                # D2 provenance: the CELL is the rate source; the legacy
                # flat-grid FK stays NULL on new calcs (step 6 wiring).
                self.assertEqual(rec.rate_cell_id, cell.pk)
                self.assertEqual(rec.rate_cell.rate, case['referral_rate'])
                self.assertIsNone(rec.rate_grid_id)
                self.assertTrue(rec.applied_rules)
                self.assertIn('cell', rec.applied_rules)
                self.assertEqual(rec.applied_rules['transaction_type'],
                                 'FRESH')

    def test_record_commission_is_idempotent(self):
        partner = make_partner('Solo', models.PartnerType.TYPE_1, True,
                               models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '15')
        policy = make_policy(partner, 'POL-IDEM', models.ProductLine.HEALTH,
                             'S', 'I', net_premium=Decimal('100000.00'))
        r1 = engine.record_commission(policy)
        r2 = engine.record_commission(policy)
        self.assertEqual(r1.pk, r2.pk)
        self.assertEqual(models.CommissionRecord.objects.filter(
            policy=policy).count(), 1)


# --------------------------------------------------------------------------
# HOLD routing - every unresolved/ambiguous input, NULL money + reason
# --------------------------------------------------------------------------

class HoldRoutingTests(TestCase):
    def setUp(self):
        seed_full_config()

    def _assert_held(self, rec, needle):
        self.assertEqual(rec.status, models.CommissionStatus.HOLD)
        self.assertNotEqual(rec.hold_reason, '')
        self.assertIn(needle, rec.hold_reason.lower())
        for f in ('gross_referral', 'gst_amount', 'final_referral',
                  'tds_amount', 'net_payable', 'rate_used', 'tds_pct'):
            self.assertIsNone(getattr(rec, f), '%s must be NULL on HOLD' % f)

    def test_motor_without_a_derivable_basis_holds(self):
        """RECALIBRATED s107 (refuter): this was test_motor_holds, pinning
        the flat platform hold, and after the release it stayed green
        only because the NEW basis hold happens to contain 'motor' - a
        vacuous needle. It now pins the release's actual gate: a motor
        policy with no vehicle_type cannot derive its basis-matrix cell
        and holds saying so."""
        p = make_partner('M', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.MOTOR, models.PartnerType.TYPE_1,
                     'S', 'I', '15')
        pol = make_policy(p, 'POL-M', models.ProductLine.MOTOR, 'S', 'I')
        rec = engine.record_commission(pol)
        self._assert_held(rec, 'motor basis underivable')
        self.assertIn('vehicle_type is blank', rec.hold_reason)

    def test_no_active_grid_version_holds(self):
        p = make_partner('NG', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        pol = make_policy(p, 'POL-NG', models.ProductLine.HEALTH, 'S', 'I')
        self._assert_held(engine.record_commission(pol), 'no active')

    def test_no_partner_slab_holds(self):
        p = make_partner('NS', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION, slab=None)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '15')
        pol = make_policy(p, 'POL-NS', models.ProductLine.HEALTH, 'S', 'I')
        self._assert_held(engine.record_commission(pol), 'slab')

    def test_ambiguous_cells_hold(self):
        p = make_partner('AM', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        # Force a specificity TIE: both dims at weight 1, two single-key
        # cells that each match the policy -> resolver MATCH hold.
        models.RateDimension.objects.get_or_create(
            product=models.ProductLine.HEALTH, name='insurer',
            is_active=True,
            defaults=dict(match_kind=models.DimensionMatchKind.EXACT,
                          source_ref='insurer', specificity_weight=1))
        version, _cell = seed_d2_cell(
            models.ProductLine.HEALTH, models.PartnerType.TYPE_1, 'S', 'I',
            '15', key={'segment': 'S'})
        models.RateGridCell.objects.create(
            version=version, key={'insurer': 'I'}, rate=Decimal('17'),
            basis=models.RateBasis.NET)
        pol = make_policy(p, 'POL-AM', models.ProductLine.HEALTH, 'S', 'I')
        self._assert_held(engine.record_commission(pol), 'ambiguous')

    def test_renewal_hold_partner_holds(self):
        p = make_partner('RN', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION, renewal_hold=True)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '15')
        pol = make_policy(p, 'POL-RN', models.ProductLine.HEALTH, 'S', 'I',
                          plan_type='Renewal')
        self._assert_held(engine.record_commission(pol), 'renewal')

    def test_renewal_hold_partner_but_fresh_policy_calculates(self):
        p = make_partner('RF', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION, renewal_hold=True)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '15')
        pol = make_policy(p, 'POL-RF', models.ProductLine.HEALTH, 'S', 'I',
                          net_premium=Decimal('100000.00'), plan_type='Fresh')
        rec = engine.record_commission(pol)
        self.assertEqual(rec.status, models.CommissionStatus.CALCULATED)

    def test_missing_tds_config_holds(self):
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.TDS_PCT).delete()
        p = make_partner('ND', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '15')
        pol = make_policy(p, 'POL-ND', models.ProductLine.HEALTH, 'S', 'I')
        self._assert_held(engine.record_commission(pol), 'tds')

    def test_missing_gst_config_when_registered_holds(self):
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.GST_PCT).delete()
        p = make_partner('NGST', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '15')
        pol = make_policy(p, 'POL-NGST', models.ProductLine.HEALTH, 'S', 'I')
        self._assert_held(engine.record_commission(pol), 'gst')

    def test_non_registered_partner_still_needs_gst_config_for_divisor(self):
        # Candidate re-bless (G1): the grid rate is GST-inclusive, so the ex-GST
        # base divides by (1 + GST%) for EVERY partner. A non-registered partner
        # therefore ALSO needs a GST% configured (for the divisor, not to add
        # GST back). No GST config -> HOLD, not a silently wrong base.
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.GST_PCT).delete()
        p = make_partner('NR', models.PartnerType.TYPE_1, False,
                         models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.SME, models.PartnerType.TYPE_1,
                     'S', 'I', '10')
        pol = make_policy(p, 'POL-NR', models.ProductLine.SME, 'S', 'I',
                          net_premium=Decimal('200000.00'))
        self._assert_held(engine.record_commission(pol), 'gst')

    def test_non_registered_partner_gets_base_only_no_gst_added(self):
        # With GST% configured, a non-registered partner is CALCULATED and gets
        # the ex-GST base with NO GST added back (gst_amount = 0.00).
        p = make_partner('NR2', models.PartnerType.TYPE_1, False,
                         models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.SME, models.PartnerType.TYPE_1,
                     'S', 'I', '10')
        pol = make_policy(p, 'POL-NR2', models.ProductLine.SME, 'S', 'I',
                          net_premium=Decimal('118000.00'))
        rec = engine.record_commission(pol)
        self.assertEqual(rec.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(rec.gst_amount, Decimal('0.00'))
        # base = 118000 * 10% / 1.18 = 10000.00 (divisor applies, no GST back).
        self.assertEqual(rec.gross_referral, Decimal('10000.00'))
        self.assertEqual(rec.net_payable, Decimal('9800.00'))

    def test_no_cycle_date_holds(self):
        p = make_partner('NoDate', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '15')
        pol = make_policy(p, 'POL-NODATE', models.ProductLine.HEALTH, 'S', 'I',
                          issue_date=None)
        pol.start_date = None
        pol.save()
        self._assert_held(engine.record_commission(pol), 'date')

    def _bad_config(self, **overrides):
        # A ResolvedConfig with valid defaults; override one value negative to
        # reach the ENGINE's negative guard directly (the DB rejects negative
        # config at the source, so injection is how we exercise the backup).
        base = dict(
            gst_pct=Decimal('18'),
            tds_pct={models.TdsBasis.ORGANISATION: Decimal('2'),
                     models.TdsBasis.INDIVIDUAL: Decimal('1')},
            renewal_hold_pct=Decimal('50'))
        base.update(overrides)
        return engine.ResolvedConfig(**base)

    def test_negative_gst_holds_engine_guard(self):
        p = make_partner('NEGG', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '15')
        pol = make_policy(p, 'POL-NEGG', models.ProductLine.HEALTH, 'S', 'I',
                          net_premium=Decimal('100000.00'))
        cfg = self._bad_config(gst_pct=Decimal('-18'))
        self._assert_held(engine.record_commission(pol, config=cfg), 'negative')

    def test_zero_rate_calculates_explicit_zero(self):
        # A genuine 0% referral rate yields an explicit 0.00 payout - a
        # resolved, unambiguous figure, NOT a fabricated/held number.
        p = make_partner('ZR', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '0')
        pol = make_policy(p, 'POL-ZR', models.ProductLine.HEALTH, 'S', 'I',
                          net_premium=Decimal('100000.00'))
        rec = engine.record_commission(pol)
        self.assertEqual(rec.status, models.CommissionStatus.CALCULATED)
        self.assertEqual(rec.gross_referral, Decimal('0.00'))
        self.assertEqual(rec.net_payable, Decimal('0.00'))

    def test_recompute_calculated_to_hold_nulls_stale_money(self):
        # A record that recomputes from CALCULATED to HOLD must NULL every
        # money + snapshot field - no stale numbers left on a held record.
        p = make_partner('RC', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        version, _cell = seed_d2_cell(
            models.ProductLine.HEALTH, models.PartnerType.TYPE_1, 'S', 'I',
            '15')
        pol = make_policy(p, 'POL-RC', models.ProductLine.HEALTH, 'S', 'I',
                          net_premium=Decimal('100000.00'))
        r1 = engine.record_commission(pol)
        self.assertEqual(r1.status, models.CommissionStatus.CALCULATED)
        self.assertIsNotNone(r1.net_payable)
        self.assertIsNotNone(r1.rate_cell_id)
        # Archive the only ACTIVE version -> next run finds no rate -> HOLD.
        version.status = models.GridVersionStatus.ARCHIVED
        version.save(update_fields=['status'])
        r2 = engine.record_commission(pol)
        r2.refresh_from_db()
        self.assertEqual(r2.pk, r1.pk)
        self._assert_held(r2, 'no active')
        self.assertIsNone(r2.rate_grid_id)
        self.assertIsNone(r2.rate_cell_id)
        # The HOLD's resolver provenance IS persisted (explainability).
        self.assertTrue(r2.applied_rules)


# --------------------------------------------------------------------------
# is_renewal signal
# --------------------------------------------------------------------------

class RenewalSignalTests(TestCase):
    def test_plan_type_renewal_variants(self):
        p = make_partner('RS', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        for pt, expected in (('Renewal', True), ('renewal', True),
                             (' RENEWAL ', True), ('Fresh', False),
                             ('Top Up', False), ('', False)):
            pol = models.Policy(policy_no='x', partner=p,
                                product=models.ProductLine.HEALTH,
                                insurer='I', net_premium=Decimal('1'),
                                plan_type=pt,
                                source=models.PolicySource.UPLOAD)
            self.assertEqual(engine.is_renewal(pol), expected, pt)


# --------------------------------------------------------------------------
# GAP-S1h: the transaction-type gate (BLESS step 6(iii); finance C6 +
# s24-2.9, approved 2026-07-13). 'code change' = the FIRST year of a
# renewal, which pays NIL, for ANY product; unrecognised (incl. 'Top Up'
# and blank) = HOLD, never guessed into a member.
# --------------------------------------------------------------------------

class TransactionTypeGateTests(TestCase):
    def setUp(self):
        seed_full_config()
        self.partner = make_partner(
            'TX', models.PartnerType.TYPE_1, True,
            models.TdsBasis.ORGANISATION)
        seed_d2_cell(models.ProductLine.HEALTH, models.PartnerType.TYPE_1,
                     'S', 'I', '15')

    def _rec(self, plan_type, policy_no):
        pol = make_policy(self.partner, policy_no,
                          models.ProductLine.HEALTH, 'S', 'I',
                          net_premium=Decimal('100000.00'),
                          plan_type=plan_type)
        return engine.record_commission(pol)

    def test_code_change_is_an_explicit_nil_record(self):
        for i, spelling in enumerate(('code change', 'Code Change',
                                      'code-change', ' CODE CHANGE ')):
            with self.subTest(spelling=spelling):
                rec = self._rec(spelling, 'POL-CC%d' % i)
                self.assertEqual(rec.status,
                                 models.CommissionStatus.CALCULATED)
                self.assertEqual(rec.rate_used, Decimal('0.00'))
                for field in ('gross_referral', 'gst_amount',
                              'final_referral', 'tds_amount',
                              'net_payable'):
                    self.assertEqual(getattr(rec, field), Decimal('0.00'),
                                     field)
                # NIL provenance is explicit - never a bare zero.
                gate = rec.applied_rules['transaction_gate']
                self.assertEqual(gate['transaction_type'], 'CODE_CHANGE')
                self.assertEqual(gate['outcome'], 'FORCE_NIL')
                self.assertIsNone(rec.rate_cell_id)

    def test_unrecognised_plan_type_holds(self):
        # TOPUP-APPLY-1 (s112): the bare 'Top Up' token is pinned now (next
        # test); a cell that says more than that is still unrecognised.
        for i, spelling in enumerate(('Super Top Up', 'Top Up Renewal',
                                      'Migration')):
            with self.subTest(spelling=spelling):
                rec = self._rec(spelling, 'POL-TU%d' % i)
                self.assertEqual(rec.status,
                                 models.CommissionStatus.HOLD)
                self.assertIn('transaction', rec.hold_reason.lower())
                self.assertIsNone(rec.net_payable)

    def test_bare_top_up_prices_exactly_as_fresh(self):
        # D-78 (Pooja 2026-08-07: a 'Top-up' plan type is "considered under
        # the Fresh category"). Every money field equals the Fresh record's
        # on the same premium, and the record says which type it was read as.
        fresh = self._rec('Fresh', 'POL-FRESH-REF')
        self.assertEqual(fresh.status, models.CommissionStatus.CALCULATED)
        for i, spelling in enumerate(('Top Up', 'top-up', 'TOPUP')):
            with self.subTest(spelling=spelling):
                rec = self._rec(spelling, 'POL-TOPUP%d' % i)
                self.assertEqual(rec.status,
                                 models.CommissionStatus.CALCULATED)
                for field in ('rate_used', 'gross_referral', 'gst_amount',
                              'final_referral', 'tds_amount',
                              'net_payable'):
                    self.assertEqual(getattr(rec, field),
                                     getattr(fresh, field), field)
                self.assertGreater(rec.net_payable, 0)
                self.assertEqual(rec.applied_rules['transaction_type'],
                                 'FRESH')
                self.assertFalse(engine.is_renewal(rec.policy))

    def test_blank_plan_type_holds(self):
        rec = self._rec('', 'POL-BLANK')
        self.assertEqual(rec.status, models.CommissionStatus.HOLD)
        self.assertIn('transaction', rec.hold_reason.lower())

    def test_portability_computes_normally(self):
        rec = self._rec('Port', 'POL-PORT')
        self.assertEqual(rec.status, models.CommissionStatus.CALCULATED)
        self.assertGreater(rec.net_payable, 0)
        self.assertEqual(rec.applied_rules['transaction_type'],
                         'PORTABILITY')

    def test_code_change_nil_still_needs_config(self):
        # A NIL record still snapshots real config (GAP-S1c needs tds_pct);
        # missing config HOLDs even a NIL - fail-safe consistency.
        models.CalcConfig.objects.filter(
            key=models.ConfigKey.TDS_PCT).delete()
        rec = self._rec('code change', 'POL-CCNC')
        self.assertEqual(rec.status, models.CommissionStatus.HOLD)
        self.assertIn('tds', rec.hold_reason.lower())


# --------------------------------------------------------------------------
# GAP-S1c constraint: CALCULATED needs full money; HOLD permits NULL
# --------------------------------------------------------------------------

class MoneyPresenceConstraintTests(TestCase):
    def _policy(self):
        p = make_partner('C', models.PartnerType.TYPE_1, True,
                         models.TdsBasis.ORGANISATION)
        return make_policy(p, 'POL-C', models.ProductLine.HEALTH, 'S', 'I')

    def test_calculated_with_missing_money_is_rejected(self):
        policy = self._policy()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                models.CommissionRecord.objects.create(
                    policy=policy,
                    status=models.CommissionStatus.CALCULATED,
                    net_payable=None)   # missing money -> constraint fires

    def test_hold_with_null_money_is_allowed(self):
        policy = self._policy()
        rec = models.CommissionRecord.objects.create(
            policy=policy, status=models.CommissionStatus.HOLD,
            hold_reason='some reason')
        self.assertIsNone(rec.net_payable)
        self.assertEqual(rec.status, models.CommissionStatus.HOLD)

    _FULL_MONEY = dict(
        rate_used=Decimal('15.0000'),
        gross_referral=Decimal('10500.00'), gst_amount=Decimal('1890.00'),
        final_referral=Decimal('12390.00'), tds_pct=Decimal('2.00'),
        tds_amount=Decimal('210.00'), net_payable=Decimal('12180.00'))

    def test_approved_with_full_money_is_allowed(self):
        rec = models.CommissionRecord.objects.create(
            policy=self._policy(), status=models.CommissionStatus.APPROVED,
            **self._FULL_MONEY)
        self.assertEqual(rec.status, models.CommissionStatus.APPROVED)

    def test_approved_with_missing_money_is_rejected(self):
        fields = dict(self._FULL_MONEY, net_payable=None)   # 7 of 8 present
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                models.CommissionRecord.objects.create(
                    policy=self._policy(),
                    status=models.CommissionStatus.APPROVED, **fields)


class NonNegativeConfigConstraintTests(TestCase):
    """DB-level defence: a negative rate/config value cannot even persist, so
    the engine can never see one (belt to the engine's negative HOLD guard)."""

    def test_db_rejects_negative_rategrid_rate(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                models.RateGrid.objects.create(
                    product=models.ProductLine.HEALTH, segment='S',
                    insurer='I', partner_type=models.PartnerType.TYPE_1,
                    rate=Decimal('-15.0000'), effective_month=MONTH)

    def test_db_rejects_negative_calcconfig_value(self):
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                models.CalcConfig.objects.create(
                    key=models.ConfigKey.TDS_PCT,
                    qualifier=models.TdsBasis.ORGANISATION,
                    value=Decimal('-2'), effective_month=MONTH)

    def test_db_allows_zero_rate_and_zero_value(self):
        models.RateGrid.objects.create(
            product=models.ProductLine.HEALTH, segment='S', insurer='I',
            partner_type=models.PartnerType.TYPE_1, rate=Decimal('0'),
            effective_month=MONTH)
        models.CalcConfig.objects.create(
            key=models.ConfigKey.RENEWAL_HOLD_PCT, qualifier='',
            value=Decimal('0'), effective_month=MONTH)


# --------------------------------------------------------------------------
# Config versioning: latest active on-or-before the cycle wins
# --------------------------------------------------------------------------

class ConfigVersioningTests(TestCase):
    def test_latest_effective_wins_and_archived_ignored(self):
        # Uses TDS_PCT as the keyed-config vehicle (TIER_PCT is retired from the
        # engine's resolver - the tier is baked into the grid rate now).
        key, qual = models.ConfigKey.TDS_PCT, models.TdsBasis.ORGANISATION
        models.CalcConfig.objects.create(
            key=key, qualifier=qual, value=Decimal('1.5'),
            effective_month=date(2026, 4, 1))
        models.CalcConfig.objects.create(
            key=key, qualifier=qual, value=Decimal('2'),
            effective_month=date(2026, 5, 1))
        # An archived May row with a wrong value must be ignored.
        models.CalcConfig.objects.create(
            key=key, qualifier=qual, value=Decimal('999'),
            effective_month=date(2026, 5, 1), is_archived=True)

        may = engine.resolve_config(date(2026, 5, 15))
        self.assertEqual(may.tds_pct[qual], Decimal('2'))
        apr = engine.resolve_config(date(2026, 4, 15))
        self.assertEqual(apr.tds_pct[qual], Decimal('1.5'))
        # Before any effective row -> unresolved (None -> HOLD upstream).
        pre = engine.resolve_config(date(2026, 3, 1))
        self.assertIsNone(pre.tds_pct[qual])
