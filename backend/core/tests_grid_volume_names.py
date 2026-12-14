"""VOLUME-GRIDS-1: canonical insurer names -> the volume grid's own rows.

  * STATIC, always run: every declared pair agrees with the row labels in
    grid_slab_specs; no standard health insurer is left out; the HDFC pairs
    are the standard ones re-pointed token for token.
  * THE COMMAND, always run: map_grid_names on a month with NO volume grid
    skips the volume pairs out loud and still applies the rest; with the
    table in force it applies them.
  * THE REAL BOOKS, skipped where `client_data/` is absent: the joined
    volume health grid is drafted and activated on the TEST database, the
    pairs applied, and policies carrying the master's canonical names price
    at the rate the sheet shows - or hold where no shown cell answers.
"""
import os
from datetime import date
from decimal import Decimal
from io import StringIO

from django.conf import settings
from django.core.management import call_command
from django.test import SimpleTestCase, TestCase

from core import (grid_join, grid_loader, grid_name_maps, grid_slab_specs,
                  models, rate_resolver)
from core.tests_rate_resolver import make_table, seed_config
from core.tests_volume_slabs import (H, M, NOV, OCT, make_batch,
                                     make_partner, set_config, volume_slab)

ROOT = os.path.dirname(str(settings.BASE_DIR))
V = grid_name_maps.VOLUME_ROW_TABLE
HDFC = 'HDFC ERGO General Insurance Company Limited'
PSU_ROW = 'ROW_SBI_NI_UNITED'


def _label_rows(rows, block):
    """{spelling: row token} from a block's tracked row labels, for the
    rows its membership declaration reads."""
    out = {}
    for coord, token in block['memberships'][0]['cells'].items():
        label = rows[int(coord[1:])][0]
        for name in grid_loader.split_insurer_list(label):
            out[name] = token
    return out


SLAB_LABELS = _label_rows(grid_slab_specs._HEALTH_SLAB_ROWS,
                          grid_slab_specs.SLAB_BOOK_HEALTH['blocks'][0])


def _volume_pairs(kind=None):
    pairs = [p for p in grid_name_maps.PAIRS if p.table == V]
    if kind == 'plain':
        return [p for p in pairs if not p.match_attrs and not p.alternatives]
    return pairs


