"""LIFE-PPT-1 - the spec carries Pooja's 2026-08-07 answer (Life PPT 1-4
takes the PPT 5 slab, all months including July), and the band-scheme
supersede path exists so a corrected scheme can actually LAND (before it,
BandScheme.is_archived had no writer anywhere and the loader's
differing-scheme refusal made the answer unappliable).

Red-proof shape: reverting grid_parse_specs.py alone turns the spec pin
and the resolution test RED (ppt=3 falls back into the deliberate gap);
reverting grid_loader.py alone turns the supersede/ensure tests RED (the
functions do not exist).
"""
from datetime import date
from decimal import Decimal

from django.test import TestCase

from core import grid_loader, grid_parse_specs, models

MONTH = date(2026, 7, 1)
L = models.ProductLine.LIFE


def life_ppt_sspec():
    return grid_parse_specs._life_block()['band_schemes'][0]


class LifePptSpecTests(TestCase):
    """The declared spec IS the answer (config, not code - but the spec
    is the single declared source the loader persists from)."""

    def test_ppt_1_to_4_take_the_ppt_5_slab(self):
        ppt5 = [i for i in life_ppt_sspec()['intervals']
                if i['label'] == 'PPT_5']
        self.assertEqual(len(ppt5), 1)
        self.assertEqual(ppt5[0]['lower'], '1')
        self.assertTrue(ppt5[0]['lower_inclusive'])
        self.assertEqual(ppt5[0]['upper'], '5')
        self.assertTrue(ppt5[0]['upper_inclusive'])

    def test_ppt_zero_keeps_its_own_row(self):
        ppt0 = [i for i in life_ppt_sspec()['intervals']
                if i['label'] == 'PPT_0'][0]
        self.assertEqual((ppt0['lower'], ppt0['upper']), ('0', '0'))

    def test_the_bands_above_five_are_untouched(self):
        by_label = {i['label']: i for i in life_ppt_sspec()['intervals']}
        self.assertEqual(by_label['PPT_6']['lower'], '6')
        self.assertEqual(by_label['PPT_10_14']['upper'], '14')
        self.assertIsNone(by_label['PPT_15_PLUS']['upper'])


class EnsureBandSchemeTests(TestCase):
    """The extracted loader path: create + audit, skip-if-identical,
    refuse-if-different - byte-for-byte the semantics the load loop had."""

    def test_creates_and_audits_a_missing_scheme(self):
        scheme, created = grid_loader.ensure_band_scheme(
            None, L, MONTH, life_ppt_sspec())
        self.assertTrue(created)
        self.assertEqual(scheme.intervals.count(),
                         len(life_ppt_sspec()['intervals']))
        row = models.AuditLog.objects.filter(
            action='BAND_SCHEME_CREATED', entity_id=str(scheme.pk)).first()
        self.assertIsNotNone(row)

    def test_an_identical_scheme_is_a_skip(self):
        grid_loader.ensure_band_scheme(None, L, MONTH, life_ppt_sspec())
        scheme, created = grid_loader.ensure_band_scheme(
            None, L, MONTH, life_ppt_sspec())
        self.assertFalse(created)
        self.assertEqual(models.BandScheme.objects.filter(
            product=L, dimension_name='ppt_band',
            is_archived=False).count(), 1)

    def test_a_differing_scheme_refuses_loudly(self):
        grid_loader.ensure_band_scheme(None, L, MONTH, life_ppt_sspec())
        changed = dict(life_ppt_sspec())
        changed['intervals'] = [
            dict(i, upper='7') if i['label'] == 'PPT_5' else i
            for i in changed['intervals']]
        with self.assertRaisesMessage(ValueError, 'DIFFERENT'):
            grid_loader.ensure_band_scheme(None, L, MONTH, changed)


