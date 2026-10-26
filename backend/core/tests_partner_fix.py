"""PARTNER-FIX-1: put a messy partner right on the screen.

Hosted, 2026-10-26: Create partner was used for the September file's new
names and left codes typed with their brackets ("(HOOG)"), a partner made
twice (with and without "(HOOG)"), and "Ezymoneydeals Capital Pvt Ltd"
beside the existing "Ezymoneydeals Capital Private Limited". Nothing on the
screen could fix any of it. Pinned here:
  - a code is the code alone (brackets / spaces refused, with the fix);
  - a code names one partner, case-insensitively;
  - a look-alike of an existing partner is refused unless confirm_new;
  - the name and code can be corrected (old name kept as an alias);
  - a duplicate merges into the partner kept - staged rows, policies and
    aliases move, its name becomes an alias, it is deleted - and the merge
    is refused in full once money has been done on it.

Fixtures are SYNTHETIC.
"""
from rest_framework.test import APITestCase
from django.test import TestCase

from core import ingestion, models, partners
from core.tests import make_commission, make_policy
from core.tests_ingestion import row, seed_insurer, seed_partner, stage


def _payload(name, **kw):
    body = {'name': name, 'partner_type': 'TYPE_1', 'gst_registered': True,
            'tds_basis': 'ORGANISATION'}
    body.update(kw)
    return body


class CodeRuleTests(TestCase):

    def test_a_bracketed_code_is_refused_naming_the_bare_code(self):
        with self.assertRaises(ValueError) as ctx:
            partners.create_partner(_payload('Hoog Software', partner_code='(HOOG)'))
        self.assertIn("'HOOG'", str(ctx.exception))
        self.assertFalse(models.Partner.objects.exists())

    def test_spaces_and_other_brackets_are_refused(self):
        for code in ('HO OG', '[HOOG]', '{HOOG}', 'HOOG)'):
            with self.assertRaises(ValueError, msg=code):
                partners.create_partner(_payload('Hoog Software', partner_code=code))
        self.assertFalse(models.Partner.objects.exists())

    def test_the_code_alone_is_stored_trimmed(self):
        p = partners.create_partner(_payload('Hoog Software', partner_code='  HOOG '))
        self.assertEqual(p.partner_code, 'HOOG')

    def test_a_code_is_one_partners_whatever_its_case(self):
        seed_partner('Hoog Software', partner_code='HOOG')
        with self.assertRaises(ValueError) as ctx:
            partners.create_partner(_payload('Other Firm', partner_code='hoog'))
        self.assertIn('Hoog Software', str(ctx.exception))


class LookalikeTests(TestCase):

    def setUp(self):
        self.ezy = seed_partner('Ezymoneydeals Capital Private Limited',
                                partner_code='EZYMONEY')

    def test_the_key_spells_out_suffixes_and_drops_a_trailing_code(self):
        k = partners.lookalike_key('Ezymoneydeals Capital Private Limited')
        self.assertEqual(partners.lookalike_key('Ezymoneydeals Capital Pvt Ltd'), k)
        self.assertEqual(partners.lookalike_key('EZYMONEYDEALS CAPITAL PVT. LTD.'), k)
        self.assertEqual(partners.lookalike_key('Ezymoneydeals Capital Pvt Ltd (EZY)'), k)
        self.assertNotEqual(partners.lookalike_key('Ezymoney Capital Pvt Ltd'), k)

    def test_a_lookalike_create_is_refused_and_names_the_partner(self):
        with self.assertRaises(ValueError) as ctx:
            partners.create_partner(_payload('Ezymoneydeals Capital Pvt Ltd'))
        self.assertIn('Ezymoneydeals Capital Private Limited', str(ctx.exception))
        self.assertIn('EZYMONEY', str(ctx.exception))
        self.assertIn('Map to existing', str(ctx.exception))
        self.assertEqual(models.Partner.objects.count(), 1)

    def test_confirm_new_creates_it_and_only_a_true_boolean_counts(self):
        with self.assertRaises(ValueError):
            partners.create_partner(_payload('Ezymoneydeals Capital Pvt Ltd',
                                             confirm_new='true'))
        p = partners.create_partner(_payload('Ezymoneydeals Capital Pvt Ltd',
                                             confirm_new=True))
        self.assertEqual(p.name, 'Ezymoneydeals Capital Pvt Ltd')

    def test_name_code_spelling_finds_the_code_holder(self):
        hoog = seed_partner('Hoog Software Private Limited', partner_code='HOOG')
        self.assertEqual(partners.find_lookalike('Hoog Software Pvt Ltd (HOOG)'), hoog)
        self.assertEqual(partners.find_lookalike('Anything Else (HOOG)'), hoog)

    def test_an_alias_counts_and_a_different_name_does_not(self):
        models.PartnerAlias.objects.create(partner=self.ezy, raw_name='Ezy Money Deals Pvt Ltd')
        self.assertEqual(partners.find_lookalike('Ezy Money Deals Private Limited'), self.ezy)
        self.assertIsNone(partners.find_lookalike('Shubham Investments'))