class DeclaredPairTests(SimpleTestCase):
    def test_every_pair_is_the_row_the_volume_books_list_it_in(self):
        self.assertEqual(len(grid_name_maps.VOLUME_HEALTH_LABELS), 20)
        for source, label, token in grid_name_maps.VOLUME_HEALTH_LABELS:
            self.assertEqual(SLAB_LABELS.get(label), token, (source, label))
        # Every spelling the slab book lists has its canonical name here,
        # but Chola: the master holds no health Chola entity yet.
        self.assertEqual(
            set(SLAB_LABELS)
            - {label for _s, label, _t
               in grid_name_maps.VOLUME_HEALTH_LABELS},
            {'Chola'})

    def test_no_standard_health_insurer_is_left_without_a_volume_row(self):
        psu = {p.source_key for p in grid_name_maps.PAIRS
               if p.table == 'health_rate_row'
               and p.member_value == PSU_ROW}
        standard = {p.source_key for p in grid_name_maps.PAIRS
                    if p.table == 'health_rate_row'}
        volume = {p.source_key for p in _volume_pairs()}
        self.assertEqual(volume - standard, {'IndusInd General Insurance'})
        self.assertEqual(standard - volume, set())
        # The PSU row: only the insurer finance named there (D-86), on the
        # volume grid's own PSU row.
        self.assertEqual(
            {p.source_key for p in _volume_pairs('plain')
             if p.member_value == 'VROW_SBI_NI_UNITED'}, psu)

    def test_every_token_is_a_row_of_the_volume_grid(self):
        vocab = set(grid_slab_specs._VOLUME_ROW_VOCAB)
        for pair in _volume_pairs():
            self.assertEqual(pair.product, H)
            self.assertLessEqual({pair.member_value} | set(pair.alternatives),
                                 vocab, pair)

    def test_an_insurer_has_one_plain_row(self):
        plain = _volume_pairs('plain')
        self.assertEqual(len({p.source_key for p in plain}), len(plain))
        self.assertNotIn(HDFC, {p.source_key for p in plain})

    def test_the_hdfc_pairs_are_the_standard_ones_re_pointed(self):
        def shape(table, rename):
            return sorted(
                (rename(p.member_value),
                 tuple(sorted(rename(a) for a in p.alternatives)),
                 tuple(sorted(p.match_attrs.items())))
                for p in grid_name_maps.PAIRS
                if p.table == table and p.source_key == HDFC)
        standard = shape('health_rate_row',
                         lambda t: t.replace('ROW_', 'VROW_', 1))
        volume = shape(V, lambda t: t)
        self.assertEqual(volume, standard)
        self.assertEqual(len(volume), 6)        # five readings + the PA one

    def test_every_insurer_has_its_personal_accident_pair(self):
        sources = {p.source_key for p in _volume_pairs()}
        pa = [p for p in _volume_pairs() if p.member_value == 'VROW_PA']
        self.assertEqual({p.source_key for p in pa}, sources)
        for pair in pa:
            self.assertEqual(pair.match_attrs, {'health_pa_segment': True})

    def test_the_table_is_declared_optional(self):
        self.assertEqual(
            {(p.product, p.table) for p in grid_name_maps.VOLUME_PAIRS},
            set(grid_name_maps.OPTIONAL_TABLES))

    def test_every_motor_pair_is_the_list_the_sheet_puts_it_in(self):
        lists = {cat: grid_loader.split_insurer_list(text)
                 for cat, text in grid_slab_specs.MOTOR_CAT_LISTS.items()}
        where = {name: cat for cat, names in lists.items() for name in names}
        self.assertEqual(len(where), 19)
        for source, label, token in grid_name_maps.VOLUME_MOTOR_LABELS:
            self.assertEqual(where.get(label), token, (source, label))
        declared = {label for _s, label, _t
                    in grid_name_maps.VOLUME_MOTOR_LABELS}
        # Listed on the sheet, no motor canonical name in the master.
        self.assertEqual(set(where) - declared,
                         {'Reliance', 'United', 'Chola'})

    def test_no_standard_motor_insurer_is_left_without_a_volume_list(self):
        standard = {p.source_key: p.member_value
                    for p in grid_name_maps.PAIRS
                    if p.table == 'motor_insurer_category'}
        volume = {p.source_key: p.member_value
                  for p in grid_name_maps.PAIRS
                  if p.table == grid_name_maps.VOLUME_MOTOR_TABLE}
        # Same insurers, and the volume sheet puts each in the category
        # the standard grid already pays it in.
        self.assertEqual(volume, standard)
        self.assertEqual(len(volume), 17)


class CommandSkipsAnAbsentVolumeGridTests(TestCase):
    """A database with no volume grid must still take its health names."""

    def setUp(self):
        seed_config(month=OCT)
        self.standard = grid_name_maps.NamePair(
            product=H, table='health_rate_row', source_key='Acme Ltd',
            member_value='ROW_ACME', provenance='synthetic standard pair')
        self.volume = grid_name_maps.NamePair(
            product=H, table=V, source_key='Acme Ltd',
            member_value='VROW_ONE', provenance='synthetic volume pair')
        make_table(product=H, name='health_rate_row', source_field='insurer',
                   month=OCT, entries=(('Acme', 'ROW_ACME'),))

    def _run(self, **kwargs):
        from unittest import mock
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS',
                               [self.standard, self.volume]):
            call_command('map_grid_names', month=NOV.isoformat(),
                         product=H, stdout=out, stderr=out, **kwargs)
        return out.getvalue()

    def test_the_standard_pair_applies_and_the_volume_pair_waits(self):
        out = self._run(apply=True)
        self.assertIn('skipped  %s / %s: 1 pair(s)' % (H, V), out)
        self.assertIn('Applied: 1 added', out)
        self.assertNotIn('REFUSED', out)
        self.assertTrue(models.MembershipEntry.objects.filter(
            table__name='health_rate_row', source_key='Acme Ltd').exists())
        self.assertFalse(models.MembershipEntry.objects.filter(
            table__name=V).exists())

    def test_with_the_volume_table_in_force_its_pair_applies(self):
        make_table(product=H, name=V, source_field='insurer', month=NOV,
                   entries=(('Acme', 'VROW_ONE'),))
        out = self._run(apply=True)
        self.assertNotIn('skipped', out)
        self.assertIn('Applied: 2 added', out)
        self.assertTrue(models.MembershipEntry.objects.filter(
            table__name=V, source_key='Acme Ltd',
            member_value='VROW_ONE').exists())

    def test_a_table_that_is_not_optional_still_refuses(self):
        """Only the declared optional table is skipped; a missing ordinary
        table stays a refusal that aborts the set."""
        from django.core.management.base import CommandError
        models.MembershipTable.objects.filter(
            name='health_rate_row').delete()
        with self.assertRaises(CommandError):
            self._run(apply=True)


