"""W-3 (BUILDABLE-NOW sprint) - the IN-HOUSE PARTNER GUARDRAIL.

THE HOLE THIS CLOSES: "Tirupati" is BeyondSure's OWN direct business. Pooja
confirmed it in writing on 2026-08-08, and her own June payout sheet carries
ZERO Tirupati rows against 123 in the closure file - in-house business is
booked and DELIBERATELY EXCLUDED from commission. Creating it as a Partner
would attach a slab and MINT REFERRAL PAYOUTS ON THE CLIENT'S OWN BUSINESS.

It is the single largest masked name (102 rows). And the rule was guarded by
NOTHING but memory: PARTNER_EDIT_ROLES includes OPERATIONS, and the
create-master modal sits on the Closure screen - exactly where an Operations
user lands while the screen tells her names are blocking her file.

Proven here:
  - create_partner REFUSES an in-house spelling, LOUDLY, writing nothing;
  - the refusal survives case / punctuation / whitespace variants (it keys on
    the normalised name, the same key resolve_partner matches on);
  - a HEAD-TOKEN variant is refused too ("Tirupati Enterprises") - a new
    spelling of our own book is far likelier than an unrelated partner
    sharing that head token, and the refusal names how to proceed;
  - ALIASING an in-house spelling onto an existing partner is refused as
    well: it is the SAME hole (those rows would become payable to whoever
    the alias points at), and the brief did not have it;
  - a vendor-sync row carrying an in-house name is commit-BLOCKED rather
    than created - and the rest of the batch still commits;
  - an ordinary partner is unaffected.

Fixtures are SYNTHETIC. Nothing here computes money; a refusal only NARROWS
what can be written.
"""
from django.test import TestCase

from core import inhouse_entities, models, partners


class InHouseDataTests(TestCase):

    def test_the_list_is_tracked_data_with_provenance(self):
        self.assertTrue(inhouse_entities.IN_HOUSE_ENTITIES)
        self.assertIn('Tirupati', inhouse_entities.IN_HOUSE_ENTITIES)
        # The provenance rides IN the module (source_templates precedent).
        self.assertIn('2026-08-08', inhouse_entities.__doc__ or '')

    def test_matches_case_and_whitespace_variants(self):
        for spelling in ('Tirupati', 'TIRUPATI', '  tirupati  ',
                         'Tirupati'):
            self.assertTrue(inhouse_entities.is_in_house(spelling),
                            'expected %r to be recognised' % spelling)

    def test_matches_a_head_token_variant(self):
        self.assertTrue(inhouse_entities.is_in_house('Tirupati Enterprises'))
        self.assertTrue(inhouse_entities.is_in_house('TIRUPATI INSURANCE'))

    def test_does_not_match_an_unrelated_partner(self):
        for spelling in ('Bright Referrals', 'XLNC', 'Marfatia Investments',
                         '', None):
            self.assertFalse(inhouse_entities.is_in_house(spelling),
                             'unexpected match on %r' % spelling)

    def test_reason_names_the_entity_and_says_what_to_do(self):
        # s107 follow-on 48 (AUD-A2-005 site 8): the second half of the name
        # was unasserted - a refusal an operator cannot act on is just an
        # obstacle (FM-13), so the GUIDANCE is the part worth pinning.
        reason = inhouse_entities.refusal_reason('Tirupati')
        self.assertIn('in-house', reason.lower())
        self.assertIn('Tirupati', reason)
        # WHAT WOULD HAPPEN if the operator went ahead.
        self.assertIn('commission', reason.lower())
        # WHAT TO DO INSTEAD - a way out that exists from here.
        self.assertIn('leave them held', reason.lower())
        self.assertIn('finance', reason.lower())
        # And the escape hatch for a genuine same-name partner.
        self.assertIn('shares the name', reason.lower())
        # The act it refuses is named, and it varies with the act.
        self.assertIn('create', inhouse_entities.refusal_reason('Tirupati'))
        self.assertIn('rename', inhouse_entities.refusal_reason(
            'Tirupati', act='rename'))


