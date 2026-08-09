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
        reason = inhouse_entities.refusal_reason('Tirupati')
        self.assertIn('in-house', reason.lower())
        self.assertIn('Tirupati', reason)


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