class IdentityTests(TestCase):

    def test_rename_and_code_together_keep_the_old_name_as_alias(self):
        p = seed_partner('Hoog Software Private Limited (HOOG)')
        out = partners.set_partner_identity(
            p, name='Hoog Software Private Limited', partner_code='HOOG')
        p.refresh_from_db()
        self.assertEqual((p.name, p.partner_code),
                         ('Hoog Software Private Limited', 'HOOG'))
        self.assertEqual(out['code_changed'], {'from': None, 'to': 'HOOG'})
        self.assertEqual(ingestion.resolve_partner_detail(
            'Hoog Software Private Limited (HOOG)'), (p, 'alias'))
        self.assertTrue(models.AuditLog.objects.filter(
            action=partners.CODE_AUDIT_ACTION, entity_id=str(p.pk)).exists())

    def test_a_bracketed_code_is_corrected_and_name_code_rows_resolve(self):
        p = seed_partner('BS Finance', partner_code='(BSFIN)')
        self.assertEqual(ingestion.resolve_partner_detail('BS Finance (BSFIN)'), (None, ''))
        partners.set_partner_identity(p, partner_code='BSFIN')
        self.assertEqual(ingestion.resolve_partner_detail('BS Finance (BSFIN)'),
                         (p, 'name_code'))

    def test_a_code_another_partner_holds_is_refused(self):
        seed_partner('Hoog Software', partner_code='HOOG')
        p = seed_partner('Other Firm')
        with self.assertRaises(ValueError):
            partners.set_partner_identity(p, partner_code='Hoog')
        p.refresh_from_db()
        self.assertIsNone(p.partner_code)

    def test_empty_clears_the_code_and_none_leaves_it(self):
        p = seed_partner('Hoog Software', partner_code='HOOG')
        partners.set_partner_identity(p, name='Hoog Software')
        p.refresh_from_db()
        self.assertEqual(p.partner_code, 'HOOG')
        partners.set_partner_identity(p, partner_code='')
        p.refresh_from_db()
        self.assertIsNone(p.partner_code)

    def test_a_bad_code_writes_nothing_even_with_a_good_name(self):
        p = seed_partner('Hoog Software (HOOG)')
        with self.assertRaises(ValueError):
            partners.set_partner_identity(p, name='Hoog Software', partner_code='(HOOG)')
        p.refresh_from_db()
        self.assertEqual(p.name, 'Hoog Software (HOOG)')
        self.assertFalse(models.PartnerAlias.objects.exists())