class RealVolumeGridPricesByCanonicalNameTests(TestCase):
    """The client's two health files, on the TEST database only."""

    @classmethod
    def setUpTestData(cls):
        cls.present = all(
            os.path.exists(os.path.join(ROOT, *spec['path_rel'].split('/')))
            for spec, _part in grid_slab_specs.VOLUME_HEALTH_PARTS)
        if not cls.present:
            return
        seed_config(month=OCT)
        set_config()
        cls.slab = volume_slab()
        cls.partner = make_partner('Volume partner', cls.slab)
        cls.batch = make_batch()
        block, spec, _books = grid_join.parse_and_join(
            grid_slab_specs.VOLUME_HEALTH_BLOCK_ID,
            grid_slab_specs.VOLUME_HEALTH_PARTS,
            lambda s: os.path.join(ROOT, *s['path_rel'].split('/')))
        version = grid_loader.persist_draft(
            block, spec, cls.slab, NOV,
            rate_repr=grid_loader.RATE_REPR_DISPLAYED)
        grid_loader.activate_version(version)
        # This database has the volume grid ONLY, so only its pairs are
        # replayed (a real one carries the standard health table too).
        from unittest import mock
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS',
                               list(grid_name_maps.VOLUME_PAIRS)):
            call_command('map_grid_names', month=NOV.isoformat(), product=H,
                         apply=True, stdout=out, stderr=out)
        cls.applied = out.getvalue()

    def setUp(self):
        if not self.present:
            self.skipTest('client_data volume books not present')
        self.seq = 0

    def add(self, insurer, plan_type='Fresh', sum_insured='1500000',
            net='50000', plan_name=None, segment=''):
        self.seq += 1
        attrs = {'plan_name': plan_name} if plan_name else {}
        return models.Policy.objects.create(
            policy_no='VOLN-%04d' % self.seq, partner=self.partner,
            product=H, insurer=insurer, net_premium=Decimal(net),
            sum_insured=Decimal(sum_insured), plan_type=plan_type,
            segment=segment, product_attributes=attrs,
            issue_date=date(2026, 11, 10), ingestion_batch=self.batch,
            source=models.PolicySource.UPLOAD)

    def rate(self, policy):
        result = rate_resolver.resolve_rate(policy)
        self.assertFalse(result.is_hold, result)
        return result.rate

    def held(self, policy):
        result = rate_resolver.resolve_rate(policy)
        self.assertTrue(result.is_hold, result)
        return result

    def share(self):
        """Enough motor beside the health for the share conditions."""
        self.seq += 1
        models.Policy.objects.create(
            policy_no='VOLN-M%04d' % self.seq, partner=self.partner,
            product=M, insurer='Road Motor', net_premium=Decimal('400000'),
            plan_type='Fresh', issue_date=date(2026, 11, 10),
            ingestion_batch=self.batch, source=models.PolicySource.UPLOAD)

    def test_every_volume_pair_applied_and_none_was_refused(self):
        self.assertNotIn('REFUSED', self.applied)
        self.assertNotIn('skipped', self.applied)
        table = models.MembershipTable.objects.get(product=H, name=V)
        applied = set(table.entries.values_list('source_key', flat=True))
        for pair in _volume_pairs():
            self.assertIn(pair.source_key, applied)

    def test_renewal_reads_the_shown_row_whatever_the_slab(self):
        """D-100 / D-102: Tata AIG 12; Niva Bupa 13, 10 below 10 lakh."""
        tata = self.add('Tata AIG General Insurance Company Limited',
                        plan_type='Renewal')
        niva = self.add('Niva Bupa Health Insurance Company Limited',
                        plan_type='Renewal')
        niva_low = self.add('Niva Bupa Health Insurance Company Limited',
                            plan_type='Renewal', sum_insured='500000')
        raheja = self.add('Raheja QBE General Insurance Co Ltd',
                          plan_type='Renewal')
        self.assertEqual(self.rate(tata), Decimal('12'))
        self.assertEqual(self.rate(niva), Decimal('13'))
        self.assertEqual(self.rate(niva_low), Decimal('10'))
        # Raheja moved to the Manipal row in the volume books.
        self.assertEqual(self.rate(raheja), Decimal('12'))

    def test_fresh_reads_the_months_slab_and_the_sum_insured_band(self):
        """D-102: Manipal fresh below 10 lakh is 23.2 at No Commitment."""
        self.share()
        low = self.add('Manipal Cigna Health Insurance Company Limited',
                       sum_insured='500000', net='60000')
        high = self.add('Manipal Cigna Health Insurance Company Limited',
                        net='60000')
        self.add('Manipal Cigna Health Insurance Company Limited',
                 plan_type='Renewal', net='100000')
        self.assertEqual(self.rate(low), Decimal('23.2'))
        self.assertEqual(self.rate(high), Decimal('29.0'))
        # Rs 2 lakh of fresh with the insurer: the next column.
        more = self.add('Manipal Cigna Health Insurance Company Limited',
                        net='100000')
        self.assertEqual(self.rate(more), Decimal('33.4'))
        self.assertEqual(self.rate(low), Decimal('26.7'))

    def test_portability_is_the_zero_the_sheet_shows(self):
        port = self.add('Care Health Insurance Ltd', plan_type='Portability')
        self.assertEqual(self.rate(port), Decimal('0'))

    def test_hdfc_follows_the_same_plan_rules_as_the_standard_grid(self):
        renewal = self.add(HDFC, plan_type='Renewal')
        self.assertEqual(self.rate(renewal), Decimal('3'))
        deductible = self.add(HDFC, plan_type='Renewal',
                              plan_name='Optima Deductible')
        self.held(deductible)
        self.share()
        no_plan = self.add(HDFC)
        self.held(no_plan)
        secure_plus = self.add(HDFC, plan_name='OPTIMA SECURE PLUS')
        self.assertEqual(self.rate(secure_plus), Decimal('21.0'))
        medisure = self.add(HDFC, plan_name='My-Health Medisure')
        self.assertEqual(self.rate(medisure), Decimal('17.0'))

    def test_personal_accident_renewal_prices_and_fresh_holds(self):
        renewal = self.add('Care Health Insurance Ltd', plan_type='Renewal',
                           segment='Health-PA')
        self.assertEqual(self.rate(renewal), Decimal('12'))
        self.share()
        fresh = self.add('Care Health Insurance Ltd', segment='Health-PA')
        self.held(fresh)

    def test_an_insurer_on_no_volume_row_holds(self):
        name = 'The New India Assurance Company Limited'
        result = self.held(self.add(name, plan_type='Renewal'))
        self.assertIn(name, result.hold_reason)

    def psu(self, age=None, **kwargs):
        policy = self.add('National Insurance Company Limited', **kwargs)
        if age is not None:
            policy.product_attributes = {'age': age}
            policy.save(update_fields=['product_attributes'])
        return policy

    def test_the_psu_row_is_read_by_age_and_sum_insured(self):
        """Renewal, as the volume health sheet shows: 7 under 45, 6 from
        45 to 59, 3 above 60 or below 10 lakh."""
        self.assertEqual(
            self.rate(self.psu(age='40', plan_type='Renewal')), Decimal('7'))
        self.assertEqual(
            self.rate(self.psu(age='50', plan_type='Renewal')), Decimal('6'))
        self.assertEqual(
            self.rate(self.psu(age='65', plan_type='Renewal')), Decimal('3'))
        self.assertEqual(
            self.rate(self.psu(plan_type='Renewal', sum_insured='500000')),
            Decimal('3'))
        no_age = self.held(self.psu(plan_type='Renewal'))
        self.assertIn('AGE', no_age.hold_reason)
        self.held(self.psu(age='60', plan_type='Renewal'))

    def test_psu_fresh_reads_the_slab_sheet_and_holds_below_10_lakh(self):
        young, middle, old = (self.psu(age=a) for a in ('40', '50', '65'))
        low = self.psu(age='40', sum_insured='500000')
        self.share()
        self.assertEqual(self.rate(young), Decimal('15'))
        self.assertEqual(self.rate(middle), Decimal('9'))
        self.assertEqual(self.rate(old), Decimal('3'))
        # Below 10 lakh the sheet prints two figures for this line.
        self.held(low)