class JulyInHouseAdditionsTests(TestCase):
    """s90 ACT 5. Pooja's 2026-08-11 mail put items 14 (BeyondSure Private
    Limited / SIBL) and 15 (Biki Banerjee) in writing. Before this, BOTH
    returned False - so nothing objected to creating them as payable
    partners."""

    def test_the_mail_citation_rides_in_the_module(self):
        self.assertIn('2026-08-11', inhouse_entities.__doc__ or '')
        for entry in ('SIBL', 'Biki Banerjee'):
            self.assertIn(entry, inhouse_entities.IN_HOUSE_ENTITIES)
        self.assertIn('BeyondSure Private Limited',
                      inhouse_entities.IN_HOUSE_EXACT_SPELLINGS)

    def test_the_names_the_mail_named_are_now_in_house(self):
        for spelling in ('BeyondSure Private Limited',
                         'beyondsure private limited',
                         'BeyondSure Private Limited (SIBL)',
                         'SIBL', 'sibl', '  SIBL  ',
                         'Biki Banerjee', 'BIKI BANERJEE'):
            self.assertTrue(inhouse_entities.is_in_house(spelling),
                            'expected %r to be recognised' % spelling)

    def test_a_real_partner_sharing_the_beyondsure_head_token_is_NOT(self):
        """THE FIND THIS TIER EXISTS FOR. Master partner id=60 is
        'Beyondsure - An initiative by RI Zones 4, 5, 6 and 7' (code
        ROTARY) - a real, different, PAYABLE partner. Putting
        'BeyondSure Private Limited' in the head-token tier would have
        refused its future aliases and commit-blocked it on every vendor
        sync."""
        self.assertFalse(inhouse_entities.is_in_house(
            'Beyondsure - An initiative by RI Zones 4, 5, 6 and 7'))
        self.assertFalse(inhouse_entities.is_in_house('Beyondsure Ventures'))

    def test_tier_1_additions_still_match_by_head_token(self):
        self.assertTrue(inhouse_entities.is_in_house('SIBL Enterprises'))
        self.assertTrue(inhouse_entities.is_in_house('Biki Banerjee HUF'))

    def test_the_reason_names_which_entity_matched(self):
        reason = inhouse_entities.refusal_reason('BIKI BANERJEE')
        self.assertIn('Biki Banerjee', reason)
        self.assertIn('in-house', reason.lower())

    def test_creating_any_of_them_is_refused_and_writes_nothing(self):
        payload = {'partner_type': models.PartnerType.TYPE_1,
                   'gst_registered': True,
                   'tds_basis': models.TdsBasis.ORGANISATION}
        for spelling in ('BeyondSure Private Limited',
                         'BeyondSure Private Limited (SIBL)',
                         'SIBL', 'BIKI BANERJEE'):
            with self.assertRaises(ValueError, msg=spelling) as ctx:
                partners.create_partner(dict(payload, name=spelling))
            self.assertIn('in-house', str(ctx.exception).lower())
        self.assertFalse(models.Partner.objects.exists())

    def test_aliasing_any_of_them_onto_a_partner_is_refused(self):
        target = models.Partner.objects.create(
            name='Bright Referrals', partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)
        for spelling in ('BeyondSure Private Limited (SIBL)', 'BIKI BANERJEE'):
            with self.assertRaises(ValueError, msg=spelling):
                partners.add_alias(target, spelling)
        self.assertFalse(models.PartnerAlias.objects.exists())

    def test_an_existing_payable_partner_is_NOT_retired_by_the_list(self):
        """SCOPE HONESTY, pinned so no one reads ACT 5 as more than it is.
        The guard is on WRITES. A partner row that already exists stays
        exactly as payable as it was - which is why the live hazard on
        master id=9 is called out in the module docstring and the ledger,
        and why retiring it is a separate finance decision."""
        existing = models.Partner.objects.create(
            name='BeyondSure Private Limited',
            partner_type=models.PartnerType.TYPE_1, gst_registered=True,
            tds_basis=models.TdsBasis.ORGANISATION)
        self.assertTrue(inhouse_entities.is_in_house(existing.name))
        existing.refresh_from_db()
        self.assertTrue(models.Partner.objects.filter(pk=existing.pk).exists())


class Sheet1MapCoverageTests(TestCase):
    """s98. The module docstring has named FIVE raw spellings from the July
    book's hidden Sheet1 since s90 - all five mapped to 'Tirupati' by the
    client's own file - but only ONE of them was ever declared. Executed
    against the live code, `RAGHAV SIBL`, `RAGHAV SIBL(TIRUPATI)`,
    `POSP SURESH KR PODDAR` and `AMAN` every one returned False: the guard
    documented the client's map and then covered a fifth of it.

    Harmless only while the client keeps pre-cleaning that column. The first
    uncleaned book would have offered to create them, and creating one mints
    referral payouts on BeyondSure's own business."""

    SHEET1 = ('BeyondSure Private Limited (SIBL)', 'RAGHAV SIBL',
              'RAGHAV SIBL(TIRUPATI)', 'POSP SURESH KR PODDAR', 'AMAN')

    def test_every_spelling_the_docstring_names_is_actually_caught(self):
        missed = [n for n in self.SHEET1
                  if not inhouse_entities.is_in_house(n)]
        self.assertEqual(missed, [],
                         'declared in the docstring but NOT guarded: %s'
                         % missed)

    def test_they_are_caught_case_and_padding_insensitively(self):
        for spelling in ('raghav sibl', '  RAGHAV SIBL  ', 'aman',
                         'Posp Suresh Kr Poddar'):
            self.assertTrue(inhouse_entities.is_in_house(spelling),
                            'expected %r to be recognised' % spelling)

    def test_they_are_TIER_2_so_no_generic_head_token_is_widened(self):
        """The reason they are exact spellings and not head tokens: 'posp' is
        an IRDAI category (Point Of Sales Person), 'aman' is a common given
        name and 'raghav' likewise. Widening on any of them would refuse real
        partners wholesale on a future book."""
        for name in self.SHEET1[1:]:
            self.assertIn(name, inhouse_entities.IN_HOUSE_EXACT_SPELLINGS)
        for head in ('posp', 'aman', 'raghav'):
            self.assertNotIn(head, inhouse_entities._HEAD_TOKENS)
        for unrelated in ('POSP Ramesh Traders', 'Aman Securities LLP',
                          'Raghav Capital Partners'):
            self.assertFalse(inhouse_entities.is_in_house(unrelated),
                             '%r is a DIFFERENT partner and must not be '
                             'refused' % unrelated)

    def test_each_addition_reports_which_entity_it_matched(self):
        for name in self.SHEET1[1:]:
            self.assertEqual(inhouse_entities.matched_entity(name), name)
            self.assertIn('in-house',
                          inhouse_entities.refusal_reason(name).lower())