class MergeTests(TestCase):

    def setUp(self):
        self.keep = seed_partner('Ezymoneydeals Capital Private Limited',
                                 partner_code='EZYMONEY',
                                 partner_type=models.PartnerType.TYPE_2)
        self.dup = seed_partner('Ezymoneydeals Capital Pvt Ltd',
                                aliases=('Ezy Deals',))

    def test_merge_moves_rows_policies_aliases_and_deletes_the_duplicate(self):
        seed_insurer('Acme General Insurance Ltd')
        batch = stage([row('POL-1', partner='Ezymoneydeals Capital Pvt Ltd')])
        staged = batch.rows.get(policy_no='POL-1')
        self.assertEqual(staged.resolved_partner, self.dup)
        pol = make_policy(self.dup, policy_no='POL-7')
        out = partners.merge_partner(self.dup, self.keep, note='same firm')
        staged.refresh_from_db()
        pol.refresh_from_db()
        self.assertEqual(staged.resolved_partner, self.keep)
        self.assertEqual(pol.partner, self.keep)
        self.assertFalse(models.Partner.objects.filter(pk=out['merged_id']).exists())
        self.assertEqual(ingestion.resolve_partner_detail('Ezy Deals'), (self.keep, 'alias'))
        self.assertEqual(ingestion.resolve_partner_detail('Ezymoneydeals Capital Pvt Ltd'),
                         (self.keep, 'alias'))
        self.assertEqual(out['moves'], {'staged_rows': 1, 'policies': 1, 'aliases': 1})
        self.assertEqual(out['differences'],
                         {'partner_type': {'merged': 'TYPE_1', 'kept': 'TYPE_2'}})
        log = models.AuditLog.objects.get(action=partners.MERGE_AUDIT_ACTION)
        self.assertEqual(log.before_values['policy_numbers'], ['POL-7'])
        self.assertEqual(log.after_values['note'], 'same firm')

    def test_refused_once_commission_is_calculated_nothing_moves(self):
        pol = make_policy(self.dup, policy_no='POL-7')
        make_commission(pol)
        with self.assertRaises(ValueError) as ctx:
            partners.merge_partner(self.dup, self.keep)
        self.assertIn('calculated', str(ctx.exception))
        pol.refresh_from_db()
        self.assertEqual(pol.partner, self.dup)
        self.assertTrue(models.Partner.objects.filter(pk=self.dup.pk).exists())
        self.assertFalse(models.AuditLog.objects.filter(
            action=partners.MERGE_AUDIT_ACTION).exists())

    def test_refused_while_any_other_relation_holds_something(self):
        slab = models.PartnerSlab.objects.first() or models.PartnerSlab.objects.create(
            code='T1', label='Test slab')
        models.PartnerSlabAssignment.objects.create(
            partner=self.dup, slab=slab, effective_month='2026-07-01')
        blockers = partners.merge_blockers(self.dup, self.keep)
        self.assertTrue(any('slab assignment' in b for b in blockers), blockers)
        with self.assertRaises(ValueError):
            partners.merge_partner(self.dup, self.keep)

    def test_refused_into_itself_and_with_an_unpaid_partner(self):
        self.assertEqual(partners.merge_blockers(self.dup, self.dup),
                         ['A partner cannot be merged into itself.'])
        partners.set_payable(self.keep, False, reason='in-house')
        self.assertTrue(partners.merge_blockers(self.dup, self.keep))

    def test_the_plan_is_a_read_and_writes_nothing(self):
        before = models.AuditLog.objects.count()
        plan = partners.merge_plan(self.dup, self.keep)
        self.assertEqual(plan['blockers'], [])
        self.assertEqual(plan['moves']['aliases'], 1)
        self.assertEqual(models.AuditLog.objects.count(), before)
        self.assertTrue(models.Partner.objects.filter(pk=self.dup.pk).exists())


class ApiTests(APITestCase):

    def setUp(self):
        self.keep = seed_partner('Ezymoneydeals Capital Private Limited',
                                 partner_code='EZYMONEY')
        self.dup = seed_partner('Ezymoneydeals Capital Pvt Ltd')

    def _as(self, role):
        user = models.User.objects.create_user('u-%s' % role, password='x',
                                               role=role)
        self.client.force_authenticate(user)

    def test_viewer_is_refused_every_write(self):
        self._as(models.Role.VIEWER)
        r1 = self.client.post('/api/partners/%d/identity/' % self.dup.pk,
                              {'partner_code': 'EZ'}, format='json')
        r2 = self.client.post('/api/partners/%d/merge/' % self.dup.pk,
                              {'into': self.keep.pk}, format='json')
        self.assertEqual((r1.status_code, r2.status_code), (403, 403))
        self.assertTrue(models.Partner.objects.filter(pk=self.dup.pk).exists())

    def test_operations_merges_and_gets_the_kept_partner_back(self):
        self._as(models.Role.OPERATIONS)
        plan = self.client.get('/api/partners/%d/merge/?into=%d'
                               % (self.dup.pk, self.keep.pk))
        self.assertEqual(plan.status_code, 200)
        self.assertEqual(plan.json()['blockers'], [])
        resp = self.client.post('/api/partners/%d/merge/' % self.dup.pk,
                                {'into': self.keep.pk}, format='json')
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()['id'], self.keep.pk)
        self.assertTrue(resp.json()['merge']['merged_name_kept_as_alias'])
        self.assertFalse(models.Partner.objects.filter(pk=self.dup.pk).exists())

    def test_identity_sets_a_code_and_refuses_brackets(self):
        self._as(models.Role.OPERATIONS)
        bad = self.client.post('/api/partners/%d/identity/' % self.dup.pk,
                               {'partner_code': '(EZ2)'}, format='json')
        self.assertEqual(bad.status_code, 400)
        ok = self.client.post('/api/partners/%d/identity/' % self.dup.pk,
                              {'partner_code': 'EZ2'}, format='json')
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.json()['partner_code'], 'EZ2')

    def test_lookalike_read_names_the_existing_partner(self):
        self._as(models.Role.OPERATIONS)
        resp = self.client.get('/api/partners/lookalike/',
                               {'name': 'Ezymoneydeals Capital Pvt. Ltd.'})
        self.assertEqual(resp.status_code, 200)
        self.assertIn(resp.json()['match']['id'], (self.keep.pk, self.dup.pk))
        none = self.client.get('/api/partners/lookalike/', {'name': 'Nobody Ltd'})
        self.assertIsNone(none.json()['match'])