class SupersedeBandSchemeTests(TestCase):
    """The missing writer: BandScheme.is_archived gains its ONE audited
    path, and the supersede-then-recreate act becomes possible."""

    def _make_old_scheme(self):
        # The pre-answer shape: PPT_5 = [5,5] (what both live databases
        # held before the act).
        old = dict(life_ppt_sspec())
        old['intervals'] = [
            dict(i, lower='5') if i['label'] == 'PPT_5' else i
            for i in old['intervals']]
        scheme, _ = grid_loader.ensure_band_scheme(None, L, MONTH, old)
        return scheme

    def test_supersede_archives_and_audits_with_the_reason(self):
        scheme = self._make_old_scheme()
        grid_loader.supersede_band_scheme(
            None, L, 'ppt_band', MONTH, 'Pooja 2026-08-07 item 2')
        scheme.refresh_from_db()
        self.assertTrue(scheme.is_archived)
        row = models.AuditLog.objects.filter(
            action='BAND_SCHEME_SUPERSEDED',
            entity_id=str(scheme.pk)).first()
        self.assertIsNotNone(row)
        self.assertEqual(row.after_values['reason'],
                         'Pooja 2026-08-07 item 2')
        # The outgoing intervals ride the audit row - the trail must show
        # what the scheme SAID before it was retired.
        self.assertTrue(any(iv[0] == 'PPT_5'
                            for iv in row.before_values['intervals']))

    def test_supersede_then_ensure_lands_the_corrected_scheme(self):
        self._make_old_scheme()
        grid_loader.supersede_band_scheme(
            None, L, 'ppt_band', MONTH, 'Pooja 2026-08-07 item 2')
        fresh, created = grid_loader.ensure_band_scheme(
            None, L, MONTH, life_ppt_sspec())
        self.assertTrue(created)
        ppt5 = fresh.intervals.get(label='PPT_5')
        self.assertEqual(ppt5.lower, Decimal('1'))
        self.assertEqual(models.BandScheme.objects.filter(
            product=L, dimension_name='ppt_band',
            is_archived=False).count(), 1)

    def test_a_blank_reason_is_refused(self):
        self._make_old_scheme()
        with self.assertRaisesMessage(ValueError, 'reason'):
            grid_loader.supersede_band_scheme(
                None, L, 'ppt_band', MONTH, '  ')

    def test_nothing_active_is_refused(self):
        with self.assertRaisesMessage(ValueError, 'nothing to supersede'):
            grid_loader.supersede_band_scheme(
                None, L, 'ppt_band', MONTH, 'some reason')


class LifePptResolutionTests(TestCase):
    """End to end through the REAL resolver with the REAL declared spec:
    a PPT-3 Life policy prices on the PPT_5 column. Under the pre-answer
    spec this exact setup HOLDs on the band gap - the red half of the
    proof."""

    def setUp(self):
        from core.tests_rate_resolver import (PRIOR, make_cell, make_dim,
                                              make_partner, make_policy,
                                              make_slab, make_version,
                                              seed_config)
        seed_config(month=PRIOR)
        self.slab = make_slab()
        self.partner = make_partner(slab=self.slab)
        self.version = make_version(product=L, slab=self.slab,
                                    month=MONTH)
        make_dim(product=L, name='business_type', source_ref='plan_type',
                 weight=2, required=True)
        make_dim(product=L, name='ppt_band',
                 kind=models.DimensionMatchKind.BAND, source_ref='',
                 weight=1)
        grid_loader.ensure_band_scheme(None, L, MONTH, life_ppt_sspec())
        make_cell(self.version,
                  {'business_type': 'FRESH', 'ppt_band': 'PPT_5'}, '17.5')
        make_cell(self.version,
                  {'business_type': 'FRESH', 'ppt_band': 'PPT_0'}, '2')
        self._make_policy = make_policy

    def _resolve(self, ppt):
        from core import rate_resolver
        policy = self._make_policy(self.partner, product=L,
                                   issue_date=MONTH)
        policy.ppt = ppt
        policy.save(update_fields=['ppt'])
        return rate_resolver.resolve_rate(policy, as_of=MONTH)

    def test_ppt_3_prices_on_the_ppt_5_cell(self):
        result = self._resolve(3)
        self.assertFalse(result.is_hold,
                         getattr(result, 'hold_reason', ''))
        self.assertEqual(result.rate, Decimal('17.5'))

    def test_ppt_0_keeps_its_own_cell(self):
        result = self._resolve(0)
        self.assertFalse(result.is_hold,
                         getattr(result, 'hold_reason', ''))
        self.assertEqual(result.rate, Decimal('2'))


class LifePptFieldTruthTests(TestCase):
    """The stored field's own description must state the APPLIED rule, not
    the 2026-07-11 position it superseded (the 08-07 answer log flagged
    the stale text) - and the migration that carries that text must be
    in step with the model, in BOTH directions (a model edit without its
    migration, or a migration without its model edit, is a drift the
    suite had no check for until this test)."""

    def test_policy_ppt_help_text_states_the_applied_rule(self):
        text = models.Policy._meta.get_field('ppt').help_text
        self.assertIn('PPT 1-4', text)
        self.assertIn('PPT 5 slab', text)
        self.assertNotIn('0-4 all bin', text)

    def test_migrations_are_in_step_with_models(self):
        from django.core.management import call_command
        try:
            call_command('makemigrations', 'core', '--check', '--dry-run',
                         verbosity=0)
        except SystemExit as exc:
            self.fail('models and migrations disagree - makemigrations '
                      '--check exited %r; write the migration.' % exc.code)