class RealVolumeMotorGridPricesByCanonicalNameTests(TestCase):
    """The client's motor slab file, on the TEST database only."""

    @classmethod
    def setUpTestData(cls):
        from core import motor_basis
        spec = grid_slab_specs.SLAB_BOOK_MOTOR
        cls.path = os.path.join(ROOT, *spec['path_rel'].split('/'))
        cls.present = os.path.exists(cls.path)
        if not cls.present:
            return
        seed_config(month=OCT)
        set_config()
        motor_basis.load_motor_basis_matrix(OCT)
        cls.slab = volume_slab()
        cls.partner = make_partner('Volume partner', cls.slab)
        cls.batch = make_batch()
        book = grid_loader.parse_book(cls.path, spec)
        block = book.blocks[0]
        version = grid_loader.persist_draft(
            block, spec['blocks'][0], cls.slab, NOV,
            rate_repr=grid_loader.RATE_REPR_DISPLAYED)
        grid_loader.activate_version(version)
        from unittest import mock
        out = StringIO()
        with mock.patch.object(grid_name_maps, 'PAIRS',
                               list(grid_name_maps.VOLUME_PAIRS)):
            call_command('map_grid_names', month=NOV.isoformat(), product=M,
                         apply=True, stdout=out, stderr=out)
        cls.applied = out.getvalue()

    def setUp(self):
        if not self.present:
            self.skipTest('client_data motor slab book not present')
        self.seq = 0

    def motor(self, insurer, vehicle_type='PVT - 4W', top='OD',
              net='60000', od='20000'):
        self.seq += 1
        return models.Policy.objects.create(
            policy_no='VOLM-%04d' % self.seq, partner=self.partner,
            product=M, insurer=insurer, net_premium=Decimal(net),
            od_amount=Decimal(od), vehicle_type=vehicle_type,
            plan_type='Fresh', product_attributes={'type_of_policy': top},
            issue_date=date(2026, 11, 10), ingestion_batch=self.batch,
            source=models.PolicySource.UPLOAD)

    def health(self, net='50000'):
        self.seq += 1
        return models.Policy.objects.create(
            policy_no='VOLM-H%04d' % self.seq, partner=self.partner,
            product=H, insurer='Care Health Insurance Ltd',
            net_premium=Decimal(net), sum_insured=Decimal('1500000'),
            plan_type='Fresh', issue_date=date(2026, 11, 10),
            ingestion_batch=self.batch, source=models.PolicySource.UPLOAD)

    def test_the_motor_pairs_applied(self):
        self.assertNotIn('REFUSED', self.applied)
        table = models.MembershipTable.objects.get(
            product=M, name=grid_name_maps.VOLUME_MOTOR_TABLE)
        applied = set(table.entries.values_list('source_key', flat=True))
        for source, _label, _token in grid_name_maps.VOLUME_MOTOR_LABELS:
            self.assertIn(source, applied)

    def test_a_car_prices_on_od_at_the_months_slab(self):
        """C7: 18.0 at No Commitment, 20.7 at Rs 2 lakh; paid on OD."""
        self.health()
        tata = 'Tata AIG General Insurance Company Limited'
        car = self.motor(tata)
        result = rate_resolver.resolve_rate(car)
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('18.0'))
        self.assertEqual(result.basis, str(models.RateBasis.OD))
        self.health(net='100000')
        self.motor(tata, net='150000')
        result = rate_resolver.resolve_rate(car)
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('20.7'))

    def test_an_insurer_the_sheet_added_to_cat_a_prices_there(self):
        self.health()
        zuno = self.motor('Zuno General Insurance Ltd')
        result = rate_resolver.resolve_rate(zuno)
        self.assertFalse(result.is_hold, result.hold_reason)
        self.assertEqual(result.rate, Decimal('18.0'))

    def test_an_insurer_with_no_canonical_name_holds(self):
        self.health()
        result = rate_resolver.resolve_rate(
            self.motor('Cholamandalam MS General Insurance'))
        self.assertTrue(result.is_hold)