class CreatePartnerGuardTests(TestCase):

    PAYLOAD = {'partner_type': models.PartnerType.TYPE_1,
               'gst_registered': True,
               'tds_basis': models.TdsBasis.ORGANISATION}

    def _payload(self, name):
        return dict(self.PAYLOAD, name=name)

    def test_creating_the_in_house_entity_is_refused(self):
        """THE PIN. Today this succeeds and mints a payable partner."""
        with self.assertRaises(ValueError) as ctx:
            partners.create_partner(self._payload('Tirupati'))
        self.assertIn('in-house', str(ctx.exception).lower())
        self.assertFalse(models.Partner.objects.exists())

    def test_refusal_survives_a_spelling_variant(self):
        with self.assertRaises(ValueError):
            partners.create_partner(self._payload('  TIRUPATI  '))
        self.assertFalse(models.Partner.objects.exists())

    def test_an_ordinary_partner_still_creates(self):
        p = partners.create_partner(self._payload('Bright Referrals'))
        self.assertEqual(models.Partner.objects.get().pk, p.pk)


class AliasGuardTests(TestCase):
    """Not in the brief, found while building it: an ALIAS is the same hole.
    'Tirupati' -> any existing partner makes those 102 rows payable to that
    partner - worse than a create, because no new master row appears."""

    def setUp(self):
        self.partner = models.Partner.objects.create(
            name='Bright Referrals', partner_type=models.PartnerType.TYPE_1,
            gst_registered=True, tds_basis=models.TdsBasis.ORGANISATION)

    def test_aliasing_an_in_house_spelling_is_refused(self):
        with self.assertRaises(ValueError) as ctx:
            partners.add_alias(self.partner, 'Tirupati')
        self.assertIn('in-house', str(ctx.exception).lower())
        self.assertFalse(models.PartnerAlias.objects.exists())

    def test_an_ordinary_alias_still_works(self):
        partners.add_alias(self.partner, 'Bright Ref.')
        self.assertEqual(models.PartnerAlias.objects.count(), 1)


class VendorSyncGuardTests(TestCase):
    """vendor_sync.commit_batch creates Partners DIRECTLY (it does not go
    through create_partner), so the guardrail is restated at classification
    or the hole reopens through the vendor feed. It BLOCKS THE ROW rather
    than raising: a 72-row real load must not abort whole over one name."""

    def _stage(self, items):
        from core import vendor_sync
        return vendor_sync.stage_payload(items, source_label='test')

    def _item(self, name):
        return {'short_code': 'VC-%d' % len(name),
                'organization_name': name, 'state': 'Maharashtra',
                'type': models.PartnerType.TYPE_1, 'gst_registered': True,
                'tds_basis': models.TdsBasis.ORGANISATION,
                'sales_manager': 'RM One'}

    def test_an_in_house_vendor_row_is_commit_blocked(self):
        batch = self._stage([self._item('Tirupati')])
        row = batch.rows.get()
        self.assertEqual(row.status, models.VendorRowStatus.NEW)
        self.assertIn('in-house', row.commit_blocked_reason.lower())

    def test_the_rest_of_the_batch_still_commits(self):
        from core import vendor_sync
        actor = models.User.objects.create_user(
            'fin', password='x', role=models.Role.FINANCE)
        batch = self._stage([self._item('Tirupati'),
                             self._item('Genuine Referrals LLP')])
        summary = vendor_sync.commit_batch(batch, actor=actor)
        self.assertEqual(summary['created'], 1)
        self.assertEqual(
            [p.name for p in models.Partner.objects.all()],
            ['Genuine Referrals LLP'])


class ApiRefusalTests(TestCase):

    def setUp(self):
        self.user = models.User.objects.create_user(
            'ops', password='x', role=models.Role.OPERATIONS)
        self.client.force_login(self.user)

    def test_create_endpoint_is_a_loud_400_and_writes_nothing(self):
        resp = self.client.post(
            '/api/partners/',
            {'name': 'Tirupati', 'partner_type': models.PartnerType.TYPE_1,
             'gst_registered': True,
             'tds_basis': models.TdsBasis.ORGANISATION},
            content_type='application/json')
        self.assertEqual(resp.status_code, 400)
        self.assertIn('in-house', str(resp.json()).lower())
        self.assertFalse(models.Partner.objects.exists())
